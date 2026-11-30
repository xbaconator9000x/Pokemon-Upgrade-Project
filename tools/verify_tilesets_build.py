#!/usr/bin/env python3
"""Check an exported-and-built expansion against the ROM it was exported from, tileset by tileset.

usage: verify_tilesets_build.py VANILLA.gba EXPORTED_TREE BUILT.gba BUILT.map export-report.json [--out report.json]

For every tileset the export report lists as written:
- tiles: the tree's tiles.png is converted by the tree's own gbagfx (what the build does) and must equal the
  tile data the ROM holds (LZ77 decompressed);
- palettes: each .pal is converted by gbagfx and the sixteen must equal the ROM's palette block, and the built
  ROM's palette array (found through the .map) must equal it too;
- metatiles and attributes: the built ROM's arrays must equal the ROM's (attributes after behavior renumbering).
"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import export_tilesets as ts  # noqa
from upc.rom import Rom  # noqa

args = sys.argv[1:]
van, tree, built, mapf, rep = Rom.load(args[0]), Path(args[1]), Rom.load(args[2]), args[3], json.loads(Path(args[4]).read_text())
out_path = args[args.index("--out") + 1] if "--out" in args else None
gbagfx = tree / "tools/gbagfx/gbagfx"
syms = {m[2]: int(m[1], 16) for m in re.finditer(r"^\s+0x([0-9a-f]{8,16})\s+(\w+)\s*$", Path(mapf).read_text(), re.M)}
known = ts.parse_tree(tree)
checks = fails = 0
problems = []


def check(ok, what):
    global checks, fails
    checks += 1
    if not ok:
        fails += 1
        problems.append(what)


def at(sym, n):
    a = syms.get(sym)
    return None if a is None else built.raw(a - 0x08000000, n)


with tempfile.TemporaryDirectory() as tmp:
    for ent in rep["maps"]["tilesets"]["tilesets"]:
        name, f = ent["tileset"], known[ent["tileset"]]
        t = ts.read_tileset(van, int(ent["rom_offset"], 16))
        want = ts.decode_tiles(van, t)
        out = Path(tmp) / "t.4bpp"
        subprocess.run([str(gbagfx), str(tree / f["tiles"]), str(out)], check=True)
        got = out.read_bytes()
        check(got[: len(want)] == want and not any(got[len(want):]), f"{name}: tiles from gbagfx differ from the ROM's")
        rom_pal = van.raw(t["palettes"], 512)
        gp = b""
        for rel in f["palettes"]:
            o = Path(tmp) / "p.gbapal"
            subprocess.run([str(gbagfx), str(tree / rel), str(o)], check=True)
            gp += o.read_bytes()
        check(gp == rom_pal, f"{name}: palettes from gbagfx differ from the ROM's")
        n = ent["metatiles"]
        check(at(f["symbols"]["palettes"], 512) == rom_pal, f"{name}: built ROM palette array differs")
        check(at(f["symbols"]["metatiles"], 16 * n) == van.raw(t["metatiles"], 16 * n), f"{name}: built ROM metatiles differ")
        check(at(f["symbols"]["attributes"], 4 * n) == ts.remap_attributes(van.raw(t["attributes"], 4 * n)),
              f"{name}: built ROM metatile attributes differ")
res = {"tilesets": len(rep["maps"]["tilesets"]["tilesets"]), "checks": checks, "failed": fails, "problems": problems}
if out_path:
    Path(out_path).write_text(json.dumps(res, indent=1))
print(json.dumps({k: v for k, v in res.items() if k != "problems"}), *problems[:30], sep="\n")
sys.exit(1 if fails else 0)
