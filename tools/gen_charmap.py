#!/usr/bin/env python3
"""Generate upc/data/charmap.json from a decomp's charmap.txt (pokefirered's, the byte source of truth) and check
that every control name also exists in the expansion's charmap.txt.  usage: gen_charmap.py <fr charmap> <exp charmap>"""
import json, re, sys
from pathlib import Path


def parse(path):
    chars, ctrl = {}, {}
    for line in Path(path).read_text().splitlines():
        line = line.split("@")[0].strip()
        m = re.fullmatch(r"'(.*)'\s*=\s*((?:[0-9A-F]{2} ?)+)", line)
        if m:
            bs = m[2].split()
            if len(bs) == 1:
                chars.setdefault(int(bs[0], 16), m[1].replace("\\'", "'").replace("\\\\", "\\").replace('\\"', '"'))
            continue
        m = re.fullmatch(r"([A-Z0-9_]+)\s*=\s*((?:[0-9A-F]{2} ?)+)", line)
        if m:
            ctrl.setdefault(m[2].strip(), m[1])
    return chars, ctrl


fc, fctrl = parse(sys.argv[1])
_, ectrl = parse(sys.argv[2])
renames = {}
exp_names = set(ectrl.values())
for seq, name in fctrl.items():
    if name not in exp_names:
        renames[name] = ({"LEFT_PAREN": "ROUND_LEFT_PAREN", "RIGHT_PAREN": "ROUND_RIGHT_PAREN"}.get(name))
out = {"chars": {str(k): v for k, v in sorted(fc.items())}, "ctrl": {k: v for k, v in sorted(fctrl.items())},
       "renames": {k: v for k, v in renames.items() if v}, "missing_in_expansion": sorted(k for k, v in renames.items() if not v)}
Path("upc/data/charmap.json").write_text(json.dumps(out, indent=0, sort_keys=True, ensure_ascii=False))
print(len(fc), "chars,", len(fctrl), "control names; renamed", out["renames"], "missing", len(out["missing_in_expansion"]))
