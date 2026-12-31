"""Rebuild upc/data/table_literals.json from the vanilla decomp builds: gen_table_literals.py <dir with the .gba files>"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import upc  # noqa: E402,F401  (installs the fallbacks; build() uses the original anchors)
from upc import literals  # noqa: E402
from upc.rom import Rom  # noqa: E402

d = Path(sys.argv[1])
out = json.loads(Path(literals.DATA).read_text())
for name in ("pokefirered", "pokefirered_rev1", "pokeleafgreen", "pokeleafgreen_rev1", "pokeemerald",
             "pokeruby", "pokeruby_rev1", "pokeruby_rev2", "pokesapphire", "pokesapphire_rev1", "pokesapphire_rev2"):
    if not (d / f"{name}.gba").is_file():
        continue
    r = Rom.load(d / f"{name}.gba")
    out[literals.version_key(r)] = literals.build(r)
    print(name, literals.version_key(r), len(out[literals.version_key(r)]))
(Path(literals.DATA)).write_text(json.dumps(out, indent=0, sort_keys=True))
