# Help System pack status

Pack: `packs/help_system/expansion` (apply after `packs/quest_log`). Built by the `help-system-pack` CI job in both FRLG and Emerald modes.

## Ported

- `help_system.c`, `help_system_util.c`, `help_message.c`, headers, constants and the three graphics files from pokefirered.
- The 369 help text strings, converted from `data/text/help_system.inc` to C by `tools/inc_text_to_c.py` (revision 1 text, `.if REVISION < 1` branch dropped). Regenerate with:
  `python3 tools/inc_text_to_c.py pokefirered/data/text/help_system.inc src/data/text/help_system.h include/help_system_text.h`
- Replaces the Quest Log stub (`src/help_system_stub.c`), keeping `gHelpSystemEnabled`.

## Adaptations to the expansion

| pokefirered | expansion |
| --- | --- |
| `struct ListMenuItem` `.label` / `.index` | `.name` / `.id` |
| `SAVE_STATUS_INVALID` | `SAVE_STATUS_CORRUPT` |
| `FLAG_SYS_NOT_SOMEONES_PC` | `FLAG_SYS_PC_LANETTE` (same flag slot, 0x34) |
| `JOY_REPT` | `JOY_REPEAT` |
| `OPTIONS_BUTTON_MODE_HELP` | `OPTIONS_BUTTON_MODE_NORMAL` (value 0, same meaning) |
| `GenerateFontHalfRowLookupTable(fg, bg, shadow)` | wrapper building a `union TextColor` |
| `SaveTextColors` / `RestoreTextColors` (three out params) | union returned and stored in a static |
| `gGlyphInfo` | `gCurGlyph` (top and bottom tile buffers are contiguous, same 16x16 layout) |
| static glyph decoders and keypad icon data in text.c | exported through `HS_*` wrappers added to text.c |
| `gDecompressionBuffer` (removed upstream) | 16 KB EWRAM buffer defined in help_system_util.c |
| `IsCurMapPokeCenter` (static) | made non-static in save_location.c |
| `SE_HELP_OPEN`, `SE_HELP_CLOSE`, `SE_HELP_ERROR` | mapped to `SE_WIN_OPEN`, `SE_WIN_OPEN`, `SE_FAILURE` until the three jingles are added to the expansion sound tables |
| `{LEFT_PAREN}`, `{RIGHT_PAREN}` text tokens | `{ROUND_LEFT_PAREN}`, `{ROUND_RIGHT_PAREN}` |

## Hook sites applied (22 files)

main.c (run callback, disable at boot), overworld.c (`SetHelpContextForMap` at the four map load paths), title_screen_frlg.c (enable, disable, title context), oak_speech.c, naming_screen.c, option_menu.c, trainer_card.c (front and back), start_menu.c (save context backup and restore), party_menu.c, item_menu.c (bag and PC), battle_main.c (trainer, safari, wild), field_effect.c, field_specials.c, field_player_avatar.c (surfing), pokemon_summary_screen.c (context follows the page), reshow_battle_screen.c, battle_setup.c (disable during the transition, enable after) and evolution_scene.c (disable, enable at the learn-move step), plus the supporting changes in text.c, text.h, save_location.c/h.

## Not yet hooked

These pokefirered sites have no clear counterpart yet or live in code the expansion has reworked. Until they are hooked the help menu opens with the overworld context, or stays enabled, on those screens:

- Pokedex (`pokedex.c` / `pokedex_plus_hgss.c` replace pokefirered's `pokedex_screen.c`)
- `player_pc.c`, `item_pc.c`, `mail.c`, `pokemon_storage_system*` (PC contexts)
- `HelpSystem_Enable` / `HelpSystem_Disable` pairs in `daycare.c`, `trade_scene.c` (trade evolution too), `seagallop.c`, `link.c`, `link_rfu_2.c`, `ereader_screen.c`, `mystery_gift_menu.c`, `union_room_chat.c`, `hall_of_fame.c`, `berry_fix_program.c`, `teachy_tv.c`
- `Field_AskSaveTheGame` context (script-triggered save prompt)
- quest_log.c already toggles `gHelpSystemEnabled` around playback.

## Verification

CI proves the pack applies, compiles and links in both modes and that the game still boots to the overworld and passes the Quest Log record, save, reload and playback test with the Help System applied. The smoke test also presses L in the overworld, checks the help menu opens (`gHelpSystemOpenCount`, overworld ticks stall), presses A then L and checks it closes (`gHelpSystemCloseCount`, ticks resume). Menu contents and per-screen contexts are not inspected.
