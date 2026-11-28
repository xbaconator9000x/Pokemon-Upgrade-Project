# Quest Log pack status

Last verified: CI run 31 (main), both builds link and the headless test passes.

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

## Port bugs found

1. **Continue never started playback.** The expansion's main menu `ACTION_CONTINUE` went straight to `CB2_ContinueSavedGame`. pokefirered `main_menu.c` calls `TryStartQuestLogPlayback(taskId)` there. Fixed in the pack's main_menu.c hook (FRLG only; Emerald mode keeps the original path). The test fails without it because state 2 is never reached.

## Hooks not exercised headlessly

Reaching these needs scripted menu navigation (Start menu, Bag, Mart, PC, party menu) with fragile frame timing, so they are recorded as untested rather than faked:

- item use from the Bag (`QL_EVENT_USED_ITEM`)
- shop purchase and the recording flush on leaving the mart
- PC item deposit (`QL_EVENT_DEPOSITED_ITEM_PC`)
- party menu give held item (`QL_EVENT_GAVE_HELD_ITEM_PARTY`)

Also untested: battle events, link and union room suppression, and playback of more than one scene.

Suggested way in: add a self-test hook that opens the menu screen's task directly (for example `CB2_BagMenuFromStartMenu`) and then drives it with scripted keys, one hook per screen.
