"""FireRed's shop: the wares in a frame over the counter, what one is for along the whole foot of the screen, and a layout of its own for TMs.

The expansion sells in Emerald's narrower screen, where a description is 14 tiles wide: the hack's, written for 25, were cut off in the middle
of a line. The buying itself stays the expansion's; the windows, the frame, the view of the shop and where things stand are FireRed's
(pret/pokefirered's src/shop.c and src/buy_menu_helpers.c), with the pictures of this hack."""
from __future__ import annotations

import re
from pathlib import Path

ART = {"gBuyMenuFrame_Gfx": "graphics/shop_menu/shop_menu.4bpp.lz", "gBuyMenuFrame_Tilemap": "graphics/shop_menu/shop_tilemap.bin.lz",
       "gBuyMenuFrame_TmHmTilemap": "graphics/shop_menu/shop_tm_hm_tilemap.bin.lz", "gBuyMenuFrame_Pal": "graphics/shop_menu/shop_menu.gbapal.lz"}

WINDOW = "    [{}] = {{ .bg = 0, .tilemapLeft = {}, .tilemapTop = {}, .width = {}, .height = {}, .paletteNum = {}, .baseBlock = {} }},\n"
PLACES = {      # FireRed's two sets: name -> left, top, width, height, palette, first tile
    "sShopBuyMenuWindowTemplates": (("WIN_MONEY", 1, 1, 8, 3, 15, 0x27), ("WIN_ITEM_LIST", 11, 1, 17, 12, 14, 0xF1), ("WIN_ITEM_DESCRIPTION", 5, 14, 25, 6, 15, 0x1BD),
                                    ("WIN_QUANTITY_IN_BAG", 1, 11, 13, 2, 15, 0x3F), ("WIN_QUANTITY_PRICE", 17, 9, 12, 4, 14, 0xC1), ("WIN_MESSAGE", 2, 15, 26, 4, 14, 0x59)),
    "sShopBuyMenuWindowTemplatesTM": (("WIN_MONEY", 1, 1, 8, 3, 15, 0x27), ("WIN_ITEM_LIST", 11, 1, 17, 10, 14, 0xF1), ("WIN_ITEM_DESCRIPTION", 12, 12, 18, 8, 14, 0x19B),
                                      ("WIN_QUANTITY_IN_BAG", 1, 11, 13, 2, 15, 0x3F), ("WIN_QUANTITY_PRICE", 17, 9, 12, 4, 14, 0xC1), ("WIN_MESSAGE", 2, 15, 26, 4, 14, 0x59),
                                      ("WIN_TM_NAME", 1, 14, 10, 4, 14, 0x22B)),
}

TOP = """
// UPC: the hack's own shop, as FireRed lays it out
#define WIN_TM_NAME (WIN_MESSAGE + 1)
#define COLORID_ON_FRAME (COLORID_GRAY_CURSOR + 1)
#define UPC_SHOP_FONT @FONT@
#define UPC_SHOP_PADDING @PADDING@
#define UPC_FRAME_TILE 0x3DC

static const u32 sUpcShopGfx[] = INCBIN_U32("@DIR@/gBuyMenuFrame_Gfx.bin");
static const u32 sUpcShopTilemap[] = INCBIN_U32("@DIR@/gBuyMenuFrame_Tilemap.bin");
static const u32 sUpcShopTmTilemap[] = INCBIN_U32("@DIR@/gBuyMenuFrame_TmHmTilemap.bin");
static const u32 sUpcShopPal[] = INCBIN_U32("@DIR@/gBuyMenuFrame_Pal.bin");
static const u16 sUpcShopStdFrame[] = INCBIN_U16("@DIR@/std_frame.bin");
static const u16 sUpcShopTextPals[] = INCBIN_U16("@DIR@/text_palettes.bin");
static const u8 sText_UpcShopMoney[] = _("@MONEY@");
static const u8 sText_UpcNoTm[] = _("- - -");
static const u8 sText_UpcNoTmName[] = _("- - - - - - -");

static EWRAM_DATA bool8 sUpcTmMart = FALSE;
static EWRAM_DATA u16 sUpcQuantityArrows = 0;

static void UpcShopPrintMoney(u32 windowId, u32 right, u32 y, u32 amount, u32 speed)
{
    ConvertIntToDecimalStringN(gStringVar1, amount, STR_CONV_MODE_LEFT_ALIGN, MAX_MONEY_DIGITS);
    StringExpandPlaceholders(gStringVar4, gText_PokedollarVar1);
    AddTextPrinterParameterized(windowId, FONT_SMALL, gStringVar4, right - GetStringWidth(FONT_SMALL, gStringVar4, 0), y, speed, NULL);
}

static void UpcShopDrawMoneyBox(u32 speed)
{
    FillWindowPixelBuffer(WIN_MONEY, PIXEL_FILL(1));
    AddTextPrinterParameterized(WIN_MONEY, UPC_SHOP_FONT, sText_UpcShopMoney, 0, 0, TEXT_SKIP_DRAW, NULL);
    UpcShopPrintMoney(WIN_MONEY, 64, 12, GetMoney(&gSaveBlock1Ptr->money), speed);
}

static void UpcShopColourDescription(bool32 chosen)
{
    if (sUpcTmMart)
        SetBgTilemapPalette(1, 0, 12, 30, 8, chosen ? 6 : 11);
    else
        SetBgTilemapPalette(1, 0, 14, 30, 6, chosen ? 6 : 11);
    ScheduleBgCopyTilemapToVram(1);
}

static void UpcShopPrintTm(enum Item item)
{
    FillWindowPixelBuffer(WIN_TM_NAME, PIXEL_FILL(0));
    if (item != LIST_CANCEL && GetItemPocket(item) == POCKET_TM_HM)
    {
        enum Move move = ItemIdToBattleMoveId(item);

        AddTextPrinterParameterized4(WIN_TM_NAME, FONT_SMALL, 0, 0, 0, 0, sShopBuyMenuTextColors[COLORID_ITEM_LIST], TEXT_SKIP_DRAW, GetItemName(item));
        AddTextPrinterParameterized4(WIN_TM_NAME, GetFontIdToFit(GetMoveName(move), UPC_SHOP_FONT, 0, 80), 0, 16, 0, 0, sShopBuyMenuTextColors[COLORID_ITEM_LIST], 0, GetMoveName(move));
    }
    else
    {
        AddTextPrinterParameterized4(WIN_TM_NAME, FONT_SMALL, 0, 0, 0, 0, sShopBuyMenuTextColors[COLORID_ITEM_LIST], TEXT_SKIP_DRAW, sText_UpcNoTm);
        AddTextPrinterParameterized4(WIN_TM_NAME, UPC_SHOP_FONT, 0, 16, 0, 0, sShopBuyMenuTextColors[COLORID_ITEM_LIST], 0, sText_UpcNoTmName);
    }
}

"""

DESCRIBE = """    FillWindowPixelBuffer(WIN_ITEM_DESCRIPTION, PIXEL_FILL(0));
    if (sUpcTmMart)
    {
        StringCopy(gStringVar4, description);
        StripLineBreaks(gStringVar4);
        BreakStringAutomatic(gStringVar4, 18 * 8 - 4, 4, UPC_SHOP_FONT, HIDE_SCROLL_PROMPT);
        AddTextPrinterParameterized4(WIN_ITEM_DESCRIPTION, UPC_SHOP_FONT, 2, 3, 0, 0, sShopBuyMenuTextColors[COLORID_ON_FRAME], 0, gStringVar4);
        UpcShopPrintTm(item);
    }
    else
    {
        AddTextPrinterParameterized4(WIN_ITEM_DESCRIPTION, UPC_SHOP_FONT, 0, 3, 0, 0, sShopBuyMenuTextColors[COLORID_ON_FRAME], 0, description);
    }
}
"""

BODIES = {
    "BuyMenuAddScrollIndicatorArrows": """    if (sShopData->scrollIndicatorsTaskId == TASK_NONE && sMartInfo.itemCount + 1 > sShopData->itemsShowed)
    {
        sShopData->scrollIndicatorsTaskId = AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_UP, 160, 8, sUpcTmMart ? 88 : 104,
            sMartInfo.itemCount - sShopData->itemsShowed + 1, TAG_SCROLL_ARROW, TAG_SCROLL_ARROW, &sShopData->scrollOffset);
    }
""",
    "BuyMenuDecompressBgGraphics": """    u16 *palettes = Alloc(2 * PLTT_SIZE_4BPP);

    DecompressAndCopyTileDataToVram(1, sUpcShopGfx, 0x480, UPC_FRAME_TILE, 0);
    DecompressDataWithHeaderWram(sUpcTmMart ? sUpcShopTmTilemap : sUpcShopTilemap, sShopData->tilemapBuffers[0]);
    DecompressDataWithHeaderWram(sUpcShopPal, palettes);
    LoadPalette(&palettes[0], BG_PLTT_ID(11), PLTT_SIZE_4BPP);
    LoadPalette(&palettes[16], BG_PLTT_ID(6), PLTT_SIZE_4BPP);
    Free(palettes);
""",
    "BuyMenuInitWindows": """    InitWindows(sUpcTmMart ? sShopBuyMenuWindowTemplatesTM : sShopBuyMenuWindowTemplates);
    DeactivateAllTextPrinters();
    LoadUserWindowBorderGfx(WIN_MONEY, 1, BG_PLTT_ID(13));
    LoadMessageBoxGfx(WIN_MONEY, 0x13, BG_PLTT_ID(14));
    LoadBgTiles(0, sUpcShopStdFrame, sizeof(sUpcShopStdFrame), 0xA);
    LoadPalette(&sUpcShopTextPals[16], BG_PLTT_ID(15), PLTT_SIZE_4BPP);
    PutWindowTilemap(WIN_MONEY);
    PutWindowTilemap(WIN_ITEM_LIST);
    PutWindowTilemap(WIN_ITEM_DESCRIPTION);
    if (sUpcTmMart)
        PutWindowTilemap(WIN_TM_NAME);
""",
    "BuyMenuPrint": """    AddTextPrinterParameterized4(windowId, UPC_SHOP_FONT, x, y, 0, 0, sShopBuyMenuTextColors[colorSet], speed, text);
""",
    "BuyMenuDrawGraphics": """    BuyMenuDrawMapGraphics();
    BuyMenuCopyMenuBgToBg1TilemapBuffer();
    DrawStdFrameWithCustomTileAndPalette(WIN_MONEY, FALSE, 0xA, 15);
    UpcShopDrawMoneyBox(TEXT_SKIP_DRAW);
    CopyWindowToVram(WIN_MONEY, COPYWIN_GFX);
    ScheduleBgCopyTilemapToVram(0);
    ScheduleBgCopyTilemapToVram(1);
    ScheduleBgCopyTilemapToVram(2);
    ScheduleBgCopyTilemapToVram(3);
""",
    "BuyMenuCopyMenuBgToBg1TilemapBuffer": """    s16 i;
    u16 *dest = sShopData->tilemapBuffers[1];
    const u16 *src = sShopData->tilemapBuffers[0];

    for (i = 0; i < 1024; i++)
    {
        if (src[i] != 0)
            dest[i] = src[i] + ((11 << 12) | UPC_FRAME_TILE);
    }
""",
    "BuyMenuPrintItemQuantityAndPrice": """    s16 *data = gTasks[taskId].data;

    FillWindowPixelBuffer(WIN_QUANTITY_PRICE, PIXEL_FILL(1));
    UpcShopPrintMoney(WIN_QUANTITY_PRICE, 94, 10, sShopData->totalCost, TEXT_SKIP_DRAW);
    ConvertIntToDecimalStringN(gStringVar1, tItemCount, STR_CONV_MODE_LEADING_ZEROS, 2 + (tItemCount > 99));
    StringExpandPlaceholders(gStringVar4, gText_xVar1);
    AddTextPrinterParameterized4(WIN_QUANTITY_PRICE, FONT_SMALL, 2, 10, 0, 0, sShopBuyMenuTextColors[COLORID_NORMAL], 0, gStringVar4);
""",
}


def _replace(t: str, old: str, new: str, n: int = 1) -> str:
    if t.count(old) != n:
        raise ValueError(f"own shop: {old[:60]!r} found {t.count(old)} times")
    return t.replace(old, new)


def _body(t: str, name: str, body: str) -> str:
    m = re.search(r"^static \w[\w ]*\b" + name + r"\([^;{]*\)\n\{\n(.*?)^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"own shop: {name} not found")
    return t[:m.start(1)] + body + t[m.end(1):]


def convert(t: str, folder: str, money: str, font: bool) -> str:
    """The expansion's src/shop.c with FireRed's screen."""
    names = "".join(TOP.partition("static void UpcShopPrintMoney")[0:1])
    code = TOP[len(names):]
    fill = lambda s: s.replace("@DIR@", folder).replace("@MONEY@", money).replace("@FONT@", "FONT_OWN" if font else "FONT_NORMAL").replace("@PADDING@", "2" if font else "0")
    windows = ""
    for name, rows in PLACES.items():
        windows += f"static const struct WindowTemplate {name}[] =\n{{\n" + "".join(WINDOW.format(*r[:-1], hex(r[-1])) for r in rows) + "    DUMMY_WIN_TEMPLATE\n};\n\n"
    m = re.search(r"^static const struct WindowTemplate sShopBuyMenuWindowTemplates\[\] =\n\{\n.*?^\};\n\n", t, re.M | re.S)
    if not m:
        raise ValueError("own shop: the windows not found")
    t = t[:m.start()] + windows + t[m.end():]
    first = t.index("static const struct ListMenuTemplate sShopBuyMenuListTemplate")
    t = t[:first] + fill(names).lstrip("\n") + t[first:]
    last = t.index("static u8 CreateShopMenu(u8 martType)\n{")
    t = t[:last] + fill(code) + t[last:]
    t = _replace(t, "    .item_X = 8,\n    .cursor_X = 0,\n    .upText_Y = 1,\n", "    .item_X = 9,\n    .cursor_X = 1,\n    .upText_Y = 2,\n")
    t = _replace(t, "    .itemVerticalPadding = 0,\n    .scrollMultiple = LIST_NO_MULTIPLE_SCROLL,\n    .fontId = FONT_NARROW,\n",
                 "    .itemVerticalPadding = UPC_SHOP_PADDING,\n    .scrollMultiple = LIST_NO_MULTIPLE_SCROLL,\n    .fontId = UPC_SHOP_FONT,\n")
    t = _replace(t, "    .textNarrowWidth = 84,\n", "    .textNarrowWidth = 92,\n")
    t = _replace(t, "    .tilemapTop = 9,\n    .width = 5,\n    .height = 4,\n    .paletteNum = 15,\n    .baseBlock = 0x020E,\n",
                 "    .tilemapTop = 9,\n    .width = 6,\n    .height = 4,\n    .paletteNum = 14,\n    .baseBlock = 0xC1,\n")
    t = _replace(t, "    [COLORID_GRAY_CURSOR] = {0, 3, 2},\n", "    [COLORID_GRAY_CURSOR] = {0, 3, 2},\n    [COLORID_ON_FRAME]    = {0, 1, 2},\n")
    for name, body in BODIES.items():
        t = _body(t, name, body)
    # what is for sale, and how many lines of it are shown
    t = _replace(t, "    sListMenuItems = Alloc((sMartInfo.itemCount + 1) * sizeof(*sListMenuItems));\n",
                 "    sUpcTmMart = FALSE;\n    for (i = 0; sMartInfo.martType == MART_TYPE_NORMAL && i < sMartInfo.itemCount; i++)\n"
                 "        if (GetItemPocket(sMartInfo.itemList[i]) == POCKET_TM_HM)\n            sUpcTmMart = TRUE;\n"
                 "    sListMenuItems = Alloc((sMartInfo.itemCount + 1) * sizeof(*sListMenuItems));\n")
    t = _replace(t, "    if (gMultiuseListMenuTemplate.totalItems > MAX_ITEMS_SHOWN)\n        gMultiuseListMenuTemplate.maxShowed = MAX_ITEMS_SHOWN;\n",
                 "    if (gMultiuseListMenuTemplate.totalItems > (sUpcTmMart ? 5 : 6))\n        gMultiuseListMenuTemplate.maxShowed = sUpcTmMart ? 5 : 6;\n")
    a = t.index("    FillWindowPixelBuffer(WIN_ITEM_DESCRIPTION, PIXEL_FILL(0));\n")
    t = t[:a] + DESCRIBE + t[t.index("}\n", a) + 2:]
    t = _replace(t, "    if (item != LIST_CANCEL)\n        BuyMenuAddItemIcon(item, sShopData->iconSlot);\n    else\n",
                 "    if (sUpcTmMart)\n        ; // a machine's number and move stand in its icon's place\n    else if (item != LIST_CANCEL)\n        BuyMenuAddItemIcon(item, sShopData->iconSlot);\n    else\n")
    t = _replace(t, "gSprites[spriteId].y2 = 88;", "gSprites[spriteId].y2 = 140;")
    t = _replace(t, "AddDecorationIconObject(item, 20, 84, 1,", "AddDecorationIconObject(item, 20, 136, 1,")
    t = _replace(t, "        x = GetStringRightAlignXOffset(FONT_NARROW, gStringVar4, 120);\n        AddTextPrinterParameterized4(windowId, FONT_NARROW,",
                 "        x = GetStringRightAlignXOffset(FONT_SMALL, gStringVar4, 134);\n        AddTextPrinterParameterized4(windowId, FONT_SMALL,")
    t = _replace(t, "    BuyMenuPrint(WIN_ITEM_LIST, gText_SelectorArrow2, 0, y, 0, colorSet);", "    BuyMenuPrint(WIN_ITEM_LIST, gText_SelectorArrow2, 1, y, 0, colorSet);")
    t = _replace(t, "DisplayMessageAndContinueTask(taskId, WIN_MESSAGE, 10, 14,", "DisplayMessageAndContinueTask(taskId, WIN_MESSAGE, 0x13, 14,")
    # the view over the counter: five tiles wide, one step further down, in the layers the map has
    t = _replace(t, "    x -= 4;\n    y -= 4;\n", "    x -= 2;\n    y -= 3;\n")
    t = _replace(t, "        for (i = 0; i < 15; i++)\n", "        for (i = 0; i < 5; i++)\n")
    t = _replace(t, "            if (BuyMenuCheckForOverlapWithMenuBg(i, j) == TRUE)\n                metatileLayerType = MapGridGetMetatileLayerTypeAt(x + i, y + j);\n"
                    "            else\n                metatileLayerType = METATILE_LAYER_TYPE_COVERED;\n", "            metatileLayerType = MapGridGetMetatileLayerTypeAt(x + i, y + j);\n")
    t = _replace(t, "    u16 offset2 = y * 64;\n\n    switch (metatileLayerType)", "    u16 offset2 = y * 64 + 64;\n\n    switch (metatileLayerType)")
    t = t.replace("facingX - 4 + x", "facingX - 3 + x")
    t = _replace(t, "[X_COORD] * 16 + 8,", "[X_COORD] * 16 - 8,")
    t, n = re.subn(r"^        if \(BuyMenuCheckIfObjectEventOverlapsMenuBg\(.*?^        \}\n\n", "", t, count=1, flags=re.M | re.S)
    t = re.sub(r"^static bool8 BuyMenuCheck(?:IfObjectEventOverlapsMenuBg|ForOverlapWithMenuBg)\([^;{]*\)(?:;\n|\n\{\n.*?^\}\n\n)", "", t, flags=re.M | re.S)
    # choosing one: the foot of the screen changes colour, and arrows stand by the number
    t = _replace(t, "            BuyMenuPrintCursor(tListTaskId, COLORID_GRAY_CURSOR);\n", "            BuyMenuPrintCursor(tListTaskId, COLORID_GRAY_CURSOR);\n            UpcShopColourDescription(TRUE);\n")
    t = _replace(t, "    PutWindowTilemap(WIN_ITEM_DESCRIPTION);\n    ScheduleBgCopyTilemapToVram(0);\n    BuyMenuAddScrollIndicatorArrows();\n",
                 "    PutWindowTilemap(WIN_ITEM_DESCRIPTION);\n    if (sUpcTmMart)\n        PutWindowTilemap(WIN_TM_NAME);\n    UpcShopColourDescription(FALSE);\n"
                 "    ScheduleBgCopyTilemapToVram(0);\n    BuyMenuAddScrollIndicatorArrows();\n")
    t = _replace(t, "    DrawStdFrameWithCustomTileAndPalette(WIN_QUANTITY_IN_BAG, FALSE, 1, 13);\n", "    DrawStdFrameWithCustomTileAndPalette(WIN_QUANTITY_IN_BAG, FALSE, 0xA, 15);\n")
    t = _replace(t, "    BuyMenuPrint(WIN_QUANTITY_IN_BAG, gStringVar4, 0, 1, 0, COLORID_NORMAL);\n", "    BuyMenuPrint(WIN_QUANTITY_IN_BAG, gStringVar4, 0, 2, 0, COLORID_NORMAL);\n")
    t = _replace(t, "    gTasks[taskId].func = Task_BuyHowManyDialogueHandleInput;\n",
                 "    if (sShopData->maxQuantity != 1)\n    {\n        sUpcQuantityArrows = 1;\n"
                 "        sShopData->scrollIndicatorsTaskId = AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_UP, 152, 72, 104, 2, TAG_SCROLL_ARROW, TAG_SCROLL_ARROW, &sUpcQuantityArrows);\n    }\n"
                 "    gTasks[taskId].func = Task_BuyHowManyDialogueHandleInput;\n")
    t = _replace(t, "            ClearStdWindowAndFrameToTransparent(WIN_QUANTITY_PRICE, FALSE);\n", "            BuyMenuRemoveScrollIndicatorArrows();\n            ClearStdWindowAndFrameToTransparent(WIN_QUANTITY_PRICE, FALSE);\n", 2)
    t = _replace(t, "    PrintMoneyAmountInMoneyBox(WIN_MONEY, GetMoney(&gSaveBlock1Ptr->money), 0);\n", "    UpcShopDrawMoneyBox(0);\n")
    if '#include "line_break.h"' not in t:
        t = t.replace('#include "item.h"\n', '#include "item.h"\n#include "line_break.h"\n', 1)
    return t


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    from .own_menus import FOLDER, _esc
    f = Path(tree) / "src/shop.c"
    if not f.exists() or "sUpcTmMart" in (t := f.read_text()) or any(not (o.root / p).is_file() for p in ART.values()):
        return None
    folder = f"{FOLDER}/shop"
    t = convert(t, folder, _esc(o.words("gText_TrainerCardMoney") or "MONEY"), "FONT_OWN" in (Path(tree) / "include/text.h").read_text())
    if not dry_run:
        at = Path(tree) / folder
        at.mkdir(parents=True, exist_ok=True)
        for name, path in ART.items():
            (at / f"{name}.bin").write_bytes(o.picture(name, path))
        (at / "std_frame.bin").write_bytes(o.picture("gStdTextWindow_Gfx", "graphics/text_window/std.4bpp"))
        a = o.follow(o.symbols["gTextWindowPalettes"][0])
        (at / "text_palettes.bin").write_bytes(o.hack[a:a + 32] + o.hack[a + 96:a + 128])
        f.write_text(t)
    return "the shop: the game's own screen, with room for its descriptions"


WINDOWS_PC = {"LIST": (14, 1, 15, 11, 0x001), "MESSAGE": (1, 14, 28, 5, 0x0A6), "ICON": (1, 8, 3, 3, 0x153), "TITLE": (1, 1, 11, 2, 0x139), "QUANTITY": (6, 9, 6, 2, 0x15C), "YESNO": (6, 7, 5, 4, 0x168)}


def computer(tree: Path, dry_run: bool = False) -> str | None:
    """The player's PC: FireRed's choices (nothing to decorate, nothing to throw away), and a list of items with the description along the foot
    of the screen, where the hack's lines have the room they were written for. The boxes' item view gets its lines broken to its own width."""
    f = Path(tree) / "src/player_pc.c"
    if not f.exists() or "UPC: FireRed's PC" in (t := f.read_text()):
        return None
    t = _replace(t, "static const u8 sBedroomPC_OptionOrder[] =\n{\n    MENU_ITEMSTORAGE,\n    MENU_MAILBOX,\n    MENU_DECORATION,\n    MENU_TURNOFF\n};",
                 "static const u8 sBedroomPC_OptionOrder[] = // UPC: FireRed's PC\n{\n    MENU_ITEMSTORAGE,\n    MENU_MAILBOX,\n    MENU_TURNOFF\n};")
    # the entry for throwing away leaves the menu: the last one takes its number
    t = _replace(t, "    MENU_DEPOSIT,\n    MENU_TOSS,\n    MENU_EXIT\n};", "    MENU_DEPOSIT,\n    MENU_EXIT,\n    MENU_TOSS = MENU_EXIT\n};")
    t = _replace(t, '    [MENU_TOSS]     = COMPOUND_STRING("Throw away items stored in the PC."),\n', "") if '"Throw away items stored in the PC."' in t \
        else re.sub(r"    \[MENU_TOSS\]     = COMPOUND_STRING\([^\n]*\n", "", t, count=1)
    t = _replace(t, "    [MENU_TOSS]     = { sText_TossItem,     {ItemStorage_Toss} },\n", "")
    t = _replace(t, "static void ItemStorage_Toss(u8 taskId);\n", "static void UNUSED ItemStorage_Toss(u8 taskId);\n") if "static void ItemStorage_Toss(u8 taskId);\n" in t else t.replace("static void ItemStorage_Toss(u8);\n", "static void UNUSED ItemStorage_Toss(u8);\n", 1)
    for name, (left, top, w, h, base) in WINDOWS_PC.items():
        t, n = re.subn(r"(    \[ITEMPC_WIN_" + name + r"\] = \{\n        \.bg = 0,\n)        \.tilemapLeft = \d+,\n        \.tilemapTop = \d+,\n        \.width = \d+,\n        \.height = \d+,\n        \.paletteNum = 15,\n        \.baseBlock = \w+\n",
                       rf"\g<1>        .tilemapLeft = {left},\n        .tilemapTop = {top},\n        .width = {w},\n        .height = {h},\n        .paletteNum = 15,\n        .baseBlock = {base:#x}\n", t)
        if n != 1:
            raise ValueError(f"own PC: the window {name} not found")
    t = _replace(t, "        .width = 10,\n        .height = 8,\n", "        .width = 10,\n        .height = 6,\n")
    t = _replace(t, "    .upText_Y = 9,\n", "    .upText_Y = 4,\n")
    t = _replace(t, "    .textNarrowWidth = 74,\n", "    .textNarrowWidth = 90,\n")
    t = _replace(t, "GetStringRightAlignXOffset(FONT_NARROW, gStringVar4, 104)", "GetStringRightAlignXOffset(FONT_NARROW, gStringVar4, 119)")
    t = _replace(t, "x = GetStringCenterAlignXOffset(FONT_NORMAL, text, 104);", "x = GetStringCenterAlignXOffset(FONT_NORMAL, text, 88);")
    t = _replace(t, "    AddTextPrinterParameterized(windowId, FONT_NORMAL, description, 0, 1, 0, NULL);\n", "    AddTextPrinterParameterized(windowId, FONT_SMALL, description, 2, 2, 0, NULL);\n")
    t = _replace(t, "    StringExpandPlaceholders(gStringVar4, string);\n    AddTextPrinterParameterized(windowId, FONT_NORMAL, gStringVar4, 0, 1, 0, NULL);\n",
                 "    StringExpandPlaceholders(gStringVar4, string);\n    AddTextPrinterParameterized(windowId, FONT_SMALL, gStringVar4, 2, 2, 0, NULL);\n")
    t = _replace(t, "AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_UP, 176, 12, 148,", "AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_UP, 172, 8, 100,")
    t = _replace(t, "&gPlayerPCItemPageInfo.count, 8);", "&gPlayerPCItemPageInfo.count, 5);")
    t = _replace(t, "SWAP_LINE_LENGTH, 128, (y+1) * 16);", "SWAP_LINE_LENGTH, 112, (y+1) * 16 - 5);")
    if not dry_run:
        f.write_text(t)
    b = Path(tree) / "src/pokemon_storage_system.c"
    s = b.read_text()
    old = "    AddTextPrinterParameterized5(WIN_ITEM_DESC, FONT_NORMAL, description, 4, 0, 0, NULL, 0, 1);\n"
    if old in s and not dry_run:
        s = s.replace(old, "    StringCopy(gStringVar4, description);\n    StripLineBreaks(gStringVar4);\n    BreakStringAutomatic(gStringVar4, 158, 4, FONT_SMALL, HIDE_SCROLL_PROMPT);\n"
                           "    AddTextPrinterParameterized5(WIN_ITEM_DESC, FONT_SMALL, gStringVar4, 4, 2, 0, NULL, 0, 1);\n", 1)
        if '#include "line_break.h"' not in s:
            s = s.replace('#include "global.h"\n', '#include "global.h"\n#include "line_break.h"\n', 1)
        b.write_text(s)
    return "the PC: FireRed's choices, and room for the descriptions of what it keeps"


BOX = """    AddTextPrinterParameterized({win}, UPC_BOX_FONT, {word}, 0, 0, TEXT_SKIP_DRAW, NULL);
"""


def boxes(o, tree: Path, dry_run: bool = False) -> str | None:
    """The small boxes that stand over the map: money, coins, berry powder, the lift's floor. FireRed's have the plain frame whatever frame the
    player picked, with the word above and the amount in small digits under it; Emerald's are one line in the player's frame."""
    from .own_menus import _esc
    names = ("money", "coins", "berry_powder", "field_specials")
    files = {n: Path(tree) / f"src/{n}.c" for n in names}
    if not all(f.exists() for f in files.values()) or "UPC_BOX_FONT" in files["money"].read_text():
        return None
    t = {n: f.read_text() for n, f in files.items()}
    font = "FONT_OWN" if "FONT_OWN" in (Path(tree) / "include/text.h").read_text() else "FONT_NORMAL"
    word = lambda name, label, other: f'\n#define UPC_BOX_FONT {font}\nstatic const u8 {name}[] = _("{_esc(o.words(label) or other)}"); // UPC: FireRed\'s box\n'

    def body(n: str, head: str, new: str) -> None:
        """A whole function, as FireRed has it."""
        t[n], k = re.subn(re.escape(head) + r"\n\{\n.*?^\}\n", lambda m: head + "\n{\n" + new + "}\n", t[n], count=1, flags=re.S | re.M)
        if k != 1:
            raise ValueError(f"own boxes: {head} not found")

    def top(n: str, text: str) -> None:
        i = [m.end() for m in re.finditer(r"^#include [^\n]*\n", t[n], re.M)][-1]
        t[n] = t[n][:i] + text + t[n][i:]

    window = lambda var, x, y, base: (f"    struct WindowTemplate template;\n\n    SetWindowTemplateFields(&template, 0, {x}, {y}, 8, 3, 15, {base});\n"
                                      f"    {var} = AddWindow(&template);\n    FillWindowPixelBuffer({var}, PIXEL_FILL(0));\n    PutWindowTilemap({var});\n"
                                      f"    LoadStdWindowGfx({var}, 0x21D, BG_PLTT_ID(13));\n    DrawStdFrameWithCustomTileAndPalette({var}, FALSE, 0x21D, 13);\n")
    amount = ("    u32 width;\n\n    ConvertIntToDecimalStringN(gStringVar1, {}, {}, {});\n    StringExpandPlaceholders(gStringVar4, {});\n"
              "    width = GetStringWidth(FONT_SMALL, gStringVar4, 0);\n    FillWindowPixelRect({}, PIXEL_FILL(1), 0, 12, 64, 12);\n"
              "    AddTextPrinterParameterized({}, FONT_SMALL, gStringVar4, 64 - width, 12, 0, NULL);\n")
    win = "sMoneyBoxWindowId"
    top("money", word("sUpcMoneyWord", "gText_TrainerCardMoney", "MONEY"))
    body("money", "void ChangeAmountInMoneyBox(int amount)", amount.format("amount", "STR_CONV_MODE_LEFT_ALIGN", "MAX_MONEY_DIGITS", "gText_PokedollarVar1", win, win))
    body("money", "void DrawMoneyBox(int amount, u8 x, u8 y)", window(win, "x + 1", "y + 1", 8) + BOX.format(win=win, word="sUpcMoneyWord") + "    ChangeAmountInMoneyBox(amount);\n")
    body("money", "void HideMoneyBox(void)", f"    if ({win} == 0 || {win} == WINDOW_NONE || GetWindowAttribute({win}, WINDOW_BASE_BLOCK) != 8) // none is open\n        return;\n"
         f"    ClearStdWindowAndFrameToTransparent({win}, FALSE);\n    CopyWindowToVram({win}, COPYWIN_GFX);\n    RemoveWindow({win});\n    {win} = WINDOW_NONE;\n")
    win = "sCoinsWindowId"
    top("coins", word("sUpcCoinsWord", "gText_Coins_2", "COINS"))
    body("coins", "void PrintCoinsString(u32 coinAmount)", amount.format("coinAmount", "STR_CONV_MODE_RIGHT_ALIGN", "MAX_COIN_DIGITS", "gText_Coins", win, win))
    body("coins", "void ShowCoinsWindow(u32 coinAmount, u8 x, u8 y)", window(win, "x + 1", "y + 1", 32) + BOX.format(win=win, word="sUpcCoinsWord") + "    PrintCoinsString(coinAmount);\n")
    body("coins", "void HideCoinsWindow(void)", f"    if ({win} == 0 || {win} == WINDOW_NONE || GetWindowAttribute({win}, WINDOW_BASE_BLOCK) != 32) // none is open\n        return;\n"
         f"    ClearWindowTilemap({win});\n    ClearStdWindowAndFrameToTransparent({win}, TRUE);\n    RemoveWindow({win});\n    {win} = WINDOW_NONE;\n")
    win = "sBerryPowderVendorWindowId"
    n = "berry_powder"
    top(n, word("sUpcPowderWord", "gOtherText_Powder", "POWDER"))
    body(n, "static void PrintBerryPowderAmount(u8 windowId, int amount, u8 x, u8 y, u8 speed)",
         "    ConvertIntToDecimalStringN(gStringVar1, amount, STR_CONV_MODE_RIGHT_ALIGN, 5);\n    AddTextPrinterParameterized(windowId, FONT_SMALL, gStringVar1, x, y, speed, NULL);\n")
    body(n, "static void DrawPlayerPowderAmount(u8 windowId, u16 baseTileOffset, u8 paletteNum, u32 amount)",
         "    DrawStdFrameWithCustomTileAndPalette(windowId, FALSE, baseTileOffset, paletteNum);\n"
         "    AddTextPrinterParameterized(windowId, FONT_SMALL, sUpcPowderWord, 0, 0, TEXT_SKIP_DRAW, NULL);\n    PrintBerryPowderAmount(windowId, amount, 39, 12, 0);\n")
    body(n, "void PrintPlayerBerryPowderAmount(void)", f"    PrintBerryPowderAmount({win}, GetBerryPowder(), 39, 12, 0);\n")
    body(n, "void DisplayBerryPowderVendorMenu(void)", window(win, 1, 1, 32).rsplit("    DrawStd", 1)[0] + f"    DrawPlayerPowderAmount({win}, 0x21D, 13, GetBerryPowder());\n")
    t["field_specials"] = _replace(t["field_specials"], "    LoadUserWindowBorderGfx(sElevatorCurrentFloorWindowId, 0x21D, BG_PLTT_ID(13));",
                                   "    LoadStdWindowGfx(sElevatorCurrentFloorWindowId, 0x21D, BG_PLTT_ID(13));")
    for n in names[:3]:
        for h in ("menu.h", "palette.h", "text_window.h", "string_util.h", "window.h", "strings.h"):
            if f'#include "{h}"' not in t[n]:
                t[n] = t[n].replace('#include "global.h"\n', f'#include "global.h"\n#include "{h}"\n', 1)
    if not dry_run:
        for n in names:
            files[n].write_text(t[n])
    return "the boxes for money, coins, berry powder and the lift's floor: FireRed's"


RECORDS = """
static const u8 sUpcRecords_Results[] = _("@1@");
static const u8 sUpcRecords_Total[] = _("@2@");
static const u8 sUpcRecords_Columns[] = _("@3@");

static void UpcPrintRecord(u32 font, u32 x, u32 y, const u8 *text)
{
    static const u8 sColours[] = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_DARK_GRAY, TEXT_COLOR_LIGHT_GRAY};

    AddTextPrinterParameterized4(0, font, x, y, 0, 0, sColours, TEXT_SKIP_DRAW, text);
}

// UPC: the board beside the Cable Club, which FireRed shows on the same screen as the Trainer Tower's times
static void UpcPrintLinkBattleRecords(void)
{
    static const u8 sStats[] = {GAME_STAT_LINK_BATTLE_WINS, GAME_STAT_LINK_BATTLE_LOSSES, GAME_STAT_LINK_BATTLE_DRAWS};
    u8 *const texts[] = {gStringVar1, gStringVar2, gStringVar3};
    u32 i, j;

    FillWindowPixelBuffer(0, PIXEL_FILL(0));
    StringExpandPlaceholders(gStringVar4, sUpcRecords_Results);
    UpcPrintRecord(@FONT@, GetStringCenterAlignXOffset(@FONT@, gStringVar4, 208), 4, gStringVar4);
    for (i = 0; i < ARRAY_COUNT(sStats); i++)
    {
        ConvertIntToDecimalStringN(texts[i], min(GetGameStat(sStats[i]), 9999), STR_CONV_MODE_LEFT_ALIGN, 4);
        for (j = StringLength(texts[i]); j < 4; j++)
            texts[i][j] = CHAR_SPACE;
        texts[i][4] = EOS;
    }
    StringExpandPlaceholders(gStringVar4, sUpcRecords_Total);
    UpcPrintRecord(@FONT@, 12, 24, gStringVar4);
    UpcPrintRecord(@FONT@, 84, 48, sUpcRecords_Columns);
    for (i = 0; i < LINK_B_RECORDS_COUNT; i++)
    {
#if FREE_LINK_BATTLE_RECORDS == FALSE
        struct LinkBattleRecord *record = &gSaveBlock1Ptr->linkBattleRecords.entries[i];
#else   // the save has no room for the opponents' names here: their rows stay empty
        static const struct LinkBattleRecord sNobody = {0};
        const struct LinkBattleRecord *record = &sNobody;
#endif
        u16 counts[] = {record->wins, record->losses, record->draws};
        bool32 empty = (record->wins == 0 && record->losses == 0 && record->draws == 0);
        u32 y = 61 + 14 * i;

        if (empty)
        {
            StringCopy(gStringVar1, sText_DashesNoPlayer);
        }
        else
        {
            StringFillWithTerminator(gStringVar1, PLAYER_NAME_LENGTH + 1);
            StringCopyN(gStringVar1, record->name, PLAYER_NAME_LENGTH);
#if FREE_LINK_BATTLE_RECORDS == FALSE
            ConvertInternationalString(gStringVar1, gSaveBlock1Ptr->linkBattleRecords.languages[i]);
#endif
        }
        UpcPrintRecord(@FONT@, 0, y, gStringVar1);
        for (j = 0; j < ARRAY_COUNT(counts); j++)
        {
            ConvertIntToDecimalStringN(gStringVar1, counts[j], STR_CONV_MODE_RIGHT_ALIGN, 4);
            UpcPrintRecord(@FONT@, 84 + 48 * j, y, empty ? sText_DashesNoScore : gStringVar1);
        }
    }
    PutWindowTilemap(0);
    CopyWindowToVram(0, COPYWIN_FULL);
}

"""


def records(o, tree: Path, dry_run: bool = False) -> str | None:
    """The link battle results: the expansion's FireRed scripts open the screen for them, which then prints nothing."""
    from .own_menus import _esc
    f = Path(tree) / "src/battle_records.c"
    if not f.exists() or "UpcPrintLinkBattleRecords" in (t := f.read_text()):
        return None
    c = RECORDS.replace("@FONT@", "FONT_OWN" if "FONT_OWN" in (Path(tree) / "include/text.h").read_text() else "FONT_NORMAL")
    for i, (name, other) in enumerate((("PlayersBattleResults", "{PLAYER}'s BATTLE RESULTS"), ("TotalRecord", "TOTAL RECORD W:{STR_VAR_1} L:{STR_VAR_2} D:{STR_VAR_3}"),
                                       ("ColumnHeaders", "WIN{CLEAR_TO 48}LOSE{CLEAR_TO 96}DRAW")), 1):
        c = c.replace(f"@{i}@", _esc(o.words(f"gString_BattleRecords_{name}") or other))
    at = "static void CB2_ShowTrainerHillRecords(void)\n{"
    t = _replace(t, at, c.lstrip("\n") + at)
    t = _replace(t, "        else\n            PrintOnTrainerHillRecordsWindow();", "        else\n            UpcPrintLinkBattleRecords();")
    t = _replace(t, "        .width = 26,\n        .height = 18,", "        .width = 27,\n        .height = 18,")
    if '#include "constants/characters.h"' not in t:
        t = t.replace('#include "constants/songs.h"\n', '#include "constants/characters.h"\n#include "constants/songs.h"\n', 1)
    if not dry_run:
        f.write_text(t)
    return "the board of link battle results: FireRed's"
