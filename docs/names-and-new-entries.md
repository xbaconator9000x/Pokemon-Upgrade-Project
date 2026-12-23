# Names, forms and a hack's own moves, items and species (23 December 2026)

Every exporter finds a hack's species, move, item or ability through one table: the hack's number to the expansion's constant. That
table is filled in by name. This page says how, because most of what used to go missing went missing here.

## Finding the live table

A hack that moves a table usually leaves the old one behind, and the old one still looks right. The search now trusts the code: when
the game's own code reads a place past the retail game's end, that is the table (`upc/literals.py`). For move data the ROM header names
it, at an odd address in Unbound. This changed, for Radical Red and Unbound: ability names, egg moves, trainer class money, TM and
tutor compatibility, and all of Unbound's move numbers.

## Matching names

1. The same name, ignoring case, spaces and punctuation.
2. A short list of known other names (`upc/data/name_aliases.json`): Link Cable and Link Stone are the Linking Cord, Health Wing is
   Health Feather.
3. CFRU's own table of shortened move names (`upc/data/cfru_names.json`, made by `tools/gen_cfru_names.py`).
4. A shortened name that fits one full name only, word by word ("HiHorsepower", "Kow. Cleave"). For moves the type must agree too.

A name matched by 2 to 4 is not copied over the expansion's full name.

## Forms

Hacks give a form the name of its species. `upc/species_names.py` tells them apart by the Dynamic Pokemon Expansion's numbering where the
hack keeps it (`upc/data/dpe_species.json`), and otherwise by types and base stats. A form that only looks different and has the same
data (a female Unfezant) stays the species.

Two ids never share a constant. Ghost Grey renamed Blastoise's slot to Lichtoise and put Blastoise in another slot: Lichtoise now takes
the constant of a species the hack dropped, with its own name, stats and pictures. It had 34 such pairs.

## New entries (`upc/export_new.py`)

What the expansion does not have gets an entry of its own, and the normal exporters fill it in.

| Hack | Moves | Items | Species and forms | Abilities |
|---|---|---|---|---|
| Odyssey | 104 | 16 | 0 | 1 |
| Radical Red | 7 | 30 | 28 or so | about 17 |
| Unbound | 2 | 17 | 9 | about 8 |
| Ghost Grey | 11 | 3 | 0 | 2 |
| J&J v1.2 | 0 | 6 | 0 | 0 |
| Ash Gray | 0 | 1 | 3 | 0 |

- A new move borrows an animation by type (`ANIMS`). The hack's own animation is not carried.
- A new item works like the known item with the same use routine in the hack (a stone, a potion).
- A new ability has its name and text only. Its effect is code of the hack's battle engine.

## Move effects (`upc/battle_scripts.py`)

FireRed has 214 move effects. A hack adds more, or puts its own battle script in an old slot. The scripts use FireRed's commands, so
the exporter follows them and writes down what they do: damage, a status with a chance, stats up or down. Odyssey's effect 55 raises
accuracy in FireRed and is an attack that can freeze in the hack. A condition ("double power if statused") and the hack's own commands
(0xF8 and up) are not carried; `move_effects.own_scripts_partly_carried` in the export report lists those moves.

## TMs

CFRU hacks have 120 TMs. All of them are exported, with the 16-byte compatibility rows and the longer tutor lists, and the bag gets room
for them. The save gives up the e-Reader and Mystery Gift buffers when the hack's bag needs their space.
