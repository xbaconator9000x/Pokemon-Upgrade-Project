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
#define UPC_TYPE(kept) ((kept) - 1)      // the rules keep them as later versions number them
#define isTeraForm isMegaEvolution
#endif
#if !__has_include("constants/characters.h")       // where it was up to 1.9.3
#include "characters.h"
#endif
#if UPC_VERSION < 108       // moves lie in an array of their own shape
#define gMovesInfo gBattleMoves
#define gItemsInfo gItems
#define isTotem isGigantamax
struct UpcTypeName { u8 name[TYPE_NAME_LENGTH + 1]; };
#include "battle_main.h"
#define gTypesInfo ((const struct UpcTypeName *)gTypeNames)
struct Sfc32State { u32 a; u32 b; u32 c; u32 ctr; };
#endif
#if UPC_VERSION < 111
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
#if UPC_VERSION < 111       // the names these had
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
