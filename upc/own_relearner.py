"""FireRed's own Move Relearner screen (pret/pokefirered's learn_move.c), fitted to the expansion, for games that keep their menus.

Only the screen is the original's. Which moves are offered is asked of the expansion, whose learnsets are the hack's by then."""
from __future__ import annotations

import re

HEAD = r"""// The game's own Move Relearner: FireRed's (from pret/pokefirered), with the pictures and words of this hack.
// Made by upc.own_relearner. The expansion's own one is still in move_relearner.c; UPC_OWN_RELEARNER picks one.
#include "global.h"
#include "bg.h"
#include "decompress.h"
#include "event_data.h"
#include "gpu_regs.h"
#include "graphics.h"
#include "list_menu.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "move.h"
#include "move_relearner.h"
#include "overworld.h"
#include "palette.h"
#include "pokemon.h"
#include "pokemon_summary_screen.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "trig.h"
#include "window.h"
#include "constants/moves.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "upc_own_relearner.h"
#include "data/upc_own_relearner_text.h"

#undef FONT_NORMAL
#define FONT_NORMAL FONT_OWN      // lines 14 apart, as the screen was drawn for
#define FONT_NORMAL_COPY_2 FONT_OWN

extern const u16 gMoveRelearner_Pal[];
extern const u32 gMoveRelearner_Gfx[];
extern const u32 gMoveRelearner_Tilemap[];
"""

HEADER = """#ifndef GUARD_UPC_OWN_RELEARNER_H
#define GUARD_UPC_OWN_RELEARNER_H

// TRUE: the game's own (FireRed) Move Relearner. FALSE: the expansion's.
#define UPC_OWN_RELEARNER TRUE

void CB2_UpcOwnRelearner(void);        // the Pokemon in gSpecialVar_0x8004; TRUE is left there when it learned something
u32 UpcRelearnerMoves(struct BoxPokemon *mon, u16 *moves);

#endif
"""

MOVES = """
#include "upc_own_relearner.h"

// UPC: the moves on offer, in the order the game lists them, for the game's own screen
u32 UpcRelearnerMoves(struct BoxPokemon *mon, u16 *moves)
{
    return sRelearnTypes[gMoveRelearnerState].getMoves(mon, moves);
}
"""


def _swap(t: str, old: str, new: str, n: int | None = None) -> str:
    k = t.count(old)
    if not k or n is not None and k != n:
        raise ValueError(f"own Move Relearner: {old!r} found {k} times")
    return t.replace(old, new)


def convert(src: str) -> str:
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    t = re.sub(r"\A.*?\*/\s*\n", "", t, flags=re.S)
    # Japanese headings nothing prints
    i = t.index("struct MoveTutorMoveInfoHeaders")
    t = t[:i] + t[t.index("struct LearnMoveGfxResources", i):]
    i = t.index("static const u8 sMoveTutorMenuWindowFrameDimensions")
    t = t[:i] + t[t.index("static const struct SpriteSheet sSpriteSheet_ListMenuScrollIndicators", i):]
    # opening it is left to the expansion's special
    i = t.index("void TeachMoveRelearnerMove(void)")
    t = t[:i] + t[t.index("static void MoveRelearnerLoadBgGfx(void)", i):]
    t = _swap(t, "static void Task_InitMoveRelearnerMenu(u8 taskId);\n", "", 1)
    t = re.sub(r"\bCB2_MoveRelearner_Init\b", "CB2_UpcOwnRelearner", t)
    t = _swap(t, "static void CB2_UpcOwnRelearner(void);\n", "", 1)
    t = _swap(t, "static void CB2_UpcOwnRelearner(void)\n{", "void CB2_UpcOwnRelearner(void)\n{", 1)
    # as many moves as the expansion may offer, names of its length
    t = _swap(t, "listMenuItems[25]", "listMenuItems[MAX_RELEARNER_MOVES + 1]", 1)
    t = _swap(t, "learnableMoves[25]", "learnableMoves[MAX_RELEARNER_MOVES + 1]", 1)
    t = _swap(t, "listMenuStrbufs[25][13]", "listMenuStrbufs[MAX_RELEARNER_MOVES + 1][MOVE_NAME_LENGTH + 8]", 1)
    t = _swap(t, "u8 bg1TilemapBuffer[BG_SCREEN_SIZE];", "ALIGNED(4) u8 bg1TilemapBuffer[BG_SCREEN_SIZE];", 1)     # it stood at an even place by chance
    t = _swap(t, "i < 20;", "i < (int)ARRAY_COUNT(sMoveRelearner->learnableMoves);", 1)
    t = _swap(t, "u8 nickname[11];", "u8 nickname[POKEMON_NAME_BUFFER_SIZE];", 1)
    t = re.sub(r"GetMoveRelearnerMoves\(&gPlayerParty\[(.*?)\], ", r"UpcRelearnerMoves(&gParties[B_TRAINER_PLAYER][\1].box, ", t)
    t = _swap(t, "&gPlayerParty[", "&gParties[B_TRAINER_PLAYER][")
    t = _swap(t, "(gPlayerParty, sMoveRelearner->selectedPartyMember, gPlayerPartyCount - 1, ", "(gParties[B_TRAINER_PLAYER], sMoveRelearner->selectedPartyMember, ", 1)
    t = _swap(t, "sMoveRelearner->selectedMoveSlot = gSpecialVar_0x8005;", "sMoveRelearner->selectedMoveSlot = GetMoveSlotToReplace();", 1)
    t = re.sub(r"gMoveNames\[(sMoveRelearner->learnableMoves\[\w+(?:->\w+)?\]|move)\]", r"GetMoveName(\1)", t)
    t = _swap(t, "        StringCopy(sMoveRelearner->listMenuStrbufs[i], GetMoveName(sMoveRelearner->learnableMoves[i]));\n",
              "    {\n        u8 *end = StringCopy(sMoveRelearner->listMenuStrbufs[i], GetMoveName(sMoveRelearner->learnableMoves[i]));\n\n"
              "        PrependFontIdToFit(sMoveRelearner->listMenuStrbufs[i], end, FONT_NORMAL, 72);\n    }\n", 1)
    t = _swap(t, "StringCopy(gStringVar2, sMoveRelearner->listMenuStrbufs[sMoveRelearner->selectedIndex]);",
              "StringCopy(gStringVar2, GetMoveName(sMoveRelearner->learnableMoves[sMoveRelearner->selectedIndex]));", 1)
    for a, b in (("type", "GetMoveType"), ("power", "GetMovePower"), ("accuracy", "GetMoveAccuracy"), ("pp", "GetMovePP")):
        t = _swap(t, f"gBattleMoves[move].{a}", f"{b}(move)")
    t = _swap(t, "gMoveDescriptionPointers[move - 1]", "GetMoveDescription(move)", 1)
    t = t.replace(".label =", ".name =").replace(".index =", ".id =")
    t = _swap(t, "CreateYesNoMenu(&sMoveRelearnerYesNoMenuTemplate, FONT_NORMAL_COPY_2, 0, 2, 0x001, 14, 0);", "CreateYesNoMenu(&sMoveRelearnerYesNoMenuTemplate, 0x001, 14, 0);")
    t = _swap(t, "LoadUserWindowGfx(0, 1, BG_PLTT_ID(14));", "LoadUserWindowBorderGfx(0, 1, BG_PLTT_ID(14));\n        Menu_LoadStdPalAt(BG_PLTT_ID(15));", 1)
    t = _swap(t, "StringCopy_Nickname(", "StringCopy_Nickname(", 1)
    t = re.sub(r"\bNELEMS\(", "ARRAY_COUNT(", t)
    t = _swap(t, "for (i = 0; i < ARRAY_COUNT(sWindowTemplates); i++)", "for (i = 0; i < (int)ARRAY_COUNT(sWindowTemplates) - 1; i++)", 1)
    t = _swap(t, "IsTextPrinterActive(7)", "IsTextPrinterActiveOnWindow(7)", 1)
    t = _swap(t, "GetTextSpeedSetting()", "GetPlayerTextSpeedDelay()", 1)
    # both names of the result, whichever the script reads
    t = re.sub(r"^( +)gSpecialVar_0x8004 = (TRUE|FALSE);", r"\1gSpecialVar_0x8004 = gSpecialVar_Result = \2;", t, flags=re.M)
    t = _swap(t, "            SetMainCallback2(CB2_ReturnToField);", "            gRelearnMode = RELEARN_MODE_NONE;\n            SetMainCallback2(CB2_ReturnToField);", 1)
    return HEAD + "\n" + t
