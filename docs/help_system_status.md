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

## Hooked 2026-11-29 (batch 2, all under `#if IS_FRLG`)

- Pokedex: `CB2_OpenPokedex` (pokedex.c) sets `HELPCONTEXT_POKEDEX`; pokedex_plus_hgss.c has no entry point of its own, so one hook covers both.
- Bill's PC: `Task_PCMainMenu` load state and both `Task_InitPokeStorage` creation sites set `HELPCONTEXT_BILLS_PC`.
- Player PC: item storage enter and reshow after bag, mailbox open and both mailbox reshow paths, and the read-mail screen (`mail.c`, as pokefirered does for any mail) set the bedroom or player context. The expansion has no `notInRoom` flag, so `PlayerPC_GetMailboxHelpContext` and `PlayerPC_GetItemsHelpContext` compare the option order table with the bedroom one.
- Enable/Disable pairs: egg hatch (disable at start, enable at both exits; pokefirered keeps these in daycare.c), seagallop, in-game trade (disable at start, enable at both ends), mystery gift (disable from the main menu, enable at exit), e-reader exit, link error screen (both A press paths), union room chat (R toggle off and on), hall of fame induction and berry fix (help disabled).
- Trade evolution goes through `evolution_scene.c`, which was already hooked.

## Not hooked, with reasons

- `teachy_tv.c`: the expansion has no Teachy TV.
- `link_rfu_2.c` `RfuReloadCommon`: only exists in pokefirered REVISION >= 0xA and the expansion has no equivalent.
- `Field_AskSaveTheGame` context (script-triggered save prompt).
- Hall of Fame PC viewer (second init in hall_of_fame_frlg.c): pokefirered does not touch help there either.
- Jingles: still borrowed (see above); porting the three songs needs new song table entries, voicegroup data and `.mid` conversion in the expansion's sound build, which is invasive and unverifiable headlessly.
- Rendering of `{TRIANGLE}`: no page in the screenshot walk showed it yet (see Visual check below).

## Verification

CI proves the pack applies, compiles and links in both modes and that the game still boots to the overworld and passes the Quest Log record, save, reload and playback test with the Help System applied. The smoke test also presses L in the overworld, checks the help menu opens (`gHelpSystemOpenCount`, overworld ticks stall), presses A then L and checks it closes (`gHelpSystemCloseCount`, ticks resume). Menu contents and per-screen contexts are not inspected.

## Visual check (2026-11-30)

The smoke harness can now write PNG screenshots (ninth argument, a directory; no libpng needed, the harness has its own writer). The `help-system-pack` job opens the help menu, walks the "situation" pages, then opens the Bag and its help pages, and uploads the images as part of the `help-system-build-logs` artifact (`shots/`). The walk is not gating.

Result: the Bag help page "Using BAG" renders its numbered steps with circled digits (`{CIRCLE_1}`, `{CIRCLE_2}`) and the `{PLUS}` control pad symbol correctly. See `docs/img/help_bag_page_zoom.png`. The help menu top levels, welcome screen and a text page (the overworld "What should I be doing?" topic) also render with the right fonts, header icons and word wrapping.

Not checked: `{TRIANGLE}` (the walk did not reach a page that uses it) and pages in other contexts (party, battle, Pokedex). Extending the walk is a matter of opening those screens in `smoke.c` before pressing L.

The jingles were not ported: it needs new song table entries, voicegroups and `.mid` conversion in the expansion's sound build and cannot be verified headlessly, so the borrowed sounds stay.
