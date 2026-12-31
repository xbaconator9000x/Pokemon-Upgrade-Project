"""The pictures an Emerald hack redrew. The source names every picture of the game, so there is no list here: what changed is found by name and put into the
file the expansion builds the same name from. Pokemon have two drawings in the expansion (its own and the GBA's); both become the hack's."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from . import resolve_interface as ri
from .emerald_base import Ref
from .export_graphics import bits_to_png
from .export_learnsets import _diff, _finish
from .export_species import _blocks
from .export_tilesets import gba_pal_to_jasc, tiles_to_png

POKEMON = "graphics/pokemon/"
LEFT = ("graphics/battle_interface/healthbox",)              # the expansion puts its boxes together from other pieces


def interface(ref: Ref, tree: Path, dry: bool = False) -> dict:
    rep = ri.resolve_interface(ref.hack.data, ref.base.data, ref.every_name, tree, ref.decomp, dry, (*LEFT, POKEMON), ref.where)
    rep["difference_counts"] = {"pictures": len(rep["written"])}
    rep["not_located"] = len(rep["not_located"])
    return rep


NOW = {"Mrmime": "MrMime", "UnownExclamationMark": "UnownExclamation", "UnownQuestionMark": "UnownQuestion"}      # names the expansion changed
FORMS = {"Castform": ("CastformNormal", "CastformSunny", "CastformRainy", "CastformSnowy"), "Deoxys": ("DeoxysNormal",)}      # one after another in the games


def _by_form(changed: dict[str, bytes]) -> dict[str, bytes]:
    out = {}
    for sym, new in changed.items():
        kind, who = sym.split("_", 1)
        if who not in FORMS:
            out[kind + "_" + NOW.get(who, who)] = new
            continue
        n = 32 if "Palette" in kind else 0x800 if "Pic" in kind else None
        for i, form in enumerate(FORMS[who]):
            part = new if n is None else new[n * i:n * (i + 1)]
            if len(part) == (n or len(new)) and (n or not i):
                out[kind + "_" + form] = part
            elif n == 32 and i:
                out[kind + "_" + form] = new[:32]
    return out


def pokemon(ref: Ref, tree: Path, species, dry: bool = False) -> dict:
    rep: dict = {}
    files: dict[str, list[str]] = {}
    for m in re.finditer(r"\b(gMon\w+)\[\]\s*=\s*INCGFX_\w+\(\"(graphics/[^\"]+)\"", (tree / "src/data/graphics/pokemon.h").read_text()):
        files.setdefault(m[1], []).append(m[2])
    assets = []
    for f in ("src/data/graphics/pokemon.h", "src/anim_mon_front_pics.c", "src/graphics.c"):
        if not (ref.decomp / f).exists():
            continue
        for m in re.finditer(r"\b(gMon(?:FrontPic|BackPic|Palette|ShinyPalette|Icon|Footprint)_\w+)\[\]\s*=\s*INC(?:BIN|GFX)_\w+\(\"([^\"]+)\"(?:,\s*\"([^\"]+)\")?", (ref.decomp / f).read_text()):
            assets.append((m[1], m[3] or m[2]))
    changed = {}
    for sym, path in assets:
        if sym not in ref.at:
            continue
        a, b, lz = ref.at[sym], ref.symbol(sym), path.endswith(".lz")
        try:
            if lz:
                x, y = ri.lz77_decompress(ref.base.data, a), ri.lz77_decompress(ref.hack.data, b)
            else:
                n = {"I": 0x400, "F": 32}["I" if "Icon" in sym else "F"]
                x, y = ref.base.raw(a, n), ref.hack.raw(b, n)
        except (ValueError, IndexError, struct.error) as e:
            rep.setdefault("issues", []).append(f"{sym}: {e}")
            continue
        if x != y or ref.faithful:                                      # all of them: a hack's new pictures next to the expansion's redrawn ones
            changed[sym] = y                                            # look like two games, and FireRed hacks get theirs too
        if x != y:
            _diff(rep, sym.split("_", 1)[0], sym.split("_", 1)[1])
    changed = _by_form(changed)
    for sym, new in sorted(changed.items()):
        who = sym.split("_", 1)[1]
        if sym not in files:
            rep.setdefault("not_in_tree", []).append(sym)
            continue
        if dry:
            continue
        look = changed.get("gMonPalette_" + who)
        if look is None and who.startswith("Unown"):
            look = ri.lz77_decompress(ref.hack.data, ref.symbol("gMonPalette_Unown"))
        if look is None and "gMonPalette_" + who in ref.at:
            look = ri.lz77_decompress(ref.hack.data, ref.symbol("gMonPalette_" + who))
        for rel in files[sym] + (files.get(sym + "F", []) if ref.faithful else []):       # the games have one picture for both sexes
            out = tree / rel
            if "Palette" in sym:
                out.write_text(gba_pal_to_jasc(new[:32]), newline="")
            elif "Footprint" in sym:
                out.write_bytes(bits_to_png(new))
            elif "Icon" in sym:
                out.write_bytes(tiles_to_png(new, None, 4))
            else:
                pic = new[:0x1000] if "Front" in sym else new[:0x800]
                if "Front" in sym and len(pic) < 0x1000:
                    pic = pic[:0x800] * 2                               # one drawing: it stands still
                out.write_bytes(tiles_to_png(pic, look[:32] if look else None, 8))
    places(ref, tree, species, rep, dry)
    return _finish(rep)


def places(ref: Ref, tree: Path, species, rep: dict, dry: bool) -> None:
    """How high a Pokemon stands in battle, how big its picture is and which colours its icon has."""
    want: dict[str, dict[str, str]] = {}
    changed = set()                                                   # by the hack; the rest is what the game always had
    size = lambda v: f"MON_COORDS_SIZE({(v >> 4) * 8}, {(v & 15) * 8})"
    for s in range(1, 412):
        n = species(s)
        if not n:
            continue
        d = {}
        for sym, field, off in (("gMonFrontPicCoords", "frontPic", 0), ("gMonBackPicCoords", "backPic", 0)):
            a, b = ref.base.raw(ref.at[sym] + 4 * s, 2), ref.hack.raw(ref.symbol(sym) + 4 * s, 2)
            changed |= {(n, field + k) for k, x, y in (("Size", a[0], b[0]), ("YOffset", a[1], b[1])) if x != y}
            if a[0] != b[0] or ref.faithful:
                d[field + "Size"] = size(b[0])
            if a[1] != b[1] or ref.faithful:
                d[field + "YOffset"] = str(b[1])
        for sym, field in (("gEnemyMonElevation", "enemyMonElevation"), ("gMonIconPaletteIndices", "iconPalIndex")):
            a, b = ref.base.u8(ref.at[sym] + s), ref.hack.u8(ref.symbol(sym) + s)
            if a != b:
                changed.add((n, field))
            if a != b or ref.faithful:
                d[field] = str(b)
        if d:
            want[n] = d
    if not want:
        return
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        t, out, pos = f.read_text(), [], 0
        for n, a, b in _blocks(t, "SPECIES_"):
            if n not in want:
                continue
            body = t[a:b]
            both = ("frontPicSize", "frontPicYOffset", "backPicSize", "backPicYOffset", "iconPalIndex") if ref.faithful else ()
            for field, v in [*want[n].items(), *((k + "Female", want[n][k]) for k in both if k in want[n])]:
                new = re.sub(rf"(\.{field}\s*=\s*)[^\n]*?,(\s*(?://[^\n]*)?)$", lambda m: f"{m[1]}{v},{m[2]}", body, flags=re.M)
                if new != body and (n, field) in changed:
                    _diff(rep, field, n)
                body = new
            out.append(t[pos:a] + body)
            pos = b
        out.append(t[pos:])
        if not dry and "".join(out) != t:
            f.write_text("".join(out))
