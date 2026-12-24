"""FireRed's bag look on the expansion's bag.

The expansion's bag is Emerald's: a narrow description box at the bottom left, white text, its own background. A FireRed
hack's item descriptions are line-broken for FireRed's full-width description bar, so they are cut off, and the screen
does not look like the game. This step keeps the expansion's bag code (pockets, shops, PC, party and battle callers all
stay as they are) and moves it onto FireRed's layout:

- background tiles, map and palettes come from the hack's ROM (the hack's own bag art, FireRed's when it kept it);
- the item list, description and pocket name windows take FireRed's places and the standard menu palette;
- the bag sprite, item icon and arrows move to FireRed's positions, and the list shows 6 rows as in FireRed;
- Emerald's pocket dots, drawn into the background map, are switched off (they would draw over FireRed's art).
"""
from __future__ import annotations

import re
from pathlib import Path

from .export_tilesets import lz77_decompress

# pokefirered symbols (revision 0) of the bag background; a hack that moved them is followed through the code that
# loads them (the literal pool word in the base ROM, read at the same offset in the hack)
SYMBOLS = ("gBagBg_Gfx", "gBagBg_Tilemap", "gBagBgPalette", "gBagBgPalette_FemaleOverride", "gBagMale_Gfx", "gBagFemale_Gfx", "gBag_Pal")


def _symbols(map_text: str) -> dict[str, int]:
    out = {}
    for n in SYMBOLS:
        m = re.search(r"^\s+0x0*([0-9a-f]{8})\s+" + n + r"\s*$", map_text, re.M)
        if m:
            out[n] = int(m[1], 16)
    return out


def _follow(hack: bytes, base: bytes, addr: int) -> int | None:
    """The hack's ROM offset of the data the base ROM keeps at `addr`: the first code literal in the base that points at
    it, read at the same place in the hack."""
    word = addr.to_bytes(4, "little")
    i = base.find(word)
    while i != -1 and i % 4:
        i = base.find(word, i + 1)
    if i == -1:
        return addr - 0x08000000
    p = int.from_bytes(hack[i:i + 4], "little")
    return p - 0x08000000 if 0x08000000 <= p < 0x0A000000 else None


# FireRed's bag text palette (bag.c sBagWindowPalF) is static, so it has no symbol: it is found in the base ROM by its
# vanilla bytes and followed into the hack like the others
BAG_WINDOW_PAL = bytes.fromhex("ff7fff7f8c315a673c04ff3a6406d24b4665147b0000000000007f4aff7f7729")


def extract(hack: bytes, base: bytes, map_text: str) -> dict[str, bytes] | None:
    syms = _symbols(map_text)
    if len(syms) != len(SYMBOLS):
        return None
    out = {}
    for n, a in syms.items():
        off = _follow(hack, base, a)
        if off is None or off >= len(hack) or hack[off] != 0x10:
            return None
        out[n] = lz77_decompress(hack, off)
    i = base.find(BAG_WINDOW_PAL)
    off = _follow(hack, base, 0x08000000 + i) if i >= 0 else None
    out["bag_window_pal"] = hack[off:off + 32] if off is not None and off + 32 <= len(hack) else BAG_WINDOW_PAL
    return out


EDITS_MENU = [
    # graphics: FireRed's background, uncompressed
    ("DecompressAndCopyTileDataToVram(2, gBagScreen_Gfx, 0, 0, 0);",
     "LoadBgTiles(2, sUpcBagBgGfx, sizeof(sUpcBagBgGfx), 0);"),
    ("DecompressDataWithHeaderWram(gBagScreen_GfxTileMap, gBagMenu->tilemapBuffer);",
     "memcpy(gBagMenu->tilemapBuffer, sUpcBagBgTilemap, sizeof(sUpcBagBgTilemap));"),
    ("""        if (!IsWallysBag() && gSaveBlock2Ptr->playerGender != MALE)
            LoadPalette(gBagScreenFemale_Pal, BG_PLTT_ID(0), 2 * PLTT_SIZE_4BPP);
        else
            LoadPalette(gBagScreenMale_Pal, BG_PLTT_ID(0), 2 * PLTT_SIZE_4BPP);""",
     """        LoadPalette(sUpcBagBgPal, BG_PLTT_ID(0), sizeof(sUpcBagBgPal));
        if (!IsWallysBag() && gSaveBlock2Ptr->playerGender != MALE)
            LoadPalette(sUpcBagBgPalFemale, BG_PLTT_ID(0), PLTT_SIZE_4BPP);"""),
    # the bag sprite: the hack's own frames, in the expansion's per-pocket order
    ("            LoadCompressedSpriteSheet(&gBagMaleSpriteSheet);", "            LoadSpriteSheet(&sUpcBagSheetMale);"),
    ("            LoadCompressedSpriteSheet(&gBagFemaleSpriteSheet);", "            LoadSpriteSheet(&sUpcBagSheetFemale);"),
    ("        LoadSpritePalette(&gBagPaletteTable);", "        LoadSpritePalette(&sUpcBagSpritePal);"),
    # the dialogue text palette for the bag windows, in a slot FireRed's background does not use
    ("    LoadPalette(&gStandardMenuPalette, BG_PLTT_ID(15), PLTT_SIZE_4BPP);",
     "    LoadPalette(&gStandardMenuPalette, BG_PLTT_ID(15), PLTT_SIZE_4BPP);\n"
     "    LoadPalette(sUpcBagWindowPal, BG_PLTT_ID(11), sizeof(sUpcBagWindowPal));"),
    # pocket switch: Emerald fills the list area of the background with its own tile; FireRed's map is restored
    ("    FillBgTilemapBufferRect_Palette0(2, 11, 14, 2, 15, 16);",
     "    memcpy(gBagMenu->tilemapBuffer, sUpcBagBgTilemap, sizeof(sUpcBagBgTilemap)); // upc: FireRed's background"),
    # Emerald wipes the list rows with its blank list tile while switching pockets; in FireRed's art that tile is
    # the striped background, so the wipe is skipped (the list window is redrawn anyway)
    ("static void DrawItemListBgRow(u8 y)\n{",
     "static void DrawItemListBgRow(u8 y)\n{\n    return; // upc: FireRed's background"),
    # the item list: FireRed's dark gray text, normal font (its list is wide enough)
    ("""    .cursorPal = 1,
    .fillValue = 0,
    .cursorShadowPal = 3,""", """    .cursorPal = 2,
    .fillValue = 0,
    .cursorShadowPal = 3,"""),
    # FireRed's wording: CANCEL in the list, CLOSE BAG as its description
    ("        StringCopy(sListBuffer2->name[i], gText_CloseBag);", "        StringCopy(sListBuffer2->name[i], gText_Cancel);"),
    ("""        StringCopy(gStringVar1, gBagMenu_ReturnToStrings[gBagPosition.location]);
        StringExpandPlaceholders(gStringVar4, gText_ReturnToVar1);
        str = gStringVar4;""", """        str = gText_CloseBag;"""),
    # FireRed shows 6 items
    ("#define MAX_ITEMS_SHOWN 8", "#define MAX_ITEMS_SHOWN 6"),
    # arrows at FireRed's places
    ("""            SCROLL_ARROW_UP,
            172,
            12,
            148,""", """            SCROLL_ARROW_UP,
            160,
            8,
            104,"""),
    (""".firstX = 28,
    .firstY = 16,
    .secondArrowType = SCROLL_ARROW_RIGHT,
    .secondX = 100,
    .secondY = 16,""", """.firstX = 8,
    .firstY = 72,
    .secondArrowType = SCROLL_ARROW_RIGHT,
    .secondX = 72,
    .secondY = 72,"""),
    # Emerald's pocket dots are tiles in the background map
    ("static void DrawPocketIndicatorSquare(u8 x, bool8 isCurrentPocket)\n{",
     "static void DrawPocketIndicatorSquare(u8 x, bool8 isCurrentPocket)\n{\n    return; // upc: FireRed's background has no pocket dots"),
    # FireRed's text colours: dark gray on the light windows, white pocket name
    ("[COLORID_NORMAL]      = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_WHITE,      TEXT_COLOR_LIGHT_GRAY},",
     "[COLORID_NORMAL]      = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_DARK_GRAY,  TEXT_COLOR_LIGHT_GRAY},"),
    ("[COLORID_POCKET_NAME] = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_WHITE,      TEXT_COLOR_RED},",
     "[COLORID_POCKET_NAME] = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_WHITE,      TEXT_COLOR_DARK_GRAY},"),
]

# FireRed's windows (pokefirered bag.c), on free tiles of BG0 (the expansion's own windows end below 0x260) and the
# hack's bag text palette (FireRed's sBagWindowPalF) loaded into the free slot 11
WINDOWS = {
    "WIN_ITEM_LIST": (11, 1, 18, 12, 11, 0x260),
    "WIN_DESCRIPTION": (5, 14, 25, 6, 11, 0x338),
    "WIN_POCKET_NAME": (1, 1, 8, 2, 11, 0x3CE),   # 8 wide: the pocket name is copied in as an 8-tile strip
    "WIN_TMHM_INFO_ICONS": (5, 14, 5, 6, 12, 0x16B),      # a TM's type and power in place of the description, beside its picture
    "WIN_TMHM_INFO": (10, 14, 4, 6, 12, 0x189),
}

EDITS_ICONS = [
    ("CreateSprite(&sBagSpriteTemplate, 68, 66, 0);", "CreateSprite(&sBagSpriteTemplate, 40, 68, 0);"),
    ("""            gSprites[iconSpriteId].x2 = 24;
            gSprites[iconSpriteId].y2 = 88;""", """            gSprites[iconSpriteId].x2 = 24;
            gSprites[iconSpriteId].y2 = 140;"""),
]


# FireRed's sheet: 64x64 frames closed, Poke Balls open, Items open, Key Items open. The expansion's sprite shows one
# frame per pocket: closed, Items, Key Items, Poke Balls, TMs, Berries (sBagSpriteAnimTable). TMs and Berries (FireRed
# keeps them in the TM Case and Berry Pouch) show the Items frame.
FRAME = 64 * 64 // 2
EXPANSION_FRAMES = (0, 2, 3, 1, 2, 2)


def expansion_bag_sheet(fr: bytes) -> bytes:
    frames = [fr[i * FRAME:(i + 1) * FRAME].ljust(FRAME, b"\0") for i in range(4)]
    return b"".join(frames[i] for i in EXPANSION_FRAMES)


def _window(t: str, name: str, vals) -> tuple[str, bool]:
    x, y, w, h, pal, block = vals
    pat = re.compile(r"(\[" + name + r"\]\s*=\s*\{)(.*?)(\n\s*\},)", re.S)
    m = pat.search(t)
    if not m:
        return t, False
    body = m.group(2)
    for field, v in (("tilemapLeft", x), ("tilemapTop", y), ("width", w), ("height", h), ("paletteNum", pal),
                     ("baseBlock", f"0x{block:X}")):
        body = re.sub(r"(\." + field + r"\s*=\s*)[^,]+", lambda mm: mm.group(1) + str(v), body)
    return t[:m.start(2)] + body + t[m.end(2):], True


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    rep: dict = {"applied": [], "failed": []}
    menu, icons = tree / "src/item_menu.c", tree / "src/item_menu_icons.c"
    if not menu.exists() or not icons.exists():
        rep["skipped"] = "no expansion bag in the tree"
        return rep
    data = extract(hack, base, map_text)
    if data is None:
        rep["skipped"] = "FireRed's bag background was not found in the ROM"
        return rep
    t = menu.read_text()
    if "sUpcBagBgGfx" in t:
        rep["skipped"] = "already applied"
        return rep
    for old, new in EDITS_MENU:
        if old in t:
            t = t.replace(old, new, 1)
            rep["applied"].append(new.split("(")[0].strip()[:40])
        else:
            rep["failed"].append(old.split("\n")[0][:60])
    n = len(re.findall(r"BagMenu_Print\(WIN_DESCRIPTION,(.*?)COLORID_NORMAL\)", t))
    t = re.sub(r"(BagMenu_Print\(WIN_DESCRIPTION,.*?)COLORID_NORMAL\)", r"\1COLORID_POCKET_NAME)", t)
    if n:
        rep["applied"].append(f"{n} description prints in FireRed's white")
    for name, vals in WINDOWS.items():
        t, ok = _window(t, name, vals)
        (rep["applied"] if ok else rep["failed"]).append(name)
    decl = ("\n// upc: FireRed's bag background, from the hack's ROM (see upc/bag_skin.py)\n"
            'static const u16 sUpcBagBgGfx[] = INCBIN_U16("graphics/bag/upc/bg.4bpp");\n'
            'static const u16 sUpcBagBgTilemap[] = INCBIN_U16("graphics/bag/upc/bg.bin");\n'
            'static const u16 sUpcBagBgPal[] = INCBIN_U16("graphics/bag/upc/bg.gbapal");\n'
            'static const u16 sUpcBagBgPalFemale[] = INCBIN_U16("graphics/bag/upc/bg_female.gbapal");\n'
            'static const u16 sUpcBagWindowPal[] = INCBIN_U16("graphics/bag/upc/window.gbapal");\n'
            'static const u32 sUpcBagMaleTiles[] = INCBIN_U32("graphics/bag/upc/bag_male.4bpp");\n'
            'static const u32 sUpcBagFemaleTiles[] = INCBIN_U32("graphics/bag/upc/bag_female.4bpp");\n'
            'static const u16 sUpcBagSpritePalData[] = INCBIN_U16("graphics/bag/upc/bag.gbapal");\n'
            "static const struct SpriteSheet sUpcBagSheetMale = {sUpcBagMaleTiles, sizeof(sUpcBagMaleTiles), TAG_BAG_GFX};\n"
            "static const struct SpriteSheet sUpcBagSheetFemale = {sUpcBagFemaleTiles, sizeof(sUpcBagFemaleTiles), TAG_BAG_GFX};\n"
            "static const struct SpritePalette sUpcBagSpritePal = {sUpcBagSpritePalData, TAG_BAG_GFX};\n")
    ti = icons.read_text()
    m = re.search(r"\bTAG_BAG_GFX\s*=\s*(\d+)", ti)
    decl = decl.replace("TAG_BAG_GFX", m[1] if m else "100")   # the tag is private to item_menu_icons.c
    k = t.index("#define MAX_ITEMS_SHOWN")
    t = t[:k] + decl + "\n" + t[k:]
    for old, new in EDITS_ICONS:
        if old in ti:
            ti = ti.replace(old, new, 1)
            rep["applied"].append("icon " + new.split("=")[0].strip()[:30])
        else:
            rep["failed"].append(old.split("\n")[0][:60])
    if not dry_run:
        d = tree / "graphics/bag/upc"
        d.mkdir(parents=True, exist_ok=True)
        (d / "bg.4bpp").write_bytes(data["gBagBg_Gfx"])
        (d / "bg.bin").write_bytes(data["gBagBg_Tilemap"][:0x800])
        (d / "bg.gbapal").write_bytes(data["gBagBgPalette"][:3 * 32])
        (d / "bg_female.gbapal").write_bytes(data["gBagBgPalette_FemaleOverride"][:32])
        for g, f in (("gBagMale_Gfx", "bag_male.4bpp"), ("gBagFemale_Gfx", "bag_female.4bpp")):
            (d / f).write_bytes(expansion_bag_sheet(data[g]))
        (d / "bag.gbapal").write_bytes(data["gBag_Pal"][:32])
        (d / "window.gbapal").write_bytes(data["bag_window_pal"])
        menu.write_text(t)
        icons.write_text(ti)
    return rep
