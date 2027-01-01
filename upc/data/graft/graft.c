// How the play rules hang in a finished game: each routine here stands in front of one of the game's own, and ORIG(x) goes on to that one.
// Pre_x runs before x and may change its arguments. upc/graft.py finds the game's routines and puts these in front of them.
// The rules are Pokemon Heart and Soul's, after TheXaman's (see THIRD_PARTY.md).
#include "global.h"
#include "upc_play_rules.h"
#include "battle.h"
#include "battle_main.h"
#include "battle_setup.h"
#include "bg.h"
#include "data.h"
#include "event_data.h"
#include "field_poison.h"
#include "field_player_avatar.h"
#include "field_move.h"
#include "daycare.h"
#include "constants/daycare.h"
#include "field_weather.h"
#include "fldeff.h"
#include "fldeff_misc.h"
#include "item.h"
#include "item_menu.h"
#include "battle_ai_main.h"
void RemoveContextWindow(void);
#include "item_use.h"
#include "load_save.h"
#include "main.h"
#include "malloc.h"
#include "option_menu.h"
#include "overworld.h"
#include "palette.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "random.h"
#include "save.h"
#include "script.h"
#include "script_pokemon_util.h"
#include "sound.h"
#include "string_util.h"
#include "task.h"
#include "wild_encounter.h"
#include "constants/item_effects.h"
#include "constants/songs.h"
#include "script_menu.h"
#include "constants/field_poison.h"
#include "text.h"

#define RULES (&gSaveBlock3Ptr->challengeSettings)
#define ORIG(x) Orig_##x

#if UPC_VERSION < 116
struct Pokemon *const gUpcParties[] = {gPlayerParty, gEnemyParty, NULL};
#endif

// ---- keeping the rules: in a sector of the save, behind the last byte that a block or a checksum covers (UPC_KEPT_IN: its id, UPC_KEPT_AT: where) ------
#define SECTOR_ID 0xFF4         // u16 id, u16 checksum, u32 signature, u32 counter
#define MARK 0x43505552         // "RUPC"
struct Kept { u32 mark; struct ChallengeSettings rules; u32 balance; };   // all of it adds up to 0, so a checksum that covers it (some games' do) is still right
STATIC_ASSERT(sizeof(struct Kept) == UPC_KEPT_SIZE, RulesFitInASector);

static struct Kept *KeptIn(u8 *sector) { return (struct Kept *)(sector + UPC_KEPT_AT); }

void ORIG(ReadFlash)(u16 sector, u32 offset, u8 *dest, u32 size);
void Hook_ReadFlash(u16 sector, u32 offset, u8 *dest, u32 size)
{
    ORIG(ReadFlash)(sector, offset, dest, size);
    if (sector < 28 && offset == 0 && size == 0x1000 && *(u16 *)(dest + SECTOR_ID) == UPC_KEPT_IN && *(u32 *)(dest + SECTOR_ID + 4) == 0x8012025)
    {
        if (KeptIn(dest)->mark == MARK)
            *RULES = KeptIn(dest)->rules;
        else
            memset(RULES, 0, sizeof(*RULES));
    }
}

u32 ORIG(ProgramFlashSectorAndVerify)(u16 sector, u8 *src);
u32 Hook_ProgramFlashSectorAndVerify(u16 sector, u8 *src)
{
    if (sector < 28 && *(u16 *)(src + SECTOR_ID) == UPC_KEPT_IN && src >= (u8 *)0x2000000 && src < (u8 *)0x2040000)
    {
        struct Kept *k = KeptIn(src);
        u32 i, other = 0;

        for (i = 0; i < sizeof(*k); i++)
            other |= ((u8 *)k)[i];
        if (other == 0 || k->mark == MARK)      // never over something the game keeps there itself
        {
            k->mark = MARK;
            k->rules = *RULES;
            k->balance = 0;
            for (i = 0, other = 0; i < sizeof(*k) / 4; i++)
                other += ((u32 *)k)[i];
            k->balance = -other;
        }
    }
    return ORIG(ProgramFlashSectorAndVerify)(sector, src);
}

// ---- the screen ----------------------------------------------------------------------------------------------------------------------------------
#define sAsked (*(u8 *)(UPC_RAM + 0x7F0))
#define sFromField (gMain.savedCallback == CB2_ReturnToFieldWithOpenMenu || gMain.savedCallback == sBackTo)
#define sBackTo (*(MainCallback *)(UPC_RAM + 0x7F4))

void ORIG(CB2_NewGame)(void);
void Hook_CB2_NewGame(void)         // comes twice: the first time the rules are asked
{
    if (!sAsked)
    {
        sAsked = TRUE;
        CB2_UpcPlayRulesNewGame();
        return;
    }
    sAsked = FALSE;
    ORIG(CB2_NewGame)();
    UpcPlayRules_Store();
}

static void CB2_OptionsLeft(void)
{
    gMain.savedCallback = sBackTo;
    UpcPlayRules_LeaveOptions();
}

static void Task_SelectInOptions(u8 taskId)
{
    if (JOY_NEW(SELECT_BUTTON) && !gPaletteFade.active)
    {
        gMain.newKeys = B_BUTTON;           // closes the options the way the player would; what comes back opens the rules
        gMain.newAndRepeatedKeys = B_BUTTON;
        sBackTo = gMain.savedCallback;
        UpcPlayRules_AllowInOptions();
        UpcPlayRules_OpenFromGraft();
        gMain.savedCallback = CB2_OptionsLeft;
        DestroyTask(taskId);
    }
}


void ORIG(CB2_InitOptionMenu)(void);
void Hook_CB2_InitOptionMenu(void)
{
    ORIG(CB2_InitOptionMenu)();
    if (gMain.callback2 != Hook_CB2_InitOptionMenu && gMain.inBattle == FALSE && sFromField && !FuncIsActiveTask(Task_SelectInOptions))
        CreateTask(Task_SelectInOptions, 0);
}


// ---- who one meets and gets ------------------------------------------------------------------------------------------------------------------------
static void MaybeShiny(struct Pokemon *mon)
{
#if UPC_VERSION >= 108          // before that a Pokemon is shiny by its personality alone
    static const u16 sOdds[] = {0, 8, 16, 32, 64, 128};
    u32 yes = TRUE;
    if (RULES->tx_Features_ShinyChance != 0 && RULES->tx_Features_ShinyChance < ARRAY_COUNT(sOdds) && (Random32() & 0xFFFF) < sOdds[RULES->tx_Features_ShinyChance])
        SetMonData(mon, MON_DATA_IS_SHINY, &yes);
#endif
}

void ORIG(CreateWildMon)(u16 species, u8 level);
void Hook_CreateWildMon(u16 species, u8 level)
{
    // the species stands for its place in the area's list
    ORIG(CreateWildMon)(RandomizeWildEncounter(species, 0, species), level);
    MaybeShiny(&gEnemyParty[0]);
    RandomizerFreeTables();
}

#if UPC_VERSION < 115
// Where the compiler made CreateWildMon part of all who call it (upc/graft.py tells), this is what is left of it. Fixed encounters come through here too
static bool8 sFixedEncounter;
void ORIG(CreateMonWithNature)(struct Pokemon *mon, u16 species, u8 level, u8 fixedIV, u8 nature);
void Hook_CreateMonWithNature(struct Pokemon *mon, u16 species, u8 level, u8 fixedIV, u8 nature)
{
    bool32 wild = mon == &gEnemyParty[0] && !sFixedEncounter && !gMain.inBattle;

    ORIG(CreateMonWithNature)(mon, wild ? RandomizeWildEncounter(species, 0, species) : species, level, fixedIV, nature);
    if (wild)
        MaybeShiny(mon);
    RandomizerFreeTables();
}
#define FIXED(x) (sFixedEncounter = (x))
#else
#define FIXED(x)
#endif

// The starter screen names, draws and cries its three from a table in the ROM: while it is open, each of them stands for whoever it will be
static bool8 sStarterScreen;
static void StarterShown(u32 *species)
{
    if (sStarterScreen)
    {
        *species = RandomizeStarterAndGiftMon(*species);
        RandomizerFreeTables();
    }
}
void Pre_CB2_ChooseStarter(u32 *r) { sStarterScreen = TRUE; }
void Pre_GetSpeciesName(u32 *r) { StarterShown(r); }
void Pre_CopyMonCategoryText(u32 *r) { StarterShown(r); }
void Pre_PlayCry_Normal(u32 *r) { StarterShown(r); }
void Pre_CreateMonPicSprite_Affine(u32 *r) { StarterShown(r); }

void Pre_ScriptGiveMon(u32 *r)
{
    sStarterScreen = FALSE;
    r[0] = RandomizeStarterAndGiftMon(r[0]);
    RandomizerFreeTables();
}

void ORIG(CreateScriptedWildMon)(u16 species, u8 level, u16 item);
void Hook_CreateScriptedWildMon(u16 species, u8 level, u16 item)
{
    FIXED(TRUE);
    ORIG(CreateScriptedWildMon)(RandomizeFixedEncounterMon(species), level, item);
    FIXED(FALSE);
    MaybeShiny(&gEnemyParty[0]);
    RandomizerFreeTables();
}

#if UPC_VERSION >= 108
// Puts somebody in the party by itself, so the party's rules come after it. 1.8 has it as givemon, always for the player
#if UPC_VERSION >= 109
#define FOR_PLAYER(ctx) ((ctx)->scriptPtr[0] == B_SIDE_PLAYER)
#else
#define FOR_PLAYER(ctx) TRUE
#endif
// It reads: side and slot (from 1.9 on), species, level, flags and what they ask for. It gets a copy with the species it will be
#define WHO (UPC_VERSION >= 109 ? 2 : 0)
void ORIG(ScrCmd_createmon)(struct ScriptContext *ctx);
void Hook_ScrCmd_createmon(struct ScriptContext *ctx)
{
    static EWRAM_DATA u8 sCopy[100];
    u32 before = CalculatePlayerPartyCount(), player = FOR_PLAYER(ctx);
    struct Pokemon *mon = &gPlayerParty[before];
    const u8 *script = ctx->scriptPtr;
    u32 species = VarGet(script[WHO] | script[WHO + 1] << 8);

    species = player ? RandomizeStarterAndGiftMon(species) : RandomizeFixedEncounterMon(species);
    RandomizerFreeTables();
    memcpy(sCopy, script, sizeof(sCopy));
    sCopy[WHO] = species;
    sCopy[WHO + 1] = species >> 8;
    ctx->scriptPtr = sCopy;
    ORIG(ScrCmd_createmon)(ctx);
    if (ctx->scriptPtr >= sCopy && ctx->scriptPtr <= sCopy + sizeof(sCopy))
        ctx->scriptPtr = script + (ctx->scriptPtr - sCopy);
    if (!player || before >= PARTY_SIZE || CalculatePlayerPartyCount() != before + 1)
        return;
    if (UpcRules_SetPlayerIVs(&mon->box))
        CalculateMonStats(mon);
    if (before != 0 && !GetMonData(mon, MON_DATA_IS_EGG) && (before >= GetMaxPartySize() || !DoesSpeciesPassOneTypeChallenge(GetMonData(mon, MON_DATA_SPECIES))))
    {
        gSpecialVar_Result = CopyMonToPC(mon);
        ZeroMonData(mon);
        CalculatePlayerPartyCount();
    }
}
#endif

#if UPC_VERSION >= 117       // neither tells how many it made nor is told whether it is the first
void ORIG(CreateNPCTrainerPartyFromTrainer)(struct Pokemon *party, const struct Trainer *trainer);
void Hook_CreateNPCTrainerPartyFromTrainer(struct Pokemon *party, const struct Trainer *trainer)
{
    u32 flags = gBattleTypeFlags;
    bool32 first = party == gEnemyParty;
#else
u8 ORIG(CreateNPCTrainerPartyFromTrainer)(struct Pokemon *party, const struct Trainer *trainer, bool32 first, u32 flags);
u8 Hook_CreateNPCTrainerPartyFromTrainer(struct Pokemon *party, const struct Trainer *trainer, bool32 first, u32 flags)
{
#endif
#if UPC_VERSION >= 111
    u32 i, n = trainer->poolSize ? trainer->poolSize : trainer->partySize;
#else
    u32 i, n = trainer->partySize;
#endif
    u8 r;
    struct { struct Trainer t; struct TrainerMon mons[]; } *own = NULL;

    if (party == gEnemyParty && n != 0 && n < 64 && !(flags & BATTLE_TYPE_FRONTIER) && RandomizerFeatureEnabled(RANDOMIZE_TRAINER_MON)
     && (own = AllocZeroed(sizeof(struct Trainer) + n * sizeof(struct TrainerMon))) != NULL)
    {
        struct TrainerMon other;
        memcpy(&own->t, trainer, sizeof(struct Trainer));
        for (i = 0; i < n; i++)
            memcpy(&own->mons[i], UpcRules_TrainerMon(&trainer->party[i], &other, trainer, i, n), sizeof(struct TrainerMon));
        *(const struct TrainerMon **)&own->t.party = own->mons;
        trainer = &own->t;
    }
#if UPC_VERSION >= 117
    ORIG(CreateNPCTrainerPartyFromTrainer)(party, trainer);
    for (r = 0; r < PARTY_SIZE && GetMonData(&party[r], MON_DATA_SPECIES) != SPECIES_NONE; r++)
        ;
#else
    r = ORIG(CreateNPCTrainerPartyFromTrainer)(party, trainer, first, flags);
#endif
    if (own != NULL)
        Free(own);
    RandomizerFreeTables();
    if (party == gEnemyParty && !(flags & BATTLE_TYPE_FRONTIER))
    {
        UpcRules_TrainerParty(party, r <= PARTY_SIZE ? r : PARTY_SIZE);
        if (first)
            UpcRules_MirrorParty();
    }
#if UPC_VERSION < 117
    return r;
#endif
}

void ORIG(GiveBoxMonInitialMoveset)(struct BoxPokemon *boxMon);
void Hook_GiveBoxMonInitialMoveset(struct BoxPokemon *boxMon)
{
    u32 i, j;
    u16 moves[MAX_MON_MOVES], species;

    ORIG(GiveBoxMonInitialMoveset)(boxMon);
    if (!RandomizerFeatureEnabled(RANDOMIZE_LEARNSET))
        return;
    species = GetBoxMonData(boxMon, MON_DATA_SPECIES);
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        moves[i] = GetBoxMonData(boxMon, MON_DATA_MOVE1 + i);
        if (moves[i] == MOVE_NONE)
            break;
        moves[i] = RandomizeMove(moves[i], species);
        if (i == 0 && gPlayerPartyCount == 0)
            moves[i] = UpcRandomAttack(moves[i], species);
        for (j = 0; j < i && moves[j] != moves[i]; j++)
            ;
        if (j == i)
        {
            u8 pp = gMovesInfo[moves[i]].pp;
            SetBoxMonData(boxMon, MON_DATA_MOVE1 + i, &moves[i]);
            SetBoxMonData(boxMon, MON_DATA_PP1 + i, &pp);
        }
        else
        {
            moves[i] = GetBoxMonData(boxMon, MON_DATA_MOVE1 + i);
        }
    }
}

// The next move a level teaches. The place in the list is ours: the game's own has no name outside its file
#define sNextMove (*(u8 *)(UPC_RAM + 0x7F8))
#if UPC_VERSION >= 112
u16 ORIG(MonTryLearningNewMoveAtLevel)(struct Pokemon *mon, bool32 firstMove, u32 level);
u16 Hook_MonTryLearningNewMoveAtLevel(struct Pokemon *mon, bool32 firstMove, u32 level)
{
    u16 species;
    const struct LevelUpMove *learnset;

    if (!RandomizerFeatureEnabled(RANDOMIZE_LEARNSET))
        return ORIG(MonTryLearningNewMoveAtLevel)(mon, firstMove, level);
#else
u16 ORIG(MonTryLearningNewMove)(struct Pokemon *mon, bool8 firstMove);
u16 Hook_MonTryLearningNewMove(struct Pokemon *mon, bool8 firstMove)
{
    u16 species;
    u32 level = GetMonData(mon, MON_DATA_LEVEL);
    const struct LevelUpMove *learnset;

    if (!RandomizerFeatureEnabled(RANDOMIZE_LEARNSET))
        return ORIG(MonTryLearningNewMove)(mon, firstMove);
#endif
    species = GetMonData(mon, MON_DATA_SPECIES);
    learnset = GetSpeciesLevelUpLearnset(species);
    if (firstMove)
        sNextMove = 0;
    for (; learnset[sNextMove].move != LEVEL_UP_MOVE_END; sNextMove++)
    {
        if (learnset[sNextMove].level == level)
        {
            gMoveToLearn = RandomizeMove(learnset[sNextMove++].move, species);
            return GiveMoveToMon(mon, gMoveToLearn);
        }
    }
    return MOVE_NONE;
}

// ---- what they are ----------------------------------------------------------------------------------------------------------------------------------
enum Ability ORIG(GetAbilityBySpecies)(u16 species, u8 abilityNum);
enum Ability Hook_GetAbilityBySpecies(u16 species, u8 abilityNum)
{
    enum Ability a = ORIG(GetAbilityBySpecies)(species, abilityNum);
    if (RandomizerFeatureEnabled(RANDOMIZE_ABILITIES))
        a = gLastUsedAbility = RandomizeAbility(species, abilityNum, a);
    return a;
}

#if UPC_VERSION >= 113
enum Type ORIG(GetSpeciesType)(u16 species, u8 slot);
enum Type Hook_GetSpeciesType(u16 species, u8 slot)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_MON_TYPES) && species != SPECIES_NONE && species < NUM_SPECIES)
        return RandomizeMonType(species, slot);
    return ORIG(GetSpeciesType)(species, slot);
}

#endif

#if UPC_VERSION >= 113
#if UPC_VERSION == 115
#define DamageContext BattleContext
#endif
uq4_12_t ORIG(CalcTypeEffectivenessMultiplier)(struct DamageContext *ctx);
uq4_12_t Hook_CalcTypeEffectivenessMultiplier(struct DamageContext *ctx)
{
    enum Type was = ctx->moveType;
    uq4_12_t r;

    ctx->moveType = RandomizeType(was);
    r = ORIG(CalcTypeEffectivenessMultiplier)(ctx);
    ctx->moveType = was;
    return r;
}
#else
void Pre_CalcTypeEffectivenessMultiplier(u32 *r) { r[1] = RandomizeType(r[1]); }      // move, its type, attacker, defender ...
#endif

#if UPC_VERSION >= 113
u32 ORIG(GetSpeciesBaseHP)(u16 species);
u32 Hook_GetSpeciesBaseHP(u16 species)
{
    u32 v = GetBaseStatEqualizerValue();
    return v ? v : ORIG(GetSpeciesBaseHP)(species);
}

u32 ORIG(GetSpeciesBaseStat)(u16 species, u32 stat);
u32 Hook_GetSpeciesBaseStat(u16 species, u32 stat)
{
    u32 v = GetBaseStatEqualizerValue();
    return v ? v : ORIG(GetSpeciesBaseStat)(species, stat);
}
#endif

#if UPC_VERSION >= 112
#define EVO_MORE , bool32 *canStop, u32 state
#define EVO_PASS , canStop, state
#else
#define EVO_MORE
#define EVO_PASS
#endif
u32 ORIG(GetEvolutionTargetSpecies)(struct Pokemon *mon, u32 mode, u16 item, struct Pokemon *partner EVO_MORE);
u32 Hook_GetEvolutionTargetSpecies(struct Pokemon *mon, u32 mode, u16 item, struct Pokemon *partner EVO_MORE)
{
    u16 species = GetMonData(mon, MON_DATA_SPECIES);
    u32 to;

    if (UpcRules_EvoLimitReached(species))
        return SPECIES_NONE;
    to = ORIG(GetEvolutionTargetSpecies)(mon, mode, item, partner EVO_PASS);
    if (to != SPECIES_NONE)
        to = RandomizeEvolution(to, species);
    RandomizerFreeTables();
    return to;
}

// ---- battles ----------------------------------------------------------------------------------------------------------------------------------------
void Pre_CB2_InitBattle(u32 *r) { UpcRules_BattleStart(); }
void Pre_ReturnFromBattleToOverworld(u32 *r) { UpcRules_BattleEnd(); }

static const u8 sText_OneType[] = _("That POKéMON doesn't fit the type\nyou chose for this game!{PAUSE_UNTIL_PRESS}");
static const u8 sText_Zone[] = _("You already had your encounter for\nthis area!{PAUSE_UNTIL_PRESS}");
static const u8 sText_Species[] = _("You already have a POKéMON of\nthat family!{PAUSE_UNTIL_PRESS}");

static const u8 sText_NoItems[] = _("Battle items are not allowed\nunder the rules you chose!{PAUSE_UNTIL_PRESS}");

// USE in the bag, in a battle
void ORIG(ItemMenu_UseInBattle)(u8 taskId);
void Hook_ItemMenu_UseInBattle(u8 taskId)
{
    static const u8 *const sWhy[] = {NULL, sText_OneType, sText_Zone, sText_Species};
    bool32 ball = GetItemPocket(gSpecialVar_ItemId) == POCKET_POKE_BALLS;
    const u8 *why = ball ? sWhy[UpcRules_BallState()] : RULES->tx_Challenges_NoItemPlayer ? sText_NoItems : NULL;

    if (why == NULL)
    {
        ORIG(ItemMenu_UseInBattle)(taskId);
        return;
    }
    RemoveContextWindow();
    DisplayItemMessage(taskId, FONT_NORMAL, why, CloseItemMessage);
}

void ORIG(BattleAI_SetupItems)(void);
void Hook_BattleAI_SetupItems(void)
{
    u32 i;
    ORIG(BattleAI_SetupItems)();
    if (!RULES->tx_Challenges_NoItemTrainer)
        return;
    for (i = 0; i < MAX_BATTLERS_COUNT; i++)
        gBattleHistory->trainerItems[i] = ITEM_NONE;
    gBattleHistory->itemsNo = 0;
}

bool32 ORIG(CanThrowLastUsedBall)(void);
bool32 Hook_CanThrowLastUsedBall(void)
{
    return UpcRules_BallState() == UPC_BALL_OK && ORIG(CanThrowLastUsedBall)();
}

u32 ORIG(TryRunFromBattle)(u32 battler);
u32 Hook_TryRunFromBattle(u32 battler)
{
    if (RULES->tx_Challenges_LessEscapes && IsOnPlayerSide(battler) && !(gBattleTypeFlags & (BATTLE_TYPE_TRAINER | BATTLE_TYPE_LINK)))
    {
        u32 other = BATTLE_OPPOSITE(battler);
        u32 odds = (gBattleMons[battler].speed * 128) / (gBattleMons[other].speed ? gBattleMons[other].speed : 1) + gBattleStruct->runTries * 30;
        if (odds <= (Random32() & 0x1FF))
        {
            gBattleStruct->runTries++;
            return FALSE;
        }
    }
    return ORIG(TryRunFromBattle)(battler);
}

void ORIG(MonGainEVs)(struct Pokemon *mon, u16 defeated);
void Hook_MonGainEVs(struct Pokemon *mon, u16 defeated)
{
    if (!UpcRules_NoEVs())
        ORIG(MonGainEVs)(mon, defeated);
}

void ORIG(ApplyExperienceMultipliers)(s32 *exp, u8 who, u8 fainted);
void Hook_ApplyExperienceMultipliers(s32 *exp, u8 who, u8 fainted)
{
    ORIG(ApplyExperienceMultipliers)(exp, who, fainted);
    *exp = UpcRules_ApplyExpMultiplier(*exp);
}

// ---- items, healing, walking --------------------------------------------------------------------------------------------------------------------------
bool32 ORIG(ExecuteTableBasedItemEffect)(struct Pokemon *mon, u16 item, u8 partyIndex, u8 moveIndex);
bool32 Hook_ExecuteTableBasedItemEffect(struct Pokemon *mon, u16 item, u8 partyIndex, u8 moveIndex)
{
    if (IsNuzlockeActive() && GetMonData(mon, MON_DATA_HP) == 0)
        return TRUE;                // "it won't have any effect"
    if (UpcRules_NoEVs())
    {
        const u8 *e = GetItemEffect(item);
        if (e != NULL && ((e[4] & ITEM4_EV_HP) || (e[4] & ITEM4_EV_ATK) || (e[5] & (ITEM5_EV_DEF | ITEM5_EV_SPEED | ITEM5_EV_SPDEF | ITEM5_EV_SPATK))))
            return TRUE;
    }
    return ORIG(ExecuteTableBasedItemEffect)(mon, item, partyIndex, moveIndex);
}

// GiveCapturedMonToPlayer from 1.15 on
u8 ORIG(GiveMonToPlayer)(struct Pokemon *mon);
u8 Hook_GiveMonToPlayer(struct Pokemon *mon)
{
    if (UpcRules_SetPlayerIVs(&mon->box))
        CalculateMonStats(mon);
    if (CalculatePlayerPartyCount() != 0 && (gPlayerPartyCount >= GetMaxPartySize() || !DoesSpeciesPassOneTypeChallenge(GetMonData(mon, MON_DATA_SPECIES))))
    {
        SetMonData(mon, MON_DATA_OT_NAME, gSaveBlock2Ptr->playerName);
        SetMonData(mon, MON_DATA_OT_GENDER, &gSaveBlock2Ptr->playerGender);
        SetMonData(mon, MON_DATA_OT_ID, gSaveBlock2Ptr->playerTrainerId);
        return CopyMonToPC(mon);
    }
    return ORIG(GiveMonToPlayer)(mon);
}

u32 ORIG(GetItemPrice)(u16 item);
u32 Hook_GetItemPrice(u16 item) { return ORIG(GetItemPrice)(item) * UpcRules_PriceMultiplier(); }

u8 ORIG(GetItemImportance)(u16 item);
u8 Hook_GetItemImportance(u16 item)
{
    if (RULES->tx_Mode_InfiniteTMs && GetItemPocket(item) == POCKET_TM_HM)
        return TRUE;
    return ORIG(GetItemImportance)(item);
}

bool8 ORIG(CanUseDigOrEscapeRopeOnCurMap)(void);
bool8 Hook_CanUseDigOrEscapeRopeOnCurMap(void) { return !RULES->tx_Difficulty_EscapeRopeDig && ORIG(CanUseDigOrEscapeRopeOnCurMap)(); }

void ORIG(HealPlayerParty)(void);
void Graft_ScriptHealPlayerParty(void)        // what scripts call: a Centre, a bed, a friend. Losing a battle still heals
{
    if (!RULES->tx_Challenges_PkmnCenter)
        ORIG(HealPlayerParty)();
}

s32 ORIG(DoPoisonFieldEffect)(void);
s32 Hook_DoPoisonFieldEffect(void)
{
    u32 i, mode = RULES->tx_Mode_Poison, poisoned = 0, fainted = 0;

    if (mode == 0)
        return ORIG(DoPoisonFieldEffect)();
    if (mode == 1)
        return FLDPSN_NONE;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gPlayerParty[i];
        u32 hp;
        if (!GetMonData(mon, MON_DATA_SANITY_HAS_SPECIES) || !(GetMonData(mon, MON_DATA_STATUS) & STATUS1_PSN_ANY))
            continue;
        hp = GetMonData(mon, MON_DATA_HP);
        if (hp != 0)
            hp--;
        if (mode == 2 && hp == 0)
            hp = 1;
        if (hp == 0 || (mode == 2 && hp == 1))
            fainted++;
        SetMonData(mon, MON_DATA_HP, &hp);
        poisoned++;
    }
    if (poisoned)
        FldEffPoison_Start();
    return fainted ? FLDPSN_FNT : poisoned ? FLDPSN_PSN : FLDPSN_NONE;
}

// ---- what scripts say and show of whoever they give away: in the place of three commands -------------------------------------------------------------
static u32 Half(struct ScriptContext *ctx) { u32 v = ctx->scriptPtr[0] | ctx->scriptPtr[1] << 8; ctx->scriptPtr += 2; return v; }
static u16 Named(struct ScriptContext *ctx) { u32 raw = Half(ctx); return UpcScriptSpecies(raw, VarGet(raw)); }

bool8 Graft_showmonpic(struct ScriptContext *ctx)
{
    u16 species = Named(ctx);
    u8 x = *ctx->scriptPtr++, y = *ctx->scriptPtr++;
    ScriptMenu_ShowPokemonPic(species, x, y);
    return FALSE;
}

bool8 Graft_bufferspeciesname(struct ScriptContext *ctx)
{
    u8 *const to[] = {gStringVar1, gStringVar2, gStringVar3, gStringVar4};
    u8 i = *ctx->scriptPtr++;
    StringCopy(to[i & 3], GetSpeciesName(Named(ctx) & 0x7FF));
    return FALSE;
}

bool8 Graft_playmoncry(struct ScriptContext *ctx)
{
    u16 species = Named(ctx), mode = VarGet(Half(ctx));
    PlayCry_Script(species, mode);
    return FALSE;
}

u32 UpcPlace(void) { return *(const u16 *)((const u8 *)&gMapHeader + 20); }    // more than 256 names: the engine's own answer is a byte

// The screen after a defeat: DoWhiteOut is often part of it
void Pre_CB2_WhiteOut(u32 *r)
{
    if (UpcRules_WhiteOutEndsGame())
    {
        ClearSaveData();
        DoSoftReset();
    }
}

// ---- the PC --------------------------------------------------------------------------------------------------------------------------------------------
// The boxes themselves are the game's own. Whoever the rules keep out of the party is back in the PC when it closes
static bool32 MayStay(struct Pokemon *mon)
{
    return GetMonData(mon, MON_DATA_IS_EGG) || (!IsBoxMonNuzlockeDead(&mon->box) && DoesSpeciesPassOneTypeChallenge(GetMonData(mon, MON_DATA_SPECIES)));
}

void Pre_FieldTask_ReturnToPcMenu(u32 *r)
{
    s32 i, stay = 0, room = GetMaxPartySize();

    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gPlayerParty[i];
        if (!GetMonData(mon, MON_DATA_SANITY_HAS_SPECIES))
            continue;
        if (MayStay(mon) && stay < room)
            stay++;
    }
    if (stay == 0)      // nobody fit is left: then nothing changes
        return;
    for (i = 0, stay = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gPlayerParty[i];
        if (!GetMonData(mon, MON_DATA_SANITY_HAS_SPECIES))
            continue;
        if (MayStay(mon) && stay < room)
            stay++;
        else if (CopyMonToPC(mon) == MON_GIVEN_TO_PC)
            ZeroMonData(mon);
    }
    CompactPartySlots();
    CalculatePlayerPartyCount();
}

u16 Graft_ScriptPartyCount(void) { return UpcRules_ScriptPartyCount(); }

// ---- Eggs ----------------------------------------------------------------------------------------------------------------------------------------------
bool8 ORIG(ShouldEggHatch)(void);
bool8 Hook_ShouldEggHatch(void)
{
    struct Pokemon *egg;
    u32 species, other;

    if (!ORIG(ShouldEggHatch)() || !UpcRules_EggMayHatch())     // one that has to wait asks again at the next round
        return FALSE;
    egg = &gPlayerParty[gSpecialVar_0x8004];
    species = GetMonData(egg, MON_DATA_SPECIES);
    other = RandomizeEggMon(species);
    if (other != species)
    {
        SetMonData(egg, MON_DATA_SPECIES, &other);
        SetMonData(egg, MON_DATA_EXP, &gExperienceTables[gSpeciesInfo[other].growthRate][EGG_HATCH_LEVEL]);
        GiveBoxMonInitialMoveset(&egg->box);
    }
    RandomizerFreeTables();
    UpcRules_EggHatched();
    return TRUE;
}

void ORIG(CreateScriptedDoubleWildMon)(u16 a, u8 la, u16 ia, u16 b, u8 lb, u16 ib);
void Hook_CreateScriptedDoubleWildMon(u16 a, u8 la, u16 ia, u16 b, u8 lb, u16 ib)
{
    FIXED(TRUE);
    ORIG(CreateScriptedDoubleWildMon)(RandomizeFixedEncounterMon(a), la, ia, RandomizeFixedEncounterMon(b), lb, ib);
    FIXED(FALSE);
    RandomizerFreeTables();
}

// ---- HMs when nobody can learn them ----------------------------------------------------------------------------------------------------------------------
bool8 ORIG(PartyHasMonWithSurf)(void);
bool8 Hook_PartyHasMonWithSurf(void)
{
    return ORIG(PartyHasMonWithSurf)() || (!TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING) && UpcRules_HmHelp(MOVE_SURF));
}

#if UPC_VERSION >= 113
extern bool8 Orig_checkfieldmove(struct ScriptContext *ctx);
bool8 Graft_checkfieldmove(struct ScriptContext *ctx)
{
    u32 i, fieldMove = ctx->scriptPtr[0];
    bool32 needsBadge = ctx->scriptPtr[1];
    bool8 r = Orig_checkfieldmove(ctx);

    if (gSpecialVar_Result == PARTY_SIZE && (!needsBadge || IsFieldMoveUnlocked(fieldMove)) && UpcRules_HmHelp(FieldMove_GetMoveId(fieldMove)))
    {
        for (i = 0; i < gPlayerPartyCount; i++)
        {
            if (!GetMonData(&gPlayerParty[i], MON_DATA_IS_EGG))
            {
                gSpecialVar_Result = i;
                gSpecialVar_0x8004 = GetMonData(&gPlayerParty[i], MON_DATA_SPECIES);
                break;
            }
        }
    }
    return r;
}
#else
extern bool8 Orig_checkfieldmove(struct ScriptContext *ctx);        // checkpartymove then: it is told the move
bool8 Graft_checkfieldmove(struct ScriptContext *ctx)
{
    u32 i, move = ctx->scriptPtr[0] | ctx->scriptPtr[1] << 8;
    bool8 r = Orig_checkfieldmove(ctx);

    if (gSpecialVar_Result == PARTY_SIZE && UpcRules_HmHelp(move))
    {
        for (i = 0; i < gPlayerPartyCount; i++)
        {
            if (!GetMonData(&gPlayerParty[i], MON_DATA_IS_EGG))
            {
                gSpecialVar_Result = i;
                gSpecialVar_0x8004 = GetMonData(&gPlayerParty[i], MON_DATA_SPECIES);
                break;
            }
        }
    }
    return r;
}
#endif

#if UPC_VERSION < 108
void HealPokemon(struct Pokemon *mon)
{
    u32 i, zero = 0;
    u16 hp = GetMonData(mon, MON_DATA_MAX_HP);

    SetMonData(mon, MON_DATA_HP, &hp);
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        u8 pp = CalculatePPWithBonus(GetMonData(mon, MON_DATA_MOVE1 + i), GetMonData(mon, MON_DATA_PP_BONUSES), i);
        SetMonData(mon, MON_DATA_PP1 + i, &pp);
    }
    SetMonData(mon, MON_DATA_STATUS, &zero);
}
#endif
