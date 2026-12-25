"""FireRed's own summary screen, for games that should keep their menus: pret/pokefirered's source of it, fitted to the expansion.

`convert` turns the original file into src/upc_own_summary_screen.c. The code is not kept here: the port reads it from the pokefirered
checkout it already needs, and this module only holds what has to be different because the expansion's data and helpers are.
Pictures, colours and words come from the hack (see own_menus.py).
"""
from __future__ import annotations

import re
from pathlib import Path

HEAD = r"""// The game's own summary screen: FireRed's (from pret/pokefirered), with the pictures and words this hack gave it.
// Made by upc.own_summary. The expansion's own screen is still in pokemon_summary_screen.c; UPC_OWN_SUMMARY_SCREEN picks one.
#include "global.h"
#include "battle_anim.h"
#include "battle_interface.h"
#include "battle_main.h"
#include "bg.h"
#include "daycare.h"
#include "data.h"
#include "decompress.h"
#include "dynamic_placeholder_text_util.h"
#include "event_data.h"
#include "field_specials.h"
#include "gpu_regs.h"
#include "graphics.h"
#include "help_system.h"
#include "international_string_util.h"
#include "item.h"
#include "line_break.h"
#include "link.h"
#include "m4a.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "mon_markings.h"
#include "move.h"
#include "overworld.h"
#include "palette.h"
#include "party_menu.h"
#include "pokeball.h"
#include "pokemon.h"
#include "pokemon_icon.h"
#include "pokerus.h"
#include "pokemon_storage_system.h"
#include "pokemon_summary_screen.h"
#include "region_map.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "trade.h"
#include "trainer_pokemon_sprites.h"
#include "window.h"
#include "constants/battle.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/party_menu.h"
#include "constants/region_map_sections.h"
#include "constants/songs.h"
#include "constants/sound.h"
#include "upc_own_summary_screen.h"
#include "data/upc_own_summary_text.h"

#undef FONT_NORMAL
#define FONT_NORMAL FONT_OWN      // lines 14 apart, as the screen was drawn for

enum { OWN_MODE_NORMAL, OWN_MODE_UNK1, OWN_MODE_SELECT_MOVE, OWN_MODE_FORGET_MOVE, OWN_MODE_TRADE, OWN_MODE_BOX };
enum { OWN_PAGE_INFO, OWN_PAGE_SKILLS, OWN_PAGE_MOVES, OWN_PAGE_MOVES_INFO, OWN_PAGE_UNK4, OWN_PAGE_MOVE_DELETER };
enum { OWN_STATE_FADEIN, OWN_STATE_PLAYCRY, OWN_STATE_HANDLEINPUT, OWN_STATE_FLIPPAGES, OWN_STATE_ATEXIT_FADEOUT, OWN_STATE_ATEXIT_WAITLINKDELAY,
       OWN_STATE_ATEXIT_WAITFADE };
enum { OWN_STAT_ATK, OWN_STAT_DEF, OWN_STAT_SPA, OWN_STAT_SPD, OWN_STAT_SPE };
#define TAG_PSS_UNK_64 0x64
#define TAG_PSS_UNK_6E 0x6E
#define TAG_PSS_UNK_78 0x78
#define TAG_PSS_UNK_82 0x82
#define TAG_PSS_UNK_8C 0x8C
#define TAG_PSS_UNK_96 0x96
#define TAG_PSS_UNK_A0 0xA0

#define sLastViewedMonIndex gLastViewedMonIndex
#define IS_ENEMY_PARTY(party) ((void *)(party) == (void *)gParties[B_TRAINER_OPPONENT_A])

"""

TAIL = r"""
// Same meaning of `mode` as ShowPokemonSummaryScreen, which calls this
void UpcOwnSummaryScreen_Show(u8 mode, void *mons, u8 monIndex, u8 maxMonIndex, MainCallback callback, enum Move newMove)
{
    u8 own = OWN_MODE_NORMAL;
    bool32 boxed = mode == SUMMARY_MODE_BOX;

    if (monIndex == PC_MON_CHOSEN)
    {
        mons = GetBoxedMonPtr(gSpecialVar_MonBoxId, 0);
        monIndex = gSpecialVar_MonBoxPos;
        maxMonIndex = IN_BOX_COUNT - 1;
        boxed = TRUE;
    }
    if (mode == SUMMARY_MODE_SELECT_MOVE)
        own = newMove != MOVE_NONE ? OWN_MODE_SELECT_MOVE : OWN_MODE_FORGET_MOVE;
    else if (boxed)
        own = OWN_MODE_BOX;

    OwnShowSummaryScreen(mons, monIndex, maxMonIndex, callback, own);
    if (sMonSummaryScreen == NULL)
        return;
    if (boxed && !sMonSummaryScreen->isBoxMon)
    {
        sMonSummaryScreen->isBoxMon = TRUE;
        BufferSelectedMonData(&sMonSummaryScreen->currentMon);
    }
    sMonSummaryScreen->movesLocked = mode == SUMMARY_MODE_LOCK_MOVES;
    sMonSummaryScreen->moveIds[4] = newMove;
    SummaryScreen_SetAnimDelayTaskId(TASK_NONE);
}

u8 UpcOwnSummaryScreen_GetMoveSlot(void)
{
    return sMoveSwapCursorPos;
}
"""

HEADER = """#ifndef GUARD_UPC_OWN_SUMMARY_SCREEN_H
#define GUARD_UPC_OWN_SUMMARY_SCREEN_H

// TRUE: the game's own (FireRed) summary screen. FALSE: the expansion's.
#define UPC_OWN_SUMMARY_SCREEN TRUE

void UpcOwnSummaryScreen_Show(u8 mode, void *mons, u8 monIndex, u8 maxMonIndex, MainCallback callback, enum Move newMove);
u8 UpcOwnSummaryScreen_GetMoveSlot(void);

#endif
"""

# (what the original says, what it says here[, how often])
EDITS = [
    ("extern s16 SeekToNextMonInBox(struct BoxPokemon * boxMons, u8 curIndex, u8 maxIndex, u8 flags);\n", ""),
    ("static EWRAM_DATA u8 sLastViewedMonIndex = 0;\n", ""),
    ("speciesNameStrBuf[POKEMON_NAME_LENGTH]", "speciesNameStrBuf[POKEMON_NAME_LENGTH + 1]"),
    ("abilityNameStrBuf[13]", "abilityNameStrBuf[ABILITY_NAME_LENGTH + 1]"),
    ("abilityDescStrBuf[52]", "abilityDescStrBuf[128]"),
    ("    u8 ALIGNED(4) unk3304; /* 0x3304 */\n", "    u8 ALIGNED(4) unk3304; /* 0x3304 */\n    bool8 movesLocked;\n"),
    ("void ShowPokemonSummaryScreen(struct Pokemon * party,", "static void OwnShowSummaryScreen(struct Pokemon * party,"),
    ("party == gEnemyParty", "IS_ENEMY_PARTY(party)"),
    ("sMonSummaryScreen->monList.mons == gEnemyParty", "IS_ENEMY_PARTY(sMonSummaryScreen->monList.mons)"),
    ("IsActiveOverworldLinkBusy() == TRUE", "FALSE"),
    ("Overworld_LinkRecvQueueLengthMoreThan2() == TRUE", "FALSE"),
    ("IsUpdateLinkStateCBActive()", "FALSE"),
    ("sMonSummaryScreen->savedCallback == CB2_ReturnToTradeMenuFromSummary && sMonSummaryScreen->isEnemyParty == TRUE", "FALSE"),
    ("GetSpeciesName(sMonSummaryScreen->summary.speciesNameStrBuf, dexNum)", "StringCopy(sMonSummaryScreen->summary.speciesNameStrBuf, GetSpeciesName(dexNum))"),
    ("gSpeciesNames[dexNum]", "GetSpeciesName(dexNum)"),
    ("dexNum == 0xffff", "dexNum == 0 || dexNum == 0xffff"),
    ("gAbilityNames[type]", "gAbilitiesInfo[type].name"),
    ("gAbilityDescriptionPointers[type]", "gAbilitiesInfo[type].description"),
    ("CheckPartyPokerus(&sMonSummaryScreen->currentMon, 0)", "CheckMonPokerus(&sMonSummaryScreen->currentMon)"),
    ("CheckPartyHasHadPokerus(&sMonSummaryScreen->currentMon, 0)", "CheckMonHasHadPokerus(&sMonSummaryScreen->currentMon)"),
    ("gNatureNamePointers[nature]", "gNaturesInfo[nature].name", 2),
    ("GetMapNameGeneric_(", "GetMapNameGeneric(", 2),
    ("IsMoveHm(", "IsMoveHM("),
    ("GetPlayerTrainerId() & 0xffff", "(gSaveBlock2Ptr->playerTrainerId[0] | (gSaveBlock2Ptr->playerTrainerId[1] << 8))"),
    ("SeekToNextMonInBox(", "AdvanceStorageMonIndex("),
    ("&gBallSpriteTemplates[ballId]", "&gPokeBalls[ballId].spriteTemplate"),
    ("        ballItemId = 0;\n", "        ballItemId = BALL_POKE;\n"),
    ("ballId = ItemIdToBallId(ballItemId);", "ballId = ballItemId;"),
    ("Overworld_LinkRecvQueueLengthMoreThan2()", "FALSE"),
    ("        free(ptr);                    \\\n", "        Free(ptr);                    \\\n"),
    ("mapSec >= KANTO_MAPSEC_START && mapSec < MAPSEC_NONE", "mapSec != MAPSEC_NONE && mapSec < METLOC_SPECIAL_EGG"),
    ("static s8 SeekToNextMonInMultiParty(s8 direction);\n", "static s8 SeekToNextMonInMultiParty(s8 direction);\nstatic u8 GetLastViewedMonIndex(void);\n"),
    ("DestroySpriteAndFreeResources_Ball(", "DestroySpriteAndFreeResources("),
    ("SafeLoadMonIconPalette(species)", "LoadMonIconPalette(species)"),
    ("SafeFreeMonIconPalette(species)", "FreeMonIconPalette(species)"),
    ("DestroyMonIcon(", "FreeAndDestroyMonIconSprite("),
    ("&& gMain.inBattle == 0", "&& gMain.inBattle == 0 && !sMonSummaryScreen->movesLocked"),
]


def _fn(t: str, name: str, body: str) -> str:
    """Replace a function's body."""
    m = re.search(r"^static [^\n;]*\b" + name + r"\([^;{]*\)\n\{\n.*?^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"own summary screen: {name} not found")
    head = m.group(0)[:m.group(0).index("{\n") + 2]
    return t[:m.start()] + head + body + "}\n" + t[m.end():]


def convert(src: str) -> str:
    """The original source, fitted to the expansion. Raises ValueError when a place it changes is not there."""
    start = src.index("static void BufferSelectedMonData(")
    t = "extern s16 SeekToNextMonInBox(struct BoxPokemon * boxMons, u8 curIndex, u8 maxIndex, u8 flags);\n" + src[start:]
    t = t.replace('#include "data/text/nature_names.h"\n', "")
    for old, new, *n in EDITS:
        if t.count(old) < 1:
            raise ValueError(f"own summary screen: {old!r} not found")
        t = t.replace(old, new)
    t = t.replace("PSS_MODE_", "OWN_MODE_").replace("PSS_PAGE_", "OWN_PAGE_").replace("PSS_STATE3270_", "OWN_STATE_").replace("PSS_STAT_", "OWN_STAT_")
    move = r"gBattleMoves\[(sMonSummaryScreen->moveIds\[i\])\]\."
    for field, get in (("type", "GetMoveType"), ("pp", "GetMovePP"), ("power", "GetMovePower"), ("accuracy", "GetMoveAccuracy")):
        t = re.sub(move + field + r"\b", get + r"(\1)", t)
    t = t.replace("gMoveNames[sMonSummaryScreen->moveIds[i]]", "GetMoveName(sMonSummaryScreen->moveIds[i])")
    # functions other files have under the same name, or that only the original's other files called
    t = re.sub(r"^void ShowSelectMovePokemonSummaryScreen\(.*?^\}\n\n", "", t, flags=re.M | re.S)
    t = re.sub(r"^u8 GetMoveSlotToReplace\(void\)\n.*?^\}\n\n", "", t, flags=re.M | re.S)
    t = re.sub(r"^void SetPokemonSummaryScreenMode\(.*?^\}\n\n", "", t, flags=re.M | re.S)
    t = re.sub(r"// Unused\nstatic void ShowPokemonSummaryScreen_NullParty\(.*?^\}\n", "", t, flags=re.M | re.S)
    # no second set of stats to show for a trade partner
    a = t.index("    if (FALSE)\n    {\n        statValue = ")
    t = t[:a] + "    {\n" + t[t.index("        statValue = ", t.index("    else\n    {\n", a)):]
    t = t.replace("u8 GetLastViewedMonIndex(void)\n", "static u8 GetLastViewedMonIndex(void)\n")
    t = t.replace("bool32 IsPageFlipInput(u8 direction)\n", "static bool32 IsPageFlipInput(u8 direction)\n")
    # trading: this engine looks the same from either side
    t = _fn(t, "IsMultiBattlePartner", "    return (void *)sMonSummaryScreen->monList.mons == (void *)gParties[B_TRAINER_PARTNER];\n")
    t = re.sub(r"    if \(sMonSummaryScreen->savedCallback == CB2_ReturnToTradeMenuFromSummary\)\n    \{\n        if \(sMonSummaryScreen->isEnemyParty == TRUE\)\n"
               r"            spriteId = .*?\n    \}\n    else\n    \{\n.*?\n    \}\n",
               "    spriteId = CreateMonPicSprite(species, IsMonShiny(&sMonSummaryScreen->currentMon), personality, TRUE, 60, 65, 12, TAG_NONE);\n", t, count=1, flags=re.S)
    t = re.sub(r"    if \(sMonSummaryScreen->savedCallback == CB2_ReturnToTradeMenuFromSummary\)\n    \{\n        if \(sMonSummaryScreen->isEnemyParty == TRUE\)\n"
               r"            sMonSummaryScreen->monIconSpriteId = .*?\n    \}\n    else\n    \{\n.*?\n    \}\n",
               "    sMonSummaryScreen->monIconSpriteId = CreateMonIcon(species, SpriteCallbackDummy, 24, 32, 0, personality);\n", t, count=1, flags=re.S)
    # the box under the moves is narrow, and the expansion's descriptions are broken for a wide one
    old = re.search(r"        AddTextPrinterParameterized4\([^;]*?gMoveDescriptionPointers\[[^;]*;\n", t)
    if not old:
        raise ValueError("own summary screen: the move description is not where it should be")
    t = t[:old.start()] + """        u8 *desc = Alloc(256);

        StringCopy(desc, GetMoveDescription(sMonSummaryScreen->moveIds[sMoveSelectionCursorPos]));
        if (GetStringWidth(FONT_NORMAL, desc, 0) > 112)
        {
            StripLineBreaks(desc);
            BreakStringNaive(desc, 112, 5, FONT_NORMAL, HIDE_SCROLL_PROMPT);
        }
        AddTextPrinterParameterized4(sMonSummaryScreen->windowIds[POKESUM_WIN_TRAINER_MEMO], FONT_NORMAL,
                                     7, 42, 0, 0, sLevelNickTextColors[0], TEXT_SKIP_DRAW, desc);
        Free(desc);
""" + t[old.end():]
    return HEAD + t.rstrip() + "\n" + TAIL


# ---------------------------------------------------------------------------------------------------------------- the mirrored layout
# A layout many hacks share (Odyssey, Unbound and Radical Red have it byte for byte): the picture on the right, the data on the left, and
# stats coloured by nature. It is a patch of numbers in the original code, so here it is the same numbers in its source.
MIRROR = {
    "Task_PokeSum_FlipPages": [("        FillBgTilemapBufferRect_Palette0(1, 0, 0, 0, 30, 2);\n        FillBgTilemapBufferRect_Palette0(1, 0, 0, 2, 15, 2);\n"
                                "        FillBgTilemapBufferRect_Palette0(2, 0, 0, 0, 30, 2);\n        FillBgTilemapBufferRect_Palette0(2, 0, 0, 2, 15, 2);\n", "")],
    "Task_FlipPages_FromInfo": [("        FillBgTilemapBufferRect_Palette0(1, 0, 0, 0, 30, 2);\n        FillBgTilemapBufferRect_Palette0(1, 0, 0, 2, 15, 2);\n"
                                 "        FillBgTilemapBufferRect_Palette0(2, 0, 0, 0, 30, 2);\n        FillBgTilemapBufferRect_Palette0(2, 0, 0, 2, 15, 2);\n", "")],
    "PokeSum_SetHpExpBarCoordsFullLeft": [("+ 156", "+ 139"), ("+ 172", "+ 70")],
    "PokeSum_FlipPages_SlideHpExpBarsIn": [("156 +", "139 +"), ("172 +", "70 +")],
    "PokeSum_Setup_InitGpu": [("32 << 8 | 135", "0 << 8 | 160")],
    "PrintMonLevelNickOnWindow2": [("2, 4, 2, sLevel", "2, 4, 14, sLevel"), ("FONT_NORMAL, 40, 2,", "FONT_NORMAL, 4, 2,"), ("FONT_NORMAL, 105, 2,", "FONT_NORMAL, 71, 2,")],
    "PrintInfoPage": [("47, 19,", "68, 20,"), ("47 + sMonSkillsPrinterXpos->unk00, 5,", "68, 8,"), ("47, 49,", "68, 44,"), ("47, 64,", "68, 56,"), ("47, 79,", "68, 68,"), ("7, 45,", "4, 36,")],
    "PrintSkillsPage": [("14 + sMonSkillsPrinterXpos->curHpStr, 4,", "36 + sMonSkillsPrinterXpos->curHpStr, 0,"), ("atkStr, 22, sLevelNickTextColors[0]", "atkStr, 20, OwnStatColour(STAT_ATK)"),
                        ("defStr, 35, sLevelNickTextColors[0]", "defStr, 32, OwnStatColour(STAT_DEF)"), ("spAStr, 48, sLevelNickTextColors[0]", "spAStr, 44, OwnStatColour(STAT_SPATK)"),
                        ("spDStr, 61, sLevelNickTextColors[0]", "spDStr, 56, OwnStatColour(STAT_SPDEF)"), ("speStr, 74, sLevelNickTextColors[0]", "speStr, 68, OwnStatColour(STAT_SPEED)"),
                        ("15 + sMonSkillsPrinterXpos->expStr, 87,", "sMonSkillsPrinterXpos->expStr, 92,"), ("15 + sMonSkillsPrinterXpos->toNextLevel, 100,", "40 + sMonSkillsPrinterXpos->toNextLevel, 92,")],
    "PokeSum_PrintMoveName": [("FONT_NORMAL, 36, GetMovePp", "FONT_NORMAL, 26, GetMovePp"), ("46 + sMon", "38 + sMon"), ("FONT_NORMAL, 58, GetMovePp", "FONT_NORMAL, 50, GetMovePp"), ("64 + sMon", "56 + sMon")],
    "PokeSum_PrintTrainerMemo_Mon_HeldByOT": [("FONT_NORMAL, 0, 3, 0, 0,", "FONT_NORMAL, 4, 4, 0, 254,")],
    "PokeSum_PrintTrainerMemo_Mon_NotHeldByOT": [("FONT_NORMAL, 0, 3, 0, 0,", "FONT_NORMAL, 4, 4, 0, 254,")],
    "PokeSum_PrintTrainerMemo_Egg": [("FONT_NORMAL, 0, 3, 0, 0,", "FONT_NORMAL, 4, 4, 0, 254,")],
    "PokeSum_PrintBottomPaneText": [("        PokeSum_PrintExpPoints_NextLv();\n", "")],
    "PokeSum_PrintSelectedMoveStats": [("57, 1,", "66, 12,"), ("57, 15,", "66, 24,"), ("7, 42, 0, 0,", "2, 38, 0, 254,")],
    "PokeSum_PrintAbilityNameAndDesc": [("windowIds[5], FONT_NORMAL,\n                                 66, 1,", "windowIds[POKESUM_WIN_TRAINER_MEMO], FONT_NORMAL,\n                                 4, 2,"), ("2, 15,", "4, 4,")],
    "PokeSum_DrawMoveTypeIcons": [("+ 1, 3, GetMove", "+ 1, 8, GetMove")],
    "PokeSum_PrintMonTypeIcons": [("47, 35)", "67, 33)"), ("83, 35)", "101, 33)"), ("+ 1, 0, 3)", "+ 1, 16, 0)"), ("+ 1, 36, 3)", "+ 1, 48, 0)")],
    "PokeSum_CreateMonPicSprite": [("TRUE, 60, 65,", "TRUE, 204, 76,")],
    "CreateBallIconObj": [("106, 88, 0)", "233, 38, 0)")],
    "PokeSum_CreateMonIconSprite": [("24, 32, 0,", "140, 28, 0,")],
    "CreateMoveSelectionCursorObjs": [("* (i % 2) + 152,", "* (i % 2) + 32,")],
    "ShowOrHideStatusIcon": [("sprite->x = 16;\n            sStatusIcon->sprite->y = 45;", "sprite->x = 131;\n            sStatusIcon->sprite->y = 40;"), ("y != 45", "y != 40"), ("sprite->x = 16;", "sprite->x = 217;")],
    "CreateHpBarObjs": [("* 8 + 172", "* 8 + 70"), ("xpos[i], 36, 0)", "xpos[i], 33, 0)")],
    "CreateExpBarObjs": [("* 8 + 156", "* 8 + 139"), ("xpos[i], 132, 0)", "xpos[i], 124, 0)")],
    "CreatePokerusIconObj": [("114, 92, 0)", "238, 30, 0)")],
    "HideShowPokerusIcon": [("x = 114;", "x = 238;"), ("y = 92;", "y = 30;")],
    "CreateShinyStarObj": [("106, 40, 0)", "166, 48, 0)")],
    "HideShowShinyStar": [("x = 8;", "x = 126;"), ("y = 24;", "y = 20;"), ("x = 106;", "x = 166;"), ("y = 40;", "y = 48;")],
    "PokeSum_CreateMonMarkingsSprite": [("x = 20;", "x = 208;"), ("y = 91;", "y = 114;")],
}

STAT_COLOUR = r"""// One colour for the stat its nature raises, another for the one it lowers
static const u8 *OwnStatColour(u32 stat)
{
    static const u8 sRaised[] = {%s}, sLowered[] = {%s};
    const struct NatureInfo *nature = &gNaturesInfo[GetNature(&sMonSummaryScreen->currentMon)];

    if (nature->statUp == nature->statDown || (nature->statUp != stat && nature->statDown != stat))
        return sLevelNickTextColors[0];
    return nature->statUp == stat ? sRaised : sLowered;
}

"""

# The common patch that shows whether a move is physical, special or a status move: its routine copies two rows of three tiles
_ICON_HOOK, _ICON_CODE = 0x7C, bytes.fromhex("1fb415480178490014480068114bc01840180388002b16d05800c01880000c494018847a60002418a4010e4800190c4930220bdf0b480019603009491e221201891830220bdf1fbc")


def _pointer(rom: bytes, at: int) -> int:
    return (int.from_bytes(rom[at:at + 4], "little") & ~1) - 0x08000000


def category_icons(o) -> tuple[bytes, int, int] | None:
    """(three pictures of 24 by 16, where they stand in the window with the move's power), None when the hack shows none."""
    p = _pointer(o.hack, o.symbols["SpriteCB_MoveSelectionCursor"][0] - 0x08000000 + _ICON_HOOK)
    # two rows of three tiles, `movs r2, #48; svc 11` each; the places in video memory and of the pictures are side by side behind the code
    if not 0 < p < len(o.hack) - 0x90 or o.hack[p:p + 0x50].count(b"\x30\x22\x0b\xdf") != 2:
        return None
    at = o.symbols["sWindowTemplates_Moves"][0] - 0x08000000 + 8
    width, block = o.hack[at + 3], int.from_bytes(o.hack[at + 6:at + 8], "little")
    word = lambda x: int.from_bytes(o.hack[x:x + 4], "little")
    v = next((x for x in range(p + 0x48, p + 0x80, 4) if word(x) >> 16 in (0x0600, 0x0601)), None)
    if v is None:
        return None
    tile = (word(v) - 0x06000000) // 32 - block
    pics = next((word(x) - 0x08000000 for x in (v + 4, v - 4) if 0x08000000 < word(x) < 0x08000000 + len(o.hack) and not word(x) & 3), 0)
    if tile < 0 or not width or not 0 < pics <= len(o.hack) - 576:
        return None
    return o.hack[pics:pics + 576], tile % width * 8, tile // width * 8


def _stat_colours(o) -> tuple[str, str]:
    """The colours are in the routine the hack prints Attack with."""
    p = _pointer(o.hack, o.symbols["PrintSkillsPage"][0] - 0x08000000 + 0x4C)
    if 0 < p < len(o.hack) - 0x70 and o.hack[p:p + 4] == b"\x11\x68\x0a\x79":
        a, b = _pointer(o.hack, p + 0x5C), _pointer(o.hack, p + 0x60)
        a, b = (x + (o.hack[p + 0x5C + 4 * k] & 1) for k, x in enumerate((a, b)))
        if all(0 < x < len(o.hack) - 3 and max(o.hack[x:x + 3]) < 16 for x in (a, b)):
            return tuple(", ".join(map(str, o.hack[x:x + 3])) for x in (a, b))
    return "0, 5, 4", "0, 9, 8"

_WINDOWS = ("sWindowTemplates_Permanent_Bg1", "sWindowTemplates_Permanent_Bg2", "sWindowTemplates_Info", "sWindowTemplates_Skills", "sWindowTemplates_Moves")


def _in(t: str, name: str, edits: list[tuple[str, str]]) -> str:
    m = re.search(r"^static [^\n;]*\b" + name + r"\([^;{]*\)\n\{\n.*?^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"own summary screen: {name} not found")
    body = m.group(0)
    for old, new in edits:
        if old not in body:
            raise ValueError(f"own summary screen: {old!r} is not in {name}")
        body = body.replace(old, new)
    return t[:m.start()] + body + t[m.end():]


def layout(o, t: str) -> str:
    """Where things stand on the screen, as the hack has it: its text windows, and the mirrored layout when it uses that."""
    at = lambda name: o.symbols[name][0] - 0x08000000
    for name in _WINDOWS:
        a = at(name)
        n = 3 if "Permanent" in name else 4
        raw = o.hack[a:a + 8 * n]
        if raw == o.base[a:a + 8 * n]:
            continue
        rows = [(*raw[8 * i:8 * i + 6], int.from_bytes(raw[8 * i + 6:8 * i + 8], "little")) for i in range(n)]
        if not all(r[0] in (0, 1, 2) and r[1] + r[3] <= 32 and r[2] + r[4] <= 20 and r[5] < 16 and r[6] < 0x400 for r in rows):
            raise ValueError("own summary screen: the hack's text windows cannot be read")
        new = "".join("    {.bg = %d, .tilemapLeft = %d, .tilemapTop = %d, .width = %d, .height = %d, .paletteNum = %d, .baseBlock = 0x%03x},\n" % r for r in rows)
        t, k = re.subn(r"(static const struct WindowTemplate " + name + r"\[\] = *\n\{\n).*?(\n\};\n)", lambda m: m.group(1) + new.rstrip("\n") + m.group(2), t, count=1, flags=re.S)
        if not k:
            raise ValueError(f"own summary screen: {name} not found")
    a = at("PrintInfoPage") + 0x20
    if o.hack[a:a + 2] == b"\x44\x22" and o.base[a:a + 2] == b"\x2f\x22":
        for name, edits in MIRROR.items():
            t = _in(t, name, edits)
        t = t.replace("static void PrintSkillsPage(void)\n{", STAT_COLOUR % _stat_colours(o) + "static void PrintSkillsPage(void)\n{", 1)
    elif moved(o):
        raise ValueError("own summary screen: the hack moved things about on this screen in a way this does not know")
    if icons := category_icons(o):
        pics, x, y = icons
        rows = "".join("    {" + ", ".join(f"0x{b:02X}" for b in pics[192 * i:192 * i + 192]) + "},\n" for i in range(3))
        t = _in(t, "PokeSum_PrintSelectedMoveStats", [("        u8 *desc = Alloc(256);\n",
                "        BlitBitmapToWindow(sMonSummaryScreen->windowIds[POKESUM_WIN_TRAINER_MEMO], sOwnCategoryIcons[GetMoveCategory(sMonSummaryScreen->moveIds[sMoveSelectionCursorPos]) - DAMAGE_CATEGORY_PHYSICAL],\n"
                f"                           {x}, {y}, 24, 16);\n\n        u8 *desc = Alloc(256);\n")])
        t = t.replace("static void PokeSum_PrintSelectedMoveStats(void)\n{", f"// physical, special, status\nstatic const ALIGNED(4) u8 sOwnCategoryIcons[][192] =\n{{\n{rows}}};\n\n"
                      "static void PokeSum_PrintSelectedMoveStats(void)\n{", 1)
    return t


_PLACES = {"PrintInfoPage": 0x120, "PrintSkillsPage": 0x150, "PrintMonLevelNickOnWindow2": 0xE0, "PokeSum_PrintMoveName": 0x1C0, "PokeSum_CreateMonPicSprite": 0xD0}


def moved(o) -> bool:
    """Did the hack change numbers in the code that places things? (Pointers to other data do not count.)"""
    n = 0
    for name, size in _PLACES.items():
        a = o.symbols[name][0] - 0x08000000
        for x in range(a, a + size, 2):
            b, h = o.base[x:x + 2], o.hack[x:x + 2]
            if b != h and b[1] == h[1] and b[1] >> 5 == 1:      # the same mov, cmp, add or sub with another number
                n += 1
    return n > 0


# ---- letters for the genes on the skills page, and the page of base stats, effort and genes (CFRU hacks) ----
def iv_letters(o) -> tuple[bytes, list[tuple[int, int]], tuple | None] | None:
    """(16 pictures of 16 by 8, one for every two points; where each stat's goes in the right pane; the hack's flags and variable that show them)."""
    a = 0x137BF0
    if o.hack[a:a + 4] != b"\x00\x49\x08\x47":
        return None
    p = _pointer(o.hack, a + 4) & ~1
    if not 0 < p < len(o.hack) - 0x200 or b"\x27\x21" not in o.hack[p:p + 0x50]:
        return None
    pics, places, x = None, [], None
    for i in range(p, p + 0x190, 2):
        h = int.from_bytes(o.hack[i:i + 2], "little")
        if h == 0x2003 and o.hack[i + 3] == 0x49:
            pics = _pointer(o.hack, (i + 6 & ~3) + 4 * o.hack[i + 2])
        if h == 0x9202 and o.hack[i - 1] == 0x22:            # movs r2, #x; str r2, [sp, #8]   movs r1, #y; str r1, [sp, #12]
            places.append((o.hack[i - 2], o.hack[i + 2]))
    if pics is None or not 0 < pics < len(o.hack) - 1024 or len(places) != 6:
        return None
    # Unbound asks first: a routine that looks at two flags and a variable (which must be 1)
    when = None
    if o.hack[p + 0xD] >> 3 == 0x1E and o.hack[p + 0xF] >> 3 == 0x1F:
        hi, lo = (int.from_bytes(o.hack[p + 0xC + k:p + 0xE + k], "little") & 0x7FF for k in (0, 2))
        q = p + 0x10 + ((hi << 12 | lo << 1) - (1 << 23 if hi & 0x400 else 0))
        word = lambda x: int.from_bytes(o.hack[x:x + 4], "little")
        flags = [w for w in (word(q + 0x2C), word(q + 0x34)) if 0 < w < 0x4000]
        when = (flags, word(q + 0x3C) if 0x4000 <= word(q + 0x3C) < 0x6000 else None)
    return o.hack[pics:pics + 1024], places, when


def ot_colours(o) -> tuple[int, int] | None:
    """The colours of the original trainer's name for a boy and a girl, where the hack writes one before the name (`movs r1, #boy; cmp r0, #0; beq; movs r1, #girl`)."""
    a = 0x136270
    if o.hack[a:a + 4] != b"\x00\x4b\x18\x47":
        return None
    p = _pointer(o.hack, a + 4) & ~1
    m = re.search(rb"(.)\x21\x00\x28\x00\xd0(.)\x21", o.hack[p:p + 0x40], re.S) if 0 < p < len(o.hack) - 0x40 else None
    return (m[1][0], m[2][0]) if m and m[1][0] < 16 and m[2][0] < 16 else None


def small_things(o, t: str) -> str:
    """The digits of the Pokedex number, and the colour of the original trainer's name."""
    a = 0x136126                                            # movs r3, #3: how many digits
    if o.hack[a + 1] == 0x23 and o.hack[a] in (4, 5):
        t, n = re.subn(r"(summary\.dexNumStrBuf, dexNum, STR_CONV_MODE_LEADING_ZEROS, )3\)", rf"\g<1>{o.hack[a]})", t)
        if n:
            t = re.sub(r"(ALIGNED\(4\) dexNumStrBuf\[)5\]", r"\g<1>8]", t, count=1)
    if c := ot_colours(o):
        t = re.sub(r"sLevelNickTextColors\[0\](, TEXT_SKIP_DRAW, sMonSummaryScreen->summary\.otNameStrBuf\))", r"OwnTrainerColour()\1", t)
        t = t.replace("static void PrintInfoPage(void)\n{", "// the original trainer's name is written in one colour for a boy and another for a girl\nstatic const u8 *OwnTrainerColour(void)\n{\n"
                      f"    static const u8 colours[][3] = {{ {{0, {c[0]}, 10}}, {{0, {c[1]}, 10}} }};\n\n"
                      "    return colours[GetMonData(&sMonSummaryScreen->currentMon, MON_DATA_OT_GENDER) != 0];\n}\n\nstatic void PrintInfoPage(void)\n{", 1)
    return t


def ev_page(o) -> dict | None:
    """The page's words are followed by its map and its tiles, with the colours in between."""
    from .own_menus import decode
    from .resolve_strings import _bytes_at
    head = bytes.fromhex("bccdfc131ebfd0fc1336c3d0ff")           # BS{CLEAR_TO 30}EV{CLEAR_TO 54}IV
    at = o.hack.find(head)
    if at < 0:
        return None
    from .battle_look import lz77_length
    found = {}
    for a in range(at & ~3, at + 0x1000, 4):
        if o.hack[a] == 0x10 and (size := int.from_bytes(o.hack[a + 1:a + 4], "little")) in (0x800, 0x1600) and size not in found:
            try:
                found[size] = o.hack[a:a + lz77_length(o.hack, a)]
                if size == 0x1600:
                    pal = o.hack[a - 0x5C:a - 0x3C]
            except (ValueError, IndexError):
                pass
    if set(found) != {0x800, 0x1600} or any(b & 0x80 for b in pal[1::2]):
        return None
    texts, a = [], at
    while a < at + 0x500:
        b = _bytes_at(o.hack, a)
        if b:
            texts.append((decode(b) or "").strip())
        a += len(b or b"x")
    pick = lambda start, default: next((x for x in texts if x.startswith(start)), default)
    return {"map": found[0x800], "tiles": found[0x1600], "pal": pal,
            "words": {"OPEN": pick("{DPAD_LEFTRIGHT}PAGE {A_BUTTON}", "{DPAD_LEFTRIGHT}Page {A_BUTTON}EV-IV"),
                      "TOTAL": pick("TOTAL:", "TOTAL:"), "HAPPINESS": pick("Happiness:", "Happiness:") + " ", "NO_EVOLUTION": pick("No evolution", "No evolution."),
                      "MANY": pick("Evolves in various", "Evolves in various ways."), "LEVEL": pick("Evolves at Lv", "Evolves at Lv") + " ", "ITEM": pick("Evolves by using a", "Evolves by using a") + " "}}


def extras(o, t: str, tree: Path) -> tuple[str, dict[str, bytes]]:
    """Both of them put into the converted screen; the files go beside its other pictures."""
    files: dict[str, bytes] = {}
    letters, page = iv_letters(o), ev_page(o)
    t = small_things(o, t)
    if letters:
        raw, places, when = letters
        ask = ""
        if when:
            from .export_rules import flag_const
            tests = [f"FlagGet({flag_const(tree, f)})" for f in when[0]] + ([f"VarGet({when[1]:#x}) == 1"] if when[1] else [])
            ask = f"    if (!({' || '.join(tests)}))\n        return;\n" if tests else ""
        files["iv_letters.4bpp"] = raw
        rows = ", ".join(f"{{MON_DATA_{s}_IV, {x}, {y}}}" for s, (x, y) in zip(("HP", "ATK", "DEF", "SPATK", "SPDEF", "SPEED"), places))
        t = t.replace("static void PokeSum_PrintAbilityDataOrMoveTypes(void)\n{", "// a letter for each stat's genes\n"
                      'static void OwnIvLetters(void)\n{\n    static const u32 letters[] = INCBIN_U32("@DIR@/iv_letters.4bpp");\n'
                      f"    static const u8 places[][3] = {{ {rows} }};\n\n{ask}    for (u32 i = 0; i < ARRAY_COUNT(places); i++)\n"
                      "        BlitBitmapToWindow(sMonSummaryScreen->windowIds[POKESUM_WIN_RIGHT_PANE], (const u8 *)letters + 64 * (GetMonData(&sMonSummaryScreen->currentMon, places[i][0]) / 2),\n"
                      "                           places[i][1], places[i][2], 16, 8);\n}\n\nstatic void PokeSum_PrintAbilityDataOrMoveTypes(void)\n{", 1)
        t = _in(t, "PokeSum_PrintAbilityDataOrMoveTypes", [("    case OWN_PAGE_SKILLS:\n", "    case OWN_PAGE_SKILLS:\n        OwnIvLetters();\n")])
    if page:
        files |= {"ev_page.4bpp.lz": page["tiles"], "ev_page.bin.lz": page["map"], "ev_page.gbapal": page["pal"], "ev_page_text.gbapal": o.hack[0x471DEC:0x471E0C]}
        src = (Path(__file__).parent / "summary_ev_page.c.txt").read_text()
        for k, w in page["words"].items():
            src = src.replace(f"@{k}@", w)
        t = _in(t, "Task_InputHandler_Info", [("                else if (sMonSummaryScreen->curPageIndex == OWN_PAGE_MOVES)\n", "                else if (sMonSummaryScreen->curPageIndex == OWN_PAGE_SKILLS && sOwnMode != SUMMARY_MODE_SELECT_MOVE)\n                {\n"
                "                    PlaySE(SE_SELECT);\n                    EvPage_FromSummary();\n                    sMonSummaryScreen->state3270 = OWN_STATE_ATEXIT_FADEOUT;\n                }\n"
                "                else if (sMonSummaryScreen->curPageIndex == OWN_PAGE_MOVES)\n")])
        t, n = re.subn(r"(PokeSum_PrintPageName\(gText_PokeSum_PageName_PokemonSkills\);\n\s+PokeSum_PrintControlsString\()gText_PokeSum_Controls_Page\)", lambda m: f'{m[1]}COMPOUND_STRING("{page["words"]["OPEN"]}"))', t)
        t = t.replace("static void Task_InputHandler_Info(u8 taskId)\n{", "static EWRAM_DATA void *sOwnMons = NULL;\nstatic EWRAM_DATA MainCallback sOwnCallback = NULL;\nstatic EWRAM_DATA u16 sOwnNewMove = 0;\nstatic EWRAM_DATA u8 sOwnMode = 0;\n"
                      "static EWRAM_DATA u8 sOwnLast = 0;\nstatic EWRAM_DATA bool8 sOwnBox = FALSE;\nstatic void EvPage_FromSummary(void);\n\nstatic void Task_InputHandler_Info(u8 taskId)\n{", 1)
        t = t.replace("    OwnShowSummaryScreen(mons, monIndex, maxMonIndex, callback, own);", "    sOwnMode = mode;\n    sOwnMons = mons;\n    sOwnLast = maxMonIndex;\n    sOwnCallback = callback;\n"
                      "    sOwnNewMove = newMove;\n    sOwnBox = boxed;\n    OwnShowSummaryScreen(mons, monIndex, maxMonIndex, callback, own);", 1)
        t = t.replace('#include "data/upc_own_summary_text.h"\n', '#include "caps.h"\n#include "item.h"\n#include "constants/rgb.h"\n#include "data/upc_own_summary_text.h"\n', 1)
        t = t.rstrip("\n") + "\n" + src
    return t, files
