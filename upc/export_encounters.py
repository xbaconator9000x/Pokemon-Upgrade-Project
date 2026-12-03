"""Slice 2 exporter: wild encounters into the expansion's src/data/wild_encounters.json.

FireRed keeps one header per map (group, number, then pointers to land, water, rock smash and fishing tables). The
expansion keeps FireRed and LeafGreen as two entries per map in the same file, told apart by the suffix of `base_label`
(`sRoute1_FireRed`, `sRoute1_LeafGreen`). The exporter rewrites the entry of the ROM's own version (BPRE writes the
`_FireRed` entries, BPGE the `_LeafGreen` ones) and adds an entry for a map that has none. Slot counts and the rates per
slot are fixed by the file's `fields` block (12 land, 5 water, 5 rock smash, 10 fishing, same as the ROM), the ROM's
per-table encounter rate and each slot's levels and species are what is written.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import firered
from .export_learnsets import _diff, _finish, _maps
from .export import TABLES
from .rom import Rom, RomError

MAPS = json.loads((Path(__file__).parent / "data" / "frlg_maps.json").read_text())["maps"]
KINDS = [("land_mons", 12), ("water_mons", 5), ("rock_smash_mons", 5), ("fishing_mons", 10)]
HEADER = 20


def anchor_wild_headers(rom: Rom) -> int:
    """gWildMonHeaders: 20-byte entries (group, num, 2 pad, 4 pointers that are null or ROM pointers) ended by
    0xFF 0xFF. The longest such chain in the ROM is the table (vanilla has 132 entries)."""
    d = rom.data
    chains: list[tuple[int, int]] = []
    o = 0
    end = rom.size - HEADER
    while o < end:
        if d[o + 2] == 0 and d[o + 3] == 0 and d[o] != 0xFF and d[o + 1] != 0xFF and (d[o + 7] in (0, 8)) and (d[o + 11] in (0, 8)):
            n = 0
            q = o
            while q + HEADER <= rom.size and d[q] != 0xFF and d[q + 2] == 0 and d[q + 3] == 0:
                ok = all((rom.u32(q + 4 + 4 * k) == 0 or rom.ptr_at(q + 4 + 4 * k) is not None) for k in range(4))
                if not ok:
                    break
                n += 1
                q += HEADER
            if n >= 50 and q + 1 < rom.size and d[q] == 0xFF and d[q + 1] == 0xFF:
                chains.append((n, o))
            o = q + 4 if n else o + 4
        else:
            o += 4
    if not chains:
        raise RomError("could not anchor wild encounter headers")
    pointed = set(rom.live([o for _, o in chains]))
    return max((c for c in chains if c[1] in pointed), key=lambda c: (c[0], -c[1]))[1]


def read_wild(rom: Rom) -> list[dict]:
    o = anchor_wild_headers(rom)
    out = []
    while rom.u8(o) != 0xFF:
        ent = {"group": rom.u8(o), "num": rom.u8(o + 1)}
        for k, (name, n) in enumerate(KINDS):
            info = rom.ptr_at(o + 4 + 4 * k)
            if info is None:
                continue
            mons_p = rom.ptr_at(info + 4)
            rom.ledger.claim(info, 8, "wild_info")
            if mons_p is None:
                continue
            rom.ledger.claim(mons_p, 4 * n, "wild_mons")
            ent[name] = {"encounter_rate": rom.u8(info),
                         "mons": [{"min_level": rom.u8(mons_p + 4 * i), "max_level": rom.u8(mons_p + 4 * i + 1),
                                   "species": rom.u16(mons_p + 4 * i + 2)} for i in range(n)]}
        out.append(ent)
        o += HEADER
        if len(out) > 1000:
            raise RomError("runaway wild encounter table")
    rom.ledger.claim(o - HEADER * len(out), HEADER * (len(out) + 1), "wild_headers")
    return out


def export_encounters(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, _, _ = _maps(rom, tree)
    version = "LeafGreen" if rom.game_code == "BPGE" else "FireRed"
    rep: dict = {"unmapped": []}
    path = tree / "src/data/wild_encounters.json"
    data = json.loads(path.read_text())
    group = next(g for g in data["wild_encounter_groups"] if g.get("for_maps"))
    index: dict = {}  # a map can have several entries per version (Altering Cave has nine): matched by order
    for e in group["encounters"]:
        index.setdefault((e["map"], e["base_label"].rsplit("_", 1)[-1]), []).append(e)
    used: dict = {}
    changed = False
    for h in read_wild(rom):
        ent = MAPS.get(f"{h['group']}.{h['num']}")
        if not ent:
            rep["unmapped"].append(f"map {h['group']}.{h['num']}")
            continue
        const = ent.get("exp_const") or ent["const"]
        want = {}
        bad = False
        for name, _ in KINDS:
            if name not in h:
                continue
            mons = []
            for m in h[name]["mons"]:
                s = sp(m["species"])
                if s is None:
                    rep["unmapped"].append(f"{const} species {m['species']}")
                    bad = True
                    break
                mons.append({"min_level": m["min_level"], "max_level": m["max_level"], "species": s})
            want[name] = {"encounter_rate": h[name]["encounter_rate"], "mons": mons}
        if bad:
            continue
        k = used[(const, version)] = used.get((const, version), -1) + 1
        lst = index.get((const, version), [])
        cur = lst[k] if k < len(lst) else None
        if cur is None:
            _diff(rep, "new_entries", const)
            if not dry_run:
                cur = {"map": const, "base_label": f"s{ent['dir']}{k or ''}_{version}"}
                group["encounters"].append(cur)
                lst.append(cur)
                index[(const, version)] = lst
                cur.update(want)
                changed = True
            continue
        for name, _ in KINDS:
            if cur.get(name) != want.get(name):
                _diff(rep, name, const)
                if not dry_run:
                    if name in want:
                        cur[name] = want[name]
                    else:
                        cur.pop(name, None)
                    changed = True
    if changed:
        path.write_text(json.dumps(data, indent=2) + "\n")
    rep["headers"] = len(read_wild(rom))
    return _finish(rep)
