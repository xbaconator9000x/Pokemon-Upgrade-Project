# Hook clusters per hack

Routines whose hooks land in the same block of new code, grouped by the vanilla functions that block refers to. Generated from `upc/reviews/*.json` by `tools/hook_sig.py`. One cluster is one piece of hack code, so it gets one decision.

## J&J official v1.2

- **battle, monsters and field** (8 engine); refers to (no vanilla calls): SetMoveEffect, StartTrainerBattle, TradeEvolutionScene, FldEff_PokecenterHeal, MovePlayerNotOnBike, FieldUseFunc_Repel, GetEvolutionTargetSpecies, UpdateRepelCounter
- **battle, monsters and field** (6 engine); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: UseFameChecker, FldEff_FlyOut, FldEff_SurfBlob, ShowMountainDisguiseFieldEffect, ShowSandDisguiseFieldEffect, ShowTreeDisguiseFieldEffect
- **saves** (5 carried); refers to (no vanilla calls): CEReaderTool_LoadTrainerTower, RunHelpSystemCallback, NewGameInitData, TryWriteSpecialSaveSector, RunSaveFailedScreen
- **battle, monsters and field** (5 engine); refers to CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a, DestroySprite+0x8: UpdatePickStateFromSpecialVar8005, ShowWarpArrowSprite, ItemUseOnFieldCB_Itemfinder, CreateInvisibleSprite, FldEff_QuestionMarkIcon
- **field effects and objects** (3 engine); refers to (no vanilla calls): LoadPlayerObjectReflectionPalette, LoadSpecialObjectReflectionPalette, StartWeather
- **battle, monsters and field** (3 engine); refers to AI_TypeCalc+0xd32, DestroySprite+0x8, SetOamMatrix+0x20: SetSpriteInvisible, CopyToSprites, DestroySprite
- **battle, monsters and field** (2 engine); refers to GetWhoStrikesFirst+0xd0c, GetWhoStrikesFirst+0xd58, HandleInputChooseMove+0x20a: HandleInputChooseMove, SetControllerToPlayer
- **battle and item rules** (2 engine); refers to (no vanilla calls): BufferMoveToLearnIntoBattleTextBuff2, CalculateBaseDamage
- **character customisation** (2 gap); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: CreateFameCheckerObject, CreateVirtualObject
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, FadeScreen+0x5a, FadeScreen+0x68: FadeScreen, SetCurrentAndNextWeather
- **battle, monsters and field** (2 engine); refers to FadeScreen+0x5a, FadeScreen+0x68, FuncIsActiveTask: UpdateSpritePaletteWithWeather, Weather_UpdateBlend
- **battle, monsters and field** (1 engine); refers to CreateTask, DestroyAnimVisualTask, FindTaskIdByFunc: OpponentBufferExecCompleted
- **bag, marts, TMs and dex** (1 engine); refers to CreateTask, DestroyAnimVisualTask, FindTaskIdByFunc: InitMoveSelectionsVarsAndStrings
- **battle, monsters and field** (1 engine); refers to ConvertIntToDecimalStringN, HandleLowHpMusicChange, PlayerHandleGetRawMonData+0x131c: PlayerHandleGetRawMonData
- **raid battles** (1 gap); refers to ConvertIntToDecimalStringN, DoHitAnimHealthboxEffect+0x18, DoHitAnimHealthboxEffect+0x76: BattleLoadAllHealthBoxesGfx
- **battle, monsters and field** (1 engine); refers to ConvertIntToDecimalStringN, DoHitAnimHealthboxEffect+0x18, DoHitAnimHealthboxEffect+0x76: InitBattlerHealthboxCoords
- **battle, monsters and field** (1 engine); refers to BtlController_EmitDataTransfer+0xf8, ConvertIntToDecimalStringN, GetWhoStrikesFirst+0x7d2: GetWhoStrikesFirst
- **battle tower** (1 gap); refers to (no vanilla calls): BattleSetup_GetBattleTowerBattleTransition
- **battle, monsters and field** (1 engine); refers to BattleSetup_GetTerrainId+0x348, BattleSetup_GetTerrainId+0x3ac, FldEff_PokeballTrail+0x13d0: BattleSetup_GetTerrainId
- **battle, monsters and field** (1 engine); refers to GetVarPointer, PlayTrainerEncounterMusic+0x92: PlayTrainerEncounterMusic
- **bag, marts, TMs and dex** (1 engine); refers to (no vanilla calls): GetMoveTarget
- **saves** (1 carried); refers to Save_ResetSaveCounters+0x288, Save_ResetSaveCounters+0xa40, memcpy: GetFlagAddr
- **character customisation** (1 gap); refers to (no vanilla calls): ObjectEventSetGraphicsId
- **battle, monsters and field** (1 engine); refers to ApplyGlobalFieldPaletteTint, BlendPalette, PatchObjectPalette: PatchObjectPaletteRange
- **trainer pictures by variable** (1 gap); refers to BattleSetup_GetTerrainId+0x348, BattleSetup_GetTerrainId+0x3ac, CreateTrainerSprite+0x14: CreateTrainerSprite

## J&J QoL RC125

- **battle, monsters and field** (11 engine); refers to (no vanilla calls): StartTrainerBattle, TradeEvolutionScene, FldEff_PokecenterHeal, MovePlayerNotOnBike, Task_BarnDoorWipe, FieldUseFunc_Repel, ItemUseCB_TMHM, GetEvolutionTargetSpecies ...
- **no CFRU annotation** (8 unread); refers to (no vanilla calls): AnimTask_DragonDanceWaver, RecvPacket_GameState, EReaderHandleTransfer, DoPokemonLeagueLightingEffect, ItemUseOutOfBattle_EscapeRope, ExecuteTableBasedItemEffect, LoadGameSave, WriteSaveBlock2
- **battle, monsters and field** (6 engine); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: UseFameChecker, FldEff_FlyOut, FldEff_SurfBlob, ShowMountainDisguiseFieldEffect, ShowSandDisguiseFieldEffect, ShowTreeDisguiseFieldEffect
- **battle, monsters and field** (5 engine); refers to CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a, DestroySprite+0x8: UpdatePickStateFromSpecialVar8005, ShowWarpArrowSprite, ItemUseOnFieldCB_Itemfinder, CreateInvisibleSprite, FldEff_QuestionMarkIcon
- **field effects and objects** (3 engine); refers to (no vanilla calls): LoadPlayerObjectReflectionPalette, LoadSpecialObjectReflectionPalette, StartWeather
- **battle, monsters and field** (3 engine); refers to AI_TypeCalc+0xd32, DestroySprite+0x8, SetOamMatrix+0x20: SetSpriteInvisible, CopyToSprites, DestroySprite
- **saves** (3 carried); refers to (no vanilla calls): RunHelpSystemCallback, NewGameInitData, HandleSavingData
- **battle, monsters and field** (2 engine); refers to GetWhoStrikesFirst+0xd0c, GetWhoStrikesFirst+0xd58, HandleInputChooseMove+0x20a: HandleInputChooseMove, SetControllerToPlayer
- **battle and item rules** (2 engine); refers to (no vanilla calls): BufferMoveToLearnIntoBattleTextBuff2, PokemonItemUseNoEffect
- **battle and item rules** (2 engine); refers to AI_TypeCalc+0x6c4, AI_TypeCalc+0x6c6, AbilityBattleEffects+0xc: AbilityBattleEffects, CalculateBaseDamage
- **character customisation** (2 gap); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: CreateFameCheckerObject, CreateVirtualObject
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, FadeScreen+0x5a, FadeScreen+0x68: FadeScreen, SetCurrentAndNextWeather
- **battle, monsters and field** (2 engine); refers to FadeScreen+0x5a, FadeScreen+0x68, FuncIsActiveTask: UpdateSpritePaletteWithWeather, Weather_UpdateBlend
- **bag, marts, TMs and dex** (2 engine); refers to (no vanilla calls): GoToBagMenu, CB2_ShowPartyMenuForItemUse
- **battle, monsters and field** (1 engine); refers to BattleAI_HandleItemUseBeforeAISetup+0x8, BattleAI_SetupAIData+0x8, BattleSetup_GetTerrainId+0x200: BattleAI_HandleItemUseBeforeAISetup
- **battle and item rules** (1 engine); refers to BattleAI_SetupAIData+0x8, BattleSetup_GetTerrainId+0x200, CalculateMonStats: BattleAI_SetupAIData
- **battle, monsters and field** (1 engine); refers to CreateTask, DestroyAnimVisualTask, FindTaskIdByFunc: OpponentBufferExecCompleted
- **bag, marts, TMs and dex** (1 engine); refers to CreateTask, DestroyAnimVisualTask, FindTaskIdByFunc: InitMoveSelectionsVarsAndStrings
- **battle, monsters and field** (1 engine); refers to ConvertIntToDecimalStringN, HandleLowHpMusicChange, PlayerHandleGetRawMonData+0x131c: PlayerHandleGetRawMonData
- **raid battles** (1 gap); refers to ConvertIntToDecimalStringN, DoHitAnimHealthboxEffect+0x18, DoHitAnimHealthboxEffect+0x76: BattleLoadAllHealthBoxesGfx
- **battle, monsters and field** (1 engine); refers to ConvertIntToDecimalStringN, DoHitAnimHealthboxEffect+0x18, DoHitAnimHealthboxEffect+0x76: InitBattlerHealthboxCoords
- **battle, monsters and field** (1 engine); refers to BtlController_EmitDataTransfer+0xf8, ConvertIntToDecimalStringN, GetWhoStrikesFirst+0x7d2: GetWhoStrikesFirst
- **battle, monsters and field** (1 engine); refers to AI_TypeCalc+0x144, AI_TypeCalc+0x2f4, AI_TypeCalc+0xbe0: IsRunningFromBattleImpossible
- **battle, monsters and field** (1 engine); refers to GetMonAbility, GetMonData3, Random: BattleStringExpandPlaceholders
- **battle, monsters and field** (1 engine); refers to AI_TypeCalc+0xbe0, AI_TypeCalc+0xbe2, AddTextPrinterParameterized3+0xc: SetMoveEffect

## Rocket

- **battle, monsters and field** (9 engine); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: UseFameChecker, FldEff_FlyOut, FldEff_NpcFlyOut, FldEff_Shadow, FldEff_SurfBlob, SetUpReflection, ShowMountainDisguiseFieldEffect, ShowSandDisguiseFieldEffect ...
- **battle, monsters and field** (5 engine); refers to (no vanilla calls): BattleStringExpandPlaceholders, BattleSetup_GetTerrainId, StartTrainerBattle, CB2_GiveHoldItem, Field_AskSaveTheGame
- **field effects and objects** (5 engine); refers to (no vanilla calls): FreeAndReserveObjectSpritePalettes, LoadPlayerObjectReflectionPalette, LoadSpecialObjectReflectionPalette, PatchObjectPalette, StartWeather
- **battle, monsters and field** (5 engine); refers to CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a, DestroySprite+0x8: UpdatePickStateFromSpecialVar8005, ShowWarpArrowSprite, ItemUseOnFieldCB_Itemfinder, CreateInvisibleSprite, FldEff_QuestionMarkIcon
- **battle, monsters and field** (3 engine); refers to DestroySprite+0x8, SetOamMatrix+0x20, SetUpReflection+0x218: SetSpriteInvisible, CopyToSprites, DestroySprite
- **character customisation** (2 gap); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: CreateFameCheckerObject, CreateVirtualObject
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, FadeScreen+0x5a, FadeScreen+0x68: FadeScreen, SetCurrentAndNextWeather
- **battle, monsters and field** (2 engine); refers to FadeScreen+0x5a, FadeScreen+0x68, FuncIsActiveTask: UpdateSpritePaletteWithWeather, Weather_UpdateBlend
- **bag, marts, TMs and dex** (2 engine); refers to (no vanilla calls): CopyTrainerId, DexScreen_RegisterMonToPokedex
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a: IndexOfSpritePaletteTag, LoadSpritePalette
- **battle, monsters and field** (1 engine); refers to AI_TypeCalc+0x60c, AI_TypeCalc+0x65c, AI_TypeCalc+0x720: GetWhoStrikesFirst
- **battle, monsters and field** (1 engine); refers to BattleScript_HitFromAtkAnimation+0x12, GetBattlerSide, GetBattlerTurnOrderNum: RunBattleScriptCommands
- **battle, monsters and field** (1 engine); refers to TryRunFromBattle+0x140, TryRunFromBattle+0x144: TryRunFromBattle
- **battle and item rules** (1 engine); refers to AI_CalcDmg+0x2b4, AI_CalcDmg+0x33c, AI_CalcDmg+0x348: AI_CalcDmg
- **battle, monsters and field** (1 engine); refers to AI_CalcDmg+0xf0, AbilityBattleEffects+0x17be, AbilityBattleEffects+0x1ba2: SetMoveEffect
- **tiers and Camomons** (1 gap); refers to AbilityBattleEffects+0x1c92, AbilityBattleEffects+0x6a8, BattleScriptPushCursor: UproarWakeUpCheck
- **battle and item rules** (1 engine); refers to AI_TypeCalc+0x16a, AI_TypeCalc+0x60c, AI_TypeCalc+0x65c: AbilityBattleEffects
- **battle, monsters and field** (1 engine); refers to AbilityBattleEffects+0x1c92, AbilityBattleEffects+0x9b0, AbilityBattleEffects+0xcc0: CheckMoveLimitations
- **battle, monsters and field** (1 engine); refers to AI_CalcDmg+0x33c, AI_CalcDmg+0x348, AI_CalcDmg+0xf0: DoBattlerEndTurnEffects
- **character customisation** (1 gap); refers to AbilityBattleEffects, BattleScriptPushCursor, CalculateBaseDamage+0x328: IsMonDisobedient
- **bag, marts, TMs and dex** (1 engine); refers to AbilityBattleEffects+0x1c92, AbilityBattleEffects+0x9b0, AbilityBattleEffects+0xcc0: TrySetCantSelectMoveBattleScript
- **character customisation** (1 gap); refers to (no vanilla calls): ObjectEventSetGraphicsId
- **battle, monsters and field** (1 engine); refers to ApplyGlobalFieldPaletteTint, BlendPalette, PatchObjectPalette: PatchObjectPaletteRange
- **battle, monsters and field** (1 engine); refers to ApplyGlobalFieldPaletteTint, LoadSpritePalettes+0x2c, TintPalette_GrayScale: LoadCustomWeatherSpritePalette
- **saves** (1 carried); refers to (no vanilla calls): RunHelpSystemCallback

## Odyssey

- **bag, marts, TMs and dex** (24 engine); refers to (no vanilla calls): IsNationalPokedexEnabled, AddBagItem, ApplyNewEncryptionKeyToBagItems, BagPocketGetFirstEmptySlot, CheckBagHasItem, CheckBagHasSpace, ClearBag, HasAtLeastOneBerry ...
- **battle, monsters and field** (17 engine); refers to (no vanilla calls): BattleIntroSlideEnd, GetWhoStrikesFirst, StartTrainerBattle, TradeEvolutionScene, MovePlayerNotOnBike, Snow_Finish, FieldUseFunc_Repel, MetatileBehavior_IsPuddle ...
- **no CFRU annotation** (9 unread); refers to (no vanilla calls): IdentifyFlash, RecordAbilityBattle, IsMysteryGiftEnabled, MetatileBehavior_IsJumpEast, MetatileBehavior_IsJumpNorth, MetatileBehavior_IsJumpSouth, MetatileBehavior_IsJumpWest, CB2_ReturnToFieldWithOpenMenu ...
- **battle, monsters and field** (9 engine); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: UseFameChecker, FldEff_FlyOut, FldEff_NpcFlyOut, FldEff_Shadow, FldEff_SurfBlob, SetUpReflection, ShowMountainDisguiseFieldEffect, ShowSandDisguiseFieldEffect ...
- **bag, marts, TMs and dex** (7 engine); refers to AllocZeroed, ClearItemSlots, InitBerryPouch+0x5f4: InitBerryPouch, PocketCalculateInitialCursorPosAndItemsAbove, Pocket_CalculateNItemsAndMaxShowed, UseRegisteredKeyItemOnField, IsPokemonJumpSpeciesInParty, ScrCmd_bufferitemnameplural, Pokedude_InitTMCase
- **field effects and objects** (6 engine); refers to (no vanilla calls): FreeAndReserveObjectSpritePalettes, LoadPlayerObjectReflectionPalette, LoadSpecialObjectReflectionPalette, PatchObjectPalette, FldEff_FieldMoveShowMonInit, StartWeather
- **saves** (6 carried); refers to (no vanilla calls): RunHelpSystemCallback, MoveSaveBlocks_ResetHeap, SetSaveBlocksPointers, NewGameInitData, GetBoxMonData3, SetMultiuseSpriteTemplateToTrainerBack
- **battle, monsters and field** (5 engine); refers to CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a, DestroySprite+0x8: UpdatePickStateFromSpecialVar8005, ShowWarpArrowSprite, ItemUseOnFieldCB_Itemfinder, CreateInvisibleSprite, FldEff_QuestionMarkIcon
- **vanilla workarounds and removals** (4 na); refers to (no vanilla calls): ItemUseCB_EvolutionStone, ShouldIgnoreDeoxysForm, TryStartQuestLogPlayback, CB2_ReturnToTradeMenuFromSummary
- **battle, monsters and field** (3 engine); refers to DestroySprite+0x8, SetOamMatrix+0x20, SetUpReflection+0x218: SetSpriteInvisible, CopyToSprites, DestroySprite
- **field effects and objects** (3 engine); refers to GetPlayerRunMovementAction, GetRideWaterCurrentMovementAction, GetWalkNormalMovementAction: PlayerRideWaterCurrent, PlayerRun, PlayerWalkNormal
- **battle, monsters and field** (2 engine); refers to BattleStringShouldBeColored, FaintClearSetData+0x5de, FieldUseFunc_PokeFlute+0x164: PlayerHandleGetRawMonData, FaintClearSetData
- **battle and item rules** (2 engine); refers to (no vanilla calls): AtkCanceller_UnableToUseMove, StartUseItemAnim_CantEvolve
- **character customisation** (2 gap); refers to AnimateSprite+0x1d8, ApplyGlobalFieldPaletteTint, BlendPalette: CreateFameCheckerObject, CreateVirtualObject
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, FadeScreen+0x5a, FadeScreen+0x68: FadeScreen, SetCurrentAndNextWeather
- **battle, monsters and field** (2 engine); refers to FadeScreen+0x5a, FadeScreen+0x68, FuncIsActiveTask: UpdateSpritePaletteWithWeather, Weather_UpdateBlend
- **battle, monsters and field** (2 engine); refers to ApplyGlobalFieldPaletteTint, CreateInvisibleSprite+0x17e, CreateInvisibleSprite+0x18a: IndexOfSpritePaletteTag, LoadSpritePalette
- **level cap** (1 gap); refers to AI_CalcDmg+0xe4, ClearStdWindowAndFrame+0x43a, CompleteOnInactiveTextPrinter+0xafa: CompleteOnInactiveTextPrinter
- **battle, monsters and field** (1 engine); refers to AI_CalcDmg+0xe4, CompleteOnInactiveTextPrinter+0xaac: SetControllerToPlayer
- **raid battles** (1 gap); refers to MoveBattleBar+0x318, MoveBattleBar+0x5c4, MoveBattleBar+0xfc: MoveBattleBar
- **battle, monsters and field** (1 engine); refers to TryRunFromBattle+0x140, TryRunFromBattle+0x144: TryRunFromBattle
- **battle and item rules** (1 engine); refers to AI_CalcDmg+0x33c, AI_CalcDmg+0x348, AI_CalcDmg+0x3d2: AI_CalcDmg
- **battle and item rules** (1 engine); refers to ItemBattleEffects+0x2a0, PokemonUseItemEffects+0x8c0: BufferMoveToLearnIntoBattleTextBuff2
- **battle, monsters and field** (1 engine); refers to AI_TypeCalc+0x220, AI_TypeCalc+0x24a, BattleScript_IntimidateActivationAnimLoop+0x42: SetMoveEffect
- **battle and item rules** (1 engine); refers to ItemId_GetHoldEffect, UproarWakeUpCheck+0x54b6, UproarWakeUpCheck+0x54de: TypeCalc

## Unbound

- **bag, marts, TMs and dex** (26 engine); refers to (no vanilla calls): GetMostSuitableMonToSwitchInto, BerryPouch_CursorResetToTop, BerryPouch_StartFadeToExitCallback, IsNationalPokedexEnabled, AddBagItem, ApplyNewEncryptionKeyToBagItems, BagGetQuantityByItemId, BagPocketGetFirstEmptySlot ...
- **field effects and objects** (24 engine); refers to (no vanilla calls): GetColorFromTextColorTable, DoShadowFieldEffect, FreeAndReserveObjectSpritePalettes, GroundEffect_DeepSandTracks, GroundEffect_SandTracks, InitJumpSpecial, LoadPlayerObjectReflectionPalette, LoadSpecialObjectReflectionPalette ...
- **vanilla workarounds and removals** (18 na); refers to (no vanilla calls): InitTossQuantitySelectUI, UpdateTallGrassFieldEffect, BackupHelpContext, RestoreHelpContext, SetHelpContext, SetHelpContextDontCheckBattle, SetLocalLinkPlayerId, BeginNormalPaletteFade ...
- **battle, monsters and field** (16 engine); refers to (no vanilla calls): AI_TrySwitchOrUseItem, AnimTask_SnatchOpposingMonMove, SetBattleEndCallbacks, HandleSpeciesGfxDataChange, BattleIntroSlideEnd, SpriteCB_AllyMon, BattleStringExpandPlaceholdersToDisplayedString, BattleSetup_ConfigureTrainerBattle ...
- **saves** (8 carried); refers to (no vanilla calls): CEReaderTool_LoadTrainerTower, RunHelpSystemCallback, MoveSaveBlocks_ResetHeap, SetSaveBlocksPointers, GetBoxMonData3, SetMultiuseSpriteTemplateToTrainerBack, TryWriteSpecialSaveSector, RunSaveFailedScreen
- **species graphics and lists** (8 engine); refers to (no vanilla calls): DecompressPicFromTable, AddItemIconObjectWithCustomObjectTemplate, GetSpeciesName, GetValidMonIconPalettePtr, MailSpeciesToIconSpecies, SafeFreeMonIconPalette, SafeLoadMonIconPalette, BuildOamBuffer
- **battle, monsters and field** (7 engine); refers to AnimTask_SwitchOutBallEffect+0x6c, AnimTask_ThrowBallSpecial+0x818, AnimTask_ThrowBallSpecial+0x81c: AnimTask_SwitchOutBallEffect, HandleInputChooseMove, BtlController_EmitChooseMove, SetUpBattleVars, CB2_InitBattle, FieldCB_WarpExitFadeFromBlack, ReturnFromLinkRoom
- **battle and item rules** (6 engine); refers to (no vanilla calls): RecordItemEffectBattle, ItemUseCB_Medicine, ItemUseCB_TryRestorePP, PokemonItemUseNoEffect, RemoveBattleMonPPBonus, StartUseItemAnim_CantEvolve
- **battle, monsters and field** (6 engine); refers to AnimateSprite+0x1d8, BlendPalette, BuildOamBuffer: UpdatePickStateFromSpecialVar8005, SetUpReflection, ShowWarpArrowSprite, ItemUseOnFieldCB_Itemfinder, CreateInvisibleSprite, FldEff_QuestionMarkIcon
- **battle, monsters and field** (6 engine); refers to CB2_ContinueSavedGame+0x3f8, CB2_ContinueSavedGame+0x7c8, CB2_ContinueSavedGame+0x7dc: FadeScreen, SetCurrentAndNextWeather, UpdateSpritePaletteWithWeather, Weather_UpdateBlend, Sandstorm_Finish, DoSSAnneDepartureCutscene
- **raid battles** (5 gap); refers to BattleDestroyYesNoCursorAt+0x284, BattleDestroyYesNoCursorAt+0x294, BattleLoadAllHealthBoxesGfx+0x10c: IsBattlerSpritePresent, BattleLoadAllHealthBoxesGfx, MoveBattleBar, BattleDestroyYesNoCursorAt, ReshowBattleScreenAfterMenu
- **followers** (5 carried); refers to AnimTask_SwitchOutBallEffect+0x6c, AnimTask_ThrowBallSpecial+0x818, AnimTask_ThrowBallSpecial+0x81c: GetObjectEventIdByLocalIdAndMap, SetObjectEventDirection, FieldCB_FallWarpExit, FieldUseFunc_Rod, Overworld_ResetStateAfterDigEscRope
- **battle, monsters and field** (4 engine); refers to AddTextPrinter+0x24, BattleLoadOpponentMonSpriteGfx+0x14, BattleLoadPlayerMonSpriteGfx+0x14: GetBattlerSpriteCoordAttr, SetBattlerShadowSpriteCallback, UpdateNickInHealthbox, LoadMapFromCameraTransition
- **coins** (4 carried); refers to ConvertIntToDecimalStringN, ScriptReadHalfword, ScriptReadWord: AddCoins, GetCoins, RemoveCoins, SetCoins
- **followers** (4 carried); refers to CB2_ContinueSavedGame+0x3f8, CB2_ContinueSavedGame+0x7c8, CB2_ContinueSavedGame+0x7dc: GetCollisionFlagsAtCoords, ObjectEventSetHeldMovement, FldEff_UseSurf, FieldUseFunc_Bike
- **character customisation** (4 gap); refers to SetPlayerAvatarTransitionFlags, VarGet: GetPlayerAvatarGraphicsIdByCurrentState, GetPlayerAvatarGraphicsIdByStateId, GetPlayerAvatarGraphicsIdByStateIdAndGender, GetPlayerAvatarStateTransitionByGraphicsId
- **Unbound map logic** (4 gap); refers to (no vanilla calls): AnimateElevator, GetElevatorFloor, GetUnlockedSeviiAreas, ExitSafariMode
- **coins** (4 carried); refers to (no vanilla calls): FieldUseFunc_CoinCase, ScrCmd_addcoins, ScrCmd_showcoinsbox, ScrCmd_updatecoinsbox
- **sound** (4 engine); refers to DestroyTask, FlagGet, IsNotWaitingForBGMStop: SetPokemonCryLength, PlayFanfareByFanfareNum, PlaySE1WithPanning, PlaySE2WithPanning
- **battle, monsters and field** (4 engine); refers to BattleStringExpandPlaceholders+0xdb0, BattleStringExpandPlaceholders+0xe26, FaintClearSetData+0x59c: GetAndCopyBoxMonDataAt, SeekToNextMonInBox, SetBoxMonDataAt, InitSummaryScreenData
- **battle, monsters and field** (4 engine); refers to FlagClear, GetBoxMonData3, GetPCBoxToSendMon: GetBoxNamePtr, GetBoxWallpaper, SetBoxWallpaper, ScrollToBox
- **battle, monsters and field** (4 engine); refers to CreateMonWithIVsPersonality, Random, ZeroEnemyPartyMons: ClearRoamerData, RoamerMove, RoamerMoveToOtherLocationSet, UpdateLocationHistoryForRoamer
- **battle, monsters and field** (3 engine); refers to CompleteOnInactiveTextPrinter+0xafa, CreateStartMenuWindow+0x20, GetBoxMonGender: TryAddPokeballIconToHealthbox, PrintCoinsString, EnterSafariMode
- **saves** (3 carried); refers to CB2_GiveHoldItem+0xa48, CB2_SetUpSaveAfterLinkBattle+0x16a, CreateInGameTradePokemon+0x408: GetFlagAddr, GetVarPointer, CB2_SetUpSaveAfterLinkBattle
- **battle, monsters and field** (3 engine); refers to BlendPalette, BuildOamBuffer, DoSSAnneDepartureCutscene+0x1c8: FldEff_FlyOut, FldEff_NpcFlyOut, FldEff_SurfBlob
