#!/usr/bin/env python3
"""Semantic diff of two trainers_frlg.party files (stock expansion vs exported).

usage: diff_party.py STOCK EXPORTED [--out report.json] [--max-other N] [--slots N]
Ignores trainer-block order, AI flag order, constant vs display-name spelling, and reports:
  gender    trainers whose Gender differs (the expansion's stock file writes Male for every trainer)
  pinned    trainers where the stock file lists moves and the export leaves them to the level-up learnset
  other     everything else (printed)
  only_in_export  trainers the stock file does not have. FireRed's unused trainers with a party are carried, because hacks fill
            those in: --slots says how many there should be
"""
import difflib, json, re, sys
from pathlib import Path


def norm(s):
    out = {}
    for blk in re.split(r"^=== ", s, flags=re.M)[1:]:
        name, body = blk.split(" ===\n", 1)
        body = body
        # normalise species / move / item lines to alnum keys
        lines = []
        for l in body.splitlines():
            if l.startswith(("Name:", "Class:", "Pic:", "Gender:", "Music:", "Double", "AI:", "Items:", "Level:", "IVs:")) or not l.strip():
                lines.append(l if not l.startswith("Items:") else "Items: " + "/".join(re.sub(r"[^A-Z0-9]", "", re.sub(r"^ITEM_", "", x.strip().upper())) for x in l[7:].split("/")))
            else:
                x = l.strip()
                pre = "- " if x.startswith("- ") else ""
                x = x[2:] if pre else x
                held = ""
                if " @ " in x: x, held = x.split(" @ ")
                k = lambda v: re.sub(r"[^A-Z0-9]", "", re.sub(r"^(SPECIES|MOVE|ITEM)_", "", v.strip().upper()))
                lines.append(pre + k(x) + ("@" + k(held) if held else ""))
        out[name] = lines
    return out
def compare(stock: str, new: str) -> dict:
    a, b = norm(stock), norm(new)
    gdiff = [n for n in a if [l for l in a[n] if l.startswith("Gender")] != [l for l in b.get(n, []) if l.startswith("Gender")]]

    def canon(v):
        v = [l for l in v if not l.startswith("Gender")]
        return [("AI: " + " / ".join(sorted(l[4:].split(" / ")))) if l.startswith("AI:") else l for l in v]

    a = {n: canon(v) for n, v in a.items()}
    b = {n: canon(v) for n, v in b.items()}

    def strip_moves(v):
        return [l for l in v if not l.startswith("- ")]

    diff = [n for n in a if a[n] != b.get(n)]
    pinned = [n for n in diff if strip_moves(a[n]) == strip_moves(b.get(n, [])) and not [l for l in b[n] if l.startswith("- ")]]
    other = [n for n in diff if n not in pinned]
    detail = {n: list(difflib.unified_diff(a[n], b.get(n, []), "stock", "export", lineterm="", n=0))[:20] for n in other}
    return {"stock_trainers": len(a), "export_trainers": len(b), "only_in_export": sorted(set(b) - set(a)),
            "gender_differs": len(gdiff), "pinned_moves": len(pinned), "other": other, "other_detail": detail}


if __name__ == "__main__":
    args = sys.argv[1:]
    out = args[args.index("--out") + 1] if "--out" in args else None
    mx = int(args[args.index("--max-other") + 1]) if "--max-other" in args else 10**9
    slots = int(args[args.index("--slots") + 1]) if "--slots" in args else 0
    r = compare(Path(args[0]).read_text(), Path(args[1]).read_text())
    if out:
        Path(out).write_text(json.dumps(r, indent=1))
    print({k: v for k, v in r.items() if k != "other_detail"})
    for n, d in r["other_detail"].items():
        print("\n".join(d))
    sys.exit(1 if len(r["other"]) > mx or len(r["only_in_export"]) != slots else 0)
