# What the hack changed in code

192 functions differ from the vanilla build. By kind of change:

- **data**: 71 (only data pointers moved (the data exporters carry these))
- **constant**: 7 (only a number changed)
- **retarget**: 11 (a call now goes somewhere else)
- **hook**: 44 (jumps into code the hack added)
- **logic**: 59 (the instructions themselves changed)

## Blocks of new code

Code the hack added lands in a few blocks of free space. Each block is one feature, and the old functions that jump into it are its hooks.

| Block | Size | Hooks | Parts of the game |
|---|---|---|---|
| 0x81C740 | 0xd0 | 2 | battle, pokemon |
| 0x81D398 | 0x942 | 38 | battle, engine, menus and screens, overworld |
| 0x81FEF0 | 0x28 | 1 | overworld |
| 0x826AE0 | 0x98 | 3 | battle, overworld |
| 0x84FF40 | 0x50 | 1 | pokemon |
| 0x9568CC | 0x40 | 1 | pokemon |
| 0x970460 | 0xdce | 12 | battle |
| 0xCB0400 | 0x412 | 2 | items, overworld |
| 0xCB8000 | 0x334 | 4 | items, menus and screens |
| 0xED306C | 0x2a2 | 2 | menus and screens |
| 0xF33948 | 0x1b6 | 5 | battle |
| 0xF52000 | 0x4e6 | 16 | battle, menus and screens, pokemon |
| 0xFBC64C | 0x14e | 2 | battle, pokemon |
| 0xFC3200 | 0x14 | 1 | battle |

## Battle Mode in the hack's code

16 hooks call `new content at 0xFD1000` and then run either the original function or a replacement. The original (Classic) side is the displaced start of the vanilla function, which jumps back into it. The replacement (Modern) side is new code in the hack. This is the hack's whole code side of Battle Mode.

| Function the hook sits in | Module | Modern code at |
|---|---|---|
| `IsRunningFromBattleImpossible` | `src/battle_main` | 0xF553F4, 177 instructions, calls no decomp function by name |
| `BufferStringBattle` | `src/battle_message` | 0xF5600C, 31 instructions, calls no decomp function by name |
| `AI_TypeCalc` | `src/battle_script_commands` | 0xF55C1C, 13 instructions, calls no decomp function by name |
| `AI_TypeCalc` | `src/battle_script_commands` | 0xF55C50, 13 instructions, calls no decomp function by name |
| `AI_TypeCalc` | `src/battle_script_commands` | 0xF54CD4, 183 instructions, calls no decomp function by name |
| `AI_TypeCalc` | `src/battle_script_commands` | 0xF55CB8, 22 instructions, calls no decomp function by name |
| `SetMoveEffect` | `src/battle_script_commands` | 0xF55C84, 13 instructions, calls no decomp function by name |
| `SetMoveEffect` | `src/battle_script_commands` | 0xF55D34, 23 instructions, calls no decomp function by name |
| `UproarWakeUpCheck` | `src/battle_script_commands` | 0xF54FE4, 96 instructions, calls no decomp function by name |
| `UproarWakeUpCheck` | `src/battle_script_commands` | 0xF55398, 37 instructions, calls no decomp function by name |
| `AbilityBattleEffects` | `src/battle_util` | 0xF530B8, 197 instructions, calls no decomp function by name |
| `GetMoveTarget` | `src/battle_util` | 0xF555D0, 42 instructions, calls no decomp function by name |
| `ItemBattleEffects` | `src/battle_util` | 0xF55F0C, 17 instructions, calls no decomp function by name |
| `AddTextPrinterParameterized3` | `src/menu2` | 0xF560A4, 3 instructions, calls no decomp function by name |
| `AddTextPrinterParameterized4` | `src/menu2` | 0xF56120, 3 instructions, calls no decomp function by name |
| `CalculateBaseDamage` | `src/pokemon` | 0xF52588, 289 instructions, calls no decomp function by name |

The function named is the nearest global symbol before the hook, so a hook can sit in a static function next to it.

## Changed functions

| Function | Module | Kind | Changed instructions |
|---|---|---|---|
| `AnimTask_DragonDanceWaver` | `src/battle_anim_dragon` | logic | 1 of 384 |
| `OpponentBufferExecCompleted` | `src/battle_controller_opponent` | logic | 3 of 7082 |
| `HandleInputChooseMove` | `src/battle_controller_player` | logic | 2 of 1612 |
| `GetWhoStrikesFirst` | `src/battle_main` | logic | 4 of 1940 |
| `IsRunningFromBattleImpossible` | `src/battle_main` | logic | 2 of 268 |
| `BattleStringExpandPlaceholders` | `src/battle_message` | logic | 2 of 1962 |
| `BufferStringBattle` | `src/battle_message` | logic | 2 of 704 |
| `AI_TypeCalc` | `src/battle_script_commands` | logic | 8 of 1934 |
| `BufferMoveToLearnIntoBattleTextBuff2` | `src/battle_script_commands` | logic | 4 of 2012 |
| `SetMoveEffect` | `src/battle_script_commands` | logic | 19 of 13374 |
| `UproarWakeUpCheck` | `src/battle_script_commands` | logic | 4 of 12710 |
| `BattleSetup_GetBattleTowerBattleTransition` | `src/battle_setup` | logic | 1 of 228 |
| `StartTrainerBattle` | `src/battle_setup` | logic | 4 of 166 |
| `FldEff_PokeballTrail` | `src/battle_transition` | logic | 1 of 5760 |
| `AbilityBattleEffects` | `src/battle_util` | logic | 3 of 3686 |
| `GetMoveTarget` | `src/battle_util` | logic | 5 of 494 |
| `ItemBattleEffects` | `src/battle_util` | logic | 2 of 2494 |
| `IsRunningDisallowed` | `src/bike` | logic | 1 of 92 |
| `StartDodrioBerryPicking` | `src/dodrio_berry_picking` | logic | 2 of 6114 |
| `RecvPacket_GameState` | `src/dodrio_berry_picking_comm` | logic | 2 of 196 |
| `EReaderHandleTransfer` | `src/ereader_helpers` | logic | 2 of 278 |
| `LoadPlayerObjectReflectionPalette` | `src/event_object_movement` | logic | 1 of 56 |
| `LoadSpecialObjectReflectionPalette` | `src/event_object_movement` | logic | 1 of 68 |
| `ObjectEventSetGraphicsId` | `src/event_object_movement` | logic | 2 of 188 |
| `TradeEvolutionScene` | `src/evolution_scene` | logic | 2 of 3994 |
| `CreateTrainerSprite` | `src/field_effect` | logic | 1 of 140 |
| `SetUpReflection` | `src/field_effect_helpers` | logic | 3 of 420 |
| `MovePlayerNotOnBike` | `src/field_player_avatar` | logic | 2 of 184 |
| `Task_BarnDoorWipe` | `src/field_screen_effect` | logic | 10 of 502 |
| `DoPokemonLeagueLightingEffect` | `src/field_specials` | logic | 1 of 250 |
| `SetCurrentAndNextWeather` | `src/field_weather` | logic | 1 of 1304 |
| `StartWeather` | `src/field_weather` | logic | 2 of 118 |
| `UpdateSpritePaletteWithWeather` | `src/field_weather` | logic | 1 of 116 |
| `SetWhiteoutRespawnWarpAndHealerNpc` | `src/heal_location` | logic | 20 of 320 |
| `RunHelpSystemCallback` | `src/help_system_util` | logic | 1 of 356 |
| `FieldUseFunc_Repel` | `src/item_use` | logic | 20 of 126 |
| `AgbMain` | `src/main` | logic | 4 of 208 |
| `AddTextPrinterParameterized3` | `src/menu2` | logic | 2 of 68 |
| `AddTextPrinterParameterized4` | `src/menu2` | logic | 2 of 68 |
| `MetatileBehavior_IsLongGrass` | `src/metatile_behavior` | logic | 2 of 2 |
| `MetatileBehavior_IsTallGrass` | `src/metatile_behavior` | logic | 3 of 12 |
| `NewGameInitData` | `src/new_game` | logic | 7 of 210 |
| `StartNewGameScene` | `src/oak_speech` | logic | 55 of 5734 |
| `TransferPlttBuffer` | `src/palette` | logic | 7 of 46 |
| `ItemUseCB_EvolutionStone` | `src/party_menu` | logic | 5 of 132 |
| `CalculateBaseDamage` | `src/pokemon` | logic | 12 of 1124 |
| `ClearBattleMonForms` | `src/pokemon` | logic | 1 of 92 |
| `ExecuteTableBasedItemEffect` | `src/pokemon` | logic | 6 of 18 |
| `GetEvolutionTargetSpecies` | `src/pokemon` | logic | 1 of 414 |
| `MonGainEVs` | `src/pokemon` | logic | 6 of 216 |
| `PokemonItemUseNoEffect` | `src/pokemon` | logic | 6 of 1018 |
| `SetBoxMonData` | `src/pokemon` | logic | 7 of 796 |
| `SetWildMonHeldItem` | `src/pokemon` | logic | 2 of 62 |
| `SetPokemonSummaryScreenMode` | `src/pokemon_summary_screen` | logic | 1 of 5788 |
| `RomHeaderSoftwareVersion` | `src/rom_header` | logic | 1 of 4 |
| `CopyToSprites` | `src/sprite` | logic | 1 of 50 |
| `CB2_InitTitleScreen` | `src/title_screen` | logic | 3 of 2356 |
| `DisableWildEncounters` | `src/wild_encounter` | logic | 2 of 444 |
| `UpdateRepelCounter` | `src/wild_encounter` | logic | 22 of 174 |
| `BattleAI_HandleItemUseBeforeAISetup` | `src/battle_ai_script_commands` | hook | 0 of 74 |
| `BattleAI_SetupAIData` | `src/battle_ai_script_commands` | hook | 0 of 210 |
| `InitMoveSelectionsVarsAndStrings` | `src/battle_controller_player` | hook | 0 of 1186 |
| `PlayerHandleGetRawMonData` | `src/battle_controller_player` | hook | 0 of 3202 |
| `SetControllerToPlayer` | `src/battle_controller_player` | hook | 0 of 894 |
| `BattleLoadAllHealthBoxesGfx` | `src/battle_gfx_sfx_util` | hook | 0 of 150 |
| `InitBattlerHealthboxCoords` | `src/battle_interface` | hook | 0 of 146 |
| `FreeRestoreBattleData` | `src/battle_main` | hook | 0 of 704 |
| `BattleSetup_GetTerrainId` | `src/battle_setup` | hook | 0 of 514 |
| `PlayTrainerEncounterMusic` | `src/battle_setup` | hook | 0 of 98 |
| `CreateFameCheckerObject` | `src/event_object_movement` | hook | 0 of 118 |
| `CreateVirtualObject` | `src/event_object_movement` | hook | 0 of 166 |
| `PatchObjectPaletteRange` | `src/event_object_movement` | hook | 0 of 58 |
| `SpawnObjectEventsOnReturnToField` | `src/event_object_movement` | hook | 0 of 312 |
| `Unref_RemoveAllObjectEventsExceptPlayer` | `src/event_object_movement` | hook | 0 of 332 |
| `UpdatePickStateFromSpecialVar8005` | `src/fame_checker` | hook | 0 of 1894 |
| `UseFameChecker` | `src/fame_checker` | hook | 0 of 1964 |
| `FldEff_FlyOut` | `src/field_effect` | hook | 0 of 826 |
| `FldEff_SurfBlob` | `src/field_effect_helpers` | hook | 0 of 62 |
| `SetSpriteInvisible` | `src/field_effect_helpers` | hook | 0 of 16 |
| `ShowMountainDisguiseFieldEffect` | `src/field_effect_helpers` | hook | 0 of 8 |
| `ShowSandDisguiseFieldEffect` | `src/field_effect_helpers` | hook | 0 of 100 |
| `ShowTreeDisguiseFieldEffect` | `src/field_effect_helpers` | hook | 0 of 8 |
| `ShowWarpArrowSprite` | `src/field_effect_helpers` | hook | 0 of 84 |
| `InitPlayerAvatar` | `src/field_player_avatar` | hook | 0 of 100 |
| `FadeScreen` | `src/field_weather` | hook | 0 of 150 |
| `LoadCustomWeatherSpritePalette` | `src/field_weather` | hook | 0 of 26 |
| `Weather_UpdateBlend` | `src/field_weather` | hook | 0 of 178 |
| `MapGridGetMetatileIdAt` | `src/fieldmap` | hook | 0 of 106 |
| `ItemId_GetPrice` | `src/item` | hook | 0 of 18 |
| `SetBagPocketsPointers` | `src/item` | hook | 0 of 38 |
| `UseRegisteredKeyItemOnField` | `src/item_menu` | hook | 0 of 306 |
| `ItemUseOnFieldCB_Itemfinder` | `src/itemfinder` | hook | 0 of 1264 |
| `CB2_InitMainMenu` | `src/main_menu` | hook | 1 of 1944 |
| `DoHitAnimHealthboxEffect` | `src/pokeball` | hook | 0 of 66 |
| `SetBattleMonMoveSlot` | `src/pokemon` | hook | 1 of 114 |
| `Save_ResetSaveCounters` | `src/save` | hook | 0 of 1404 |
| `OpenMuseumFossilPic` | `src/script_menu` | hook | 0 of 142 |
| `CreateInvisibleSprite` | `src/sprite` | hook | 0 of 208 |
| `DestroySprite` | `src/sprite` | hook | 0 of 52 |
| `IndexOfSpritePaletteTag` | `src/sprite` | hook | 0 of 28 |
| `LoadSpritePalette` | `src/sprite` | hook | 0 of 38 |
| `DoSSAnneDepartureCutscene` | `src/ss_anne` | hook | 0 of 448 |
| `FldEff_QuestionMarkIcon` | `src/trainer_see` | hook | 0 of 142 |
| `FldEff_PokecenterHeal` | `src/field_effect` | retarget | 1 of 170 |
| `GoToBagMenu` | `src/item_menu` | retarget | 1 of 130 |
| `ItemUseOutOfBattle_EscapeRope` | `src/item_use` | retarget | 1 of 76 |
| `CB2_ShowPartyMenuForItemUse` | `src/party_menu` | retarget | 3 of 802 |
| `ItemUseCB_TMHM` | `src/party_menu` | retarget | 1 of 950 |
| `IsPageFlipInput` | `src/pokemon_summary_screen` | retarget | 5 of 8638 |
| `HandleSavingData` | `src/save` | retarget | 1 of 142 |
| `LinkFullSave_Init` | `src/save` | retarget | 1 of 22 |
| `LoadGameSave` | `src/save` | retarget | 2 of 70 |
| `WriteSaveBlock2` | `src/save` | retarget | 1 of 34 |
| `Field_AskSaveTheGame` | `src/start_menu` | retarget | 1 of 492 |
| `CreatePartyStatusSummarySprites` | `src/battle_interface` | constant | 0 of 590 |
| `GetObjectEventGraphicsInfo` | `src/event_object_movement` | constant | 1 of 38 |
| `CB2_BagMenuFromBattle` | `src/item_menu` | constant | 2 of 1400 |
| `CopyTrainerId` | `src/new_game` | constant | 2 of 134 |
| `IsMoveHm` | `src/party_menu` | constant | 1 of 24 |
| `IsHMMove2` | `src/pokemon` | constant | 1 of 30 |
| `ResetPokemonStorageSystem` | `src/pokemon_storage_system_menu` | constant | 1 of 58 |
| `GetMostSuitableMonToSwitchInto` | `src/battle_ai_switch_items` | data | 0 of 1046 |
| `SetControllerToLinkOpponent` | `src/battle_controller_link_opponent` | data | 0 of 6538 |
| `PrintOakText_HowDisappointing` | `src/battle_controller_oak_old_man` | data | 0 of 5776 |
| `SetControllerToPokedude` | `src/battle_controller_pokedude` | data | 0 of 8014 |
| `DecompressTrainerFrontPic` | `src/battle_gfx_sfx_util` | data | 0 of 70 |
| `FreeTrainerFrontPicPaletteAndTile` | `src/battle_gfx_sfx_util` | data | 0 of 94 |
| `StartBerryCrush` | `src/berry_crush` | data | 0 of 6548 |
| `InitBerryPouch` | `src/berry_pouch` | data | 0 of 1226 |
| `InitTossQuantitySelectUI` | `src/berry_pouch` | data | 0 of 1212 |
| `Task_BerryPouch_DestroyDialogueWindowAndRefreshListMenu` | `src/berry_pouch` | data | 0 of 1076 |
| `DoCredits` | `src/credits` | data | 0 of 2350 |
| `EggHatch` | `src/daycare` | data | 0 of 1670 |
| `ShowDodrioBerryPickingRecords` | `src/dodrio_berry_picking` | data | 0 of 5194 |
| `StartFishing` | `src/field_player_avatar` | data | 0 of 898 |
| `CapeBrinkGetMoveToTeachLeadPokemon` | `src/field_specials` | data | 0 of 178 |
| `CB2_DoHallOfFameScreenDontSaveData` | `src/hall_of_fame` | data | 0 of 1308 |
| `CB2_InitHofPC` | `src/hall_of_fame` | data | 0 of 2078 |
| `ItemMenu_SetExitCallback` | `src/item_menu` | data | 0 of 2444 |
| `Task_ReturnToBagFromContextMenu` | `src/item_menu` | data | 0 of 1420 |
| `ItemPc_Init` | `src/item_pc` | data | 0 of 1360 |
| `ItemPc_SetInitializedFlag` | `src/item_pc` | data | 0 of 1644 |
| `TeachMoveRelearnerMove` | `src/learn_move` | data | 0 of 2088 |
| `m4aSongNumContinue` | `src/m4a` | data | 0 of 26 |
| `m4aSongNumStart` | `src/m4a` | data | 0 of 22 |
| `m4aSongNumStartOrChange` | `src/m4a` | data | 0 of 38 |
| `m4aSongNumStartOrContinue` | `src/m4a` | data | 0 of 42 |
| `m4aSongNumStop` | `src/m4a` | data | 0 of 26 |
| `CreateYesNoMenu` | `src/menu` | data | 0 of 180 |
| `PrintMoneyAmountInMoneyBoxWithBorder` | `src/money` | data | 0 of 44 |
| `MEScrCmd_givepokemon` | `src/mystery_event_script` | data | 0 of 134 |
| `CB2_OptionsMenuFromStartMenu` | `src/option_menu` | data | 0 of 1356 |
| `Overworld_GetMapHeaderByGroupAndId` | `src/overworld` | data | 0 of 12 |
| `SetObjEventTemplateMovementType` | `src/overworld` | data | 0 of 146 |
| `EnterPartyFromItemMenuInBattle` | `src/party_menu` | data | 0 of 358 |
| `GetItemEffectType` | `src/party_menu` | data | 0 of 292 |
| `ItemUseCB_RareCandy` | `src/party_menu` | data | 0 of 756 |
| `ItemUseCB_TryRestorePP` | `src/party_menu` | data | 0 of 418 |
| `BedroomPC` | `src/player_pc` | data | 0 of 40 |
| `PlayerPC` | `src/player_pc` | data | 0 of 1794 |
| `Battle_PrintStatBoosterEffectMessage` | `src/pokemon` | data | 0 of 124 |
| `GetBoxMonData3` | `src/pokemon` | data | 0 of 796 |
| `GetItemEffectParamOffset` | `src/pokemon` | data | 0 of 206 |
| `PokemonUseItemEffects` | `src/pokemon` | data | 0 of 2072 |
| `SetMultiuseSpriteTemplateToTrainerBack` | `src/pokemon` | data | 0 of 450 |
| `IsPokemonJumpSpeciesInParty` | `src/pokemon_jump` | data | 0 of 3378 |
| `PSA_PrintMessage` | `src/pokemon_special_anim_scene` | data | 0 of 244 |
| `IsCursorInBox` | `src/pokemon_storage_system_data` | data | 0 of 1888 |
| `QL_LoadAction_MovementOrGfxChange` | `src/quest_log_events` | data | 0 of 2820 |
| `InitRegionMapWithExitCB` | `src/region_map` | data | 0 of 10004 |
| `CreatePCMenu` | `src/script_menu` | data | 0 of 266 |
| `ScriptMenu_DisplayPCStartupPrompt` | `src/script_menu` | data | 0 of 78 |
| `ScriptMenu_MultichoiceWithDefault` | `src/script_menu` | data | 0 of 500 |
| `GetMartFontId` | `src/shop` | data | 0 of 1432 |
| `CB2_SetUpSaveAfterLinkBattle` | `src/start_menu` | data | 0 of 422 |
| `Pokedude_InitTMCase` | `src/tm_case` | data | 0 of 1502 |
| `ResetTMCaseCursorPos` | `src/tm_case` | data | 0 of 1756 |
| `CreateInGameTradePokemon` | `src/trade_scene` | data | 0 of 876 |
| `TrainerCard_GenerateCardForLinkPlayer` | `src/trainer_card` | data | 0 of 3178 |
| `AssignSpriteAnimsTable` | `src/trainer_pokemon_sprites` | data | 0 of 22 |
| `LoadPicPaletteBySlot` | `src/trainer_pokemon_sprites` | data | 0 of 32 |
| `LoadPicPaletteByTagOrSlot` | `src/trainer_pokemon_sprites` | data | 0 of 94 |
| `ResetAllPicSprites` | `src/trainer_pokemon_sprites` | data | 0 of 124 |
| `DoesCurrentMapHaveFishingMons` | `src/wild_encounter` | data | 0 of 28 |
| `FishingWildEncounter` | `src/wild_encounter` | data | 0 of 28 |
| `GetLocalWaterMon` | `src/wild_encounter` | data | 0 of 34 |
| `GetLocalWildMon` | `src/wild_encounter` | data | 0 of 70 |
| `RockSmashWildEncounter` | `src/wild_encounter` | data | 0 of 54 |
| `SeedWildEncounterRng` | `src/wild_encounter` | data | 0 of 96 |
| `StandardWildEncounter` | `src/wild_encounter` | data | 0 of 204 |
| `SweetScentWildEncounter` | `src/wild_encounter` | data | 0 of 92 |
| `GetSpeciesPokedexAreaMarkers` | `src/wild_pokemon_area` | data | 0 of 346 |
