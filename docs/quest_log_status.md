# Quest Log pack status

Last verified: local build and headless run on 2026-11-29 (phase 2 added); CI result recorded in docs/progress_2026-11-29.md.

## What the headless test proves (packs/quest_log/tests/smoke.c)

The CI-only build defines `QL_SELFTEST` (see `QL_SelfTestTick` in the overworld.c patch) and exposes state through the `gQLSelfTest` EWRAM array, read by symbol address from the linker map.

Phase 0, new game:
1. Boot, mash through the intro and reach the overworld (frame 5338).
2. After 300 overworld ticks fire `QL_EVENT_ARRIVED`; recording starts (`gQuestLogState` 1, scene 0 `startType` 1, script written).
3. At tick 900 call `QuestLog_CutRecording()`; the scene ends (`gQuestLogState` 0) and scene 0 is unchanged.
4. At tick 960 call `TrySavingData(SAVE_NORMAL)`; it returns `SAVE_STATUS_OK`, so the 6,560 byte quest log fits the save sectors.

Phase 1, reload:
5. Reset the core with the save file kept and mash through title and main menu to Continue.
6. Scene 0 `startType` and the first two script halfwords match what was saved.
7. `gQuestLogState` reaches 2 (playback) at frame 560 after reset, passes through 3 (final scene), returns to 0 at frame 938, and the overworld resumes and keeps ticking for 600 frames (no hang).

The step fails the job: the harness prints `RESULT PASS` and the workflow greps for it. Exit codes: 0 pass, 1 check failed, 2 setup, 3 timeout.

## Item, shop, PC, held item and battle events (phase 2, added 2026-11-29)

Method: no scripted button sequences. The self-test build (`QL_SELFTEST`, never in the shipped build) calls the same entry points the menus call (`ItemUse_SetQuestLogEvent`, `QL_RECORD_SHOP_BUY/SALE` then `QL_SHOP_FLUSH`, `QL_GAVE_HELD_ITEM`, `QL_TOOK_HELD_ITEM`, `QL_SWAPPED_HELD_ITEM`, `QL_SWITCHED_PARTY_ORDER`, `QL_BATTLE_EVENT`, `QL_END_TRAINER_BATTLE`) from `QL_SelfTestEvents` in overworld.c. `SetQuestLogEvent` counts every event it accepts into `gQLSelfTest[64 + eventId]` and copies the first four data halfwords to `gQLSelfTest[128 + eventId * 4 + k]`; smoke.c reads these and asserts on them.

| Area | Event | Result |
| --- | --- | --- |
| Bag item use (scene active) | `QL_EVENT_USED_ITEM`, item id in record | pass |
| Bag item use (no scene, before game clear) | dropped, no scene started (oracle: `ShouldRegisterEvent_HandlePartyActions`) | pass |
| Shop | two buys and one sale are nothing until the flush; flush records one `BOUGHT_ITEM` (last item, qty 3, total money) and one `SOLD_ITEM` (qty 1, half price) | pass |
| PC items | `DEPOSITED_ITEM_PC`, `WITHDREW_ITEM_PC` with item ids | pass |
| Party held items | `GAVE_HELD_ITEM`, `TOOK_HELD_ITEM`, `SWAPPED_HELD_ITEM`, `SWITCHED_PARTY_ORDER` in an active scene | pass |
| Battle, before game clear | gym leader recorded (class mapping); ordinary wild win and ordinary trainer win dropped, as in pokefirered | pass |
| Battle, after game clear | wild win recorded; trainer win deferred by `QL_BATTLE_EVENT` and recorded by `QL_END_TRAINER_BATTLE` | pass |

Still untested (the hook lines are checked against pokefirered by reading, not executed): the actual button flows through the Bag, Mart, PC and party menus (including the `item_use.c` sites for each item type), real wild and trainer battles ending through `HandleEndTurn_FinishBattle` / `CB2_EndTrainerBattle`, E4 and champion class mapping, link and union room suppression, playback of event scenes (only the arrival scene is played back), and Emerald mode (the hooks compile to nothing there, which CI proves by building).

## Port bugs found

1. **Continue never started playback.** The expansion's main menu `ACTION_CONTINUE` went straight to `CB2_ContinueSavedGame`. pokefirered `main_menu.c` calls `TryStartQuestLogPlayback(taskId)` there. Fixed in the pack's main_menu.c hook (FRLG only; Emerald mode keeps the original path). The test fails without it because state 2 is never reached.
2. **Battle events were never recorded.** `quest_log_battle.c` was ported but nothing called `TrySetQuestLogBattleEvent` or `QuestLogEvents_HandleEndTrainerBattle`, so no wild, trainer, gym leader, E4 or champion win ever reached a Quest Log scene. Fixed with `QL_BATTLE_EVENT()` in `HandleEndTurn_FinishBattle` (before the fade, as in pokefirered `battle_main.c`) and `QL_END_TRAINER_BATTLE()` after the "battled" flags in `CB2_EndTrainerBattle` (early rival and normal branches) and `CB2_EndRematchBattle`. Both macros are empty outside FRLG mode.

## Notes on pokefirered behaviour that look like bugs but are not

- Before `FLAG_SYS_GAME_CLEAR`, party-action events (item use, held items, party order, wild wins, ordinary trainer wins) are dropped unless a scene is already being recorded. A test that expects them to start a scene will fail.
- `QuestLogEvent_Shop` stores `totalMoney` first, then `lastItemId`, then `itemQuantity`; the record written to the script uses a different order.
