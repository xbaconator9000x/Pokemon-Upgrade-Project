# What the tool does not carry from real hacks

This is the state of 6 December 2026. Much of it has been carried since: see [names-and-new-entries.md](names-and-new-entries.md),
[relinker.md](relinker.md) and the registers in `upc/reviews/`.

Measured on 6 December 2026 by comparing each hack ROM with the vanilla build it was made from, then checking each difference
against what `export` and `resolve` write. Read it as an evidence based to do list.

## Method

- `upc/gaps.py` walks every global symbol in the vanilla pokefirered linker map. A data symbol counts as changed when its bytes
  differ in place, or when a pointer to it now points at bytes that differ (a table moved to free space and edited). A function
  counts as changed when its instructions differ, and `upc/classify.py` says how (data, constant, retarget, hook, logic).
  `python3 tools/gap_report.py --vanilla DIR NAME=rom.gba ...` prints the tables below.
- Each changed symbol goes into an area of the game (`DATA_AREAS` in `upc/gaps.py`), with a visibility score from 1 (nobody
  would notice) to 5 (every player sees it in the first hour) and the step that carries it, if any.
- The interface and text rows were then checked against dry runs of `upc resolve` on each hack (`skipped`, `not_located`, and the
  text step's kept and missing counts).

Hacks scanned: Ash Gray 4.5.3, Rocket Edition, Unbound 2.1.1 and Odyssey 4.1.1, all on FireRed 1.0 (Unbound and Odyssey are the
official patches applied to the clean 1.0 dump). Two of the six ROMs in the test repo are not hacks. The file called Squirrels
FireRed is a clean FireRed 1.0 dump (CRC dd88761c) and the one called Ultra Violet is a clean FireRed 1.1 dump (CRC 84ee4776), so
both diff to nothing. A real Ultra Violet ROM, and any LeafGreen or
Sapphire hack, are still needed. (Pokemon Snakewood, a Ruby hack, came later; see limits.md.)

Caveat on the counts. A symbol's extent runs to the next global symbol, so static data after it can make it look changed. The
counts are upper bounds. Where it mattered I read the table itself: enemy elevation changes in two hacks (Odyssey 36 species,
Unbound 55), not four, and item effects change in three (Rocket 4 items, Odyssey 21, Unbound 29), not four.

## Ranked gaps

Score is hacks that change it times visibility. Only things that were not fully carried before this run are listed.

| # | Gap | Hacks | Visibility | Score | Status after this run |
|---|---|---|---|---|---|
| 1 | Custom code: new battle rules, engine features, inserted routines | 4 of 4 | 5 | 20 | Not carried. Needs hand porting; `codediff --classify` finds it. Unbound changes 221 overworld, 219 battle and 184 menu functions, over half of them hooks or logic. |
| 2 | Trainer back pictures (the player's battle sprite, Pokedude, Old Man) | 4 of 4 | 5 | 20 | **Carried this run** (`--graphics`). |
| 3 | Screens the expansion draws with its own art: summary screen, bag, shop, TM case, berry pouch, battle terrain | 3 of 4 | 5 | 15 | PC box wallpapers are carried since 24 December 2026, the rest is not, and a screen is left whole when its tilemap is another drawing. Not carried. `resolve` finds the hack's art but the expansion has no file of the same shape (Odyssey 81 and Unbound 73 assets skipped as "no counterpart", Ash Gray 8). |
| 4 | Type chart and type names | 4 of 4 | 4 | 16 | **Carried this run** (`--rules`). |
| 5 | Menu and engine text with no matching string: quest log, union room, dex categories, PC and start menu text, battle messages | 4 of 4 | 4 | 16 | Partly. Rewritten strings the expansion words the same way are carried (Rocket 219, Unbound 170, Odyssey 98, Ash Gray 11); 227, 154, 90 and 3 have no match, because the expansion has no such string or no such screen. |
| 6 | Move animations, battle scripts and sprite templates | 4 of 4 | 4 | 16 | Not carried. Mostly Unbound (48 symbols); the others change a few. |
| 7 | Item effects: healing amounts, stat boosts, status cures (`gItemEffectTable`) | 3 of 4 | 4 | 12 | Resolved 24 December 2026: no hack tested changes a healing amount. They change X items to the expansion's values and make items evolve Pokemon; those items now work from the bag. |
| 8 | Enemy sprite elevation (flying and floating species) | 2 of 4 | 3 | 6 | **Carried this run** (`--rules`). |
| 9 | Shiny odds | 2 of 4 | 3 | 6 | **Carried this run** (`--rules`), for hacks that only change the constant. |
| 10 | Species added past FireRed's 412: pictures, names, Pokedex text | 2 of 4 | 5 | 10 | Not carried (known). |
| 11 | Pokedex order tables | 2 of 4 | 3 | 6 | Not carried. |
| 12 | Experience tables | 1 of 4 | 3 | 3 | Not needed: Unbound and Radical Red only make them longer, levels 1 to 100 are the same. |
| 13 | Species animations, trainer back animations | 2 of 4 | 3 | 6 | Not carried. |

What the scan found already carried, for completeness: maps, tilesets and scripts, trainers (parties, classes, front pictures),
species stats, learnsets and evolutions, species pictures and palettes for FireRed's own species, items, moves, abilities,
Pokedex text, wild encounters, music and cries, the Town Map layout, the title screen and the interface art that has a
counterpart.

## What this run carried

| Gap | Hacks that change it | Result |
|---|---|---|
| Type chart (`gTypeEffectiveness`) | Ash Gray 1 matchup, Rocket 2, Odyssey 14, Unbound 2 | The chart is found through the code's literal pool words (three hacks moved it), compared with retail, and only changed matchups are written into `gTypeEffectivenessTable`. Types the species exporter has no id for (a hack's Fairy at 23) are reported, not written. |
| Type names | Odyssey ("???" became "Aether") | Written into `gTypesInfo`. Re-casing and abbreviations are not renames. |
| Shiny odds | Odyssey (1 in 257), Unbound (16/65536) | Read from the `cmp` in `IsMonShiny` and written as `SHINY_ODDS`. Skipped when the hack rewrote that function. |
| Trainer back pictures | All four | Pictures and palettes of Red, Leaf, Brendan, May, Pokedude and Old Man into `graphics/trainers/back_pics/`. A picture with another frame count is left alone. |
| Enemy elevation | Odyssey, Unbound | Written into `.enemyMonElevation`, added where the expansion leaves it out. |

Every one writes only what differs from retail, so clean FireRed, FireRed 1.1, LeafGreen and LeafGreen 1.1 builds from the
decomp leave the tree byte for byte unchanged (checked on all four).

Checks on real hacks (Ash Gray and Odyssey ported, built and booted in mGBA, with a test patch that starts a wild battle on
SELECT; `tools/battle_test_patch.py <tree> plain`):

- Back pictures: the ported battle shows the hack's own player sprite, not the expansion's Red. Screenshots:
  `docs/img/gap_back_pic_ashgray.png` and `docs/img/gap_back_pic_odyssey.png` (original hack pixels from the ROM, the expansion
  stock sprite, and the emulator screen).
- Type chart: all 14 Odyssey and the 1 Ash Gray changed matchups were read back out of the built ROM's
  `gTypeEffectivenessTable` and match the hack's values. A battle was not played out to see the damage.
- Shiny odds: compiling with 255 instead of 8 changes the shiny comparison in `pokemon.o` from `cmp r3, #7` to `cmp r3, #254`.
  No shiny was rolled in the emulator.
- Elevation: the Odyssey Pidgeot sits lower in the battle (`docs/img/gap_elevation_odyssey.png`, 4 pixels).

## Data areas, by hack

Symbols changed per area (see the caveat above). Visibility is 1 to 5.

| Area | Hacks | Visibility | Ash Gray | Rocket | Odyssey | Unbound | Carried by |
|---|---|---|---|---|---|---|---|
| Maps, tilesets, scripts | 4 of 4 | 5 | 1215 | 487 | 1007 | 1813 | export --maps, --tilesets |
| Pokemon pictures, palettes, icons, footprints | 4 of 4 | 5 | 11 | 10 | 2326 | 2338 | export --graphics (FireRed's own species only) |
| Species stats, learnsets, evolutions | 4 of 4 | 5 | 4 | 5 | 4 | 5 | export --species, --learnsets, --evolutions, --text |
| Title screen | 4 of 4 | 5 | 7 | 9 | 10 | 9 | resolve (title) |
| Trainer back pictures | 4 of 4 | 5 | 2 | 5 | 3 | 5 | export --graphics (pictures and palettes; not animations) |
| Trainers: parties, classes, front pictures | 4 of 4 | 5 | 42 | 30 | 100 | 271 | export (trainers, --graphics) |
| Engine text (gText_, sText_) | 4 of 4 | 4 | 17 | 587 | 274 | 445 | resolve (strings the expansion has under the same name) |
| Interface graphics | 4 of 4 | 4 | 4 | 3 | 66 | 51 | resolve (interface graphics the tool can locate and match) |
| Item effects (healing amounts, boosts) | 4 of 4 | 4 | 1 | 1 | 1 | 1 | nothing |
| Items: prices, names, descriptions, icons | 4 of 4 | 4 | 43 | 235 | 243 | 236 | export --items, --text, --graphics |
| Move animations and battle scripts | 4 of 4 | 4 | 1 | 6 | 4 | 48 | nothing |
| Moves: stats, names, descriptions | 4 of 4 | 4 | 7 | 91 | 140 | 86 | export --moves, --effects, --text |
| Start menu, save screen and other menu text | 4 of 4 | 4 | 1 | 55 | 139 | 74 | (the expansion has no counterpart for the FRLG menu) |
| Type chart and type names | 4 of 4 | 4 | 1 | 2 | 2 | 2 | export --rules |
| Wild encounters | 4 of 4 | 4 | 106 | 106 | 234 | 143 | export --encounters |
| Battle messages | 3 of 4 | 4 |  | 12 | 12 | 13 | resolve (only strings the expansion words the same way) |
| Enemy sprite elevation | 4 of 4 | 3 | 1 | 1 | 1 | 1 | export --rules |
| Music and cries | 4 of 4 | 3 | 1 | 21 | 94 | 67 | export --music (data, not the sound driver) |
| Pokedex text and order | 4 of 4 | 3 | 772 | 765 | 173 | 763 | text carried (--text); the order tables are not |
| Town Map | 4 of 4 | 3 | 1 | 1 | 1 | 1 | export --region-map, --text (layout and names; not positions) |
| Abilities | 3 of 4 | 3 |  | 2 | 2 | 2 | export --text |
| Experience tables | 1 of 4 | 3 |  |  |  | 1 | nothing |
| Pokemon animations | 1 of 4 | 3 |  |  | 1 |  | nothing |

## Changed functions, by hack

Function counts by kind. Hook and logic are the ones that need hand work; data and constant mostly follow the data exporters or
are shifted structure offsets.

| Code area | Ash Gray | Rocket | Odyssey | Unbound |
|---|---|---|---|---|
| Battle engine | 9 logic, 6 hook | 33 data, 15 logic, 5 hook, 1 constant | 41 logic, 21 data, 15 constant, 10 hook | 90 hook, 86 logic, 24 data, 19 constant |
| Engine core | 4 logic, 1 hook | 4 hook, 3 constant, 2 logic | 8 data, 4 logic, 4 hook, 3 constant | 18 hook, 11 logic, 10 data, 6 constant |
| Menus and screens code | 2 constant, 2 data, 1 logic | 14 data, 6 logic, 3 constant | 36 logic, 20 data, 10 constant, 3 hook | 68 logic, 65 hook, 31 data, 20 constant |
| Other code | 3 logic | 3 data, 3 hook, 1 constant, 1 logic | 8 logic, 4 hook, 3 data, 1 constant | 39 hook, 22 logic, 15 data, 5 constant |
| Overworld engine | 15 data, 15 logic, 3 hook | 21 hook, 18 logic, 3 data, 3 constant | 35 logic, 25 hook, 20 data, 3 constant | 95 hook, 78 logic, 25 data, 22 constant, 1 retarget |


## Notes

- "not an LZ77 stream" in Unbound's interface skips (64 of them, mostly battle terrain and contest art) is not a gap. The hack
  erased those assets (the bytes are 0xFF or 0x00).
- Rocket Edition and Unbound add a Fairy type at id 23. Nothing carries species of that type yet, so the chart cells for it are
  reported only. Odyssey reuses id 9 ("???") as "Aether", so its chart cells land in the expansion's Mystery row and column,
  which is consistent with how the species exporter maps types by id.
- Not looked at: sound driver changes, and the tools' output on a LeafGreen hack.

## Next

1. The Pokedex order tables (row 11).
2. A way to carry hack art for the screens in row 3: map the hack's tiles into the expansion's own summary and bag layouts.
3. Run the whole matrix again on this commit, with Unbound and Rocket Edition built and booted as well.
