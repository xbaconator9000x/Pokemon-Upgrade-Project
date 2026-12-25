"""The bag's little menu for an item as FireRed has it: one entry under the other at the right, "<item> is selected." in a window beside it, and the
hack's own words for the entries. The expansion lays them out two by two, as Emerald does."""
from __future__ import annotations

import re
from pathlib import Path

LABELS = {"ACTION_USE": 0, "ACTION_TOSS": 1, "ACTION_REGISTER": 2, "ACTION_GIVE": 3, "ACTION_CANCEL": 4, "ACTION_BATTLE_USE": 5, "ACTION_CHECK": 6, "ACTION_WALK": 9, "ACTION_DESELECT": 10}
COLUMN = """
#define UPC_BAG_COLUMN IS_FRLG      // FALSE: the expansion's two by two
static EWRAM_DATA bool8 sUpcColumn = FALSE;
static EWRAM_DATA u8 sUpcColumnItems[6] = {0};

// UPC: the entries one under the other, and the item's name in a window beside them, as FireRed has it
static void UpcOpenColumn(void)
{
    struct WindowTemplate t = {.bg = 1, .tilemapLeft = 22, .width = 7, .paletteNum = 15, .baseBlock = 0x21D};
    static const struct WindowTemplate sMessage = {.bg = 1, .tilemapLeft = 6, .tilemapTop = 15, .width = 14, .height = 4, .paletteNum = 15, .baseBlock = 0x1B1};
    u32 i, n = 0;

    for (i = 0; i < gBagMenu->contextMenuNumItems && n < ARRAY_COUNT(sUpcColumnItems); i++)
    {
        if (gBagMenu->contextMenuItemsPtr[i] != ACTION_DUMMY)
            sUpcColumnItems[n++] = gBagMenu->contextMenuItemsPtr[i];
    }
    gBagMenu->contextMenuItemsPtr = sUpcColumnItems;
    gBagMenu->contextMenuNumItems = n;
    sUpcColumn = TRUE;
    t.height = 2 * n;
    t.tilemapTop = 19 - 2 * n;
    gBagMenu->windowIds[ITEMWIN_2x3] = AddWindow(&t);
    DrawStdFrameWithCustomTileAndPalette(gBagMenu->windowIds[ITEMWIN_2x3], FALSE, 1, 14);
    PrintMenuActionTexts(gBagMenu->windowIds[ITEMWIN_2x3], FONT_NORMAL, 8, 1, 0, 16, n, sItemMenuActions, sUpcColumnItems);
    InitMenuInUpperLeftCornerNormal(gBagMenu->windowIds[ITEMWIN_2x3], n, 0);
    if (gBagPosition.pocket != POCKET_TM_HM)
    {
        FillWindowPixelBuffer(WIN_DESCRIPTION, PIXEL_FILL(0));
        CopyWindowToVram(WIN_DESCRIPTION, COPYWIN_GFX);
        gBagMenu->windowIds[ITEMWIN_MESSAGE] = AddWindow(&sMessage);
        DrawStdFrameWithCustomTileAndPalette(gBagMenu->windowIds[ITEMWIN_MESSAGE], FALSE, 1, 14);
        AddTextPrinterParameterized(gBagMenu->windowIds[ITEMWIN_MESSAGE], FONT_NORMAL, gStringVar4, 0, 1, TEXT_SKIP_DRAW, NULL);
        CopyWindowToVram(gBagMenu->windowIds[ITEMWIN_MESSAGE], COPYWIN_GFX);
    }
    ScheduleBgCopyTilemapToVram(1);
}

"""


def words(o, t: str) -> str:
    """The hack's words for the entries it shares with the expansion."""
    from .own_start_menu import _word, _words
    from .resolve_strings import _esc
    if "sItemMenuContextActions" not in o.symbols:
        return t
    at = o.follow(o.symbols["sItemMenuContextActions"][0])
    for label, i in LABELS.items():
        w = _words(o, _word(o.hack, at + 8 * i) - 0x08000000)
        if w and "\\n" not in w and "\n" not in w:
            t = re.sub(rf'(\[{label}\]\s*= \{{)(?:\w+|COMPOUND_STRING\("[^"]*"\))(,\s*\{{\w+\}}\}})', lambda m: f'{m[1]}COMPOUND_STRING("{_esc(w)}"){m[2]}', t, count=1)
    return t


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    f = Path(tree) / "src/item_menu.c"
    if not f.exists() or "UPC_BAG_COLUMN" in (t := f.read_text()):
        return None
    head = "static void OpenContextMenu(u8 taskId)\n{"
    i = t.rfind(head)
    tail = "    if (gBagMenu->contextMenuNumItems == 1)\n        PrintContextMenuItems(BagMenu_AddWindow(ITEMWIN_1x1));\n"
    if i < 0 or (k := t.find(tail, i)) < 0:
        return None
    t = t[:k] + "    if (UPC_BAG_COLUMN)\n        UpcOpenColumn();\n    else " + tail.lstrip() + t[k + len(tail):]
    t = t[:i] + COLUMN.lstrip() + t[i:]
    u = t.replace("static void RemoveContextWindow(void)\n{\n", "static void RemoveContextWindow(void)\n{\n    if (sUpcColumn)\n    {\n        sUpcColumn = FALSE;\n        BagMenu_RemoveWindow(ITEMWIN_2x3);\n"
                  "        if (gBagMenu->windowIds[ITEMWIN_MESSAGE] != WINDOW_NONE)\n            BagMenu_RemoveWindow(ITEMWIN_MESSAGE);\n        return;\n    }\n", 1)
    m = re.search(r"static void Task_ItemContext_Normal\(u8 taskId\)\n\{.*?^\}", u, re.S | re.M)
    if u == t or not m:
        return None
    u = u[:m.start()] + m[0].replace("if (gBagMenu->contextMenuNumItems <= 2)", "if (sUpcColumn || gBagMenu->contextMenuNumItems <= 2)") + u[m.end():]
    # each place that opens the menu picks its handler by the number of entries
    u = words(o, u)
    if not dry_run:
        f.write_text(u)
    return "the bag's menu for an item: FireRed's column with the hack's words"


def team_message(o, tree: Path, dry_run: bool = False) -> str | None:
    """The team screen's message has FireRed's plain frame, whichever frame the player picked for the other windows; the expansion gives it that one too."""
    f = Path(tree) / "src/party_menu.c"
    if not f.exists() or "UPC: the plain frame" in (t := f.read_text()):
        return None
    load = "    LoadPalette(gStandardMenuPalette, BG_PLTT_ID(15), PLTT_SIZE_4BPP);\n}\n"
    fade = "        LoadUserWindowBorderGfx_(0, 0x58, BG_PLTT_ID(13));\n"
    draw = "        DrawStdFrameWithCustomTileAndPalette(*windowPtr, FALSE, 0x4F, 13);\n"
    if any(x not in t for x in (load, fade, draw)):
        return None
    t = t.replace(load, load[:-2] + "    if (IS_FRLG)\n        LoadStdWindowGfx(0, 0x58, BG_PLTT_ID(15)); // UPC: the plain frame, for the message\n}\n", 1)
    t = t.replace(fade, "        if (IS_FRLG)\n            LoadStdWindowGfx(0, 0x58, BG_PLTT_ID(15));\n        else\n    " + fade, 1)
    t = t.replace(draw, "        DrawStdFrameWithCustomTileAndPalette(*windowPtr, FALSE, IS_FRLG ? 0x58 : 0x4F, IS_FRLG ? 15 : 13);\n", 1)
    if not dry_run:
        f.write_text(t)
    return "the team screen's message in the plain frame"
