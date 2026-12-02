#!/usr/bin/env python3
"""Write upc/data/frlg_objgfx.json (object event graphics ids and palette tags by name) from a pret/pokefirered checkout.

Usage: tools/gen_objgfx.py PATH_TO_POKEFIRED
"""
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
h = (root / "include/constants/event_objects.h").read_text()
gfx = {int(m[2], 0): m[1] for m in re.finditer(r"#define (OBJ_EVENT_GFX_\w+)\s+(\d+|0x[0-9A-Fa-f]+)\b", h)}
m_src = (root / "src/event_object_movement.c").read_text()
tags = {int(m[2], 0): m[1] for m in re.finditer(r"#define (OBJ_EVENT_PAL_TAG_\w+)\s+(0x[0-9A-Fa-f]+)\b", m_src)}
out = {"gfx": {str(k): v for k, v in sorted(gfx.items()) if k < 240}, "pal_tags": {str(k): v for k, v in sorted(tags.items())}}
Path(__file__).resolve().parent.parent.joinpath("upc/data/frlg_objgfx.json").write_text(json.dumps(out, indent=0, sort_keys=False) + "\n")
print(len(out["gfx"]), "graphics,", len(out["pal_tags"]), "palette tags")
