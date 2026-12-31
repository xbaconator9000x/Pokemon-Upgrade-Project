// The rules inside a finished game that was built from pokeemerald-expansion 1.14: what the engine of the converter calls differently,
// and where the rules keep themselves. Included ahead of everything
#ifndef UPC_FAKE_H
#define UPC_FAKE_H
#define UPC_PLACE_MASK 0x1FF     // up to 512 places
#include "global.h"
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
#define nuzlockeDead unused_13
#define B_TRAINER_PLAYER 0
#define B_TRAINER_OPPONENT_A 1
#define B_TRAINER_PARTNER 2
#define BATTLE_TYPE_CATCH_TUTORIAL BATTLE_TYPE_WALLY_TUTORIAL
#define BATTLE_TYPE_GHOST 0
extern struct Pokemon *const gUpcParties[];
#define gParties gUpcParties
#define gPartiesCount (&gPlayerPartyCount)
#undef NUM_SPECIES
#define NUM_SPECIES UPC_NUM_SPECIES
#define isRestrictedLegendary isLegendary
#define isSubLegendary isParadox
#endif
