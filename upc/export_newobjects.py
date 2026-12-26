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
    from .export_tilesets import png_colours, read_png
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
            raw = png.read_bytes()
            width, height, _, rows = read_png(raw)
            colours = None
            if palf and (tree / palf).exists():
                lines = (tree / palf).read_text().split()
                vals = [int(x) for x in lines[3:3 + 48]]
                colours = [tuple(vals[k:k + 3]) for k in range(0, len(vals), 3)]
            if not colours:
                colours = png_colours(raw)[:16]
            fi = max(frames[0][3], 0)
            per_row = width // w
            if per_row == 0:
                continue
            x, y = (fi % per_row) * w, (fi // per_row) * h
            if y + h > height:
                continue
            idx = b"".join(bytes(r[x:x + w]) for r in rows[y:y + h])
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


OUTFIT_SIG = b"".join(v.to_bytes(4, "little") for v in range(0x4054, 0x405A))


VARIED_VARS = range(0x4080, 0x4090)
VARIED_C = """// upc: the hack's page 255: the variable holds the hack's own 16-bit number of a sprite, translated here to this game's
static u16 UpcVariedGfx(u16 id)
{
    static const u16 sprites[][2] = {%s};
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sprites); i++)
    {
        if (sprites[i][0] == id)
            return sprites[i][1];
    }
    return OBJ_EVENT_GFX_BOY;
}

"""


def _uses_varied(tree: Path) -> bool:
    return any("OBJ_EVENT_GFX_UPC_VAR_" in f.read_text() for f in (tree / "data/maps").glob("*/map.json"))


def _varied_ids(tree: Path) -> set[int]:
    """Sprites the scripts name for those people."""
    num, out = _var_numbers(tree), set()
    for f in _scripts(tree):
        for m in re.finditer(r"setvar\s+(\w+),\s*(0x[0-9A-Fa-f]+|\d+)\b", f.read_text(errors="surrogateescape")):
            if (int(m[1], 16) if m[1].startswith("0x") else num.get(m[1])) in VARIED_VARS and int(m[2], 0) < 0xFF00:
                out.add(int(m[2], 0))
    return out


def _facility_looks(rom: Rom, tree: Path) -> set[int]:
    """Sprites the hack's battle facilities pick by themselves."""
    if not (tree / "src/upc_frontier.c").is_file():
        return set()
    from . import frontier
    return frontier.looks(rom.data)


def define_varied(tree: Path) -> bool:
    """The names of those sixteen looks, right after the maps are written: what is not defined is cleaned out of the maps next."""
    ev = Path(tree) / "include/constants/event_objects.h"
    if not ev.exists() or not _uses_varied(Path(tree)) or "OBJ_EVENT_GFX_UPC_VAR_0" in (t := ev.read_text()):
        return False
    m = re.search(r"#define OBJ_EVENT_GFX_VAR_F .*\n", t)
    if not m:
        return False
    ev.write_text(t[:m.end()] + "".join(f"#define OBJ_EVENT_GFX_UPC_VAR_{i:X}  (OBJ_EVENT_GFX_VAR_F + {i + 1})\n" for i in range(16)) + t[m.end():])
    return True


def _install_varied(tree: Path, ids: dict[int, str]) -> bool:
    mv, box, fs = (tree / x for x in ("src/event_object_movement.c", "src/field_message_box.c", "src/field_specials.c"))
    fs = next((f for f in (fs, mv, tree / "src/event_data.c", *sorted((tree / "src").glob("*.c"))) if f.exists() and re.search(r"^u16 VarGetObjectEventGraphicsId\(u8 id\)\n\{", f.read_text(errors="replace"), re.M)), None)
    if fs is None or "UpcVariedGfx" in fs.read_text():
        return False
    define_varied(tree)
    t = mv.read_text()
    mv.write_text(re.sub(r"(raphicsId <= )OBJ_EVENT_GFX_VAR_F\b", r"\1OBJ_EVENT_GFX_UPC_VAR_F", t))
    if box.exists():
        box.write_text(box.read_text().replace("gfx < OBJ_EVENT_GFX_VARS + 16", "gfx <= OBJ_EVENT_GFX_UPC_VAR_F"))
    t = fs.read_text()
    table = ", ".join(f"{{0x{k:X}, {v}}}" for k, v in sorted(ids.items()))
    t = t.replace("u16 VarGetObjectEventGraphicsId(u8 id)\n{\n", (VARIED_C % table) + "u16 VarGetObjectEventGraphicsId(u8 id)\n{\n    if (id >= 16)\n        return UpcVariedGfx(VarGet(0x4080 + id - 16));\n", 1)
    if '#include "constants/event_objects.h"' not in t:
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "constants/event_objects.h"\n', 1)
    fs.write_text(t)
    return True


def outfit_vars(rom: Rom) -> dict[str, int] | None:
    """Which variable dresses the player in each state. The Complete FireRed Upgrade's routine reads seven, in this order in its literals after
    VarGet: walking, bike, surfing, field move, VS Seeker, fishing, diving (Unbound and Radical Red number them differently). Ash Gray's has six."""
    k, i = (0x0806E569).to_bytes(4, "little"), -1
    while (i := rom.data.find(k, i + 1)) >= 0:
        w = [int.from_bytes(rom.data[i + 4 * n:i + 4 * n + 4], "little") for n in range(1, 8)]
        if not i & 3 and all(0x4000 <= x < 0x6000 for x in w) and len(set(w)) == 7 and w[1:4] == [w[0] + 1, w[0] + 2, w[0] + 3]:
            return dict(zip(("NORMAL", "BIKE", "SURFING", "FIELD_MOVE", "VSSEEKER", "FISHING", "UNDERWATER"), w))
    if OUTFIT_SIG in rom.data:
        return {"NORMAL": 0x4054, "BIKE": 0x4055, "SURFING": 0x4056, "UNDERWATER": 0x4056, "FIELD_MOVE": 0x4057, "VSSEEKER": 0x4057, "FISHING": 0x4058, "OTHER": 0x4059}
    return None


def _var_numbers(tree: Path) -> dict[str, int]:
    num: dict[str, int] = {}
    for f in (tree / "include/constants").glob("vars*.h"):
        for m in re.finditer(r"#define\s+(VAR_\w+)\s+(0x[0-9A-Fa-f]+)", f.read_text()):
            num.setdefault(m[1], int(m[2], 16))
    return num


def _outfit_ids(tree: Path, wanted) -> set[int]:
    """Sprite ids the hack's scripts put in the outfit variables."""
    num = _var_numbers(tree)
    out: set[int] = set()
    files = list((tree / "data/maps").glob("*/scripts.inc")) + list((tree / "data/scripts").glob("*.inc"))
    for f in files:
        for m in re.finditer(r"setvar\s+(\w+),\s*(0x[0-9A-Fa-f]+|\d+)\b", f.read_text()):
            v = int(m[1], 16) if m[1].startswith("0x") else num.get(m[1])
            if v in wanted:
                out.add(int(m[2], 0))
    return out


OUTFIT_C = """
// upc: the hack's player outfits. Each player state reads one variable; a non-zero value is the hack's 16-bit sprite
// id, translated here to this game's sprite.
static u16 UpcHackGfx(u16 id)
{
    switch (id)
    {
%s
    default: return OBJ_EVENT_GFX_NONE_UPC;
    }
}

static u16 UpcPlayerOutfit(u8 state)
{
    u16 var, id;
    switch (state)
    {
    case PLAYER_AVATAR_STATE_NORMAL:     var = @NORMAL@; break;
    case PLAYER_AVATAR_STATE_MACH_BIKE:
    case PLAYER_AVATAR_STATE_ACRO_BIKE:  var = @BIKE@; break;
    case PLAYER_AVATAR_STATE_SURFING:    var = @SURFING@; break;
    case PLAYER_AVATAR_STATE_UNDERWATER: var = @UNDERWATER@; break;
    case PLAYER_AVATAR_STATE_FIELD_MOVE: var = @FIELD_MOVE@; break;
    case PLAYER_AVATAR_STATE_VSSEEKER:   var = @VSSEEKER@; break;
    case PLAYER_AVATAR_STATE_FISHING:    var = @FISHING@; break;
@OTHER@
    }
    id = VarGet(var);
    return id == 0 ? OBJ_EVENT_GFX_NONE_UPC : UpcHackGfx(id);
}
"""


def _install_outfit_hook(tree: Path, cases: dict[int, str], states: dict[str, int]) -> bool:
    f = tree / "src/field_player_avatar.c"
    t = f.read_text()
    old = "    return sPlayerAvatarGfxIds[state][gender];"
    if old not in t or "UpcPlayerOutfit" in t:
        return False
    body = "\n".join(f"    case 0x{k:X}: return {v};" for k, v in sorted(cases.items()))
    code = (OUTFIT_C % body).replace("OBJ_EVENT_GFX_NONE_UPC", "0xFFFF")
    for k, v in states.items():
        code = code.replace(f"@{k}@", f"    default:                             var = 0x{v:X}; break;" if k == "OTHER" else f"0x{v:X}")
    code = code.replace("@OTHER@", "    default:                             return 0xFFFF;")
    k = t.index("u16 GetPlayerAvatarGraphicsIdByStateIdAndGender(")
    t = t[:k] + code.lstrip("\n") + "\n" + t[k:]
    t = t.replace(old, "    u16 outfit = UpcPlayerOutfit(state);\n    if (outfit != 0xFFFF)\n        return outfit;\n" + old, 1)
    if '#include "event_data.h"' not in t:
        t = t.replace('#include "global.h"', '#include "global.h"\n#include "event_data.h"', 1)
    f.write_text(t)
    return True


def _used_ids(tree: Path) -> dict[int, list[Path]]:
    out: dict[int, list[Path]] = {}
    for f in (tree / "data/maps").glob("*/map.json"):
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        for o in m.get("object_events") or []:
            g = str(o.get("graphics_id", ""))
            if re.fullmatch(r"\d+", g) and int(g):
                out.setdefault(int(g), []).append(f)
    return out


_GFX_VAR = re.compile(r"(setvar (?:VAR_OBJ_GFX_ID_\w+), )(0x[0-9A-Fa-f]+|\d+)\b")


def _scripts(tree: Path) -> list[Path]:
    return sorted((tree / "data/maps").glob("*/scripts.inc")) + sorted((tree / "data/scripts").glob("upc_*.inc"))


def _shape(body: str, w: int, h: int) -> str:
    """The hardware shape that goes with the hack's frame size: it may be another than that of the sprite in the same place, and
    then the old shape would show pieces of two frames."""
    was = re.search(r"\.width\s*=\s*(\d+).*?\.height\s*=\s*(\d+)", body, re.S)
    if not was or (int(was[1]), int(was[2])) == (w, h) or f"{w}x{h}" not in ("16x16", "16x32", "32x32", "64x32", "64x64"):
        return body
    body = re.sub(r"\.oam\s*=\s*&\w+", f".oam = &gObjectEventBaseOam_{w}x{h}", body)
    return re.sub(r"\.subspriteTables\s*=\s*\w+", f".subspriteTables = sOamTables_{w}x{h}", body)


def _var_gfx(tree: Path) -> set[int]:
    """Sprites a script picks by number for an object whose look is a variable."""
    return {int(m[2], 0) for f in _scripts(tree) for m in _GFX_VAR.finditer(f.read_text(errors="surrogateescape"))} - {0}


def _name_the_rest(tree: Path, name) -> None:
    """Numbers left over: in scripts, FireRed's number for a sprite is not the expansion's; on a map, a sprite that could not be
    made is some person."""
    for f in _scripts(tree):
        t = f.read_text(errors="surrogateescape")
        new = _GFX_VAR.sub(lambda m: m[1] + (name(int(m[2], 0)) or m[2]), t)
        if new != t:
            f.write_text(new, errors="surrogateescape")
    left = _used_ids(tree)
    _rename_objects(left, {i: name(i) or "OBJ_EVENT_GFX_BOY" for i in left if i < FR_COUNT})


def export_new_objects(rom: Rom, tree: Path, dry_run: bool = False, base: Rom | None = None) -> dict:
    names_of: dict = {}
    rep = _export(rom, Path(tree), dry_run, base, names_of)
    if not dry_run:
        made = dict(rep.get("existing") or {}) | {i: f"OBJ_EVENT_GFX_UPC_{i}" for i in rep["added"] if i not in rep.get("replaced", {})}
        fr = names_of.get("fr") or (lambda i: None)
        if _uses_varied(Path(tree)):
            alias = firered_gfx.alias_pages(rom)
            own = lambda v: made.get(v) or fr(v & 0xFF if v >> 8 in alias else v)
            ids = _varied_ids(Path(tree)) | _facility_looks(rom, Path(tree)) | set(range(FR_COUNT))
            rep["varied_missing"] = sorted(v for v in ids if v >= FR_COUNT and not own(v))
            rep["varied"] = _install_varied(Path(tree), {v: own(v) for v in ids if own(v)})
        _name_the_rest(Path(tree), lambda i: made.get(i) or fr(i))
    return rep


def _export(rom: Rom, tree: Path, dry_run: bool, base: Rom | None, names_of: dict) -> dict:
    rep: dict = {"added": [], "skipped": {}}
    used = _used_ids(tree)
    for v in _var_gfx(tree):
        used.setdefault(v, [])
    aliases = firered_gfx.alias_pages(rom)
    if _uses_varied(tree):
        for v in _varied_ids(tree) | _facility_looks(rom, tree):
            if v and v >> 8 not in aliases:
                used.setdefault(v, [])
    states = outfit_vars(rom)
    raw_outfits = _outfit_ids(tree, set(states.values())) if states else set()
    outfits = {(v & 0xFF) if (v >> 8) in aliases else v for v in raw_outfits}
    for v in outfits:
        if v >= FR_COUNT and v >> 8 != 255:
            used.setdefault(v, [])
    rep["outfits"] = sorted(outfits)
    changed = firered_gfx.changed_vanilla_objects(rom, base) if base is not None else set()
    rep["recoloured_vanilla"] = sorted(changed)
    if not used and not changed and not outfits:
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

    map_names = json.loads((Path(__file__).parent / "data" / "frlg_maps.json").read_text())["gfx"]

    def tree_const(fr_id: int) -> str | None:
        """The tree's constant for FireRed sprite `fr_id`. The expansion renames a few (RS_MAY is LINK_RS_MAY, CUT_TREE is
        CUTTABLE_TREE_FRLG, HO_OH is HOOH), so every known spelling is tried; None if the tree has none of them."""
        cands = []
        for n in (names.get(str(fr_id)), map_names.get(str(fr_id))):
            if n:
                cands += [n + "_FRLG", n, n.replace("OBJ_EVENT_GFX_", "OBJ_EVENT_GFX_LINK_", 1)]
        return next((c for c in cands if c in m["ptrs"]), None)

    def tree_info(fr_id: int) -> str | None:
        return bodies.get(m["ptrs"].get(tree_const(fr_id) or "", ""))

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

    names_of["fr"] = tree_const
    for i in [i for i, fs in used.items() if not fs and i < FR_COUNT and tree_const(i)]:      # only a script names it, and the tree has it
        del used[i]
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
        b = _shape(b, w, h)
        b = re.sub(r"\.width\s*=\s*\d+", f".width = {w}", b)
        b = re.sub(r"\.height\s*=\s*\d+", f".height = {h}", b)
        b = re.sub(r"\.tileTag\s*=\s*\w+", ".tileTag = TAG_NONE", b)
        infos.append(f"const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_{name} = {{{b}\n}};")
        palregs.append(f"    {{gObjectEventPal_{name}, {tag}}},")
        orig = tree_const(i) if i in changed else None
        if i in changed and orig is None and i not in used:
            rep["skipped"][i] = "no constant for this FireRed sprite in the expansion"
            continue
        if orig is not None:
            replaced[i] = orig
            ptrs.append(f"@{orig}=gObjectEventGraphicsInfo_{name}")
        else:
            ptrs.append(f"    [{const}] = &gObjectEventGraphicsInfo_{name},")
            renames[i] = const
        rep["added"].append(i)
    rep["existing"] = existing
    rep["replaced"] = replaced
    if dry_run:
        return rep
    _rename_objects(used, existing)
    if not renames and not replaced and not outfits:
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
    mv.write_text(_wide_palette_search(t[:end] + "\n".join(palregs) + "\n" + t[end:]))
    _rename_objects(used, renames)
    if outfits:
        cases = {}
        for v in outfits:
            if v == 0:
                continue
            if v < FR_COUNT:
                c = replaced.get(v) or tree_const(v)
                if c:
                    cases[v] = c
            elif v in renames:
                cases[v] = renames[v]
            elif v in existing:
                cases[v] = existing[v]
        for v in raw_outfits:
            if (v >> 8) in aliases and (v & 0xFF) in cases:
                cases[v] = cases[v & 0xFF]
        rep["outfit_hook"] = _install_outfit_hook(tree, cases, states)
        rep["outfit_unmapped"] = sorted(v for v in outfits if v and v not in cases)
    return rep


def _wide_palette_search(t: str) -> str:
    """The expansion looks an object's palette up with an 8 bit counter: once a hack takes the list past 255 palettes the search
    for a later one never ends and the game freezes. Counter, result and the "not found" value all get wider."""
    t = t.replace("static u8 FindObjectEventPaletteIndexByTag(u16", "static u32 FindObjectEventPaletteIndexByTag(u16")
    a = t.find("static u32 FindObjectEventPaletteIndexByTag(u16 tag)\n{")
    if a < 0:
        return t
    b = t.index("\n}", a)
    t = t[:a] + t[a:b].replace("    u8 i;", "    u32 i;").replace("return 0xFF;", "return 0xFFFF;") + t[b:]
    t = re.sub(r"\bu(?:8|16) (\w+ = FindObjectEventPaletteIndexByTag\()", r"u32 \1", t)
    out, last = [], 0
    for m in re.finditer(r"u32 (\w+) = FindObjectEventPaletteIndexByTag\(", t):      # its test, further down in the same function
        end = t.index("\n}", m.end())
        out.append(t[last:m.end()] + re.sub(rf"\b({m[1]} [!=]= )0xFF\b", r"\g<1>0xFFFF", t[m.end():end]))
        last = end
    return "".join(out) + t[last:]


def _rename_objects(used: dict[int, list[Path]], names: dict[int, str]) -> None:
    for f in {f for i in names for f in used[i]}:
        mj = json.loads(f.read_text())
        for o in mj.get("object_events") or []:
            g = str(o.get("graphics_id"))
            if g.isdigit() and int(g) in names:
                o["graphics_id"] = names[int(g)]
        f.write_text(json.dumps(mj, indent=2) + "\n")
