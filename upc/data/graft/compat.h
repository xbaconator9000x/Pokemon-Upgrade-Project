// The rules inside a finished game that was built from pokeemerald-expansion 1.7 to 1.18 (UPC_VERSION: 107 to 118): what the engine of the converter calls differently,
// and where the rules keep themselves. Included ahead of everything
#ifndef UPC_FAKE_H
#define UPC_FAKE_H
#define UPC_PLACE_MASK 0x1FF     // up to 512 places
#include "global.h"
#include "sprite.h"
#include "main.h"
#include "constants/abilities.h"
#include "constants/battle.h"
#include "constants/species.h"
#include "challenge_settings.h"
#include "pokemon.h"
#include "region_map.h"
#include "overworld.h"
#include "item.h"
#include "upc_rom.h"
struct UpcSave { u8 pad[4]; struct ChallengeSettings challengeSettings; };
#undef gSaveBlock3Ptr
#define gSaveBlock3Ptr ((struct UpcSave *)(UPC_RAM - 4))
#define GetCurrentRegionMapSectionId() UpcPlace()
u32 UpcPlace(void);
void UpcPlayRules_OpenFromGraft(void);
#define nuzlockeDead UPC_SPARE_BIT
#if UPC_VERSION < 107       // 100: a game made from pret's Emerald. What the rules ask about species, moves and types is read from its tables by upc/graft_emerald.py
#include "battle.h"
#include "battle_anim.h"
#include "characters.h"
#include "data.h"
#include "event_data.h"
#include "constants/region_map_sections.h"
struct UpcSpecies
{
    u16 natDexNum;
    u16 preEvolution;
    u16 abilities[3];
    u8 baseHP;
    u8 types[2];
    u16 enabled:1;
    u16 isLegendary:1;
    u16 isMythical:1;
    u16 isUltraBeast:1;
    u16 isParadoxForm:1;
    u16 isMegaEvolution:1;
    u16 isPrimalReversion:1;
    u16 isUltraBurst:1;
    u16 isGigantamax:1;
    u16 isOtherLook:1;      // has the name of one before it
    const u16 *formSpeciesIdTable;
    const struct UpcLevelUpMove *levelUpLearnset;
    const struct Evolution *evolutions;
};
struct UpcLevelUpMove { u16 move; u16 level; };
struct UpcMove { u8 power; u8 pp; };
extern const struct UpcSpecies gUpcSpecies[];
extern const struct UpcMove gUpcMoves[];
#define gHelpSystemEnabled sUpcNoHelp
static bool8 __attribute__((unused)) sUpcNoHelp;
#define SpeciesInfo UpcSpecies
#define LevelUpMove UpcLevelUpMove
#ifndef TYPE_FAIRY
#define TYPE_FAIRY 18        // where everybody who adds it puts it
#endif
#define gSpeciesInfo gUpcSpecies
#define LEVEL_UP_MOVE_END 0xFFFF
#define EVOLUTIONS_END 0xFFFF
#define FORM_SPECIES_END 0xFFFF
#define NUM_ABILITY_SLOTS 3
#define NUM_NORMAL_ABILITY_SLOTS 2
#define GetSpeciesLevelUpLearnset(species) (gUpcSpecies[species].levelUpLearnset)
#define GetSpeciesEvolutions(species) (gUpcSpecies[species].evolutions)
#define GetSpeciesPreEvolution(species) (gUpcSpecies[species].preEvolution)
#define SanitizeSpeciesId(species) ((species) < UPC_NUM_SPECIES ? (species) : 0)
#define IsSpeciesEnabled(species) (gUpcSpecies[species].enabled)
#undef MOVES_COUNT
#define MOVES_COUNT UPC_NUM_MOVES
#define GetMovePP(move) (gUpcMoves[move].pp)
#define GetMovePower(move) (gUpcMoves[move].power)
#define COMPOUND_STRING(...) (const u8[]) _(__VA_ARGS__)
#define OW_POISON_DAMAGE 0
#define GEN_3 3
#define GEN_4 4
#define GEN_5 5
u8 CopyMonToPC(struct Pokemon *mon);
#endif
#if UPC_VERSION < 116
#define B_TRAINER_PLAYER 0
#define B_TRAINER_OPPONENT_A 1
#define B_TRAINER_PARTNER 2
extern struct Pokemon *const gUpcParties[];
#define gParties gUpcParties
#define gPartiesCount (&gPlayerPartyCount)
#else
#undef gPlayerParty
#undef gEnemyParty
#undef gPlayerPartyCount
#define gPlayerParty gParties[B_TRAINER_PLAYER]
#define gEnemyParty gParties[B_TRAINER_OPPONENT_A]
#define gPlayerPartyCount gPartiesCount[B_TRAINER_PLAYER]
#endif
#if UPC_VERSION < 115
#define BATTLE_TYPE_CATCH_TUTORIAL BATTLE_TYPE_WALLY_TUTORIAL
#define isRestrictedLegendary isLegendary
#define isSubLegendary isParadox
#endif
#if UPC_VERSION < 107
#undef gBattleHistory
#endif
#if UPC_VERSION < 109
#define isParadox isParadoxForm
#endif
#ifndef BATTLE_TYPE_GHOST
#define BATTLE_TYPE_GHOST 0
#endif
#ifndef gBattleHistory
#if UPC_VERSION < 112
#define gBattleHistory BATTLE_HISTORY
#endif
#endif
#if UPC_VERSION < 109       // no Stellar type, no Tera forms; Normal is 0 and None 255
#define TYPE_STELLAR 0xFE
#ifndef UPC_TYPE
#define UPC_TYPE(kept) ((kept) - 1)      // the rules keep them as later versions number them
#endif
#define isTeraForm isMegaEvolution
#endif
#if !__has_include("constants/characters.h")       // where it was up to 1.9.3
#include "characters.h"
#endif
#if UPC_VERSION < 108       // moves lie in an array of their own shape
#define gMovesInfo gBattleMoves
#define gItemsInfo gItems
#define isTotem isGigantamax
#if UPC_VERSION >= 107
struct UpcTypeName { u8 name[TYPE_NAME_LENGTH + 1]; };
#include "battle_main.h"
#define gTypesInfo ((const struct UpcTypeName *)gTypeNames)
#else
#include "battle_main.h"
struct UpcTypeName { u8 name[TYPE_NAME_LENGTH + 1]; };
#define gTypesInfo ((const struct UpcTypeName *)gTypeNames)
#endif
struct Sfc32State { u32 a; u32 b; u32 c; u32 ctr; };
#endif
#if UPC_VERSION < 111 && !defined(GetMovePP)
#define GetMovePP(move) (gMovesInfo[move].pp)
#define GetMovePower(move) (gMovesInfo[move].power)
#endif
#if UPC_VERSION < 113
#define GetSpeciesType(species, slot) (gSpeciesInfo[species].types[slot])
#endif
#if UPC_VERSION < 113
#define GetBagItemId BagGetItemIdByPocketPosition
#define GetSpeciesAbility(species, slot) (gSpeciesInfo[species].abilities[slot])
#endif
#if UPC_VERSION < 112 && !defined(IsOnPlayerSide)
#include "battle.h"
#define IsOnPlayerSide(battler) (GetBattlerSide(battler) == B_SIDE_PLAYER)
#endif
#if UPC_VERSION >= 116
#include "battle.h"
#define BATTLE_OPPOSITE GetOppositeBattler
#endif
#if UPC_VERSION == 108 || UPC_VERSION == 109 || UPC_VERSION == 110
#define GetItemEffect ItemId_GetEffect
#endif
#if UPC_VERSION < 108
#include "party_menu.h"
#include "random.h"
void HealPokemon(struct Pokemon *mon);      // graft.c has it
#endif
#if UPC_VERSION < 111 && UPC_VERSION >= 107       // the names these had
#define GetItemPocket ItemId_GetPocket
#define GetItemPrice ItemId_GetPrice
#define GetItemImportance ItemId_GetImportance
#endif
#ifndef MAPSEC_POKEMON_TOWER
#define MAPSEC_POKEMON_TOWER 0xFFFF
#endif
#undef NUM_SPECIES
#define NUM_SPECIES UPC_NUM_SPECIES
#endif
