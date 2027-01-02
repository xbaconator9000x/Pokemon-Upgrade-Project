"""Where Fly lands and where a whiteout wakes up: FireRed's heal location tables, as the hack has them.

Every hack looked at moves some of the twenty points (Ash Gray 17 of them). Three tables, found from the literals of the two routines
that read them: the points themselves, the Pokemon Center each one wakes up in, and the healer's local id there. Points past FireRed's
twenty are added as HEAL_LOCATION_UPC_<n>.

Four of the hacks also use the public whiteout patch, where scripts leave the wake up map in variable 0x405A as FireRed's group and
number. Those numbers mean other maps in the expansion, so they go through a table (`map_switch`)."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from .rom import Rom, is_fr10

GET_HEAL = (0xBFCB0, 0xBFCD0)        # FireRed 1.0 GetHealLocation
WHITEOUT = (0xBFCD0, 0xBFE10)        # FireRed 1.0 SetWhiteoutRespawnWarpAndHealerNpc
VANILLA_COUNT = 20
SEVEN, SIX = 19, 20


def _pc_literals(d: bytes, lo: int, hi: int) -> list[int]:
    out = []
    for o in range(lo, hi, 2):
        w = d[o] | d[o + 1] << 8
        if (w & 0xF800) == 0x4800:
            out.append(struct.unpack_from("<I", d, (o + 4 & ~3) + (w & 0xFF) * 4)[0])
    return out


def read_heal_locations(rom: Rom) -> dict | None:
    """{"points": {id: (group, num, x, y)}, "centers": {id: (group, num, npc)}} or None when the code is not FireRed 1.0's."""
    d = rom.data
    if not is_fr10(rom) or d[GET_HEAL[0] + 7] != 0x28:   # cmp r0,#count
        return None
    count = d[GET_HEAL[0] + 6]
    ptrs = [v - 0x08000000 for v in _pc_literals(d, *GET_HEAL) if v >> 24 in (8, 9)]
    if not ptrs or not 1 <= count <= 128 or ptrs[-1] + 8 * (count + 1) > len(d):
        return None
    points = {}
    for i in range(1, count + 1):
        g, n, x, y = struct.unpack_from("<BBhh", d, ptrs[-1] + 8 * i)   # the literal is one entry early: ids count from 1
        points[i] = (g, n, x, y)
    centers = {}
    w = [v - 0x08000000 for v in _pc_literals(d, *WHITEOUT) if v >> 24 in (8, 9) and not v & 1]
    uniq = list(dict.fromkeys(w))
    if len(uniq) == 2 and w.count(uniq[0]) >= 2:                        # untouched code: the map table twice, then the npc table
        for i in range(1, count + 1):
            g, n = struct.unpack_from("<HH", d, uniq[0] + 4 * (i - 1))
            centers[i] = (g, n, d[uniq[1] + i - 1])
    return {"points": points, "centers": centers}


def heal_count(rom: Rom) -> int:
    f = read_heal_locations(rom)
    return len(f["points"]) if f else VANILLA_COUNT


def script_name(rom: Rom, v: int) -> str:
    """The name a script's setrespawn uses for an id FireRed does not have."""
    return f"HEAL_LOCATION_UPC_{v}" if VANILLA_COUNT < v <= heal_count(rom) else "HEAL_LOCATION_NONE"


def read_after_groups(tree: Path) -> None:
    """The engine's mapjson writes heal_locations.json anew while it makes map_groups.h, and its Makefile lets others read the file at the same moment.
    Now and then `make -j` stopped there with half a file, so these two wait."""
    f = Path(tree) / "json_data_rules.mk"
    if not f.exists():
        return
    s = f.read_text()
    new = re.sub(r"(?m)^((?:\$\(DATA_SRC_SUBDIR\)|include/constants)/heal_locations\.h:(?!.*\|).*)$", r"\1 | include/constants/map_groups.h", s)
    if new != s:
        f.write_text(new)


def export_heal_locations(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    from .export_maps import T
    rep: dict = {"difference_counts": {}}
    found = read_heal_locations(rom)
    path = Path(tree) / "src/data/heal_locations.json"
    if found is None or not path.exists():
        rep["skipped"] = "heal locations not read from this ROM"
        return rep
    if not dry_run:
        read_after_groups(tree)
    data = json.loads(path.read_text())
    rows = data["heal_locations"]
    first = next((i for i, r in enumerate(rows) if r["id"] == "HEAL_LOCATION_PALLET_TOWN"), None)
    if first is None:
        rep["skipped"] = "no FireRed heal locations in the tree"
        return rep

    def const(g: int, n: int) -> str | None:
        e = T["maps"].get(f"{g}.{n}")
        return (e.get("exp_const") or e["const"]) if e and e.get("exp") else None

    coords = {r["respawn_map"]: (r.get("respawn_x"), r.get("respawn_y")) for r in rows if "respawn_map" in r}
    changed, bad = [], []
    for i, (g, n, x, y) in found["points"].items():
        new = i > VANILLA_COUNT
        row = {"id": f"HEAL_LOCATION_UPC_{i}"} if new else rows[first + i - 1]
        before = dict(row)
        m = const(g, n)
        if m is None or x < 0 or y < 0:
            bad.append(i)
            if not new:
                continue
            row.update({k: rows[first][k] for k in ("map", "x", "y")})   # an unused slot: keep the numbering
        else:
            row.update(map=m, x=x, y=y)
        c = found["centers"].get(i)
        cm = const(c[0], c[1]) if c else None
        if cm and (new or cm != row.get("respawn_map")):
            row.update(respawn_map=cm, respawn_npc=str(c[2]))
            for k, v in zip(("respawn_x", "respawn_y"), coords.get(cm, (None, None))):
                if v is None:
                    row.pop(k, None)
                else:
                    row[k] = v
        if new:
            rows.append(row)
        if row != before:
            changed.append(row["id"][14:])
    rep["changed"] = changed
    if bad:
        rep["points_without_a_map"] = bad
    rep["difference_counts"]["heal_locations"] = len(changed)
    if changed and not dry_run:
        path.write_text(json.dumps(data, indent=2) + "\n")
    return rep


def map_switch(rom: Rom, tree: Path, var: int = 0x405A) -> str:
    """`case` lines that turn the FireRed map numbers the scripts store in `var` into the tree's maps."""
    from . import firered, scripts
    from .export_newmaps import new_map_name
    from .export_maps import T
    maps = firered.read_maps(rom)
    known = {(m["group"], m["num"]) for m in maps["maps"]}
    vals = set()
    for cmds in scripts.decode_all(rom, maps)["scripts"].values():
        for c in cmds:
            a = list(c["args"].values())
            if c["name"] == "setvar" and len(a) > 1 and a[0] == var:
                vals.add(a[1])
    out = []
    for v in sorted(vals):
        g, n = v & 0xFF, v >> 8
        if (g, n) not in known:
            continue
        e = T["maps"].get(f"{g}.{n}")
        if e and e.get("exp"):
            name = e.get("exp_const") or e["const"]
        elif (Path(tree) / "data/maps" / f"{new_map_name(g, n)}_Frlg").is_dir():
            name = f"MAP_UPC_MAP_{g}_{n}"
        else:
            continue
        out.append(f"    case {v:#x}: return {name};\n")
    return "".join(out)
