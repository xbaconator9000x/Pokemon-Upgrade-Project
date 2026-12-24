# Data export: species, moves, items, learnsets, evolutions, encounters, text

`upc export ROM TREE --data` (or `--all`, which adds trainers, maps, scripts and tilesets) writes values read from the ROM
into the expansion's own data files, field by field. The expansion keeps one table for all of its games, so there is no
separate FRLG copy to fill: the flags are what keeps a build that does not ask for them on the expansion's modernised
values, and a hack's custom values override those values when they are asked for.

With `--data-dry-run` nothing is written and the report lists every field where the ROM and the tree disagree. After a real
export the same dry run reports no difference at all (CI checks this for every row below), and a second real export changes
nothing.

Flags: `--species --moves --items` (numbers), `--effects` (move effects), `--graphics` (pictures, palettes, icons), `--learnsets` (level-up, egg moves, TM/HM and tutor compatibility),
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
| Moves | power, type, accuracy, pp, priority, target, the flags makes contact, ignores Protect, Magic Coat, Snatch and Mirror Move (banned), King's Rock (damaging moves only), name, description | `moves_info.h` | the expansion's other flags and fields (category, contest data, animations, Z-moves) |
| Move effects | the effect (`.effect`), the effect-linked fields (`criticalHitStage`, `multiHit`, `strikeCount`, `explosion`, `thawsUser`, `healingMove`, a one-line `.argument`) and the whole `.additionalEffects` list (burn, paralysis, flinch, stat changes, recoil, trapping, and so on) with the ROM's secondary effect chance | `moves_info.h` | see "Move effects" below |
| Species graphics | front and back picture, normal and shiny palette, party icon with its palette index, footprint | `graphics/pokemon/<species>/`, `.iconPalIndex` | picture offsets and animations, cries, species the ROM does not have |
| Trainer graphics | front picture and palette of every trainer picture the expansion has a constant for | the files `src/data/graphics/trainers.h` names | back pictures, overworld sprites |
| Item graphics | 24x24 icon and palette of every item the expansion has | the files `src/data/graphics/items.h` names | |
| Items | price, name, description | `items.h` | hold effects, field and battle use, pockets, TM numbering |
| Abilities | name and description | `abilities.h` | AI ratings, flags |
| Trainer classes | class name and prize money of the FRLG classes | `battle_main.c` (`gTrainerClasses`) | ball choice |
| Map sections | region map names | `region_map_sections.json` | positions and sizes |
| Region map layout (`--region-map`) | which map section is in each square of the four FRLG Town Maps | `region_map_layout_{kanto,sevii123,sevii45,sevii67}.h` | the dungeon layer, section positions and sizes, map graphics |

Only top-level fields are edited, every branch of an `#if` that sets a field gets the ROM value, constants are written by
name (`TYPE_FIRE`, `GROWTH_FAST`, `MON_GENDERLESS`, `ITEM_*`, `MOVE_*`). Species, moves and items that FireRed knows under an
old name are found through the expansion's own alias lines (`MOVE_HI_JUMP_KICK = MOVE_HIGH_JUMP_KICK`), and names that differ
only by underscores (`MOVE_SMELLING_SALT`, `MOVE_SMELLINGSALT`) are matched too.

### Text policy

This is the policy of `--look expansion`. With `--look own` (the default) and `words`, a text is the ROM's to the letter, capitals included.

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

### Move effects

FireRed gives a move one effect id and one secondary effect chance. The expansion has a generic `EFFECT_HIT` plus an
`.additionalEffects` list for every secondary effect, and separate effects for the rest. `upc/data/move_effects.json`
(generated by `tools/gen_move_effects.py` from pret/pokefirered and the expansion at the pinned commit, expansion
configuration evaluated as Generation 3) holds, for each of FireRed's 209 used effect ids, the expansion's form of it: the
`.effect`, the linked fields and the additional effects, with the chance marked `$CHANCE` where FireRed's secondary chance
belongs. A hack that gives Fire Punch `EFFECT_PARALYZE_HIT` and a 35 % chance arrives as paralysis at 35 %; a move that
FireRed gives `EFFECT_HIGH_CRITICAL` arrives with `.criticalHitStage = 1` (CI checks these three cases, see
`tools/make_edited_hack.py`). Rules:

- A tree value is compared after evaluating the expansion's own configuration, so a branch like `B_UPDATED_MOVE_DATA >= GEN_2 ? 10 : 30`
  that already equals the ROM is left alone; one that differs is replaced by a plain number (every `#if` branch of a
  field gets it).
- A chance of 0 in the ROM drops the effect (FireRed never applies it; the expansion would always apply it).
- Trapping moves keep their message by move (Bind, Wrap, Fire Spin, Clamp, Whirlpool, Sand Tomb); another move with the
  trapping effect gets the Wrap message. Two-turn moves, semi-invulnerable moves and Struggle keep the expansion's
  `.argument` (a message id per move); Struggle is never edited.
- Fields the expansion has but FireRed does not (a Generation 4+ flinch on Waterfall, Heal Block's `healingMove` flag) are
  removed from the moves FireRed has: the result plays as FireRed does. A move FireRed does not have is never touched.
- The physical and special category is the expansion's own `B_PHYSICAL_SPECIAL_SPLIT` setting (FireRed's type based split is
  the expansion's Gen 3 behaviour), so `.category` is not written.
- King's Rock: the expansion lists the moves that ignore it (`.ignoresKingsRock`), FireRed the moves it affects (flag bit 32).
  Only damaging moves are written (the expansion never applies it to status moves).
- Effect ids no vanilla move uses (`EFFECT_UNUSED_60`, `6E`, `83`, `8D`, `A3`) have no expansion counterpart. A move that
  uses one is left alone and `upc doctor` lists it as an unmapped `move_effect`. Stat-changing effects no vanilla move uses
  (accuracy, evasion and Special Attack/Defense up and down, Evasion down hit) are mapped by rule to `EFFECT_STAT_CHANGE`
  and `MOVE_EFFECT_STAT_MINUS` entries; they are not tested against a ROM.

### Graphics

`--graphics` reads FireRed's picture tables by structure (runs of `{ptr, 0x800, species}` entries, palette tables by tag,
the icon table, the footprint table, the item icon table) and writes PNG and `.pal` files the way the expansion's build
reads them (`gbagfx` turns them back into exactly the ROM's bytes; the decoders were checked against the expansion's own
files, which equal FireRed's for most species).

Policy: the ROM's art wins for every species, trainer picture and item the ROM has, as its numbers do. A file is written
when its pixels (palette indexes) or colours (RGB555) differ from the ROM. Both the default and the `_gba` file variants of a
species are written, so the result does not depend on the expansion's `P_GBA_STYLE_SPECIES_*` settings. A vanilla export
therefore replaces the expansion's Generation 4/5 style art of the 385 FireRed species with FireRed's own; to keep
the expansion's art leave `--graphics` out. Species the ROM does not have are never touched. The expansion's front sheet holds two
animation frames, FireRed has one: frame 2 becomes a copy of frame 1. Pictures two items or species share (Sacred Ash and
Metal Powder share an icon file) are not written when the ROM disagrees with itself; they are listed as `conflicts`.

Against the expansion's own FireRed-style (`_gba`) art, a vanilla ROM differs for: front pictures 163 of 383 species, back 51,
palettes 134, shiny palettes 78, icons 2. The 62 trainer pictures the expansion has equal FireRed's exactly; of 245 item
icons 5 palettes and 2 pictures differ (Blue Orb, Red Orb, Metal Powder, Sacred Ash, Stardust).

### Picture sizes and offsets

The ROM's front and back picture coordinate tables (`{size, y_offset}` per species, padded to four bytes, found by a vote over
four windows of vanilla values) are written into `frontPicSize`, `frontPicYOffset`, `backPicSize` and `backPicYOffset`. The whole
expression is replaced, so the expansion's `P_GBA_STYLE_SPECIES_GFX` choice no longer matters and the offsets agree with the
art written above. Against the expansion as pinned, 12 of 385 species differ for each field.

### Overworld sprites

`--graphics` also carries the overworld sprite sheets (people, the player, Pikachu, objects) and the palette of each
palette tag. The ROM's object event graphics table (152 entries) is found by structure: a run of pointers to
`ObjectEventGraphicsInfo` structs. Each entry's pic table lists its frames, and the palette tag finds its colours in the
palette table. In the tree the same graphic is found by constant name (a FireRed name that Emerald also has is taken as the
expansion's `_FRLG` constant), and its `sPicTable_*` entries are matched with the ROM's entries one for one: each names a sheet
PNG and a frame number (`overworld_ascending_frames` means the sheet's frames in order). Frames are stored in `-mwidth 2
-mheight 4` order, one 16x32 frame after another, and the sheet PNG puts them side by side.

A graphic is skipped (and listed under `frame_mismatch`) when the two pic tables do not have the same number of frames or the
frame size differs, or when a frame number falls outside the sheet. Sheets built from several files (the Emerald running and
walking pairs) are not written. Two graphics that share a sheet with different art are listed under `conflicts` and nothing
is written for that file. Against a vanilla FireRed ROM 140 of 152 graphics match the expansion's pic tables and only
Old Man 2 differs from the art the expansion already has; the rest are the Emerald-only or unusual entries the report lists
(Town Map, Seagallop, S.S. Anne and a few where the frame counts differ).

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
| Moves | 353 | accuracy 61, power 57, pp 32, priority 10, target 7, ignores Protect 14, Magic Coat 10, contact 5, Mirror Move 8, Snatch 5, King's Rock 96; descriptions 311, names 3 |
| Move effects | 353 | additional effects 11 (Acid and Crunch lower Defense, not Special Defense; Growth, Minimize, String Shot, Sweet Scent and Tail Glow use their Gen 3 stat steps; Poison Fang's chance; Waterfall's and Volt Tackle's Gen 4 additions; Low Kick's Gen 1 ladder), critical hit stage 1 (Razor Wind), Gen 6 healing flag 5 (the absorbing moves) |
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

## Region map layout

The ROM keeps four grids of `[2][15][22]` section ids (map layer, dungeon layer). They are found by structure (a pointer
to 660 bytes of Kanto/Sevii ids, mostly empty), so a grid a hack has moved is followed. The expansion keeps only the map
layer, as `[15][28]` grids with FireRed's 22 columns on the left. Each ROM grid is paired with the tree grid it most
resembles and only differing squares are rewritten.

The report also has:

- `conflicts`: a region that could not be paired without guessing (two live grids look like it, or none does, as with a
  completely new map). Nothing is written for that region.
- `unmapped`: squares holding a section the tree does not define. They are left as they were.
- `check_positions`: sections whose squares changed. Check their `x`, `y`, `width` and `height` by hand, as these are
  not rewritten.
- `dungeon_layer`: every occupied square of the ROM's dungeon layer, for hand comparison. The exporter reads no grid for
  it from the tree and writes none.

CI runs it on vanilla FireRed (four regions paired, no differences) and on a copy with one edited square (the square
arrives, then no differences remain).

## Not carried by the data flags

Item hold and use effects, the expansion's other move flags, trainer back pictures, species animations, region map section
positions and the dungeon layer, and all machine code. Music and cries are separate ([music.md](music.md)), and interface
graphics go through `upc resolve`. The full list is in [limits.md](limits.md).

## Matching by name

`upc/species_names.py` reads the hack's species, move, ability and item name tables and matches each name to the
expansion's constant, ignoring case, spaces and punctuation. Every exporter shares the result. Names a clean ROM has
change nothing.

## Species past the retail 412

The species count comes from the hack: the names table (`species_names.hack_names`), bounded by the unbroken run of the
level-up learnset pointer table, and never below 412. On vanilla FireRed and LeafGreen it is 412.

An added id is written to the expansion species with the same name. If a lower id already holds that species (hacks give
forms the base name), the higher id is skipped, and Mega, Gigantamax and Primal constants are never matched.

| Data | Added species |
| --- | --- |
| Base stats and the other `--species` fields | carried |
| Level-up learnsets | carried (an empty list leaves the expansion's) |
| Egg moves | carried when the hack's egg list covers added species |
| Evolutions | carried, including the 16 slot table CFRU hacks use |
| TM, HM and tutor compatibility | not read for any species of such a hack: the expansion's lists are kept |
| Pictures, names, Pokedex text | not carried |

On an expanded hack, a species with any evolution that cannot be translated (a custom method, an unmatched target or
item) keeps the expansion's whole list and is reported under `kept_from_expansion`. CFRU's Mega and Gigantamax entries
(methods 254 and 253) are ignored.
