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

import re
import struct
import zlib
from pathlib import Path

from . import firered_gfx
from .export_species import TABLES, _blocks, _set, _summarise, aliases, config_values
from .export_tilesets import _chunk, gba_pal_to_jasc, jasc_to_gba_pal, png_to_tiles, read_png, tiles_to_png
from .rom import Rom

KINDS = ("front", "back", "pal", "shiny", "icon", "icon_pal", "footprint")
SYMBOLS = {"front": "frontPic", "back": "backPic", "pal": "palette", "shiny": "shinyPalette", "icon": "iconSprite", "footprint": "footprint"}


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
    gfx = firered_gfx.read_species_graphics(rom)
    icon_pals = firered_gfx.read_icon_palettes(rom)
    al = aliases(tree, "species.h", "SPECIES_")
    paths = _paths(tree)
    rep: dict = {"not_in_tree": [], "no_file": {}}
    diff: dict[str, list[str]] = {}
    by_name = {}
    for sid, g in gfx.items():
        n = TABLES["species"].get(str(sid))
        if n and n != "SPECIES_NONE" and not 252 <= sid <= 276:  # the old Unown placeholder slots have no species of their own
            by_name[al.get(n, n)] = g
    seen = set()
    for name, g in by_name.items():
        if name not in paths:
            rep["not_in_tree"].append(name)
            continue
        seen.add(name)
        pal = icon_pals[g["icon_pal"]] if g.get("icon_pal", 3) < len(icon_pals) else None
        for kind in ("front", "back", "pal", "shiny", "icon", "footprint"):
            if kind not in g:
                continue
            files = paths[name].get(kind)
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
                    pp = _pal_of(tree, (paths[name].get("pal") or [""])[0]) or g.get("pal")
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
