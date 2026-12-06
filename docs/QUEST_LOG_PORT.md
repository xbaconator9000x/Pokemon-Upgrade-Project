# Quest Log port plan (FireRed to the Emerald expansion)

Status: done. The pack is in `packs/quest_log/expansion` and CI builds and tests it; see [quest_log_status.md](quest_log_status.md) for what is proven. What follows is the original survey, kept for its list of files and hook sites.

## Why

The expansion's FireRed/LeafGreen mode has no Quest Log. Vanilla FireRed scripts call into it 113 times (`GetQuestLogState`, `QuestLog_CutRecording`, `QuestLog_StartRecordingInputsAfterDeferredEvent`), so a converted game needs an equivalent.

## What it is made of

- 5 source files (about 4,750 lines), 4 headers, 1 constants header and some graphics. The manifest has the list.
- 60 hook sites in 20 other source files: `overworld.c`, `field_effect.c`, `scrcmd.c`, `new_menu_helpers.c`, `field_specials.c`, `field_fadetransition.c`, `fieldmap.c`, `field_control_avatar.c`, `event_data.c`, `event_object_movement.c`, `field_player_avatar.c`, `field_message_box.c`, `map_preview_screen.c`, `main.c`, `script.c`, `sound.c`, `text.c`, `text_window.c`, `text_window_graphics.c`, `wild_encounter.c`.
- Save data: `QUEST_LOG_SCENE_COUNT` (4) scenes of 0x668 bytes each, which is 6,560 bytes added to the save block.

