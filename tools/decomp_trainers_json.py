#!/usr/bin/env python3
"""Build the same JSON as upc.firered.read_trainers from pret/pokefirered source (no ROM needed).

Used to check the exporter locally and in tests. usage: decomp_trainers_json.py <pokefirered> <out.json>
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _defs import defines  # noqa

fr = Path(sys.argv[1])
C = fr / "include/constants"
sp = defines(C / "species.h"); mv = defines(C / "moves.h"); it = defines(C / "items.h")
opp = defines(C / "opponents.h"); tc = defines(C / "trainers.h")
ai = defines(C / "battle_ai.h")
num = {}
for d in (sp, mv, it, opp, tc, ai):
    num.update(d)
num["F_TRAINER_FEMALE"] = 0x80

parties = {}
src = (fr / "src/data/trainer_parties.h").read_text()
for m in re.finditer(r"static const struct TrainerMon\w+ (\w+)\[\] = \{\n(.*?)^\};", src, re.S | re.M):
    mons = []
    for b in re.finditer(r"\{\s*(\.iv.*?)\n\s*\},", m[2], re.S):
        body = b[1]
        g = lambda k: (re.search(r"\." + k + r"\s*=\s*([^,\n]+)", body) or [None, None])[1]
        mon = {"iv": int(g("iv") or 0),
               "level": int(g("lvl")), "species": num[g("species").strip()]}
        if g("heldItem"): mon["held_item"] = num[g("heldItem").strip()]
        mm = re.search(r"\.moves\s*=\s*\{([^}]*)\}", body)
        if mm: mon["moves"] = [num[x.strip()] for x in mm[1].split(",") if x.strip()]
        mons.append(mon)
    parties[m[1]] = mons

out = {}
cur = None
for l in (fr / "src/data/trainers.h").read_text().splitlines():
    m = re.match(r"\s*\[(TRAINER_\w+)\] = \{", l)
    if m: cur = {"const": m[1], "id": opp[m[1]], "items": [], "party": [], "ai_flags": 0, "double_battle": 0,
                 "trainer_class": 0, "pic": 0, "gender_music": 0, "name": ""}; out[m[1]] = cur; continue
    if cur is None: continue
    m = re.match(r"\s*\.(\w+)\s*=\s*(.+),\s*$", l)
    if not m: continue
    k, v = m[1], m[2]
    if k == "trainerClass": cur["trainer_class"] = num[v]
    elif k == "trainerPic": cur["pic"] = num[v]
    elif k == "encounterMusic_gender": cur["gender_music"] = sum(num[x.strip()] for x in v.split("|"))
    elif k == "trainerName":
        t = re.search(r'_\("(.*)"\)', v); cur["name"] = t[1] if t else ""
    elif k == "items":
        cur["items"] = [num[x.strip()] for x in v.strip("{}").split(",") if x.strip()]
    elif k == "doubleBattle": cur["double_battle"] = 1 if v.strip() == "TRUE" else 0
    elif k == "aiFlags": cur["ai_flags"] = sum(num[x.strip()] for x in v.split("|"))
    elif k == "party":
        pm = re.match(r"(NO_ITEM|ITEM)_(DEFAULT|CUSTOM)_MOVES\((\w+)\)", v)
        if pm: cur["party"] = parties.get(pm[3], []); cur["party_flags"] = (1 if pm[2] == "CUSTOM" else 0) | (2 if pm[1] == "ITEM" else 0)
res = sorted(out.values(), key=lambda t: t["id"])
for t in res:
    t["items"] = (t["items"] + [0] * 4)[:4]
Path(sys.argv[2]).write_text(json.dumps(res, indent=1))
print(len(res), "trainers,", sum(len(t["party"]) for t in res), "mons")
