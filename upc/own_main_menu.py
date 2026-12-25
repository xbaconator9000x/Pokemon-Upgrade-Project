"""FireRed's own first menu (Continue, New Game), for games that keep their menus: pret/pokefirered's source of it, fitted to the expansion.
With nothing saved it goes straight on to a new game, as FireRed does; Options is in the START menu."""
from __future__ import annotations

import re
import struct

HEAD = """// The game's own first menu: FireRed's (from pret/pokefirered), with the colours and words this hack gave it.
// Made by upc.own_main_menu. The expansion's own is still in main_menu.c; UPC_OWN_MAIN_MENU picks one.
#include "global.h"
#include "bg.h"
#include "event_data.h"
#include "gpu_regs.h"
#include "help_system.h"
#include "link.h"
#include "menu.h"
#include "mystery_gift_menu.h"
#include "oak_speech.h"
#include "option_menu.h"
#include "overworld.h"
#include "palette.h"
#include "pokedex.h"
#include "quest_log.h"
#include "save.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "title_screen.h"
#include "window.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "upc_own_main_menu.h"
#include "data/upc_own_main_menu_text.h"

#if IS_FRLG

"""
HEADER = """#ifndef GUARD_UPC_OWN_MAIN_MENU_H
#define GUARD_UPC_OWN_MAIN_MENU_H

#define UPC_OWN_MAIN_MENU IS_FRLG   // FALSE: the expansion's main menu

void UpcOwnMainMenu_Init(void);

#endif // GUARD_UPC_OWN_MAIN_MENU_H
"""
_SWAP = [
    ("SAVE_STATUS_INVALID", "SAVE_STATUS_CORRUPT"),
    ("IsTextPrinterActive(", "IsTextPrinterActiveOnWindow("),
    ("GetUserWindowGraphics(", "GetWindowFrameTilesPal("),
    (")->palette", ")->pal"),
    ("WaitDma3Request(-1) != -1", "!IsDma3ManagerBusyWithBgCopy()"),
    ("StartNewGameScene()", "StartNewGameSceneFrlg()"),
    ("StringAppend(ptr, gTextJPDummy_Hiki);", ""),
    ("StringAppend(ptr, gTextJPDummy_Ko);", ""),
]


def convert(src: str) -> str:
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    for a, b in _SWAP:
        if a not in t:
            raise ValueError(f"main menu: {a} is not in the original's source")
        t = t.replace(a, b)
    t = re.sub(r"static void CB2_InitMainMenu_2\(void\)\n\{.*?\n\}\n", "", t, flags=re.S)
    t = t.replace("void CB2_InitMainMenu(void)", "void UpcOwnMainMenu_Init(void)")
    t = re.sub(r"^static const u8 sString_\w+\[\].*\n", "", t, flags=re.M)
    t = re.sub(r"\n +ptr = (ConvertIntToDecimalStringN\([^;]*;)\n +\n", r"\n    \1\n", t)
    return HEAD + t.strip() + "\n\n#endif // IS_FRLG\n"


def layout(o, t: str) -> str:
    """Where the hack has the windows, and the letters' colours."""
    # the player's name and numbers are in a colour set from the code, one for a boy and one for a girl
    for a, was, old in ((0xC7F8, 0x7E04, "RGB(4, 16, 31)"), (0xC85C, 0x547F, "RGB(31, 3, 21)")):
        new = int.from_bytes(o.hack[a:a + 4], "little")
        if int.from_bytes(o.base[a:a + 4], "little") == was != new and new < 0x8000:
            t = t.replace(f"pal = {old};", f"pal = {new:#06x};")
    at = o.symbols
    rows = re.findall(r"    \[(MAIN_MENU_WINDOW_\w+)\] = \{\n", t)
    a = next((x for x in at.get("sWindowTemplate", []) if o.base[x - 0x08000000:][:7] == bytes((0, 3, 1, 24, 2, 15, 0))), None)
    if a is None:
        return t
    h = o.follow(a)
    for i, name in enumerate(rows):
        bg, x, y, w, hi, pal, block = struct.unpack_from("<6BH", o.hack, h + 8 * i)
        if bg > 3 or not 0 < w <= 30 or not 0 < hi <= 20 or x + w > 32 or y + hi > 32 or pal > 15:
            return t
        body = f"        .bg = {bg},\n        .tilemapLeft = {x},\n        .tilemapTop = {y},\n        .width = {w},\n        .height = {hi},\n        .paletteNum = {pal},\n        .baseBlock = 0x{block:03x}\n"
        t = re.sub(r"(    \[" + name + r"\] = \{\n)(?:        .*\n)+", lambda m: m[1] + body, t, count=1)
    return t


def options(o, t: str) -> str:
    """A menu that is also there with nothing saved, with Options under New Game (FireRed goes straight to a new game): the word that names what follows
    the check of the save says so."""
    was, now = (int.from_bytes(r[0xC76C:0xC770], "little") for r in (o.base, o.hack))
    if was != 0x0800CA95 or now == was or now >> 24 != 8:
        return t
    from .own_start_menu import _word, _words
    a = o.follow(o.symbols["gText_MenuOption"][0]) if "gText_MenuOption" in o.symbols else 0
    word = (_words(o, a) if a else None) or "OPTIONS"
    if "\\" in word or '"' in word:
        word = "OPTIONS"

    def once(t: str, old: str, new: str) -> str:
        if t.count(old) != 1:
            raise ValueError(f"main menu with Options: {old[:50]!r} is there {t.count(old)} times")
        return t.replace(old, new)
    t = once(t, "        if (gTasks[taskId].tMenuType == MAIN_MENU_NEWGAME)\n            gTasks[taskId].func = Task_ExecuteMainMenuSelection;\n        else\n            gTasks", "        gTasks")
    t = once(t, "sMenuCursorYMax[] = { 0, 1, 2 };", f"sMenuCursorYMax[] = {{ 1, 2, 2 }};\nstatic const u8 sText_Options[] = _(\"{word}\");      // UPC: the hack's menu has it, saved game or not")
    t = once(t, "        CopyWindowToVram(MAIN_MENU_WINDOW_NEWGAME_ONLY, COPYWIN_FULL);\n", "        CopyWindowToVram(MAIN_MENU_WINDOW_NEWGAME_ONLY, COPYWIN_FULL);\n        PrintOptions(MAIN_MENU_WINDOW_NEWGAME, 5);\n")
    t = once(t, "        CopyWindowToVram(MAIN_MENU_WINDOW_CONTINUE, COPYWIN_GFX);\n        CopyWindowToVram(MAIN_MENU_WINDOW_NEWGAME, COPYWIN_FULL);\n",
             "        CopyWindowToVram(MAIN_MENU_WINDOW_CONTINUE, COPYWIN_GFX);\n        CopyWindowToVram(MAIN_MENU_WINDOW_NEWGAME, COPYWIN_FULL);\n        PrintOptions(MAIN_MENU_WINDOW_MYSTERYGIFT, 17);\n")
    t = once(t, "static void Task_PrintMainMenuText(u8 taskId)\n{", """static void PrintOptions(u32 window, u32 top)
{
    struct WindowTemplate at = sWindowTemplate[window];

    at.tilemapTop = top;
    SetWindowAttribute(window, WINDOW_TILEMAP_TOP, top);
    FillWindowPixelBuffer(window, PIXEL_FILL(10));
    AddTextPrinterParameterized3(window, FONT_NORMAL, 2, 2, sTextColor1, -1, sText_Options);
    MainMenu_DrawWindow(&at);
    PutWindowTilemap(window);
    CopyWindowToVram(window, COPYWIN_FULL);
}

static void Task_PrintMainMenuText(u8 taskId)
{""")
    t = once(t, "        win0vTop = 0x00 << 8;\n        win0vBot = 0x20;\n", "        win0vTop = (cursorPos == 0 ? 0x00 : 0x20) << 8;\n        win0vBot = cursorPos == 0 ? 0x20 : 0x40;\n")
    return once(t, "    s32 menuAction;\n    if (!gPaletteFade.active)\n    {\n", """    s32 menuAction;
    if (!gPaletteFade.active)
    {
        if (gTasks[taskId].tMenuType != MAIN_MENU_MYSTERYGIFT && gTasks[taskId].tCursorPos == sMenuCursorYMax[gTasks[taskId].tMenuType])
        {
            FreeAllWindowBuffers();
            DestroyTask(taskId);
            SetGpuReg(REG_OFFSET_BLDCNT, 0);
            gMain.savedCallback = UpcOwnMainMenu_Init;
            SetMainCallback2(CB2_InitOptionMenu);
            return;
        }
""")


def find_panels(o) -> dict | None:
    """A menu of three panels over a picture (Odyssey): its code and data are one piece, and CB2_InitMainMenu jumps to its end."""
    from .own_start_menu import _hook, _words
    at = _hook(o, 0xC300)
    if at is None or any(o.hack[at + x] != 0x10 for x in (0x1C, 0x110, 0x1E4, 0x7D0)):
        return None
    word = lambda x: int.from_bytes(o.hack[at + x:at + x + 4], "little") - 0x08000000
    picture = word(-0x680)
    if not 0 < picture < len(o.hack) or o.hack[picture] != 0x10 or word(-0x674) != at + 0x1E4:
        return None
    text = at + 0x934
    words = {k: _words(o, text + x) for k, x in {"OPTION": 0x28, "DEX": 0x30, "TIME": 0x3C, "BADGES": 0x44, "TEAM": 0x50}.items()}
    words["CONTINUE"], words["NEW"] = _words(o, word(-0xE0)), _words(o, word(-0xFC))
    if not all(words.values()):
        return None
    return {"words": words, "art": {"panels.bin.lz": (at + 0x1C, 0), "panels_new.bin.lz": (at + 0x110, 0), "picture.bin.lz": (at + 0x1E4, 0), "panels.4bpp.lz": (at + 0x7D0, 0),
                                    "picture.4bpp.lz": (picture, 0), "chosen.gbapal": (at + 0x884, 32), "panel.gbapal": (at + 0x8A4, 32), "picture.gbapal": (at + 0x904, 32),
                                    "text.gbapal": (at + 0x928, 10)}}
