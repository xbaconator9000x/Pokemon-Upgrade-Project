"""Species graphics: front and back pictures, normal and shiny palettes, party icons (with their palette index) and
footprints, from the ROM into the expansion's `graphics/pokemon/<species>/` files.

Policy. The ROM's art wins for every species the ROM has, exactly as its stats and moves do. A picture is written when it
differs from what the tree has (pixel indexes for sprites, RGB555 for palettes), so a vanilla export changes the
expansion's Gen 3 art to FireRed's own (the two games differ for many species) and an edited sprite in a hack arrives. Both
the default (Gen 4/5 style) and the `_gba` file variants are written, so the result does not depend on the expansion's
`P_GBA_STYLE_SPECIES_*` settings. Species the ROM does not have (Generation 4 and later) are never touched.

Front pictures: the expansion's `anim_front.png` holds two frames (64x128). FireRed has one, so frame 1 is written from the
ROM and frame 2 is a copy of it (no second animation frame). Icons use FireRed's three shared icon palettes, so the
species' `.iconPalIndex` is set to the ROM's index in both of its configuration branches.
"""

from __future__ import annotations

import hashlib
import json
import re
import struct
import zlib
from pathlib import Path

from . import firered, firered_gfx, literals, species_names
from .export_rules import SLOTS
from .export_species import TABLES, _blocks, _set, _summarise, aliases, config_values
from .export import second_item
from .export_tilesets import _chunk, gba_pal_to_jasc, jasc_to_gba_pal, png_palette, png_to_tiles, read_png, tiles_to_png
from .rom import Rom

KINDS = ("front", "back", "pal", "shiny", "icon", "icon_pal", "footprint")
SYMBOLS = {"front": "frontPic", "back": "backPic", "pal": "palette", "shiny": "shinyPalette", "icon": "iconSprite", "footprint": "footprint",
           "frontf": "frontPicFemale", "backf": "backPicFemale", "palf": "paletteFemale", "shinyf": "shinyPaletteFemale", "iconf": "iconSpriteFemale"}


def bits_to_png(fp: bytes) -> bytes:
    """32 bytes of 1bpp tiles (2x2 tiles, low bit is the left pixel) to a 16x16 1-bit indexed PNG."""
    rows = []
    for y in range(16):
        bits = 0
        for x in range(16):
            t = (y // 8) * 2 + x // 8
            bits = bits << 1 | (fp[t * 8 + y % 8] >> (x % 8) & 1)
        rows.append(b"\x00" + bits.to_bytes(2, "big"))
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 1, 3, 0, 0, 0))
            + _chunk(b"PLTE", bytes([255, 255, 255, 0, 0, 0])) + _chunk(b"IDAT", zlib.compress(b"".join(rows), 9)) + _chunk(b"IEND", b""))


def png_to_bits(png: bytes) -> bytes:
    w, h, depth, px = read_png(png)
    if (w, h) != (16, 16):
        raise ValueError("footprint must be 16x16")
    out = bytearray()
    for t in range(4):
        for y in range(8):
            row = px[(t // 2) * 8 + y][(t % 2) * 8:(t % 2) * 8 + 8]
            out.append(sum((v & 1) << x for x, v in enumerate(row)))
    return bytes(out)


def _paths(tree: Path) -> dict[str, dict[str, list[str]]]:
    """species constant -> kind -> every file path (default and `_gba`) the tree builds that picture from."""
    gfx = (tree / "src/data/graphics/pokemon.h").read_text()
    sym: dict[str, list[str]] = {}
    for m in re.finditer(r"\b(gMon\w+)\[\]\s*=\s*INCGFX_\w+\(\"(graphics/[^\"]+)\"", gfx):
        sym.setdefault(m[1], []).append(m[2])
    out: dict[str, dict[str, list[str]]] = {}
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        for name, a, b in _blocks(f.read_text(), "SPECIES_"):
            body = f.read_text()[a:b]
            d = out.setdefault(name, {})
            for kind, field in SYMBOLS.items():
                m = re.search(r"^ {1,8}\." + field + r"\s*=\s*(\w+),", body, re.M)
                if m and m[1] in sym:
                    d[kind] = sorted(set(sym[m[1]]))
            m = re.search(r"^ {1,8}FOOTPRINT\((\w+)\)", body, re.M)
            if m and "gMonFootprint_" + m[1] in sym:
                d["footprint"] = sorted(set(sym["gMonFootprint_" + m[1]]))
    return out


def _tiles_of(tree: Path, rel: str) -> bytes | None:
    p = tree / rel
    if not p.exists():
        return None
    try:
        return png_to_tiles(p.read_bytes())
    except (ValueError, zlib.error, struct.error):
        return None


def _pal_of(tree: Path, rel: str) -> bytes | None:
    p = tree / rel
    if not p.exists():
        return None
    try:
        return jasc_to_gba_pal(p.read_text())
    except (ValueError, IndexError):
        return None


def export_graphics(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    env = config_values(tree)
    gfx = firered_gfx.read_species_graphics(rom, firered.species_count(rom))
    icon_pals = firered_gfx.read_icon_palettes(rom)
    al = aliases(tree, "species.h", "SPECIES_")
    paths = _paths(tree)
    rep: dict = {"not_in_tree": [], "no_file": {}}
    diff: dict[str, list[str]] = {}
    by_name, female = {}, {}
    for sid, g in gfx.items():
        n = TABLES["species"].get(str(sid))
        if n and n != "SPECIES_NONE" and (sid in species_names.RENUMBERED or not 252 <= sid <= 276):  # the old Unown placeholder slots have no species of their own
            if by_name.setdefault(c := al.get(n, n), g) is not g and any(k in paths.get(c, {}) for k in ("frontf", "iconf", "palf")):
                female.setdefault(c, g)          # a female that only looks different has the number of a species of its own in some hacks
    if female:
        rep["females"] = sorted(female)
    seen = set()
    taken: dict[str, str] = {}      # some forms use the plain Pokemon's picture in the expansion (the starter Pikachu): the first one owns the file
    for name, g, sexes in [*((n, g, ("", "f") if n not in female else ("",)) for n, g in by_name.items()), *((n, g, ("f",)) for n, g in female.items())]:
        if name not in paths:
            rep["not_in_tree"].append(name)
            continue
        seen.add(name)
        pal = icon_pals[g["icon_pal"]] if g.get("icon_pal", 3) < len(icon_pals) else None
        for kind in ("front", "back", "pal", "shiny", "icon", "footprint"):
            if kind not in g:
                continue
            # FireRed has no female pictures; the expansion's own are drawn for its own palette order and come out in the wrong
            # colours (a red female Rattata) or show another Pokemon (Ghost Grey's Gorochu had a Pikachu's icon), so they take the hack's too
            files = [f for s in sexes for f in paths[name].get(kind + s) or []]
            if not files and sexes == ("f",):
                continue
            if not files:
                rep["no_file"].setdefault(kind, []).append(name)
                continue
            for rel in files:
                if kind in ("pal", "shiny"):
                    cur, want = _pal_of(tree, rel), g[kind]
                elif kind == "footprint":
                    p = tree / rel
                    try:
                        cur = png_to_bits(p.read_bytes()) if p.exists() else None
                    except (ValueError, zlib.error, struct.error):
                        cur = None
                    want = g[kind]
                else:
                    cur, want = _tiles_of(tree, rel), g[kind]
                    if cur is not None and kind == "front":
                        cur = cur[:firered_gfx.PIC_SIZE]
                if taken.setdefault(rel, name) != name:
                    if cur != want and kind != "footprint" and name not in rep.setdefault("shows_the_plain_picture", []):
                        rep["shows_the_plain_picture"].append(name)
                    continue
                if cur == want:
                    continue
                if name not in diff.setdefault(kind, []):
                    diff[kind].append(name)
                if dry_run:
                    break
                out = tree / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                if kind in ("pal", "shiny"):
                    out.write_text(gba_pal_to_jasc(want), newline="")
                elif kind == "footprint":
                    out.write_bytes(bits_to_png(want))
                elif kind == "front":
                    out.write_bytes(tiles_to_png(want + want, g.get("pal"), 8))
                elif kind == "back":
                    out.write_bytes(tiles_to_png(want, g.get("pal"), 8))
                else:
                    out.write_bytes(tiles_to_png(want, pal, 4))
    # party icon palette index
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out_t, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            g = by_name.get(name)
            if g is None or "icon_pal" not in g or "icon" not in g:
                continue
            body = _set(text[a:b], "iconPalIndex", str(g["icon_pal"]), rep.setdefault("_r", {}), "species", name, g["icon_pal"], env, dry_run)
            body = re.sub(r"(\.iconPalIndexFemale\s*=\s*)\d+", lambda m: m[1] + str(female.get(name, g).get("icon_pal", g["icon_pal"])), body)
            out_t.append(text[pos:a] + body)
            pos = b
        out_t.append(text[pos:])
        if not dry_run and "".join(out_t) != text:
            f.write_text("".join(out_t))
    d = rep.pop("_r", {}).get("differences", {})
    if "iconPalIndex" in d:
        diff["icon_pal"] = d["iconPalIndex"]
    rep["differences"] = diff
    rep["species_matched"] = len(seen)
    rep["no_file"] = {k: v[:6] for k, v in rep["no_file"].items()}
    return _summarise(rep)


def _symbol_paths(path: Path) -> dict[str, str]:
    out = {}
    for m in re.finditer(r"\b(g\w+)\[\]\s*=\s*INCGFX_\w+\(\"(graphics/[^\"]+)\"", path.read_text()):
        out.setdefault(m[1], m[2])
    return out


def _apply_plan(tree: Path, plan: dict[str, dict], rep: dict, label: str, dry_run: bool) -> dict[str, list[str]]:
    """plan: file path -> {"tiles", "cols", "pal", "who"}. Compares each file with the wish, writes the ones that differ.
    Two owners of one file with different wishes (shared pictures) are a conflict: nothing is written and both are listed."""
    diff: dict[str, list[str]] = {}
    for rel, w in sorted(plan.items()):
        if w.get("conflict"):
            rep.setdefault("conflicts", []).append(f"{rel}: {', '.join(w['who'])}")
            continue
        p = tree / rel
        who = w["who"][0]
        if rel.endswith(".pal"):
            cur = _pal_of(tree, rel)
            same = cur == w["pal"]
            kind = "pal"
        else:
            cur_t = _tiles_of(tree, rel)
            want_t = w["tiles"]
            same_t = cur_t is not None and cur_t[:len(want_t)] == want_t
            same_p = True
            if w.get("pal") is not None:
                same_p = p.exists() and png_palette(p.read_bytes()) == w["pal"]
            same = same_t and same_p
            kind = "pic" if not same_t else "pal"
        if same:
            continue
        diff.setdefault(label + "_" + kind, []).append(who)
        if dry_run:
            continue
        p.parent.mkdir(parents=True, exist_ok=True)
        if rel.endswith(".pal"):
            p.write_text(gba_pal_to_jasc(w["pal"]), newline="")
        else:
            p.write_bytes(tiles_to_png(w["tiles"], w.get("pal"), w["cols"]))
    return diff


def _want(plan: dict, rel: str, who: str, **fields) -> None:
    cur = plan.get(rel)
    if cur is None:
        plan[rel] = {"who": [who], **fields}
        return
    if all(cur.get(k) in (None, v) or v is None for k, v in fields.items()):
        for k, v in fields.items():
            if v is not None:
                cur[k] = v
        cur["who"].append(who)
        return
    cur["conflict"] = True
    cur["who"].append(who)


FRLG_TRAINER_PICS = 148  # pictures the retail game has; a hack's own start after these
NEW_PIC_DIR = "graphics/trainers/front_pics"


def new_pic_constant(pid: int) -> str:
    return f"TRAINER_PIC_UPC_{pid}"


def register_trainer_pics(tree: Path, ids: list[int], dry_run: bool = False) -> list[int]:
    """Make the expansion know trainer pictures the hack added (ids from 148): a constant before TRAINER_PIC_COUNT, the
    two pointers and an entry in gTrainerPicInfo. Returns the ids newly registered. Safe to run again."""
    if not ids:
        return []
    tree = Path(tree)
    consts = tree / "include/constants/trainers.h"
    gfx = tree / "src/data/graphics/trainers.h"
    ct, gt = consts.read_text(), gfx.read_text()
    todo = [i for i in ids if new_pic_constant(i) not in ct]
    if not todo:
        return []
    ct = ct.replace("    TRAINER_PIC_COUNT,", "".join(f"    {new_pic_constant(i)},\n" for i in todo) + "    TRAINER_PIC_COUNT,", 1)
    decls = "".join(
        f'const u32 gTrainerFrontPic_Upc{i}[] = INCGFX_U32("{NEW_PIC_DIR}/upc_{i}.png", ".4bpp.smol");\n'
        f'const u16 gTrainerPalette_Upc{i}[] = INCGFX_U16("{NEW_PIC_DIR}/upc_{i}.png", ".gbapal");\n\n' for i in todo)
    marker = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] ="
    entries = "".join(f"    [{new_pic_constant(i)}] =\n    {{\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Upc{i}, gTrainerPalette_Upc{i}),\n    }},\n" for i in todo)
    if marker not in gt or not gt.rstrip().endswith("};"):
        raise ValueError("src/data/graphics/trainers.h is not shaped the way the exporter expects")
    gt = gt.replace(marker, decls + marker, 1)
    gt = gt.rstrip()[:-2] + entries + "};\n"
    if not dry_run:
        consts.write_text(ct)
        gfx.write_text(gt)
    return todo


def export_trainer_graphics(rom: Rom, tree: Path, dry_run: bool = False, new_only: bool = False) -> dict:
    """Trainer front pictures and their palettes into the files `src/data/graphics/trainers.h` names (a palette that
    the expansion takes from the PNG itself is written into the PNG). `new_only`: just the pictures the expansion does not
    have, which the trainers need to compile."""
    tree = Path(tree)
    gfx = firered_gfx.read_trainer_graphics(rom)
    sym = _symbol_paths(tree / "src/data/graphics/trainers.h")
    text = (tree / "src/data/graphics/trainers.h").read_text()
    blocks = {m[1]: (m[2], m[3]) for m in re.finditer(r"\[(TRAINER_PIC_\w+)\]\s*=\s*\{\s*\.frontPic\s*=\s*TRAINER_FRONT_PIC\((\w+),\s*(\w+)(?:,[^)]*)?\)", text)}
    rep: dict = {"not_in_tree": [], "no_file": []}
    plan: dict[str, dict] = {}
    seen = 0
    for pid, g in gfx.items():
        title = None if new_only else TABLES["trainer_pic"].get(str(pid))  # a title like "Elite Four Lorelei Frlg": the party format's name
        if not title:
            continue
        name = "TRAINER_PIC_" + re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")
        if name not in blocks:
            rep["not_in_tree"].append(name)
            continue
        ps, pl = blocks[name]
        if ps not in sym or pl not in sym or "pic" not in g or "pal" not in g:
            rep["no_file"].append(name)
            continue
        seen += 1
        if sym[pl].endswith(".png"):  # palette lives in the picture's PNG (the same file or another one)
            _want(plan, sym[ps], name, tiles=g["pic"], cols=8, pal=g["pal"] if sym[pl] == sym[ps] else None)
            if sym[pl] != sym[ps]:
                _want(plan, sym[pl], name, tiles=None, cols=8, pal=g["pal"])
        else:
            _want(plan, sym[ps], name, tiles=g["pic"], cols=8, pal=None)
            _want(plan, sym[pl], name, pal=g["pal"])
    # pictures the hack added: registered as new constants, one PNG each (the palette lives in the PNG)
    new_ids = [pid for pid, g in gfx.items() if (pid >= FRLG_TRAINER_PICS or str(pid) not in TABLES["trainer_pic"]) and pid > 0 and "pic" in g and "pal" in g]
    rep["new_trainer_pics"] = register_trainer_pics(tree, new_ids, dry_run)
    for pid in new_ids:
        _want(plan, f"{NEW_PIC_DIR}/upc_{pid}.png", new_pic_constant(pid), tiles=gfx[pid]["pic"], cols=8, pal=gfx[pid]["pal"])
    plan = {k: v for k, v in plan.items() if v.get("tiles") is not None or v.get("pal") is not None or v.get("conflict")}
    diff = _apply_plan(tree, plan, rep, "trainer", dry_run)
    rep["differences"] = {k.replace("trainer_", ""): v for k, v in diff.items()}
    rep["trainer_pics_matched"] = seen
    return _summarise(rep)


def export_item_graphics(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Item icons (24x24) and their palettes into the files `src/data/graphics/items.h` names."""
    tree = Path(tree)
    gfx = firered_gfx.read_item_icons(rom, max(firered_gfx.ITEM_ICON_ENTRIES, firered.item_count(rom)))
    sym = _symbol_paths(tree / "src/data/graphics/items.h")
    items = (tree / "src/data/items.h").read_text()
    al = aliases(tree, "items.h", "ITEM_")
    rep: dict = {"not_in_tree": [], "no_file": []}
    plan: dict[str, dict] = {}
    seen = 0
    for iid, g in gfx.items():
        name = TABLES["items"].get(str(iid))
        if not name or name == "ITEM_NONE" or second_item(iid):
            continue
        name = al.get(name, name)
        m = re.search(r"\[" + name + r"\]\s*=\s*\{.*?\.iconPic\s*=\s*(\w+),\s*\.iconPalette\s*=\s*(\w+),", items, re.S)
        if not m:
            rep["not_in_tree"].append(name)
            continue
        if m[1] not in sym or m[2] not in sym or "icon" not in g or "pal" not in g:
            rep["no_file"].append(name)
            continue
        seen += 1
        _want(plan, sym[m[1]], name, tiles=g["icon"], cols=3, pal=None)
        _want(plan, sym[m[2]], name, pal=g["pal"])
    diff = _apply_plan(tree, plan, rep, "item", dry_run)
    rep["differences"] = {k.replace("item_", ""): v for k, v in diff.items()}
    rep["items_matched"] = seen
    rep["not_in_tree"] = rep["not_in_tree"][:20]
    rep["no_file"] = rep["no_file"][:20]
    return _summarise(rep)


def _object_tree_maps(tree: Path) -> dict:
    """The expansion's object event wiring, by name: graphics constant -> info name; info -> (palette tag, pic table, w, h);
    pic table -> [(pic symbol, frame width in tiles, frame height in tiles, frame number)] in order; pic symbol -> .png path
    (only pictures built from one PNG); palette tag -> .pal path."""
    d = tree / "src/data/object_events"
    ptrs = {m[1]: m[2] for m in re.finditer(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&(gObjectEventGraphicsInfo_\w+)", (d / "object_event_graphics_info_pointers.h").read_text())}
    info = {}
    for m in re.finditer(r"const struct ObjectEventGraphicsInfo (gObjectEventGraphicsInfo_\w+)\s*=\s*\{(.*?)\n\};", (d / "object_event_graphics_info.h").read_text(), re.S):
        body = m[2]
        tag, pics = re.search(r"\.paletteTag\s*=\s*(\w+)", body), re.search(r"\.images\s*=\s*(\w+)", body)
        w, h = re.search(r"\.width\s*=\s*(\d+)", body), re.search(r"\.height\s*=\s*(\d+)", body)
        if tag and pics and w and h:
            info[m[1]] = (tag[1], pics[1], int(w[1]), int(h[1]))
    tables = {}
    for m in re.finditer(r"const struct SpriteFrameImage (sPicTable_\w+)\[\]\s*=\s*\{(.*?)\n\};", (d / "object_event_pic_tables.h").read_text(), re.S):
        tables[m[1]] = [(e[0], int(e[1]), int(e[2]), int(e[3] or -1)) for e in re.findall(r"overworld_(?:frame|ascending_frames)\((\w+),\s*(\d+),\s*(\d+)(?:,\s*(\d+))?\)", m[2])]
    g = (d / "object_event_graphics.h").read_text()
    pics = {m[1]: m[2] for m in re.finditer(r"\b(gObjectEventPic_\w+)\[\]\s*=\s*INCGFX_U(?:16|32)\(\"(graphics/[^\"]+\.png)\"", g)}
    pals = {m[1]: m[2] for m in re.finditer(r"\b(gObjectEventPal_\w+)\[\]\s*=\s*INCGFX_U16\(\"(graphics/[^\"]+\.pal)\"", g)}
    mv = (tree / "src/event_object_movement.c").read_text()
    tagpal = {m[2]: pals[m[1]] for m in re.finditer(r"\{\s*(gObjectEventPal_\w+)\s*,\s*(OBJ_EVENT_PAL_TAG_\w+)\s*\}", mv) if m[1] in pals}
    return {"ptrs": ptrs, "info": info, "tables": tables, "pics": pics, "tagpal": tagpal}


def _put_frame(tiles: bytearray, cols: int, f: int, tw: int, th: int, frame: bytes) -> None:
    """Write frame number f (tw x th tiles in row order) into a sheet of `cols` tiles per row, frames side by side."""
    for ty in range(th):
        for tx in range(tw):
            o = (ty * cols + f * tw + tx) * 32
            tiles[o:o + 32] = frame[(ty * tw + tx) * 32:(ty * tw + tx + 1) * 32]


def export_object_graphics(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Overworld sprite frames and the palettes of their tags, by the graphics constant's name. The ROM's pic table entry j is
    the tree's pic table entry j (the expansion's FRLG tables follow FireRed's); each entry names a sheet and a frame in it.
    A graphic is carried only if the two tables have the same number of frames and the same frame size, and the sheet
    PNG exists with a whole number of frames in one row."""
    tree = Path(tree)
    names = json.loads((Path(__file__).parent / "data" / "frlg_objgfx.json").read_text())
    gfx = firered_gfx.read_object_graphics(rom)
    m = _object_tree_maps(tree)
    rep: dict = {"not_in_tree": [], "no_file": [], "frame_mismatch": []}
    frames: dict[str, dict[int, tuple[bytes, int, int, str]]] = {}
    pals: dict[str, tuple[bytes, str]] = {}
    conflicts: set[str] = set()
    seen = 0
    for gid, g in gfx.items():
        const = names["gfx"].get(str(gid))
        if const and const + "_FRLG" in m["ptrs"]:  # the expansion marks the FireRed graphics that share a name with Emerald's
            const += "_FRLG"
        if not const or const not in m["ptrs"]:
            if const:
                rep["not_in_tree"].append(const)
            continue
        tag, table, w, h = m["info"].get(m["ptrs"][const], (None,) * 4)
        entries = m["tables"].get(table)
        if entries and len(entries) == 1 and entries[0][3] == -1:  # "ascending frames": the sheet's frames in order, as many as the ROM has
            if any(b != g["pics"][0] + i * g["size"] for i, b in enumerate(g["pics"])):
                entries = None
            else:
                entries = [(entries[0][0], entries[0][1], entries[0][2], i) for i in range(len(g["pics"]))]
        if not entries or len(entries) != len(g["pics"]) or (g["w"], g["h"]) != (w, h):
            rep["frame_mismatch"].append(const)
            continue
        if any(e[0] not in m["pics"] or not (tree / m["pics"][e[0]]).exists() or (e[1] * 8, e[2] * 8) != (w, h) for e in entries):
            rep["no_file"].append(const)
            continue
        seen += 1
        for (sym, tw, th, k), ptr in zip(entries, g["pics"]):
            rel = m["pics"][sym]
            fr = rom.raw(ptr, g["size"])
            old = frames.setdefault(rel, {}).get(k)
            if old is not None and old[0] != fr:
                conflicts.add(rel)
                old[3].append(const)
                continue
            frames[rel][k] = (fr, tw, th, [const])
        pf = m["tagpal"].get(tag)
        if pf and "pal" in g:
            if pf in pals and pals[pf][0] != g["pal"]:
                conflicts.add(pf)
            pals.setdefault(pf, (g["pal"], const))
    plan: dict[str, dict] = {}
    for rel, fs in frames.items():
        if rel in conflicts:
            rep.setdefault("conflicts", []).append(f"{rel}: {', '.join(sorted({c for v in fs.values() for c in v[3]}))}")
            continue
        try:
            pw, ph, _, _ = read_png((tree / rel).read_bytes())
            tiles = bytearray(png_to_tiles((tree / rel).read_bytes()))
        except (ValueError, zlib.error, struct.error):
            rep["no_file"].append(rel)
            continue
        cols = pw // 8
        ok = True
        for k, (fr, tw, th, who) in fs.items():
            if ph != th * 8 or pw % (tw * 8) or (k + 1) * tw > cols:
                rep["frame_mismatch"].append(f"{rel} frame {k}")
                ok = False
                break
            _put_frame(tiles, cols, k, tw, th, fr)
        if ok:
            plan[rel] = {"who": sorted({c for v in fs.values() for c in v[3]}), "tiles": bytes(tiles), "cols": cols, "pal": None}
    for rel, (pal, who) in pals.items():
        if rel in conflicts:
            rep.setdefault("conflicts", []).append(f"{rel}: palette differs between tags that share it")
            continue
        plan[rel] = {"who": [who], "pal": pal}
    diff = _apply_plan(tree, plan, rep, "object", dry_run)
    rep["differences"] = {k.replace("object_", ""): v for k, v in diff.items()}
    rep["graphics_matched"] = seen
    rep["not_in_tree"] = rep["not_in_tree"][:20]
    rep["no_file"] = rep["no_file"][:20]
    rep["frame_mismatch"] = rep["frame_mismatch"][:20]
    return _summarise(rep)


COORD_FIELDS = (("front", 0, "frontPicSize"), ("front", 1, "frontPicYOffset"), ("back", 0, "backPicSize"), ("back", 1, "backPicYOffset"))


def export_pic_coords(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Where the front and back pictures sit: `frontPicSize`, `frontPicYOffset`, `backPicSize`, `backPicYOffset` from the ROM's
    coordinate tables. The whole expression is replaced (the expansion picks a value by `P_GBA_STYLE_SPECIES_GFX`; the ROM's
    value is written for both), so the result does not depend on the setting."""
    tree = Path(tree)
    co = firered_gfx.read_pic_coords(rom, firered.species_count(rom) - 1)
    al = aliases(tree, "species.h", "SPECIES_")
    by_name = {}
    for sid, c in co.items():
        n = TABLES["species"].get(str(sid))
        if n and n != "SPECIES_NONE" and (sid in species_names.RENUMBERED or not 252 <= sid <= 276):
            by_name.setdefault(al.get(n, n), c)
    diff: dict[str, list[str]] = {}
    seen = set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out_t, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            c = by_name.get(name)
            if c is None:
                continue
            seen.add(name)
            body = text[a:b]
            for which, i, field in COORD_FIELDS:
                v = c[which][i]
                want = f"MON_COORDS_SIZE({(v >> 4) * 8}, {(v & 15) * 8})" if i == 0 else str(v)
                pat = re.compile(r"^( {1,8}\." + field + r"\s*=\s*)(.*?)(,[ \t]*)$", re.M)
                if any(m[2].strip() != want for m in pat.finditer(body)):
                    diff.setdefault(field, []).append(name)
                    body = pat.sub(lambda m: m[1] + want + m[3], body)
            out_t.append(text[pos:a] + body)
            pos = b
        out_t.append(text[pos:])
        if not dry_run and "".join(out_t) != text:
            f.write_text("".join(out_t))
    return _summarise({"differences": diff, "species_matched": len(seen)})


# ---- trainer back pictures (the player's sprite in battle, the Pokedude, the Old Man) ----------------------------------
BACK_PICS = ((0, "red", 0x2800), (1, "leaf", 0x2800), (2, "brendan_rs", 0x2000), (3, "may_rs", 0x2000),
             (4, "pokedude", 0x2000), (5, "old_man", 0x2000))
BACK_DIR = "graphics/trainers/back_pics"


def read_own_back_frames(rom: Rom) -> dict[int, dict]:
    """A CFRU hack draws trainer backs from a table of its own, one {pointer, 0x800} for each frame, and has more than FireRed's six
    (partners). FireRed's table keeps the old pictures, which do not go with the new palettes. Each palette follows its picture:
    index -> {pic (all frames), pal}."""
    from .export_rules import table_offset
    from .export_tilesets import lz77_decompress
    pals = table_offset(rom, "gTrainerBackPicPaletteTable")
    if pals < 0x700000:
        return {}
    d, out = rom.data, {}
    for i in range(64):
        at = rom.ptr_at(pals + 8 * i)
        if at is None or rom.u16(pals + 8 * i + 4) != i or at < 0x700000 or at + 32 > rom.size:
            break
        first = 0
        for n in (4, 5, 3, 2, 1):              # is the frame `n` before the palette in a frame table?
            k = d.find((0x08000000 + at - 0x800 * n).to_bytes(4, "little") + b"\x00\x08\x00\x00", 0x700000)
            if k >= 0 and k % 4 == 0:
                first = max(first, n)
        if not first:
            continue
        pal = rom.raw(at, 32)
        if pal[:4] == b"\x10\x20\x00\x00":
            try:
                pal = lz77_decompress(rom.data, at)
            except ValueError:
                continue
        out[i] = {"pic": rom.raw(at - 0x800 * first, 0x800 * first), "pal": bytes(pal[:32])}
    return out


def read_trainer_back_pictures(rom: Rom) -> dict[int, dict]:
    """index (0 Red, 1 Leaf, 2 RS Brendan, 3 RS May, 4 Pokedude, 5 Old Man) -> {pic (all frames, 4bpp tiles), pal (32 bytes)}.
    The picture table is `{ptr, size, tag}` and the palette table `{ptr, tag}`, found through the code that uses them."""
    from .export_rules import table_offset
    from .export_tilesets import lz77_decompress
    pics, pals = table_offset(rom, "gTrainerBackPicTable"), table_offset(rom, "gTrainerBackPicPaletteTable")
    out: dict[int, dict] = {}
    own = read_own_back_frames(rom)

    def blob(off: int | None, size: int) -> bytes | None:
        """Retail keeps these uncompressed; a hack may compress them (a 0x10 header whose length is the size)."""
        if off is None or off + size > rom.size:
            return None
        if rom.u8(off) == 0x10 and rom.u32(off) >> 8 == size:
            try:
                d = lz77_decompress(rom.data, off)
            except ValueError:
                return None
            return d if len(d) == size else None
        return rom.raw(off, size)

    for i, _, size in BACK_PICS:
        g: dict = {}
        if i in own:
            out[i] = {k: v for k, v in own[i].items() if k == "pal" or len(v) in (0x2000, 0x2800)}
            continue
        if rom.u16(pics + 8 * i + 4) == size:  # the table's own size field: a hack with more or fewer frames changes it
            d = blob(rom.ptr_at(pics + 8 * i), size)
            if d is not None:
                g["pic"] = d
        q = blob(rom.ptr_at(pals + 8 * i), 32)
        if q is not None:
            g["pal"] = q
        out[i] = g
    return out


BACK_ANIMS_WORD = 0x3F8A4      # FireRed 1.0: where the code keeps the address of the table of back animations


def back_anims(rom: Rom, i: int, size: int) -> str:
    """Which of the expansion's throws goes with back picture `i`: the hack's own animation table says which frame stands still (the first,
    or as in Hoenn the last) and how many the throw has. By the number of frames alone when the table cannot be read."""
    guess = "sBackAnims_Kanto" if size > 0x2000 else "sBackAnims_Hoenn"
    if rom.game_code != "BPRE" or rom.revision or i > 63:
        return guess
    table = rom.ptr_at(BACK_ANIMS_WORD)
    row = rom.ptr_at(table + 4 * i) if table else None
    still, throw = (rom.ptr_at(row), rom.ptr_at(row + 4)) if row else (None, None)
    if still is None or throw is None or rom.u16(still) > 4:
        return guess
    n = next((k for k in range(8) if rom.u16(throw + 4 * k) > 4), 8)
    if size > 0x2000 and n >= 5:
        return "sBackAnims_Kanto"
    return "sBackAnims_Hoenn" if rom.u16(still) == 3 else "sBackAnims_OldManPokedude" if size <= 0x2000 else guess


def new_back_constant(i: int) -> str:
    return f"TRAINER_PIC_UPC_BACK_{i}"


def register_back_pictures(rom: Rom, tree: Path, ids: list[int], own: dict | None = None) -> list[int]:
    """Backs that go with no trainer picture (a partner's, picked by a script): a trainer picture each, with FireRed's Red in front."""
    tree = Path(tree)
    own = own if own is not None else {i: g for i, g in read_own_back_frames(rom).items() if i in ids and len(g["pic"]) >= 0x2000}
    consts, gfx = tree / "include/constants/trainers.h", tree / "src/data/graphics/trainers.h"
    ct, gt = consts.read_text(), gfx.read_text()
    marker = "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] ="
    todo = [i for i in sorted(own) if new_back_constant(i) not in ct]
    if not todo or marker not in gt or not gt.rstrip().endswith("};"):
        return sorted(own) if not todo else []
    plan: dict[str, dict] = {}
    for i in todo:
        _want(plan, f"{BACK_DIR}/upc_{i}.png", f"upc_{i}", tiles=own[i]["pic"], cols=8, pal=own[i]["pal"])
    _apply_plan(tree, plan, {}, "back", False)
    ct = ct.replace("    TRAINER_PIC_COUNT,", "".join(f"    {new_back_constant(i)},\n" for i in todo) + "    TRAINER_PIC_COUNT,", 1)
    decls = "".join(f'const u8 gTrainerBackPic_Upc{i}[] = INCGFX_U8("{BACK_DIR}/upc_{i}.png", ".4bpp");\n'
                    f'const u16 gTrainerBackPicPalette_Upc{i}[] = INCGFX_U16("{BACK_DIR}/upc_{i}.png", ".gbapal");\n\n' for i in todo)
    rows = "".join(f"    [{new_back_constant(i)}] =\n    {{\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Red, gTrainerPalette_Red),\n"
                   f"        .backPic = TRAINER_BACK_PIC(4, gTrainerBackPic_Upc{i}, gTrainerBackPicPalette_Upc{i}, "
                   f"{back_anims(rom, i, len(own[i]['pic']))}),\n    }},\n" for i in todo)
    consts.write_text(ct)
    gfx.write_text(gt.replace(marker, decls + marker, 1).rstrip()[:-2] + rows + "};\n")
    return sorted(own)


# Ash Gray's hook where a battle copies the player's frames: `if (n = VarGet(var)) frame = table[n][frame]`, and the palette that goes with it
OUTFIT_BACK = bytes.fromhex("051c1048 00f01bf8 002816d0 0f494301 c000c018 e4000c19 04192368 002b")


def read_outfit_backs(rom: Rom) -> tuple[int, dict[int, dict]] | None:
    """(the variable, {what it holds: {pic, pal}}): how the player looks from behind in another outfit."""
    k = rom.data.find(OUTFIT_BACK)
    if k < 0 or k % 4 != 2:
        return None
    pc = lambda at: rom.u32(((at + 4) & ~3) + 4 * rom.u8(at))  # noqa: E731
    var, table, out = pc(k + 2), pc(k + 12), {}
    if not 0x4000 <= var < 0x8000 or not 0x08000000 <= table < 0x08000000 + rom.size:
        return None
    for n in range(1, 16):
        at = table - 0x08000000 + 40 * n
        rows = [(rom.ptr_at(at + 8 * i), rom.ptr_at(at + 8 * i + 4)) for i in range(5)]
        if any(p is None or q is None or p + 0x800 > rom.size or q + 32 > rom.size for p, q in rows):
            break
        out[n] = {"pic": b"".join(rom.raw(p, 0x800) for p, _ in rows), "pal": bytes(rom.raw(rows[0][1], 32))}
    return (var, out) if out else None


def export_outfit_backs(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    found, tree = read_outfit_backs(rom), Path(tree)
    f = tree / "src/battle_controller_player.c"
    if not found or dry_run or not f.exists() or "upc: outfit" in f.read_text():
        return {"outfits": sorted(found[1]) if found else []}
    var, looks = found
    first = {}                                         # two numbers with one look are one picture
    for n, g in looks.items():
        first.setdefault((g["pic"], g["pal"]), n)
    ids = register_back_pictures(rom, tree, [], {OUTFIT_FROM + n: g for n, g in looks.items() if first[g["pic"], g["pal"]] == n})
    old = "        trainerPicId = GetPlayerTrainerPic(gSaveBlock2Ptr->playerGender, GAME_VERSION);\n\n    return trainerPicId;\n"
    t = f.read_text()
    if not ids or t.count(old) != 1:
        return {"outfits": [], "problem": "no place for them"}
    cases = "".join(f"    case {n}: return {new_back_constant(OUTFIT_FROM + first[g['pic'], g['pal']])};\n" for n, g in looks.items())
    t = t.replace(old, old.replace("\n\n    return", f"\n\n    switch (VarGet(0x{var:X})) // upc: outfit\n    {{\n{cases}    }}\n    return"))
    if '#include "event_data.h"' not in t:
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n', 1)
    f.write_text(t)
    return {"outfits": sorted(looks)}


OUTFIT_FROM = 100                                      # their numbers among the new back pictures


def export_trainer_back_pictures(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """The player's, Pokedude's and Old Man's back pictures and palettes into graphics/trainers/back_pics/. A picture the hack
    gives a different number of frames (so a different size) is left alone and reported."""
    tree = Path(tree)
    gfx = read_trainer_back_pictures(rom)
    rep: dict = {"not_in_tree": [], "bad_size": []}
    plan: dict[str, dict] = {}
    for i, name, size in BACK_PICS:
        rel = f"{BACK_DIR}/{name}.png"
        g = gfx.get(i, {})
        if not (tree / rel).exists():
            rep["not_in_tree"].append(rel)
            continue
        if "pic" not in g:
            rep["bad_size"].append(f"{name}: not a {size:#x} byte picture")
            continue
        # only what differs from retail: the expansion's own palettes and pictures for Red and Leaf are not FireRed's
        van = SLOTS.get(literals.version_key(rom), {}).get("back_pics", {}).get(str(i), {})
        same = lambda k: hashlib.sha1(g[k]).hexdigest() == van.get(k)  # noqa: E731
        pic = None if same("pic") else g["pic"]
        pal = None if "pal" not in g or same("pal") else g["pal"]
        if pic is None and pal is None:
            continue
        if pic is None:
            pic = _tiles_of(tree, rel)
        elif not dry_run:      # four frames where FireRed has five, or another frame that stands still
            t = tree / "src/data/graphics/trainers.h"
            sym = "gTrainerBackPic_" + {0: "Red", 1: "Leaf", 2: "RubySapphireBrendan", 3: "RubySapphireMay", 4: "Pokedude", 5: "OldMan"}[i]
            if t.exists():
                t.write_text(re.sub(rf"(TRAINER_BACK_PIC\(\d+, {sym}, \w+, )\w+\)", rf"\g<1>{back_anims(rom, i, len(pic))})", t.read_text()))
        _want(plan, rel, name, tiles=pic, cols=8, pal=pal)
    diff = _apply_plan(tree, plan, rep, "back", dry_run)
    rep["differences"] = {k.replace("back_", ""): v for k, v in diff.items()}
    return _summarise(rep)
