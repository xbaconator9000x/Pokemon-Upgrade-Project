"""CFRU's shortened move names -> the expansion's constants (upc/data/cfru_names.json): every hack on CFRU starts from this table.

    python3 tools/gen_cfru_names.py CFRU_SOURCE EXPANSION_TREE OUT.json"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from upc.species_names import norm  # noqa: E402

cfru, tree, out = map(Path, sys.argv[1:4])
flat = lambda s: s.replace("_", "").lower()
ours = {flat(n): n for n in re.findall(r"^\s+(MOVE_\w+)", (tree / "include/constants/moves.h").read_text(), re.M)}
ids = {}
for n, v in re.findall(r"#define\s+(MOVE_\w+)\s+(0x\w+|\d+)", (cfru / "include/constants/moves.h").read_text()):
    ids.setdefault(int(v, 0), n)
names = {}
of = {flat(n): i for i, n in reversed(ids.items())}
# the table's entries are in the order of the ids: one whose label has another spelling takes the id after its neighbour's
last = -1
for label, name in re.findall(r"#org @NAME_(\w+)\n(.+)", (cfru / "strings/attack_name_table.string").read_text()):
    last = of.get(flat("MOVE_" + label), last + 1)
    n = flat(ids.get(last, ""))
    if n in ours:
        names.setdefault(norm(name), ours[n])
    elif last < 800:
        print("not in the expansion:", ids.get(last), name)
out.write_text(json.dumps({"moves": dict(sorted(names.items()))}, indent=0) + "\n")
print(len(names))
