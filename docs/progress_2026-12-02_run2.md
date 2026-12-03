# Progress, 2 December 2026 (scheduled run, no ROMs available)

**Situation.** The uploads folder was empty: no hack ROM and no vanilla FireRed ROM. Only unit tests could verify anything, so the
emulator work (priorities 3 and 4) and the build check were not done. Nothing below was tested against a real hack.

**1. CI.** Runs for d002ab9 through e623aa8 all passed. The two failures (89ca386, 14fa145) are older and already fixed.
Locally one test (`test_follow_names_repointed_data_and_hooks`) fails only because `arm-none-eabi-objdump` is not installed in
this container; CI installs it.

**2. Tilesets for hack-added maps.** Read from the code, without the ROM, two generic causes:
- A matched tileset took its metatile count from the expansion's stock file. A hack that grows a tileset had the extra
  metatiles cut off, so tiles beyond the stock count drew wrongly. The count is now the larger of the stock count and the
  highest metatile the hack's layouts use. This is the most likely cause of the start room's wrong tiles (decision: it is a
  guess until checked against RC125).
- A hack-made tileset had no name, so the layout fell back to `gTileset_General_Frlg` and `gTileset_GenericBuilding1`. Now each
  unmatched offset that parses as a real tileset is declared as `gTileset_Upc_<offset>` in the expansion's `headers.h`,
  `graphics.h`, `metatiles.h` and `include/tilesets.h` (`add_new_tileset`), and the normal tileset exporter writes its tiles,
  palettes, metatiles and attributes. Offsets 0x2d4c14, 0x2d4fbc, 0x826e3c and 0x84165c should now come out this way if they
  are unmatched. An offset that does not parse as a tileset still falls back and is listed in `new_tilesets`.
- Checked: 3 new unit tests; the declaration was applied to a clean expansion checkout at the pinned commit and read back by
  `parse_tree`. Not checked: a real build, and the start room's appearance.
- Animations are still not exported (callback is NULL for new tilesets).

**What remains.** Re-run the full build and emulator comparison on RC125 to confirm the start room and the four new tilesets;
priorities 3 to 5 (early screens, hook classification into data setters versus logic and feature packs, unmapped trainer classes
and the 66 sanitised names) are untouched. The dynamic palette engine and battle patch stay candidates for feature packs.

## Checked afterwards, with the ROMs (3 December, interactive)

The scheduled run was blind; its tileset work was tested against RC125 and needed three fixes:
- Tilesets are now named by their header offset, from a table built from the vanilla v1.0 ROM (`upc/data/frlg_tileset_offsets.json`),
  not by the vanilla layout id. The hack repoints vanilla layouts at other tilesets, which put two offsets under one name (56 conflicts,
  the wrong tile data won). Layouts now follow the hack's tileset (8 changed); conflicts are 0.
- The four hack-made tilesets export as `gTileset_Upc_<offset>` and the build links.
- Map sections are validated against `region_map_sections.json` (the header on disk is stale); unknown ones become `MAPSEC_NONE`.

Verified: clean expansion tree with both packs, full export and resolve, `make firered` builds, and in the emulator the start room matches
the original hack (same beds, floor and walls). Known gap: the table assumes a v1.0 based hack; v1.1 offsets differ. One tileset
(`IslandHarbor`) still fails to decode ("not an LZ77 stream"). The overnight run's guess about metatile counts was not the cause.

### v1.1 table

Tileset names now come from a table per ROM revision (`frlg_tileset_offsets_bpre_rev0.json`, `_bpre_rev1.json`), chosen by the ROM's revision byte. Both are built from the vanilla ROMs' own layouts with `export_newmaps.build_tileset_table`; the v1.1 ROM is the decomp's `make firered_rev1`. All 61 tilesets move between revisions. Checked: a vanilla v1.1 export gives no new maps, no tileset conflicts and no errors. All four retail builds (FireRed and LeafGreen, v1.0 and v1.1) have tables, each checked with a clean vanilla export. Still open: `codediff`/`resolve` need the matching decomp map for the revision.

## Battle Mode screen (found 3 December)

Comparing early frames of the original hack with the converted build in the emulator shows a screen the conversion drops: after the title,
the hack asks for BATTLE MODE, CLASSIC or MODERN, with a yes/no confirmation. The hack's own text says CLASSIC is Gen III rules
(physical or special by type), and MODERN is the physical/special split with updates: TMs can be reused, and stats and movesets match
the latest generation. The code is hack-added (a menu in free space around 0xED3400 to 0xED5800).

What a choice changes, measured by running both paths and diffing RAM (`tools/emu_choice_diff.c`): one byte at 0x0203FBEC goes from 0 to 1 for MODERN,
and nothing in save block 1. That byte is probably the stored choice, but I have not yet shown that the battle code reads it.

What the expansion offers: the same rule differences exist, but as build-time settings (`B_PHYSICAL_SPECIAL_SPLIT` and the other generation
switches in `include/config/`). Porting this needs a feature pack: a runtime setting, the choice screen, and the generation switches that
differ turned into runtime checks. That is a design decision (which switches MODERN flips), so it is not started.

## Strings the hack rewrote in place

`upc resolve` now carries over text the hack changed in place. It handles C literals (`NAME[] = _("...")`) and the asm text files in `data/text/*.inc` (a label plus `.string` lines ending in `$`). Matching is by name, or by the original text when only one declaration has it. On the test hack the save prompt now reads "Save your game?" and the overwrite prompt follows the hack. Private static copies in the expansion (the main menu "OPTIONS" label in `src/main_menu.c`) follow when the hack gave every vanilla string with that wording the same new text. Checked in the emulator: the save prompt and the main menu both show the hack text.

The text pass also matches strings the expansion writes as `COMPOUND_STRING("...")` (tables, menus), and ignores curly against straight apostrophes. It leaves alone help system pages, trainer tower sets and easy chat words. A change with several unrelated matches is left alone unless two or more vanilla strings agree on it (the main menu "OPTION" case), because one word like "BLACK" can be a colour name in three places. On the test hack: 91 strings changed, 17 more carried by text, 4 left alone as ambiguous. Many of the rest are the hack's untranslated Spanish placeholders for strings the expansion words differently, so there is nothing to match.
