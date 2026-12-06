#!/usr/bin/env python3
"""Rank what real hacks change that the tool does not carry.

    python3 tools/gap_report.py --vanilla /path/to/pokefirered NAME=hack.gba [NAME=hack.gba ...] > tables.md

Each hack must be built on FireRed 1.0 (pokefirered.gba and pokefirered.map in the vanilla folder). Prints two Markdown tables:
the data areas ranked by (hacks that change them) x (how visible they are in play), and the changed code by area and kind.
The areas, their visibility and what carries them are in upc/gaps.py.
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import gaps  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--vanilla", required=True)
ap.add_argument("hacks", nargs="+", help="NAME=path")
a = ap.parse_args()
v = Path(a.vanilla)
base, mp = (v / "pokefirered.gba").read_bytes(), (v / "pokefirered.map").read_text()
names, res = [], {}
for h in a.hacks:
    n, p = h.split("=", 1)
    names.append(n)
    res[n] = gaps.scan(base, Path(p).read_bytes(), mp)

rows = defaultdict(lambda: {"vis": 0, "by": "", "per": {}})
for n in names:
    per = defaultdict(lambda: [0, 0])
    for d in res[n]["data"]:
        r = rows[d["area"]]
        r["vis"], r["by"] = d["visibility"], d["carried_by"]
        per[d["area"]][0] += 1
        per[d["area"]][1] += d["bytes"]
    for k, (c, b) in per.items():
        rows[k]["per"][n] = c
ranked = sorted(rows.items(), key=lambda kv: (-len(kv[1]["per"]) * kv[1]["vis"], kv[0]))
print("| Area | Hacks | Visibility | " + " | ".join(names) + " | Carried by |")
print("|---|---|---|" + "---|" * len(names) + "---|")
for k, r in ranked:
    if k == "Other data":
        continue
    print(f"| {k} | {len(r['per'])} of {len(names)} | {r['vis']} | " + " | ".join(str(r["per"].get(n, "")) for n in names) + f" | {r['by'] or 'nothing'} |")
print()
code = defaultdict(lambda: defaultdict(Counter))
for n in names:
    for c in res[n]["code"]:
        code[c["area"]][n][c["class"]] += 1
print("| Code area | " + " | ".join(names) + " |")
print("|---|" + "---|" * len(names))
for k in sorted(code):
    print(f"| {k} | " + " | ".join(", ".join(f"{c} {kind}" for kind, c in code[k][n].most_common()) or "0" for n in names) + " |")
