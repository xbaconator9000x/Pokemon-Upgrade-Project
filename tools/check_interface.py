"""CI check of the interface graphics resolver on a vanilla ROM and a real expansion tree.

Reports how many assets are located and how many have a counterpart in the tree, proves a vanilla ROM changes nothing, then
edits a few assets in a copy of the ROM (a colour, a tile and a tilemap, repointed where something names them), resolves that
into the tree (which the job then builds) and checks that a second run writes nothing.

    python3 tools/check_interface.py ROM MAP DECOMP TREE --out report.json
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import codediff, resolve_interface as ri  # noqa: E402
from upc.export_tilesets import lz77_compress  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    for n in ("rom", "map", "decomp", "tree"):
        ap.add_argument(n)
    ap.add_argument("--out")
    a = ap.parse_args()
    base, text, tree_root, decomp = Path(a.rom).read_bytes(), Path(a.map).read_text(), Path(a.tree), Path(a.decomp)
    assets, lost = ri.decomp_assets(decomp, base, text)
    tree = ri.Tree(tree_root)
    how, nowhere, picked = collections.Counter(), [], {}
    for x in assets:
        rel, layout, by = ri.choose(tree, {**x, "new": x["data"]})
        how[(x["kind"], by if rel else by.split(" (")[0])] += 1
        if not rel:
            nowhere.append(f"{x['path']}: {by}")
        elif by == "content" and x["kind"] not in picked and len(ri.hack_location(base, base, x["off"])) == 1:
            refs = base.find((codediff.ROM_BASE + x["off"]).to_bytes(4, "little"))
            if refs >= 0 or not x["lz"]:
                picked[x["kind"]] = (x, rel)
    print(f"located {len(assets)} assets, {len(lost)} not located")
    for k, v in sorted(how.items()):
        print(f"  {k[0]:5} {k[1]}: {v}")
    print("\n".join(["not located (first 40):"] + lost[:40] + ["no tree file (first 60):"] + nowhere[:60]))
    vanilla = ri.resolve_interface(base, base, text, tree_root, decomp)
    bad = vanilla["changed"] or vanilla["written"] or vanilla["skipped"]
    print("vanilla:", vanilla["changed"], "changed,", len(vanilla["written"]), "written,", vanilla["skipped"][:10])

    hack, free = bytearray(base), len(base) + (-len(base) % 4)
    hack += b"\xff" * (free - len(hack))
    for kind, (x, rel) in picked.items():
        new = bytearray(x["data"])
        new[2 if kind == "pal" else 0] ^= 0x11
        blob = lz77_compress(bytes(new)) if x["lz"] else bytes(new)
        want = (codediff.ROM_BASE + x["off"]).to_bytes(4, "little")
        p = base.find(want)
        while p >= 0 and p % 4:
            p = base.find(want, p + 1)
        if p >= 0:  # repoint every word that names it
            at = len(hack)
            hack += blob + b"\xff" * (-len(blob) % 4)
            while p >= 0:
                if p % 4 == 0:
                    hack[p:p + 4] = (codediff.ROM_BASE + at).to_bytes(4, "little")
                p = base.find(want, p + 1)
        else:
            hack[x["off"]:x["off"] + len(blob)] = blob
        print(f"edited {x['path']} -> expected in {rel}")
    first = ri.resolve_interface(bytes(hack), base, text, tree_root, decomp)
    second = ri.resolve_interface(bytes(hack), base, text, tree_root, decomp)
    print(json.dumps({k: first[k] for k in ("changed", "written", "unchanged", "skipped")}, indent=1))
    print("second run writes:", second["written"])
    got = {w["file"] for w in first["written"]}
    ok = not bad and len(picked) == 3 and got == {rel for _, rel in picked.values()} and not second["written"]
    if a.out:
        Path(a.out).write_text(json.dumps({"counts": {" ".join(k): v for k, v in how.items()}, "not_located": lost,
                                           "no_tree_file": nowhere, "edited": first}, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
