# Unbound review register

All 537 routines `upc audit` lists as not carried for Unbound (`upc/reviews/unbound.json`, built by `tools/review_cfru.py`
from CFRU's `hooks`, `bytereplacement` and `functionrewrites`). Run `upc audit ... --reviews upc/reviews/unbound.json`.

How far this review goes, plainly: a verdict comes from what CFRU says the patch is for, matched to the feature in the
expansion. It is not a disassembly of each routine. Routines CFRU does not name stay `unread`.

| Verdict | Routines | Meaning |
|---|---|---|
| engine | 325 | the expansion implements the same feature natively |
| carried | 36 | carried elsewhere in the tool (SaveBlock3 flags and vars, coins, followers) |
| na | 34 | CFRU removing or working around vanilla code the expansion already replaced |
| gap | 27 | Unbound features the port does not have: character customisation, raid battles, level cap, tier bans, randomiser, larger PC |
| unread | 115 | no CFRU annotation; still needs a disassembly read (mostly vanilla field effects, icons, sound, link) |

The 27 gaps are Unbound-specific mechanics and are not implemented. They need Unbound's data tables and scripts to drive
them, which is design work, not a converter fix.

| Routine | Verdict | Area |
|---|---|---|
| AGBPrintInit | na | vanilla workarounds and removals |
| AI_CalcDmg | unread | no CFRU annotation |
| AI_TrySwitchOrUseItem | engine | battle, monsters and field |
| AbilityBattleEffects | unread | no CFRU annotation |
| AddBagItem | engine | bag, marts, TMs and dex |
| AddCoins | carried | coins |
| AddItemIconObjectWithCustomObjectTemplate | unread | no CFRU annotation |
| AnimTask_AirCutterProjectile | engine | battle, monsters and field |
| AnimTask_CreateRaindrops | engine | battle, monsters and field |
| AnimTask_CreateSurfWave | engine | battle, monsters and field |
| AnimTask_DestinyBondWhiteShadow | engine | battle, monsters and field |
| AnimTask_ElectricBolt | engine | battle, monsters and field |
| AnimTask_ElectricChargingParticles | engine | battle, monsters and field |
| AnimTask_FreeBallGfx | engine | battle, monsters and field |
| AnimTask_GetBattleTerrain | unread | no CFRU annotation |
| AnimTask_GrowAndGrayscale | engine | battle, monsters and field |
| AnimTask_GrudgeFlames | engine | battle, monsters and field |
| AnimTask_LoadBallGfx | engine | battle, monsters and field |
| AnimTask_PainSplitMovement | engine | battle, monsters and field |
| AnimTask_Rollout | engine | battle, monsters and field |
| AnimTask_SetCamouflageBlend | engine | battle, monsters and field |
| AnimTask_ShakeAndSinkMon | engine | battle, monsters and field |
| AnimTask_SkillSwap | engine | battle, monsters and field |
| AnimTask_SlideOffScreen | engine | battle, monsters and field |
| AnimTask_SnatchOpposingMonMove | engine | battle, monsters and field |
| AnimTask_SwitchOutBallEffect | engine | battle, monsters and field |
| AnimTask_ThrowBall | engine | battle, monsters and field |
| AnimTask_ThrowBallSpecial | engine | battle, monsters and field |
| AnimTask_TranslateMonEllipticalRespectSide | engine | battle, monsters and field |
| AnimTask_VoltTackleBolt | engine | battle, monsters and field |
| AnimateElevator | unread | no CFRU annotation |
| AnimatePcTurnOff | unread | no CFRU annotation |
| AnimatePcTurnOn | unread | no CFRU annotation |
| ApplyGlobalTintToPaletteSlot | engine | battle, monsters and field |
| ApplyNewEncryptionKeyToBagItems | engine | bag, marts, TMs and dex |
| AtkCanceller_UnableToUseMove | unread | no CFRU annotation |
| BGMusicStopped | unread | no CFRU annotation |
| BackupHelpContext | na | vanilla workarounds and removals |
| BagGetQuantityByItemId | engine | bag, marts, TMs and dex |
| BagPocketCompaction | engine | bag, marts, TMs and dex |
| BagPocketGetFirstEmptySlot | engine | bag, marts, TMs and dex |
| BattleAI_ChooseMoveOrAction | engine | battle, monsters and field |
| BattleAI_HandleItemUseBeforeAISetup | engine | battle, monsters and field |
| BattleAI_SetupAIData | unread | no CFRU annotation |
| BattleDestroyYesNoCursorAt | gap | raid battles |
| BattleIntroSlideEnd | engine | battle, monsters and field |
| BattleLoadAllHealthBoxesGfx | gap | raid battles |
| BattleLoadOpponentMonSpriteGfx | engine | bag, marts, TMs and dex |
| BattleLoadPlayerMonSpriteGfx | engine | battle, monsters and field |
| BattleSetup_ConfigureTrainerBattle | engine | battle, monsters and field |
| BattleSetup_GetBattleTowerBattleTransition | unread | no CFRU annotation |
| BattleSetup_GetTerrainId | engine | battle, monsters and field |
| BattleStringExpandPlaceholders | engine | battle, monsters and field |
| BattleStringExpandPlaceholdersToDisplayedString | engine | battle, monsters and field |
| BattleTower_SoftReset | unread | no CFRU annotation |
| BattleTurnPassed | engine | battle, monsters and field |
| BattleUseFunc_PokeBallEtc | engine | battle, monsters and field |
| BattleUseFunc_PokeDoll | engine | battle, monsters and field |
| BeginNormalPaletteFade | na | vanilla workarounds and removals |
| BerryPouch_CursorResetToTop | engine | bag, marts, TMs and dex |
| BerryPouch_StartFadeToExitCallback | engine | bag, marts, TMs and dex |
| BoxMonAtToMon | engine | battle, monsters and field |
| BtlController_EmitChooseMove | engine | battle, monsters and field |
| BtlController_EmitPrintSelectionString | engine | battle, monsters and field |
| BtlController_EmitPrintString | engine | battle, monsters and field |
| BufferMoveToLearnIntoBattleTextBuff2 | unread | no CFRU annotation |
| BuildOamBuffer | unread | no CFRU annotation |
| CB1_Overworld | engine | battle, monsters and field |
| CB2_BagMenuFromBattle | engine | bag, marts, TMs and dex |
| CB2_ClosePokedex | engine | battle, monsters and field |
| CB2_ContinueSavedGame | gap | character customisation |
| CB2_DoHallOfFameScreen | engine | battle, monsters and field |
| CB2_DoHallOfFameScreenDontSaveData | engine | battle, monsters and field |
| CB2_GiveHoldItem | engine | battle, monsters and field |
| CB2_InitBattle | engine | battle, monsters and field |
| CB2_InitCopyrightScreenAfterTitleScreen | unread | no CFRU annotation |
| CB2_InitHofPC | engine | bag, marts, TMs and dex |
| CB2_InitMainMenu | na | vanilla workarounds and removals |
| CB2_InitTitleScreen | unread | no CFRU annotation |
| CB2_OpenFlyMap | unread | no CFRU annotation |
| CB2_OptionsMenuFromStartMenu | engine | bag, marts, TMs and dex |
| CB2_ReturnToTradeMenuFromSummary | na | vanilla workarounds and removals |
| CB2_SetUpSaveAfterLinkBattle | carried | saves |
| CB2_ShowDiploma | na | vanilla workarounds and removals |
| CB2_ShowPartyMenuForItemUse | engine | bag, marts, TMs and dex |
| CEReaderTool_LoadTrainerTower | carried | saves |
| CableClub_AskSaveTheGame | na | vanilla workarounds and removals |
| CalculateBaseDamage | unread | no CFRU annotation |
| CalculateMonStats | engine | battle, monsters and field |
| CanMonLearnTMHM | engine | bag, marts, TMs and dex |
| CanUseEscapeRopeOnCurrMap | engine | battle, monsters and field |
| CancelMultiTurnMoves | engine | battle, monsters and field |
| CheckBagHasItem | engine | bag, marts, TMs and dex |
| CheckBagHasSpace | engine | bag, marts, TMs and dex |
| CheckForObjectEventCollision | unread | no CFRU annotation |
| CheckMoveLimitations | engine | battle, monsters and field |
| CheckPartyHasHadPokerus | engine | battle, monsters and field |
| ChooseMonForMoveTutor | engine | bag, marts, TMs and dex |
| ClearBag | engine | bag, marts, TMs and dex |
| ClearBattleMonForms | engine | bag, marts, TMs and dex |
| ClearRoamerData | engine | battle, monsters and field |
| ClearSelectedPartyOrder | engine | battle, monsters and field |
| ClearTemporarySpeciesSpriteData | engine | battle, monsters and field |
| CompleteOnInactiveTextPrinter | gap | level cap |
| ContextNpcGetTextColor | engine | battle, monsters and field |
| CopyBoxMonAt | engine | battle, monsters and field |
| CopyToSprites | engine | battle, monsters and field |
| CopyTrainerId | engine | bag, marts, TMs and dex |
| CountPartyMons | engine | battle, monsters and field |
| CreateBoxMon | gap | level cap |
| CreateBoxMonIconAtPos | unread | no CFRU annotation |
| CreateEgg | engine | battle, monsters and field |
| CreateFameCheckerObject | gap | character customisation |
| CreateInGameTradePokemon | carried | saves |
| CreateInvisibleSprite | engine | battle, monsters and field |
| CreateMonIcon | unread | no CFRU annotation |
| CreateMonSprite_PicBox | unread | no CFRU annotation |
| CreateMovingMonIcon | unread | no CFRU annotation |
| CreatePartyMonsSprites | unread | no CFRU annotation |
| CreatePartyStatusSummarySprites | engine | battle, monsters and field |
| CreatePokeballSpriteToReleaseMon | na | vanilla workarounds and removals |
| CreateScriptedWildMon | unread | no CFRU annotation |
| CreateTradePokeballSprite | na | vanilla workarounds and removals |
| CreateTrainerPicSprite | gap | character customisation |
| CreateUnknownDebugSprite | engine | battle, monsters and field |
| CreateVirtualObject | gap | character customisation |
| DecompressPicFromTable | unread | no CFRU annotation |
| DestroyAnimSoundTask | engine | battle, monsters and field |
| DestroySprite | engine | battle, monsters and field |
| DexScreen_DestroyAreaScreenResources | engine | bag, marts, TMs and dex |
| DexScreen_DrawMonAreaPage | engine | bag, marts, TMs and dex |
| DexScreen_DrawMonFootprint | engine | bag, marts, TMs and dex |
| DexScreen_GetSetPokedexFlag | engine | bag, marts, TMs and dex |
| DexScreen_LoadResources | engine | bag, marts, TMs and dex |
| DexScreen_PrintMonCategory | engine | bag, marts, TMs and dex |
| DexScreen_PrintMonFlavorText | engine | bag, marts, TMs and dex |
| DexScreen_PrintMonHeight | engine | bag, marts, TMs and dex |
| DexScreen_PrintMonWeight | engine | bag, marts, TMs and dex |
| DexScreen_RegisterMonToPokedex | engine | bag, marts, TMs and dex |
| DisplayPartyMenuStdMessage | engine | battle, monsters and field |
| DoBattlerEndTurnEffects | engine | battle, monsters and field |
| DoCredits | na | vanilla workarounds and removals |
| DoFieldEndTurnEffects | unread | no CFRU annotation |
| DoHitAnimHealthboxEffect | engine | battle, monsters and field |
| DoMoveAnim | engine | battle, monsters and field |
| DoPoisonFieldEffect | engine | battle, monsters and field |
| DoPokeballSendOutAnimation | engine | battle, monsters and field |
| DoSSAnneDepartureCutscene | engine | battle, monsters and field |
| DoShadowFieldEffect | unread | no CFRU annotation |
| DoesCurrentMapHaveFishingMons | engine | bag, marts, TMs and dex |
| DrawBattleEntryBackground | engine | battle, monsters and field |
| DrawDoorMetatileAt | engine | battle, monsters and field |
| DrawLevelUpWindowPg2 | gap | level cap |
| DynamicPlaceholderTextUtil_ExpandPlaceholders | unread | no CFRU annotation |
| EggHatch | engine | battle, monsters and field |
| EnterPartyFromItemMenuInBattle | engine | battle, monsters and field |
| EnterSafariMode | engine | battle, monsters and field |
| EvolutionScene | na | vanilla workarounds and removals |
| ExitSafariMode | unread | no CFRU annotation |
| FadeScreen | engine | battle, monsters and field |
| FaintClearSetData | engine | battle, monsters and field |
| FieldCB_DefaultWarpExit | carried | followers |
| FieldCB_FallWarpExit | carried | followers |
| FieldCB_RushInjuredPokemonToCenter | engine | battle, monsters and field |
| FieldCB_WarpExitFadeFromBlack | engine | battle, monsters and field |
| FieldGetPlayerInput | na | vanilla workarounds and removals |
| FieldUseFunc_Bike | carried | followers |
| FieldUseFunc_CoinCase | carried | coins |
| FieldUseFunc_Repel | engine | battle, monsters and field |
| FieldUseFunc_Rod | carried | followers |
| Field_AskSaveTheGame | engine | battle, monsters and field |
| FishingWildEncounter | engine | battle, monsters and field |
| FldEff_CutGrass | engine | battle, monsters and field |
| FldEff_FeetInFlowingWater | unread | no CFRU annotation |
| FldEff_FieldMoveShowMonInit | unread | no CFRU annotation |
| FldEff_FlyIn | unread | no CFRU annotation |
| FldEff_FlyOut | engine | battle, monsters and field |
| FldEff_NpcFlyOut | engine | battle, monsters and field |
| FldEff_PokecenterHeal | engine | battle, monsters and field |
| FldEff_QuestionMarkIcon | engine | battle, monsters and field |
| FldEff_SandFootprints | engine | battle, monsters and field |
| FldEff_SandPile | unread | no CFRU annotation |
| FldEff_Shadow | engine | battle, monsters and field |
| FldEff_Splash | unread | no CFRU annotation |
| FldEff_SurfBlob | engine | battle, monsters and field |
| FldEff_TallGrass | unread | no CFRU annotation |
| FldEff_UseSurf | carried | followers |
| FldEff_UseWaterfall | engine | battle, monsters and field |
| FreeAndReserveObjectSpritePalettes | unread | no CFRU annotation |
| FreeBallGfx | engine | battle, monsters and field |
| GetAbilityBySpecies | engine | bag, marts, TMs and dex |
| GetAndCopyBoxMonDataAt | engine | battle, monsters and field |
| GetBagItemQuantity | engine | bag, marts, TMs and dex |
| GetBattleTerrainGfxPtrs | unread | no CFRU annotation |
| GetBattlerForBattleScript | engine | battle, monsters and field |
| GetBattlerSpriteCoord | gap | raid battles |
| GetBattlerSpriteCoordAttr | engine | battle, monsters and field |
| GetBoxMonData3 | carried | saves |
| GetBoxMonDataAt | engine | battle, monsters and field |
| GetBoxMonNickAt | engine | battle, monsters and field |
| GetBoxNamePtr | engine | battle, monsters and field |
| GetBoxWallpaper | engine | battle, monsters and field |
| GetBoxedMonPtr | engine | battle, monsters and field |
| GetCoins | carried | coins |
| GetCollisionFlagsAtCoords | carried | followers |
| GetColorFromTextColorTable | unread | no CFRU annotation |
| GetDaycarePokemonCount | engine | battle, monsters and field |
| GetElevatorFloor | unread | no CFRU annotation |
| GetEvolutionTargetSpecies | engine | battle, monsters and field |
| GetFlagAddr | carried | saves |
| GetGameProgressForLinkTrade | na | vanilla workarounds and removals |
| GetIconSpecies | unread | no CFRU annotation |
| GetInGameTradeSpeciesInfo | na | vanilla workarounds and removals |
| GetInitialPlayerAvatarState | engine | battle, monsters and field |
| GetItemEffectParamOffset | engine | battle, monsters and field |
| GetItemEffectType | engine | bag, marts, TMs and dex |
| GetItemIconGfxPtr | engine | bag, marts, TMs and dex |
| GetKantoPokedexCount | engine | bag, marts, TMs and dex |
| GetLRKeysPressed | na | vanilla workarounds and removals |
| GetLRKeysPressedAndHeld | na | vanilla workarounds and removals |
| GetLedgeJumpDirection | engine | battle, monsters and field |
| GetLevelUpMovesBySpecies | engine | battle, monsters and field |
| GetLocalWaterMon | engine | battle, monsters and field |
| GetLocalWildMon | engine | battle, monsters and field |
| GetMartFontId | engine | bag, marts, TMs and dex |
| GetMonAbility | engine | bag, marts, TMs and dex |
| GetMonAilment | engine | bag, marts, TMs and dex |
| GetMonFrontSpritePal | engine | bag, marts, TMs and dex |
| GetMonIconTiles | engine | bag, marts, TMs and dex |
| GetMonSpritePalFromSpeciesAndPersonality | engine | bag, marts, TMs and dex |
| GetMonSpritePalStructFromOtIdPersonality | engine | bag, marts, TMs and dex |
| GetMostSuitableMonToSwitchInto | engine | bag, marts, TMs and dex |
| GetMoveRelearnerMoves | engine | bag, marts, TMs and dex |
| GetNumLevelsGainedFromDaycare | engine | battle, monsters and field |
| GetNumberOfRelearnableMoves | engine | battle, monsters and field |
| GetObjectEventIdByLocalIdAndMap | carried | followers |
| GetPlayerAvatarGenderByGraphicsId | gap | character customisation |
| GetPlayerAvatarGraphicsIdByCurrentState | gap | character customisation |
| GetPlayerAvatarGraphicsIdByStateId | gap | character customisation |
| GetPlayerAvatarGraphicsIdByStateIdAndGender | gap | character customisation |
| GetPlayerAvatarStateTransitionByGraphicsId | gap | character customisation |
| GetPlayerSpeed | engine | battle, monsters and field |
| GetPokedexCount | engine | bag, marts, TMs and dex |
| GetSpeciesName | unread | no CFRU annotation |
| GetSpeciesPokedexAreaMarkers | engine | bag, marts, TMs and dex |
| GetTextSpeedSetting | unread | no CFRU annotation |
| GetTrainerWonSpeech | engine | battle, monsters and field |
| GetUnlockedSeviiAreas | unread | no CFRU annotation |
| GetValidMonIconPalIndex | engine | bag, marts, TMs and dex |
| GetValidMonIconPalettePtr | unread | no CFRU annotation |
| GetVarPointer | carried | saves |
| GetWhoStrikesFirst | engine | battle, monsters and field |
| GiveEggFromDaycare | engine | battle, monsters and field |
| GiveMoveToMon | engine | battle, monsters and field |
| GroundEffect_DeepSandTracks | unread | no CFRU annotation |
| GroundEffect_SandTracks | unread | no CFRU annotation |
| HandleFaintedMonActions | engine | battle, monsters and field |
| HandleInputChooseMove | engine | battle, monsters and field |
| HandleIntroSlide | engine | battle, monsters and field |
| HandleSavingData | carried | saves |
| HandleSpeciesGfxDataChange | engine | battle, monsters and field |
| HandleWishPerishSongOnTurnEnd | engine | battle, monsters and field |
| HasAllKantoMons | unread | no CFRU annotation |
| HasAllMons | unread | no CFRU annotation |
| HasAtLeastOneBerry | engine | bag, marts, TMs and dex |
| HasNoMonsToSwitch | engine | battle, monsters and field |
| IndexOfSpritePaletteTag | engine | battle, monsters and field |
| InitBattleControllers | engine | battle, monsters and field |
| InitBattlerHealthboxCoords | engine | battle, monsters and field |
| InitBerryPouch | engine | bag, marts, TMs and dex |
| InitJumpSpecial | unread | no CFRU annotation |
| InitMoveSelectionsVarsAndStrings | engine | bag, marts, TMs and dex |
| InitPartyMenu | engine | battle, monsters and field |
| InitRoamer | engine | battle, monsters and field |
| InitSummaryScreenData | engine | battle, monsters and field |
| InitTMCase | engine | bag, marts, TMs and dex |
| InitTossQuantitySelectUI | na | vanilla workarounds and removals |
| IsBattlerSpritePresent | gap | raid battles |
| IsCursorInBox | engine | battle, monsters and field |
| IsFanfareTaskInactive | unread | no CFRU annotation |
| IsHMMove2 | engine | bag, marts, TMs and dex |
| IsMonDisobedient | gap | character customisation |
| IsMoveHm | engine | bag, marts, TMs and dex |
| IsMultiBattle | engine | battle, monsters and field |
| IsNationalPokedexEnabled | engine | bag, marts, TMs and dex |
| IsPageFlipInput | gap | tiers and Camomons |
| IsPocketNotEmpty | engine | bag, marts, TMs and dex |
| IsPokemonJumpSpeciesInParty | engine | bag, marts, TMs and dex |
| IsRunningFromBattleImpossible | engine | battle, monsters and field |
| IsTrainerReadyForRematch | unread | no CFRU annotation |
| ItemBattleEffects | unread | no CFRU annotation |
| ItemIdToBallId | engine | battle, monsters and field |
| ItemIdToBattleMoveId | engine | battle, monsters and field |
| ItemIdToBerryType | engine | bag, marts, TMs and dex |
| ItemId_GetHoldEffect | engine | bag, marts, TMs and dex |
| ItemId_GetName | engine | bag, marts, TMs and dex |
| ItemId_GetPrice | engine | bag, marts, TMs and dex |
| ItemId_GetSecondaryId | engine | battle, monsters and field |
| ItemMenu_SetExitCallback | engine | bag, marts, TMs and dex |
| ItemPc_SetInitializedFlag | unread | no CFRU annotation |
| ItemUseCB_EvolutionStone | na | vanilla workarounds and removals |
| ItemUseCB_Medicine | unread | no CFRU annotation |
| ItemUseCB_MedicineStep | engine | battle, monsters and field |
| ItemUseCB_RareCandy | engine | battle, monsters and field |
| ItemUseCB_TMHM | engine | battle, monsters and field |
| ItemUseCB_TryRestorePP | unread | no CFRU annotation |
| ItemUseOnFieldCB_Itemfinder | engine | battle, monsters and field |
| LaunchBattleAnimation | engine | battle, monsters and field |
| LinkTradeDrawWindow | na | vanilla workarounds and removals |
| ListMenu | engine | battle, monsters and field |
| ListMenu_ProcessInput | engine | bag, marts, TMs and dex |
| LoadAndCreateEnemyShadowSprites | engine | battle, monsters and field |
| LoadBallGfx | engine | battle, monsters and field |
| LoadChosenBattleElement | unread | no CFRU annotation |
| LoadCustomWeatherSpritePalette | engine | battle, monsters and field |
| LoadDroughtWeatherPalettes | unread | no CFRU annotation |
| LoadMapFromCameraTransition | engine | battle, monsters and field |
| LoadObjectEventPaletteSet | engine | battle, monsters and field |
| LoadPicPaletteBySlot | gap | character customisation |
| LoadPlayerObjectReflectionPalette | unread | no CFRU annotation |
| LoadSpecialObjectReflectionPalette | unread | no CFRU annotation |
| LoadSpecialPokePic | unread | no CFRU annotation |
| LoadSpecialPokePic_DontHandleDeoxys | unread | no CFRU annotation |
| LoadSpritePalette | engine | battle, monsters and field |
| MailSpeciesToIconSpecies | unread | no CFRU annotation |
| MapGridGetCollisionAt | engine | battle, monsters and field |
| MetatileBehavior_IsAshGrass | unread | no CFRU annotation |
| MetatileBehavior_IsDiveable | engine | battle, monsters and field |
| MetatileBehavior_IsPuddle | engine | battle, monsters and field |
| MetatileBehavior_IsUnableToEmerge | engine | battle, monsters and field |
| MonGainEVs | engine | battle, monsters and field |
| MonTryLearningNewMove | engine | battle, monsters and field |
| MoveBattleBar | gap | raid battles |
| MoveNextDirectionInSequence | unread | no CFRU annotation |
| MoveObjectEventToMapCoords | unread | no CFRU annotation |
| MovePlayerNotOnBike | engine | battle, monsters and field |
| MovePlayerOnBike | engine | battle, monsters and field |
| MoveSaveBlocks_ResetHeap | carried | saves |
| MultiMove_TryMoveGroup | unread | no CFRU annotation |
| NationalPokedexNumToSpecies | engine | bag, marts, TMs and dex |
| NewGameInitData | carried | saves |
| ObjectEventSetGraphicsId | gap | character customisation |
| ObjectEventSetHeldMovement | carried | followers |
| OpponentBufferExecCompleted | engine | battle, monsters and field |
| Overworld_DoScrollSceneForCredits | na | vanilla workarounds and removals |
| Overworld_GetMapHeaderByGroupAndId | engine | bag, marts, TMs and dex |
| Overworld_IsBikingAllowed | engine | battle, monsters and field |
| Overworld_MusicCanOverrideMapMusic | unread | no CFRU annotation |
| Overworld_ResetStateAfterDigEscRope | carried | followers |
| Overworld_SetWarpDestinationFromWarp | unread | no CFRU annotation |
| PartySpreadPokerus | engine | battle, monsters and field |
| PatchObjectPalette | unread | no CFRU annotation |
| PatchObjectPaletteRange | engine | battle, monsters and field |
| PlayCryInternal | engine | battle, monsters and field |
| PlayFanfareByFanfareNum | unread | no CFRU annotation |
| PlaySE | unread | no CFRU annotation |
| PlaySE12WithPanning | unread | no CFRU annotation |
| PlaySE1WithPanning | unread | no CFRU annotation |
| PlaySE2WithPanning | unread | no CFRU annotation |
| PlaySlotMachine | carried | coins |
| PlayTimeCounter_Update | na | vanilla workarounds and removals |
| PlayTrainerEncounterMusic | engine | battle, monsters and field |
| PlayerHandleGetRawMonData | engine | battle, monsters and field |
| PlayerHasGrassPokemonInParty | unread | no CFRU annotation |
| PlayerIsMovingOnRockStairs | unread | no CFRU annotation |
| PlayerJumpLedge | engine | battle, monsters and field |
| PlayerOnBikeCollide | engine | battle, monsters and field |
| PlayerRideWaterCurrent | unread | no CFRU annotation |
| PlayerRun | unread | no CFRU annotation |
| PlayerShakeHeadOrWalkInPlace | unread | no CFRU annotation |
| PlayerUseAcroBikeOnBumpySlope | carried | followers |
| PlayerWalkNormal | unread | no CFRU annotation |
| PocketCalculateInitialCursorPosAndItemsAbove | engine | bag, marts, TMs and dex |
| Pocket_CalculateNItemsAndMaxShowed | engine | bag, marts, TMs and dex |
| Pokedude_InitTMCase | engine | bag, marts, TMs and dex |
| PokemonItemUseNoEffect | unread | no CFRU annotation |
| PokemonUseItemEffects | gap | level cap |
| PrepareStringBattle | engine | battle, monsters and field |
| PrintCoinsString | engine | battle, monsters and field |
| ProcessPlayerFieldInput | engine | battle, monsters and field |
| QL_RestoreMapLayoutId | na | vanilla workarounds and removals |
| QL_StartRecordingAction | na | vanilla workarounds and removals |
| QuestLog_CutRecording | na | vanilla workarounds and removals |
| RandomlyGivePartyPokerus | engine | battle, monsters and field |
| RecordItemEffectBattle | unread | no CFRU annotation |
| ReducePlayerPartyToThree | engine | battle, monsters and field |
| RejectEggFromDayCare | engine | battle, monsters and field |
| RemoveBagItem | engine | bag, marts, TMs and dex |
| RemoveBattleMonPPBonus | unread | no CFRU annotation |
| RemoveCoins | carried | coins |
| ResetEncounterRateModifiers | na | vanilla workarounds and removals |
| ResetTMCaseCursorPos | engine | bag, marts, TMs and dex |
| ReshowBattleScreenAfterMenu | gap | raid battles |
| RestoreHelpContext | na | vanilla workarounds and removals |
| RestoreSerialTimer3IntrHandlers | unread | no CFRU annotation |
| ResumePausedWeather | unread | no CFRU annotation |
| ReturnFromHallOfFamePC | engine | battle, monsters and field |
| ReturnFromLinkRoom | engine | battle, monsters and field |
| RfuMain1 | unread | no CFRU annotation |
| RoamerMove | engine | battle, monsters and field |
| RoamerMoveToOtherLocationSet | engine | battle, monsters and field |
| RockSmashWildEncounter | engine | battle, monsters and field |
| RunBattleScriptCommands | engine | battle, monsters and field |
| RunHelpSystemCallback | carried | saves |
| RunOnResumeMapScript | engine | battle, monsters and field |
| RunOnTransitionMapScript | engine | battle, monsters and field |
| RunSaveFailedScreen | carried | saves |
| SafeFreeMonIconPalette | unread | no CFRU annotation |
| SafeLoadMonIconPalette | unread | no CFRU annotation |
| Sandstorm_Finish | engine | battle, monsters and field |
| SanitizeItemId | engine | bag, marts, TMs and dex |
| Save_ResetSaveCounters | carried | saves |
| ScanlineEffect_InitHBlankDmaTransfer | unread | no CFRU annotation |
| ScrCmd_addcoins | carried | coins |
| ScrCmd_bufferitemnameplural | engine | bag, marts, TMs and dex |
| ScrCmd_closemessage | unread | no CFRU annotation |
| ScrCmd_setwildbattle | engine | battle, monsters and field |
| ScrCmd_showcoinsbox | carried | coins |
| ScrCmd_updatecoinsbox | carried | coins |
| ScriptGiveMon | engine | battle, monsters and field |
| ScriptMenu_ShowPokemonPic | gap | randomiser |
| ScrollToBox | engine | battle, monsters and field |
| SeedWildEncounterRng | engine | bag, marts, TMs and dex |
| SeekToNextMonInBox | engine | battle, monsters and field |
| SetAllRenewableItemFlags | unread | no CFRU annotation |
| SetAverageBattlerPositions | engine | battle, monsters and field |
| SetBagPocketsPointers | engine | bag, marts, TMs and dex |
| SetBattleEndCallbacks | engine | battle, monsters and field |
| SetBattleMonMoveSlot | engine | battle, monsters and field |
| SetBattledTrainerFlag | engine | battle, monsters and field |
| SetBattlerShadowSpriteCallback | engine | battle, monsters and field |
| SetBattlerSpriteYOffsetFromOtherYScale | engine | battle, monsters and field |
| SetBoxMonAt | engine | battle, monsters and field |
| SetBoxMonDataAt | engine | battle, monsters and field |
| SetBoxMonNickAt | engine | battle, monsters and field |
| SetBoxWallpaper | engine | battle, monsters and field |
| SetCoins | carried | coins |
| SetControllerToLinkOpponent | engine | battle, monsters and field |
| SetControllerToPlayer | engine | battle, monsters and field |
| SetCurrentAndNextWeather | engine | battle, monsters and field |
| SetDeoxysStats | na | vanilla workarounds and removals |
| SetHelpContext | na | vanilla workarounds and removals |
| SetHelpContextDontCheckBattle | na | vanilla workarounds and removals |
| SetIcefallCaveCrackedIceMetatiles | engine | bag, marts, TMs and dex |
| SetLastHealLocationWarp | unread | no CFRU annotation |
| SetLocalLinkPlayerId | na | vanilla workarounds and removals |
| SetMonMoveSlot | engine | bag, marts, TMs and dex |
| SetMoveEffect | engine | battle, monsters and field |
| SetMultiuseSpriteTemplateToTrainerBack | carried | saves |
| SetObjectEventDirection | carried | followers |
| SetPlacedMonSprite | gap | storage |
| SetPokemonCryLength | unread | no CFRU annotation |
| SetRoamerInactive | engine | battle, monsters and field |
| SetSaveBlocksPointers | carried | saves |
| SetSerialCallback | unread | no CFRU annotation |
| SetSpriteInvisible | engine | battle, monsters and field |
| SetUpBattleVars | engine | battle, monsters and field |
| SetUpFieldTasks | unread | no CFRU annotation |
| SetUpReflection | engine | battle, monsters and field |
| SetWildMonHeldItem | unread | no CFRU annotation |
| ShouldEggHatch | engine | battle, monsters and field |
| ShouldIgnoreDeoxysForm | na | vanilla workarounds and removals |
| ShowMountainDisguiseFieldEffect | engine | battle, monsters and field |
| ShowPlayerTrainerCard | unread | no CFRU annotation |
| ShowPokemonStorageSystemPC | unread | no CFRU annotation |
| ShowPokemonSummaryScreen | unread | no CFRU annotation |
| ShowSandDisguiseFieldEffect | engine | battle, monsters and field |
| ShowStartMenu | na | vanilla workarounds and removals |
| ShowTreeDisguiseFieldEffect | engine | battle, monsters and field |
| ShowWarpArrowSprite | engine | battle, monsters and field |
| Snow_Finish | engine | battle, monsters and field |
| SortAndCompactBagPocket | engine | bag, marts, TMs and dex |
| SortPocketAndPlaceHMsFirst | engine | bag, marts, TMs and dex |
| SpeciesToCryId | unread | no CFRU annotation |
| SpeciesToPokedexNum | engine | bag, marts, TMs and dex |
| SpriteCB_AllyMon | engine | battle, monsters and field |
| SpriteCB_BounceConfirmCancelButton | engine | battle, monsters and field |
| SpriteCB_EnemyMon | engine | battle, monsters and field |
| SpriteCB_FreePlayerSpriteLoadMonSprite | engine | battle, monsters and field |
| SpriteCB_TrainerSlideIn | engine | battle, monsters and field |
| StandardWildEncounter | engine | battle, monsters and field |
| StartEscalatorWarp | carried | followers |
| StartFishing | engine | battle, monsters and field |
| StartLegendaryBattle | engine | battle, monsters and field |
| StartTrainerBattle | engine | battle, monsters and field |
| StartUseItemAnim_CantEvolve | unread | no CFRU annotation |
| StartWeather | unread | no CFRU annotation |
| StartWildBattle | engine | battle, monsters and field |
| StoreSelectedPokemonInDaycare | gap | level cap |
| SweetScentWildEncounter | engine | battle, monsters and field |
| SwitchInClearSetData | engine | battle, monsters and field |
| TakePokemonFromDaycare | engine | battle, monsters and field |
| TakePokemonFromRoute5Daycare | engine | battle, monsters and field |
| Task_BarnDoorWipe | engine | battle, monsters and field |
| Task_HandleChooseMonInput | engine | battle, monsters and field |
| Task_ReturnToBagFromContextMenu | engine | bag, marts, TMs and dex |
| Task_StartMenuHandleInput | engine | bag, marts, TMs and dex |
| TeachMoveRelearnerMove | engine | battle, monsters and field |
| TextPrinterWait | engine | battle, monsters and field |
| TextPrinterWaitWithDownArrow | engine | battle, monsters and field |
| TradeEvolutionScene | engine | battle, monsters and field |
| TriggerPendingDaycareEgg | unread | no CFRU annotation |
| TryAddPokeballIconToHealthbox | engine | battle, monsters and field |
| TryHandleLaunchBattleTableAnimation | engine | battle, monsters and field |
| TryRegenerateRenewableHiddenItems | unread | no CFRU annotation |
| TryRunFromBattle | engine | battle, monsters and field |
| TryRunOnFrameMapScript | engine | battle, monsters and field |
| TrySetCantSelectMoveBattleScript | engine | bag, marts, TMs and dex |
| TryShinyAnimation | engine | battle, monsters and field |
| TryStandardWildEncounter | engine | battle, monsters and field |
| TryStartQuestLogPlayback | na | vanilla workarounds and removals |
| TryWriteSpecialSaveSector | carried | saves |
| TypeCalc | unread | no CFRU annotation |
| UpdateDisguiseFieldEffect | unread | no CFRU annotation |
| UpdateEscapeWarp | unread | no CFRU annotation |
| UpdateHotSpringsWaterFieldEffect | unread | no CFRU annotation |
| UpdateLocationHistoryForRoamer | engine | battle, monsters and field |
| UpdateNickInHealthbox | engine | battle, monsters and field |
| UpdateOamPriorityInAllHealthboxes | engine | battle, monsters and field |
| UpdatePartyOwnerOnSwitch_NonMulti | engine | battle, monsters and field |
| UpdatePickStateFromSpecialVar8005 | engine | battle, monsters and field |
| UpdateRepelCounter | engine | battle, monsters and field |
| UpdateRoamerHPStatus | engine | battle, monsters and field |
| UpdateRunSlowAnim | unread | no CFRU annotation |
| UpdateShortGrassFieldEffect | unread | no CFRU annotation |
| UpdateSpritePaletteWithWeather | engine | battle, monsters and field |
| UpdateTallGrassFieldEffect | na | vanilla workarounds and removals |
| UproarWakeUpCheck | gap | tiers and Camomons |
| UseFameChecker | engine | battle, monsters and field |
| UseRegisteredKeyItemOnField | engine | bag, marts, TMs and dex |
| WaitFanfare | unread | no CFRU annotation |
| WaitFieldEffectSpriteAnim | unread | no CFRU annotation |
| WarpFadeOutScreen | engine | battle, monsters and field |
| Weather_UpdateBlend | engine | battle, monsters and field |
| ZeroBoxMonAt | engine | battle, monsters and field |
| dive_warp | unread | no CFRU annotation |
| rfu_LMAN_manager_entity | unread | no CFRU annotation |
