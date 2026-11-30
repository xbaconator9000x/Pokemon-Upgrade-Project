#!/usr/bin/env python3
"""Diff exported map data against the expansion's own FRLG data.

usage: diff_maps.py STOCK_TREE EXPORTED_TREE [--out report.json] [--max-differing-maps N] [--ignore-event-fields script,local_id]
Compares every data/maps/*/map.json present in EXPORTED_TREE (field by field, events by position) and the
layout block data files (bytes) and layout width/height in data/layouts/layouts.json.
"""
import json, sys
from collections import Counter
from pathlib import Path

stock, new = Path(sys.argv[1]), Path(sys.argv[2])
args = sys.argv[3:]
out = args[args.index("--out") + 1] if "--out" in args else None
only = set(json.loads(Path(args[args.index("--only-from") + 1]).read_text())["maps"]["written_maps"]) if "--only-from" in args else None
mx = int(args[args.index("--max-differing-maps") + 1]) if "--max-differing-maps" in args else 10**9

ignore = set(args[args.index("--ignore-event-fields") + 1].split(",")) if "--ignore-event-fields" in args else set()
fields = Counter()
examples = {}
differing, total = [], 0
for p in sorted((new / "data/maps").glob("*/map.json")):
    s = stock / "data/maps" / p.parent.name / "map.json"
    if not s.exists() or (only is not None and p.parent.name not in only):
        continue
    total += 1
    a, b = json.loads(s.read_text()), json.loads(p.read_text())
    bad = False
    for k in sorted(set(a) | set(b)):
        if a.get(k) == b.get(k):
            continue
        if isinstance(a.get(k), list) and isinstance(b.get(k), list) and len(a[k]) == len(b[k]):
            for i, (x, y) in enumerate(zip(a[k], b[k])):
                if x != y:
                    for kk in sorted(set(x) | set(y)):
                        if kk not in ignore and x.get(kk) != y.get(kk):
                            fields[f"{k}.{kk}"] += 1
                            ex = examples.setdefault(f"{k}.{kk}", [])
                            if len(ex) < 5:
                                ex.append(f"{p.parent.name}#{i}: stock={x.get(kk)!r} export={y.get(kk)!r}")
                            bad = True
        else:
            fields[k] += 1
            ex = examples.setdefault(k, [])
            if len(ex) < 5:
                ex.append(f"{p.parent.name}: stock={str(a.get(k))[:300]!r} export={str(b.get(k))[:300]!r}")
            bad = True
    if bad:
        differing.append(p.parent.name)
sl = {l["id"]: l for l in json.loads((stock / "data/layouts/layouts.json").read_text())["layouts"]}
nl = {l["id"]: l for l in json.loads((new / "data/layouts/layouts.json").read_text())["layouts"]}
bin_diff, bin_total, dims = [], 0, []
written = {l for l in (only or set())}
for i, l in nl.items():
    if i in sl and (sl[i]["width"], sl[i]["height"]) != (l["width"], l["height"]):
        dims.append(i)
    for key in ("blockdata_filepath", "border_filepath"):
        sp, npth = stock / l[key], new / l[key]
        if npth.exists() and sp.exists() and npth.read_bytes() != b"" and (new / l[key]).stat().st_mtime != (stock / l[key]).stat().st_mtime:
            bin_total += 1
            if npth.read_bytes() != sp.read_bytes():
                bin_diff.append(l[key])
rep = {"maps_compared": total, "maps_differing": len(differing), "differing_fields": dict(fields.most_common()),
       "examples": examples, "differing_maps": differing[:50], "layout_dim_mismatch": dims,
       "layout_bins_compared": bin_total, "layout_bins_differing": bin_diff[:50]}
if out:
    Path(out).write_text(json.dumps(rep, indent=1))
print(json.dumps({k: v for k, v in rep.items() if k not in ("differing_maps",)}, indent=1)[:4000])
sys.exit(1 if len(differing) > mx else 0)
