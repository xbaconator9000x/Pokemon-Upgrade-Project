"""Overworld sprites a hack adds past FireRed's 152 (Unbound has about 100).

`export_object_graphics` carries a hack's changes to FireRed's own sprites. Sprites past the end of FireRed's table have no
counterpart in the expansion, so the exported maps name them by number, which the expansion reads as one of its own
sprites. This adds each one the maps use as a new graphic: `OBJ_EVENT_GFX_UPC_<n>`, with its frames (a PNG sheet), its
palette under a new tag, a pic table, and a graphics info copied from the FireRed sprite that shares its animation table
and size (so walking, oam and shadow behave alike). The maps' numbers become the new names.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from . import firered_gfx
from .export_graphics import _object_tree_maps, _put_frame
from .export_tilesets import gba_pal_to_jasc, tiles_to_png
from .rom import Rom

FR_COUNT = 152


def _frame_key(idx: bytes, w: int, h: int, colours: list[tuple[int, int, int]]) -> bytes:
    """A frame as 5-bit colours (index 0 transparent), so the same picture matches whatever its palette order."""
    out = bytearray()
    for v in idx[:w * h]:
        out += b"\xff\xff\xff" if v == 0 else bytes(c >> 3 for c in colours[v][:3]) if v < len(colours) else b"\xfe\xfe\xfe"
    return bytes(w.to_bytes(2, "little") + h.to_bytes(2, "little") + out)


def _hack_frame(raw: bytes, w: int, h: int) -> bytes:
    """4bpp tiles in row order -> one index per pixel."""
    tw = w // 8
    px = bytearray(w * h)
    for t in range(len(raw) // 32):
        tx, ty = t % tw, t // tw
        for k in range(32):
            b = raw[t * 32 + k]
            x, y = tx * 8 + (k % 4) * 2, ty * 8 + k // 4
            if y < h:
                px[y * w + x], px[y * w + x + 1] = b & 15, b >> 4
    return bytes(px)


def _bgr555(pal: bytes) -> list[tuple[int, int, int]]:
    out = []
    for i in range(0, len(pal) - 1, 2):
        c = pal[i] | pal[i + 1] << 8
        out.append(((c & 31) << 3, (c >> 5 & 31) << 3, (c >> 10 & 31) << 3))
    return out


def _tree_sprites(tree: Path, m: dict) -> dict[bytes, tuple[str, int]]:
    """The expansion's own overworld sprites by their first frame: key -> (graphics constant, frame count)."""
    from PIL import Image
    out: dict[bytes, tuple[str, int]] = {}
    infos = m["info"]
    for const, info_name in m["ptrs"].items():
        info = infos.get(info_name)
        if not info:
            continue
        tag, table, w, h = info
        frames = m["tables"].get(table)
        if not frames or frames[0][0] not in m["pics"]:
            continue
        png = tree / m["pics"][frames[0][0]]
        palf = m["tagpal"].get(tag)
        try:
            im = Image.open(png)
            if im.mode != "P":
                continue
            colours = None
            if palf and (tree / palf).exists():
                lines = (tree / palf).read_text().split()
                vals = [int(x) for x in lines[3:3 + 48]]
                colours = [tuple(vals[k:k + 3]) for k in range(0, len(vals), 3)]
            if not colours:
                p = im.getpalette() or []
                colours = [tuple(p[k:k + 3]) for k in range(0, min(len(p), 48), 3)]
            fi = max(frames[0][3], 0)
            per_row = im.width // w
            if per_row == 0:
                continue
            x, y = (fi % per_row) * w, (fi // per_row) * h
            if y + h > im.height:
                continue
            idx = im.crop((x, y, x + w, y + h)).tobytes()
        except Exception:
            continue
        out.setdefault(_frame_key(idx, w, h, colours), (const, len(frames)))
    return out
PAL_TAG_BASE = 0x3000   # clear of the expansion's 0x1100 to 0x11FF object palette tags


def _find_palette(rom: Rom, tag: int) -> bytes | None:
    """CFRU hacks keep extra overworld palettes in their own table of {palette, tag, 0} entries."""
    data = rom.data
    needle = tag.to_bytes(2, "little") + b"\x00\x00"
    i = data.find(needle)
    while i != -1:
        if i % 4 == 0 and i >= 4:
            p = rom.ptr_at(i - 4)
            if p is not None and p + 32 <= rom.size:
                return rom.raw(p, 32)
        i = data.find(needle, i + 1)
    return None


def _used_ids(tree: Path) -> dict[int, list[Path]]:
    out: dict[int, list[Path]] = {}
    for f in (tree / "data/maps").glob("*/map.json"):
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        for o in m.get("object_events") or []:
            g = str(o.get("graphics_id", ""))
            if re.fullmatch(r"\d+", g) and int(g) >= FR_COUNT:
                out.setdefault(int(g), []).append(f)
    return out


def export_new_objects(rom: Rom, tree: Path, dry_run: bool = False, base: Rom | None = None) -> dict:
    tree = Path(tree)
    rep: dict = {"added": [], "skipped": {}}
    used = _used_ids(tree)
    changed = firered_gfx.changed_vanilla_objects(rom, base) if base is not None else set()
    rep["recoloured_vanilla"] = sorted(changed)
    if not used and not changed:
        return rep
    names = json.loads((Path(__file__).parent / "data" / "frlg_objgfx.json").read_text())["gfx"]
    paged = firered_gfx.paged_object_graphics(rom)
    gfx = firered_gfx.read_object_graphics(rom, 256, paged)
    base = firered_gfx.anchor_object_graphics(rom)
    info_at = {i: rom.ptr_at(base + 4 * i) for i in range(256)}
    info_at.update(paged)
    m = _object_tree_maps(tree)
    d = tree / "src/data/object_events"
    info_text = (d / "object_event_graphics_info.h").read_text()
    bodies = {mm[1]: mm[2] for mm in re.finditer(r"const struct ObjectEventGraphicsInfo (gObjectEventGraphicsInfo_\w+)\s*=\s*\{(.*?)\n\};", info_text, re.S)}

    def tree_info(fr_id: int) -> str | None:
        const = names.get(str(fr_id))
        if const and const + "_FRLG" in m["ptrs"]:
            const += "_FRLG"
        return bodies.get(m["ptrs"].get(const or "", ""))

    def template(i: int) -> str | None:
        g, p = gfx[i], info_at[i]
        anims = rom.u32(p + 0x18)
        for same_anims in (True, False):
            for j in range(FR_COUNT):
                q = info_at.get(j)
                if q is None or j not in gfx or (gfx[j]["w"], gfx[j]["h"]) != (g["w"], g["h"]):
                    continue
                if same_anims and rom.u32(q + 0x18) != anims:
                    continue
                body = tree_info(j)
                if body:
                    return body
        return None

    consts, pics, tables, infos, ptrs, pals, palregs = [], [], [], [], [], [], []
    renames: dict[int, str] = {}
    existing: dict[int, str] = {}   # hack sprites the expansion already has (same picture and frame count)
    own = _tree_sprites(tree, m)
    replaced: dict[int, str] = {}   # FireRed's own sprites the hack changed: the original constant is repointed
    for i in sorted(set(used) | changed):
        g = gfx.get(i)
        if not g or not g["pics"] or info_at.get(i) is None:
            rep["skipped"][i] = "no graphics entry"
            continue
        pal = g.get("pal") or _find_palette(rom, g["tag"])
        if pal is not None:
            key = _frame_key(_hack_frame(rom.raw(g["pics"][0], g["size"]), g["w"], g["h"]), g["w"], g["h"], _bgr555(pal))
            hit = own.get(key)
            if hit and hit[1] == len(g["pics"]):
                if i in used:
                    existing[i] = hit[0]
                continue
        body = template(i)
        if pal is None or body is None:
            rep["skipped"][i] = "no palette" if pal is None else "no FireRed sprite of that size"
            continue
        w, h, n = g["w"], g["h"], len(g["pics"])
        tw, th = w // 8, h // 8
        cols = tw * n
        tiles = bytearray(32 * cols * th)
        for k, ptr in enumerate(g["pics"]):
            _put_frame(tiles, cols, k, tw, th, rom.raw(ptr, g["size"]))
        name = f"Upc{i}"
        const = f"OBJ_EVENT_GFX_UPC_{i}"
        tag = f"OBJ_EVENT_PAL_TAG_UPC_{i}"
        png = f"graphics/object_events/pics/upc/upc_{i}.png"
        palf = f"graphics/object_events/palettes/upc_{i}.pal"
        if not dry_run:
            (tree / png).parent.mkdir(parents=True, exist_ok=True)
            (tree / png).write_bytes(tiles_to_png(bytes(tiles), pal, cols))
            (tree / palf).write_text(gba_pal_to_jasc(pal))
        consts.append(f"#define {tag} 0x{PAL_TAG_BASE + i:04X}")
        pics.append(f'const u16 gObjectEventPic_{name}[] = INCGFX_U16("{png}", ".4bpp", "-mwidth {tw} -mheight {th}");\n'
                    f'const u16 gObjectEventPal_{name}[] = INCGFX_U16("{palf}", ".gbapal");')
        tables.append(f"static const struct SpriteFrameImage sPicTable_{name}[] = {{\n"
                      + "".join(f"    overworld_frame(gObjectEventPic_{name}, {tw}, {th}, {k}),\n" for k in range(n)) + "};")
        b = re.sub(r"\.paletteTag\s*=\s*\w+", f".paletteTag = {tag}", body)
        b = re.sub(r"\.images\s*=\s*\w+", f".images = sPicTable_{name}", b)
        b = re.sub(r"\.size\s*=\s*\d+", f".size = {g['size']}", b)
        b = re.sub(r"\.width\s*=\s*\d+", f".width = {w}", b)
        b = re.sub(r"\.height\s*=\s*\d+", f".height = {h}", b)
        b = re.sub(r"\.tileTag\s*=\s*\w+", ".tileTag = TAG_NONE", b)
        infos.append(f"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_{name} = {{{b}\n}};")
        palregs.append(f"    {{gObjectEventPal_{name}, {tag}}},")
        if i in changed:
            orig = names.get(str(i), "")
            orig = orig + "_FRLG" if orig + "_FRLG" in m["ptrs"] else orig
            replaced[i] = orig
            ptrs.append(f"@{orig}=gObjectEventGraphicsInfo_{name}")
        else:
            ptrs.append(f"    [{const}] = &gObjectEventGraphicsInfo_{name},")
            renames[i] = const
        rep["added"].append(i)
    rep["existing"] = existing
    if dry_run:
        return rep
    _rename_objects(used, existing)
    if not renames and not replaced:
        return rep
    # constants: graphics ids before NUM_OBJ_EVENT_GFX, palette tags at the end
    ev = tree / "include/constants/event_objects.h"
    t = ev.read_text()
    if renames:
        t = t.replace("    NUM_OBJ_EVENT_GFX,", "".join(f"    {c},\n" for c in renames.values()) + "    NUM_OBJ_EVENT_GFX,", 1)
    t = t.rstrip()
    t = t[:t.rfind("#endif")] + "\n".join(consts) + "\n\n" + t[t.rfind("#endif"):] + "\n"
    ev.write_text(t)
    g = d / "object_event_graphics.h"
    g.write_text(g.read_text().rstrip() + "\n\n// hack sprites (upc)\n" + "\n".join(pics) + "\n")
    pt = d / "object_event_pic_tables.h"
    pt.write_text(pt.read_text().rstrip() + "\n\n" + "\n\n".join(tables) + "\n")
    gi = d / "object_event_graphics_info.h"
    gi.write_text(gi.read_text().rstrip() + "\n\n" + "\n\n".join(infos) + "\n")
    pp = d / "object_event_graphics_info_pointers.h"
    t = pp.read_text()
    k = t.index("gObjectEventGraphicsInfoPointers[")
    end = t.index("\n};", k)
    line = t.rfind("\n", 0, k) + 1   # the infos are defined after this file is included: declare them first
    ext = "".join(f"extern const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_Upc{i};\n" for i in list(renames) + list(replaced))
    body = t[line:end]
    for p_ in [x for x in ptrs if x.startswith("@")]:
        orig, new = p_[1:].split("=")
        body, n = re.subn(rf"(\[{re.escape(orig)}\]\s*=\s*)&\w+", rf"\g<1>&{new}", body)
    pp.write_text(t[:line] + ext + body + "\n" + "\n".join(x for x in ptrs if not x.startswith("@")) + t[end:])
    mv = tree / "src/event_object_movement.c"
    t = mv.read_text()
    k = t.index("sObjectEventSpritePalettes[] = {")
    end = t.index("    {NULL,", k)
    mv.write_text(t[:end] + "\n".join(palregs) + "\n" + t[end:])
    _rename_objects(used, renames)
    return rep


def _rename_objects(used: dict[int, list[Path]], names: dict[int, str]) -> None:
    for f in {f for i in names for f in used[i]}:
        mj = json.loads(f.read_text())
        for o in mj.get("object_events") or []:
            g = str(o.get("graphics_id"))
            if g.isdigit() and int(g) in names:
                o["graphics_id"] = names[int(g)]
        f.write_text(json.dumps(mj, indent=2) + "\n")
