# Code audit

65 functions differ from the vanilla build: **19** carried by the data exporters, **6** handled by a resolver, **40** not carried.

A function that is not carried runs as the expansion's own version in the port. Read its diff with `upc codediff ROM --base BASE --map MAP --disasm NAME`.

| Function | Module | Kind | Status | By | Changed |
|---|---|---|---|---|---|
| `SetControllerToSafari` | `src/battle_controller_safari` | hook | review |  | 0/1480 |
| `FreeRestoreBattleData` | `src/battle_main` | hook | review |  | 0/704 |
| `BufferStringBattle` | `src/battle_message` | hook | review |  | 0/704 |
| `AI_TypeCalc` | `src/battle_script_commands` | logic | review |  | 3/1934 |
| `UproarWakeUpCheck` | `src/battle_script_commands` | logic | review |  | 1/12710 |
| `StartMarowakBattle` | `src/battle_setup` | logic | handled | specials tables | 4/74 |
| `FldEff_PokeballTrail` | `src/battle_transition` | logic | review |  | 6/5760 |
| `GetMoveTarget` | `src/battle_util` | hook | handled | resolve_ash_obedience | 0/494 |
| `IsRunningDisallowed` | `src/bike` | logic | review |  | 1/92 |
| `StartDodrioBerryPicking` | `src/dodrio_berry_picking` | logic | review |  | 122/6114 |
| `CopyObjectGraphicsInfoToSpriteTemplate` | `src/event_object_movement` | logic | review |  | 3/72 |
| `GetObjectEventGraphicsInfo` | `src/event_object_movement` | logic | review |  | 2/38 |
| `GetObjectEventIdByXY` | `src/event_object_movement` | logic | review |  | 4/504 |
| `InitSpin` | `src/event_object_movement` | logic | review |  | 2/1366 |
| `RemoveObjectEventByLocalIdAndMap` | `src/event_object_movement` | hook | review |  | 0/74 |
| `SpawnObjectEventsOnReturnToField` | `src/event_object_movement` | hook | review |  | 0/312 |
| `Unref_RemoveAllObjectEventsExceptPlayer` | `src/event_object_movement` | logic | review |  | 13/332 |
| `GetInteractedLinkPlayerScript` | `src/field_control_avatar` | logic | review |  | 285/1064 |
| `IsDestinationBoxFull` | `src/field_specials` | logic | review |  | 4/66 |
| `SetWhiteoutRespawnWarpAndHealerNpc` | `src/heal_location` | logic | handled | resolve_whiteout_vars | 20/320 |
| `AgbMain` | `src/main` | logic | review |  | 4/208 |
| `InitKeys` | `src/main` | hook | review |  | 0/100 |
| `MetatileBehavior_IsLongGrass` | `src/metatile_behavior` | logic | review |  | 2/2 |
| `MetatileBehavior_IsShortGrass` | `src/metatile_behavior` | logic | review |  | 2/2 |
| `MetatileBehavior_IsTallGrass` | `src/metatile_behavior` | logic | review |  | 3/12 |
| `StartNewGameScene` | `src/oak_speech` | logic | handled | resolve_newgame | 121/5734 |
| `TransferPlttBuffer` | `src/palette` | logic | review |  | 7/46 |
| `CalculateBaseDamage` | `src/pokemon` | logic | handled | resolve_ash_light_ball | 375/1124 |
| `GiveMonToPlayer` | `src/pokemon` | logic | review |  | 4/148 |
| `SetBoxMonData` | `src/pokemon` | logic | review |  | 4/796 |
| `SetMonData` | `src/pokemon` | logic | review |  | 2/170 |
| `HandleBoxChooseSelectionInput` | `src/pokemon_storage_system_menu` | logic | review |  | 23/580 |
| `CB2_ReturnToPokeStorage` | `src/pokemon_storage_system_tasks` | logic | review |  | 16/6088 |
| `SetPokemonSummaryScreenMode` | `src/pokemon_summary_screen` | logic | review |  | 1/5788 |
| `InitRegionMapWithExitCB` | `src/region_map` | logic | review |  | 953/10004 |
| `RomHeaderSoftwareVersion` | `src/rom_header` | logic | review |  | 1/4 |
| `CB2_EndSafariBattle` | `src/safari_zone` | logic | review |  | 2/258 |
| `SafariZoneTakeStep` | `src/safari_zone` | hook | review |  | 0/24 |
| `OpenMuseumFossilPic` | `src/script_menu` | logic | handled | specials tables | 16/142 |
| `ProcessSpriteCopyRequests` | `src/sprite` | logic | review |  | 1/96 |
| `SetSpriteMatrixAnchor` | `src/sprite` | logic | review |  | 1/456 |
| `UpdateTilesetAnimations` | `src/tileset_anims` | logic | review |  | 25/204 |
| `PlayerGenderToFrontTrainerPicId` | `src/trainer_pokemon_sprites` | logic | review |  | 14/24 |
| `CheckForTrainersWantingBattle` | `src/trainer_see` | hook | review |  | 0/1246 |
| `DisableWildEncounters` | `src/wild_encounter` | logic | review |  | 1/444 |
| `GetUnownLetterByPersonalityLoByte` | `src/wild_encounter` | hook | review |  | 0/258 |

Also 19 data/constant-only functions, which the exporters carry.

## Blocks of new code (14)

- 0x0005EE-0x00067E: 1 hooks, overworld
- 0x0406C4-0x040AF8: 2 hooks, overworld
- 0x069AE4-0x069B0C: 2 hooks, overworld
- 0x06D2D0-0x06D434: 2 hooks, battle, other
- 0x06E568-0x06E6FA: 3 hooks, engine, overworld
- 0x081B8C-0x081E92: 3 hooks, overworld
- 0x160E70-0x1617E6: 12 hooks, battle, engine, other, overworld
- 0x1A54D4-0x1A5A10: 6 hooks, battle, overworld
- 0x1B14F0-0x1B1610: 2 hooks, overworld
- 0x728950-0x72896A: 1 hooks, pokemon
- 0x729250-0x7292A0: 1 hooks, pokemon
- 0x874120-0x874130: 1 hooks, battle
- 0x89CCB0-0x89CCC8: 1 hooks, battle
- 0xA00460-0xA0047E: 1 hooks, pokemon
