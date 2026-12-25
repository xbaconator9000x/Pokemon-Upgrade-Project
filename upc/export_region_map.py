"""Region map layout: which map section sits in each square of the Town Map.

ROM side. FireRed keeps one grid per region (Kanto, Sevii 1-3, Sevii 4-5, Sevii 6-7), each `u8 [2][15][22]` (map layer,
dungeon layer) of map section ids, and the code loads each grid's address directly. A grid is found by structure: a
word in the ROM points at it, every byte is a Kanto/Sevii section id (88 to 197, 197 being MAPSEC_NONE), most squares
are empty and a few different sections appear. A repointed grid is therefore followed to its new home.

Tree side. The expansion keeps the map layer only, one `[MAP_HEIGHT][MAP_WIDTH]` initialiser of `MAPSEC_*` names per
region under `src/data/region_map/`, 28 columns wide (Emerald's width) with FireRed's 22 on the left. Arrays that are mostly not Kanto/Sevii sections (the Hoenn map) are ignored. Each
ROM grid is paired with the tree grid its map layer most resembles, and only squares that differ are rewritten, so
formatting and comments stay. Anything that cannot be paired without guessing is reported, not written. The ROM's
dungeon layer has no grid in the tree; its squares are listed in the report.
"""

from __future__ import annotations

import re
from pathlib import Path

from .export_learnsets import _diff, _finish
from .export_maps import T as MT, _mapsec_ids
from .rom import ROM_BASE, Rom, RomError

LAYERS, HEIGHT, WIDTH = 2, 15, 22
GRID_SIZE = LAYERS * HEIGHT * WIDTH
FIRST_ID, NONE_ID = 88, 197
MAP_SIZE = HEIGHT * WIDTH
MIN_SCORE = 0.3  # how alike a ROM grid and a tree grid must be to count as the same region
_VALID_BYTES = bytes(range(FIRST_ID, NONE_ID + 1))


def _looks_like_grid(b: bytes) -> bool:
    if len(b) != GRID_SIZE:
        return False
    empty = b.count(NONE_ID)
    return GRID_SIZE // 2 <= empty <= GRID_SIZE - 3 and not b.translate(None, _VALID_BYTES) and len(set(b) - {NONE_ID}) >= 3


def find_grids(rom: Rom) -> dict[int, bytes]:
    """offset -> the 660 bytes of every referenced region map grid."""
    out: dict[int, bytes] = {}
    data = rom.data
    for o in range(0, len(data) - 3, 4):
        if data[o + 3] not in (8, 9):
            continue
        p = int.from_bytes(data[o:o + 4], "little") - ROM_BASE
        if 0 <= p <= len(data) - GRID_SIZE and p not in out and _looks_like_grid(data[p:p + GRID_SIZE]):
            out[p] = data[p:p + GRID_SIZE]
    if not out:
        raise RomError("could not find region map layout grids")
    for p in out:
        rom.ledger.claim(p, GRID_SIZE, "region_map_layout")
    return dict(sorted(out.items()))


def section_name(v: int) -> str | None:
    return "MAPSEC_NONE" if v == NONE_ID else MT["mapsec"].get(str(v))


# ---- the tree's C initialisers -------------------------------------------------------------------------------------
_DECL = re.compile(r"\b(\w+)\s*(?:\[[^\]\[;{}]*\]\s*){2}=\s*\{")
_TOKEN = re.compile(r"\{|\}|,|\[\s*\w+\s*\]\s*=|\w+|\S")


def _blank_comments(s: str) -> str:
    return re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m[0]), s, flags=re.S)


def _parse(tokens, depth: int = 0) -> list:
    """The inside of a brace as a list. Leaves are (name, start, end)."""
    items: list = []
    for m in tokens:
        t = m[0]
        if t == "}":
            return items
        if t == "{" and depth == 0:
            items.append(_parse(tokens, 1))
        elif depth == 1 and t.startswith("MAPSEC_"):
            items.append((t, m.start(), m.end()))
        elif t != ",":
            raise ValueError(f"unexpected {t!r}")
    raise ValueError("unterminated initialiser")


def _is_frlg(names: list[str]) -> bool:
    ours = {MT["mapsec"].get(str(v)) for v in range(FIRST_ID, NONE_ID)}
    used = [n for n in names if n != "MAPSEC_NONE"]
    return bool(used) and 2 * sum(n in ours for n in used) > len(used)


def tree_grids(tree: Path) -> tuple[list[dict], list[str]]:
    """Every Kanto/Sevii layout grid in the tree, plus the names of arrays of map sections that could not be read."""
    tree = Path(tree)
    files = sorted((tree / "src/data/region_map").rglob("*.h"))
    grids, unread = [], []
    for f in files:
        src = _blank_comments(f.read_text())
        for d in _DECL.finditer(src):
            body = src[d.end():src.find(";", d.end())]
            try:
                rows = _parse(_TOKEN.finditer(src, d.end()))
                widths = {len(r) for r in rows}
                if len(rows) != HEIGHT or len(widths) != 1 or min(widths) < WIDTH:
                    raise ValueError(f"{len(rows)} rows of {sorted(widths)} squares, expected {HEIGHT} of at least {WIDTH}")
            except (ValueError, TypeError) as e:
                if _is_frlg(re.findall(r"MAPSEC_\w+", body)):
                    unread.append(f"{f.relative_to(tree)}: {d[1]} ({e})")
                continue
            cells = [c for row in rows for c in row[:WIDTH]]  # the ROM's map is the left 22 columns
            if _is_frlg([c[0] for c in cells]):
                grids.append({"path": f, "symbol": d[1], "cells": cells})
    return grids, unread


# ---- pairing and writing -------------------------------------------------------------------------------------------
def similarity(rom_names: list, tree_names: list[str]) -> float:
    """The better of: share of occupied squares that agree, and share of section names both grids use."""
    used = [(a, b) for a, b in zip(rom_names, tree_names) if a != "MAPSEC_NONE" or b != "MAPSEC_NONE"]
    squares = sum(a == b for a, b in used) / len(used) if used else 0.0
    sa, sb = set(rom_names) - {"MAPSEC_NONE", None}, set(tree_names) - {"MAPSEC_NONE"}
    names = len(sa & sb) / len(sa | sb) if sa | sb else 0.0
    return max(squares, names)


def pair_grids(found: dict[int, bytes], grids: list[dict]) -> tuple[dict[int, int], list[str]]:
    """tree grid index -> ROM offset. A tree grid with several plausible ROM grids is only paired when one of them is
    clearly a different region's; two live candidates for one region are reported."""
    names = {p: [section_name(v) for v in b[:MAP_SIZE]] for p, b in found.items()}
    scores = {(i, p): similarity(names[p], [c[0] for c in g["cells"]]) for i, g in enumerate(grids) for p in found}
    best: dict[int, list[int]] = {}
    for p in found:  # every ROM grid belongs to at most one region: the one it resembles most
        if grids:
            i = max(range(len(grids)), key=lambda i: scores[i, p])
            if scores[i, p] >= MIN_SCORE:
                best.setdefault(i, []).append(p)
    pairs, problems = {}, []
    for i, g in enumerate(grids):
        c = best.get(i, [])
        if len({found[p][:MAP_SIZE] for p in c}) == 1:
            pairs[i] = c[0]
        elif c:
            problems.append(f"{g['symbol']}: several ROM grids look like it ({', '.join(f'0x{p:x}' for p in c)})")
        else:
            problems.append(f"{g['symbol']}: no ROM grid looks like it")
    taken = {p for c in best.values() for p in c}
    problems += [f"ROM grid at 0x{p:x}: no matching region in the tree" for p in found if p not in taken]
    return pairs, problems


def export_region_map(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    rep: dict = {"unmapped": [], "conflicts": []}
    grids, unread = tree_grids(tree)
    if unread:
        rep["unparsed"] = unread
    if not grids:
        rep["conflicts"].append("the tree has no region map layout grid this exporter can read; nothing written")
        return _finish(rep)
    found = find_grids(rom)
    pairs, problems = pair_grids(found, grids)
    rep["conflicts"] += problems
    rep["regions"] = {grids[i]["symbol"]: f"0x{p:x}" for i, p in pairs.items()}
    defined = _mapsec_ids(tree)
    edits: dict[Path, list] = {}
    moved: set[str] = set()
    for i, p in pairs.items():
        g = grids[i]
        for n, v in enumerate(found[p][MAP_SIZE:]):
            if v != NONE_ID:
                rep.setdefault("dungeon_layer", []).append(f"{g['symbol']} ({n % WIDTH},{n // WIDTH}) {section_name(v) or v}")
        for n, (v, (old, start, end)) in enumerate(zip(found[p][:MAP_SIZE], g["cells"])):
            new = section_name(v)
            where = f"{g['symbol']} ({n % WIDTH},{n // WIDTH})"
            if new is None or (defined and new != "MAPSEC_NONE" and new not in defined):
                rep["unmapped"].append(f"{where}: section {v}")
                continue
            if new == old:
                continue
            _diff(rep, "region_map_square", f"{where} {old} -> {new}")
            moved |= {old, new} - {"MAPSEC_NONE"}
            edits.setdefault(g["path"], []).append((start, end, new))
    if moved:  # their entries in region_map_sections.json (x, y, width, height) are not rewritten
        rep["check_positions"] = sorted(moved)
    if not dry_run:
        for path, changes in edits.items():
            text = path.read_text()
            for start, end, new in sorted(changes, reverse=True):
                text = text[:start] + new + text[end:]
            path.write_text(text)
    return _finish(rep)


# FireRed's sections 155 to 158 (unused islands) are gone from the expansion. Hacks give them names and maps: Mt. Silver, Olivine City, Crystal Peak
DROPPED = {155: "MAPSEC_SEVII_ISLE_6", 156: "MAPSEC_SEVII_ISLE_7", 157: "MAPSEC_SEVII_ISLE_8", 158: "MAPSEC_SEVII_ISLE_9"}


def add_sections(rom: Rom, tree: Path, used: set[int], dry_run: bool = False) -> list[str]:
    """Put the dropped sections back when a map of the hack is in one, before the maps are written."""
    import json
    from .firered_data import read_mapsec_names
    f = Path(tree) / "src/data/region_map/region_map_sections.json"
    if not f.exists():
        return []
    data = json.loads(f.read_text())
    rows = data["map_sections"]
    have = [r["id"] for r in rows]
    if "MAPSEC_SPECIAL_AREA" not in have or not used & set(DROPPED):
        return []
    names, new = read_mapsec_names(rom), []
    for i, c in DROPPED.items():
        if c not in have:
            new.append({"id": c, "name": names.get(i, ""), "x": 0, "y": 0, "width": 1, "height": 1})
    at = have.index("MAPSEC_SPECIAL_AREA")         # still between Pallet Town and the last Kanto section
    rows[at:at] = new
    if new and not dry_run:
        f.write_text(json.dumps(data, indent=2) + "\n")
    return [r["id"] for r in new]
