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
