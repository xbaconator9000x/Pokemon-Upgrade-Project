"""gen_hard_ref.py TREE: upc/data/hard_ref.json.gz, what upc.hardrom knows about Pokemon, moves, items and abilities by name.

A ROM has numbers and names. The team rules (upc.hard_teams) speak in the expansion's constants, so names are matched to those, and what a
ROM does not say plainly (what a move's effect number means, which Pokemon are legendary) comes from here."""
import gzip
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from upc import hard_moves                                                                      # noqa: E402

tree = Path(sys.argv[1])
data = hard_moves.load(tree)


def shown(text, head):
    """CONST -> the name written in its entry"""
    out, marks = {}, list(re.finditer(r"^\s*\[(" + head + r"\w+)\]\s*=", text, re.M))
    for i, m in enumerate(marks):
        b = text[m.end():marks[i + 1].start() if i + 1 < len(marks) else len(text)]
        n = re.search(r'\.(?:name|speciesName)\s*=\s*(?:COMPOUND_STRING|_|ITEM_NAME)\(\s*"([^"]*)"', b)
        if n:
            out[m[1]] = n[1]
    return out


names, rare = {}, set()
for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
    names.update(shown(f.read_text(), "SPECIES_"))
    for m in re.finditer(r"^\s*\[(SPECIES_\w+)\]\s*=(.*?)(?=^\s*\[SPECIES_|\Z)", f.read_text(), re.M | re.S):
        if re.search(r"\.is(?:Restricted|Sub)?Legendary\s*=|\.is(?:Mythical|UltraBeast|Paradox)\s*=", m[2]):
            rare.add(m[1])
moves, items = shown((tree / "src/data/moves_info.h").read_text(), "MOVE_"), shown((tree / "src/data/items.h").read_text(), "ITEM_")
abilities = shown((tree / "src/data/abilities.h").read_text(), "ABILITY_")
out = {"species": {k: [names.get(k, k[8:].replace("_", " ").title()), [s.hp, s.atk, s.defence, s.spe, s.spa, s.spd], list(s.types), s.rare, list(s.abilities), s.evolves] for k, s in data.species.items()}
       | {k: [n, [0] * 6, [], k in rare, [], []] for k, n in names.items() if k not in data.species},
       "moves": {k: [moves.get(k, k[5:].replace("_", " ").title()), m.type, m.category, m.power, m.accuracy, m.effect, m.priority, m.hits, m.drawback, m.recoil] for k, m in data.moves.items()},
       "items": items, "abilities": abilities, "chart": [[a, d, x] for (a, d), x in data.chart.items()]}
p = Path(__file__).resolve().parents[1] / "upc/data/hard_ref.json.gz"
p.write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))
print({k: len(v) for k, v in out.items()}, p.stat().st_size)
