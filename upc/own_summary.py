"""FireRed's own summary screen, for games that should keep their menus: pret/pokefirered's source of it, fitted to the expansion.

`convert` turns the original file into src/upc_own_summary_screen.c. The code is not kept here: the port reads it from the pokefirered
checkout it already needs, and this module only holds what has to be different because the expansion's data and helpers are.
Pictures, colours and words come from the hack (see own_menus.py).
"""
from __future__ import annotations

import re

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
