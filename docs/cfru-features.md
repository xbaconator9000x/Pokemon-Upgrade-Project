# CFRU features in a port (24 December 2026)

CFRU is the engine under Unbound and Radical Red. What the converter carries of it, and how it finds it. Nothing here is written for one
ROM: each part is recognised by its code or its tables, and left out when it is not there.

| Feature | Where | Notes |
|---|---|---|
| Battle flags (no catching, inverse, double wild, custom moves, level scaling and so on) | `upc/export_cfru.py` | The flag numbers differ by hack. They are read from the code of raid specials 0x117 and 0x118. |
| Raid dens | `upc/raids.py` | Species, stars, levels, partners and rewards from the hack's tables. The boss has more HP and its shield. Any three Pokemon may be taken. |
| Battles against two trainers, and beside a partner | `upc/partners.py` | Beside a partner you fight with three Pokemon: the ones chosen, or the first three that can. The rest are given back after the battle. |
| Battle facility: teams, points, records, random and given Pokemon | `upc/export_scripts.py`, `upc/script_code.py` | Runs on the expansion's Battle Tower. |
| Swarms, size records, catching lesson | `upc/script_code.py` | |
| 24 added ways to evolve | `upc/export_learnsets.py` | By sex, day or night, hours, place, tile, move, move type, held item, party member, weather, nature, critical hits. |
| Player and partner back pictures | `upc/export_graphics.py` | |
| Names longer than their field | `firered.long_name` | The entry holds a pointer. Unbound has 33 items like this; 26 of them were lost before. |

## Not carried

- Raids: the picture shown before the battle, the shield sprites, the boss's Max Moves and the ten turn limit.
- Outfits, the randomiser, New Game Plus, tier rules, the larger PC and the hack's own option screens. (The DexNav is the expansion's; see limits.md.)
- What a hack's own new abilities do, and animations for its own new moves.
- The hack's Pokedex sorting lists. The port sorts by the expansion's.
- Level caps are carried when the hack has one of its own (Radical Red). The converter's difficulty options add none.
- Saves made in a CFRU hack: the save converter does not read that layout.
