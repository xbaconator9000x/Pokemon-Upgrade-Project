#!/usr/bin/env python3
"""Generate upc/data/metatile_behaviors.json: FireRed metatile behavior id -> the expansion's FRLG tileset id.

usage: gen_metatile_behaviors.py <pokefirered checkout> <pokeemerald-expansion checkout> <raw exported tree> <stock tree> out.json

The low 9 bits of a metatile attribute are a behavior id (MB_*). FireRed and the expansion number them differently
for some behaviors. For every id the answer is, in order:
1. evidence: the expansion's own FRLG tilesets are paired metatile by metatile with the ROM's (the raw exported tree
   was written with `upc export --tilesets --raw-behaviors`, the stock tree is the untouched expansion); the most
   frequent pairing wins, and disagreements are listed under "conflicts";
2. the same constant name in both headers;
3. the same number, listed under "identity_assumed".
Both trees need the tileset headers (src/data/tilesets/*.h).
"""
import collections
import glob
import json
import re
import struct
import sys
from pathlib import Path

fr_tree, ex_tree, raw_tree, stock_tree, out = map(Path, sys.argv[1:6])
fr = {m[1]: int(m[2], 0) for m in re.finditer(r"#define (MB_\w+)\s+(0x[0-9A-Fa-f]+|\d+)\b",
                                                 (fr_tree / "include/constants/metatile_behaviors.h").read_text())}
body = re.sub(r"//.*", "", re.search(r"enum\s*\{(.*?)\};", (ex_tree / "include/constants/metatile_behaviors.h").read_text(), re.S)[1])
ex, cur = {}, 0
for n in [x.strip() for x in body.split(",") if x.strip()]:
    if "=" in n:
        n, v = [x.strip() for x in n.split("=")]
        cur = int(v, 0)
    ex[n] = cur
    cur += 1
ev = collections.defaultdict(collections.Counter)
for f in glob.glob(str(stock_tree / "data/tilesets/*/*/metatile_attributes.bin")):
    g = Path(f.replace(str(stock_tree), str(raw_tree), 1))
    if not g.exists():
        continue
    a, b = Path(f).read_bytes(), g.read_bytes()
    for i in range(0, min(len(a), len(b)) // 4 * 4, 4):
        ev[struct.unpack_from("<I", b, i)[0] & 0x1FF][struct.unpack_from("<I", a, i)[0] & 0x1FF] += 1  # ROM id -> stock id
fr_by_val = {v: k for k, v in fr.items()}
table, how, conflicts = {}, {}, []
for v in range(512):
    c = ev.get(v)
    if c:
        best, n = c.most_common(1)[0]
        table[v], how[v] = best, "evidence"
        if len(c) > 1:
            conflicts.append({"fr": v, "name": fr_by_val.get(v), "votes": dict(c)})
    elif fr_by_val.get(v) in ex:
        table[v], how[v] = ex[fr_by_val[v]], "name"
    else:
        table[v], how[v] = v, "identity"
json.dump({"map": {str(k): v for k, v in table.items()},
           "changed": {str(k): v for k, v in table.items() if k != v},
           "identity_assumed_but_named": sorted(f"{fr_by_val[v]}={v}" for v in table if how[v] == "identity" and v in fr_by_val),
           "evidence_ids": sum(1 for h in how.values() if h == "evidence"),
           "conflicts": conflicts}, open(out, "w"), indent=1)
print(f"{sum(1 for h in how.values() if h == 'evidence')} ids from evidence, {sum(1 for h in how.values() if h == 'name')} by name, "
      f"{len(conflicts)} with conflicting votes, {sum(1 for k, v in table.items() if k != v)} change number")
