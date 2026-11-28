#include "global.h"

#if IS_FRLG
// Small helpers the pokefirered Quest Log relies on that the expansion has no equivalent for.
#include "event_data.h"
#include "event_object_movement.h"
#include "field_effect_helpers.h"
#include "field_player_avatar.h"
#include "gpu_regs.h"
#include "item.h"
#include "party_menu.h"
#include "field_move.h"
#include "overworld.h"
#include "constants/field_move.h"
#include "constants/party_menu.h"
#include "fieldmap.h"
#include "constants/maps.h"
#include "pokemon.h"
#include "quest_log.h"
#include "palette.h"
#include "script_movement.h"
#include "sprite.h"
#include "constants/items.h"
#include "constants/rgb.h"
#include "constants/event_objects.h"
#include "quest_log.h"

void BlendPalettesAt(u16 * palbuff, u16 blend_pal, u32 coefficient, s32 size)
{
    if (coefficient == 16)
    {
        while (--size != -1)
        {
            *palbuff++ = blend_pal;
        }
    }
    else
    {
        u16 r = (blend_pal >>  0) & 0x1F;
        u16 g = (blend_pal >>  5) & 0x1F;
        u16 b = (blend_pal >> 10) & 0x1F;
        while (--size != -1)
        {
            u16 r2 = (*palbuff >>  0) & 0x1F;
            u16 g2 = (*palbuff >>  5) & 0x1F;
            u16 b2 = (*palbuff >> 10) & 0x1F;
            *palbuff++ = ((r2 + (((r - r2) * coefficient) >> 4)) <<  0)
                       | ((g2 + (((g - g2) * coefficient) >> 4)) <<  5)
                       | ((b2 + (((b - b2) * coefficient) >> 4)) << 10);
        }
    }
}

void CopyPaletteInvertedTint(const u16 *src, u16 *dst, u16 count, u8 tone)
{
    s32 r, g, b, i;
    u32 gray;

    if (!tone)
    {
        for (i = 0; i < count; i++)
            *dst++ = *src++;
    }
    else
    {
        for (i = 0; i < count; src++, dst++, i++)
        {
            r = GET_R(*src);
            g = GET_G(*src);
            b = GET_B(*src);
            gray = (r * Q_8_8(0.3) + g * Q_8_8(0.59) + b * Q_8_8(0.1133)) >> 8;
            r += (tone * (gray - r) >> 4);
            g += (tone * (gray - g) >> 4);
            b += (tone * (gray - b) >> 4);
            *dst = RGB2(r, g, b);
        }
    }
}

void ResetSpecialVars(void)
{
    gSpecialVar_0x8000 = 0;
    gSpecialVar_0x8001 = 0;
    gSpecialVar_0x8002 = 0;
    gSpecialVar_0x8003 = 0;
    gSpecialVar_0x8004 = 0;
    gSpecialVar_0x8005 = 0;
    gSpecialVar_0x8006 = 0;
    gSpecialVar_0x8007 = 0;
    gSpecialVar_0x8008 = 0;
    gSpecialVar_0x8009 = 0;
    gSpecialVar_0x800A = 0;
    gSpecialVar_0x800B = 0;
    gSpecialVar_Facing = 0;
    gSpecialVar_Result = 0;
    gSpecialVar_LastTalked = 0;
    gSpecialVar_MonBoxId = 0;
    gSpecialVar_MonBoxPos = 0;
}

void ClearPCItemSlots(void)
{
    u16 i;

    for (i = 0; i < PC_ITEMS_COUNT; i++)
    {
        gSaveBlock1Ptr->pcItems[i].itemId = ITEM_NONE;
        gSaveBlock1Ptr->pcItems[i].quantity = 0;
    }
}

void ClearPlayerHeldMovementAndUnfreezeObjectEvents(void)
{
    u8 objectEventId = GetObjectEventIdByLocalIdAndMap(LOCALID_PLAYER, 0, 0);
    ObjectEventClearHeldMovementIfFinished(&gObjectEvents[objectEventId]);
    ScriptMovement_UnfreezeObjectEvents();
    UnfreezeObjectEvents();
}

// The Quest Log version of the fishing frame aligner takes the player sprite directly
void QL_AlignFishingAnimationFrames(struct Sprite *playerSprite)
{
    u8 animCmdIndex;
    u8 animType;

    AnimateSprite(playerSprite);
    playerSprite->x2 = 0;
    playerSprite->y2 = 0;
    animCmdIndex = playerSprite->animCmdIndex;
    if (playerSprite->anims[playerSprite->animNum][animCmdIndex].type == -1)
    {
        animCmdIndex--;
    }
    else
    {
        playerSprite->animDelayCounter++;
        if (playerSprite->anims[playerSprite->animNum][animCmdIndex].type == -1)
            animCmdIndex--;
    }
    animType = playerSprite->anims[playerSprite->animNum][animCmdIndex].type;
    if (animType == 1 || animType == 2 || animType == 3)
    {
        playerSprite->x2 = 8;
        if (GetPlayerFacingDirection() == 3)
            playerSprite->x2 = -8;
    }
    if (animType == 5)
        playerSprite->y2 = -8;
    if (animType == 10 || animType == 11)
        playerSprite->y2 = 8;
    if (gPlayerAvatar.flags & PLAYER_AVATAR_FLAG_SURFING)
        SetSurfBlob_PlayerOffset(gObjectEvents[gPlayerAvatar.objectEventId].fieldEffectSpriteId, 1, playerSprite->y2);
}
void ItemUse_SetQuestLogEvent(u8 eventId, struct Pokemon *pokemon, u16 itemId, u16 param)
{
    struct QuestLogEvent_Item data;

    data.itemId = itemId;
    data.unused = 0;
    data.itemParam = param;
    data.species = pokemon != NULL ? GetMonData(pokemon, MON_DATA_SPECIES_OR_EGG) : 0xFFFF;
    SetQuestLogEvent(eventId, (const u16 *)&data);
}

static EWRAM_DATA struct QuestLogEvent_Shop sHistory[2] = {0};

// Records a transaction during a single shopping session; flushed to the Quest Log when the player leaves.
void RecordItemTransaction(u16 itemId, u16 quantity, u8 logEventId)
{
    struct QuestLogEvent_Shop *history;

    if (sHistory[0].logEventId == logEventId)
        history = &sHistory[0];
    else if (sHistory[1].logEventId == logEventId)
        history = &sHistory[1];
    else
    {
        history = sHistory[0].logEventId == 0 ? &sHistory[0] : &sHistory[1];
        history->logEventId = logEventId;
    }

    if (history->lastItemId != ITEM_NONE)
        history->hasMultipleTransactions = TRUE;
    history->lastItemId = itemId;

    if (history->itemQuantity < 999)
    {
        history->itemQuantity += quantity;
        if (history->itemQuantity > 999)
            history->itemQuantity = 999;
    }

    if (history->totalMoney < 999999)
    {
        // logEventId is 1 (bought) or 2 (sold): buying adds full price, selling half
        history->totalMoney += (GetItemPrice(itemId) >> (logEventId - 1)) * quantity;
        if (history->totalMoney > 999999)
            history->totalMoney = 999999;
    }
}

void QL_ResetShopHistory(void)
{
    memset(&sHistory, 0, sizeof(sHistory));
    sHistory[0].mapSec = gMapHeader.regionMapSectionId;
    sHistory[1].mapSec = gMapHeader.regionMapSectionId;
}

void QL_FlushShopHistory(void)
{
    u16 eventId = sHistory[0].logEventId;
    if (eventId != 0)
        SetQuestLogEvent(eventId + QL_EVENT_USED_POKEMART, (const u16 *)&sHistory[0]);
    eventId = sHistory[1].logEventId;
    if (eventId != 0)
        SetQuestLogEvent(eventId + QL_EVENT_USED_POKEMART, (const u16 *)&sHistory[1]);
}

void TrySetObtainedItemQuestLogEvent(u16 itemId)
{
    // Only some key items trigger this event
    if (itemId == ITEM_OAKS_PARCEL
     || itemId == ITEM_POKE_FLUTE
     || itemId == ITEM_SECRET_KEY
     || itemId == ITEM_BIKE_VOUCHER
     || itemId == ITEM_GOLD_TEETH
     || itemId == ITEM_OLD_AMBER
     || itemId == ITEM_CARD_KEY
     || itemId == ITEM_LIFT_KEY
     || itemId == ITEM_HELIX_FOSSIL
     || itemId == ITEM_DOME_FOSSIL
     || itemId == ITEM_SILPH_SCOPE
     || itemId == ITEM_BICYCLE
     || itemId == ITEM_TOWN_MAP
     || itemId == ITEM_VS_SEEKER
     || itemId == ITEM_TEACHY_TV
     || itemId == ITEM_RAINBOW_PASS
     || itemId == ITEM_TEA
     || itemId == ITEM_POWDER_JAR
     || itemId == ITEM_RUBY
     || itemId == ITEM_SAPPHIRE)
    {
        if (itemId != ITEM_TOWN_MAP || (gSaveBlock1Ptr->location.mapGroup == MAP_GROUP(MAP_PALLET_TOWN_RIVALS_HOUSE) && gSaveBlock1Ptr->location.mapNum == MAP_NUM(MAP_PALLET_TOWN_RIVALS_HOUSE)))
        {
            struct QuestLogEvent_StoryItem data;

            data.itemId = itemId;
            data.mapSec = gMapHeader.regionMapSectionId;
            SetQuestLogEvent(QL_EVENT_OBTAINED_STORY_ITEM, (const u16 *)&data);
        }
    }
}

void QL_RecordGaveHeldItem(struct Pokemon *mon, u16 item, bool8 fromBagMenu)
{
    if (!fromBagMenu)
        ItemUse_SetQuestLogEvent(QL_EVENT_GAVE_HELD_ITEM, mon, item, 0xFFFF);
    else if (gPartyMenu.action == PARTY_ACTION_GIVE_PC_ITEM)
        ItemUse_SetQuestLogEvent(QL_EVENT_GAVE_HELD_ITEM_PC, mon, item, 0xFFFF);
    else
        ItemUse_SetQuestLogEvent(QL_EVENT_GAVE_HELD_ITEM_BAG, mon, item, 0xFFFF);
}

void QL_RecordTookHeldItem(struct Pokemon *mon, u16 item)
{
    ItemUse_SetQuestLogEvent(QL_EVENT_TOOK_HELD_ITEM, mon, item, 0xFFFF);
}

void QL_RecordSwitchedPartyOrder(void)
{
    struct QuestLogEvent_SwitchedPartyOrder data;

    data.species1 = GetMonData(&gPlayerParty[gPartyMenu.slotId], MON_DATA_SPECIES_OR_EGG);
    data.species2 = GetMonData(&gPlayerParty[gPartyMenu.slotId2], MON_DATA_SPECIES_OR_EGG);
    SetQuestLogEvent(QL_EVENT_SWITCHED_PARTY_ORDER, (const u16 *)&data);
}

void QL_RecordSwappedHeldItem(u16 item, u16 item2)
{
    struct QuestLogEvent_SwappedHeldItem data;

    data.species = GetMonData(&gPlayerParty[gPartyMenu.slotId], MON_DATA_SPECIES_OR_EGG);
    data.takenItemId = item;
    data.givenItemId = item2;
    if (gPartyMenu.action == PARTY_ACTION_GIVE_PC_ITEM)
        SetQuestLogEvent(QL_EVENT_SWAPPED_HELD_ITEM_PC, (const u16 *)&data);
    else
        SetQuestLogEvent(QL_EVENT_SWAPPED_HELD_ITEM, (const u16 *)&data);
}

void QL_RecordUsedFieldMove(u8 slotId, u8 fieldMove)
{
    struct QuestLogEvent_FieldMove data;

    switch (fieldMove)
    {
    case FIELD_MOVE_DIVE:
    case FIELD_MOVE_SECRET_POWER:
    case FIELD_MOVE_ROCK_CLIMB:
    case FIELD_MOVE_DEFOG:
        return; // no Quest Log text for these
    }
    data.species = GetMonData(&gPlayerParty[slotId], MON_DATA_SPECIES_OR_EGG);
    data.fieldMove = fieldMove;
    switch (fieldMove)
    {
    case FIELD_MOVE_TELEPORT:
        data.mapSec = Overworld_GetMapHeaderByGroupAndId(gSaveBlock1Ptr->lastHealLocation.mapGroup, gSaveBlock1Ptr->lastHealLocation.mapNum)->regionMapSectionId;
        break;
    case FIELD_MOVE_DIG:
        data.mapSec = gMapHeader.regionMapSectionId;
        break;
    default:
        data.mapSec = 0xFF;
        break;
    }
    SetQuestLogEvent(QL_EVENT_USED_FIELD_MOVE, (const u16 *)&data);
}

void QL_RecordUsedFly(u8 mapSec)
{
    struct QuestLogEvent_FieldMove data;
    u8 slot = GetCursorSelectionMonId();

    if (slot >= PARTY_SIZE)
        return;
    data.species = GetMonData(&gPlayerParty[slot], MON_DATA_SPECIES_OR_EGG);
    data.fieldMove = FIELD_MOVE_FLY;
    data.mapSec = mapSec;
    SetQuestLogEvent(QL_EVENT_USED_FIELD_MOVE, (const u16 *)&data);
}

#endif // IS_FRLG
