#ifndef GUARD_QUEST_LOG_H
#define GUARD_QUEST_LOG_H

#include "global.h"
#include "quest_log_battle.h"
#include "field_control_avatar.h"
#include "constants/quest_log.h"
#include "constants/battle.h"

// Layout of Quest Log script commands
#define QL_CMD_EVENT_MASK  0x0FFF
#define QL_CMD_COUNT_SHIFT 12
#define QL_CMD_COUNT_MASK  (0xF << QL_CMD_COUNT_SHIFT)

// Parameter to QuestLog_OnEscalatorWarp
#define QL_ESCALATOR_OUT 1
#define QL_ESCALATOR_IN  2

struct QuestLogAction
{
    union {
        struct {
            u8 localId;
            u8 mapNum;
            u8 mapGroup;
            u8 movementActionId;
        } a; // Data when type == 0
        struct {
            u8 localId;
            u8 mapNum;
            u8 mapGroup;
            u8 gfxState;
        } b; // Data when type == 1
        u8 fieldInput[4]; // Data when type == 2
        u8 raw[4];
    } data;
    u16 duration;
    u8 type;
};

struct QuestLogRepeatEventTracker
{
    u8 id;
    u8 numRepeats;
    u16 counter;
};

// Event data structs

// QL_EVENT_SWITCHED_PARTY_ORDER
struct QuestLogEvent_SwitchedPartyOrder
{
    u16 species1;
    u16 species2;
};

// QL_EVENT_USED_ITEM
// QL_EVENT_GAVE_HELD_ITEM
// QL_EVENT_GAVE_HELD_ITEM_BAG
// QL_EVENT_GAVE_HELD_ITEM_PC
// QL_EVENT_TOOK_HELD_ITEM
// QL_EVENT_DEPOSITED_ITEM_PC
// QL_EVENT_WITHDREW_ITEM_PC
struct QuestLogEvent_Item
{
    u16 itemId;
    u16 unused;
    u16 species;
    u16 itemParam;
};

// QL_EVENT_SWAPPED_HELD_ITEM
// QL_EVENT_SWAPPED_HELD_ITEM_PC
struct QuestLogEvent_SwappedHeldItem
{
    u16 takenItemId;
    u16 givenItemId;
    u16 species;
};

// QL_EVENT_LINK_TRADED
// QL_EVENT_LINK_TRADED_UNION
struct QuestLogEvent_Traded
{
    u16 speciesSent;
    u16 speciesReceived;
    u8 partnerName[PLAYER_NAME_LENGTH];
};

// QL_EVENT_LINK_BATTLED_SINGLE
// QL_EVENT_LINK_BATTLED_DOUBLE
// QL_EVENT_LINK_BATTLED_MULTI
// QL_EVENT_LINK_BATTLED_UNION
struct QuestLogEvent_LinkBattle
{
    u8 outcome;
    u8 playerNames[MAX_BATTLERS_COUNT - 1][PLAYER_NAME_LENGTH];
};

// QL_EVENT_SWITCHED_MONS_BETWEEN_BOXES
// QL_EVENT_SWITCHED_MONS_WITHIN_BOX
// QL_EVENT_SWITCHED_PARTY_MON_FOR_PC_MON
// QL_EVENT_MOVED_MON_BETWEEN_BOXES
// QL_EVENT_MOVED_MON_WITHIN_BOX
// QL_EVENT_WITHDREW_MON_PC
// QL_EVENT_DEPOSITED_MON_PC
// QL_EVENT_SWITCHED_MULTIPLE_MONS
struct QuestLogEvent_MovedBoxMon
{
    u16 species1;
    u16 species2;
    u8 box1;
    u8 box2;
};

// QL_EVENT_DEFEATED_TRAINER
// QL_EVENT_DEFEATED_GYM_LEADER
// QL_EVENT_DEFEATED_E4_MEMBER
// QL_EVENT_DEFEATED_CHAMPION
struct QuestLogEvent_TrainerBattle
{
    u16 trainerId;
    u16 speciesOpponent;
    u16 speciesPlayer;
    u8 hpFractionId;
    u8 mapSec;
};

// QL_EVENT_DEFEATED_WILD_MON
struct QuestLogEvent_WildBattle
{
    u16 defeatedSpecies;
    u16 caughtSpecies;
    u8 mapSec;
};

// QL_EVENT_DEPARTED
struct QuestLogEvent_Departed
{
    u8 mapSec;
    u8 locationId;
};

// QL_EVENT_USED_FIELD_MOVE
struct QuestLogEvent_FieldMove
{
    u16 species;
    u8 fieldMove;
    u8 mapSec;
};

// QL_EVENT_BOUGHT_ITEM
// QL_EVENT_SOLD_ITEM
struct QuestLogEvent_Shop
{
    u32 totalMoney; // Total amount of money spent buying or earned selling
    u16 lastItemId;
    u16 itemQuantity; // Total number of items bought or sold
    u8 mapSec;
    bool8 hasMultipleTransactions;
    u8 logEventId; // Either 0 (empty), 1 (bought) or 2 (sold)
};

// QL_EVENT_OBTAINED_STORY_ITEM
struct QuestLogEvent_StoryItem
{
    u16 itemId;
    u8 mapSec;
};

extern u8 gQuestLogState;
extern u8 gQuestLogPlaybackState;

// Compile-time false outside FRLG mode, so hook sites cost nothing in Emerald builds.
#if IS_FRLG
#define QL_IN_PLAYBACK (gQuestLogState == QL_STATE_PLAYBACK)
#define QL_IN_PLAYBACK_LAST (gQuestLogState == QL_STATE_PLAYBACK_LAST)
#else
#define QL_IN_PLAYBACK 0
#define QL_IN_PLAYBACK_LAST 0
#endif
extern u8 gQuestLogPlaybackState;
extern struct FieldInput gQuestLogFieldInput;
extern struct QuestLogRepeatEventTracker gQuestLogRepeatEventTracker;
extern u16 *gQuestLogDefeatedWildMonRecord;
extern u16 *gQuestLogRecordingPointer;
extern u16 gQuestLogCurActionIdx;

void QuestLogRecordPlayerAvatarGfxTransition(u8);
void SetQuestLogEvent(u16, const u16 *);
void SetQLPlayedTheSlots(void);
void QuestLog_RecordEnteredMap(u16);
u8 QL_GetPlaybackState(void);
bool8 QL_AvoidDisplay(void (*func)(void));
void QuestLog_BackUpPalette(u16 offset, u16 size);
void CommitQuestLogWindow1(void);
void QuestLog_DrawPreviouslyOnQuestHeaderIfInPlaybackMode(void);
void ResetQuestLog(void);
void ResetTrainerFanClub(void);
void TryStartQuestLogPlayback(u8 taskId);
void SaveQuestLogData(void);
void QuestLog_CutRecording(void);
void ResetDeferredLinkEvent(void);
void QL_FinishRecordingScene(void);
void QuestLogEvents_HandleEndTrainerBattle(void);
void *QuestLogGetFlagOrVarPtr(bool8 isFlag, u16 idx);
void QuestLogSetFlagOrVar(bool8 isFlag, u16 idx, u16 value);
void QL_AddASLROffset(void *oldSaveBlockPtr);
void QL_UpdateObject(struct Sprite *sprite);
void QuestLogRecordNPCStep(u8 a0, u8 a1, u8 a2, u8 a3);
bool8 QL_IsTrainerSightDisabled(void);
void QuestLog_OnEscalatorWarp(u8 direction);
void QuestLogRecordPlayerAvatarGfxTransitionWithDuration(u8 movementActionId, u8 duration);
void Special_UpdateTrainerFansAfterLinkBattle(void);
void QuestLogRecordPlayerStep(u8 movementActionId);
void QuestLogRecordPlayerStepWithDuration(u8 movementActionId, u8 duration);
void QuestLogRecordNPCStepWithDuration(u8 localId, u8 mapNum, u8 mapGroup, u8 movementActionId, u8 duration);
void QL_AfterRecordFishActionSuccessful(void);
void QL_ResetDefeatedWildMonRecord(void);
void QL_RestoreMapLayoutId(void);
void QL_RecordFieldInput(struct FieldInput * fieldInput);
void QL_TryRunActions(void);
void RunQuestLogCB(void);
void QL_HandleInput(void);
bool8 QuestLogScenePlaybackIsEnding(void);
void SetQuestLogEvent_Arrived(void);
bool8 QuestLog_ShouldEndSceneOnMapChange(void);
void QuestLog_AdvancePlayhead_(void);
void QuestLog_InitPalettesBackup(void);
void QL_InitSceneObjectsAndActions(void);
u8 GetQuestLogStartType(void);
void QL_CopySaveState(void);
void QL_ResetPartyAndPC(void);
void QL_StartRecordingAction(u16 eventId);
bool8 QL_IsRoomToSaveAction(const void *cursor, size_t size);
bool8 QL_IsRoomToSaveEvent(const void *cursor, size_t size);

void QL_ResetEventStates(void);
void QL_ResetRepeatEventTracker(void);
u16 *QL_RecordAction_SceneEnd(u16 *);
u16 *QL_LoadAction_Wait(u16 *, struct QuestLogAction *);
u16 *QL_RecordAction_Input(u16 *, struct QuestLogAction *);
u16 *QL_LoadAction_Input(u16 *, struct QuestLogAction *);
u16 *QL_RecordAction_MovementOrGfxChange(u16 *, struct QuestLogAction *);
u16 *QL_LoadAction_MovementOrGfxChange(u16 *, struct QuestLogAction *);
void QL_EnableRecordingSteps(void);
u16 *QL_SkipCommand(u16 *, u16 **);
void QL_UpdateLastDepartedLocation(const u16 *);
u16 *QL_LoadAction_SceneEnd(u16 *, struct QuestLogAction *);
bool8 QL_LoadEvent(const u16 *);
bool8 QL_TryRepeatEvent(const u16 *);
void QL_RecordWait(u16);

// Helpers from quest_log_compat.c
void BlendPalettesAt(u16 *palbuff, u16 blend_pal, u32 coefficient, s32 size);
void CopyPaletteInvertedTint(const u16 *src, u16 *dst, u16 count, u8 tone);
void ResetSpecialVars(void);
void ClearPCItemSlots(void);
void ClearPlayerHeldMovementAndUnfreezeObjectEvents(void);
void QL_AlignFishingAnimationFrames(struct Sprite *playerSprite);


// Item-use event recording. Compiles to nothing outside FRLG mode.
#if IS_FRLG
void ItemUse_SetQuestLogEvent(u8 eventId, struct Pokemon *pokemon, u16 itemId, u16 param);
#define QL_ITEM_EVENT(eventId, mon, itemId, param) ItemUse_SetQuestLogEvent(eventId, mon, itemId, param)
#else
#define QL_ITEM_EVENT(eventId, mon, itemId, param) ((void)0)
#endif

#if IS_FRLG
void RecordItemTransaction(u16 itemId, u16 quantity, u8 logEventId);
void QL_ResetShopHistory(void);
void QL_FlushShopHistory(void);
#define QL_RECORD_SHOP_SALE(itemId, qty) RecordItemTransaction(itemId, qty, QL_EVENT_SOLD_ITEM - QL_EVENT_USED_POKEMART)
#define QL_RECORD_SHOP_BUY(itemId, qty) RecordItemTransaction(itemId, qty, QL_EVENT_BOUGHT_ITEM - QL_EVENT_USED_POKEMART)
void TrySetObtainedItemQuestLogEvent(u16 itemId);
#define QL_STORY_ITEM(itemId) TrySetObtainedItemQuestLogEvent(itemId)
void QL_RecordGaveHeldItem(struct Pokemon *mon, u16 item, bool8 fromBagMenu);
void QL_RecordTookHeldItem(struct Pokemon *mon, u16 item);
void QL_RecordSwitchedPartyOrder(void);
void QL_RecordSwappedHeldItem(u16 item, u16 item2);
void QL_RecordUsedFieldMove(u8 slotId, u8 fieldMove);
void QL_RecordUsedFly(u8 mapSec);
#define QL_GAVE_HELD_ITEM(mon, item, fromBag) QL_RecordGaveHeldItem(mon, item, fromBag)
#define QL_TOOK_HELD_ITEM(mon, item) QL_RecordTookHeldItem(mon, item)
#define QL_SWITCHED_PARTY_ORDER() QL_RecordSwitchedPartyOrder()
#define QL_SWAPPED_HELD_ITEM(a, b) QL_RecordSwappedHeldItem(a, b)
#define QL_USED_FIELD_MOVE(slot, move) QL_RecordUsedFieldMove(slot, move)
#define QL_USED_FLY(mapSec) QL_RecordUsedFly(mapSec)
#define QL_SHOP_RESET() QL_ResetShopHistory()
#define QL_SHOP_FLUSH() QL_FlushShopHistory()
void TrySetQuestLogBattleEvent(void);
#define QL_BATTLE_EVENT() TrySetQuestLogBattleEvent()
#define QL_END_TRAINER_BATTLE() QuestLogEvents_HandleEndTrainerBattle()
#else
#define QL_RECORD_SHOP_SALE(itemId, qty) ((void)0)
#define QL_RECORD_SHOP_BUY(itemId, qty) ((void)0)
#define QL_STORY_ITEM(itemId) ((void)0)
#define QL_GAVE_HELD_ITEM(mon, item, fromBag) ((void)0)
#define QL_TOOK_HELD_ITEM(mon, item) ((void)0)
#define QL_SWITCHED_PARTY_ORDER() ((void)0)
#define QL_SWAPPED_HELD_ITEM(a, b) ((void)0)
#define QL_USED_FIELD_MOVE(slot, move) ((void)0)
#define QL_USED_FLY(mapSec) ((void)0)
#define QL_SHOP_RESET() ((void)0)
#define QL_SHOP_FLUSH() ((void)0)
#define QL_BATTLE_EVENT() ((void)0)
#define QL_END_TRAINER_BATTLE() ((void)0)
#endif

#endif //GUARD_QUEST_LOG_H
