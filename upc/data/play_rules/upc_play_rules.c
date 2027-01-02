// Adapted from Pokemon Heart and Soul (PokemonHnS-Development/pokehns-expansion, commit 167aa6d5, src/nuzlocke.c, src/caps.c, the helpers of
// src/challenge_menu.c and what it adds to the engine), which builds on TheXaman's tx_randomizer_and_challenges and rh-hideout's pokeemerald-expansion 1.15.
// Fitted by the Pokemon Upgrade Project to expansion 1.17 and to any upgraded game.
#include "global.h"
#include "upc_play_rules.h"
#include "battle.h"
#include "battle_main.h"
#include "data.h"
#include "event_data.h"
#include "item.h"
#include "load_save.h"
#include "overworld.h"
#include "party_menu.h"
#include "pokedex.h"
#include "pokemon.h"
#include "pokemon_storage_system.h"
#include "region_map.h"
#include "safari_zone.h"
#include "script.h"
#include "script_pokemon_util.h"
#include "constants/battle.h"
#if __has_include("constants/characters.h")
#include "constants/characters.h"
#endif
#include "constants/flags.h"
#include "constants/items.h"
#include "constants/region_map_sections.h"
#include "data/upc_level_caps.h"

#ifndef UPC_TYPE
#define UPC_TYPE(kept) (kept)
#endif
#ifndef UPC_PLACE_MASK
#define UPC_PLACE_MASK 0xFF
#endif

#define RULES (&gSaveBlock3Ptr->challengeSettings)
#define EVO_LINE_TYPE_SEARCH_DEPTH 4 // deepest evolution chain worth walking
#define NOT_A_REAL_BATTLE (BATTLE_TYPE_LINK | BATTLE_TYPE_LINK_IN_BATTLE | BATTLE_TYPE_FIRST_BATTLE | BATTLE_TYPE_CATCH_TUTORIAL \
                         | BATTLE_TYPE_INGAME_PARTNER | BATTLE_TYPE_TOWER_LINK_MULTI | BATTLE_TYPE_RECORDED_LINK | BATTLE_TYPE_FRONTIER \
                         | BATTLE_TYPE_EREADER_TRAINER | BATTLE_TYPE_TRAINER_HILL)

static EWRAM_DATA u8 sBallState = UPC_BALL_OK;
static EWRAM_DATA bool8 sMirrored = FALSE;

// =============================================================================
// Nuzlocke
// =============================================================================

bool32 UpcHasAnyBall(void)
{
    return GetBagItemId(POCKET_POKE_BALLS, 0) != ITEM_NONE;
}

// The rules begin with the first ball: whoever faints before that could not have been replaced.
bool32 IsNuzlockeActive(void)
{
    if (RULES->tx_Challenges_Nuzlocke == 0 || RULES->nuzlockeOver || FlagGet(FLAG_SYS_GAME_CLEAR))
        return FALSE;
    if (!RULES->nuzlockeStarted && UpcHasAnyBall())
        RULES->nuzlockeStarted = TRUE;
    return RULES->nuzlockeStarted;
}

bool32 IsNuzlockeCatchRuleActive(void)
{
    // The Safari Zone hands out balls and expects the player to throw them freely
    return RULES->tx_Challenges_Nuzlocke >= 2 && IsNuzlockeActive() && !GetSafariZoneFlag();
}

bool32 IsNuzlockeNicknamingActive(void)
{
    return RULES->tx_Challenges_Nuzlocke >= 2 && RULES->tx_Nuzlocke_Nicknaming && IsNuzlockeActive();
}

// Heart and Soul lists its places one by one. A hack has its own, so here every place name on the map has a bit.
bool32 NuzlockeFlagGet(u32 mapsec)
{
    return RULES->nuzlockeEncounterFlags[(mapsec & UPC_PLACE_MASK) / 8] >> (mapsec & 7) & 1;
}

void NuzlockeFlagSet(u32 mapsec)
{
    RULES->nuzlockeEncounterFlags[(mapsec & UPC_PLACE_MASK) / 8] |= 1 << (mapsec & 7);
}

bool32 IsBoxMonNuzlockeDead(struct BoxPokemon *boxMon)
{
    return boxMon->nuzlockeDead && RULES->tx_Challenges_Nuzlocke != 0;
}

static struct BoxPokemon *GetFirstAliveBoxPokemon(void)
{
    u32 i, j;

    for (i = 0; i < TOTAL_BOXES_COUNT; i++)
    {
        for (j = 0; j < IN_BOX_COUNT; j++)
        {
            struct BoxPokemon *boxMon = &gPokemonStoragePtr->boxes[i][j];
            if (GetBoxMonData(boxMon, MON_DATA_SANITY_HAS_SPECIES) && !GetBoxMonData(boxMon, MON_DATA_SANITY_IS_EGG)
             && !GetBoxMonData(boxMon, MON_DATA_SANITY_IS_BAD_EGG) && !IsBoxMonNuzlockeDead(boxMon))
                return boxMon;
        }
    }
    return NULL;
}

static bool32 IsAlive(struct Pokemon *mon)
{
    return GetMonData(mon, MON_DATA_SANITY_HAS_SPECIES) && !GetMonData(mon, MON_DATA_IS_EGG) && GetMonData(mon, MON_DATA_HP) != 0;
}

void NuzlockeDeleteFaintedPartyPokemon(void)
{
    u32 i, k, alive = 0, leveled = 0;
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    struct BoxPokemon *next = NULL;
    u16 none = ITEM_NONE;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        if (IsAlive(&party[i]))
            alive++;
    }
    if (alive == 0)
    {
        next = GetFirstAliveBoxPokemon();
        if (next == NULL)
        {
            RULES->nuzlockeOver = TRUE;     // the run is lost. Those who fell stay, so that there is somebody to walk on with
            return;
        }
    }

    for (i = 0, k = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &party[i];

        if (!GetMonData(mon, MON_DATA_SANITY_HAS_SPECIES))
            continue;
        if (GetMonData(mon, MON_DATA_IS_EGG) || GetMonData(mon, MON_DATA_HP) != 0)
        {
            if (gLeveledUpInBattle & (1u << i))         // who levelled up is known by the place in the party
                leveled |= 1u << k;
            k++;
            continue;
        }
        enum Item item = GetMonData(mon, MON_DATA_HELD_ITEM);
        if (item != ITEM_NONE && AddBagItem(item, 1))
            SetMonData(mon, MON_DATA_HELD_ITEM, &none);
        if (!RULES->tx_Nuzlocke_Deletion)
        {
            mon->box.nuzlockeDead = TRUE;
            CopyMonToPC(mon);
        }
        ZeroMonData(mon);
    }
    gLeveledUpInBattle = leveled;
    CompactPartySlots();
    CalculatePlayerPartyCount();
    if (next != NULL)
    {
        i = gPartiesCount[B_TRAINER_PLAYER] < PARTY_SIZE ? gPartiesCount[B_TRAINER_PLAYER] : PARTY_SIZE - 1;
        BoxMonToMon(next, &party[i]);
        HealPokemon(&party[i]);
        ZeroBoxMonData(next);
        CalculatePlayerPartyCount();
    }
}

static bool32 IsEvoFamilyCaught(u16 species, u32 depth)
{
    const struct Evolution *evolutions;
    u32 i;

    if (GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_GET_CAUGHT))
        return TRUE;

    evolutions = GetSpeciesEvolutions(species);
    if (evolutions == NULL || depth > EVO_LINE_TYPE_SEARCH_DEPTH)
        return FALSE;

    for (i = 0; evolutions[i].method != EVOLUTIONS_END; i++)
    {
        u16 target = SanitizeSpeciesId(evolutions[i].targetSpecies);
        if (target != SPECIES_NONE && IsEvoFamilyCaught(target, depth + 1))
            return TRUE;
    }
    return FALSE;
}

static bool32 IsCaptureBlockedBySpeciesClause(u16 species)
{
    u32 depth;

    if (!RULES->tx_Nuzlocke_SpeciesClause)
        return FALSE;

    for (depth = 0; depth < EVO_LINE_TYPE_SEARCH_DEPTH && GetSpeciesPreEvolution(species) != SPECIES_NONE; depth++)
        species = GetSpeciesPreEvolution(species);

    return IsEvoFamilyCaught(species, 0);
}

u32 UpcRules_BallState(void)
{
    return sBallState;
}

void UpcRules_BattleStart(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
    u16 species = GetMonData(mon, MON_DATA_SPECIES);

    sBallState = UPC_BALL_OK;
    if (gBattleTypeFlags & (BATTLE_TYPE_TRAINER | NOT_A_REAL_BATTLE))
        return;

    if (!DoesSpeciesPassOneTypeChallenge(species))
    {
        sBallState = UPC_BALL_ONE_TYPE;
    }
    // A roamer is a one-off that happens to be standing on a route the player has usually spent already
    else if (IsNuzlockeCatchRuleActive() && !(gBattleTypeFlags & BATTLE_TYPE_ROAMER)
          && !(IsMonShiny(mon) && RULES->tx_Nuzlocke_ShinyClause)
          && !GetMonData(mon, MON_DATA_MODERN_FATEFUL_ENCOUNTER))
    {
        if (NuzlockeFlagGet(GetCurrentRegionMapSectionId()))
            sBallState = UPC_BALL_ZONE;
        else if (IsCaptureBlockedBySpeciesClause(species))
            sBallState = UPC_BALL_SPECIES;
    }
}

void UpcRules_BattleEnd(void)
{
    if (sMirrored)
    {
        sMirrored = FALSE;
        if (!RULES->tx_Challenges_Mirror_Thief)
        {
            LoadPlayerParty();
            gLeveledUpInBattle = 0;
            return;
        }
    }

    if (IsNuzlockeActive() && !(gBattleTypeFlags & NOT_A_REAL_BATTLE))
    {
        // Somebody who could not have been caught doesn't use up the place
        if (IsNuzlockeCatchRuleActive() && sBallState == UPC_BALL_OK
         && !(gBattleTypeFlags & (BATTLE_TYPE_TRAINER | BATTLE_TYPE_DOUBLE | BATTLE_TYPE_LEGENDARY | BATTLE_TYPE_ROAMER | BATTLE_TYPE_SAFARI | BATTLE_TYPE_GHOST)))
            NuzlockeFlagSet(GetCurrentRegionMapSectionId());
        NuzlockeDeleteFaintedPartyPokemon();
    }
    sBallState = UPC_BALL_OK;
}

bool32 UpcRules_WhiteOutEndsGame(void)
{
    return RULES->tx_Challenges_Nuzlocke == 3 && RULES->nuzlockeStarted && !FlagGet(FLAG_SYS_GAME_CLEAR);
}

// Hatching counts as the encounter of the place, so an Egg waits until there is one left
bool32 UpcRules_EggMayHatch(void)
{
    return !IsNuzlockeCatchRuleActive() || !NuzlockeFlagGet(GetCurrentRegionMapSectionId());
}

void UpcRules_EggHatched(void)
{
    if (IsNuzlockeCatchRuleActive())
        NuzlockeFlagSet(GetCurrentRegionMapSectionId());
}

// =============================================================================
// Difficulty
// =============================================================================

u32 GetMaxPartySize(void)
{
    u32 limit = RULES->tx_Challenges_PartyLimit;
    return limit < PARTY_SIZE ? PARTY_SIZE - limit : 1;
}

// Scripts ask whether the party has six: a party at its limit says it has
u32 UpcRules_ScriptPartyCount(void)
{
    u32 count = CalculatePlayerPartyCount();
    return RULES->tx_Challenges_PartyLimit != 0 && count >= GetMaxPartySize() ? PARTY_SIZE : count;
}

static u32 GetBadgeCount(void)
{
    u32 i, n = 0;

    for (i = 0; i < NUM_BADGES; i++)
    {
        if (FlagGet(FLAG_BADGE01_GET + i))
            n++;
    }
    return min(n, 8);
}

u32 UpcRules_LevelCap(void)
{
    if (RULES->tx_Challenges_LevelCap == 0)
        return 0;
    if (FlagGet(FLAG_SYS_GAME_CLEAR))
        return MAX_LEVEL;
    return sLevelCaps[RULES->tx_Challenges_LevelCap > 1][GetBadgeCount()];
}

s32 UpcRules_ApplyExpMultiplier(s32 exp)
{
    switch (RULES->tx_Challenges_ExpMultiplier)
    {
    case 1:     return exp * 3 / 2;
    case 2:     return exp * 2;
    case 3:     return 0;
    default:    return exp;
    }
}

bool32 UpcRules_NoEVs(void)
{
    return RULES->tx_Challenges_NoEVs;
}

bool32 UpcRules_SetPlayerIVs(struct BoxPokemon *boxMon)
{
    u32 i, iv;

    if (RULES->tx_Challenges_MaxPartyIVs == 0)
        return FALSE;
    for (i = 0; i < NUM_STATS; i++)
    {
        iv = MAX_PER_STAT_IVS;
        if (RULES->tx_Challenges_MaxPartyIVs == 2)
            iv -= Random() & 1;                         // 30 or 31: Hidden Power has another type each time
        SetBoxMonData(boxMon, MON_DATA_HP_IV + i, &iv);
    }
    return TRUE;
}

static const u8 sTrainerIVTable[] = {7, 10, 13, 16, 19, 22, 25, 28, 31};
static const u8 sTrainerEVTable[] = {12, 24, 36, 48, 60, 72, 80, 100, 128};

void UpcRules_TrainerParty(struct Pokemon *party, u32 count)
{
    u32 i, j, ivs = RULES->tx_Challenges_TrainerScalingIVs, evs = RULES->tx_Challenges_TrainerScalingEVs;
    u16 maxHP;
    u8 iv, ev;

    RandomizerFreeTables();
    if (party == gParties[B_TRAINER_PLAYER] || party == gParties[B_TRAINER_PARTNER] || (ivs == 0 && evs == 0))
        return;
    iv = ivs == 1 ? sTrainerIVTable[GetBadgeCount()] : MAX_PER_STAT_IVS;
    ev = evs == 1 ? sTrainerEVTable[GetBadgeCount()] : evs == 2 ? 128 : 252;
    for (i = 0; i < count; i++)
    {
        struct Pokemon *mon = &party[i];

        for (j = 0; ivs != 0 && j < NUM_STATS; j++)
            SetMonData(mon, MON_DATA_HP_IV + j, &iv);
        if (evs != 0)
        {
            SetMonData(mon, MON_DATA_HP_EV, &ev);
            SetMonData(mon, MON_DATA_SPEED_EV, &ev);
            SetMonData(mon, GetMonData(mon, MON_DATA_ATK) > GetMonData(mon, MON_DATA_SPATK) ? MON_DATA_ATK_EV : MON_DATA_SPATK_EV, &ev);
            SetMonData(mon, GetMonData(mon, MON_DATA_DEF) > GetMonData(mon, MON_DATA_SPDEF) ? MON_DATA_DEF_EV : MON_DATA_SPDEF_EV, &ev);
        }
        CalculateMonStats(mon);
        maxHP = GetMonData(mon, MON_DATA_MAX_HP);
        SetMonData(mon, MON_DATA_HP, &maxHP);
    }
}

#if !defined(UPC_GRAFT) || UPC_VERSION >= 107
// The entry a trainer's Pokemon is made from, with another species in it. What belongs to the old one goes: its moves, its ability, its name.
const struct TrainerMon *UpcRules_TrainerMon(const struct TrainerMon *mon, struct TrainerMon *copy, const struct Trainer *trainer, u32 slot, u32 count)
{
    u32 i, seed;
    u16 species;

    if (gBattleTypeFlags & BATTLE_TYPE_FRONTIER || (!RandomizerFeatureEnabled(RANDOMIZE_TRAINER_MON) && !RandomizerFeatureEnabled(RANDOMIZE_LEARNSET)
     && !RandomizerFeatureEnabled(RANDOMIZE_ABILITIES)))
        return mon;

    seed = trainer->trainerClass;
    for (i = 0; i < TRAINER_NAME_LENGTH && trainer->trainerName[i] != EOS; i++)
        seed = seed * 31 + trainer->trainerName[i];
    species = RandomizeTrainerMon(seed, slot, count, mon->species);

    *copy = *mon;
    if (species != mon->species || RandomizerFeatureEnabled(RANDOMIZE_LEARNSET))
    {
        for (i = 0; i < MAX_MON_MOVES; i++)
            copy->moves[i] = MOVE_NONE;
    }
    if (species != mon->species)
    {
        copy->species = species;
        copy->nickname = NULL;
#if !defined(UPC_GRAFT) || UPC_VERSION >= 109
        copy->gender = TRAINER_MON_RANDOM_GENDER;
        copy->teraType = TYPE_NONE;
#else
        copy->gender = 0;
#endif
#if !defined(UPC_GRAFT) || UPC_VERSION >= 108
        copy->gigantamaxFactor = FALSE;
#endif
    }
    if (species != mon->species || RandomizerFeatureEnabled(RANDOMIZE_ABILITIES))
        copy->ability = ABILITY_NONE;
    return copy;
}
#endif

// =============================================================================
// Features
// =============================================================================

u32 UpcRules_ShinyOdds(void)
{
    static const u16 sShinyOddsTable[] = {SHINY_ODDS, 8, 16, 32, 64, 128};
    u32 setting = gSaveBlock3Ptr != NULL ? RULES->tx_Features_ShinyChance : 0;

    return sShinyOddsTable[setting < ARRAY_COUNT(sShinyOddsTable) ? setting : 0];
}

u32 UpcRules_PoisonGen(void)
{
    static const u8 sPoisonGens[] = {OW_POISON_DAMAGE, GEN_5, GEN_4, GEN_3};
    return sPoisonGens[RULES->tx_Mode_Poison];
}

// With random moves, a small party or a Nuzlocke there may be nobody left who can learn an HM. Then having the HM and its badge is enough.
bool32 UpcRules_HmHelp(u16 move)
{
    enum Item item;

    if (RULES->tx_Challenges_Nuzlocke == 0 && !RULES->tx_Challenges_Mirror && !RULES->tx_Random_Moves && !RULES->tx_Random_WildPokemon
     && RULES->tx_Challenges_PartyLimit == 0 && !IsOneTypeChallengeActive())
        return FALSE;
#if defined(UPC_GRAFT) && UPC_VERSION < 113
    for (item = UPC_NUM_ITEMS - 1; item != ITEM_NONE; item--)   // the last one: HMs stand after the TMs
    {
        if (GetItemPocket(item) == POCKET_TM_HM && ItemIdToBattleMoveId(item) == move)
            break;
    }
#elif defined(UPC_GRAFT)        // a finished game's own list of machines may be longer than the engine's
    {
        u32 i;
        for (i = 1, item = ITEM_NONE; gTMHMItemMoveIds[i].itemId != ITEM_NONE; i++)
        {
            if (gTMHMItemMoveIds[i].moveId == move)
                item = gTMHMItemMoveIds[i].itemId;      // the last one: HMs stand after the TMs
        }
    }
#else
    if (!IsMoveHM(move))
        return FALSE;
    item = GetTMHMItemIdFromMoveId(move);
#endif
    return item != ITEM_NONE && CheckBagHasItem(item, 1);
}

// =============================================================================
// Challenges
// =============================================================================

u32 GetBaseStatEqualizerValue(void)
{
    static const u16 sEqualizerValues[] = {0, 100, 255, 500};
    return sEqualizerValues[RULES->tx_Challenges_BaseStatEqualizer];
}

u32 UpcRules_PriceMultiplier(void)
{
    static const u8 sExpensiveMultipliers[] = {1, 5, 10, 50};
    return sExpensiveMultipliers[RULES->tx_Challenges_Expensive];
}

u32 UpcRules_EvoLimitReached(u16 species)
{
    switch (RULES->tx_Challenges_EvoLimit)
    {
    case 0:     return FALSE;
    case 1:     return GetSpeciesPreEvolution(species) != SPECIES_NONE;
    default:    return TRUE;
    }
}

// Every script that heals the party comes through here. Losing a battle doesn't.
void UpcScriptHealParty(void)
{
    if (!RULES->tx_Challenges_PkmnCenter || gSaveBlock2Ptr->frontier.challengeStatus != 0) // the Battle Frontier has rules of its own
        HealPlayerParty();
}

void UpcNurseMayHeal(struct ScriptContext *ctx)
{
    gSpecialVar_Result = !RULES->tx_Challenges_PkmnCenter;
}

// The player fights with a copy of the opponent's party
void UpcRules_MirrorParty(void)
{
    if (!RULES->tx_Challenges_Mirror || gBattleTypeFlags & (NOT_A_REAL_BATTLE | BATTLE_TYPE_MULTI))
        return;
    if (!RULES->tx_Challenges_Mirror_Thief)
        SavePlayerParty();
    memcpy(gParties[B_TRAINER_PLAYER], gParties[B_TRAINER_OPPONENT_A], sizeof(struct Pokemon) * PARTY_SIZE);
    CalculatePlayerPartyCount();
    sMirrored = TRUE;
}

bool32 IsOneTypeChallengeActive(void)
{
    return RULES->tx_Challenges_OneTypeChallenge != 0;       // TYPE_NONE
}

// Returns TRUE if the species has the given type, or if any species it can
// eventually evolve into has it. Lets pre-evolutions that "grow into" the
// challenge type (e.g. Trapinch for a Dragon run) be used.
static bool32 DoesEvoLineHaveType(u16 species, enum Type type, u32 depth)
{
    const struct Evolution *evolutions;
    u32 i;

    if (species == SPECIES_NONE || depth > EVO_LINE_TYPE_SEARCH_DEPTH)
        return FALSE;

    if (GetSpeciesType(species, 0) == type || GetSpeciesType(species, 1) == type)
        return TRUE;

    evolutions = GetSpeciesEvolutions(species);
    for (i = 0; evolutions != NULL && evolutions[i].method != EVOLUTIONS_END; i++)
    {
        // An evolution can point at a species this build has compiled out.
        if (DoesEvoLineHaveType(SanitizeSpeciesId(evolutions[i].targetSpecies), type, depth + 1))
            return TRUE;
    }

    return FALSE;
}

bool32 DoesSpeciesPassOneTypeChallenge(u16 species)
{
    if (!IsOneTypeChallengeActive())
        return TRUE;

    return DoesEvoLineHaveType(species, UPC_TYPE(RULES->tx_Challenges_OneTypeChallenge), 0);
}

// =============================================================================
// Mode: 0 is the game's own, 1 as in the GBA games, 2 as in the new ones
// =============================================================================
#ifndef UPC_GRAFT
#define OLD_WAY 1
#define NEW_WAY 2

static bool32 Mode(u32 mode, bool32 gameDoes, bool32 oldWay)
{
    return mode == 0 ? gameDoes : mode == OLD_WAY ? oldWay : !oldWay;
}

bool32 UpcRules_SplitByType(bool32 gameDoes)
{
    return Mode(RULES->tx_Mode_Split, gameDoes, TRUE);
}

bool32 UpcRules_Sturdy(bool32 gameDoes)
{
    return Mode(RULES->tx_Mode_Sturdy, gameDoes, FALSE);
}

bool32 UpcRules_NoRecharge(bool32 gameDoes)
{
    return Mode(RULES->tx_Mode_Recharge, gameDoes, FALSE);
}

u32 UpcRules_SynchronizeMode(void)
{
    return RULES->tx_Mode_Synchronize;
}

u32 UpcRules_SitrusHeal(u32 item, u32 maxHP, u32 heal)
{
    if (item != ITEM_SITRUS_BERRY || RULES->tx_Mode_Sitrus == 0)
        return heal;
    return RULES->tx_Mode_Sitrus == OLD_WAY ? 30 : max(maxHP / 4, 1);
}

// What was there before the sixth generation, and what has the Fairy type since. A Pokemon the game's author gave other types keeps them.
static const struct
{
    u16 species;
    u8 before[2];
    u8 since[2];
} sFairies[] =
{
    {SPECIES_CLEFFA, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_CLEFAIRY, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_CLEFABLE, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_IGGLYBUFF, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_NORMAL, TYPE_FAIRY}},
    {SPECIES_JIGGLYPUFF, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_NORMAL, TYPE_FAIRY}},
    {SPECIES_WIGGLYTUFF, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_NORMAL, TYPE_FAIRY}},
    {SPECIES_TOGEPI, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_TOGETIC, {TYPE_NORMAL, TYPE_FLYING}, {TYPE_FAIRY, TYPE_FLYING}},
    {SPECIES_TOGEKISS, {TYPE_NORMAL, TYPE_FLYING}, {TYPE_FAIRY, TYPE_FLYING}},
    {SPECIES_AZURILL, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_NORMAL, TYPE_FAIRY}},
    {SPECIES_MARILL, {TYPE_WATER, TYPE_WATER}, {TYPE_WATER, TYPE_FAIRY}},
    {SPECIES_AZUMARILL, {TYPE_WATER, TYPE_WATER}, {TYPE_WATER, TYPE_FAIRY}},
    {SPECIES_SNUBBULL, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_GRANBULL, {TYPE_NORMAL, TYPE_NORMAL}, {TYPE_FAIRY, TYPE_FAIRY}},
    {SPECIES_RALTS, {TYPE_PSYCHIC, TYPE_PSYCHIC}, {TYPE_PSYCHIC, TYPE_FAIRY}},
    {SPECIES_KIRLIA, {TYPE_PSYCHIC, TYPE_PSYCHIC}, {TYPE_PSYCHIC, TYPE_FAIRY}},
    {SPECIES_GARDEVOIR, {TYPE_PSYCHIC, TYPE_PSYCHIC}, {TYPE_PSYCHIC, TYPE_FAIRY}},
    {SPECIES_MIME_JR, {TYPE_PSYCHIC, TYPE_PSYCHIC}, {TYPE_PSYCHIC, TYPE_FAIRY}},
    {SPECIES_MR_MIME, {TYPE_PSYCHIC, TYPE_PSYCHIC}, {TYPE_PSYCHIC, TYPE_FAIRY}},
    {SPECIES_MAWILE, {TYPE_STEEL, TYPE_STEEL}, {TYPE_STEEL, TYPE_FAIRY}},
    {SPECIES_COTTONEE, {TYPE_GRASS, TYPE_GRASS}, {TYPE_GRASS, TYPE_FAIRY}},
    {SPECIES_WHIMSICOTT, {TYPE_GRASS, TYPE_GRASS}, {TYPE_GRASS, TYPE_FAIRY}},
};

enum Type UpcRules_SpeciesType(u16 species, u32 slot, enum Type type)
{
    u32 i, mode = RULES->tx_Mode_Fairy;

    if (mode == 0)
        return type;
    for (i = 0; i < ARRAY_COUNT(sFairies); i++)
    {
        const u8 *from = mode == OLD_WAY ? sFairies[i].since : sFairies[i].before;

        if (sFairies[i].species != species)
            continue;
        if (gSpeciesInfo[species].types[0] != from[0] || gSpeciesInfo[species].types[1] != from[1])
            return type;
        return mode == OLD_WAY ? sFairies[i].before[slot] : sFairies[i].since[slot];
    }
    return type;
}

static const struct
{
    u16 move;
    u8 before;
} sFairyMoves[] =
{
    {MOVE_FAIRY_WIND, TYPE_NORMAL},
    {MOVE_DISARMING_VOICE, TYPE_NORMAL},
    {MOVE_DAZZLING_GLEAM, TYPE_NORMAL},
    {MOVE_MOONBLAST, TYPE_DARK},
    {MOVE_DRAINING_KISS, TYPE_NORMAL},
    {MOVE_PLAY_ROUGH, TYPE_NORMAL},
    {MOVE_BABY_DOLL_EYES, TYPE_NORMAL},
    {MOVE_AROMATIC_MIST, TYPE_NORMAL},
    {MOVE_CRAFTY_SHIELD, TYPE_NORMAL},
    {MOVE_FAIRY_LOCK, TYPE_NORMAL},
    {MOVE_FLOWER_SHIELD, TYPE_GRASS},
    {MOVE_FLORAL_HEALING, TYPE_GRASS},
    {MOVE_MISTY_TERRAIN, TYPE_NORMAL},
    {MOVE_MISTY_EXPLOSION, TYPE_NORMAL},
    {MOVE_GEOMANCY, TYPE_PSYCHIC},
    {MOVE_LIGHT_OF_RUIN, TYPE_NORMAL},
    {MOVE_FLEUR_CANNON, TYPE_GRASS},
    {MOVE_SPIRIT_BREAK, TYPE_FIGHTING},
    {MOVE_NATURES_MADNESS, TYPE_NORMAL},
    {MOVE_DECORATE, TYPE_NORMAL},
    {MOVE_STRANGE_STEAM, TYPE_NORMAL},
    {MOVE_SPARKLY_SWIRL, TYPE_NORMAL},
    {MOVE_ALLURING_VOICE, TYPE_NORMAL},
    {MOVE_SPRINGTIDE_STORM, TYPE_FLYING},
    {MOVE_GUARDIAN_OF_ALOLA, TYPE_NORMAL},
    {MOVE_LETS_SNUGGLE_FOREVER, TYPE_NORMAL},
    {MOVE_TWINKLE_TACKLE, TYPE_NORMAL},
    {MOVE_MAX_STARFALL, TYPE_NORMAL},
    {MOVE_G_MAX_FINALE, TYPE_NORMAL},
    {MOVE_G_MAX_SMITE, TYPE_NORMAL},
    {MOVE_MAGICAL_TORQUE, TYPE_PSYCHIC},
    {MOVE_SWEET_KISS, TYPE_NORMAL},
    {MOVE_CHARM, TYPE_NORMAL},
    {MOVE_MOONLIGHT, TYPE_NORMAL},
};

enum Type UpcRules_MoveType(u16 move, enum Type type)
{
    u32 i;

    if (RULES->tx_Mode_Fairy == 0)
        return type;
    if (RULES->tx_Mode_Fairy == NEW_WAY)
        return type == TYPE_NORMAL && (move == MOVE_CHARM || move == MOVE_MOONLIGHT || move == MOVE_SWEET_KISS) ? TYPE_FAIRY : type;
    if (type != TYPE_FAIRY)
        return type;
    for (i = 0; i < ARRAY_COUNT(sFairyMoves); i++)
    {
        if (sFairyMoves[i].move == move)
            return sFairyMoves[i].before;
    }
    return TYPE_NORMAL;
}
#endif
