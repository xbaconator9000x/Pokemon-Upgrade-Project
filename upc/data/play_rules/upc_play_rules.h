#ifndef GUARD_UPC_PLAY_RULES_H
#define GUARD_UPC_PLAY_RULES_H

// The play rules of an upgraded game: randomizer, Nuzlocke, difficulty and challenges. Ported from Pokemon Heart and Soul
// (PokemonHnS-Development/pokehns-expansion), which has them from TheXaman's tx_randomizer_and_challenges.
// The settings are struct ChallengeSettings in SaveBlock3. All zero is the game as it is.

#include "constants/items.h"

struct ScriptContext;
struct TrainerMon;
struct Trainer;

enum RandomizerFeature
{
    RANDOMIZE_WILD_MON,
    RANDOMIZE_TRAINER_MON,
    RANDOMIZE_FIELD_ITEMS,
    RANDOMIZE_MON_TYPES,
    RANDOMIZE_LEARNSET,
    RANDOMIZE_FIXED_MON,
    RANDOMIZE_STARTER_AND_GIFT_MON,
    RANDOMIZE_EGG_MON,
    RANDOMIZE_ABILITIES,
    RANDOMIZE_EVOLUTIONS,
    RANDOMIZE_EVO_METHODS,
    RANDOMIZE_TYPE_EFFECTIVENESS,
};

enum
{
    UPC_BALL_OK,
    UPC_BALL_ONE_TYPE,
    UPC_BALL_ZONE,
    UPC_BALL_SPECIES,
};

// src/upc_randomizer.c
bool32 RandomizerFeatureEnabled(enum RandomizerFeature feature);
u32 GetRandomizerSeed(void);
void RandomizerFreeTables(void);
u16 RandomizeFoundItem(u16 itemId, u32 mapSeed);
u16 RandomizeWildEncounter(u16 species, u32 area, u32 slot);
u16 RandomizeTrainerMon(u32 trainerSeed, u32 slot, u32 totalMons, u16 species);
u16 RandomizeFixedEncounterMon(u16 species);
u16 RandomizeEggMon(u16 species);
u16 RandomizeStarterAndGiftMon(u16 species);
u16 UpcScriptSpecies(u32 raw, u16 species);
u16 RandomizeAbility(u16 species, u8 abilityNum, u16 originalAbility);
u16 RandomizeMove(u16 move, u16 species);
u16 UpcRandomAttack(u16 move, u16 species);
u16 RandomizeTeachable(u16 species);
u16 RandomizeEvolution(u16 targetSpecies, u16 originalSpecies);
u16 RandomizeEvoMethod(u16 species);
enum Type RandomizeMonType(u16 species, u32 slot);
enum Type RandomizeType(enum Type type);

// src/upc_play_rules.c
bool32 UpcHasAnyBall(void);
bool32 IsNuzlockeActive(void);              // any of the three
bool32 IsNuzlockeCatchRuleActive(void);     // one catch for each area
bool32 IsNuzlockeNicknamingActive(void);
bool32 NuzlockeFlagGet(u32 mapsec);
void NuzlockeFlagSet(u32 mapsec);
void NuzlockeDeleteFaintedPartyPokemon(void);
bool32 IsBoxMonNuzlockeDead(struct BoxPokemon *boxMon);
void UpcRules_BattleStart(void);
void UpcRules_BattleEnd(void);
void UpcRules_MirrorParty(void);
u32 UpcRules_BallState(void);
bool32 UpcRules_WhiteOutEndsGame(void);
void UpcRules_EggHatched(void);
bool32 UpcRules_EggMayHatch(void);
u32 GetMaxPartySize(void);
u32 UpcRules_ScriptPartyCount(void);
u32 GetBaseStatEqualizerValue(void);
u32 UpcRules_LevelCap(void);                // 0: no cap from the rules
void UpcRules_TrainerParty(struct Pokemon *party, u32 count);
const struct TrainerMon *UpcRules_TrainerMon(const struct TrainerMon *mon, struct TrainerMon *copy, const struct Trainer *trainer, u32 slot, u32 count);
bool32 UpcRules_SetPlayerIVs(struct BoxPokemon *boxMon);
u32 UpcRules_ShinyOdds(void);
u32 UpcRules_PoisonGen(void);
bool32 IsOneTypeChallengeActive(void);
bool32 DoesSpeciesPassOneTypeChallenge(u16 species);
u32 UpcRules_EvoLimitReached(u16 species);
u32 UpcRules_PriceMultiplier(void);
bool32 UpcRules_NoEVs(void);
bool32 UpcRules_HmHelp(u16 move);
s32 UpcRules_ApplyExpMultiplier(s32 exp);
void UpcScriptHealParty(void);
bool32 UpcRules_SplitByType(bool32 gameDoes);
bool32 UpcRules_Sturdy(bool32 gameDoes);
bool32 UpcRules_NoRecharge(bool32 gameDoes);
u32 UpcRules_SynchronizeMode(void);         // 0: the game's
u32 UpcRules_SitrusHeal(u32 item, u32 maxHP, u32 heal);
enum Type UpcRules_SpeciesType(u16 species, u32 slot, enum Type type);
enum Type UpcRules_MoveType(u16 move, enum Type type);

// src/upc_play_rules_menu.c
void CB2_UpcPlayRulesNewGame(void);         // the screen before a new game; goes on to CB2_NewGame
void UpcPlayRules_Store(void);              // after NewGameInitData has cleared the save
void UpcPlayRules_AllowInOptions(void);     // the options were opened from inside the game
bool32 UpcPlayRules_InOptions(void);
bool32 UpcPlayRules_OpenPressed(void);      // SELECT on the options screen
void UpcPlayRules_LeaveOptions(void);       // instead of going back to where the options came from

#endif // GUARD_UPC_PLAY_RULES_H
