"""Carry a hack's own machine code into the port.

Scripts of a hack call routines its author wrote. A port has none of the addresses those routines use, so each one is taken apart
(following every branch and call from its entry), checked, and written out again as assembly whose calls, variables and data are named
by the port's symbols. That works when everything the code touches has the same meaning in the port:

  calls      a FireRed function the expansion still has with the same signature (data/relink_api.json, made by tools/gen_relink_api.py),
             or one with a wrapper in WRAPPERS that turns the hack's species, item, move, song and flag numbers into the port's
  memory     the structures in RAM below, only at the offsets both games lay out the same way. Registers are followed through the
             code to know which structure a load or store goes to
  own data   tables and texts are copied with it, up to the next thing in the ROM that anything points at

A routine that touches anything else is refused, with the reason, and stays a gap in the report. Nothing is guessed."""
from __future__ import annotations

import bisect
import hashlib
import json
import re
import struct
from pathlib import Path

ROM = 0x08000000
MAX_CODE, MAX_DATA, MAX_TOTAL = 24000, 16384, 0xC0000      # instructions a routine may reach; bytes of one data object; of all it needs
_API = None


class Refused(Exception):
    pass


def api() -> dict:
    global _API
    if _API is None:
        _API = json.loads((Path(__file__).parent / "data/relink_api.json").read_text())
        _API["by_addr"] = {int(a, 16): n for n, a in _API["addr"].items()} | EXTRA_ADDR
    return _API


def fr_starts() -> set[int]:
    """Where each of FireRed's functions begins, those no header names included."""
    a = api()
    if "start_set" not in a:
        at, out = ROM, set()
        for step in a.get("starts", ()):
            at += step
            out.add(at)
        a["start_set"] = out
    return a["start_set"]


def api_data() -> dict[int, str]:
    return {int(a, 16): n for n, a in api()["data"].items()}


# ---- memory --------------------------------------------------------------------------------------------------------------------
# name in FireRed: (the port's expression, size, structure). The address comes from the API file.
RAM = {
    "gStringVar1": ("gStringVar1", 0x20, None), "gStringVar2": ("gStringVar2", 0x14, None), "gStringVar3": ("gStringVar3", 0x14, None), "gStringVar4": ("gStringVar4", 0x3E8, None),
    "gTasks": ("gTasks", 16 * 0x28, None), "gSprites": ("gSprites", 65 * 0x44, None), "gMain": ("gMain", 0x43C, "MAIN"),
    "gPlayerParty": ("gParties", 600, "MON"), "gEnemyParty": ("gParties+600", 600, "MON"), "gPlayerPartyCount": ("gPartiesCount", 1, None),
    "gObjectEvents": ("gObjectEvents", 16 * 0x24, "OBJ"), "gPlayerAvatar": ("gPlayerAvatar", 0x20, "PA"),
    "gSaveBlock1Ptr": ("gUpcFrSaveBlock1Ptr", 4, "SB1P"), "gSaveBlock2Ptr": ("gSaveBlock2Ptr", 4, "SB2P"),
    "gPlttBufferUnfaded": ("gPlttBufferUnfaded", 0x400, None), "gPlttBufferFaded": ("gPlttBufferFaded", 0x400, None), "gPaletteFade": ("gPaletteFade", 12, "PF"),
    "gMultiuseListMenuTemplate": ("gUpcFrScratch+0x1C0", 0x18, None),      # in FireRed's form until ListMenuInit has it
    "gTotalCameraPixelOffsetX": ("gTotalCameraPixelOffsetX", 2, None), "gTotalCameraPixelOffsetY": ("gTotalCameraPixelOffsetY", 2, None),
    "gSelectedObjectEvent": ("gSelectedObjectEvent", 1, None), "gFieldCallback": ("gFieldCallback", 4, None), "gFieldCallback2": ("gFieldCallback2", 4, None),
    "gPlayerFacingPosition": ("gPlayerFacingPosition", 8, None), "gGlobalFieldTintMode": ("gGlobalFieldTintMode", 1, None), "gSpriteCoordOffsetX": ("gSpriteCoordOffsetX", 2, None),
    "gSpriteCoordOffsetY": ("gSpriteCoordOffsetY", 2, None), "sGlobalScriptContext": ("sGlobalScriptContext", 0x74, "SC"),
    "gHelpContextIdBackup": ("gUpcFrClock", 10, None),      # where the public real time clock routines keep the time
    "sImmediateScriptContext": ("sImmediateScriptContext", 0x74, "SC"), "gBattlerTarget": ("gBattlerTarget", 1, None), "gBattlerAttacker": ("gBattlerAttacker", 1, None),
    "gBattleOutcome": ("gBattleOutcome", 1, None), "gBattleBufferA": ("gUpcFrScratch", 0x1A0, None),   # borrowed as scratch outside battles
    "sPalettesBackup": ("gUpcFrScratch+0x1F0", 4, None), "sCoinsWindowId": ("gUpcFrScratch+0x1F4", 1, None),       # the same: a pointer and a window's number
    "gBattlescriptCurrInstr": ("gUpcFrScratch+0x1E0", 4, None), "sPartyMenuInternal": ("gUpcFrScratch+0x1E4", 4, None),
    "sItemMenuIconSpriteIds": ("gUpcFrScratch+0x1A0", 0x20, None), "sWeather": ("gUpcFrWeather-0x6C0", 0x740, "WX"),
    "gDecompressionBuffer": ("gDecompressionBuffer", 0x4000, None), "gSpriteOrder": ("gUpcFrSpriteOrder", 64, None), "gSpritePriorities": ("gUpcFrSpritePriorities", 128, None),
    "gReceivedRemoteLinkPlayers": ("gReceivedRemoteLinkPlayers", 1, None), "gCB2_AfterEvolution": ("gCB2_AfterEvolution", 4, None), "gBattleTypeFlags": ("gBattleTypeFlags", 4, None),
    "gBattlerPartyIndexes": ("gUpcFrScratch+0x1D8", 8, None), "gMapHeader": ("gMapHeader", 0x1C, "MH"), "gMPlayInfo_BGM": ("gMPlayInfo_BGM", 0x40, None),
    "gMPlayInfo_SE1": ("gMPlayInfo_SE1", 0x40, None), "gMPlayInfo_SE2": ("gMPlayInfo_SE2", 0x40, None),
   
    **{f"gSpecialVar_{n}": (f"gSpecialVar_{n}", 2, None) for n in ("0x8000", "0x8001", "0x8002", "0x8003", "0x8004", "0x8005", "0x8006", "0x8007", "0x8008", "0x8009",
                                                               "0x800A", "0x800B", "Result", "LastTalked", "Facing", "ItemId", "MonBoxId", "MonBoxPos")},
}
EXTRA_RAM = {"gMPlayInfo_SE1": 0x03007340, "gMPlayInfo_SE2": 0x03007380, "gBattleTypeFlags": 0x02022B4C, "gCB2_AfterEvolution": 0x0300537C, "gReceivedRemoteLinkPlayers": 0x03003F64, "gDecompressionBuffer": 0x0201C000, "gSpriteOrder": 0x02021800, "gSpritePriorities": 0x02021780}
SPECIAL_VARS = (0x020370B8, ["0x8000", "0x8001", "0x8002", "0x8003", "0x8004", "0x8005", "0x8006", "0x8007", "0x8008", "0x8009", "0x800A", "0x800B"])
# FireRed's data under the same name and in the same form in the port
ROM_DATA = re.compile(r"gStatNamesTable|gDummySprite(Affine)?AnimTable|gOamData_Affine\w+|gBitTable|gStandardMenuPalette|gText_EmptyString2?|gSineTable")
# structure: offsets that may be read, that may be written
_R = lambda *spans: frozenset(o for a, b in spans for o in range(a, b))
LAYOUT = {
    "MAIN": (_R((0, 0x38), (0x438, 0x43A)), _R((0, 0x1C), (0x438, 0x439))),
    "MON": (_R((0, 8), (8, 0x12), (0x50, 0x64)), _R((0x50, 0x54), (0x56, 0x58))),
    "OBJ": (_R((0, 5), (6, 0x23)), _R((0, 4), (6, 7), (0xC, 0x1C))),
    "PA": (_R((0, 8)), _R((0, 4), (6, 7))),
    "SB1": (_R((0, 0x2C), (0x2E, 0x30)), _R()),   # a copy: position, warps and maps in FireRed's numbers, weather
    "SB2": (_R((0, 0x13)), _R((0, 9), (0xE, 0x13))),
    "PF": (_R((7, 8)), _R()),
    "WX": (_R((0x6C6, 0x6C7), (0x6CB, 0x6CC), (0x6DE, 0x6DF), (0x72C, 0x72E)), _R((0x6C4, 0x6CC), (0x6DE, 0x6DF), (0x72C, 0x72E))),   # the last two: counters of rain and bubbles, borrowed      # a still picture of the weather, in the ROM: no fade is running, and none is begun
    "MH": (_R((0, 8), (0x16, 0x18), (0x1A, 0x1B)), _R()),                      # the layout, which starts with width and height in both
    "SC": (_R((8, 12), (0x64, 0x74)), _R((8, 12), (0x64, 0x74))),
}
MOVED = {("OBJ", 4): 0x23, ("PF", 7): 15, ("MH", 0x16): 0x15, ("MH", 0x17): 0x16, ("MH", 0x1A): 0x17}       # read there instead
POINTER = {"SB1P": "SB1", "SB2P": "SB2"}
HACK_RAM = ((0x0203B174, 0x0203FF00), (0x03007490, 0x03007494), (0x0203AB40, 0x0203AB50), (0x02039998, 0x0203999C))          # the help system's buffer and what follows it: where hacks keep variables of their own

# take a Pokemon first
TAKES_MON = frozenset(("GetMonData", "GetMonData2", "GetMonData3", "GetBoxMonData", "GetBoxMonData2", "GetBoxMonData3", "SetMonData", "SetBoxMonData", "CalculateMonStats",
                       "MonRestorePP", "BoxMonRestorePP", "GetMonGender", "GetMonAbility", "GetLevelFromMonExp", "GetLevelFromBoxMonExp", "IsMonShiny"))

# ---- calls ---------------------------------------------------------------------------------------------------------------------
# FireRed name -> (C function in the port, C code for it). The wrappers take the hack's numbers.
_NUM = "UpcHackNumbers"
WRAPPERS: dict[str, tuple[str, str]] = {
    "GetMonData3": ("UpcFr_GetMonData", ""), "GetMonData2": ("UpcFr_GetMonData", ""), "GetBoxMonData3": ("UpcFr_GetMonData", ""), "GetBoxMonData2": ("UpcFr_GetMonData", ""),
    "GetMonData": ("UpcFr_GetMonData", """
static u32 UpcFrDataField(u32 field)
{
    static const u8 sFields[] =   // FireRed's numbers 0 to 88
    {
        MON_DATA_PERSONALITY, MON_DATA_OT_ID, MON_DATA_NICKNAME, MON_DATA_LANGUAGE, MON_DATA_SANITY_IS_BAD_EGG, MON_DATA_SANITY_HAS_SPECIES, MON_DATA_SANITY_IS_EGG,
        MON_DATA_OT_NAME, MON_DATA_MARKINGS, MON_DATA_CHECKSUM, 0xFF, MON_DATA_SPECIES, MON_DATA_HELD_ITEM, MON_DATA_MOVE1, MON_DATA_MOVE2, MON_DATA_MOVE3, MON_DATA_MOVE4,
        MON_DATA_PP1, MON_DATA_PP2, MON_DATA_PP3, MON_DATA_PP4, MON_DATA_PP_BONUSES, MON_DATA_COOL, MON_DATA_BEAUTY, MON_DATA_CUTE, MON_DATA_EXP, MON_DATA_HP_EV, MON_DATA_ATK_EV,
        MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV, MON_DATA_FRIENDSHIP, MON_DATA_SMART, MON_DATA_POKERUS, MON_DATA_MET_LOCATION, MON_DATA_MET_LEVEL,
        MON_DATA_MET_GAME, MON_DATA_POKEBALL, MON_DATA_HP_IV, MON_DATA_ATK_IV, MON_DATA_DEF_IV, MON_DATA_SPEED_IV, MON_DATA_SPATK_IV, MON_DATA_SPDEF_IV, MON_DATA_IS_EGG,
        MON_DATA_ABILITY_NUM, MON_DATA_TOUGH, MON_DATA_SHEEN, MON_DATA_OT_GENDER, MON_DATA_COOL_RIBBON, MON_DATA_BEAUTY_RIBBON, MON_DATA_CUTE_RIBBON, MON_DATA_SMART_RIBBON,
        MON_DATA_TOUGH_RIBBON, MON_DATA_STATUS, MON_DATA_LEVEL, MON_DATA_HP, MON_DATA_MAX_HP, MON_DATA_ATK, MON_DATA_DEF, MON_DATA_SPEED, MON_DATA_SPATK, MON_DATA_SPDEF, MON_DATA_MAIL,
        MON_DATA_SPECIES_OR_EGG, MON_DATA_IVS,
    };

    return field < ARRAY_COUNT(sFields) ? sFields[field] : 0xFF;
}

static bool32 UpcFrIsPartyMon(const void *mon)
{
    return (uintptr_t)mon - (uintptr_t)gParties < sizeof(gParties) && ((uintptr_t)mon - (uintptr_t)gParties) % sizeof(struct Pokemon) == 0;
}

u32 UpcFr_GetMonData(struct Pokemon *mon, s32 field, u8 *data)
{
    u32 to = UpcFrDataField(field), value;

    if (to == 0xFF)
        return 0;
    if (field == 2 || field == 7)   // names go to the buffer
        return UpcFrIsPartyMon(mon) ? GetMonData(mon, to, data) : GetBoxMonData(&mon->box, to, data);
    value = UpcFrIsPartyMon(mon) || field >= 55 ? GetMonData(mon, to) : GetBoxMonData(&mon->box, to);
    if (field == 11 || field == 65)
        return UpcFrSpecies(value);
    if (field == 12)
        return UpcFrItem(value);
    if (field >= 13 && field <= 16)
        return UpcFrMove(value);
    return value;
}
"""),
    "SetBoxMonData": ("UpcFr_SetMonData", ""),
    "SetMonData": ("UpcFr_SetMonData", """
void UpcFr_SetMonData(struct Pokemon *mon, s32 field, const u8 *data)
{
    u32 to = UpcFrDataField(field), value;

    if (to == 0xFF)
        return;
    if (field == 11 || field == 12 || (field >= 13 && field <= 16))
    {
        value = data[0] | (data[1] << 8);
        value = field == 11 ? UpcSpecies(value) : field == 12 ? UpcItem(value) : UpcMove(value);
        data = (const u8 *)&value;
    }
    if (UpcFrIsPartyMon(mon) || field >= 55)
        SetMonData(mon, to, data);
    else
        SetBoxMonData(&mon->box, to, data);
}
"""),
    "FlagGet": ("UpcFr_FlagGet", "\nbool32 UpcFr_FlagGet(u16 flag)\n{\n    return FlagGet(UpcFlag(flag));\n}\n"),
    "FlagSet": ("UpcFr_FlagSet", "\nvoid UpcFr_FlagSet(u16 flag)\n{\n    FlagSet(UpcFlag(flag));\n}\n"),
    "FlagClear": ("UpcFr_FlagClear", "\nvoid UpcFr_FlagClear(u16 flag)\n{\n    FlagClear(UpcFlag(flag));\n}\n"),
    "GetNature": ("UpcFr_GetNature", "\nu32 UpcFr_GetNature(struct Pokemon *mon)\n{\n    return GetNature(mon);\n}\n"),
    "PlaySE": ("UpcFr_PlaySE", "\nvoid UpcFr_PlaySE(u16 song)\n{\n    PlaySE(UpcSong(song));\n}\n"),
    "PlayBGM": ("UpcFr_PlayBGM", "\nvoid UpcFr_PlayBGM(u16 song)\n{\n    PlayBGM(UpcSong(song));\n}\n"),
    "PlayFanfare": ("UpcFr_PlayFanfare", "\nvoid UpcFr_PlayFanfare(u16 song)\n{\n    PlayFanfare(UpcSong(song));\n}\n"),
    "CheckBagHasItem": ("UpcFr_CheckBagHasItem", "\nbool32 UpcFr_CheckBagHasItem(u16 item, u16 count)\n{\n    return CheckBagHasItem(UpcItem(item), count);\n}\n"),
    "CheckBagHasSpace": ("UpcFr_CheckBagHasSpace", "\nbool32 UpcFr_CheckBagHasSpace(u16 item, u16 count)\n{\n    return CheckBagHasSpace(UpcItem(item), count);\n}\n"),
    "AddBagItem": ("UpcFr_AddBagItem", "\nbool32 UpcFr_AddBagItem(u16 item, u16 count)\n{\n    return AddBagItem(UpcItem(item), count);\n}\n"),
    "RemoveBagItem": ("UpcFr_RemoveBagItem", "\nbool32 UpcFr_RemoveBagItem(u16 item, u16 count)\n{\n    return RemoveBagItem(UpcItem(item), count);\n}\n"),
    "BagGetQuantityByItemId": ("UpcFr_CountItem", "\nu32 UpcFr_CountItem(u16 item)\n{\n    return CountTotalItemQuantityInBag(UpcItem(item));\n}\n"),
    "CopyItemName": ("UpcFr_CopyItemName", "\nvoid UpcFr_CopyItemName(u16 item, u8 *dst)\n{\n    CopyItemName(UpcItem(item), dst);\n}\n"),
    "ItemId_GetName": ("UpcFr_ItemName", "\nconst u8 *UpcFr_ItemName(u16 item)\n{\n    return GetItemName(UpcItem(item));\n}\n"),
    "ItemId_GetPrice": ("UpcFr_ItemPrice", "\nu32 UpcFr_ItemPrice(u16 item)\n{\n    return GetItemPrice(UpcItem(item));\n}\n"),
    "SpeciesToNationalPokedexNum": ("UpcFr_SpeciesToNational", "\nu32 UpcFr_SpeciesToNational(u16 species)\n{\n    return SpeciesToNationalPokedexNum(UpcSpecies(species));\n}\n"),
    "GetSetPokedexFlag": ("UpcFr_GetSetPokedexFlag", "\ns32 UpcFr_GetSetPokedexFlag(u16 dex, u8 what)\n{\n    return GetSetPokedexFlag(dex, what);\n}\n"),
    "GetGenderFromSpeciesAndPersonality": ("UpcFr_Gender", "\nu32 UpcFr_Gender(u16 species, u32 personality)\n{\n    return GetGenderFromSpeciesAndPersonality(UpcSpecies(species), personality);\n}\n"),
    "SetMonMoveSlot": ("UpcFr_SetMonMoveSlot", "\nvoid UpcFr_SetMonMoveSlot(struct Pokemon *mon, u16 move, u8 slot)\n{\n    SetMonMoveSlot(mon, UpcMove(move), slot);\n}\n"),
    "GiveMoveToMon": ("UpcFr_GiveMoveToMon", "\nu32 UpcFr_GiveMoveToMon(struct Pokemon *mon, u16 move)\n{\n    u32 r = GiveMoveToMon(mon, UpcMove(move));\n\n    return r == MON_HAS_MAX_MOVES || r == MON_ALREADY_KNOWS_MOVE ? r : UpcFrMove(r);\n}\n"),
    "MonKnowsMove": ("UpcFr_MonKnowsMove", "\nbool32 UpcFr_MonKnowsMove(struct Pokemon *mon, u16 move)\n{\n    return MonKnowsMove(mon, UpcMove(move));\n}\n"),
    "GetPlayerFacingDirection": ("UpcFr_GetPlayerFacing", "\nu32 UpcFr_GetPlayerFacing(void)\n{\n    return GetPlayerFacingDirection();\n}\n"),
    "BeginNormalPaletteFade": ("UpcFr_BeginFade", "\nbool32 UpcFr_BeginFade(u32 which, s8 delay, u8 from, u8 to, u16 color)\n{\n    return BeginNormalPaletteFade(which, delay, from, to, color);\n}\n"),
    "FillWindowPixelBuffer": ("UpcFr_FillWindow", "\nvoid UpcFr_FillWindow(u8 window, u8 fill)\n{\n    FillWindowPixelBuffer(window, fill);\n}\n"),
    "PutWindowTilemap": ("UpcFr_PutWindow", "\nvoid UpcFr_PutWindow(u8 window)\n{\n    PutWindowTilemap(window);\n}\n"),
    "AddWindow": ("UpcFr_AddWindow", "\nu32 UpcFr_AddWindow(const struct WindowTemplate *template)\n{\n    return AddWindow(template);\n}\n"),
    "SetWindowTemplateFields": ("UpcFr_WindowTemplate", "\nstruct WindowTemplate UpcFr_WindowTemplate(u8 bg, u8 left, u8 top, u8 width, u8 height, u8 pal, u16 block)\n{\n    return CreateWindowTemplate(bg, left, top, width, height, pal, block);\n}\n"),
    "AddTextPrinterParameterized": ("UpcFr_AddText", "\nu32 UpcFr_AddText(u8 window, u8 font, const u8 *str, u8 x, u8 y, u8 speed, void (*callback)(struct TextPrinterTemplate *, u16))\n{\n"
                                    "    return AddTextPrinterParameterized(window, font == 0 ? FONT_SMALL : UPC_FONT_OWN, str, x, y, speed, callback);\n}\n"),
    "CreateSprite": ("UpcFr_CreateSprite", "\nu32 UpcFr_CreateSprite(const struct SpriteTemplate *template, s16 x, s16 y, u8 subpriority)\n{\n    return CreateSprite(template, x, y, subpriority);\n}\n"),
    "CreateSpriteAtEnd": ("UpcFr_CreateSpriteAtEnd", "\nu32 UpcFr_CreateSpriteAtEnd(const struct SpriteTemplate *template, s16 x, s16 y, u8 subpriority)\n{\n    return CreateSpriteAtEnd(template, x, y, subpriority);\n}\n"),
    "IndexOfSpritePaletteTag": ("UpcFr_PaletteIndex", "\nu32 UpcFr_PaletteIndex(u16 tag)\n{\n    return IndexOfSpritePaletteTag(tag);\n}\n"),
    "LoadPalette": ("UpcFr_LoadPalette", "\nvoid UpcFr_LoadPalette(const void *src, u16 offset, u16 size)\n{\n    LoadPalette(src, offset, size);\n}\n"),
    "GetMonSpritePalStructFromOtIdPersonality": ("UpcFr_MonPalette", """
const struct SpritePalette *UpcFr_MonPalette(u16 species, u32 otId, u32 personality)       // the tag is what counts: pictures are made with it
{
    static EWRAM_DATA struct SpritePalette sPalette = {0};
    bool32 shiny = GET_SHINY_VALUE(otId, personality) < SHINY_ODDS;

    sPalette.data = GetMonSpritePalFromSpeciesAndPersonality(UpcSpecies(species), shiny, personality);
    sPalette.tag = UpcSpecies(species);          // the port loads a Pokemon's colours under its number
    return &sPalette;
}
"""),
    "InitRegionMapWithExitCB": ("UpcFr_TownMap", """
extern void UpcOwnRegionMap_OpenItem(void (*)(void)) __attribute__((weak));

void UpcFr_TownMap(u8 kind, MainCallback after)       // the hack's own Town Map where the port shows it
{
    if (UpcOwnRegionMap_OpenItem)
        UpcOwnRegionMap_OpenItem(after);
    else
        FieldInitRegionMap(after);
}
"""),
    "HiddenItemIsWithinRangeOfPlayer": ("UpcFr_HiddenItemNear", """
bool8 ItemfinderCheckForHiddenItems(const struct MapEvents *events, u8 taskId);

u32 UpcFr_HiddenItemNear(const struct MapEvents *events, u8 taskId)
{
    gTasks[taskId].data[6] = FALSE;          // FireRed's "right under your feet"
    return ItemfinderCheckForHiddenItems(gMapHeader.events, taskId);
}
"""),
    "ClearPlayerHeldMovementAndUnfreezeObjectEvents": ("UpcFr_Unfreeze", "\nvoid UpcFr_Unfreeze(void)\n{\n    ScriptUnfreezeObjectEvents();\n}\n"),
    "IsPokemonStorageFull": ("UpcFr_BoxesFull", "\nbool32 UpcFr_BoxesFull(void)\n{\n    return IsPokemonStorageFull();\n}\n"),
    "GetEggSpecies": ("UpcFr_GetEggSpecies", "\nu32 UpcFr_GetEggSpecies(u16 species)\n{\n    return UpcFrSpecies(GetEggSpecies(UpcSpecies(species)));\n}\n"),
    "LoadCompressedSpriteSheet": ("UpcFr_LoadCompressedSheet", "\nu32 UpcFr_LoadCompressedSheet(const struct CompressedSpriteSheet *src)\n{\n    return LoadCompressedSpriteSheet(src);\n}\n"),
    "LoadCompressedSpriteSheetUsingHeap": ("UpcFr_LoadCompressedSheet", ""),
    "LoadCompressedSpritePaletteUsingHeap": ("UpcFr_LoadCompressedPalette", ""),
    "LoadCompressedSpritePalette": ("UpcFr_LoadCompressedPalette", "\nstruct UpcFrCompressedPalette { const u32 *data; u16 tag; };\n\nbool32 UpcFr_LoadCompressedPalette(const struct UpcFrCompressedPalette *src)\n{\n"
                                    "    u16 *colors = Alloc(max(src->data[0] >> 8, PLTT_SIZE_4BPP));         // some hold more than one palette: only the first counts\n"
                                    "    struct SpritePalette pal = {colors, src->tag};\n    bool32 done;\n\n    if (colors == NULL)\n        return FALSE;\n    LZ77UnCompWram(src->data, colors);\n"
                                    "    done = LoadSpritePalette(&pal) != 0xFF;\n    Free(colors);\n    return done;\n}\n"),
    "MoveCoords": ("UpcFr_MoveCoords", "\nvoid UpcFr_MoveCoords(u8 direction, s16 *x, s16 *y)\n{\n    MoveCoords(direction, x, y);\n}\n"),
    "GetObjectEventIdByLocalId": ("UpcFr_ObjectByLocalId", "\nu32 UpcFr_ObjectByLocalId(u8 localId)\n{\n    u32 i;\n\n    for (i = 0; i < OBJECT_EVENTS_COUNT; i++)\n    {\n"
                                  "        if (gObjectEvents[i].active && gObjectEvents[i].localId == localId)\n            return i;\n    }\n    return OBJECT_EVENTS_COUNT;\n}\n"),
    "ObjectEventTurn": ("UpcFr_ObjectEventTurn", "\nvoid UpcFr_ObjectEventTurn(struct ObjectEvent *object, u8 direction)\n{\n    ObjectEventTurn(object, direction);\n}\n"),
    "GetOppositeDirection": ("UpcFr_OppositeDirection", "\nu32 UpcFr_OppositeDirection(u8 direction)\n{\n    return GetOppositeDirection(direction);\n}\n"),
    "ReturnEmptyStringIfNull": ("UpcFr_StringOrEmpty", "\nconst u8 *UpcFr_StringOrEmpty(const u8 *str)\n{\n    return str != NULL ? str : gText_EmptyString2;\n}\n"),
    "GetNatureFromPersonality": ("UpcFr_NatureOf", "\nu32 UpcFr_NatureOf(u32 personality)\n{\n    return personality % NUM_NATURES;\n}\n"),
    "GetUnownLetterByPersonalityLoByte": ("UpcFr_UnownLetter", "\nu32 UpcFr_UnownLetter(u32 personality)\n{\n    return GET_UNOWN_LETTER(personality);\n}\n"),
    "SendMonToPC": ("UpcFr_SendMonToPC", "\nu32 UpcFr_SendMonToPC(struct Pokemon *mon)\n{\n    return CopyMonToPC(mon);\n}\n"),
    "GetLevelFromMonExp": ("UpcFr_LevelFromExp", "\nu32 UpcFr_LevelFromExp(struct Pokemon *mon)\n{\n    return GetLevelFromMonExp(mon);\n}\n"),
    "CreateMon": ("UpcFr_CreateMon", "\nvoid UpcFr_CreateMon(struct Pokemon *mon, u16 species, u8 level, u8 fixedIV, u8 hasPersonality, u32 personality, u8 otIdType, u32 otId)\n{\n    u32 i, iv = fixedIV;\n\n"
                  "    CreateRandomMon(mon, UpcSpecies(species), level);\n    for (i = 0; fixedIV <= MAX_PER_STAT_IVS && i < NUM_STATS; i++)\n        SetMonData(mon, MON_DATA_HP_IV + i, &iv);\n"
                  "    CalculateMonStats(mon);\n}\n"),
    "ObjectEventSetHeldMovement": ("UpcFr_SetHeldMovement", """
bool32 UpcFr_SetHeldMovement(struct ObjectEvent *object, u8 action)
{
    static const u8 sActions[] = {/*ACTIONS*/};

    return ObjectEventSetHeldMovement(object, action < ARRAY_COUNT(sActions) ? sActions[action] : action);
}
"""),
    "GetStringWidth": ("UpcFr_StringWidth", "\ns32 UpcFr_StringWidth(u8 font, const u8 *str, s16 spacing)\n{\n    return GetStringWidth(font == 0 ? FONT_SMALL : UPC_FONT_OWN, str, spacing);\n}\n"),
    "GetBoxMonDataAt": ("UpcFr_GetBoxMonDataAt", "\nu32 UpcFr_GetBoxMonDataAt(u8 box, u8 slot, s32 field)\n{\n    u8 text[32];\n\n    return UpcFr_GetMonData((struct Pokemon *)GetBoxedMonPtr(min(box, TOTAL_BOXES_COUNT - 1), slot), field, text);\n}\n"),
    "SetBoxMonDataAt": ("UpcFr_SetBoxMonDataAt", "\nvoid UpcFr_SetBoxMonDataAt(u8 box, u8 slot, s32 field, const u8 *data)\n{\n    UpcFr_SetMonData((struct Pokemon *)GetBoxedMonPtr(min(box, TOTAL_BOXES_COUNT - 1), slot), field, data);\n}\n"),
    "LockPlayerFieldControls": ("LockPlayerFieldControls", ""), "UnlockPlayerFieldControls": ("UnlockPlayerFieldControls", ""),
    "SetSpritePosToOffsetMapCoords": ("SetSpritePosToOffsetMapCoords", ""), "CB2_ReturnToFieldContinueScript": ("CB2_ReturnToFieldContinueScript", ""),
    "CB2_ReturnToField": ("CB2_ReturnToField", ""), "CB2_ReturnToFieldContinueScriptPlayMapMusic": ("CB2_ReturnToFieldContinueScriptPlayMapMusic", ""),
    "FieldCB_ContinueScriptHandleMusic": ("FieldCB_ContinueScriptHandleMusic", ""), "ScheduleBgCopyTilemapToVram": ("ScheduleBgCopyTilemapToVram", ""),
    "SaveMapView": ("SaveMapView", ""),
    "CleanupOverworldWindowsAndTilemaps": ("UpcFr_CleanupOverworld", """
void UpcFr_CleanupOverworld(void)         // before a screen of the hack's own: see-through sprites start out solid, as FireRed's map leaves them
{
    CleanupOverworldWindowsAndTilemaps();
    SetGpuReg(REG_OFFSET_BLDALPHA, BLDALPHA_BLEND(16, 0));
}
"""), "FreezeObjectEvents": ("FreezeObjectEvents", ""), "m4aMPlayStop": ("m4aMPlayStop", ""), "BlendPalette": ("UpcFr_BlendPalette", "\nvoid UpcFr_BlendPalette(u16 offset, u16 count, u8 coeff, u16 color)\n{\n    BlendPalette(offset, count, coeff, color);\n}\n"),
    "Random": ("UpcFr_Random", "\nu32 UpcFr_Random(void)\n{\n    return Random();\n}\n"),
    "AllocZeroed": ("UpcFr_AllocZeroed", "\nvoid *UpcFr_AllocZeroed(u32 size)\n{\n    return AllocZeroed(size);\n}\n"), "Alloc": ("UpcFr_Alloc", "\nvoid *UpcFr_Alloc(u32 size)\n{\n    return Alloc(size);\n}\n"),
    "Free": ("UpcFr_Free", "\nvoid UpcFr_Free(void *p)\n{\n    Free(p);\n}\n"),
    "memset": ("memset", ""), "memcpy": ("memcpy", ""), "__umodsi3": ("UpcFr_umod", "\nu32 UpcFr_umod(u32 a, u32 b)\n{\n    return b ? a % b : 0;\n}\n"),
    "__modsi3": ("UpcFr_mod", "\ns32 UpcFr_mod(s32 a, s32 b)\n{\n    return b ? a % b : 0;\n}\n"), "__udivsi3": ("UpcFr_udiv", "\nu32 UpcFr_udiv(u32 a, u32 b)\n{\n    return b ? a / b : 0;\n}\n"),
    "__divsi3": ("UpcFr_div", "\ns32 UpcFr_div(s32 a, s32 b)\n{\n    return b ? a / b : 0;\n}\n"),
    "ItemId_GetPocket": ("UpcFr_ItemPocket", "\nu32 UpcFr_ItemPocket(u16 item)\n{\n    static const u8 sPockets[] = {[POCKET_ITEMS] = 1, [POCKET_KEY_ITEMS] = 2, [POCKET_POKE_BALLS] = 3, [POCKET_TM_HM] = 4, [POCKET_BERRIES] = 5};\n"
                         "    u32 pocket = GetItemPocket(UpcItem(item));\n\n    return pocket < ARRAY_COUNT(sPockets) ? sPockets[pocket] : 1;\n}\n"),
    "ItemId_GetHoldEffectParam": ("UpcFr_ItemParam", "\nu32 UpcFr_ItemParam(u16 item)\n{\n    u32 effect = GetItemHoldEffect(UpcItem(item));\n\n    if (effect == HOLD_EFFECT_PLATE || effect == HOLD_EFFECT_MEMORY || effect == HOLD_EFFECT_GEMS || effect == HOLD_EFFECT_DRIVE)\n        return GetItemSecondaryId(UpcItem(item));      // the type\n    return GetItemHoldEffectParam(UpcItem(item));\n}\n"),
    "IsShinyOtIdPersonality": ("UpcFr_IsShiny", "\nbool32 UpcFr_IsShiny(u32 otId, u32 personality)\n{\n    return GET_SHINY_VALUE(otId, personality) < SHINY_ODDS;\n}\n"),
    "RemoveObjectEvent": ("UpcFr_RemoveObject", "\nvoid UpcFr_RemoveObject(struct ObjectEvent *object)\n{\n    RemoveObjectEventByLocalIdAndMap(object->localId, object->mapNum, object->mapGroup);\n}\n"),
    "SetWarpDestination": ("UpcFr_SetWarpDestination", """
static u32 UpcFrToMap(u32 group, u32 num)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sMaps); i++)
    {
        if (sMaps[i][1] == (group | (num << 8)))
            return sMaps[i][0];
    }
    return MAP_UNDEFINED;
}

void UpcFr_SetWarpDestination(u32 group, u32 num, u32 warp, u32 x, u32 y)
{
    u32 map = UpcFrToMap(group & 0xFF, num & 0xFF);

    if (map != MAP_UNDEFINED)
        SetWarpDestination(map >> 8, map & 0xFF, warp, x, y);
}
"""),
    "SetEscapeWarp": ("UpcFr_SetEscapeWarp", """
void UpcFr_SetEscapeWarp(u32 group, u32 num, u32 warp, u32 x, u32 y)
{
    u32 map = UpcFrToMap(group & 0xFF, num & 0xFF);

    if (map != MAP_UNDEFINED)
        SetEscapeWarp(map >> 8, map & 0xFF, warp, x, y);
}
"""),
    "ArePlayerFieldControlsLocked": ("ArePlayerFieldControlsLocked", ""), "RemoveScrollIndicatorArrowPair": ("RemoveScrollIndicatorArrowPair", ""),
    "UpdatePaletteFade": ("UpcFr_UpdatePaletteFade", "\nu32 UpcFr_UpdatePaletteFade(void)\n{\n    return UpdatePaletteFade();\n}\n"),
    "CleanupOverworldWindowsAndTilemaps": ("CleanupOverworldWindowsAndTilemaps", ""),
    "ItemId_GetRegistrability": ("UpcFr_ItemImportance", "\nu32 UpcFr_ItemImportance(u16 item)\n{\n    return GetItemImportance(UpcItem(item)) != 0;\n}\n"),
    "SetContinueGameWarp": ("UpcFr_SetContinueGameWarp", """
void UpcFr_SetContinueGameWarp(u32 group, u32 num, u32 warp, u32 x, u32 y)
{
    u32 map = UpcFrToMap(group & 0xFF, num & 0xFF);

    if (map != MAP_UNDEFINED)
        gSaveBlock1Ptr->continueGameWarp = (struct WarpData){.mapGroup = map >> 8, .mapNum = map & 0xFF, .warpId = warp, .x = x, .y = y};
}
"""),
    "CalculatePPWithBonus": ("UpcFr_PP", "\nu32 UpcFr_PP(u16 move, u8 bonuses, u8 slot)\n{\n    return CalculatePPWithBonus(UpcMove(move), bonuses, slot);\n}\n"),
    "RemoveMonPPBonus": ("RemoveMonPPBonus", ""), "TestPlayerAvatarFlags": ("TestPlayerAvatarFlags", ""), "SetPlayerAvatarTransitionFlags": ("SetPlayerAvatarTransitionFlags", ""),
    "CB2_EndScriptedWildBattle": ("CB2_EndScriptedWildBattle", ""), "DoDiveWarp": ("DoDiveWarp", ""), "TryFadeOutOldMapMusic": ("TryFadeOutOldMapMusic", ""),
    "ScriptGiveEgg": ("UpcFr_GiveEgg", "\nu32 UpcFr_GiveEgg(u16 species)\n{\n    return ScriptGiveEgg(UpcSpecies(species));\n}\n"),
    "ResetItemMenuIconState": ("UpcFr_Nothing", ""),
    "GetCurrentRegionMapSectionId": ("UpcFr_MapSection", """
u32 UpcFr_MapSection(void)
{
    static const u16 sSections[][2] = {/*MAPSECS*/{0xFFFF, 0xFF}};
    u32 i, here = GetCurrentRegionMapSectionId();

    for (i = 0; i < ARRAY_COUNT(sSections); i++)
    {
        if (sSections[i][0] == here)
            return sSections[i][1];
    }
    return 0xFF;
}
"""),
    "ChangeBgX": ("UpcFr_ChangeBgX", "\ns32 UpcFr_ChangeBgX(u8 bg, s32 value, u8 op)\n{\n    return ChangeBgX(bg, value, op);\n}\n"),
    "ChangeBgY": ("UpcFr_ChangeBgY", "\ns32 UpcFr_ChangeBgY(u8 bg, s32 value, u8 op)\n{\n    return ChangeBgY(bg, value, op);\n}\n"),
    "CopyBgTilemapBufferToVram": ("UpcFr_CopyBgTilemap", "\nvoid UpcFr_CopyBgTilemap(u8 bg)\n{\n    CopyBgTilemapBufferToVram(bg);\n}\n"),
    "PlaySE12WithPanning": ("UpcFr_PlaySE12", "\nvoid UpcFr_PlaySE12(u16 song, s8 pan)\n{\n    PlaySE12WithPanning(UpcSong(song), pan);\n}\n"),
    "FadeOutAndPlayNewMapMusic": ("UpcFr_FadeToMusic", "\nvoid UpcFr_FadeToMusic(u16 song, u8 speed)\n{\n    FadeOutAndPlayNewMapMusic(UpcSong(song), speed);\n}\n"),
    "FadeInNewBGM": ("UpcFr_FadeInMusic", "\nvoid UpcFr_FadeInMusic(u16 song, u8 speed)\n{\n    FadeInNewBGM(UpcSong(song), speed);\n}\n"),
    "HandleSetPokedexFlag": ("UpcFr_HandleSetPokedexFlag", "\nvoid UpcFr_HandleSetPokedexFlag(u16 dex, u8 what, u32 personality)\n{\n    HandleSetPokedexFlag(dex, what, personality);\n}\n"),
    "DeleteFirstMoveAndGiveMoveToMon": ("UpcFr_PushMove", "\nvoid UpcFr_PushMove(struct Pokemon *mon, u16 move)\n{\n    DeleteFirstMoveAndGiveMoveToMon(mon, UpcMove(move));\n}\n"),
    "GetAbilityBySpecies": ("UpcFr_AbilityOf", """
u32 UpcFr_AbilityOf(u16 species, u8 slot)
{
    return UpcFrAbility(GetAbilityBySpecies(UpcSpecies(species), slot));
}
"""),
    "UpcFrAbility": ("UpcFrAbility", """
static u32 UpcFrAbility(u32 ability)
{
    static const u16 sAbilities[] = {/*ABILITIES*/};

    return From(sAbilities, ARRAY_COUNT(sAbilities), ability);
}
"""),
    "DoNamingScreen": ("UpcFr_DoNamingScreen", """
void UpcFr_DoNamingScreen(u8 kind, u8 *dst, u16 species, u16 gender, u32 personality, MainCallback after)
{
    // FireRed: player, box, caught Pokemon, nickname, rival; hacks add kinds of their own for a phrase
    // (naming_kinds.py puts those behind the port's)
#ifdef UPC_NAMING_KINDS
    if (kind > 4 && kind - 5 < UPC_NAMING_KINDS)
        kind = NAMING_SCREEN_RIVAL + 1 + kind - 5;
    else
#endif
    kind = kind < 4 ? kind : kind == 4 ? NAMING_SCREEN_RIVAL : NAMING_SCREEN_CODE;
    DoNamingScreen(kind, dst, UpcSpecies(species), gender, personality, after);
}
"""),
    "QuestLog_CutRecording": ("UpcFr_Nothing", "\nvoid UpcFr_Nothing(void)\n{\n}\n"), "PreservePaletteInWeather": ("PreservePaletteInWeather", ""),
}
ALSO = {"UpcFr_ObjectSprite": "UpcFrGraphics", "UpcFr_ObjectGraphics": "UpcFrGraphics", "UpcFr_AbilityOf": "UpcFrAbility", "UpcFr_GetBoxMonDataAt": "GetMonData", "UpcFr_SetBoxMonDataAt": "SetMonData", "UpcFr_SetEscapeWarp": "SetWarpDestination", "UpcFr_SetContinueGameWarp": "SetWarpDestination", "UpcFr_SetMonData": "GetMonData", "UpcFr_LoadCompressedPalette": "LoadCompressedSpritePalette"}
MONEY = ("SetMoney", "AddMoney", "RemoveMoney", "IsEnoughMoney", "GetMoney")      # their first argument is always the save's money
_MONEY = lambda n, ret: (f"UpcFr_{n}", f"\n{ret} UpcFr_{n}(void *unused, u32 amount)\n{{\n    {'return ' if ret != 'void' else ''}{n}(&gSaveBlock1Ptr->money, amount);\n}}\n")
_PASS = lambda n, args, names, ret="void": (f"UpcFr_{n}", f"\n{ret} UpcFr_{n}({args})\n{{\n    {'return ' if ret != 'void' else ''}{n}({names});\n}}\n")
WRAPPERS.update({
    "AddMoney": _MONEY("AddMoney", "void"), "RemoveMoney": _MONEY("RemoveMoney", "void"), "IsEnoughMoney": _MONEY("IsEnoughMoney", "bool32"), "SetMoney": _MONEY("SetMoney", "void"),
    "GetMoney": ("UpcFr_GetMoney", "\nu32 UpcFr_GetMoney(void *unused)\n{\n    return GetMoney(&gSaveBlock1Ptr->money);\n}\n"),
    # the same function under another number type
    "ShowMapNamePopup": ("UpcFr_ShowMapNamePopup", "\nvoid UpcFr_ShowMapNamePopup(bool32 palette)\n{\n    ShowMapNamePopup();\n}\n"),
    "m4aMPlayImmInit": _PASS("m4aMPlayImmInit", "struct MusicPlayerInfo *player", "player"),
    "ShowBg": _PASS("ShowBg", "u8 bg", "bg"), "HideBg": _PASS("HideBg", "u8 bg", "bg"), "RemoveWindow": _PASS("RemoveWindow", "u8 window", "window"),
    "CopyWindowToVram": _PASS("CopyWindowToVram", "u8 window, u8 mode", "window, mode"), "ClearWindowTilemap": _PASS("ClearWindowTilemap", "u8 window", "window"),
    "SetBgTilemapBuffer": _PASS("SetBgTilemapBuffer", "u8 bg, void *tilemap", "bg, tilemap"),
    "InitBgsFromTemplates": _PASS("InitBgsFromTemplates", "u8 mode, const struct BgTemplate *templates, u8 count", "mode, templates, count"),
    "InitWindows": ("UpcFr_InitWindows", "\nbool32 UpcFr_InitWindows(const struct WindowTemplate *templates)\n{\n    return InitWindowsChecked(templates, -1);\n}\n"),
    "ResetBgsAndClearDma3BusyFlags": _PASS("ResetBgsAndClearDma3BusyFlags", "bool32 a", "a"),
    "CopyToBgTilemapBuffer": _PASS("CopyToBgTilemapBuffer", "u8 bg, const void *src, u16 mode, u16 offset", "bg, src, mode, offset"),
    "FillBgTilemapBufferRect_Palette0": _PASS("FillBgTilemapBufferRect_Palette0", "u8 bg, u16 tile, u8 x, u8 y, u8 width, u8 height", "bg, tile, x, y, width, height"),
    "FillBgTilemapBufferRect": _PASS("FillBgTilemapBufferRect", "u8 bg, u16 tile, u8 x, u8 y, u8 width, u8 height, u8 pal", "bg, tile, x, y, width, height, pal"),
    "ClearStdWindowAndFrame": _PASS("ClearStdWindowAndFrame", "u8 window, bool8 copy", "window, copy"),
    "ClearStdWindowAndFrameToTransparent": _PASS("ClearStdWindowAndFrameToTransparent", "u8 window, bool8 copy", "window, copy"),
    "SetStdWindowBorderStyle": ("UpcFr_StdWindow", "\nvoid UpcFr_StdWindow(u8 window, bool8 copy)\n{\n    DrawStdWindowFrame(window, copy);\n}\n"),
    "AddTextPrinterParameterized3": ("UpcFr_AddText3", "\nvoid UpcFr_AddText3(u8 window, u8 font, u8 x, u8 y, const u8 *color, s8 speed, const u8 *str)\n{\n"
                                     "    AddTextPrinterParameterized3(window, font == 0 ? FONT_SMALL : UPC_FONT_OWN, x, y, color, speed, str);\n}\n"),
    "AddTextPrinterParameterized4": ("UpcFr_AddText4", "\nvoid UpcFr_AddText4(u8 window, u8 font, u8 x, u8 y, u8 letters, u8 lines, const u8 *color, s8 speed, const u8 *str)\n{\n"
                                     "    AddTextPrinterParameterized4(window, font == 0 ? FONT_SMALL : UPC_FONT_OWN, x, y, letters, lines, color, speed, str);\n}\n"),
    "LZDecompressWram": ("UpcFr_Unpack", "\nvoid UpcFr_Unpack(const void *src, void *dst)\n{\n    LZ77UnCompWram(src, dst);\n}\n"),
    "LoadCompressedPalette": ("UpcFr_LoadPackedPalette", "\nvoid UpcFr_LoadPackedPalette(const u32 *src, u16 offset, u16 size)\n{\n    void *buffer = Alloc(src[0] >> 8);\n\n    if (buffer == NULL)\n        return;\n"
                              "    LZ77UnCompWram(src, buffer);\n    LoadPalette(buffer, offset, size);\n    Free(buffer);\n}\n"),
    "ListMenuInit": ("UpcFr_ListMenuInit", """
struct UpcFrListMenu
{
    const struct ListMenuItem *items;
    void (*moveCursorFunc)(s32, bool8, struct ListMenu *);
    void (*itemPrintFunc)(u8, u32, u8);
    u16 totalItems;
    u16 maxShowed;
    u8 windowId, headerX, itemX, cursorX;
    u8 upTextY:4, cursorPal:4, fillValue:4, cursorShadowPal:4;
    u8 lettersSpacing:3, itemVerticalPadding:3, scrollMultiple:2, fontId:6, cursorKind:2;
};

u32 UpcFr_ListMenuInit(const struct UpcFrListMenu *from, u16 scroll, u16 row)
{
    struct ListMenuTemplate menu = {0};

    menu.items = from->items;
    menu.moveCursorFunc = from->moveCursorFunc;
    menu.itemPrintFunc = from->itemPrintFunc;
    menu.totalItems = from->totalItems;
    menu.maxShowed = from->maxShowed;
    menu.windowId = from->windowId;
    menu.header_X = from->headerX;
    menu.item_X = from->itemX;
    menu.cursor_X = from->cursorX;
    menu.upText_Y = from->upTextY;
    menu.cursorPal = from->cursorPal;
    menu.fillValue = from->fillValue;
    menu.cursorShadowPal = from->cursorShadowPal;
    menu.lettersSpacing = from->lettersSpacing;
    menu.itemVerticalPadding = from->itemVerticalPadding;
    menu.scrollMultiple = from->scrollMultiple;
    menu.fontId = from->fontId == 0 ? FONT_SMALL : UPC_FONT_OWN;
    menu.cursorKind = from->cursorKind;
    return ListMenuInit(&menu, scroll, row);
}
"""),
    "DestroyListMenuTask": _PASS("DestroyListMenuTask", "u8 task, u16 *scroll, u16 *row", "task, scroll, row"),
    "AdjustQuantityAccordingToDPadInput": _PASS("AdjustQuantityAccordingToDPadInput", "s16 *quantity, u16 most", "quantity, most", "bool32"),
    "TeleportAnim_RotatePlayer": ("UpcFr_SpinObject", """
u32 UpcFr_SpinObject(struct ObjectEvent *object, s16 *timer)
{
    static const u8 sNext[] = {[DIR_SOUTH] = DIR_WEST, [DIR_WEST] = DIR_NORTH, [DIR_NORTH] = DIR_EAST, [DIR_EAST] = DIR_SOUTH};
    u32 next;

    if ((*timer < 8 && ++(*timer) < 8) || !ObjectEventCheckHeldMovementStatus(object) || object->facingDirection >= ARRAY_COUNT(sNext))
        return object->facingDirection;
    next = sNext[object->facingDirection];
    ObjectEventForceSetHeldMovement(object, GetFaceDirectionMovementAction(next));
    *timer = 0;
    return next;
}
"""),
    "ModifyStatByNature": _PASS("ModifyStatByNature", "u8 nature, u16 value, u8 stat", "nature, value, stat", "u32"),
    "IsTextPrinterActive": ("UpcFr_IsPrinting", "\nbool32 UpcFr_IsPrinting(u8 window)\n{\n    return IsTextPrinterActiveOnWindow(window);\n}\n"),
    "FillWindowPixelRect": _PASS("FillWindowPixelRect", "u8 window, u8 fill, u16 x, u16 y, u16 width, u16 height", "window, fill, x, y, width, height"),
    "ListMenuGetScrollAndRow": _PASS("ListMenuGetScrollAndRow", "u8 task, u16 *scroll, u16 *row", "task, scroll, row"),
    "IndexOfSpriteTileTag": ("UpcFr_TilesIndex", "\nu32 UpcFr_TilesIndex(u16 tag)\n{\n    return GetSpriteTileStartByTag(tag) == 0xFFFF ? 0xFF : 0;      // only asked whether it is there\n}\n"),
    "LoadSpritePalette": _PASS("LoadSpritePalette", "const struct SpritePalette *palette", "palette", "u32"),
    "DestroyItemMenuIcon": ("UpcFr_DestroyItemIcon", """
void UpcFr_DestroyItemIcon(u8 which)
{
    u8 *icon = (u8 *)gUpcFrScratch + 0x1A0 + 10 + which;      // where sItemMenuIconSpriteIds went

    if (*icon < MAX_SPRITES)
        DestroySpriteAndFreeResources(&gSprites[*icon]);
    *icon = 0xFF;
}
"""),
    "ItemIdToBattleMoveId": ("UpcFr_MachineMove", "\nu32 UpcFr_MachineMove(u16 item)\n{\n    return UpcFrMove(ItemIdToBattleMoveId(UpcItem(item)));\n}\n"),
    "Task_WeatherMain": ("Task_WeatherMain", ""),           # only asked about; install() makes it known outside its file
    "UpcFrGraphics": ("UpcFrGraphics", """
static u32 UpcFrGraphics(u16 graphics)      // 0xFFFF: a picture the port does not have
{
    static const u16 sGraphics[][2] = {/*GFX*/{0xFFFF, 0}};
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sGraphics) - 1; i++)
    {
        if (sGraphics[i][0] == graphics)
            return sGraphics[i][1];
    }
    return 0xFFFF;
}
"""),
    "CreateObjectGraphicsSprite": ("UpcFr_ObjectSprite", """
u32 UpcFr_ObjectSprite(u16 graphics, SpriteCallback callback, s16 x, s16 y, u8 priority)
{
    u32 id = UpcFrGraphics(graphics);

    return id == 0xFFFF ? MAX_SPRITES : CreateObjectGraphicsSprite(id, callback, x, y, priority);
}
"""),
    "MapGridGetMetatileIdAt": _PASS("MapGridGetMetatileIdAt", "s32 x, s32 y", "x, y", "u32"),
    "DoShadowFieldEffect": ("UpcFr_Shadow", "\nvoid UpcFr_Shadow(struct ObjectEvent *object)\n{\n    if (object->noShadow)\n    {\n        object->noShadow = FALSE;\n        StartFieldEffectForObjectEvent(FLDEFF_SHADOW, object);\n    }\n}\n"),
    "SetBGMVolume_SuppressHelpSystemReduction": ("UpcFr_MusicVolume", "\nvoid UpcFr_MusicVolume(u16 volume)\n{\n    m4aMPlayVolumeControl(&gMPlayInfo_BGM, TRACKS_ALL, volume);\n}\n"),
    "BGMVolumeMax_EnableHelpSystemReduction": ("UpcFr_MusicVolumeFull", "\nvoid UpcFr_MusicVolumeFull(void)\n{\n    m4aMPlayVolumeControl(&gMPlayInfo_BGM, TRACKS_ALL, 0x100);\n}\n"),
    "Overworld_SetSavedMusic": ("UpcFr_SavedMusic", "\nvoid UpcFr_SavedMusic(u16 song)\n{\n    Overworld_SetSavedMusic(UpcSong(song));\n}\n"),
    "PlaySE2WithPanning": ("UpcFr_PlaySE2", "\nvoid UpcFr_PlaySE2(u16 song, s8 pan)\n{\n    PlaySE2WithPanning(UpcSong(song), pan);\n}\n"),
    "GetSpeciesName": ("UpcFr_SpeciesName", "\nvoid UpcFr_SpeciesName(u8 *dst, u16 species)\n{\n    StringCopy(dst, GetSpeciesName(UpcSpecies(species)));\n}\n"),
    "GetMapName": ("UpcFr_MapName", """
u8 *UpcFr_MapName(u8 *dst, u16 section, u16 fill)
{
    static const u16 sSections[][2] = {/*MAPSECS*/{0xFFFF, 0xFFFF}};
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sSections) - 1; i++)
    {
        if (sSections[i][1] == section)
            return GetMapName(dst, sSections[i][0], fill);
    }
    return GetMapName(dst, MAPSEC_NONE, fill);
}
"""),
    "AddItemIconObject": ("UpcFr_ItemIcon", "\nu32 UpcFr_ItemIcon(u16 tiles, u16 palette, u16 item)\n{\n    return AddItemIconSprite(tiles, palette, UpcItem(item));\n}\n"),
    "AddItemIconObjectWithCustomObjectTemplate": ("UpcFr_CustomItemIcon", "\nu32 UpcFr_CustomItemIcon(const struct SpriteTemplate *template, u16 tiles, u16 palette, u16 item)\n{\n"
                                                  "    return AddCustomItemIconSprite(template, tiles, palette, UpcItem(item));\n}\n"),
    "DestroyMonIcon": _PASS("FreeAndDestroyMonIconSprite", "struct Sprite *sprite", "sprite"),
    "FreeAndDestroyMonPicSprite": _PASS("FreeAndDestroyMonPicSprite", "u16 sprite", "sprite", "u32"),
    "CreateMonIcon": ("UpcFr_MonIcon", "\nu32 UpcFr_MonIcon(u16 species, SpriteCallback callback, s16 x, s16 y, u8 priority, u32 personality)\n{\n    return CreateMonIcon(UpcSpecies(species), callback, x, y, priority, personality);\n}\n"),
    "ItemId_GetHoldEffect": ("UpcFr_HoldEffect", """
u32 UpcFr_HoldEffect(u16 item)
{
    static const u16 sEffects[] =       // CFRU's numbers for the kinds of item scripts ask about
    {
        [72] = HOLD_EFFECT_PLATE, [73] = HOLD_EFFECT_MEGA_STONE, [86] = HOLD_EFFECT_DRIVE, [87] = HOLD_EFFECT_MEMORY, [93] = HOLD_EFFECT_PRIMAL_ORB,
        [94] = HOLD_EFFECT_GEMS, [130] = HOLD_EFFECT_Z_CRYSTAL,
    };

    return From(sEffects, ARRAY_COUNT(sEffects), GetItemHoldEffect(UpcItem(item)));
}
"""),
})
# Functions with the same signature that were read in both sources and mean the same (no number of a kind the games count differently)
# What the hacks' own screens and games need besides
_SAME_ = lambda n: (n, "")
EXTRA_ADDR = {0x080696C0: "ClearPlayerHeldMovementAndUnfreezeObjectEvents", 0x0813EE14: "HiddenItemIsWithinRangeOfPlayer", 0x0805CB70: "StartPlayerAvatarSummonMonForFieldMoveAnim", 0x0800EBC0: "LZDecompressVram", 0x0810C1CC: "CreateMonPicSprite_HandleDeoxys",
              0x0815001C: "LoadUserWindowGfx", 0x080F6CBC: "RunTextPrinters_CheckPrinter0Active", 0x08088E38: "GetPokedexHeightWeight", 0x0806CE20: "GetPlayerPosition",
              0x08074A70: "SetCallbackToStoredInData6", 0x08007FBC: "CopyOamMatrix", 0x080CDD28: "Task_BeginEvolutionScene", 0x0806366C: "GetCollisionInDirection",
              0x0805642C: "IsUpdateLinkStateCBActive", 0x080568FC: "CB2_ReturnToFieldFromDiploma", 0x08138B8C: "BufferSelectedMonData", 0x0807DB38: "palette_bg_faded_fill_black",
              0x08071F24: "PlayCry_Script", 0x08015B58: "ReturnFromBattleToOverworld", 0x081100E8: "DestroyYesNoMenu", 0x080F78A8: "GetTextSpeedSetting", 0x0810F7D8: "Menu_InitCursor",
              0x08074A68: "StoreSpriteCallbackInData6", 0x08072214: "IsCryPlaying", 0x08000944: "ClearPokemonCrySongs", 0x08071DBC: "FadeOutBGM",
              0x08001960: "IsDma3ManagerBusyWithBgCopy", 0x0808274C: "ChooseWildMonIndex_Land", 0x080829FC: "GenerateWildMon", 0x08040B14: "GiveMonToPlayer",
              0x080BFF50: "InitRegionMapWithExitCB", 0x08044180: "GetMonSpritePalStructFromOtIdPersonality", 0x08045970: "GetEggSpecies"}
WRAPPERS.update({
    "CreateYesNoMenu": ("UpcFr_CreateYesNoMenu", """
void UpcFr_CreateYesNoMenu(const struct WindowTemplate *window, u8 font, u8 left, u8 top, u16 tile, u8 palette, u8 cursor)
{
    CreateYesNoMenu(window, tile, palette, cursor);
}
"""),
    "DestroyYesNoMenu": ("UpcFr_DestroyYesNoMenu", "\nvoid UpcFr_DestroyYesNoMenu(void)\n{\n    EraseYesNoWindow();\n}\n"),
    "GetTextSpeedSetting": ("UpcFr_TextSpeed", "\nu32 UpcFr_TextSpeed(void)\n{\n    return GetPlayerTextSpeedDelay();\n}\n"),
    "LoadUserWindowGfx": ("UpcFr_UserWindowGfx", "\nvoid UpcFr_UserWindowGfx(u8 window, u16 tile, u8 palette)\n{\n    LoadUserWindowBorderGfx(window, tile, palette);\n}\n"),
    "Menu_ProcessInput": ("UpcFr_MenuInput", "\ns32 UpcFr_MenuInput(void)\n{\n    return Menu_ProcessInput();\n}\n"),
    "RunTextPrinters_CheckPrinter0Active": ("UpcFr_RunPrinter0", "\nu32 UpcFr_RunPrinter0(void)\n{\n    RunTextPrinters();\n    return IsTextPrinterActiveOnWindow(0);\n}\n"),
    "AddTextPrinter": ("UpcFr_AddTextPrinter", """
struct UpcFrTextPrinter { const u8 *text; u8 windowId, fontId, x, y, currentX, currentY, letterSpacing, lineSpacing, unk:4, fgColor:4, bgColor:4, shadowColor:4; };

u32 UpcFr_AddTextPrinter(const struct UpcFrTextPrinter *from, u8 speed, TextPrinterCallback callback)
{
    struct TextPrinterTemplate printer = {0};

    printer.currentChar = from->text;
    printer.type = WINDOW_TEXT_PRINTER;
    printer.windowId = from->windowId;
    printer.fontId = from->fontId == 0 ? FONT_SMALL : UPC_FONT_OWN;
    printer.x = from->x;
    printer.y = from->y;
    printer.currentX = from->currentX;
    printer.currentY = from->currentY;
    printer.letterSpacing = from->letterSpacing;
    printer.lineSpacing = from->lineSpacing;
    printer.color.foreground = from->fgColor;
    printer.color.background = from->bgColor;
    printer.color.shadow = from->shadowColor;
    printer.color.accent = from->bgColor;
    return AddTextPrinter(&printer, speed, callback);
}
"""),
    "AddTextPrinterParameterized2": ("UpcFr_AddText2", """
u32 UpcFr_AddText2(u8 window, u8 font, const u8 *str, u8 speed, TextPrinterCallback callback, u8 fg, u8 bg, u8 shadow)
{
    return AddTextPrinterParameterized2(window, font == 0 ? FONT_SMALL : UPC_FONT_OWN, str, speed, callback, fg, bg, shadow);
}
"""),
    "BlendPalettes": ("UpcFr_BlendPalettes", "\nvoid UpcFr_BlendPalettes(u32 which, u8 coeff, u16 color)\n{\n    BlendPalettes(which, coeff, color);\n}\n"),
    "TintPalette_GrayScale": ("UpcFr_Gray", "\nvoid UpcFr_Gray(u16 *palette, u16 count)\n{\n    TintPalette_GrayScale(palette, count);\n}\n"),
    "ClearDialogWindowAndFrame": ("UpcFr_ClearDialog", "\nvoid UpcFr_ClearDialog(u8 window, bool8 copy)\n{\n    ClearDialogWindowAndFrame(window, copy);\n}\n"),
    "CopyMon": ("UpcFr_CopyMon", "\nvoid UpcFr_CopyMon(void *to, const void *from, u32 size)\n{\n    memcpy(to, from, size);\n}\n"),
    "GetFontAttribute": ("UpcFr_FontAttribute", "\nu32 UpcFr_FontAttribute(u8 font, u8 what)\n{\n    return GetFontAttribute(font == 0 ? FONT_SMALL : UPC_FONT_OWN, what);\n}\n"),
    "GetMenuCursorDimensionByFont": ("UpcFr_CursorDimension", "\nu32 UpcFr_CursorDimension(u8 font, u8 which)\n{\n    return GetMenuCursorDimensionByFont(font == 0 ? FONT_SMALL : UPC_FONT_OWN, which);\n}\n"),
    "Menu_InitCursor": ("UpcFr_InitCursor", """
u32 UpcFr_InitCursor(u8 window, u8 font, u8 left, u8 top, u8 height, u8 choices, u8 cursor)
{
    return InitMenuNormal(window, font == 0 ? FONT_SMALL : UPC_FONT_OWN, left, top, height, choices, cursor);
}
"""),
    "GetIconSpecies": ("UpcFr_IconSpecies", "\nu32 UpcFr_IconSpecies(u16 species, u32 personality)\n{\n    return species;\n}\n"),
    "LoadMonIconPalette": ("UpcFr_IconPalette", "\nvoid UpcFr_IconPalette(u16 species)\n{\n    LoadMonIconPalette(UpcSpecies(species));\n}\n"),
    "SafeFreeMonIconPalette": ("UpcFr_FreeIconPalette", "\nvoid UpcFr_FreeIconPalette(u16 species)\n{\n    SafeFreeMonIconPalette(UpcSpecies(species));\n}\n"),
    "PlayCry_Normal": ("UpcFr_Cry", "\nvoid UpcFr_Cry(u16 species, s8 pan)\n{\n    PlayCry_Normal(UpcSpecies(species), pan);\n}\n"),
    "GetCurrentMapMusic": ("UpcFr_MapMusic", "\nu32 UpcFr_MapMusic(void)\n{\n    return From(sSongs, ARRAY_COUNT(sSongs), GetCurrentMapMusic());\n}\n"),
    "BlitBitmapToWindow": ("UpcFr_Blit", "\nvoid UpcFr_Blit(u8 window, const u8 *pixels, u16 x, u16 y, u16 width, u16 height)\n{\n    BlitBitmapToWindow(window, pixels, x, y, width, height);\n}\n"),
    "CreateMonPicSprite_HandleDeoxys": ("UpcFr_MonPic", """
u32 UpcFr_MonPic(u16 species, u32 otId, u32 personality, bool8 front, s16 x, s16 y, u8 palette, u16 tag)
{
    return CreateMonPicSprite(UpcSpecies(species), GET_SHINY_VALUE(otId, personality) < SHINY_ODDS, personality, front, x, y, palette, tag == TAG_NONE ? TAG_NONE : UpcSpecies(species));
}
"""),
    "LZDecompressVram": ("UpcFr_LzVram", "\nvoid UpcFr_LzVram(const u32 *from, void *to)\n{\n    DecompressDataWithHeaderVram(from, to);\n}\n"),
    "GetPokedexHeightWeight": ("UpcFr_HeightWeight", """
u32 UpcFr_HeightWeight(u16 national, u8 weight)
{
    u32 species = NationalPokedexNumToSpecies(national);

    return weight ? GetSpeciesWeight(species) : GetSpeciesHeight(species);
}
"""),
    "NationalPokedexNumToSpecies": ("UpcFr_DexSpecies", "\nu32 UpcFr_DexSpecies(u16 national)\n{\n    return UpcFrSpecies(NationalPokedexNumToSpecies(national));\n}\n"),
    "GetPlayerPosition": ("UpcFr_PlayerPosition", """
void UpcFr_PlayerPosition(struct MapPosition *position)
{
    PlayerGetDestCoords(&position->x, &position->y);
    position->elevation = PlayerGetElevation();
}
"""),
    "MapGridGetMetatileBehaviorAt": WRAPPERS.get("MapGridGetMetatileBehaviorAt"),
    "GetPlayerSpeed": ("UpcFr_PlayerSpeed", "\ns32 UpcFr_PlayerSpeed(void)\n{\n    return GetPlayerSpeed();\n}\n"),
    "SetCallbackToStoredInData6": ("SetCallbackToStoredInData6", ""),
    "GetPlayerAvatarGraphicsIdByCurrentState": ("UpcFr_AvatarGraphics", "\nu32 UpcFr_AvatarGraphics(void)\n{\n    return GetPlayerAvatarGraphicsIdByCurrentState() | 0x4000;\n}\n"),
    "StartPlayerAvatarSummonMonForFieldMoveAnim": ("UpcFr_SummonAnim", """
void UpcFr_SummonAnim(void)
{
    ObjectEventSetGraphicsId(&gObjectEvents[gPlayerAvatar.objectEventId], GetPlayerAvatarGraphicsIdByStateId(PLAYER_AVATAR_STATE_FIELD_MOVE));
    StartSpriteAnim(&gSprites[gPlayerAvatar.spriteId], ANIM_FIELD_MOVE);
}
"""),
    "CopyOamMatrix": ("UpcFr_CopyMatrix", """
void UpcFr_CopyMatrix(u8 matrix, const struct OamMatrix *from)
{
    gOamMatrices[matrix] = *from;
}
"""),
    "IsTradedMon": ("UpcFr_IsTraded", "\nu32 UpcFr_IsTraded(struct Pokemon *mon)\n{\n    return IsTradedMon(mon);\n}\n"),
    "ListMenuLoadStdPalAt": ("UpcFr_ListPal", "\nvoid UpcFr_ListPal(u8 offset, u8 id)\n{\n    ListMenuLoadStdPalAt(offset, id);\n}\n"),
    "ObjAffineSet": ("ObjAffineSet", ""), "Sqrt": ("Sqrt", ""),
    **{n: (n, "") for n in ("StoreSpriteCallbackInData6", "IsCryPlaying", "ClearPokemonCrySongs", "FadeOutBGM", "IsDma3ManagerBusyWithBgCopy")},
    "GiveMonToPlayer": ("UpcFr_GiveMon", "\nu32 UpcFr_GiveMon(struct Pokemon *mon)\n{\n    return GiveCapturedMonToPlayer(mon);      // 0: in the party, 1: in the PC, 2: no room\n}\n"),
    "Div": ("UpcFr_Div", "\ns32 UpcFr_Div(s32 a, s32 b)\n{\n    return a / b;\n}\n"), "BoxMonToMon": ("BoxMonToMon", ""),
    "FreeResourcesAndDestroySprite": ("UpcFr_FreeSprite", "\nvoid UpcFr_FreeSprite(struct Sprite *sprite, u8 id)\n{\n    FreeResourcesAndDestroySprite(sprite, id);\n}\n"),
    "GetTextWindowPalette": ("UpcFr_WindowPalette", "\nconst u16 *UpcFr_WindowPalette(u8 id)\n{\n    return GetTextWindowPalette(id);\n}\n"),
    "IsMultiBattle": ("UpcFr_No", "\nu32 UpcFr_No(void)\n{\n    return FALSE;      // no battle and no link is going on where the hack's screens ask\n}\n"), "IsUpdateLinkStateCBActive": ("UpcFr_No", ""),
    "CB2_ReturnToFieldFromDiploma": ("CB2_ReturnToField", ""),
    **{n: (n, "") for n in ("CB1_Overworld", "DoScheduledBgTilemapCopiesToVram", "FreeSpriteTileRanges", "SetMainCallback1", "m4aMPlayVolumeControl")},
    "ReturnFromBattleToOverworld": ("UpcFr_Nothing", ""),
    "PlayCry_Script": ("UpcFr_CryScript", "\nvoid UpcFr_CryScript(u16 species, u8 mode)\n{\n    PlayCry_Script(UpcSpecies(species), mode);\n}\n"),
    "UpcMonPeek": ("UpcFr_MonPeek", """
// A Pokemon as the public engine has it in memory: nothing scrambled, the growth, attacks, condition and misc parts in that order.
// `at` is the byte asked for, `how` its place in the Pokemon and (from bit 8) the number of bytes.
static u8 *UpcMonBase(u8 *at, u32 *off)
{
    u32 in = at - (u8 *)gParties;

    if (in < sizeof(gParties))           // one of the teams: where it begins is known whatever was worked out on the way
    {
        *off = in % sizeof(struct Pokemon);
        return at - *off;
    }
    return at - *off;
}

static u32 UpcMonByte(struct Pokemon *mon, u32 off)
{
    u8 name[POKEMON_NAME_BUFFER_SIZE + 4];

    switch (off)
    {
    case 0x00 ... 0x07: return ((u8 *)mon)[off];
    case 0x08 ... 0x11: memset(name, 0xFF, sizeof(name)); UpcFr_GetMonData(mon, 2, name); return name[off - 0x08];
    case 0x12: return UpcFr_GetMonData(mon, 3, NULL);
    case 0x13: return UpcFr_GetMonData(mon, 4, NULL) | UpcFr_GetMonData(mon, 5, NULL) << 1 | UpcFr_GetMonData(mon, 6, NULL) << 2;
    case 0x14 ... 0x1A: memset(name, 0xFF, sizeof(name)); UpcFr_GetMonData(mon, 7, name); return name[off - 0x14];
    case 0x1B: return UpcFr_GetMonData(mon, 8, NULL);
    case 0x20 ... 0x21: return UpcFr_GetMonData(mon, 11, NULL) >> 8 * (off & 1);
    case 0x22 ... 0x23: return UpcFr_GetMonData(mon, 12, NULL) >> 8 * (off & 1);
    case 0x24 ... 0x27: return UpcFr_GetMonData(mon, 25, NULL) >> 8 * (off & 3);
    case 0x28: return UpcFr_GetMonData(mon, 21, NULL);
    case 0x29: return UpcFr_GetMonData(mon, 32, NULL);
    case 0x2A: return UpcFr_GetMonData(mon, 38, NULL);
    case 0x2C ... 0x33: return UpcFr_GetMonData(mon, 13 + (off - 0x2C) / 2, NULL) >> 8 * (off & 1);
    case 0x34 ... 0x37: return UpcFr_GetMonData(mon, 17 + off - 0x34, NULL);
    case 0x38 ... 0x3D: return UpcFr_GetMonData(mon, 26 + off - 0x38, NULL);
    case 0x44: return UpcFr_GetMonData(mon, 34, NULL);
    case 0x45: return UpcFr_GetMonData(mon, 35, NULL);
    case 0x46 ... 0x47:
        return (UpcFr_GetMonData(mon, 36, NULL) | UpcFr_GetMonData(mon, 37, NULL) << 7 | UpcFr_GetMonData(mon, 38, NULL) << 11 | UpcFr_GetMonData(mon, 49, NULL) << 15) >> 8 * (off & 1);
    case 0x48 ... 0x4B:
        return (UpcFr_GetMonData(mon, 66, NULL) | UpcFr_GetMonData(mon, 45, NULL) << 30 | (u32)(GetMonData(mon, MON_DATA_ABILITY_NUM) > 1) << 31) >> 8 * (off & 3);
    }
    return off >= 0x50 ? ((u8 *)mon)[off] : 0;
}

u32 UpcFr_MonPeek(u8 *at, u32 how)
{
    u32 i, off = how & 0xFF, value = 0;
    struct Pokemon *mon = (struct Pokemon *)UpcMonBase(at, &off);

    for (i = 0; i < how >> 8; i++)
        value |= (UpcMonByte(mon, off + i) & 0xFF) << 8 * i;
    return value;
}

void UpcFr_MonPoke(u8 *at, u32 how, u32 value)
{
    u32 off = how & 0xFF, size = how >> 8;
    struct Pokemon *mon = (struct Pokemon *)UpcMonBase(at, &off);
    u8 bytes[4] = {value, value >> 8, value >> 16, value >> 24};

    if (off < 8)
        memcpy((u8 *)mon + off, bytes, size);
    else if (off == 0x20 && size == 2)
        UpcFr_SetMonData(mon, 11, bytes);
    else if (off == 0x22 && size == 2)
        UpcFr_SetMonData(mon, 12, bytes);
    else if (off == 0x24 && size == 4)
        UpcFr_SetMonData(mon, 25, bytes);
    else if (off == 0x28 || off == 0x29 || off == 0x2A)
        UpcFr_SetMonData(mon, off == 0x28 ? 21 : off == 0x29 ? 32 : 38, bytes);
    else if (off >= 0x2C && off < 0x34 && size == 2)
        UpcFr_SetMonData(mon, 13 + (off - 0x2C) / 2, bytes);
    else if (off >= 0x34 && off < 0x38 && size == 1)
        UpcFr_SetMonData(mon, 17 + off - 0x34, bytes);
    else if (off >= 0x38 && off < 0x3E && size == 1)
        UpcFr_SetMonData(mon, 26 + off - 0x38, bytes);
    else if (off == 0x44 || off == 0x45)
        UpcFr_SetMonData(mon, off == 0x44 ? 34 : 35, bytes);
    else if ((off == 0x4B && size == 1) || (off == 0x48 && size == 4))       // the highest bit: the hidden Ability
    {
        u32 hidden = bytes[size - 1] >> 7, ability = GetMonData(mon, MON_DATA_ABILITY_NUM);

        if (size == 4)
        {
            u32 i;

            for (i = 0; i < NUM_STATS; i++)
            {
                u32 iv = value >> 5 * i & 31;

                SetMonData(mon, MON_DATA_HP_IV + i, &iv);
            }
        }
        if (hidden != (ability > 1))
        {
            ability = hidden ? 2 : mon->box.personality & 1;
            SetMonData(mon, MON_DATA_ABILITY_NUM, &ability);
        }
    }
}
"""),
    "BeginEvolutionScene": ("UpcFr_Evolve", "\nvoid UpcFr_Evolve(struct Pokemon *mon, u16 species, bool8 canStop, u8 which)\n{\n    BeginEvolutionScene(mon, UpcSpecies(species), canStop, which);\n}\n"),
    "Task_BeginEvolutionScene": ("UpcFr_Nothing", ""), "RedrawListMenu": ("RedrawListMenu", ""),
    "SetPartyHPBarSprite": ("UpcFr_IconAnim", """
void UpcFr_IconAnim(struct Sprite *sprite, u8 anim)
{
    sprite->animNum = anim;
    sprite->animDelayCounter = 0;
    sprite->animCmdIndex = 0;
}
"""),
    "BlitMenuInfoIcon": ("UpcFr_InfoIcon", """
void UpcFr_InfoIcon(u8 window, u8 icon, u16 x, u16 y)
{
    static const u8 sTypes[] = {TYPE_NORMAL, TYPE_FIGHTING, TYPE_FLYING, TYPE_POISON, TYPE_GROUND, TYPE_ROCK, TYPE_BUG, TYPE_GHOST, TYPE_STEEL, TYPE_MYSTERY, TYPE_FIRE,
                                TYPE_WATER, TYPE_GRASS, TYPE_ELECTRIC, TYPE_PSYCHIC, TYPE_ICE, TYPE_DRAGON, TYPE_DARK};

    if (icon == 24)                                 // the public engine's Fairy
        icon = TYPE_FAIRY + 1;
    else if (icon > ARRAY_COUNT(sTypes))            // the words Type, Power, Accuracy, PP, Effect
        icon = MENU_INFO_ICON_TYPE + icon - 19;
    else if (icon != 0)
        icon = sTypes[icon - 1] + 1;
    BlitMenuInfoIcon(window, icon, x, y);
}
"""),
    "InitHeap": ("UpcFr_InitHeap", "\nvoid UpcFr_InitHeap(void *at, u32 size)\n{\n    InitHeap(gHeap, HEAP_SIZE);\n}\n"),
    "LZ77UnCompWram": ("UpcFr_LzWram", "\nvoid UpcFr_LzWram(const u32 *from, void *to)\n{\n    DecompressDataWithHeaderWram(from, to);\n}\n"),
    "LZ77UnCompVram": ("UpcFr_LzVram", ""),
    "palette_bg_faded_fill_black": ("UpcFr_FadedBlack", "\nvoid UpcFr_FadedBlack(void)\n{\n    CpuFastFill16(RGB_BLACK, gPlttBufferFaded, PLTT_SIZE);\n}\n"),
    "CreateMonSprite_PicBox": ("UpcFr_MonPicBox", """
u32 UpcFr_MonPicBox(u16 species, s16 x, s16 y, u8 unused)
{
    u32 id = CreateMonPicSprite(UpcSpecies(species), FALSE, 0x8000, TRUE, x, y, 0, species);

    PreservePaletteInWeather(IndexOfSpritePaletteTag(species) + 0x10);
    return id;
}
"""), "SpriteCB_MonIcon": ("SpriteCB_MonIcon", ""), "WaitAnimForDuration": ("WaitAnimForDuration", ""), "PlayerFaceDirection": ("UpcFr_FaceDirection", "\nvoid UpcFr_FaceDirection(u8 direction)\n{\n    PlayerFaceDirection(direction);\n}\n"),
    "GetObjectEventIdByLocalIdAndMap": ("GetObjectEventIdByLocalIdAndMap", ""),
    "GetCollisionInDirection": ("UpcFr_Collision", "\nu32 UpcFr_Collision(struct ObjectEvent *object, u8 direction)\n{\n    return GetCollisionInDirection(object, direction);\n}\n"),
    "ShowSelectMovePokemonSummaryScreen": ("UpcFr_SelectMove", """
void UpcFr_SelectMove(struct Pokemon *party, u8 which, u8 last, MainCallback after, u16 move)
{
    ShowSelectMovePokemonSummaryScreen(gParties[B_TRAINER_PLAYER], which, after, UpcMove(move));
}
"""),
    "ObjectEventSetGraphicsId": ("UpcFr_ObjectGraphics", """
void UpcFr_ObjectGraphics(struct ObjectEvent *object, u16 graphics)
{
    u32 id = graphics & 0x4000 ? graphics & 0x3FFF : UpcFrGraphics(graphics);      // 0x4000: the port's own number, from UpcFr_AvatarGraphics

    if (id != 0xFFFF)
        ObjectEventSetGraphicsId(object, id);
}
"""),
    "ChooseWildMonIndex_Land": ("UpcFr_LandSlot", """
u32 UpcFr_LandSlot(void)
{
    static const u8 sUpTo[] = {20, 40, 50, 60, 70, 80, 85, 90, 94, 98, 99};
    u32 i, roll = Random() % 100;

    for (i = 0; i < ARRAY_COUNT(sUpTo) && roll >= sUpTo[i]; i++)
        ;
    return i;
}
"""),
    "GenerateWildMon": ("UpcFr_WildMon", """
void UpcFr_WildMon(u16 species, u8 level, u8 slot)
{
    CreateWildMon(UpcSpecies(species), level);
}
"""),
})
WRAPPERS = {k: v for k, v in WRAPPERS.items() if v}

SAFE = set("""
AddScrollIndicatorArrowPairParameterized BoxMonAtToMon BoxMonRestorePP CalcCenterToCornerVec CalculateMonStats CalculatePlayerPartyCount CompactPartySlots
ConvertIntToDecimalStringN CpuSet CreateTask DestroySprite DestroySpriteAndFreeResources DestroyTask DisableInterrupts DrawStdFrameWithCustomTileAndPalette EnableInterrupts FadeScreen
FindTaskIdByFunc FreeAllSpritePalettes FreeOamMatrix FreeSpriteOamMatrix FreeSpritePaletteByTag FreeSpriteTilesByTag FuncIsActiveTask GetBoxNamePtr GetCurrentWeather
GetFaceDirectionMovementAction GetGameStat GetGpuReg GetMonEVCount GetMonGender GetMonNickname GetNationalPokedexCount GetVarPointer HasAllMons IncrementGameStat InitAnimArcTranslation
InitPulseBlend InitPulseBlendPaletteSettings InitSpriteAffineAnim IsFanfareTaskInactive IsMonShiny IsWeatherNotFadingIn LoadStdWindowGfx MarkUsedPulseBlendPalettes
ObjectEventClearHeldMovement ObjectEventClearHeldMovementIfActive ObjectEventClearHeldMovementIfFinished ObjectEventCheckHeldMovementStatus ObjectEventIsHeldMovementActive
PlayRainStoppingSoundEffect PreservePaletteInWeather ResetPaletteFade ResetPreservedPalettesInWeather ResetSpriteData ResetTasks RunTasks ScanlineEffect_Stop ScriptContext_Enable
ScriptContext_Stop SetBoxMonAt SetContinueGameWarpStatus SetGpuReg SetGpuRegBits ClearGpuRegBits SetHBlankCallback SetMainCallback2 SetVBlankCallback SpriteCallbackDummy StartSpriteAffineAnim
StartSpriteAnim StartSpriteAnimIfDifferent StorageGetCurrentBox StringAppend StringAppendN StringCompare StringCompareN StringCopy StringCopyN StringCopy_Nickname StringExpandPlaceholders
StringFill StringFillWithTerminator StringLength TranslateAnimHorizontalArc TranslateAnimVerticalArc UnloadPulseBlend UnmarkUsedPulseBlendPalettes UpdatePulseBlend VarGet VarSet
WaitForVBlank ZeroBoxMonData ZeroEnemyPartyMons ZeroMonData ZeroPlayerPartyMons m4aSoundMode PlayerFreeze StopPlayerAvatar IsPlayerStandingStill AnimateSprites BuildOamBuffer LoadOam
IsSEPlaying PrintCoinsString HideCoinsWindow ShowCoinsWindow StopMapMusic HideMapNamePopUpWindow
ProcessSpriteCopyRequests TransferPlttBuffer ClearWindowTilemap CopyWindowToVram DeactivateAllTextPrinters DecompressAndCopyTileDataToVram FreeAllWindowBuffers FreeTempTileDataBuffersIfPossible ResetTempTileDataBuffers LoadMonIconPalettes
Menu_LoadStdPalAt ListMenu_ProcessInput TrySavingData MapGridGetMetatileIdAt GetSpritePaletteTagByPaletteNum ClearContinueGameWarpStatus
FreeMonIconPalettes LoadSpriteSheet ScriptContext_SetupScript GetXYCoordsOneStepInFrontOfPlayer
RunTextPrinters AnimTranslateLinear InitAnimLinearTranslation StartAnimLinearTranslation StoreSpriteCallbackInData6 IsCryPlaying ClearPokemonCrySongs UpdateMonIconFrame
FadeOutBGM IsDma3ManagerBusyWithBgCopy SetOamMatrixRotationScaling PlayerGetDestCoords WarpFadeOutScreen ResetInitialPlayerAvatarState
""".split())

HEAD = """// Written by upc.relink: what the hack's own routines (asm/upc_relinked.s) call in the port.
#include "global.h"
#include "bg.h"
#include "decompress.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "event_object_lock.h"
#include "util.h"
#include "field_player_avatar.h"
#include "field_screen_effect.h"
#include "fieldmap.h"
#include "gpu_regs.h"
#include "item.h"
#include "item_icon.h"
#include "list_menu.h"
#include "load_save.h"
#include "m4a.h"
#include "main.h"
#include "map_name_popup.h"
#include "malloc.h"
#include "menu.h"
#include "money.h"
#include "naming_screen.h"
#include "battle.h"
#include "evolution_scene.h"
#include "wild_encounter.h"
#include "help_system.h"
#include "text_window.h"
#include "pokemon_summary_screen.h"
#include "bike.h"
#include "coins.h"
#include "overworld.h"
#include "palette.h"
#include "party_menu.h"
#include "pokedex.h"
#include "pokemon.h"
#include "pokemon_icon.h"
#include "pokemon_storage_system.h"
#include "region_map.h"
#include "save.h"
#include "shop.h"
#include "trainer_pokemon_sprites.h"
#include "field_effect.h"
#include "random.h"
#include "rtc.h"
#include "script.h"
#include "script_pokemon_util.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "window.h"
#include "bg.h"
#include "daycare.h"
#include "field_weather.h"
#include "frontier_util.h"
#include "gpu_regs.h"
#include "menu_helpers.h"
#include "field_camera.h"
#include "load_save.h"
#include "field_effect_helpers.h"
#include "constants/battle.h"
#include "constants/quest_log.h"
#include "constants/rgb.h"
#include "metatile_behavior.h"
#include "scanline_effect.h"
#include "script_menu.h"
#include "tileset_anims.h"
#include "constants/event_objects.h"
#include "constants/field_effects.h"
#include "constants/metatile_behaviors.h"
#include "constants/hold_effects.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/region_map_sections.h"
#include "constants/songs.h"

#ifndef UPC_FONT_OWN
#define UPC_FONT_OWN FONT_NORMAL
#endif

static const u16 sSpecies[] = {/*SPECIES*/};
static const u16 sItems[] = {/*ITEMS*/};
static const u16 sMoves[] = {/*MOVES*/};
static const u16 sSongs[] = {/*SONGS*/};
static const u16 sFlags[][2] = {/*FLAGS*/{0xFFFF, 0xFFFF}}; // FireRed's number, the port's, where they differ
static const u16 sMaps[][2] = {/*MAPS*/};

static u32 To(const u16 *table, u32 count, u32 id)
{
    return id < count && table[id] != 0 ? table[id] : id;
}

static u32 From(const u16 *table, u32 count, u32 id)
{
    u32 i;

    if (id < count && table[id] == id)
        return id;
    for (i = 1; i < count; i++)
    {
        if (table[i] == id)
            return i;
    }
    return id;
}

static UNUSED u32 UpcSpecies(u32 id) { return To(sSpecies, ARRAY_COUNT(sSpecies), id); }
static UNUSED u32 UpcItem(u32 id) { return To(sItems, ARRAY_COUNT(sItems), id); }
static UNUSED u32 UpcMove(u32 id) { return To(sMoves, ARRAY_COUNT(sMoves), id); }
static UNUSED u32 UpcSong(u32 id) { return To(sSongs, ARRAY_COUNT(sSongs), id); }
static EWRAM_DATA u16 sFrSpecies[64][2] = {0}; // the last answers: a look through the boxes asks for hundreds
static UNUSED u32 UpcFrSpecies(u32 id)
{
    u16 *known = sFrSpecies[id % ARRAY_COUNT(sFrSpecies)];

    if (known[0] != id || id == 0)
    {
        known[1] = From(sSpecies, ARRAY_COUNT(sSpecies), id);
        known[0] = id;
    }
    return known[1];
}
static UNUSED u32 UpcFrItem(u32 id) { return From(sItems, ARRAY_COUNT(sItems), id); }
static UNUSED u32 UpcFrMove(u32 id) { return From(sMoves, ARRAY_COUNT(sMoves), id); }

static UNUSED u32 UpcFlag(u32 id)
{
    u32 low = 0, high = ARRAY_COUNT(sFlags) - 1; // sorted by the first number: some routines ask thousands of times in one go

    while (low < high)
    {
        u32 i = (low + high) / 2;

        if (sFlags[i][0] < id)
            low = i + 1;
        else
            high = i;
    }
    return sFlags[low][0] == id ? sFlags[low][1] : id;
}

// the position and map as FireRed numbers them, and the clock as the public clock routines keep it
struct UpcFrSaveBlock1 { struct Coords16 pos; struct WarpData warps[5]; u16 unused; u8 weather; u8 weatherStage; };
static EWRAM_DATA struct UpcFrSaveBlock1 sSaveBlock1 = {0};
struct UpcFrSaveBlock1 *const gUpcFrSaveBlock1Ptr = &sSaveBlock1;
EWRAM_DATA struct { u16 year; u8 unused; u8 month; u8 day; u8 dayOfWeek; u8 hour; u8 minute; u8 second; } gUpcFrClock = {0};

void UpcRelinkSync(void)
{
    u32 i, j;
    struct SiiRtcInfo rtc = {0};

    sSaveBlock1.pos = gSaveBlock1Ptr->pos;
    sSaveBlock1.weather = gSaveBlock1Ptr->weather;
    sSaveBlock1.weatherStage = gSaveBlock1Ptr->weatherCycleStage;
    for (j = 0; j < 5; j++)     // location, continueGameWarp, dynamicWarp, lastHealLocation, escapeWarp
    {
        struct WarpData *warp = &sSaveBlock1.warps[j];
        u32 map;

        *warp = (&gSaveBlock1Ptr->location)[j];
        map = (warp->mapNum & 0xFF) | ((warp->mapGroup & 0xFF) << 8);
        warp->mapGroup = warp->mapNum = -1;
        for (i = 0; i < ARRAY_COUNT(sMaps); i++)
        {
            if (sMaps[i][0] == map)
            {
                warp->mapGroup = sMaps[i][1];
                warp->mapNum = sMaps[i][1] >> 8;
                break;
            }
        }
    }
    RtcGetInfo(&rtc);
    gUpcFrClock.year = 2000 + ConvertBcdToBinary(rtc.year);
    gUpcFrClock.month = ConvertBcdToBinary(rtc.month);
    gUpcFrClock.day = ConvertBcdToBinary(rtc.day);
    gUpcFrClock.dayOfWeek = rtc.dayOfWeek;
    gUpcFrClock.hour = ConvertBcdToBinary(rtc.hour);
    gUpcFrClock.minute = ConvertBcdToBinary(rtc.minute);
    gUpcFrClock.second = ConvertBcdToBinary(rtc.second);
}
"""


# ---- taking a routine apart ----------------------------------------------------------------------------------------------------
def _sx(v: int, bits: int) -> int:
    return v - (1 << bits) if v & 1 << (bits - 1) else v


CASE = {  # gcc's helpers for a switch: signed or not, byte or halfword entries that follow the call
    b"\x02\xb4\x71\x46\x49\x08\x49\x00\x09\x5c\x49\x00\x8e\x44\x02\xbc\x70\x47": ("B", 1), b"\x02\xb4\x71\x46\x49\x08\x49\x00\x09\x56\x49\x00\x8e\x44\x02\xbc\x70\x47": ("b", 1),
    b"\x03\xb4\x71\x46\x49\x08\x40\x00\x49\x00\x09\x5a\x49\x00\x8e\x44\x03\xbc\x70\x47": ("H", 2), b"\x03\xb4\x71\x46\x49\x08\x40\x00\x49\x00\x09\x5e\x49\x00\x8e\x44\x03\xbc\x70\x47": ("h", 2)}


def leaf(d: bytes, o: int, most: int = 80) -> bool:
    """Whether a routine without a push can stand at o: until its way out (or a push further on) it may only use r0 to r3, and nothing in it is no
    instruction. Four or five such halfwords in a row do not come about by chance in pictures, tables or text."""
    far, left = 0, False
    for k in range(most):
        w = d[o + 2 * k] | d[o + 2 * k + 1] << 8
        t, low = w >> 12, ()
        if w == 0x4770:
            if k >= far:
                return k >= 1
            left = True
            continue
        if w >> 8 == 0xB5:
            return k >= 1
        if w < 0x20:                                           # movs rX, rY with X..Y both below 4, but not 0000
            if w == 0:
                return False
            low = (w & 7, w >> 3 & 7)
        elif t in (0, 1):
            low = (w & 7, w >> 3 & 7) + ((w >> 6 & 7,) if w >> 10 == 6 else ())
        elif t in (2, 3) or w >> 11 == 9:
            low = (w >> 8 & 7,)
        elif w >> 10 == 0x10:
            low = (w & 7, w >> 3 & 7)
        elif t == 5:
            low = (w & 7, w >> 3 & 7, w >> 6 & 7)
        elif t in (6, 7, 8):
            low = (w & 7, w >> 3 & 7)
        elif t == 0xD and w >> 8 < 0xDE or w >> 11 == 0x1C:
            x = w & 0xFF if t == 0xD else w & 0x7FF
            half = 0x80 if t == 0xD else 0x400
            x = k + 2 + x - 2 * half * (x >= half)
            if t == 0xE and x <= k >= far:
                return left                                # back to the way out seen before
            if not 0 <= x < most:
                return False
            far = max(far, x)
        elif w in (0x46C0,):
            continue
        else:
            return False
        if any(r > 3 for r in low):
            return False
    return False


_ENDS: list | None = None


def fr_end(o: int) -> int:
    """Where the FireRed table that o lies in ends (o when it is in none): data/fr_sizes.json, starts as steps from the one before, and lengths."""
    global _ENDS
    if _ENDS is None:
        raw, at, _ENDS = json.loads((Path(__file__).parent / "data/fr_sizes.json").read_text()), 0, []
        for step, size in zip(raw[::2], raw[1::2]):
            at += step
            _ENDS.append((at, at + size))
    i = bisect.bisect_right(_ENDS, (o, 1 << 30)) - 1
    return _ENDS[i][1] if i >= 0 and o < _ENDS[i][1] else o


def mon_thunk(i: tuple) -> str:
    _, load, rd, rb, ro, imm, off, size, signed = i
    return f"UpcMon{'Get' if load else 'Set'}_r{rd}_r{rb}_{'r' + str(ro) if ro is not None else imm}_{off}_{size}{'s' if signed else ''}"


def lz_size(d: bytes, o: int) -> int:
    """Bytes of the compressed data at o, 0 when it is not any."""
    if o & 3 or d[o] != 0x10:
        return 0
    want, p, n = int.from_bytes(d[o + 1:o + 4], "little"), o + 4, 0
    if not 8 <= want <= 0x10000 or want & 3:
        return 0
    while n < want:
        if p >= len(d):
            return 0
        flags = d[p]
        p += 1
        for b in range(8):
            if n >= want:
                break
            if flags << b & 0x80:
                back = ((d[p] & 15) << 8 | d[p + 1]) + 1
                if back > n:
                    return 0
                n += (d[p] >> 4) + 3
                p += 2
            else:
                n, p = n + 1, p + 1
    return (p + 3 & ~3) - o if n == want else 0


class Linker:
    def __init__(self, data: bytes, base: bytes) -> None:
        self.d, self.base = data, base
        self.by_addr = api()["by_addr"]
        self.same = set(api()["same"]) & SAFE
        self.ram = sorted({(int(a, 16), n) for n, a in api()["ram"].items() if RAM.get(n)} | {(a, n) for n, a in EXTRA_RAM.items()})
        self.str1 = next((a for a, n in self.ram if n == "gStringVar1"), 0)
        self.funcs: dict[int, dict] = {}          # hack routine -> its instructions, once accepted
        self.objects: dict[int, int] = {}         # hack data -> size
        self.private: set[int] = set()            # the hack's own variables, by address
        self.wrappers: set[str] = set()
        self.calls: set[str] = set()              # port functions named
        self.refused: dict[int, str] = {}
        self.args: dict[int, dict[int, tuple]] = {}   # a routine -> which of its arguments are a Pokemon or a person on the map
        self.stale: set[int] = set()                  # routines read before that was known
        self.reach: dict[int, int] = {}           # data a routine works from -> how far it goes from there
        self.known_scripts: set[int] = set()      # where the maps' scripts begin
        self.scripts: set[int] = set()            # the hack's scripts the routines start
        self.own: dict[str, str] = {}             # routines written out in C: label -> text
        self.externs: set[str] = set()            # declarations those need
        self.stubs: dict[int, str] = {}           # routines only a table names, left out
        self.known: dict[int, int] = {}           # tables whose length is known: offset -> bytes
        self._targets: list[int] | None = None
        # where a hack sends a FireRed function to a new version of its own, a call to that version means the function
        self.replaced: dict[int, int] = {}
        for a in self.by_addr:
            o = a - ROM
            if o + 12 < len(data) and data[o:o + 8] != base[o:o + 8]:
                for p in (o, o + 2):
                    h, b = struct.unpack_from("<2H", data, p)
                    if h >> 11 == 9 and b >> 7 == 0x8E and (b >> 3 & 15) == (h >> 8 & 7):
                        t = struct.unpack_from("<I", data, ((p + 4) & ~3) + 4 * (h & 255))[0]
                        if t >> 24 in (8, 9) and t & 1:
                            self.replaced.setdefault((t & ~1) - ROM, o)
                        break

    # -- things in the ROM
    def targets(self) -> list[int]:
        """Every offset some word of the ROM points at: the borders between its objects."""
        if self._targets is None:
            n = len(self.d) // 4
            hi = ROM + len(self.d)
            self._targets = sorted({(w & ~1) - ROM for w in struct.unpack_from(f"<{n}I", self.d) if ROM <= w < hi})
        return self._targets

    def _u16(self, o: int) -> int:
        if o < 0 or o + 2 > len(self.d):
            raise Refused("runs off the end of the ROM")
        return struct.unpack_from("<H", self.d, o)[0]

    def _u32(self, o: int) -> int:
        if o < 0 or o + 4 > len(self.d):
            raise Refused("reads past the end of the ROM")
        return struct.unpack_from("<I", self.d, o)[0]

    def written_out(self, o: int) -> str | None:
        """A routine of the hack's that upc/own_routines.py has in C, called by another."""
        label = self.own_routine(ROM + o | 1)
        if label is None and ROM + o | 1 in self.refused and "its routine" in self.refused[ROM + o | 1]:
            raise Refused(self.refused[ROM + o | 1])
        return label

    def fr_function(self, o: int) -> str | None:
        """The port's function for the FireRed function at offset o: its name, or None when the code there is the hack's own."""
        name = self.by_addr.get(ROM + self.replaced.get(o, o))
        if name is None:
            if (o < 0x160000 or 0x1D0000 <= o < 0x1EA000) and self.d[o:o + 16] == self.base[o:o + 16]:
                raise Refused(f"calls an unnamed FireRed routine at {ROM + o:#x}")
            return None
        if name in WRAPPERS:
            self.wrappers.add(name)
            return WRAPPERS[name][0]
        if name in self.same:
            self.calls.add(name)
            return name
        raise Refused(f"calls {name}")

    def ram_symbol(self, v: int) -> tuple[str, tuple | None]:
        base, names = SPECIAL_VARS
        if base <= v < base + 2 * len(names):
            return f"gSpecialVar_{names[(v - base) // 2]}" + ("+1" if v & 1 else ""), None
        if v == self.str1 - 1:                         # a string's last letter, by its length
            return "gStringVar1-1", None
        for a, n in self.ram:
            expr, size, kind = RAM[n]
            if a <= v < a + size:
                return expr + (f"+{v - a}" if v > a else ""), (kind, v - a) if kind else None
        if any(lo <= v < hi for lo, hi in HACK_RAM):
            self.private.add(v)
            return f"gUpcHackRam_{v:08X}", None
        i = bisect.bisect_right(api()["ram_sorted"], [v, "~"]) - 1
        raise Refused(f"uses {api()['ram_sorted'][i][1] if i >= 0 else '?'}+{v - api()['ram_sorted'][i][0]:#x} ({v:#x})")

    # -- code
    def routine(self, start: int, need: list[int]) -> dict:
        """The instructions of one routine. Adds the hack routines and data it uses to `need`."""
        from . import own_routines
        ins: dict[int, tuple] = {}
        lits: dict[int, int] = {}
        lit_syms: dict[int, str] = {}
        tables: dict[int, tuple] = {}
        given = self.args.get(start, {})                             # what those that call it hand over
        work = [(start, tuple([given.get(r, ("arg", r)) for r in range(4)] + [None] * 12))]
        seen: set[int] = set()
        jumps: dict[int, list[int]] = {}
        came: dict[int, int] = {}                                    # register -> the pool word it was last loaded from

        def literal(v: int):
            """(symbol, type) of a pool word"""
            top = v >> 24
            if top in (8, 9) and v - ROM < len(self.d):
                o = v - ROM
                if v & 1 and not 0x1EA000 <= o < 0x71A000 and (self.looks_like_code(o & ~1) or v & ~1 in fr_starts() and self.d[o - 1:o + 11] == self.base[o - 1:o + 11]):
                    n = self.written_out(o & ~1) or self.fr_function(o & ~1)
                    if n is None:
                        need.append(("code", o & ~1))
                        return f"UpcCode_{(o & ~1) + ROM:08X}", None
                    if n.startswith("UpcOwn_"):
                        return n, None
                    return n, ("fn", v)
                if v in api_data() or 0x0825E45C < v < 0x0825E4DC:
                    return api_data().get(v) or f"gBitTable+{v - 0x0825E45C}", None
                if o < 0x1E9000 and self.d[o:o + 16] == self.base[o:o + 16] and not self.text_size(o):
                    raise Refused(f"uses FireRed's data at {v:#x}")
                need.append(("data", o))
                self._reaches(v, v)
                return f"UpcData_{v:08X}", ("dat", v, v)
            if top in (2, 3):
                name, kind_ = self.ram_symbol(v)
                return name, kind_ or (("own", v) if name.startswith("gUpcHackRam_") else None)
            return None, v

        while work:
            o, regs = work.pop()
            regs = list(regs)
            while o not in seen:
                seen.add(o)
                if (patch := own_routines.patch(self.d, o)):         # a few instructions replaced by a call to C
                    ins[o] = ("bl", self.own_label(o, patch[1]))
                    ins[o + 4] = ("b", patch[0])
                    if patch[2]:                                     # what it gives goes to the register the routine wants it in
                        ins[o + 4], ins[o + 6] = ("raw", patch[2]), ("b", patch[0])
                    regs[0:4] = [None] * 4
                    o = patch[0]
                    continue
                if len(seen) > MAX_CODE:
                    raise Refused("too long")
                h = self._u16(o)
                rd, rs, rn = h & 7, h >> 3 & 7, h >> 6 & 7
                op = h >> 11
                ins[o] = ("raw", h)
                nxt = o + 2
                if op == 9:                                          # ldr rd,[pc]
                    l = ((o + 4) & ~3) + 4 * (h & 255)
                    v = self._u32(l)
                    lits[l] = v
                    s, t = literal(v)
                    if s:
                        came[h >> 8 & 7] = l
                        lit_syms[l] = s
                    ins[o] = ("ldr", h >> 8 & 7, l)
                    regs[h >> 8 & 7] = t if s else ("#", v)
                elif op == 0x1E:                                     # bl
                    l = self._u16(o + 2)
                    if l >> 11 != 0x1F:
                        raise Refused("not a call")
                    t = o + 4 + _sx((h & 0x7FF) << 12 | (l & 0x7FF) << 1, 23)
                    via = regs[self._u16(t) >> 3 & 15] if self._u16(t) >> 7 == 0x8E and (self._u16(t) >> 3 & 15) < 13 else None
                    callee = self.by_addr.get(via[1] & ~1 if via and via[0] == "fn" else ROM + t)
                    case = next((v for k, v in CASE.items() if self.d[t:t + len(k)] == k), None)
                    for r in range(4):
                        if case is None and regs[r] and regs[r][0] in ("SB1", "SB1P") and not (r == 0 and callee in MONEY and regs[r] == ("SB1", 0x290)):
                            raise Refused("passes the save data on")
                    if callee in TAKES_MON and regs[0] and regs[0][0] == "arg" and regs[0][1] not in given:
                        self.args.setdefault(start, {})[regs[0][1]] = ("MON", 0)     # so it was handed a Pokemon: read again with that known
                    if regs[0] and regs[0][0] == "own" and regs[0][-1] == "indexed":
                        raise Refused("fills an array of the hack's own memory")
                    if callee in ("memset", "memcpy") and regs[0] and regs[0][0] == "own" and not (regs[2] and regs[2][0] == "#" and regs[2][1] <= 64):
                        raise Refused("fills a block of the hack's own memory")      # only the variables it names have room in the port
                    if callee == "ScriptContext_SetupScript" and regs[0] and regs[0][0] == "dat" and regs[0][1] == regs[0][2]:      # starts one of the hack's scripts
                        v = regs[0][1]
                        lit_syms[came[0]] = f"UpcScript_{v:08X}"
                        while ("data", v - ROM) in need:
                            need.remove(("data", v - ROM))
                        self.scripts.add(v)
                    nxt = o + 4
                    if case:
                        fmt, size = case
                        n = next((self._u16(p) & 255 for p in range(o - 4, o - 30, -2) if self._u16(p) >> 11 == 5 and self._u16(p + 2) >> 8 in (0xD8, 0xD9)), None)
                        if n is None:
                            raise Refused("a switch of unknown length")
                        rows = struct.unpack_from(f"<{n + 1}{fmt}", self.d, nxt)
                        dests = [nxt + 2 * r for r in rows]
                        tables[nxt] = (size, dests)
                        ins[o] = ("switch", f"UpcSwitch{size}")
                        for x in dests:
                            work.append((x, tuple(regs)))
                        break
                    if self._u16(t) >> 7 == 0x8E and not h & 0 and self._u16(t) & 7 == 0 and (self._u16(t) >> 3 & 15) < 13:     # bl to `bx rN`
                        ins[o] = ("bx", self._u16(t) >> 3 & 15)
                    else:
                        n = self.written_out(t) or self.fr_function(t)
                        if n is None:
                            for r in range(4):
                                if regs[r] and regs[r][0] in ("MON", "OBJ") and self.args.setdefault(t, {}).get(r, (0, 0))[0] != regs[r][0]:
                                    self.args[t][r] = regs[r]
                                    self.stale.add(t)
                            need.append(("code", t))
                        ins[o] = ("bl", n or f"UpcCode_{ROM + t:08X}")
                    regs[0:4] = [None] * 4
                    regs[12] = None
                elif h >> 12 == 0xD:
                    c = h >> 8 & 15
                    if c == 15:                                      # svc
                        if h & 255 not in (0x05, 0x06, 0x07, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0E, 0x0F, 0x11, 0x12):
                            raise Refused(f"BIOS call {h & 255:#x}")
                        regs[0:4] = [None] * 4
                    elif c == 14:
                        raise Refused("undefined instruction")
                    else:
                        t = o + 4 + 2 * _sx(h & 255, 8)
                        ins[o] = ("bcc", c, t)
                        work.append((t, tuple(regs)))
                elif op == 0x1C:                                     # b
                    t = o + 4 + 2 * _sx(h & 0x7FF, 11)
                    ins[o] = ("b", t)
                    nxt = t
                elif h >> 8 == 0x47:                                 # bx rN
                    if h & 0x80:
                        raise Refused("undefined instruction")
                    break
                elif h >> 8 == 0xBD:                                 # pop {..pc}
                    break
                elif h >> 10 == 0x11:                                # add/cmp/mov with high registers
                    d_, s_ = rd | h >> 4 & 8, h >> 3 & 15
                    if d_ == 15 and h >> 8 & 3 == 2 and s_ < 8 and (rows := self.jump_table(o, came, lits)):      # `mov pc, rX`: a switch as agbcc makes it
                        at_, dests = rows
                        while ("data", at_) in need:
                            need.remove(("data", at_))
                        for l_ in [l_ for l_, v_ in lits.items() if v_ == ROM + at_]:
                            lit_syms[l_] = f"UpcJump_{ROM + at_:08X}"
                        jumps[at_] = dests
                        for x in dests:
                            work.append((x, tuple(regs)))
                        break
                    if d_ == 15 or s_ == 15:
                        raise Refused("computes with the program counter")
                    if h >> 8 & 3 == 2:
                        regs[d_] = regs[s_]
                    elif h >> 8 & 3 == 0:
                        regs[d_] = self._sum(regs[d_], regs[s_])
                elif op == 0x14:
                    raise Refused("an address relative to the program counter")
                elif op == 0x15:
                    regs[h >> 8 & 7] = None
                elif op == 3:                                        # add/sub register or small number
                    b = ("#", rn) if h & 0x400 else regs[rn]
                    if h & 0x200:
                        b = ("#", -b[1]) if b and b[0] == "#" else None if b is None else ("?", 0)
                        regs[rd] = self._sum(regs[rs], b, minus=True)
                    else:
                        regs[rd] = self._sum(regs[rs], b)
                elif op == 4:
                    regs[h >> 8 & 7] = ("#", h & 255)
                elif op == 5:                                        # cmp
                    pass
                elif op == 6:
                    regs[h >> 8 & 7] = r_ = self._sum(regs[h >> 8 & 7], ("#", h & 255))
                    if r_ and r_[0] == "dat":
                        self._reaches(r_[2], r_[1])
                elif op == 7:
                    regs[h >> 8 & 7] = self._sum(regs[h >> 8 & 7], ("#", -(h & 255)))
                elif op == 0:
                    v = regs[rs]
                    k = h >> 6 & 31
                    regs[rd] = ("#", v[1] << k & 0xFFFFFFFF) if v and v[0] == "#" else v if k == 0 else ("row", 1 << k) if k < 8 else None
                elif op in (1, 2):
                    regs[rd] = None
                elif h >> 10 == 0x10:                                # alu
                    if h >> 6 & 15 not in (8, 10, 11):
                        n = next((x[1] for x in (regs[rd], regs[rs]) if x and x[0] == "#"), 0) if h >> 6 & 15 == 13 else 0
                        regs[rd] = ("row", n) if 0 < n < 256 else None
                elif 0x0A <= op <= 0x13:                             # loads and stores
                    self._access(o, h, op, regs, ins)
                elif h >> 12 == 0xB:
                    if h >> 9 & 3 == 2 and h >> 11 & 1:              # pop
                        for r in range(8):
                            if h >> r & 1:
                                regs[r] = None
                    elif h >> 8 not in (0xB0, 0xB4, 0xB5, 0xBC):
                        raise Refused("not a Thumb instruction of this processor")
                elif h >> 12 == 0xC:                                 # ldmia/stmia
                    b = regs[h >> 8 & 7]
                    if b and b[0] in LAYOUT:
                        raise Refused(f"copies {b[0]} whole")
                    if h & 0x800:
                        for r in range(8):
                            if h >> r & 1:
                                regs[r] = None
                    if not (h & 0x800 and h >> (h >> 8 & 7) & 1):
                        regs[h >> 8 & 7] = None if b is None or b[0] == "#" else b
                else:
                    raise Refused("not a Thumb instruction of this processor")
                o = nxt
        uses = {i[1] for i in ins.values() if i[0] == "bl"} | set(lit_syms.values())
        return {"ins": ins, "lits": lits, "syms": lit_syms, "tables": tables, "uses": uses, "jumps": jumps}

    def jump_table(self, o: int, came: dict, lits: dict) -> tuple[int, list[int]] | None:
        """(where the table is, where its rows go) for the `mov pc` at o: the last `cmp` with a number before it says how many rows there are."""
        n = next((self._u16(p) & 255 for p in range(o - 2, o - 26, -2) if self._u16(p) >> 11 == 5 and self._u16(p + 2) >> 8 in (0xD8, 0xD9)), None)
        if n is None:
            return None
        for l in {l for l in came.values()}:
            t = lits.get(l, 0) - ROM
            if not 0 < t < len(self.d) - 4 * n - 4 or t & 3 or abs(t - o) > 0x4000:
                continue
            dests = [(self._u32(t + 4 * k) & ~1) - ROM for k in range(n + 1)]
            if all(abs(x - o) < 0x4000 for x in dests):
                return t, dests
        return None

    def border(self, base: int, o: int) -> int:
        """Where what stands at o ends: the next place something points at. gcc puts all of a file's tables behind one address and one more every 128
        bytes after it, wherever that falls, so those are no borders."""
        t = self.targets()
        i = bisect.bisect_right(t, o)
        while base >= 0x760000 and i < len(t) and t[i] > base and (t[i] - base) % 128 == 0 and t[i] - base <= 0x1000:
            i += 1
        return t[i] if i < len(t) else len(self.d)

    def _reaches(self, base: int, at: int) -> None:
        """A routine works from the address `base` and uses what is at `at`. Compilers put many tables behind one address, so all
        in between, and the table there, has to stay where it is."""
        o = at - ROM
        end = self.border(base - ROM, o)
        if 0 <= at - base < 0x1000:
            self.reach[base - ROM] = max(self.reach.get(base - ROM, 0), min(end, o + 0x800) - (base - ROM))

    @staticmethod
    def _sum(a, b, minus: bool = False):
        for x, y in ((a, b), (b, a)):
            if x and x[0] == "own":
                return ("own", x[1] + y[1], *x[2:]) if y and y[0] == "#" and y[1] < 0x1000 else ("own", x[1], "indexed")
            if x and x[0] == "dat":
                return ("dat", x[1] + y[1], x[2]) if y and y[0] == "#" and y[1] < 0x1000 else x       # an index: still in that table
        for x, y in ((a, b), (b, a)):
            if x and x[0] in LAYOUT:
                if y and y[0] in LAYOUT:
                    return None
                if y and y[0] == "#" and x[1] is not None:
                    n = x[1] + (y[1] if y[1] < 0x80000000 else y[1] - (1 << 32))
                    return (x[0], n)
                return x if x[0] in ("MON", "OBJ") else (x[0], None)  # an index: whole elements, so the offset inside one stays
        if a and b and a[0] == b[0] == "#":
            return ("#", a[1] + b[1] & 0xFFFFFFFF)
        return None

    def _access(self, o: int, h: int, op: int, regs: list, ins: dict) -> None:
        rd, rb, ro = h & 7, h >> 3 & 7, h >> 6 & 7
        if op in (0x0A, 0x0B):                                       # register offset
            kind = h >> 9 & 7
            load = kind >= 3
            size, imm = (4 if kind in (0, 4) else 2 if kind in (1, 5, 7) else 1), None
            if any(r and r[0] in POINTER for r in (regs[rb], regs[ro])):
                raise Refused("an odd use of the save pointer")
            addr = self._sum(regs[rb], regs[ro])
            if addr and addr[0] == "own" and addr[-1] == "indexed" and not load:
                raise Refused("fills an array of the hack's own memory")
            addr = addr if addr and addr[0] in LAYOUT else None
        elif op in (0x12, 0x13):                                     # sp relative
            if op == 0x13:
                regs[h >> 8 & 7] = None
            return
        else:
            size = {0x0C: 4, 0x0D: 4, 0x0E: 1, 0x0F: 1, 0x10: 2, 0x11: 2}[op]
            load = bool(op & 1)
            imm = (h >> 6 & 31) * size
            b = regs[rb]
            if b and b[0] in POINTER:
                if not load or imm or size != 4:
                    raise Refused("changes the save pointer")
                regs[rd] = (POINTER[b[0]], 0)
                return
            if b and b[0] == "own" and b[-1] == "indexed" and not load:
                raise Refused("fills an array of the hack's own memory")
            if b and b[0] == "dat":
                self._reaches(b[2], b[1] + imm)
            addr = (b[0], b[1] + imm if b[1] is not None else None) if b and b[0] in LAYOUT else None
        if addr:
            kind_, off = addr
            stride = {"MON": 100, "OBJ": 0x24}.get(kind_)
            if off is None:
                raise Refused(f"{'reads' if load else 'writes'} {kind_} at an offset worked out as it runs")
            off = off % stride if stride else off
            if kind_ == "MON" and 8 <= off < 0x50 and off + size <= 0x50 and (load or imm is not None):
                # the port keeps this part scrambled, in another order: asked for (or changed) by a call that touches no other register
                ins[o] = ("mon", load, rd, rb, ro if imm is None else None, imm or 0, off, size, op in (0x0A, 0x0B) and h >> 9 & 7 in (3, 7))
                self.wrappers |= {"UpcMonPeek", "GetMonData3", "SetMonData"}
                if load:
                    regs[rd] = None
                return
            allowed = LAYOUT[kind_][0 if load else 1]
            if any(x not in allowed for x in range(off, off + size)):
                raise Refused(f"{'reads' if load else 'writes'} {kind_}+{off:#x}")
            to = MOVED.get((kind_, off))
            if to is not None:
                if not load or size != 1 or imm is None:
                    raise Refused(f"writes {kind_}+{off:#x}")
                ins[o] = ("moved", rd, rb, imm + to - off)
        if load:
            regs[rd] = None

    # -- data
    def text_size(self, o: int) -> int:
        """Bytes of the text at o, 0 when it does not read as one."""
        end = self.d.find(b"\xff", o, o + 1000)
        if end < 0 or end == o:
            return 0
        body = self.d[o:end]
        # a button or a symbol is two bytes (F8 0C): neither counts for or against, as long as words are left
        words = re.sub(rb"[\xf8\xf9][\x00-\x1f]", b"", body, flags=re.S)
        body = words if len(words) >= 3 else body
        ok = sum(c == 0 or 0xA1 <= c <= 0xEE or c in (0xFA, 0xFB, 0xFE, 0xFD, 0xFC, 0xF0, 0x1B, 0x2D) for c in body)
        return end + 1 - o if len(body) > 1 and ok >= 0.93 * len(body) and any(0xBB <= c <= 0xEE for c in body) else 0

    def looks_like_code(self, o: int) -> bool:
        h = self._u16(o)
        if h >> 8 in (0xB4, 0xB5) or h == 0x4770 or h >> 11 == 9 or (ROM + o) in self.by_addr or leaf(self.d, o):
            return True
        # a routine need not begin with a push: a few plain instructions, then one, before anything a routine cannot have
        if self.text_size(o + 1) or self.text_size(o):
            return False
        for k in range(1, 8):
            h, was = self._u16(o + 2 * k), h
            if was >> 11 not in (0, 1, 2, 3, 4, 5, 6, 7, 9) and was >> 10 not in (0x10, 0x11) and was >> 12 not in (6, 7, 8):
                return False
            if h >> 8 == 0xB5 or h == 0x4770:
                return True
        return False

    def run_on(self, o: int, size: int, most: int = 0x2000) -> int:
        """A table's end is taken from the next place something points at, and four bytes of a picture can look like a pointer into its middle. When the
        rows before that place hold pointers in the same column and so do the rows after it, it goes on (with one row more for what ends it)."""
        end = o + size
        rom_ptr = lambda p: p + 4 <= len(self.d) and self.d[p + 3] in (8, 9) and 0x100000 < self._u32(p) - ROM < len(self.d)
        for s in (8, 12, 16, 20, 24):
            if size < 7 * s:
                break
            cols = [c for c in range(0, s, 4) if all(rom_ptr(end + c - s * k) for k in range(-1, 7) if end + c - s * k >= o)]
            if not cols or len(cols) == s // 4:
                continue
            q = end
            while all(rom_ptr(q + c) for c in cols) and q - o < most:
                q += s
            return min(q + s - o, most) if q - o < most else size
        return size

    def data(self, o: int, need: list) -> dict:
        size, packed = self.text_size(o), 0
        text = bool(size)
        if not size:
            size = self.border(o, o) - o
            packed = lz_size(self.d, o)
            size = max(self.known.get(o, packed or size), self.reach.get(o, 0))
            if size > MAX_DATA and o not in self.known:
                raise Refused(f"uses a table of unknown size at {ROM + o:#x}")
            if not packed and o not in self.known:
                size = self.run_on(o, size)
        if not text and 0x1E9000 <= o < 0x760000:            # one of FireRed's own, where it was: as long as it is there
            end = fr_end(o)
            if end - o > size and self.d[o:end] == self.base[o:end]:
                size = end - o
        syms: dict[int, str] = {}
        if not text and o not in self.known:
            # colours and tile numbers: halfwords that all begin with 08 or 09 (`08C308C3`) are no addresses
            halves = [self._u16(p) >> 8 for p in range(o + packed + (o & 1), min(o + size, o + packed + 256) - 1, 2)]
            numbers = len(halves) >= 8 and sum(h in (8, 9) for h in halves) > 0.8 * len(halves)
            # a packed picture has no addresses in it, but now and then four of its bytes look like one (Unbound's 09FC4330)
            for p in range((o + packed + 3) & ~3, o + size - 3, 4):
                v = self._u32(p)
                row = v >> 24 == 2 and not v & 3 and p - 4 in syms and self.d[p - 1] == 2        # a list of buffers: one inside a larger one is meant too
                if numbers or not row and not self.pointer_like(v):
                    continue
                if v >> 24 in (8, 9) and v - ROM < len(self.d) and v & 0xFFFFFF:
                    t = (v & ~1) - ROM
                    if v & 1 and not 0x1EA000 <= t < 0x71A000 and self.looks_like_code(t):
                        try:
                            n = self.fr_function(t)
                        except Refused as e:
                            n = self.missing(v, str(e))
                        if n is None:
                            need.append(("later", (o, p, t)))
                        syms[p] = n or f"UpcCode_{ROM + t:08X}"
                    elif v in api_data():
                        syms[p] = api_data()[v]
                    elif v - ROM in self.known_scripts:
                        self.scripts.add(v)
                        syms[p] = f"UpcScript_{v:08X}"
                    elif (v & 1 or v & 3 and v - ROM < 0x760000) and v - ROM < 0x760000 and self.d[v - ROM:v - ROM + 16] == self.base[v - ROM:v - ROM + 16] and not self.text_size(v - ROM):
                        raise Refused(f"its data points at FireRed's at {v:#x}")
                    else:
                        need.append(("data", v - ROM))
                        syms[p] = f"UpcData_{v:08X}"
                elif v >> 24 in (2, 3) and v & 0xFFFFFF:
                    if 0x02000000 <= v < 0x02040000 or 0x03000000 <= v < 0x03008000:
                        try:
                            syms[p] = self.ram_symbol(v)[0]
                        except Refused as e:
                            self.stubs[v] = str(e)
        # a word here or there reads as an address inside a short text, which then ends too early (`FC 01 09 FC 03 08` without its FF):
        # a few bytes more do no harm
        if size <= 256 and o not in self.known and not packed and b"\xff" not in self.d[o:o + size]:
            end = self.d.find(b"\xff", o + size, o + size + 8)
            size = end + 1 - o if end >= 0 else size
        return {"size": size, "syms": syms}

    def pointer_like(self, v: int) -> bool:
        """Whether a word in a table is an address at all. Tables of numbers (0x0178, 0x0200) read as one now and then, but such an
        address is in the middle of a function, off its boundary or in the memory that is handed out as the game runs."""
        top, o = v >> 24, (v & ~1) - ROM
        if top == 8 and v & 1 and o < 0x200:                # the cartridge's header is no routine
            return False
        if top in (2, 3) and not any(lo <= v < hi for lo, hi in HACK_RAM):
            i = bisect.bisect_left(api()["ram_sorted"], [v, ""])
            return i < len(api()["ram_sorted"]) and api()["ram_sorted"][i][0] == v and v >= 0x0201C000
        if top == 8 and o < 0x15F000 and not v & 1:         # among FireRed's code, not the start of a routine
            return False
        if top == 8 and o < 0x760000 and self.d[o:o + 16] == self.base[o:o + 16] and not self.text_size(v - ROM):
            return v & ~1 in fr_starts() if v & 1 or o < 0x15F000 else not v & 2
        return True

    def accept(self, addr: int) -> str | None:
        """Take in the routine at `addr` with all it needs. Returns its entry label, or None (reason in self.refused)."""
        o = (addr & ~1) - ROM
        if addr in self.refused:
            return None
        if o in self.funcs:
            return f"UpcCode_{ROM + o:08X}"
        funcs, objs, later = {}, {}, []
        keep = (set(self.private), set(self.wrappers), set(self.calls))
        todo, total, count, x = [("code", o)], 0, 0, o
        try:
            if not addr & 1:
                raise Refused("not Thumb code")
            while todo:
                kind, x = todo.pop()
                need: list = []
                if kind == "later":
                    later.append(x)
                    x = o
                    continue
                if kind == "code":
                    if (x in funcs or x in self.funcs) and x not in self.stale:
                        continue
                    self.stale.discard(x)
                    known = len(self.args.get(x, ()))
                    funcs[x] = self.routine(x, need)
                    if len(self.args.get(x, ())) > known:
                        need = []
                        funcs[x] = self.routine(x, need)
                    count += len(funcs[x]["ins"])
                    if count > MAX_CODE:
                        raise Refused("too long")
                else:
                    have = objs.get(x) or self.objects.get(x)
                    if have and have["size"] >= self.reach.get(x, 0) or have and self.text_size(x):
                        continue
                    objs[x] = self.data(x, need)
                    total += 0 if x in self.known else objs[x]["size"]
                    if total > MAX_TOTAL:
                        raise Refused("too much data")
                todo += need
        except (Refused, struct.error) as e:
            self.refused[addr] = str(e) + (f" (in {ROM + x:#x})" if x != o else "")
            self.private, self.wrappers, self.calls = keep
            return None
        self.funcs.update(funcs)
        self.objects.update(objs)
        # a routine named in a table: one that cannot be carried does nothing, the rest of the table is still good
        for obj, p, t in later:
            if self.accept(ROM + t | 1) is None:
                why = self.refused.get(ROM + t | 1, "?")
                if why.startswith(("not a ", "an address relative", "uses EWRAM_END", "undefined")):       # a number that reads as an address
                    del self.objects[obj]["syms"][p]
                else:
                    self.objects[obj]["syms"][p] = self.missing(ROM + t | 1, why)
        return f"UpcCode_{ROM + o:08X}"

    def own_routine(self, addr: int) -> str | None:
        """The label of a routine written out in upc/own_routines.py, with what it uses taken in too."""
        from . import own_routines
        label = f"UpcOwn_{addr & ~1:08X}"
        if label in self.own:
            return label
        body = own_routines.find(self.d, addr)
        if body is None:
            return None
        for a in re.findall(r"\{C:([0-9A-F]+)\}", body):
            got = self.own_routine(int(a, 16)) or self.accept(int(a, 16) | 1)
            if got is None:
                self.refused[addr] = f"its routine {a} is not carried: {self.refused.get(int(a, 16) | 1)}"
                return None
            body = body.replace(f"{{C:{a}}}", got)
            self.externs.add(f"u32 {got}();")
        for a, ptrs, n in re.findall(r"\{D:([0-9A-F]+):(p?)(\d+)\}", body):       # with its length, where other tables point into it; p: it holds pointers
            (self.reach if ptrs else self.known)[int(a, 16) - ROM] = int(n)
        body = re.sub(r"(\{D:[0-9A-F]+):p?\d+\}", r"\1}", body)
        for a in re.findall(r"\{D:([0-9A-F]+)\}", body):
            o, need = int(a, 16) - ROM, []
            if o not in self.objects:
                try:
                    self.objects[o] = self.data(o, need)
                except Refused as e:
                    self.refused[addr] = str(e)
                    return None
                todo = need
                while todo:
                    kind, x = todo.pop()
                    if kind == "data" and x not in self.objects:
                        more: list = []
                        self.objects[x] = self.data(x, more)
                        todo += more
                    elif kind == "later" and self.accept(ROM + x[2] | 1) is None:
                        self.objects[x[0]]["syms"][x[1]] = self.missing(ROM + x[2] | 1, "?")
            body = body.replace(f"{{D:{a}}}", f"UpcData_{ROM + o:08X}")
            self.externs.add(f"extern const u8 UpcData_{ROM + o:08X}[];")
        for a in re.findall(r"\{S:([0-9A-F]+)\}", body):
            self.scripts.add(int(a, 16))
            self.externs.add(f"extern const u8 UpcScript_{int(a, 16):08X}[];")
            body = body.replace(f"{{S:{a}}}", f"UpcScript_{int(a, 16):08X}")
        for a in re.findall(r"\{R:([0-9A-F]+)\}", body):
            self.private.add(int(a, 16))
            body = body.replace(f"{{R:{a}}}", f"gUpcHackRam_{int(a, 16):08X}")
        for n, (c, code) in WRAPPERS.items():
            if re.search(rf"\b{c}\b", body) and c.startswith("UpcFr"):
                self.wrappers.add(n)
        self.own[label] = body.replace("{N}", label)
        return label

    def own_label(self, o: int, body: str) -> str:
        """The label of a piece of C that stands for a few instructions at o."""
        label = f"UpcOwn_{ROM + o:08X}"
        self.own.setdefault(label, body.replace("{N}", label))
        return label

    def fr_label(self, addr: int) -> str | None:
        """A script may call one of FireRed's own functions directly: the port's function of that name."""
        n = self.by_addr.get(addr & ~1)
        if n is None or n not in WRAPPERS and self.d[(addr & ~1) - ROM:(addr & ~1) - ROM + 8] != self.base[(addr & ~1) - ROM:(addr & ~1) - ROM + 8]:
            return None
        try:
            return self.fr_function((addr & ~1) - ROM)
        except Refused:
            return None

    def missing(self, v: int, why: str) -> str:
        self.stubs[v] = why
        self.wrappers.add("ResetItemMenuIconState")
        self.wrappers.add("QuestLog_CutRecording")
        return "UpcFr_Nothing"

    def resumes(self, label: str) -> bool:
        """Whether the routine (or a task or screen it starts) wakes the script again, so a `waitstate` after it must stay."""
        seen, todo = set(), [label]
        if label in self.own:
            return bool(re.search(r"\bScriptContext_Enable\b|\bCB2_ReturnToFieldContinueScript", self.own[label]))
        while todo:
            n = todo.pop()
            if n in seen:
                continue
            seen.add(n)
            if n in ("ScriptContext_Enable", "CB2_ReturnToFieldContinueScript", "CB2_ReturnToFieldContinueScriptPlayMapMusic", "FieldCB_ContinueScriptHandleMusic"):
                return True
            m = re.fullmatch(r"Upc(Code|Data)_([0-9A-F]{8})", n)
            if m:
                x = int(m[2], 16) - ROM
                f = self.funcs.get(x) if m[1] == "Code" else self.objects.get(x)
                todo += (f["uses"] if m[1] == "Code" else f["syms"].values()) if f else []
        return False

    def touched(self, label: str) -> set[int]:
        """The script variables whose address or number the routine, or one it calls, has at hand."""
        seen, todo, out = set(), [label], set()
        if label in self.own:
            return {int(v, 16) for v in re.findall(r"gSpecialVar_(0x80\w\w)", self.own[label])} | ({0x800D} if "gSpecialVar_Result" in self.own[label] else set()) \
                | {int(v, 16) for v in re.findall(r"Var[GS]et\((0x[45]\w{3})\b", self.own[label])}
        while todo:
            n = todo.pop()
            m = re.fullmatch(r"Upc(Code|Data)_([0-9A-F]{8})", n)
            if n in seen or not m:
                continue
            seen.add(n)
            x = int(m[2], 16) - ROM
            if m[1] == "Data":
                todo += self.objects[x]["syms"].values() if x in self.objects else []
                continue
            f = self.funcs.get(x)
            if not f:
                continue
            todo += f["uses"]
            for v in f["lits"].values():
                if 0x020370B8 <= v <= 0x020370CE:
                    first = 0x8000 + (v - 0x020370B8) // 2
                    out |= {first} if first != 0x8000 else set(range(0x8000, 0x800C))       # the first one's address also serves for the rest
                elif v in (0x020370D0, 0x0203AD30):
                    out.add(0x800D if v == 0x020370D0 else 0x800E)
                elif 0x4000 <= v < 0x5200 or 0x8000 <= v < 0x8010:
                    out.add(v)
        return out

    # -- writing it out
    def assembly(self) -> str:
        cond = "eq ne cs cc mi pl vs vc hi ls ge lt gt le".split()
        out = ["@ Written by upc.relink from the hack's ROM: its own script routines, with the port's names.", "\t.syntax unified", "\t.thumb", ""]
        for x, f in sorted(self.funcs.items()):
            L = lambda t, x=x: f".L{x:X}_{t:X}"
            labels = {i[2] for i in f["ins"].values() if i[0] == "bcc"} | {i[1] for i in f["ins"].values() if i[0] == "b"} | {t for _, ds in f["tables"].values() for t in ds} | {t for ds in f.get("jumps", {}).values() for t in ds}
            pools = f["lits"]
            out += ["\t.align 2", "\t.thumb_func", f"\t.global UpcCode_{ROM + x:08X}", f"UpcCode_{ROM + x:08X}:"]
            at = None
            pending: list[int] = []
            npool = since = 0

            def pool():
                nonlocal pending, npool
                if pending:
                    out.append("\t.align 2, 0")
                    out.extend(f"{L(p)}p{npool}: .4byte {f['syms'].get(p) or hex(pools[p])}" for p in pending)
                    pending = []
                    npool += 1                                       # a value used again further on gets a copy there
            order = sorted(f["ins"])
            # a routine that keeps its return address on the stack can jump further with `bl`
            keeps = any(self._u16(o) >> 8 == 0xB5 for o in order[:12])
            go = lambda o, t: "bl" if keeps and abs(t - o) > 900 else "b"
            for k, o in enumerate(order):
                i = f["ins"][o]
                if at is not None and o != at:                       # the code before ended here
                    pool()
                if o in labels:
                    out.append(f"{L(o)}:")
                at = o + 2
                if i[0] == "raw":
                    out.append(f"\t.2byte {i[1]:#06x}")
                elif i[0] == "ldr":
                    out.append(f"\tldr r{i[1]}, {L(i[2])}p{npool}")
                    if not pending:
                        since = len(out)
                    if i[2] not in pending:
                        pending.append(i[2])
                elif i[0] == "moved":
                    _, rd, rb, off = i
                    if off < 32:
                        out.append(f"\tldrb r{rd}, [r{rb}, #{off}]")
                    else:
                        out += [f"\tadds r{rb}, #32", f"\tldrb r{rd}, [r{rb}, #{off - 32}]"] + ([] if rd == rb else [f"\tsubs r{rb}, #32"])
                elif i[0] == "mon":
                    kept = any(x[0] == "raw" and x[1] >> 8 == 0xB5 and a < o for a, x in f["ins"].items())
                    # before the routine has put its way back on the stack a call would lose it
                    out += [f"\tbl {mon_thunk(i)}"] if kept else ["\tpush {r0, lr}", f"\tbl {mon_thunk(i)}", "\tpush {r0}", "\tldr r0, [sp, #8]", "\tmov lr, r0",
                                                                  "\tpop {r0}", "\tadd sp, #8"]
                elif i[0] == "bcc":
                    # the other way round a plain branch, which reaches further
                    out += [f"\tb{cond[i[1] ^ 1]} 1f", f"\t{go(o, i[2])} {L(i[2])}", "1:"]
                elif i[0] == "b":
                    out.append(f"\t{go(o, i[1])} {L(i[1])}")
                elif i[0] == "bl":
                    out.append(f"\tbl {i[1]}")
                    at = o + 4
                elif i[0] == "bx":
                    out.append(f"\tbl UpcCallViaR{i[1]}")
                    at = o + 4
                elif i[0] == "switch":
                    size, dests = f["tables"][o + 4]
                    out += [f"\tbl {i[1]}", f"{L(o)}t:"] + [f"\t.{'2byte' if size == 2 else 'byte'} ({L(t)} - {L(o)}t) / 2" for t in dests] + ["\t.align 1, 0"]
                    at = None
                if pending and len(out) - since > 200 and i[0] == "raw" and k + 1 < len(order):   # keep pools within reach in long routines
                    out.append(f"\tb {L(o)}n")
                    pool()
                    out.append(f"{L(o)}n:")
            pool()
            for t, ds in f.get("jumps", {}).items():
                out += ["\t.align 2, 0", f"UpcJump_{ROM + t:08X}:"] + [f"\t.4byte {L(x)}" for x in ds]
            out.append("")
        used = {i[1] for f in self.funcs.values() for i in f["ins"].values() if i[0] == "bx"}
        out += ["\t.align 2"] + [f"\t.thumb_func\nUpcCallViaR{r}:\n\tbx r{r}\n" for r in sorted(used)]
        for i in sorted({i for f in self.funcs.values() for i in f["ins"].values() if i[0] == "mon"}, key=str):
            _, load, rd, rb, ro, imm, off, size, signed = i
            code = ["\t.align 2", "\t.thumb_func", f"{mon_thunk(i)}:", "\tpush {r0-r3, lr}"]
            if not load:                                             # the value first: the address may be worked out over it
                code += [f"\tldr r2, [sp, #{4 * rd}]" if rd < 4 else f"\tmovs r2, r{rd}"]
            base = f"\tldr r0, [sp, #{4 * rb}]" if rb < 4 else f"\tmovs r0, r{rb}"
            code += [base] + ([f"\tldr r1, [sp, #{4 * ro}]" if ro < 4 else f"\tmovs r1, r{ro}", "\tadds r0, r1"] if ro is not None else [f"\tadds r0, #{imm}"] if imm else [])
            code += ["\tldr r1, 1f", f"\tbl UpcFr_Mon{'Peek' if load else 'Poke'}"]
            if load and signed:
                code += [f"\tlsls r0, r0, #{32 - 8 * size}", f"\tasrs r0, r0, #{32 - 8 * size}"]
            if load:
                code.append(f"\tstr r0, [sp, #{4 * rd}]" if rd < 4 else f"\tmovs r{rd}, r0")
            out += code + ["\tpop {r0-r3, pc}", "\t.align 2", f"1:\t.4byte {off | size << 8:#x}", ""]
        sw = {i[1] for f in self.funcs.values() for i in f["ins"].values() if i[0] == "switch"}
        if "UpcSwitch1" in sw:
            out.append("\t.thumb_func\nUpcSwitch1:\n\tpush {r1}\n\tmov r1, lr\n\tlsrs r1, r1, #1\n\tlsls r1, r1, #1\n\tldrb r1, [r1, r0]\n\tlsls r1, r1, #1\n\tadd lr, r1\n\tpop {r1}\n\tbx lr\n")
        if "UpcSwitch2" in sw:
            out.append("\t.thumb_func\nUpcSwitch2:\n\tpush {r0, r1}\n\tmov r1, lr\n\tlsrs r1, r1, #1\n\tlsls r0, r0, #1\n\tlsls r1, r1, #1\n\tldrsh r1, [r1, r0]\n\tlsls r1, r1, #1\n\tadd lr, r1\n\tpop {r0, r1}\n\tbx lr\n")
        # data: objects can start inside one another, so write runs once with a label at each start
        starts = sorted(self.objects)
        k = 0
        while k < len(starts):
            a = starts[k]
            end = a + self.objects[a]["size"]
            j = k
            while j + 1 < len(starts) and starts[j + 1] < end:
                j += 1
                end = max(end, starts[j] + self.objects[starts[j]]["size"])
            syms = {p: s for x in starts[k:j + 1] for p, s in self.objects[x]["syms"].items()}
            marks = set(starts[k:j + 1])
            out.append("\t.align 2" + (f"\n\t.space {a % 4}" if a % 4 else ""))
            p, row = a, []

            def flush():
                nonlocal row
                if row:
                    out.append("\t.byte " + ", ".join(row))
                    row = []
            while p < end:
                if p in marks:
                    flush()
                    out.append(f"\t.global UpcData_{ROM + p:08X}\nUpcData_{ROM + p:08X}:")
                if p in syms and not any(p < m < p + 4 for m in marks):
                    flush()
                    out.append(f"\t.4byte {syms[p]}")
                    p += 4
                    continue
                row.append(f"{self.d[p]:#x}")
                if len(row) == 16:
                    flush()
                p += 1
            flush()
            k = j + 1
        out += ["\t.align 2", ""]
        # the variables are C's (private_c), and are named here as a place in their group
        at = {f"gUpcHackRam_{x:08X}": f"gUpcHackRam_{a:08X}_ + {x - a}" for a, _, g in self.private_groups() for x in g}
        return re.sub(r"\bgUpcHackRam_[0-9A-F]{8}\b", lambda m: at.get(m[0], m[0]), "\n".join(out))

    def private_groups(self) -> list[tuple[int, int, list[int]]]:
        """The hack's own variables as (start, size, members): neighbours stay neighbours."""
        out, group = [], []
        vs = sorted(self.private)
        for i, v in enumerate(vs):
            group.append(v)
            if i + 1 == len(vs) or vs[i + 1] - v > 32:
                a, size = group[0] & ~3, (group[-1] + 4 - (group[0] & ~3) + 3) & ~3
                out.append((a, size, group))
                group = []
        return out

    def private_c(self) -> str:
        """Storage for them."""
        return "".join(f"EWRAM_DATA u32 gUpcHackRam_{a:08X}_[{size // 4}] = {{0}};\n" for a, size, _ in self.private_groups())


# ---- joining it to the port ----------------------------------------------------------------------------------------------------
LINKER: Linker | None = None         # set while a hack's scripts are translated
BASE: bytes | None = None             # the vanilla ROM, given by the command line
SPECIALS: set[str] = set()           # entries called with `special`
ENTRIES: dict[str, str] = {}         # UpcNative_<address> -> the routine's label
CROSSING: dict[str, tuple] = {}      # the same with "__i8004" and the like -> ((variable, "item" | "species" | "move"), ...)
KINDS = {"item": "i", "species": "s", "move": "m"}


def known_tables(rom) -> dict[int, int]:
    """Tables the hack's routines read that have a known number of entries. They are copied with the hack's own numbers in them, which
    is what the routines use."""
    from . import firered, firered_data
    out = {}
    try:
        out[firered.anchor_base_stats(rom)] = firered.BASESTATS_STRUCT * firered.species_count(rom)
        at = firered.anchor_names(rom, ["stench", "drizzle", "speed boost"], firered_data.ABILITY_NAME_LEN, "ability names")
        out[at] = firered_data.ability_name_size(rom, at) * 256
    except Exception:  # noqa: BLE001 - a table that is not found is just not known
        pass
    return out


# FireRed's tables: address -> (bytes, bytes in a row, what the rows are for: s(pecies), m(oves), or None, whether they hold pointers). A hack moves
# them and its own code finds them through the pointer FireRed's code has, so nothing else in the ROM says how long they are.
FR_TABLES = {
    0x08245EE0: (4532, 11, "s", False), 0x08247094: (4615, 13, "m", False), 0x08250C04: (4260, 12, "m", False), 0x08254784: (11536, 28, "s", False),
    0x08253AE4: (3232, 0, None, False), 0x08252BC8: (3296, "mew 8 16 32", "s", False), 0x08459B7E: (824, "mew 2 4 8 12 16 20 24", "s", False),
    0x0825D7B4: (1648, 4, "s", True), 0x08259754: (16480, "evolution", "s", False), 0x084886E8: (1416, 4, "m", True), 0x0824FC40: (1014, 0, None, False),
    0x0824FB08: (312, 0, None, True), 0x0825EF0C: (2278, 0, None, False), 0x0824F1A0: (126, 0, None, False), 0x082605CC: (96, 0, None, True),
    0x0826056C: (96, 0, None, True), 0x08459B60: (30, 0, None, False), 0x0845A80C: (116, 0, None, False), 0x0824F050: (336, 0, None, False),
    0x08463E60: (100, 0, None, True), 0x0823E558: (1391, 0, None, False), 0x0825DEAD: (26, 0, None, False), 0x083D3E80: (440, 1, "s", False),
    0x08251FEE: (822, 2, "s", False), 0x08251CB8: (822, 2, "s", False), 0x08252324: (822, 2, "s", False), 0x082349CC: (1760, 4, "s", False),
    0x08235E6C: (1760, 4, "s", False), 0x0823A004: (412, 1, "s", False), 0x082528BC: (652, 0, None, True), 0x083FD5D0: (32, 0, None, True)}


def _row(d: bytes, at: int, how) -> int:
    """How long a row is where hacks changed that: for evolutions, where Bulbasaur, Ivysaur and Charmander evolve; for what can be taught, the row of
    Mew, which has nearly every bit set."""
    if isinstance(how, int):
        return how
    if how == "evolution":
        for n in range(5, 33):
            if all(struct.unpack_from("<H", d, at + 8 * n * a + 4)[0] == b and d[at + 8 * n * a] for a, b in ((1, 2), (2, 3), (4, 5))):
                return 8 * n
        return 0
    best = 0
    for n in map(int, how.split()[1:]):
        bits = lambda k: sum(bin(b).count("1") for b in d[at + n * k:at + n * k + n])
        if bits(151) >= 0.7 * 8 * n and bits(150) <= bits(151) and bits(10) < 0.3 * 8 * n:      # Caterpie learns next to nothing
            best = n
    return best


def moved_tables(rom, base: bytes) -> tuple[dict[int, int], dict[int, int]]:
    """The length of FireRed's tables where the hack has them: (tables of numbers, tables that hold pointers)."""
    from . import firered
    d, count = rom.data, {"s": firered.species_count(rom), "m": firered.move_count(rom), None: 0}
    known: dict[int, int] = {}
    reach: dict[int, int] = {}
    for o in range(0, 0x15F000, 4):
        v = struct.unpack_from("<I", base, o)[0]
        if v not in FR_TABLES:
            continue
        at = struct.unpack_from("<I", d, o)[0]
        if at == v or not 0x08760000 <= at < ROM + len(d):
            continue
        size, how, per, ptrs = FR_TABLES[v]
        row = _row(d, at - ROM, how) if at - ROM + 0x10000 < len(d) else 0
        size = max(size, row * count[per])
        if at - ROM + size <= len(d):
            into = reach if ptrs else known
            into[at - ROM] = max(size, into.get(at - ROM, 0))
    return known, reach


def begin(rom, base: bytes | None = None) -> None:
    global LINKER
    ENTRIES.clear()
    CROSSING.clear()
    SPECIALS.clear()
    base = base or BASE
    LINKER = Linker(rom.data, base) if base and rom.game_code == "BPRE" and rom.revision == 0 else None
    if LINKER:
        known, reach = moved_tables(rom, base)
        LINKER.known = {**known, **known_tables(rom)}
        LINKER.reach.update(reach)
        from . import own_routines
        LINKER.known.update({a - ROM: n for a, (sig, n) in own_routines.LENGTHS.items()
                             if hashlib.sha1(rom.data[a - ROM:a - ROM + 48]).hexdigest()[:12] == sig})


def entry(addr: int) -> str | None:
    """The port's function for the hack's routine at `addr`, or None when it cannot be carried."""
    label = (LINKER.own_routine(addr) or LINKER.fr_label(addr) or LINKER.accept(addr)) if LINKER else None
    if label is None:
        return None
    name = f"UpcNative_{addr & ~1:08X}"
    ENTRIES[name] = label
    return name


def special_address(rom, index: int) -> int | None:
    """The hack's own routine in slot `index` of its table of specials, or None when the slot is FireRed's."""
    from . import native
    table = native._u32(rom.data, native.SPECIAL_TABLE_LITERAL)
    addr = native._u32(rom.data, (table & 0x1FFFFFF) + 4 * index) if table >> 24 in (8, 9) else 0
    if addr >> 24 not in (8, 9) or LINKER is None or addr == native._u32(LINKER.base, (native._u32(LINKER.base, native.SPECIAL_TABLE_LITERAL) & 0x1FFFFFF) + 4 * index) and addr < 0x08160000:
        return None
    return addr


def special(rom, index: int) -> str | None:
    """The port's special for the hack's own routine in slot `index` of its table, or None."""
    addr = special_address(rom, index)
    n = entry(addr) if addr else None
    if n:
        SPECIALS.add(n)
    return n


OWNER = "255.253"                   # the plan's pseudo map for the scripts these routines start


def pseudo_map(scripts: dict[int, int]) -> dict:
    return {"group": 255, "num": 253, "scripts_offset": None, "events": {"objects": [], "coords": [], "warps": [],
            "bgs": [{"kind": 0, "x": i, "y": 0, "elevation": 0, "script_offset": s} for i, s in sorted(scripts.items())]}}


def script_roots(rom, scripts: dict) -> set[int]:
    """Scripts that no map names: the hack's own routines start them, or leave them for `returnram`."""
    from . import translate
    if LINKER is None:
        return set()
    begin(rom)
    LINKER.known_scripts = set(scripts)
    for cmds in scripts.values():
        for c in cmds:
            translate.own_code_vars(rom, c)
    return {v for v in LINKER.scripts if v - ROM < len(LINKER.d)}


def touched(addr: int) -> set[int]:
    """Script variables the carried routine at `addr` may read or write; none when it is not carried."""
    label = (LINKER.own_routine(addr) or LINKER.fr_label(addr) or LINKER.accept(addr)) if LINKER else None
    return LINKER.touched(label) if label else set()


def with_numbers(name: str, crossing: tuple) -> str:
    """The entry `name` for a call where these variables hold an item, species or move: the scripts keep the port's number in them
    and the routine sees, and leaves, the hack's."""
    if not crossing:
        return name
    n = name + "__" + "_".join(f"{KINDS[f]}{v:04X}" for v, f in crossing)
    CROSSING[n], ENTRIES[n] = crossing, ENTRIES[name]
    if name in SPECIALS:
        SPECIALS.add(n)
    return n


def after(name: str) -> str:
    """What to call once the screen that entry `name` opened is done."""
    return name.replace("UpcNative_", "UpcAfter_", 1)


def resumes(name: str) -> bool:
    return bool(LINKER) and LINKER.resumes(ENTRIES[name])


def _numbers(rom, tree: Path, head: str, song) -> str:
    """Fill in the hack's numbers: species, items, moves, songs, flags and maps -> the port's constants."""
    from . import firered
    from .export_maps import T
    from .export_text import _maps
    from .script_code import _fr_maps
    sp, mv, it = _maps(rom, tree)

    def row(f, n: int) -> str:
        v = [f(i) or "0" for i in range(n)]
        while len(v) > 1 and v[-1] == "0":
            v.pop()
        return ", ".join(v)
    flags = {n for h in ("flags.h", "flags_frlg.h") if (tree / "include/constants" / h).exists()
             for n in re.findall(r"#define\s+(FLAG_\w+)", (tree / "include/constants" / h).read_text())}
    alias = T.get("flag_aliases", {})
    rows = []
    for k, n in sorted(T["flags"].items(), key=lambda x: int(x[0])):
        c = next((x for x in [n, *alias.get(k, [])] if x in flags), None)
        if c and int(k) < 0x900:
            rows.append(f"{{{int(k):#x}, {c}}}, ")
    return (head.replace("/*SPECIES*/", row(sp, max(412, firered.species_count(rom)))).replace("/*ITEMS*/", row(it, 900)).replace("/*MOVES*/", row(mv, 1024))
            .replace("/*SONGS*/", row(song or (lambda i: None), 700)).replace("/*FLAGS*/", "".join(rows)).replace("/*MAPS*/", _fr_maps(rom, tree).replace("\n", " ")))


def wrapper_code(names) -> str:
    """The C text of these wrappers, each once and after the ones it calls."""
    code, done = [], set()

    def add(n: str) -> None:
        c, body = WRAPPERS[n]
        if not body:                                   # an alias: the entry of the same C function that has the code
            n = next((k for k, (x, y) in WRAPPERS.items() if x == c and y), None)
            if n is None:
                return
            body = WRAPPERS[n][1]
        if c in done:
            return
        done.add(c)
        if c in ALSO:
            add(ALSO[c])
        code.append(body)
    for n in sorted(names):
        add(n)
    return "".join(code)


# A variable that holds an item, species or move has the port's number while the scripts run. Around a call to one of the hack's
# routines it has the hack's: what the routine leaves as it was gets its old value back, what it writes is renumbered.
CROSSING_C = """
static EWRAM_DATA u16 sUpcHeld[8][2] = {0};

static u32 UpcRenumber(u32 kind, u32 id, bool32 toPort)
{
    switch (kind)
    {
    case 0:
        return toPort ? UpcItem(id) : UpcFrItem(id);
    case 1:
        if (id == (toPort ? 412 : SPECIES_EGG))
            return toPort ? SPECIES_EGG : 412;
        return toPort ? UpcSpecies(id) : UpcFrSpecies(id);
    default:
        return toPort ? UpcMove(id) : UpcFrMove(id);
    }
}

static void UpcVarsToHack(const u16 (*vars)[2], u32 count)
{
    u32 i;

    for (i = 0; i < count && i < ARRAY_COUNT(sUpcHeld); i++)
    {
        u16 *var = GetVarPointer(vars[i][0]);

        sUpcHeld[i][0] = *var;
        *var = UpcRenumber(vars[i][1], *var, FALSE);
        sUpcHeld[i][1] = *var;
    }
}

static void UpcVarsToPort(const u16 (*vars)[2], u32 count)
{
    u32 i;

    for (i = 0; i < count && i < ARRAY_COUNT(sUpcHeld); i++)
    {
        u16 *var = GetVarPointer(vars[i][0]);

        *var = *var == sUpcHeld[i][1] ? sUpcHeld[i][0] : UpcRenumber(vars[i][1], *var, TRUE);
    }
}
"""


def install(rom, tree: Path, song=None, scripts: dict[int, str] | None = None, texts: dict[int, str] | None = None) -> dict:
    """Write the carried routines and what they call. Returns a report."""
    if LINKER is None:
        return {}
    why: dict[str, int] = {}
    for r in LINKER.refused.values():
        why[r] = why.get(r, 0) + 1
    rep = {"carried": len(ENTRIES), "refused": len(LINKER.refused), "why": dict(sorted(why.items(), key=lambda x: -x[1])[:40]),
           "left_out_of_tables": {f"{a:#x}": r for a, r in LINKER.stubs.items()}, "refused_routines": {f"{a:#x}": r for a, r in LINKER.refused.items()}}
    if not ENTRIES:
        return rep
    tree = Path(tree)
    code = wrapper_code(LINKER.wrappers)
    head = _numbers(rom, tree, HEAD, song)
    if LINKER.own:
        from .export_maps import T
        fr_gfx, gfx_have = T["gfx"], set(re.findall(r"\bOBJ_EVENT_GFX_\w+", (tree / "include/constants/event_objects.h").read_text()))
        code += "\nextern struct ScriptContext sGlobalScriptContext;\nextern const u8 *gRamScriptRetAddr;\n" + "\n".join(sorted(LINKER.externs)) + "\n"
        for n, body in sorted(LINKER.own.items()):
            gfx = lambda m: next((g for g in (f"OBJ_EVENT_GFX_UPC_{int(m[1], 16)}", fr_gfx.get(str(int(m[1], 16)), "")) if g in gfx_have), "0xFFFF")
            code += "\n" + re.sub(r"\{G:([0-9A-F]+)\}", gfx, body)
    if "/*ACTIONS*/" in code:
        mv = json.loads((Path(__file__).parent / "data/movement_firered.json").read_text())["const"]
        have = set(re.findall(r"#define\s+(MOVEMENT_ACTION_\w+)", (tree / "include/constants/event_object_movement.h").read_text()))
        near = lambda n: next((x for x in (n, n.replace("_SLOWER_", "_SLOW_"), re.sub(r"(FACE_\w+)_FAST$", r"\1", n), "MOVEMENT_ACTION_DELAY_16") if x in have), "0")
        code = code.replace("/*ACTIONS*/", ", ".join(near(mv.get(str(i), "")) for i in range(max(map(int, mv)) + 1)))
    if "/*ABILITIES*/" in code:
        from .export_species import ST
        have = set(re.findall(r"\b(ABILITY_\w+)", (tree / "include/constants/abilities.h").read_text()))
        code = code.replace("/*ABILITIES*/", ", ".join(c if (c := ST["abilities"].get(str(i))) in have else "0" for i in range(256)))
    if "/*GFX*/" in code:
        from .export_maps import T
        have = set(re.findall(r"\b(OBJ_EVENT_GFX_\w+)", (tree / "include/constants/event_objects.h").read_text()))
        rows = {int(k): n for k, n in T["gfx"].items() if n in have} | {int(m[1]): n for n in have if (m := re.fullmatch(r"OBJ_EVENT_GFX_UPC_(\d+)", n))}
        code = code.replace("/*GFX*/", "".join(f"{{{k}, {n}}}, " for k, n in sorted(rows.items())))
    if "Task_WeatherMain" in LINKER.assembly():
        fw = tree / "src/field_weather.c"
        fw.write_text(fw.read_text().replace("static void Task_WeatherMain(u8 taskId)", "void Task_WeatherMain(u8 taskId)"))
    if "/*MAPSECS*/" in code:
        from .export_maps import T
        known = set()
        for f in [*(tree / "include/constants").glob("region_map_section*.h"), *(tree / "src/data/region_map").glob("region_map_sections.json")]:
            known |= set(re.findall(r"\b(MAPSEC_\w+)", f.read_text()))
        code = code.replace("/*MAPSECS*/", "".join(f"{{{n}, {k}}}, " for k, n in T["mapsec"].items() if not known or n in known))
    if "gBitTable" in LINKER.assembly() and not re.search(r"\bgBitTable\[", (tree / "src/battle_main.c").read_text(errors="ignore") if (tree / "src/battle_main.c").exists() else ""):
        code += "\nconst u32 gBitTable[32] =\n{\n" + "".join(f"    1u << {i},\n" for i in range(32)) + "};\n"
    if "gUpcMenuList" in code:
        # a routine that makes the next menu's list
        code = "\nEWRAM_DATA struct MenuAction gUpcMenuList[8] = {0};\nEWRAM_DATA u8 gUpcMenuCount = 0;\n" + code
        sm = tree / "src/script_menu.c"
        t = sm.read_text()
        head_ = "static void DrawMultichoiceMenu(u8 left, u8 top, u8 multichoiceId, bool8 ignoreBPress, u8 cursorPos)\n{\n"
        if head_ in t and "gUpcMenuCount" not in t:
            sm.write_text(t.replace(head_, "extern struct MenuAction gUpcMenuList[];\nextern u8 gUpcMenuCount;\n" + head_ + "    if (gUpcMenuCount != 0)      // UPC: the hack made the list itself\n    {\n"
                                    "        DrawMultichoiceMenuInternal(left, top, multichoiceId, ignoreBPress, cursorPos, gUpcMenuList, gUpcMenuCount);\n        gUpcMenuCount = 0;\n        return;\n    }\n", 1))
    if "gUpcFrWeather" in LINKER.assembly():
        code += "\nconst u8 gUpcFrWeather[0x80] = {[6] = 3};\n"
    if "gUpcFrSpriteOrder" in LINKER.assembly() + code + "".join(LINKER.own.values()):
        code = "\nEWRAM_DATA u8 gUpcFrSpriteOrder[64] = {0};\nEWRAM_DATA u16 gUpcFrSpritePriorities[64] = {0};\n" + code
    if "gUpcFrScratch" in LINKER.assembly() + code:
        code = "\nEWRAM_DATA u32 gUpcFrScratch[0x80] = {0};\n" + code
    places = {f"gUpcHackRam_{x:08X}": f"gUpcHackRam_{a:08X}_[{(x - a) // 4}]" for a, _, g in LINKER.private_groups() for x in g}
    code = re.sub(r"\bgUpcHackRam_[0-9A-F]{8}\b", lambda m: places.get(m[0], m[0]), code)
    text = head + "\n" + LINKER.private_c() + code + "\n"
    if CROSSING:
        text += CROSSING_C
    for n, x in sorted(ENTRIES.items()):
        if n not in CROSSING:
            if not x.startswith(("UpcCode_", "UpcOwn_")):        # one of FireRed's own functions, called straight from a script
                text += f"\nu32 {n}(void)\n{{\n    {x}();\n    return 0;\n}}\n"
                continue
            text += f"\nu32 {x}(void);\nu32 {n}(void)\n{{\n    UpcRelinkSync();\n    return {x}();\n}}\n"
            continue
        t = "sVars_" + n.split("_", 1)[1]
        text += (f"\nu32 {x}(void);\nstatic const u16 {t}[][2] = {{{', '.join(f'{{{v:#x}, {list(KINDS).index(f)}}}' for v, f in CROSSING[n])}}};\n"
                 f"void {after(n)}(void)\n{{\n    UpcVarsToPort({t}, ARRAY_COUNT({t}));\n}}\n"
                 f"u32 {n}(void)\n{{\n    u32 result;\n\n    UpcRelinkSync();\n    UpcVarsToHack({t}, ARRAY_COUNT({t}));\n    result = {x}();\n"
                 + ("" if LINKER.resumes(x) else f"    {after(n)}();\n") + "    return result;\n}\n")
    (tree / "asm").mkdir(exist_ok=True)
    named = lambda t: re.sub(r"\bUpcScript_([0-9A-F]{8})\b", lambda m: (scripts or {}).get(int(m[1], 16), "gUpcNoScript"), t)
    if re.search(r"\bUpcScript_", text + LINKER.assembly()):
        text += "\nconst u8 gUpcNoScript[] = {2, 0, 0, 0};      // `end`, for a script that is not there\n"
        text = text.replace("\nextern const u8 Upc", "\nextern const u8 gUpcNoScript[];\nextern const u8 Upc", 1)
    # a table that names data the scripts name too has to name the same copy: routines tell them apart by address
    named_ = named
    named = lambda t: re.sub(r"(\t\.4byte )UpcData_([0-9A-F]{8})\b", lambda m: m[1] + ((texts or {}).get(int(m[2], 16)) or f"UpcData_{m[2]}"), named_(t))
    (tree / "asm/upc_relinked.s").write_text(named(LINKER.assembly()) + "\n\t.text\n")
    (tree / "src/upc_relinked.c").write_text(named(text))
    if SPECIALS:
        sp = tree / "data/specials.inc"
        t = sp.read_text()
        sp.write_text(t.rstrip("\n") + "\n" + "".join(f"\tdef_special {n}\n" for n in sorted(SPECIALS) if n not in t))
    sc = tree / "src/script.c"
    t = sc.read_text()
    t = re.sub(r"^static (EWRAM_DATA )?struct ScriptContext sImmediateScriptContext", lambda m: (m[1] or "") + "struct ScriptContext sImmediateScriptContext", t, count=1, flags=re.M)
    sc.write_text(t.replace("static struct ScriptContext sGlobalScriptContext;", "struct ScriptContext sGlobalScriptContext; // UPC: the hack's routines read it", 1))
    return rep
