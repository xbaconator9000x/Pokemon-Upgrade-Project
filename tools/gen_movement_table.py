#!/usr/bin/env python3
"""Generate upc/data/movement_firered.json from pokefirered's own sources.

usage: gen_movement_table.py <pokefirered checkout> upc/data/movement_firered.json

Movement scripts are byte streams of MOVEMENT_ACTION_* ids, and the ids differ between pokefirered and
pokeemerald-expansion, so each byte is decoded to the macro name (walk_down, face_up, ...) and re-emitted as
a macro. Writes {"macro": {id: macro name}, "const": {id: MOVEMENT_ACTION_*}}.
"""
import json
import re
import sys
from pathlib import Path

fr = Path(sys.argv[1])
consts = {}
for m in re.finditer(r"#define\s+(MOVEMENT_ACTION_\w+)\s+(0x[0-9A-Fa-f]+|\d+)\b", (fr / "include/constants/event_object_movement.h").read_text()):
    consts[m[1]] = int(m[2], 0)
macro = {}
for m in re.finditer(r"create_movement_action\s+(\w+),\s*(\w+)", (fr / "asm/macros/movement.inc").read_text()):
    if m[2] in consts:
        macro.setdefault(str(consts[m[2]]), m[1])
by_val = {}
for n, v in consts.items():
    by_val.setdefault(str(v), n)
out = {"source": "pret/pokefirered", "macro": macro, "const": by_val}
Path(sys.argv[2]).write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
print(len(macro), "macros", len(by_val), "constants")
