#!/usr/bin/env python3
"""Compare the tileset files of two expansion trees (stock vs exported), file by file.

usage: compare_tilesets.py STOCK_TREE EXPORTED_TREE [--only-from export-report.json] [--out report.json] [--expect-different NAME,NAME]

Palettes and metatile data are compared as bytes, tiles.png as decoded 4bpp tile data (so PNG encoder differences do
not count; images the expansion pads with empty tiles count as equal). With --only-from, only the tilesets the export report lists as written are compared.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import export_tilesets as ts  # noqa

args = sys.argv[1:]
opt = lambda n, d=None: args[args.index(n) + 1] if n in args else d
stock, exp = Path(args[0]), Path(args[1])
names = None
if opt("--only-from"):
    rep = json.loads(Path(opt("--only-from")).read_text())
    names = {t["tileset"] for t in rep["maps"]["tilesets"]["tilesets"]}
known = ts.parse_tree(stock)
checked, diffs, same, padded = 0, [], 0, 0
for name, f in sorted(known.items()):
    if names is not None and name not in names:
        continue
    checked += 1
    bad = []
    try:
        a = ts.png_to_tiles((stock / f["tiles"]).read_bytes())
        b = ts.png_to_tiles((exp / f["tiles"]).read_bytes())
        n = min(len(a), len(b))
        if a[:n] != b[:n] or any(a[n:]) or any(b[n:]):  # the expansion pads its images to whole rows with empty tiles
            bad.append(f"tiles differ ({len(a) // 32} vs {len(b) // 32} tiles, {sum(1 for i in range(0, n, 32) if a[i:i+32] != b[i:i+32])} differ in the common part)")
        elif len(a) != len(b):
            padded += 1
    except (OSError, ValueError) as e:
        bad.append(f"tiles: {e}")
    for rel in f["palettes"]:
        if ts.jasc_to_gba_pal((stock / rel).read_text()) != ts.jasc_to_gba_pal((exp / rel).read_text()):
            bad.append("palette " + Path(rel).name)
    for k in ("metatiles", "attributes"):
        if (stock / f[k]).read_bytes() != (exp / f[k]).read_bytes():
            bad.append(k)
    if bad:
        diffs.append({"tileset": name, "differences": bad})
    else:
        same += 1
expected = set(filter(None, (opt("--expect-different") or "").split(",")))
unexpected = [d for d in diffs if d["tileset"] not in expected]
out = {"tilesets_compared": checked, "identical": same, "identical_after_padding": padded, "different": len(diffs),
       "unexpected_differences": len(unexpected), "details": diffs}
if opt("--out"):
    Path(opt("--out")).write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "details"}), *[f"{d['tileset']}: {d['differences']}" for d in diffs[:40]], sep="\n")
sys.exit(1 if unexpected else 0)
