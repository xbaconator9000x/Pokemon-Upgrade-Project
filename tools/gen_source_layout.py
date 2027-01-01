#!/usr/bin/env python3
"""upc/data/source_layouts/STEM.json.gz: where an original's routines and things begin and where its addresses stand (upc/source_game.py).

    cd pokeemerald && make LDFLAGS='-Map ../../pokeemerald.map -q'      # -q keeps the linker's list of addresses; in the others it goes behind $(LD)
    python3 tools/gen_source_layout.py path/to/pokeemerald/pokeemerald.elf

Only numbers of places: nothing of the game is in it."""
import gzip
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc.source_game import DATA, Clean, stem  # noqa: E402

steps = lambda rows: [b - a for a, b in zip([0, *rows], rows)]  # noqa: E731
for elf in map(Path, sys.argv[1:]):
    c = Clean.read(elf, elf.with_suffix(".gba"))
    d = {"functions": steps([o for o, _, _ in c.functions]), "sizes": [s for _, s, _ in c.functions], "starts": steps(c.starts), "slots": steps(c.slots), "scripts": list(c.scripts), "begin": c.begin}
    DATA.mkdir(exist_ok=True)
    f = DATA / f"{stem(c.rom)}.json.gz"
    f.write_bytes(gzip.compress(json.dumps(d, separators=(",", ":")).encode(), 9, mtime=0))
    print(f.name, f.stat().st_size, "bytes", c.begin)
