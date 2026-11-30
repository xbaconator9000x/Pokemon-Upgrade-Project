#!/usr/bin/env python3
"""Generate upc/data/frlg_tables.json from the two decomps' own sources.

usage: gen_frlg_tables.py <pokefirered checkout> <pokeemerald-expansion checkout>

Writes the constant name for every FireRed species, move, item and trainer id, and the
FireRed to expansion-FRLG mapping of trainer class, pic and encounter music, learned by
comparing the two decomps' trainer data trainer by trainer (checked to be a function).
"""
import json, re, sys
from pathlib import Path

fr, ex = Path(sys.argv[1]), Path(sys.argv[2])


sys.path.insert(0, str(Path(__file__).resolve().parent))
from _defs import defines  # noqa


def by_id(vals, prefix, skip=()):
    out = {}
    for n, v in vals.items():
        if n.startswith(prefix) and n not in skip and not n.endswith(("_COUNT", "_START", "_END")):
            out.setdefault(v, n)  # first definition wins (aliases come later)
    return out


C = fr / "include/constants"
species = by_id(defines(C / "species.h"), "SPECIES_", ("SPECIES_EGG", "NUM_SPECIES"))
moves = by_id(defines(C / "moves.h"), "MOVE_")
items = by_id(defines(C / "items.h"), "ITEM_", ("ITEM_TO_BERRY",))
opp = by_id(defines(C / "opponents.h"), "TRAINER_", ("MAX_TRAINERS_COUNT",))
tc = defines(C / "trainers.h")
classes = by_id(tc, "TRAINER_CLASS_")
pics = by_id(tc, "TRAINER_PIC_")
opp = {k: v for k, v in opp.items() if not v.startswith(("TRAINER_CLASS_", "TRAINER_PIC_", "TRAINER_ENCOUNTER"))}

# ---- FR trainer fields by constant ----
frt = {}
cur = None
for l in (fr / "src/data/trainers.h").read_text().splitlines():
    m = re.match(r"\s*\[(TRAINER_\w+)\] = \{", l)
    if m: cur = frt.setdefault(m[1], {}); continue
    if cur is None: continue
    m = re.match(r"\s*\.(trainerClass|trainerPic|encounterMusic_gender)\s*=\s*(.+),", l)
    if m: cur[m[1]] = m[2]

# ---- expansion stock trainers ----
ext = {}
for blk in re.split(r"^=== ", (ex / "src/data/trainers_frlg.party").read_text(), flags=re.M)[1:]:
    name = blk.split(" ===")[0]
    f = dict(re.findall(r"^(Class|Pic|Music|Gender|AI|Double Battle): (.*)$", blk.split("\n\n")[0], flags=re.M))
    ext[name] = f

tcv = tc
cls_map, pic_map, music_map = {}, {}, {}
bad = []
for name, f in frt.items():
    if name not in ext or "trainerClass" not in f: continue
    e = ext[name]
    cid = tcv.get(f["trainerClass"]); pid = tcv.get(f["trainerPic"])
    mus = f["encounterMusic_gender"].replace("| F_TRAINER_FEMALE", "").strip()
    mid = tcv.get(mus)
    for tab, k, v in ((cls_map, cid, e["Class"]), (pic_map, pid, e["Pic"]), (music_map, mid, e["Music"])):
        if k in tab and tab[k] != v: bad.append((name, k, tab[k], v))
        tab[k] = v
ai_names = {}
for l in (fr / "include/constants/battle_ai.h").read_text().splitlines():
    m = re.match(r"#define AI_SCRIPT_(\w+)\s+\(1 << (\d+)\)", l)
    if m: ai_names[int(m[2])] = m[1].replace("_", " ").title()
out = {
    "species": {str(k): v for k, v in sorted(species.items())},
    "moves": {str(k): v for k, v in sorted(moves.items())},
    "items": {str(k): v for k, v in sorted(items.items())},
    "trainers": {str(k): v for k, v in sorted(opp.items())},
    "trainer_class": {str(k): v for k, v in sorted(cls_map.items())},
    "trainer_pic": {str(k): v for k, v in sorted(pic_map.items())},
    "trainer_music": {str(k): v for k, v in sorted(music_map.items())},
    "ai_flag_names": {str(k): v for k, v in sorted(ai_names.items())},
    "sources": {"pokefirered": "pret/pokefirered", "expansion": "rh-hideout/pokeemerald-expansion"},
}
Path("upc/data/frlg_tables.json").write_text(json.dumps(out, indent=0, sort_keys=True))
print({k: len(v) for k, v in out.items() if isinstance(v, dict)}, "conflicts:", bad[:5])
