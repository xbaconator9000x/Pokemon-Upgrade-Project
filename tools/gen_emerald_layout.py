#!/usr/bin/env python3
"""upc/data/emerald_layout.json.gz: where the original Emerald's routines and things begin and where its addresses stand (upc/emerald_source.py).

    cd pokeemerald && make LDFLAGS='-Map ../../pokeemerald.map -q'      # -q keeps the linker's list of addresses
    python3 tools/gen_emerald_layout.py path/to/pokeemerald

Only numbers of places: nothing of the game is in it."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc.emerald_source import DATA, Clean  # noqa: E402

root = Path(sys.argv[1])
c = Clean.read(root / "pokeemerald.elf", root / "pokeemerald.gba")
steps = lambda rows: [b - a for a, b in zip([0, *rows], rows)]  # noqa: E731
d = {"functions": steps([o for o, _, _ in c.functions]), "sizes": [s for _, s, _ in c.functions], "starts": steps(c.starts), "slots": steps(c.slots), "scripts": list(c.scripts)}
DATA.write_bytes(gzip.compress(json.dumps(d, separators=(",", ":")).encode(), 9, mtime=0))
print(DATA, DATA.stat().st_size, "bytes")
