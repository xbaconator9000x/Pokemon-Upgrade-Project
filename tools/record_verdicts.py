"""Write decoded verdicts into the review registers. One table for every hack: (hacks, routines, verdict, area, what the code does).
Read from the disassembly (tools/brief.py for hooks, tools/inplace.py for edits); see docs/review-decoded.md."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALL = ("jj_v12", "jj_qol", "rocket", "odyssey", "unbound")
DYNPAL = ("the public dynamic overworld palettes patch (0x81D398 in J&J, 0xF00000 in Rocket and Odyssey, 0x9A28D4 in Unbound): every "
          "object and field effect asks one allocator for a palette slot by tag; the expansion allocates object palettes the same way")
V = [
    (ALL, "CreateFameCheckerObject CreateVirtualObject PatchObjectPalette PatchObjectPaletteRange FreeAndReserveObjectSpritePalettes "
          "UpdatePickStateFromSpecialVar8005 UseFameChecker FldEff_FlyOut FldEff_NpcFlyOut FldEff_Shadow FldEff_SurfBlob SetSpriteInvisible "
          "SetUpReflection ShowMountainDisguiseFieldEffect ShowSandDisguiseFieldEffect ShowTreeDisguiseFieldEffect ShowWarpArrowSprite FadeScreen "
          "LoadCustomWeatherSpritePalette SetCurrentAndNextWeather UpdateSpritePaletteWithWeather Weather_UpdateBlend ItemUseOnFieldCB_Itemfinder "
          "CopyToSprites CreateInvisibleSprite DestroySprite IndexOfSpritePaletteTag LoadSpritePalette DoSSAnneDepartureCutscene FldEff_QuestionMarkIcon "
          "LoadPlayerObjectReflectionPalette LoadSpecialObjectReflectionPalette ObjectEventSetGraphicsId StartWeather", "engine", "dynamic palettes", DYNPAL),
    (("unbound",), "DoShadowFieldEffect FldEff_FeetInFlowingWater FldEff_SandPile FldEff_Splash GroundEffect_DeepSandTracks GroundEffect_SandTracks "
          "InitJumpSpecial MoveObjectEventToMapCoords UpdateDisguiseFieldEffect UpdateHotSpringsWaterFieldEffect UpdateShortGrassFieldEffect "
          "WaitFieldEffectSpriteAnim FldEff_FlyIn", "carried", "paged sprites", "reads the object's 16 bit graphics id (a call to 0x801D760 in place of the byte at +5); the port's object ids are 16 bit"),
    (ALL, "BattleSetup_GetBattleTowerBattleTransition", "engine", "trainer struct", "reads the trainer class as a byte instead of a half word, for the tower's trainers; the expansion's struct is its own"),
    (ALL, "StartTrainerBattle", "engine", "battle", "removes a battle type bit FireRed sets for the first battle's tutorial rules; the expansion does not set it for these trainers"),
    (ALL, "UpdateRepelCounter FieldUseFunc_Repel", "engine", "repel", "the shared Repel patch: the last repel used is kept in the counter's high byte and a script offers another one; the expansion does this (VAR_LAST_REPEL_LURE_USED)"),
    (ALL, "RunHelpSystemCallback RunSaveFailedScreen", "na", "help system", "the L/R help screen is switched off; the port has its own handling of the help system"),
    (ALL, "ItemUseCB_EvolutionStone TradeEvolutionScene GetEvolutionTargetSpecies StartUseItemAnim_CantEvolve CB2_GiveHoldItem", "engine", "evolution",
     "removes FireRed's rule that Pokemon past 151 cannot evolve before the National Dex; the expansion has no such rule"),
    (("jj_v12", "jj_qol"), "BufferMoveToLearnIntoBattleTextBuff2", "engine", "battle", "Protect's success chance is 0xFFFF >> uses instead of a four entry table, so it keeps halving; the expansion scales it by uses too"),
    (("jj_v12", "jj_qol"), "MovePlayerNotOnBike", "carried", "field rules", "the running shoes flag check is replaced by TRUE and no script ever sets the flag: export_field_rules lets the player run from the start"),
    (("jj_v12", "jj_qol", "odyssey"), "NewGameInitData", "carried", "saves", "clears the hack's own flag and variable area on a new game; the port's storage for them is cleared with the rest"),
    (("jj_v12",), "CEReaderTool_LoadTrainerTower GetFlagAddr HandleSavingData Save_ResetSaveCounters", "carried", "saves",
     "flags 0x900 to 0x18FF live at 0x0203C000 and are saved in sectors 30 and 31, in place of Trainer Tower data; the port stores them in SaveBlock3 and the save converter reads the two sectors"),
    (("jj_v12", "jj_qol"), "FldEff_PokecenterHeal", "engine", "field", "counts the party with CalculatePlayerPartyCount's box-safe version; same result"),
    (ALL, "TryStartQuestLogPlayback", "na", "quest log", "quest log playback is switched off"),
    (("jj_qol",), "HandleSavingData Save_ResetSaveCounters LinkFullSave_Init LoadGameSave WriteSaveBlock2 UseRegisteredKeyItemOnField", "carried", "bag and saves",
     "item pack: every save and load goes through a wrapper (0x292B00 to 0x292B20) that moves the 250 slot Items pocket between 0x0203C800 and the save; the port keeps one bag in SaveBlock1 (export_bag_capacity)"),
    (("jj_qol",), "BattleStringExpandPlaceholders AbilityBattleEffects ItemBattleEffects IsRunningFromBattleImpossible UproarWakeUpCheck AddTextPrinterParameterized3 "
          "AddTextPrinterParameterized4 CalculateBaseDamage GetMoveTarget SetWildMonHeldItem", "engine", "battle mode",
     "gated on 0x8FD1000 (SaveBlock1+0x11FA == 0x4A31), which the patcher's feature list puts in the base layer: the Modern battle mode. Modern in the port is the expansion's current rules, Classic its Gen III set"),
    (("jj_qol",), "SetMoveEffect", "engine", "battle mode and hard mode", "two Modern gates and one Hard gate (0xF33AEC: prize money from the Hard table's last level); the expansion works prize money out from the party it built"),
    (("jj_qol",), "BattleAI_HandleItemUseBeforeAISetup BattleAI_SetupAIData BattleSetup_GetTerrainId", "carried", "hard mode",
     "gated on SaveBlock1+0xF7E bit 0, the Hard flag: AI flags, battle items and the transition's level sum come from the Hard trainer tables; export_hard.apply_from_rom writes both tables as Difficulty: Hard and Hard Classic"),
    (("jj_qol",), "ItemId_GetPrice", "carried", "battle mode", "TM01 to TM50 cost what the table at 0xCB0900 says in Modern: export_modern_tm_prices"),
    (("jj_qol",), "CB2_InitMainMenu Field_AskSaveTheGame", "gap", "mode tag", "prints the mode (Hard or Normal) on Continue and in the save window; cosmetic, not carried"),
    (("jj_qol",), "CB2_ShowPartyMenuForItemUse ItemUseCB_TMHM ExecuteTableBasedItemEffect PokemonItemUseNoEffect GoToBagMenu ItemUseOutOfBattle_EscapeRope", "engine", "items",
     "TMs are not used up in Modern (0x2927F0 in place of RemoveBagItem), Rare Candy past the vanilla item range, and the item pack's Mints, Bottle Caps and EV berries; the expansion has all of these items"),
    (("jj_qol",), "MonGainEVs", "engine", "items", "Power items add EVs and a stat stops at 252; the expansion's rules"),
    (("jj_qol",), "IsPageFlipInput", "engine", "summary screen", "nature colours on the stats page; the expansion's P_SUMMARY_SCREEN_NATURE_COLORS"),
    (("jj_qol",), "Task_BarnDoorWipe DoPokemonLeagueLightingEffect AnimTask_DragonDanceWaver EReaderHandleTransfer RecvPacket_GameState", "na", "relocated data",
     "only a pointer or padding differs; no instruction changes"),
    (("jj_v12", "jj_qol", "rocket", "odyssey"), "CB2_InitTitleScreen", "carried", "title screen", "title artwork pointers, sizes and the song; resolve writes the hack's title screen files"),
    # Rocket
    (("rocket",), "GetWhoStrikesFirst RunBattleScriptCommands AI_CalcDmg SetMoveEffect UproarWakeUpCheck AbilityBattleEffects CheckMoveLimitations DoBattlerEndTurnEffects "
          "IsMonDisobedient TrySetCantSelectMoveBattleScript CalculateBaseDamage BattleStringExpandPlaceholders", "engine", "battle rules",
     "the public Gen 4 to 6 battle upgrade of the time: abilities 78 to 146 (Technician, Sand Rush, Prankster, Protean, Dry Skin, Rough Skin...), Choice items, Eviolite, "
     "Assault Vest, Life Orb, Sturdy, the physical/special byte, Freeze-Dry. The expansion has every one of them"),
    (("rocket",), "TryRunFromBattle", "carried", "field rules", "with 105 in VAR_0x8006 running always fails: export_field_rules (six scripts use it)"),
    (("rocket", "unbound"), "CreateBoxMon", "carried", "field rules", "with 255 in VAR_0x8002 the next Pokemon made is shiny and the variable is cleared: export_field_rules. Unbound's other hook is CFRU's own CreateBoxMon"),
    (("rocket",), "Overworld_SetWarpDestinationFromWarp", "carried", "map music", "GetLocationMusic looks the map up in a table at 0x81B000 (map, song, variable, value) before using the header's song: export_map_music"),
    (("rocket",), "ScrCmd_givemon", "na", "scripts", "level 255 in givemon means the level is in a variable; no script in the game uses it"),
    (("rocket",), "BattleSetup_GetTerrainId", "engine", "transition", "a wider class range for the transition; the expansion picks from its own table"),
    (("rocket", "odyssey"), "CopyTrainerId", "na", "trainer card", "text positions on the trainer card; the expansion lays out its own card"),
    (("rocket", "odyssey", "unbound"), "DexScreen_RegisterMonToPokedex", "engine", "dex", "a caught Pokemon is registered whatever its number; the expansion's rule"),
    (("rocket",), "Field_AskSaveTheGame", "na", "saves", "skips a link check"),
    # Odyssey
    (("odyssey",), "MovePlayerNotOnBike", "carried", "field rules", "B runs from the start and the shoes flag makes running automatic: export_field_rules"),
    (("odyssey",), "PlayerIsMovingOnRockStairs MovePlayerOnBike PlayerRun PlayerWalkNormal PlayerRideWaterCurrent", "carried", "tile behaviours", "sideways stairs, tiles 0xB0 to 0xB5: export_behaviors"),
    (("odyssey",), "MetatileBehavior_IsJumpEast MetatileBehavior_IsJumpWest MetatileBehavior_IsJumpNorth MetatileBehavior_IsJumpSouth GetLedgeJumpDirection", "carried", "tile behaviours",
     "ledges that can be jumped both ways (0x7D, 0x7E) and, by height, from every side (0x7F, not used on a map): export_behaviors"),
    (("odyssey",), "MetatileBehavior_IsPuddle", "engine", "tile behaviours", "the same answer without a stack frame"),
    (("odyssey",), "IsNationalPokedexEnabled", "carried", "field rules", "always TRUE: export_field_rules"),
    (("odyssey",), "SetBattleMonMoveSlot", "carried", "scripted moveset", "while flag 0x2B4 is set a new Pokemon gets the four moves in VAR_0x8000 on: export_scripted_moveset (55 scripts use it)"),
    (("odyssey", "unbound"), "ScrCmd_closemessage", "carried", "field rules", "the wait after a message ends on any key and leaves the key in VAR_0x8000: export_field_rules"),
    (("odyssey",), "ClearBattleMonForms", "carried", "battle music", "battle song by class, map set or the variable 0x400F; read by export_battle_music where the table form matches"),
    (("odyssey",), "AddBagItem ApplyNewEncryptionKeyToBagItems BagPocketGetFirstEmptySlot CheckBagHasItem CheckBagHasSpace ClearBag HasAtLeastOneBerry IsPocketNotEmpty RemoveBagItem "
          "SetBagPocketsPointers CB2_BagMenuFromBattle ItemMenu_SetExitCallback PocketCalculateInitialCursorPosAndItemsAbove Pocket_CalculateNItemsAndMaxShowed UseRegisteredKeyItemOnField "
          "InitBerryPouch InitTMCase Pokedude_InitTMCase ResetTMCaseCursorPos SanitizeItemId ScrCmd_bufferitemnameplural IsPokemonJumpSpeciesInParty Save_ResetSaveCounters", "carried", "bag",
     "the expanded bag: 16 bit slot counts, 400 Items slots at 0x0203C1C8 on and their own save area; the port sizes its pockets from it as far as SaveBlock1 allows (84 Items)"),
    (("odyssey",), "RecordAbilityBattle GetWhoStrikesFirst PlayerHandleGetRawMonData CompleteOnInactiveTextPrinter SetControllerToPlayer AI_CalcDmg BufferMoveToLearnIntoBattleTextBuff2 SetMoveEffect "
          "TypeCalc UproarWakeUpCheck AbilityBattleEffects CheckMoveLimitations DoBattlerEndTurnEffects ItemBattleEffects TrySetCantSelectMoveBattleScript CalculateBaseDamage "
          "CalculateMonStats FaintClearSetData BattleIntroSlideEnd MoveBattleBar LoadBallGfx PokemonUseItemEffects MonGainEVs", "engine", "battle rules",
     "later generation battle rules, move info in the move menu, 16 bit move and ability ids, faster HP bar and intro slides; the expansion has its own version of each"),
    (("odyssey",), "IsMonDisobedient", "gap", "own abilities", "abilities Odyssey made up (ids past the vanilla 77 that no later game has, 0xA9 redirects the damage of a move into a stat); listed by the ability export, their effects are not carried"),
    (("odyssey",), "TryRunFromBattle", "gap", "own rules", "running fails while the byte at 0x02026538 is set by a story battle; the byte's writers are the hack's own natives, not carried"),
    (("odyssey",), "GetNature", "gap", "mints", "a nature chosen with a mint is kept in a ribbon field (data 48) and wins over the personality; new mints work in the port, a converted save shows the birth nature"),
    (("odyssey",), "CreateBoxMon", "carried", "shiny odds", "shiny below 254 in 65536 instead of 8: export_shiny_odds"),
    (("odyssey",), "DrawSpindaSpots GetBoxMonData3 NationalPokedexNumToSpecies SpeciesToCryId SpeciesToPokedexNum GetMonIconTiles SetMultiuseSpriteTemplateToTrainerBack ShouldIgnoreDeoxysForm "
          "LoadSpecialPokePic DexScreen_DrawMonAreaPage DexScreen_GetSetPokedexFlag DexScreen_PrintMonHeight DexScreen_PrintMonWeight CreateTrainerSprite GetMonAilment", "engine", "species data",
     "Deoxys, Unown and Spinda special cases removed, longer dex and cry tables; the data itself is exported"),
    (("odyssey",), "IdentifyFlash MoveSaveBlocks_ResetHeap SetSaveBlocksPointers RestoreSerialTimer3IntrHandlers IsMysteryGiftEnabled CB2_InitMainMenu CB2_ReturnToTradeMenuFromSummary "
          "IsUpdateLinkStateCBActive CB1_Overworld CB2_ReturnToFieldWithOpenMenu AtkCanceller_UnableToUseMove InitPartyMenu Snow_Finish CB2_ShowDiploma Field_AskSaveTheGame", "na", "system",
     "save block relocation switched off, any flash chip accepted, link and mystery gift paths cut, padding; the port has its own system code"),
    (("odyssey",), "FldEff_FieldMoveShowMonInit", "engine", "field moves", "field moves skip the party picture; the expansion shows it"),
    (("odyssey",), "Task_HandleChooseMonInput SpriteCB_BounceConfirmCancelButton CB2_ShowPartyMenuForItemUse ItemUseCB_TMHM IsPageFlipInput ShowStartMenu BattleSetup_GetTerrainId", "engine", "menus",
     "party menu layout and quick item swap, reusable TMs, nature colours on the summary, SELECT in the start menu; the expansion's own menus"),
    # Unbound, code CFRU does not annotate
    (("unbound",), "PlayerIsMovingOnRockStairs PlayerRideWaterCurrent PlayerRun PlayerWalkNormal", "carried", "tile behaviours", "sideways stairs, tiles 0xB0 to 0xB5, the same code as Odyssey: export_behaviors"),
    (("unbound",), "MetatileBehavior_IsAshGrass", "carried", "tile behaviours", "0x24 is ash grass again; the same id in the expansion"),
    (("unbound",), "GetTextSpeedSetting", "carried", "field rules", "text always prints at one frame a letter: export_field_rules"),
    (("unbound",), "GetIconSpecies MailSpeciesToIconSpecies CreateBoxMonIconAtPos CreateMonIcon CreateMonSprite_PicBox CreateMovingMonIcon CreatePartyMonsSprites MultiMove_TryMoveGroup LoadSpecialPokePic "
          "LoadSpecialPokePic_DontHandleDeoxys GetMonIconTiles GetValidMonIconPalIndex GetValidMonIconPalettePtr SafeFreeMonIconPalette SafeLoadMonIconPalette GetMonFrontSpritePal "
          "GetMonSpritePalFromSpeciesAndPersonality GetMonSpritePalStructFromOtIdPersonality DecompressPicFromTable GetSpeciesName SpeciesToCryId NationalPokedexNumToSpecies TriggerPendingDaycareEgg "
          "DexScreen_LoadResources DexScreen_PrintMonFlavorText DexScreen_DestroyAreaScreenResources DexScreen_DrawMonFootprint HasAllMons HasAllKantoMons GetKantoPokedexCount", "carried", "species data",
     "Dynamic Pokemon Expansion (public, by the same author): gender and form icons, longer name, dex, cry and palette tables, breeding tables. The tables are exported into the expansion's species data; form logic is the expansion's"),
    (("unbound",), "GetMonAbility", "engine", "species data", "a hidden ability slot in the species data; the expansion has one"),
    (("unbound",), "AI_CalcDmg AbilityBattleEffects AnimTask_GetBattleTerrain AtkCanceller_UnableToUseMove BattleAI_SetupAIData BufferMoveToLearnIntoBattleTextBuff2 CalculateBaseDamage DoFieldEndTurnEffects "
          "DynamicPlaceholderTextUtil_ExpandPlaceholders GetBattleTerrainGfxPtrs ItemBattleEffects LoadChosenBattleElement PokemonItemUseNoEffect RecordItemEffectBattle RemoveBattleMonPPBonus SetWildMonHeldItem "
          "TypeCalc ItemUseCB_Medicine ItemUseCB_TryRestorePP StartUseItemAnim_CantEvolve CreateScriptedWildMon", "engine", "battle rules",
     "remains of the older battle upgrade under CFRU (Klutz, Embargo, Magnet Rise, Dry Skin, Life Orb, field terrains) plus party screen item effects; the expansion implements them"),
    (("unbound",), "PlaySE PlaySE12WithPanning PlaySE1WithPanning PlaySE2WithPanning SetPokemonCryLength BGMusicStopped IsFanfareTaskInactive PlayFanfareByFanfareNum WaitFanfare", "gap", "options",
     "an Unbound option mutes sound effects (flag 0x904) and music (0x1703); without the option screen the flags stay clear and sound is normal"),
    (("unbound",), "CB2_OptionsMenuFromStartMenu", "gap", "options", "Unbound's own option screen (difficulty, randomiser, music, battle and field toggles in 25 flags and variables); the port has the expansion's options"),
    (("unbound",), "Overworld_MusicCanOverrideMapMusic Overworld_SetWarpDestinationFromWarp", "gap", "story music", "map music and arrival rules by map number and story variable 0x500C written as code, not a table"),
    (("unbound",), "UpdateEscapeWarp SetLastHealLocationWarp CB2_OpenFlyMap GetSpeciesPokedexAreaMarkers GetUnlockedSeviiAreas", "gap", "Borrius rules",
     "escape, respawn and fly rules for Borrius maps written as map number tests; respawn from variables 0x405A to 0x405C is the same scheme as Ash Gray's"),
    (("unbound",), "SetAllRenewableItemFlags TryRegenerateRenewableHiddenItems", "gap", "hidden items", "hidden items regrow from Unbound's own list at 0x9FB4878, 1500 steps apart, one Random roll a map; the expansion's list covers Kanto"),
    (("unbound",), "PlayerHasGrassPokemonInParty", "gap", "specials", "the special now asks whether the party has the type held in a variable"),
    (("unbound",), "IsTrainerReadyForRematch", "gap", "rematches", "Unbound's own rematch list and rules"),
    (("unbound",), "ItemPc_SetInitializedFlag ShowPlayerTrainerCard CB2_InitTitleScreen CB2_InitCopyrightScreenAfterTitleScreen ListMenu_ProcessInput", "gap", "own screens",
     "Unbound's item PC, trainer card, title and list screens; the port uses the expansion's, with the hack's title art where it is in FireRed's format"),
    (("unbound",), "AnimateElevator GetElevatorFloor AnimatePcTurnOn AnimatePcTurnOff ExitSafariMode SetUpFieldTasks UpdateRunSlowAnim CheckForObjectEventCollision MoveNextDirectionInSequence ResumePausedWeather "
          "LoadDroughtWeatherPalettes PlayerShakeHeadOrWalkInPlace FldEff_TallGrass FldEff_FieldMoveShowMonInit dive_warp GetColorFromTextColorTable", "engine", "field",
     "small field changes: elevator tiles, PC screen tiles, running on more surfaces, a dex text colour by gender; the expansion's behaviour stands"),
    (("unbound",), "BuildOamBuffer ScanlineEffect_InitHBlankDmaTransfer Overworld_GetMapHeaderByGroupAndId GetPokedexCount BagGetQuantityByItemId GetBagItemQuantity BerryPouch_CursorResetToTop "
          "BerryPouch_StartFadeToExitCallback AddItemIconObjectWithCustomObjectTemplate ItemId_GetPrice ShowPokemonStorageSystemPC ShowPokemonSummaryScreen", "engine", "engine internals",
     "faster sprite sorting, relocated tables, 16 bit bag counts, prices past 65535; no rule changes"),
    (("unbound",), "RestoreSerialTimer3IntrHandlers RfuMain1 SetSerialCallback rfu_LMAN_manager_entity LinkTradeDrawWindow GetGameProgressForLinkTrade GetInGameTradeSpeciesInfo CB2_ShowDiploma Overworld_DoScrollSceneForCredits",
     "na", "link, credits and trades", "wireless code removed, in-game trades read from Unbound's list (exported with the trades), credits scenes"),
    (("unbound",), "BattleTower_SoftReset", "engine", "battle tower", "a write is skipped so leaving the tower does not reset; the facility helpers use the expansion's frontier"),
]


def main() -> None:
    regs = {h: json.loads((ROOT / f"upc/reviews/{h}.json").read_text()) for h in ALL}
    n = 0
    for hacks, names, verdict, area, note in V:
        for h in hacks:
            for k in names.split():
                if k in regs[h]:
                    regs[h][k].update(verdict=verdict, area=area, note=note, basis="decoded: " + note)
                    n += 1
    for h, r in regs.items():
        (ROOT / f"upc/reviews/{h}.json").write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
        left = [k for k, v in r.items() if not (v.get("basis") or "").startswith("decoded") and not v.get("cfru")]
        cf = sum(1 for v in r.values() if v.get("cfru") and not (v.get("basis") or "").startswith("decoded"))
        print(h, len(r), "still to decode:", left if h != "x" else "", "| at published CFRU patch points:", cf)
    print(n, "verdicts")


if __name__ == "__main__":
    main()
