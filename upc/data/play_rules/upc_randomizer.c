// Adapted from Pokemon Heart and Soul (PokemonHnS-Development/pokehns-expansion, commit 167aa6d5, src/randomizer.c),
// which builds on TheXaman's tx_randomizer_and_challenges and rh-hideout's pokeemerald-expansion 1.15.
// Fitted by the Pokemon Upgrade Project to expansion 1.17 and to any upgraded game.
#include "global.h"
#include "upc_play_rules.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "item.h"
#include "malloc.h"
#include "move.h"
#include "new_game.h"
#include "pokemon.h"
#include "random.h"
#include "script.h"
#include "constants/abilities.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/pokedex.h"
#include "constants/region_map_sections.h"

#ifdef UPC_GRAFT
#define RANDOMIZER_MAX_MON (UPC_NUM_SPECIES - 1)    // with those the author of a finished game added
#else
#define RANDOMIZER_MAX_MON (SPECIES_EGG - 1)
#endif
#define RANDOMIZER_SPECIES_COUNT (RANDOMIZER_MAX_MON + 1)
#define RANDOMIZER_STREAM 17
#define RANDOMIZER_MAX_EVO_STAGES 5

enum RandomizerReason
{
    RANDOMIZER_REASON_WILD_ENCOUNTER,
    RANDOMIZER_REASON_FIXED_ENCOUNTER,
    RANDOMIZER_REASON_TRAINER_PARTY,
    RANDOMIZER_REASON_BASE_STATS,
    RANDOMIZER_REASON_SPECIES_TYPE,
    RANDOMIZER_REASON_LEARNSET,
    RANDOMIZER_REASON_FIELD_ITEM,
    RANDOMIZER_REASON_STARTER_AND_GIFT_MON,
    RANDOMIZER_REASON_EGG,
    RANDOMIZER_REASON_ABILITIES,
    RANDOMIZER_REASON_EVOLUTION,
    RANDOMIZER_REASON_EVO_METHOD,
    RANDOMIZER_REASON_TYPE_EFFECTIVENESS,
};

enum RandomizerSpeciesMode
{
    MON_RANDOM,
    MON_RANDOM_LEGEND_AWARE,
    MON_EVOLUTION,
};

enum
{
    MON_RANDOMIZER_NORMAL,
    MON_RANDOMIZER_RANDOM_FORM,
    MON_RANDOMIZER_SPECIAL_FORM,
    MON_RANDOMIZER_INVALID,
};

#include "data/upc_randomizer_forms.h"      // which species are a form of another, and how to pick one
#include "data/upc_randomizer_abilities.h"
#include "data/upc_randomizer_items.h"
#include "data/upc_randomizer_game.h"       // written for this game: what it gives away, what its scripts ask for

#if !defined(UPC_GRAFT) || UPC_VERSION >= 107
static const u16 sPreevolutionBabyMons[] =
{
    SPECIES_PICHU, SPECIES_CLEFFA, SPECIES_IGGLYBUFF, SPECIES_TYROGUE, SPECIES_SMOOCHUM, SPECIES_ELEKID, SPECIES_MAGBY, SPECIES_AZURILL, SPECIES_WYNAUT,
    SPECIES_BUDEW, SPECIES_CHINGLING, SPECIES_BONSLY, SPECIES_MIME_JR, SPECIES_HAPPINY, SPECIES_MUNCHLAX, SPECIES_MANTYKE,
};
#endif

static inline u32 _SFC32_Next_Stream(struct Sfc32State *state, const u8 stream)
{
    const u32 result = state->a + state->b + state->ctr;
    state->ctr += stream;
    state->a = state->b ^ (state->b >> 9);
    state->b = state->c * 9;
    state->c = result + ((state->c << 21) | (state->c >> 11));
    return result;
}

bool32 RandomizerFeatureEnabled(enum RandomizerFeature feature)
{
    struct ChallengeSettings *settings = &gSaveBlock3Ptr->challengeSettings;

    switch(feature)
    {
        case RANDOMIZE_WILD_MON:
            return settings->tx_Random_WildPokemon;
        case RANDOMIZE_FIELD_ITEMS:
            return settings->tx_Random_Items;
        case RANDOMIZE_TRAINER_MON:
            return settings->tx_Random_Trainer;
        case RANDOMIZE_FIXED_MON:
            return settings->tx_Random_Static;
        case RANDOMIZE_STARTER_AND_GIFT_MON:
            return settings->tx_Random_Starter;
        case RANDOMIZE_ABILITIES:
            return settings->tx_Random_Abilities;
        case RANDOMIZE_MON_TYPES:
            return settings->tx_Random_Type;
        case RANDOMIZE_LEARNSET:
            return settings->tx_Random_Moves;
        case RANDOMIZE_EVOLUTIONS:
            return settings->tx_Random_Evolutions;
        case RANDOMIZE_EVO_METHODS:
            return settings->tx_Random_EvolutionMethods;
        case RANDOMIZE_TYPE_EFFECTIVENESS:
            return settings->tx_Random_TypeEffectiveness;
        case RANDOMIZE_EGG_MON:
            return settings->tx_Random_Static;
        default:
            return FALSE;
    }
}

static inline bool32 IsChaosMode(void)
{
    return gSaveBlock3Ptr->challengeSettings.tx_Random_Chaos;
}

u32 GetRandomizerSeed(void)
{
    return GetTrainerId(gSaveBlock2Ptr->playerTrainerId);
}

// Gen scope filter. When tx_Random_GenScope is set, the randomizer may only roll
// species belonging to a Gen 1-3 family: anything with a Gen 1-3 National Dex
// number, plus every form and every evolution reachable from one. That picks up
// the cross-gen evolutions (Sylveon, Weavile, Magnezone, Mamoswine, Annihilape,
// Clodsire...), the cross-gen pre-evolutions (Munchlax, Happiny, Mantyke, Budew...) by the
// backward sweep below. Families that merely start in a later gen stay out.
#define GEN_SCOPE_MASK_WORDS ((RANDOMIZER_SPECIES_COUNT + 31) / 32)

// Heart and Soul keeps three sorted tables of every species in RAM, 9 KB. A converted hack has no such room: here it is one byte for each species, the group it
// may be exchanged within, made on the heap when it is needed and counted over for every draw.
struct SpeciesTables
{
    u32 genScopeMask[GEN_SCOPE_MASK_WORDS];
    u8 groups[RANDOMIZER_SPECIES_COUNT];
    u8 kind;            // mode and scope they were made for, and 0x80
};

static EWRAM_DATA struct SpeciesTables *sTables = NULL;

#define sGenScopeMask (sTables->genScopeMask)
#define sSpeciesGroups (sTables->groups)

static inline bool32 GenScopeMaskGet(u16 species)
{
    return (sGenScopeMask[species / 32] & (1u << (species & 31))) != 0;
}

// Marks species and everything downstream of it. Never calls IsSpeciesPermitted:
// that would re-enter the mask build. The already-marked check both keeps this
// linear and terminates any evolution cycle.
static void MarkGenScopeFamily(u16 species, u32 stage)
{
    const struct Evolution *evos;
    const u16 *forms;
    u32 i;

    if (species == SPECIES_NONE || species >= RANDOMIZER_SPECIES_COUNT)
        return;
    if (stage > RANDOMIZER_MAX_EVO_STAGES)
        return;
    if (GenScopeMaskGet(species))
        return;
    // GetSpeciesEvolutions() sanitizes its argument and asserts on species that
    // are disabled in this build, so never walk into one. Enabled-but-not-
    // randomizable species (megas and the like) still propagate the family:
    // IsSpeciesPermitted keeps them out of the pool on its own.
    if (!IsSpeciesEnabled(species))
        return;

    sGenScopeMask[species / 32] |= 1u << (species & 31);

    forms = gSpeciesInfo[species].formSpeciesIdTable;
    if (forms != NULL)
    {
        for (i = 0; forms[i] != FORM_SPECIES_END; i++)
            MarkGenScopeFamily(forms[i], stage);
    }

    evos = GetSpeciesEvolutions(species);
    if (evos != NULL)
    {
        for (i = 0; evos[i].method != 0xFFFF; i++)
            MarkGenScopeFamily(evos[i].targetSpecies, stage + 1);
    }
}

static void BuildGenScopeMask(void)
{
    u16 i;
    bool32 changed;

    memset(sGenScopeMask, 0, sizeof(sGenScopeMask));

    for (i = 1; i < RANDOMIZER_SPECIES_COUNT; i++)
    {
        u32 natDexNum = gSpeciesInfo[i].natDexNum;
        if (natDexNum != NATIONAL_DEX_NONE && natDexNum <= NATIONAL_DEX_DEOXYS)
        {
            MarkGenScopeFamily(i, 0);
        }
    }

    // The walk above only follows evolutions forwards, so it never reaches a
    // pre-evolution that was introduced after the family it evolves into --
    // Munchlax has a Gen 4 Dex number but belongs to Snorlax's family. Sweep
    // backwards to a fixed point: anything evolving into a marked species joins
    // it, along with its own forms and evolutions.
    do
    {
        changed = FALSE;
        for (i = 1; i < RANDOMIZER_SPECIES_COUNT; i++)
        {
            const struct Evolution *evos;
            u32 j;

            if (GenScopeMaskGet(i) || !IsSpeciesEnabled(i))
                continue;

            evos = GetSpeciesEvolutions(i);
            if (evos == NULL)
                continue;

            for (j = 0; evos[j].method != 0xFFFF; j++)
            {
                u16 target = evos[j].targetSpecies;
                if (target < RANDOMIZER_SPECIES_COUNT && GenScopeMaskGet(target))
                {
                    MarkGenScopeFamily(i, 0);
                    changed = TRUE;
                    break;
                }
            }
        }
    } while (changed);
}

static inline bool32 IsGenScopeRestricted(void)
{
    return gSaveBlock3Ptr->challengeSettings.tx_Random_GenScope;
}

static bool32 IsSpeciesInGenScope(u16 species)
{
    return !IsGenScopeRestricted() || GenScopeMaskGet(species);
}

static u32 GetRandomizerMode(u32 species)
{
    const struct SpeciesInfo *info = &gSpeciesInfo[species];

    if (sRandomizerModes[species] != MON_RANDOMIZER_NORMAL)
        return sRandomizerModes[species];
    // forms newer than the table
    if (info->isMegaEvolution || info->isPrimalReversion || info->isUltraBurst || info->isGigantamax || info->isTeraForm || info->isTotem)
        return MON_RANDOMIZER_INVALID;
    return MON_RANDOMIZER_NORMAL;
}

// Whether a species can take part in randomization at all. Gates the species
// being *replaced*, so it deliberately ignores the gen scope: a Noivern in a
// trainer party still gets randomized when the pool is restricted to Gen 1-3.
static bool32 IsSpeciesValidForRandomizer(u16 species)
{
    if (species == SPECIES_NONE || species >= RANDOMIZER_SPECIES_COUNT || !IsSpeciesEnabled(species))
        return FALSE;
    if (gSpeciesInfo[species].baseHP == 0)
        return FALSE;
    if (GetRandomizerMode(species) == MON_RANDOMIZER_INVALID)
        return FALSE;

    return TRUE;
}

// Whether a species may be *produced* by randomization. Everything the
// randomizer can roll has to pass this, so the gen scope applies here.
static bool32 IsSpeciesPermitted(u16 species)
{
#if defined(UPC_GRAFT) && UPC_VERSION >= 107        // for the others upc/graft_emerald.py has sorted them
    // Of an author's own, only those with a place of their own in the Pokedex and moves to learn: the rest are other looks of somebody, bosses and the like
    if (species >= SPECIES_EGG && (gSpeciesInfo[species].natDexNum <= NATIONAL_DEX_COUNT || gSpeciesInfo[species].levelUpLearnset == NULL
     || gSpeciesInfo[species].levelUpLearnset[0].move == MOVE_NONE || gSpeciesInfo[species].levelUpLearnset[0].move == LEVEL_UP_MOVE_END))
        return FALSE;
#endif
#if defined(UPC_GRAFT) && UPC_VERSION < 107
    if (gSpeciesInfo[species].isOtherLook)
        return FALSE;
#endif
    return IsSpeciesValidForRandomizer(species) && IsSpeciesInGenScope(species);
};

static enum RandomizerSpeciesMode GetRandomizerSpeciesMode(void)
{
    struct ChallengeSettings *settings = &gSaveBlock3Ptr->challengeSettings;

    if (settings->tx_Random_Similar)
        return MON_EVOLUTION;
    if (settings->tx_Random_IncludeLegendaries)
        return MON_RANDOM;
    return MON_RANDOM_LEGEND_AWARE;
}

// What a species or a starter IS has to come out the same every time it is asked for, or a Pokemon would change its type in the middle of a battle.
static bool32 IsReasonFixed(enum RandomizerReason reason)
{
    switch (reason)
    {
    case RANDOMIZER_REASON_ABILITIES:
    case RANDOMIZER_REASON_SPECIES_TYPE:
    case RANDOMIZER_REASON_TYPE_EFFECTIVENESS:
    case RANDOMIZER_REASON_STARTER_AND_GIFT_MON:
        return TRUE;
    default:
        return FALSE;
    }
}

static struct Sfc32State RandomizerRandSeed(enum RandomizerReason reason, u32 data1, u32 data2)
{
    struct Sfc32State state;
    u32 i;

    if (IsChaosMode() && !IsReasonFixed(reason))
    {
        state.a = Random32();
        state.b = Random32();
        state.c = Random32();
        state.ctr = RANDOMIZER_STREAM;

        for (i = 0; i < 10; i++)
            _SFC32_Next_Stream(&state, RANDOMIZER_STREAM);

        return state;
    }

    {
        const u32 randomizerSeed = GetRandomizerSeed();
        state.a = randomizerSeed + (u32)reason;
        state.b = randomizerSeed ^ data2;
        state.c = data1;
        state.ctr = RANDOMIZER_STREAM;

        for (i = 0; i < 10; i++)
            _SFC32_Next_Stream(&state, RANDOMIZER_STREAM);
    }

    return state;
}


static u32 RandomizerNextRange(struct Sfc32State* state, u32 range)
{
    u32 next_power_of_two, mask, result;
    if (range < 2)
        return 0;
    else if (range == UINT32_MAX)
        return _SFC32_Next_Stream(state, RANDOMIZER_STREAM);

    next_power_of_two = range;
    --next_power_of_two;
    next_power_of_two |= next_power_of_two >> 1;
    next_power_of_two |= next_power_of_two >> 2;
    next_power_of_two |= next_power_of_two >> 4;
    next_power_of_two |= next_power_of_two >> 8;
    ++next_power_of_two;

    mask = next_power_of_two - 1;

    do
    {
        result = _SFC32_Next_Stream(state, RANDOMIZER_STREAM) & mask;
    } while (result >= range);

    return result;
}

static inline bool32 IsItemTMHM(u16 itemId)
{
    return gItemsInfo[itemId].pocket == POCKET_TM_HM;
}

static inline bool32 IsItemHM(u16 itemId)
{
    return itemId >= ITEM_HM01 && IsItemTMHM(itemId);
}

// Something a script of this game looks for in the bag: rolling it into something else could stop the story.
static bool32 IsItemAskedFor(u16 itemId)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sItemsAskedFor); i++)
    {
        if (sItemsAskedFor[i] == itemId)
            return TRUE;
    }
    return FALSE;
}

static inline bool32 IsKeyItem(u16 itemId)
{
    return gItemsInfo[itemId].pocket == POCKET_KEY_ITEMS;
}

static bool32 ShouldRandomizeItem(u16 itemId)
{
    if (itemId == ITEM_NONE || itemId >= ITEMS_COUNT)
        return FALSE;
    return !(IsItemHM(itemId) || IsKeyItem(itemId) || (GetItemImportance(itemId) && !IsItemTMHM(itemId)) || IsItemAskedFor(itemId));
}

u16 RandomizeFoundItem(u16 itemId, u32 mapSeed)
{
    struct Sfc32State state;
    u32 tries;
    u16 result;

    if (!RandomizerFeatureEnabled(RANDOMIZE_FIELD_ITEMS) || !ShouldRandomizeItem(itemId))
        return itemId;

    state = RandomizerRandSeed(RANDOMIZER_REASON_FIELD_ITEM, mapSeed, itemId);

    for (tries = 0; tries < 100; tries++)
    {
        if (IsItemTMHM(itemId))
            result = RandomizerNextRange(&state, NUM_TECHNICAL_MACHINES) + ITEM_TM01;
        else
            result = sRandomizerItemWhitelist[RandomizerNextRange(&state, ITEM_WHITELIST_SIZE)];
        if (ShouldRandomizeItem(result) && IsItemTMHM(result) == IsItemTMHM(itemId))
            return result;
    }
    return itemId;
}

static u32 GetItemSeed(u32 localId)
{
    return ((u32)gSaveBlock1Ptr->location.mapGroup) << 16 | ((u32)(u8)gSaveBlock1Ptr->location.mapNum) << 8 | (localId & 0xFF);
}

// An item ball
void UpcRandomizeFoundItem(struct ScriptContext *ctx)
{
    gSpecialVar_0x8000 = RandomizeFoundItem(gSpecialVar_0x8000, GetItemSeed(gSpecialVar_LastTalked));
}

// A hidden item. VAR_0x8004 is its flag, which no other hidden item has.
void UpcRandomizeHiddenItem(struct ScriptContext *ctx)
{
    gSpecialVar_0x8005 = RandomizeFoundItem(gSpecialVar_0x8005, GetItemSeed(0) ^ (u32)gSpecialVar_0x8004 << 8);
}

// What somebody hands over. The first Poke Balls stay Poke Balls, or nobody could catch anything.
void UpcRandomizeGivenItem(struct ScriptContext *ctx)
{
    if (GetItemPocket(gSpecialVar_0x8000) == POCKET_POKE_BALLS && !UpcHasAnyBall())
        return;
    gSpecialVar_0x8000 = RandomizeFoundItem(gSpecialVar_0x8000, GetItemSeed(gSpecialVar_LastTalked));
}

static bool32 IsRandomizerLegendary(u16 species)
{
    return gSpeciesInfo[species].isRestrictedLegendary
        || gSpeciesInfo[species].isSubLegendary
        || gSpeciesInfo[species].isMythical
        || gSpeciesInfo[species].isUltraBeast;
}

#define GROUP_INVALID 0xFF
#define EVO_GROUP_LEGENDARY 0x81
#define EVO_GROUP_NO_EVO (RANDOMIZER_MAX_EVO_STAGES + 1)
#define GROUP_UNSET 0xFE

static void MarkEvolutions(u16 species, u32 stage)
{
    const struct Evolution *evos;
    u32 i;

    if (stage == RANDOMIZER_MAX_EVO_STAGES || !IsSpeciesPermitted(species))
        return;
    if (sSpeciesGroups[species] < GROUP_UNSET && sSpeciesGroups[species] >= stage && sSpeciesGroups[species] <= RANDOMIZER_MAX_EVO_STAGES)
        return;                                         // known already, and at least as far along
    sSpeciesGroups[species] = stage;

    evos = GetSpeciesEvolutions(species);
    for (i = 0; evos != NULL && evos[i].method != EVOLUTIONS_END; i++)
        MarkEvolutions(SanitizeSpeciesId(evos[i].targetSpecies), stage + 1);
}

static void FillSpeciesGroupsEvolution(void)
{
    u32 i;

    // a baby counts as the start of a line, and so does the species it grows into
    for (i = 0; i < ARRAY_COUNT(sPreevolutionBabyMons); i++)
    {
        if (IsSpeciesPermitted(sPreevolutionBabyMons[i]))
            sSpeciesGroups[sPreevolutionBabyMons[i]] = 0;
    }

    for (i = 0; i < RANDOMIZER_SPECIES_COUNT; i++)
    {
        const struct Evolution *evos;

        if (!IsSpeciesPermitted(i))
            continue;
        if (IsRandomizerLegendary(i))
        {
            sSpeciesGroups[i] = EVO_GROUP_LEGENDARY;
            continue;
        }
        evos = GetSpeciesEvolutions(i);
        if (evos == NULL || evos->method == EVOLUTIONS_END)
        {
            if (sSpeciesGroups[i] == GROUP_UNSET)
                sSpeciesGroups[i] = EVO_GROUP_NO_EVO;
        }
        else if (sSpeciesGroups[i] == GROUP_UNSET)
        {
            MarkEvolutions(i, 0);
        }
    }
}

void RandomizerFreeTables(void)
{
    TRY_FREE_AND_SET_NULL(sTables);
}

// FALSE: there is no room now. Whoever finishes a draw gives it back with RandomizerFreeTables.
static bool32 BuildSpeciesGroups(enum RandomizerSpeciesMode mode)
{
    u32 i, kind = 0x80 | (IsGenScopeRestricted() ? 0x40 : 0) | mode;

    if (sTables == NULL)
    {
        sTables = AllocZeroed(sizeof(*sTables));
        if (sTables == NULL)
            return FALSE;
        if (IsGenScopeRestricted())
            BuildGenScopeMask();
    }
    if (sTables->kind == kind)
        return TRUE;

    for (i = 0; i < RANDOMIZER_SPECIES_COUNT; i++)
        sSpeciesGroups[i] = IsSpeciesPermitted(i) ? GROUP_UNSET : GROUP_INVALID;

    if (mode == MON_EVOLUTION)
    {
        FillSpeciesGroupsEvolution();
    }
    else
    {
        for (i = 0; i < RANDOMIZER_SPECIES_COUNT; i++)
        {
            if (sSpeciesGroups[i] == GROUP_UNSET)
                sSpeciesGroups[i] = mode == MON_RANDOM_LEGEND_AWARE ? IsRandomizerLegendary(i) : 0;
        }
    }
    sTables->kind = kind;
    return TRUE;
}

// One of the species of a group, or of all of them
static u16 PickFromGroup(struct Sfc32State *state, u32 group)
{
    u32 i, n = 0;

    for (i = 1; i < RANDOMIZER_SPECIES_COUNT; i++)
    {
        if (sSpeciesGroups[i] == group || (group == GROUP_UNSET && sSpeciesGroups[i] != GROUP_INVALID))
            n++;
    }
    if (n == 0)
        return SPECIES_NONE;
    n = RandomizerNextRange(state, n);
    for (i = 1; i < RANDOMIZER_SPECIES_COUNT; i++)
    {
        if ((sSpeciesGroups[i] == group || (group == GROUP_UNSET && sSpeciesGroups[i] != GROUP_INVALID)) && n-- == 0)
            return i;
    }
    return SPECIES_NONE;
}

static u16 RandomizeMonFromSeed(struct Sfc32State *state, u16 species)
{
    u32 group;
    u16 result;

    if (!IsSpeciesValidForRandomizer(species))
        return species;

    if (!BuildSpeciesGroups(GetRandomizerSpeciesMode()))
        return species;
    group = sSpeciesGroups[species];
#if defined(UPC_GRAFT) && UPC_VERSION >= 107
    if (group == GROUP_INVALID && species >= SPECIES_EGG)       // an author's version of somebody stands where that one does
    {
        u32 i;
        for (i = 1; i < SPECIES_EGG && group == GROUP_INVALID; i++)
        {
            if (gSpeciesInfo[i].natDexNum == gSpeciesInfo[species].natDexNum)
                group = sSpeciesGroups[i];
        }
    }
#endif
    // With a restricted gen scope the species being replaced can itself sit
    // outside the pool, so it has no group to be matched against. Draw from
    // the entire in-scope pool instead of leaving it unrandomized.
    if (group == GROUP_INVALID)
        group = GROUP_UNSET;
    result = PickFromGroup(state, group);
    return result == SPECIES_NONE ? species : result;
}

static u16 KeepIfThere(u16 form, u16 baseSpecies)
{
    return IsSpeciesEnabled(form) && !gSpeciesInfo[form].isTotem && !gSpeciesInfo[form].isGigantamax && !gSpeciesInfo[form].isMegaEvolution ? form : baseSpecies;
}

static u16 ChooseRandomForm(struct Sfc32State *state, const u16 baseSpecies)
{
    const u16 *formsTable = gSpeciesInfo[baseSpecies].formSpeciesIdTable;
    if (formsTable)
    {
        u32 formCount = 0;
        while (formsTable[formCount] != FORM_SPECIES_END)
        {
            formCount++;
        }
        return KeepIfThere(formsTable[RandomizerNextRange(state, formCount)], baseSpecies);
    }

    return baseSpecies;
}

#if defined(UPC_GRAFT) && UPC_VERSION < 107
#define ChooseFormSpecial(state, species) (species)
#else
static u16 GetFormFromRareFormInfo(struct Sfc32State *state, const struct RandomizerRareFormInfo *info)
{
    if (RandomizerNextRange(state, info->inverseRareFormChance) > 0)
        return info->commonForm;
    else
        return info->rareForm;
}

#define RANDOM_FROM_ARRAY(arr)  (arr[RandomizerNextRange(state, ARRAY_COUNT(arr))])
#define RARE_FORM(infoStruct)   (GetFormFromRareFormInfo(state, &infoStruct))
static u16 ChooseFormSpecial(struct Sfc32State *state, const u16 baseSpecies)
{
    switch (baseSpecies) {
        case SPECIES_FLOETTE:
            return RANDOM_FROM_ARRAY(sFloetteFormChoices);
        case SPECIES_TAUROS_PALDEA_COMBAT:
            return RANDOM_FROM_ARRAY(sPaldeanTaurosFormChoices);
        case SPECIES_MINIOR:
            return RANDOM_FROM_ARRAY(sMiniorFormChoices);
        case SPECIES_MAUSHOLD:
            return RARE_FORM(sMausholdRareFormInfo);
        case SPECIES_SINISTEA:
            return RARE_FORM(sSinisteaRareFormInfo);
        case SPECIES_SINISTCHA:
            return RARE_FORM(sSinistchaRareFormInfo);
        case SPECIES_POLTEAGEIST:
            return RARE_FORM(sPolteageistRareFormInfo);
        case SPECIES_DUDUNSPARCE:
            return RARE_FORM(sDudunsparceRareFormInfo);
        default:
            return baseSpecies;
    }

}
#undef RANDOM_FROM_ARRAY
#undef RARE_FORM
#endif

static u16 RandomizeMonAndKeepTables(enum RandomizerReason reason, u32 seed, u16 species)
{
    u16 resultSpecies;
    struct Sfc32State state;

    if (!IsSpeciesValidForRandomizer(species))
        return species;

    state = RandomizerRandSeed(reason, seed, species);
    resultSpecies = RandomizeMonFromSeed(&state, species);

    switch (GetRandomizerMode(resultSpecies))
    {
        case MON_RANDOMIZER_RANDOM_FORM:
            return ChooseRandomForm(&state, resultSpecies);
        case MON_RANDOMIZER_SPECIAL_FORM:
            return KeepIfThere(ChooseFormSpecial(&state, resultSpecies), resultSpecies);
        case MON_RANDOMIZER_NORMAL:
        default:
            return resultSpecies;
    }
}

static u16 RandomizeMon(enum RandomizerReason reason, u32 seed, u16 species)
{
    species = RandomizeMonAndKeepTables(reason, seed, species);
    RandomizerFreeTables();
    return species;
}

u16 RandomizeWildEncounter(u16 species, u32 area, u32 slot)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_WILD_MON))
    {
        u32 seed;
        if (gSaveBlock3Ptr->challengeSettings.tx_Random_MapBased)
            seed = GetRandomizerSeed() ^ ((u32)gSaveBlock1Ptr->location.mapGroup << 24 | (u32)(u8)gSaveBlock1Ptr->location.mapNum << 16 | area << 8 | slot);
        else
            seed = Random32();
        return RandomizeMon(RANDOMIZER_REASON_WILD_ENCOUNTER, seed, species);
    }

    return species;
}

// For a whole party in a row: UpcRules_TrainerParty frees the tables
u16 RandomizeTrainerMon(u32 trainerSeed, u32 slot, u32 totalMons, u16 species)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_TRAINER_MON))
        return RandomizeMonAndKeepTables(RANDOMIZER_REASON_TRAINER_PARTY, trainerSeed << 16 ^ totalMons << 8 ^ slot, species);

    return species;
}

// A Pokemon that waits on the map. It keeps its looks there: only the battle knows.
u16 RandomizeFixedEncounterMon(u16 species)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_FIXED_MON) && gMapHeader.regionMapSectionId != MAPSEC_POKEMON_TOWER)       // that ghost has a name in the story
        return RandomizeMon(RANDOMIZER_REASON_FIXED_ENCOUNTER, GetItemSeed(gSpecialVar_LastTalked), species);

    return species;
}

u16 RandomizeEggMon(u16 species)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_EGG_MON))
        return RandomizeMon(RANDOMIZER_REASON_EGG, GetRandomizerSeed() ^ species, species);

    return species;
}

static s32 GetGiftNumber(u16 species)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sGiftMons) && sGiftMons[i] != SPECIES_NONE; i++)
    {
        if (sGiftMons[i] == species)
            return i;
    }
    return -1;
}

// The first in a line that the One Type challenge allows
static u16 PickOfAllowedType(struct Sfc32State *state)
{
    u32 tries;

    if (!BuildSpeciesGroups(MON_EVOLUTION))
        return SPECIES_NONE;
    for (tries = 0; tries < 300; tries++)
    {
        u16 species = PickFromGroup(state, tries < 200 ? 0 : GROUP_UNSET);
        if (species != SPECIES_NONE && DoesSpeciesPassOneTypeChallenge(species))
            return species;
    }
    return SPECIES_NONE;
}

// Starters and presents. The same species always becomes the same other one, so what is shown before you choose is what you get; and no two become the same.
u16 RandomizeStarterAndGiftMon(u16 species)
{
    s32 number = GetGiftNumber(species);
    bool32 random = RandomizerFeatureEnabled(RANDOMIZE_STARTER_AND_GIFT_MON);
    u16 done[16];
    s32 i, j, tries, first;

    if (number < 0 || (!random && !IsOneTypeChallengeActive()))
        return species;

    // only the neighbours in the list are kept apart: the three on a table stand next to each other there
    first = number - number % ARRAY_COUNT(done);
    for (i = first; i <= number; i++)
    {
        struct Sfc32State state = RandomizerRandSeed(RANDOMIZER_REASON_STARTER_AND_GIFT_MON, sGiftMons[i], i);

        for (tries = 0; tries < 20; tries++)
        {
            u16 result = sGiftMons[i];

            if (random)
                result = RandomizeMonFromSeed(&state, result);
            if (IsOneTypeChallengeActive() && !DoesSpeciesPassOneTypeChallenge(result))
                result = PickOfAllowedType(&state);
            if (result == SPECIES_NONE)
                result = sGiftMons[i];
            done[i - first] = result;
            for (j = first; j < i && done[j - first] != result; j++)
                ;
            if (j == i)
                break;
        }
    }
    RandomizerFreeTables();
    return done[number - first];
}

// What a script shows or names. Only a species it writes out, or keeps in a variable of the save: the others were read off a real Pokemon.
u16 UpcScriptSpecies(u32 raw, u16 species)
{
    if (raw >= SPECIAL_VARS_START)
        return species;
    return RandomizeStarterAndGiftMon(species);
}

static bool32 IsAbilityIllegal(u16 ability)
{
    if (ability == ABILITY_NONE || ability == ABILITY_WONDER_GUARD)
        return TRUE;
    return FALSE;
}

// Abilities are randomized per (species, ability slot), but a species' empty or
// duplicate slots must not turn into extra distinct abilities: Ability Capsule,
// Ability Patch and the Pokedex all decide how many abilities a species has from
// the base data. Collapse such slots onto the slot the base data actually uses so
// a randomized species keeps the same ability count as it has in vanilla.
static u8 GetEffectiveAbilitySlot(u16 species, u8 abilityNum)
{
    u32 i;

    if (abilityNum < NUM_ABILITY_SLOTS && GetSpeciesAbility(species, abilityNum) != ABILITY_NONE)
    {
        // Matches the Ability Capsule check: a second ability identical to the
        // first is not a separate ability.
        if (abilityNum == 1 && GetSpeciesAbility(species, 1) == GetSpeciesAbility(species, 0))
            return 0;
        return abilityNum;
    }

    // Empty slot: mirror the fallback order GetAbilityBySpecies uses, so the
    // randomized ability lands on the slot the base data actually resolves to.
    if (abilityNum >= NUM_NORMAL_ABILITY_SLOTS)
    {
        for (i = NUM_NORMAL_ABILITY_SLOTS; i < NUM_ABILITY_SLOTS; i++)
        {
            if (GetSpeciesAbility(species, i) != ABILITY_NONE)
                return i;
        }
    }

    for (i = 0; i < NUM_ABILITY_SLOTS; i++)
    {
        if (GetSpeciesAbility(species, i) != ABILITY_NONE)
            return i;
    }

    return 0;
}

u16 RandomizeAbility(u16 species, u8 abilityNum, u16 originalAbility)
{
    if (RandomizerFeatureEnabled(RANDOMIZE_ABILITIES) && originalAbility != ABILITY_NONE)
    {
        struct Sfc32State state;
        u16 result;
        u32 seed;

        abilityNum = GetEffectiveAbilitySlot(species, abilityNum);

        seed = ((u32)species) << 8;
        seed |= abilityNum;

        state = RandomizerRandSeed(RANDOMIZER_REASON_ABILITIES, seed, species);

        do
        {
            result = sRandomizerAbilityWhitelist[RandomizerNextRange(&state, ABILITY_WHITELIST_SIZE)];
        } while(IsAbilityIllegal(result));

        return result;
    }

    return originalAbility;
}

static bool32 IsMoveInvalid(u32 move)
{
    switch (move)
    {
    case MOVE_NONE:
    case MOVE_STRUGGLE:
#if !defined(UPC_GRAFT) || UPC_VERSION >= 107
    case MOVE_BLAZING_TORQUE:
    case MOVE_WICKED_TORQUE:
    case MOVE_NOXIOUS_TORQUE:
    case MOVE_COMBAT_TORQUE:
    case MOVE_MAGICAL_TORQUE:
#endif
        return TRUE;
    default:
        return GetMovePP(move) == 0;
    }
}

u16 RandomizeMove(u16 move, u16 species)
{
    struct Sfc32State state;
    u32 tries;
    u16 result;

    if (move == MOVE_NONE || !RandomizerFeatureEnabled(RANDOMIZE_LEARNSET))
        return move;

    state = RandomizerRandSeed(RANDOMIZER_REASON_LEARNSET, (u32)move + species, species);
    for (tries = 0; tries < 200; tries++)
    {
        result = RandomizerNextRange(&state, MOVES_COUNT - 1) + 1;
        if (!IsMoveInvalid(result))
            return result;
    }
    return move;
}

// The first move of a Pokemon has to do damage, or nobody could win a battle with the first one.
u16 UpcRandomAttack(u16 move, u16 species)
{
    struct Sfc32State state = RandomizerRandSeed(RANDOMIZER_REASON_LEARNSET, (u32)move ^ 0x5A5A0000, species);
    u32 tries;

    for (tries = 0; tries < 400; tries++)
    {
        u32 result = RandomizerNextRange(&state, MOVES_COUNT - 1) + 1;
        if (!IsMoveInvalid(result) && GetMovePower(result) > 1)
            return result;
    }
    return MOVE_TACKLE;
}

// Whose TMs a species can learn. A list of TMs asks this for each of them, so the last answer is kept.
u16 RandomizeTeachable(u16 species)
{
    static EWRAM_DATA u32 sAskedWith = 0;
    static EWRAM_DATA u16 sAskedFor = SPECIES_NONE;
    static EWRAM_DATA u16 sAnswer = SPECIES_NONE;
    const u32 with = GetRandomizerSeed() ^ GetRandomizerSpeciesMode() << 8 ^ IsGenScopeRestricted();

    if (!RandomizerFeatureEnabled(RANDOMIZE_LEARNSET) || !IsSpeciesValidForRandomizer(species))
        return species;
    if (sAskedFor == species && sAskedWith == with)
        return sAnswer;
    // never chaos: the answer has to be the same in the bag and in the party
    {
        struct Sfc32State state;
        u32 i;
        const u32 seed = GetRandomizerSeed();

        state.a = seed + RANDOMIZER_REASON_LEARNSET;
        state.b = seed ^ species;
        state.c = species;
        state.ctr = RANDOMIZER_STREAM;
        for (i = 0; i < 10; i++)
            _SFC32_Next_Stream(&state, RANDOMIZER_STREAM);
        sAskedWith = with;
        sAskedFor = species;
        sAnswer = RandomizeMonFromSeed(&state, species);
        RandomizerFreeTables();
        return sAnswer;
    }
}

u16 RandomizeEvolution(u16 targetSpecies, u16 originalSpecies)
{
    struct Sfc32State state;
    u16 result;

    if (targetSpecies == SPECIES_NONE || !RandomizerFeatureEnabled(RANDOMIZE_EVOLUTIONS))
        return targetSpecies;

    if (!BuildSpeciesGroups(GetRandomizerSpeciesMode()))
        return targetSpecies;
    state = RandomizerRandSeed(RANDOMIZER_REASON_EVOLUTION, (u32)targetSpecies + originalSpecies, originalSpecies);
    result = PickFromGroup(&state, GROUP_UNSET);
    RandomizerFreeTables();
    return result == SPECIES_NONE ? targetSpecies : result;
}

// Whose evolutions a species has
u16 RandomizeEvoMethod(u16 species)
{
    struct Sfc32State state;
    u16 result;

    if (species == SPECIES_NONE || !RandomizerFeatureEnabled(RANDOMIZE_EVO_METHODS))
        return species;

    if (!BuildSpeciesGroups(GetRandomizerSpeciesMode()))
        return species;
    state = RandomizerRandSeed(RANDOMIZER_REASON_EVO_METHOD, species, species);
    result = PickFromGroup(&state, GROUP_UNSET);
    RandomizerFreeTables();
    return result == SPECIES_NONE ? species : result;
}

enum Type RandomizeMonType(u16 species, u32 slot)
{
    struct Sfc32State state;
    u32 type;

    if (gSpeciesInfo[species].types[0] == gSpeciesInfo[species].types[1])       // one type stays one type
        slot = 0;
    state = RandomizerRandSeed(RANDOMIZER_REASON_SPECIES_TYPE, species, slot);
    do {
        type = RandomizerNextRange(&state, NUMBER_OF_MON_TYPES);
    } while (type == TYPE_NONE || type == TYPE_MYSTERY || type == TYPE_STELLAR);
    return type;
}

static const u8 sShuffleableTypes[] =
{
    TYPE_NORMAL,
    TYPE_FIGHTING,
    TYPE_FLYING,
    TYPE_POISON,
    TYPE_GROUND,
    TYPE_ROCK,
    TYPE_BUG,
    TYPE_GHOST,
    TYPE_STEEL,
    TYPE_FIRE,
    TYPE_WATER,
    TYPE_GRASS,
    TYPE_ELECTRIC,
    TYPE_PSYCHIC,
    TYPE_ICE,
    TYPE_DRAGON,
    TYPE_DARK,
    TYPE_FAIRY,
};

#define NUM_SHUFFLEABLE_TYPES ARRAY_COUNT(sShuffleableTypes)

enum Type RandomizeType(enum Type type)
{
    u8 shuffled[NUM_SHUFFLEABLE_TYPES];
    u8 i, j, temp;
    struct Sfc32State state;

    if (!RandomizerFeatureEnabled(RANDOMIZE_TYPE_EFFECTIVENESS) || type == TYPE_NONE || type == TYPE_MYSTERY || type == TYPE_STELLAR)
        return type;

    state = RandomizerRandSeed(RANDOMIZER_REASON_TYPE_EFFECTIVENESS, 0, 0);

    for (i = 0; i < NUM_SHUFFLEABLE_TYPES; i++)
        shuffled[i] = sShuffleableTypes[i];

    for (i = NUM_SHUFFLEABLE_TYPES - 1; i > 0; i--)
    {
        j = RandomizerNextRange(&state, i + 1);
        temp = shuffled[j];
        shuffled[j] = shuffled[i];
        shuffled[i] = temp;
    }

    for (i = 0; i < NUM_SHUFFLEABLE_TYPES; i++)
    {
        if (sShuffleableTypes[i] == (u8)type)
            return shuffled[i];
    }

    return type;
}
