#!/usr/bin/env python3
"""Write the ordered `special` table (index -> name) from a decomp's data/specials.inc.

    python3 tools/gen_specials.py /path/to/pokefirered upc/data/specials_firered.json
"""

import json
import re
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
names = []
for line in (root / "data/specials.inc").read_text().splitlines():
    m = re.match(r"\s*def_special\s+(\w+)", line.split("@")[0])
    if m and m.group(1) != "ptr":
        names.append(m.group(1))
out.write_text(json.dumps(names))
print(f"{root.name}: {len(names)} specials")
