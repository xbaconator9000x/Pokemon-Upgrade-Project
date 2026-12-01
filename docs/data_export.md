# Data export: species, moves, items, learnsets, evolutions, encounters, text

`upc export ROM TREE --data` (or `--all`, which adds trainers, maps, scripts and tilesets) writes values read from the ROM
into the expansion's own data files, field by field. The expansion keeps one table for all of its games, so there is no
separate FRLG copy to fill: the flags are what keeps a build that does not ask for them on the expansion's modernised
values, and a hack's custom values override those values when they are asked for.

With `--data-dry-run` nothing is written and the report lists every field where the ROM and the tree disagree. After a real
export the same dry run reports no difference at all (CI checks this for every row below), and a second real export changes
nothing.

Flags: `--species --moves --items` (numbers), `--learnsets` (level-up, egg moves, TM/HM and tutor compatibility),
`--evolutions`, `--encounters`, `--text` (names, descriptions, dex entries, ability text, trainer classes, map section names), `--data` for
all of them.

## What is written

| Kind | Written | Where | Not written (gap) |
| --- | --- | --- | --- |
| Species numbers | base stats, types, catch rate, exp yield, EV yield, gender ratio, egg cycles, friendship, growth rate, egg groups, abilities 1 and 2 (the third slot, a hidden ability, is kept) | `species_info/gen_*_families.h` | safari flee rate, cries, graphics |
| Species text and dex | species name, category, height, weight, dex text, body colour, common and rare held items, dex picture scale and offsets | same | the "unused" second dex page |
| Level-up learnsets | every move and level, in ROM order | `level_up_learnsets/gen_*.h` (every generation file gets the ROM's list) | |
| Egg moves | per species list, a new array is added when the tree has none | `egg_moves.h` | |
| TM/HM and tutor compatibility | the ROM's level-up, TM/HM and tutor moves per species go into `all_learnables.json`; the expansion's helper derives `teachable_learnsets.h` from it at build time | `all_learnables.json` | see "Teachable moves" below |
| Evolutions | every method FireRed has (level, trade, trade with item, stone, friendship, friendship by day or night, Attack against Defense, Silcoon and Cascoon, Ninjask and Shedinja, beauty) | `.evolutions` | |
| Wild encounters | land, water, rock smash and fishing tables, the encounter rate of each table and every slot, for the ROM's own version (BPRE writes the `_FireRed` entries, BPGE the `_LeafGreen` ones) | `wild_encounters.json` | slot rates (fixed by the expansion's `fields` block, equal to FireRed's) |
| Moves | power, type, accuracy, pp, priority, target, the flags makes contact, ignores Protect, Magic Coat, Snatch and Mirror Move (banned), name, description | `moves_info.h` | effects, secondary effect chance, King's Rock and the expansion's other flags |
| Items | price, name, description | `items.h` | hold effects, field and battle use, pockets, TM numbering |
| Abilities | name and description | `abilities.h` | AI ratings, flags |
| Trainer classes | class name and prize money of the FRLG classes | `battle_main.c` (`gTrainerClasses`) | ball choice |
| Map sections | region map names | `region_map_sections.json` | positions and sizes |

Only top-level fields are edited, every branch of an `#if` that sets a field gets the ROM value, constants are written by
name (`TYPE_FIRE`, `GROWTH_FAST`, `MON_GENDERLESS`, `ITEM_*`, `MOVE_*`). Species, moves and items that FireRed knows under an
old name are found through the expansion's own alias lines (`MOVE_HI_JUMP_KICK = MOVE_HIGH_JUMP_KICK`), and names that differ
only by underscores (`MOVE_SMELLING_SALT`, `MOVE_SMELLINGSALT`) are matched too.

### Text policy

FireRed stores names in capitals and the expansion modernised capitalisation and some wording. A text is compared on its
letters and digits only (case, spaces, punctuation and line breaks ignored) and left alone when that matches, so a vanilla
ROM changes only real wording differences. A text that differs is written from the ROM: names in title case (`BULBASAUR`
becomes `Bulbasaur`, a hyphen or space starts a new word), descriptions with the ROM's line breaks (`\n`, `\p` and `\l` are
kept), map section names as the ROM has them. Strings the expansion builds from macros (a `BINDING_TURNS` define inside a
description) cannot be compared; they are counted as `unparsed` and never overwritten.

### Teachable moves

The expansion does not store which species can learn which TM. It builds `teachable_learnsets.h` at build time from
`all_learnables.json` (every move a species can learn by any method), its TM list (`include/constants/tms_hms.h`), the tutor
moves found in scripts and a list of universal moves. The exporter replaces each ROM species' entry in `all_learnables.json`
with the ROM's level-up, TM/HM and tutor moves. The result is exact for moves in the expansion's TM and tutor lists, but a
TM move the species learns by level-up is teachable too (the expansion's rule), and the universal moves are added for
everyone. Compatibility for a TM the expansion does not have cannot be expressed.

### Evolutions

FireRed's Silcoon and Cascoon methods are written with the expansion's own Wurmple conditions
(`IF_PID_UPPER_MODULO_10_GT 4` and `LT 5`), and Shedinja as `EVO_SPLIT_FROM_EVO` without the Poke Ball condition the
expansion adds in Gen 4 mode. The ROM's list replaces the expansion's, so evolutions that only exist after Gen 3 (Gallade,
Probopass, Weavile and so on) are removed for the species the ROM knows, as in the game being converted; a species without a
FireRed evolution loses its `.evolutions` line.

## Vanilla FireRed against the expansion's data (dry run, pinned expansion commit)

These are the expansion's own changes, not export errors. Counts are species, moves or items whose value differs.

| Kind | Matched | Differences by field |
| --- | --- | --- |
| Species numbers | 385 | exp yield 376, friendship 325 (`STANDARD_FRIENDSHIP` is 50 in the expansion, 70 in FireRed), abilities 103, types 14 (Fairy and Steel retyping), base stats about 60 in total (Gen 6 and later stat updates), catch rate 2, EV yield 8 |
| Species text and dex | 385 | dex text 382, dex picture offsets and scales about 100 to 360 each, held items 38 and 132 (Gen 4+ wild held items), body colour 1 (Castform) |
| Level-up | 385 | 382 (the expansion carries Gen 4 to 9 learnsets) |
| Egg moves | 165 | 165 |
| Teachables | 382 | 382 |
| Evolutions | 385 | 45 (post-Gen 3 additions and conditions) |
| Wild encounters | 132 headers | none: the expansion's FireRed entries equal the ROM's |
| Moves | 353 | accuracy 61, power 57, pp 32, priority 10, target 7, ignores Protect 14, Magic Coat 11, contact 5, Mirror Move 9, Snatch 5; descriptions 311, names 3 |
| Abilities | 76 | descriptions 41 |
| Items | 245 | price 112; descriptions 226, names 9 |
| Trainer classes | 49 | none |
| Map sections | 100 | 1 (`MAPSEC_SPECIAL_AREA`) |

Not matched: the 25 "old Unown" slots and the two special Unown forms (the expansion has no counterpart), 129 empty item
slots and the items past the FireRed table, 40 item names that are TM/HM placeholders.

## What CI proves

`export-check` runs the dry run (artifact `data-diff.json`), runs `upc doctor` on the vanilla ROM and requires every table
found and nothing unmapped beyond the known vanilla set, then a real export with `--data`, rebuilds FireRed mode, runs
the dry run again and requires zero remaining differences in every row above, and boots the game and warps to Pallet Town
(artifact `shots-data/`). Unit tests (`tests/test_species.py`, `tests/test_learnsets.py`, `tests/test_encounters_doctor.py`)
cover the expression evaluator, field edits, readers on synthetic ROM tables, evolution mapping, learnset round trips, text
comparison and writing, encounters, trainer classes and the doctor.

## Not carried (known gaps)

Move effects, secondary effect chances and King's Rock, item hold and use effects, graphics and palettes of species, trainers and items, cries, music, the
region map layout, and all machine code. `upc doctor` lists these on every run.
