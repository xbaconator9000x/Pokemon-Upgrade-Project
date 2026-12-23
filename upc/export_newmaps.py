"""Maps a hack adds (a map the FireRed decomp does not have), registered so the normal map and script exporters write them.

The map exporter names every map through upc/data/frlg_maps.json. A hack's new map has no entry, so this module makes one:
a generated name and constant, a layout entry, and one new map group in the expansion that holds all of them. The numbers a
hack uses (group and number) are not kept: the expansion renumbers its groups, and everything refers to maps by constant.
Tilesets are named by matching the layout's tileset pointer to a vanilla layout's; a tileset the hack made itself has no
counterpart yet and the layout falls back to a stock pair (reported).
"""

from __future__ import annotations

import json
from pathlib import Path

_DATA = Path(__file__).parent / "data"


def tileset_names(revision: int, game_code: str = "BPRE") -> dict[int, str]:
    """Tileset header offset -> the expansion's name, for retail FireRed of that revision (0 = v1.0, 1 = v1.1) and game code (BPRE FireRed, BPGE LeafGreen). The tables are
    built from each vanilla ROM's own layouts by build_tileset_table; an unknown revision falls back to v1.0 of the same game."""
    f = _DATA / f"frlg_tileset_offsets_{game_code.lower()}_rev{revision}.json"
    if not f.exists():  # an unlisted revision: the same game's v1.0 is the nearest
        f = _DATA / f"frlg_tileset_offsets_{game_code.lower()}_rev0.json"
    if not f.exists():
        f = _DATA / "frlg_tileset_offsets_bpre_rev0.json"
    return {int(k, 16): v for k, v in json.loads(f.read_text()).items()}


def build_tileset_table(rom, maps: dict, T: dict) -> dict[str, str]:
    """Read a vanilla ROM's layouts: every tileset header offset against the name the expansion table gives it."""
    lo = {l["offset"]: l for l in maps["layouts"]}
    tab: dict[str, str] = {}
    for x in maps["maps"]:
        L, l = T["layouts"].get(str(x["layout_id"])), lo.get(x["layout_offset"])
        if not (L and L["exp"] and l):
            continue
        for off, nm in ((l["primary_tileset_offset"], L["exp"]["primary_tileset"]), (l["secondary_tileset_offset"], L["exp"]["secondary_tileset"])):
            if tab.setdefault(hex(off), nm) != nm:
                raise ValueError(f"{hex(off)} is named both {tab[hex(off)]} and {nm}")
    return tab


GROUP = "gMapGroup_UpcHack_Frlg"
GROUP_SIZE = 125


def group_name(k: int) -> str:
    return GROUP if not k else GROUP.replace("UpcHack", f"UpcHack{k + 1}")


FALLBACK_TILESETS = ("gTileset_General_Frlg", "gTileset_GenericBuilding1")


def _is_tileset(rom, off) -> bool:
    from .export_tilesets import read_tileset, decode_tiles
    try:
        t = read_tileset(rom, off)
        if t is None:
            return False
        decode_tiles(rom, t)
        return True
    except Exception:
        return False


def _hx(v) -> str:
    return hex(v) if isinstance(v, int) else "none"


def new_map_name(group: int, num: int) -> str:
    return f"UpcMap{group}_{num}"


def add_layout(lid: int, l: dict, name: str, T: dict, known: dict[int, str], rep: dict, tree: Path, rom=None, dry_run: bool = False) -> None:
    """A layout number the expansion has no name for: LAYOUT_UPC_<number>, with a new tileset where the hack made one."""
    pri, sec = (known.get(l["primary_tileset_offset"]), known.get(l["secondary_tileset_offset"]))
    if rom is not None:  # a tileset the hack made: a new expansion tileset named by its ROM offset
        for off, sec_flag in ((l["primary_tileset_offset"], False), (l["secondary_tileset_offset"], True)):
            if off is not None and off not in known and _is_tileset(rom, off):
                tname = f"Upc_{off:x}"
                if not dry_run:
                    from .export_tilesets import add_new_tileset
                    add_new_tileset(tree, tname, sec_flag)
                known[off] = "gTileset_" + tname
                rep["new_tileset_defs"].append(f"gTileset_{tname} <- {hex(off)}")
        pri, sec = (known.get(l["primary_tileset_offset"]), known.get(l["secondary_tileset_offset"]))
    if pri is None or sec is None:
        rep["new_tilesets"].append(f"{name}: {_hx(l['primary_tileset_offset'])} / {_hx(l['secondary_tileset_offset'])}")
    d = f"Upc_Layout_{lid}_Frlg"
    e = {"id": f"LAYOUT_UPC_{lid}", "name": f"Upc_Layout_{lid}_Layout", "width": l["width"], "height": l["height"],
         "border_width": 2, "border_height": 2, "primary_tileset": pri or FALLBACK_TILESETS[0],
         "secondary_tileset": sec or FALLBACK_TILESETS[1],
         "border_filepath": f"data/layouts/{d}/border.bin", "blockdata_filepath": f"data/layouts/{d}/map.bin",
         "layout_version": "frlg"}
    T["layouts"][str(lid)] = {"exp": e, "exp_id": e["id"]}
    rep["new_layouts"] += 1


def register(maps: dict, tree: Path, T: dict, extra_tables: list[dict], dry_run: bool = False, rom=None, rom_revision: int = 0, game_code: str = "BPRE") -> dict:
    """Add every map in `maps` that `T` does not know. `T` is the exporter's table (mutated); `extra_tables` are other
    {"g.n": const} lookups to update (translate's, the encounter exporter's). Returns a report."""
    lay_by_off = {l["offset"]: l for l in maps["layouts"]}
    known: dict[int, str] = dict(tileset_names(rom_revision, game_code))
    rep = {"new_maps": 0, "new_layouts": 0, "new_tilesets": [], "new_tileset_defs": []}
    names: list[str] = []
    for x in maps["maps"]:
        key = f"{x['group']}.{x['num']}"
        known_map = key in T["maps"]
        if known_map and T["maps"][key].get("exp") is None:
            # one of FireRed's leftovers the expansion left out (the prototype Sevii maps, two unused houses): a new map
            # where the hack made something of it
            ev = x.get("events") or {}
            if not (any(ev.get(k) for k in ("objects", "warps", "coords", "bgs")) or x.get("scripts_offset") and len(x.get("connections") or [])):
                continue
            known_map = False
        if known_map and str(x["layout_id"]) in T["layouts"]:
            continue
        name = new_map_name(x["group"], x["num"]) + "_Frlg"
        const = f"MAP_UPC_MAP_{x['group']}_{x['num']}"
        lid = x["layout_id"]
        l = lay_by_off.get(x["layout_offset"])
        if str(lid) not in T["layouts"] and l:
            add_layout(lid, l, name, T, known, rep, tree, rom, dry_run)
        if known_map:          # an existing map the hack moved onto a new layout: only the layout is new
            continue
        entry = {"const": const, "dir": name[:-5], "exp_const": const,
                          "exp": {"bgs": [], "coords": [], "objects": [], "layout": f"LAYOUT_UPC_{lid}", "name": name}}
        T["maps"][key] = entry
        for t in extra_tables:
            t[key] = entry if isinstance(next(iter(t.values()), None), dict) else const
        names.append(name)
        rep["new_maps"] += 1
    if names and not dry_run:
        f = Path(tree) / "data/maps/map_groups.json"
        mg = json.loads(f.read_text())
        # a map's number within its group is a signed byte in the save (WarpData), so no group may pass 127 maps
        for k in range(0, len(names), GROUP_SIZE):
            g = group_name(k // GROUP_SIZE)
            if g not in mg["group_order"]:
                mg["group_order"].append(g)
            mg[g] = names[k:k + GROUP_SIZE]
        f.write_text(json.dumps(mg, indent=2) + "\n")
    if names and not dry_run:
        _include_scripts(Path(tree), names)
    rep["group"] = GROUP
    return rep


def _include_scripts(tree: Path, names: list[str]) -> None:
    """The expansion lists every map's scripts.inc in data/event_scripts.s; add ours after the last FRLG map (idempotent)."""
    f = tree / "data/event_scripts.s"
    lines = f.read_text().split("\n")
    have = set(lines)
    add = [f'\t.include "data/maps/{n}/scripts.inc"' for n in names if f'\t.include "data/maps/{n}/scripts.inc"' not in have]
    if not add:
        return
    last = max(i for i, l in enumerate(lines) if l.startswith('\t.include "data/maps/') and "_Frlg/scripts.inc" in l)
    f.write_text("\n".join(lines[:last + 1] + add + lines[last + 1:]))
