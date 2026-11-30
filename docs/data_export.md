# Species, moves and items export

`upc export ROM TREE --species --moves --items [--data-dry-run]` writes values read from the ROM into the expansion's own
data files, field by field. The expansion keeps one table for all of its games (`src/data/pokemon/species_info/gen_*_families.h`,
`src/data/moves_info.h`, `src/data/items.h`), so there is no separate FRLG copy to fill: the flags are what keeps a build
that does not ask for them on the expansion's modernised values, and a hack's custom values override those values when
they are given.

With `--data-dry-run` nothing is written and the report lists every field where the ROM and the tree disagree. After a real
export the same dry run reports no difference at all (CI checks this), so the tree equals the ROM for every field below.

## Fields

| Kind | Written | Not written (gap) |
| --- | --- | --- |
| Species | base stats, types, catch rate, exp yield, EV yield, gender ratio, egg cycles, friendship, growth rate, egg groups, abilities 1 and 2 (the expansion's third slot, a hidden ability, is kept) | names, level-up learnsets, TM/HM and tutor compatibility, evolutions, held items, body colour, dex entries, graphics, cries |
| Moves | power, type, accuracy, pp, priority | names, effects, flags, target, secondary effect chance, descriptions |
| Items | price | names, hold effects, field and battle use, pocket, descriptions, TM numbering |

Only top-level fields are edited (`.accuracy` inside an `ADDITIONAL_EFFECTS` block is left alone), every branch of an
`#if` that sets a field gets the ROM value, and constants are written by name (`TYPE_FIRE`, `GROWTH_FAST`, `MON_GENDERLESS`).
Species and moves that FireRed knows under an old name are found through the expansion's own alias lines
(`MOVE_HI_JUMP_KICK = MOVE_HIGH_JUMP_KICK`).

## Vanilla FireRed against the expansion's data (dry run, pinned expansion commit)

These are the expansion's own changes, not export errors. Counts are species, moves or items whose value differs.

| Kind | Matched | Differences by field |
| --- | --- | --- |
| Species | 385 | exp yield 376, friendship 325 (`STANDARD_FRIENDSHIP` is 50 in the expansion, 70 in FireRed), abilities 103 (the expansion renamed or reordered some and added others), types 14 (Fairy and Steel retyping: Magnemite, Mr. Mime, Togepi, Marill, Snubbull, Ralts and relatives), base stats about 60 in total (Gen 6 and later stat updates, for example Pikachu and Charizard special stats), EV yield 7, catch rate 2 (Kyogre, Groudon) |
| Moves | 353 | accuracy 61, power 57, pp 32, priority 10 (Gen 4 to 9 move data updates behind `B_UPDATED_MOVE_DATA`) |
| Items | 245 | price 112 (`I_PRICE` updates, treasure items scaled by `TREASURE_FACTOR`) |

Not matched: 26 FireRed "old Unown" slots (the expansion has no counterpart), one move name, 129 empty item slots.
Expressions the evaluator cannot resolve (a few macros defined inside the species files) are counted as different, so the
real number of differences is at most the one shown.

## What CI proves

`export-check` runs the dry run (artifact `data-diff.json`), then a real export, rebuilds FireRed mode, runs the dry run
again and requires zero remaining differences, then boots the game and warps to Pallet Town (artifact `shots-data/`).
Unit tests (`tests/test_species.py`) cover the expression evaluator, field edits, nested fields, alias lookup and
idempotence on synthetic trees.

## Next

Level-up learnsets, TM/HM and tutor compatibility and evolutions need anchors in the ROM (the learnset pointer table and
the evolution table are not yet located by `upc`) and a writer for the expansion's `level_up_learnsets/gen_*.h`,
`teachable_learnsets` generation inputs and `.evolutions` macros. Names need a case policy (FireRed stores capitals, the
expansion title case).
