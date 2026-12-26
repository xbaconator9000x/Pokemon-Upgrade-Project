"""FireRed's Fame Checker: what people said about the famous, told by the scripts and read with the Key Item. The expansion kept the source as
a comment, so the item could not be used and nothing was remembered. This is pret/pokefirered's, fitted to the expansion, with the pictures,
names, pages and people this hack gave it. Two bits for how a person is shown and six for the pages, a byte each, go into SaveBlock3."""
from __future__ import annotations

import re
import struct
from pathlib import Path

HEAD = r"""// FireRed's Fame Checker (from pret/pokefirered), with this hack's own pictures, names and pages. Made by upc.own_fame_checker.
#include "global.h"
#include "battle_setup.h"
#include "bg.h"
#include "dma3.h"
#include "event_data.h"
#include "event_object_movement.h"
#include "fame_checker.h"
#include "field_effect.h"
#include "gpu_regs.h"
#include "item_menu.h"
#include "list_menu.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "palette.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "trainer_pokemon_sprites.h"
#include "window.h"
#include "constants/event_objects.h"
#include "constants/opponents.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "constants/trainers.h"
#include "data/upc_own_fame_checker_text.h"

#define CB2_BagMenuFromStartMenu CB2_ReturnToBagMenuPocket
@FONT@
static const u16 gFameCheckerBgPals[][16] = INCBIN_U16("graphics/fame_checker/bg.gbapal");
static const u16 gFameCheckerBgTiles[] = INCBIN_U16("graphics/fame_checker/bg.4bpp");
static const u16 gFameCheckerBg3Tilemap[] = INCBIN_U16("graphics/fame_checker/tilemap3.bin");
static const u16 gFameCheckerBg2Tilemap[] = INCBIN_U16("graphics/fame_checker/tilemap2.bin");
static const u16 gObjectEventPal_NpcBlue[] = INCBIN_U16("graphics/object_events/palettes/npc_blue.gbapal");

"""

# the people's pictures: the palette of each comes with its sprite
OBJECT = """static u8 CreateFameCheckerObject(u16 graphicsId, u8 localId, s16 x, s16 y)
{
    u8 spriteId = CreateObjectGraphicsSprite(graphicsId, SpriteCallbackDummy, x, y, 0);

    if (spriteId != MAX_SPRITES)
    {
        const struct ObjectEventGraphicsInfo *info = GetObjectEventGraphicsInfo(graphicsId);

        gSprites[spriteId].centerToCornerVecY = -(info->height >> 1);
        gSprites[spriteId].y += gSprites[spriteId].centerToCornerVecY;
        gSprites[spriteId].data[0] = localId;
        gSprites[spriteId].data[1] = 0;
        gSprites[spriteId].oam.priority = 2;
        StartSpriteAnim(&gSprites[spriteId], ANIM_STD_FACE_SOUTH);
    }
    return spriteId;
}

"""

GONE = """static void DestroyAllFlavorTextIcons(void)
{
    u8 i;
    for (i = 0; i < 6; i++)
    {
        struct Sprite *sprite = &gSprites[sFameCheckerData->spriteIds[i]];
        u32 palette = sprite->oam.paletteNum;
        bool32 person = sprite->data[1] != 0xFF;

        DestroySprite(sprite);
        if (person)
            FieldEffectFreePaletteIfUnused(palette);
    }
}
"""

USE = """
static void CB2_UpcFameCheckerFromBag(void)
{
    UseFameChecker(CB2_ReturnToBagMenuPocket);
}

static void Task_UpcFameCheckerFromField(u8 taskId)
{
    if (!gPaletteFade.active)
    {
        CleanupOverworldWindowsAndTilemaps();
        UseFameChecker(CB2_ReturnToField);
        DestroyTask(taskId);
    }
}

void ItemUseOutOfBattle_FameChecker(u8 taskId)
{
    if (gTasks[taskId].data[3] == 0)
    {
        gBagMenu->newScreenCallback = CB2_UpcFameCheckerFromBag;
        Task_FadeAndCloseBagMenu(taskId);
    }
    else
    {
        gFieldCallback = FieldCB_ReturnToFieldNoScript;
        FadeScreen(FADE_TO_BLACK, 0);
        gTasks[taskId].func = Task_UpcFameCheckerFromField;
    }
}
"""

ROOM = "}; /* max size 1624 bytes */"
FIELD = """#if IS_FRLG
    struct PACKED UpcFameChecker { u8 pickState:2; u8 flavorTextFlags:6; } upcFameChecker[16]; // FireRed's Fame Checker (upc)
#endif
"""


def used(tree: Path) -> bool:
    """Whether any script tells it something. (Unbound has the item and never does.)"""
    said = re.compile(r"\bspecial (?:SetFlavorTextFlagFromSpecialVars|UpdatePickStateFromSpecialVar8005)\b")
    return any(said.search(f.read_text(errors="ignore")) for f in [*(Path(tree) / "data/maps").glob("*_Frlg/scripts.inc"), *(Path(tree) / "data/scripts").glob("upc_*.inc")])


def _fn(t: str, name: str, body: str) -> str:
    m = re.search(r"^(?:static )?\w[\w ]*\b" + name + r"\([^;{]*\)\n\{\n.*?^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"Fame Checker: {name} not found")
    return t[:m.start()] + body + t[m.end():]


def _table(t: str, name: str, kind: str, rows: list[str]) -> str:
    t, n = re.subn(r"^static const u\d+ (?:\*const )?" + name + r"\[\] = \{\n.*?^\};\n", lambda _: f"static const {kind}{name}[] = {{\n    " + ",\n    ".join(rows) + "\n};\n", t, count=1, flags=re.M | re.S)
    if not n:
        raise ValueError(f"Fame Checker: {name} not found")
    return t


def convert(src: str, names: list[str], pics: list[str], people: list[str], font: bool) -> str:
    """pokefirered's src/fame_checker.c for the expansion. `names`: what the list calls each of the sixteen."""
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    t = re.sub(r"^COMMON_DATA (struct ListMenuTemplate|u8) (\w+) = [^;]+;", r"EWRAM_DATA \1 \2 = {0};", t, flags=re.M)
    t = _table(t, "sFameCheckerTrainerPicIdxs", "u16 ", pics)
    t = _table(t, "sFameCheckerArrayNpcGraphicsIds", "u16 ", people)
    t = _table(t, "sNonTrainerNamePointers", "u8 *const ", names)
    t = re.sub(r"^static const u16 sTrainerIdxs\[\] = \{\n.*?^\};\n\n", "", t, count=1, flags=re.M | re.S)
    t = re.sub(r"^static const u8 sFameCheckerTrainerGenders_Unused\[\] = \{\n.*?^\};\n\n", "", t, count=1, flags=re.M | re.S)
    t = re.sub(r"^static const (?:u8 sUnused\[8\]|u16 sUnkPalette\[\]) = .*\n", "", t, flags=re.M)
    t, n = re.subn(r"            if \(sTrainerIdxs\[fameCheckerIdx\] < FC_NONTRAINER_START\)\n.*?^            \}\n            else\n            \{\n.*?^            \}\n",
                   "            sListMenuItems[nitems].name = sNonTrainerNamePointers[fameCheckerIdx];\n            sListMenuItems[nitems].id = nitems;\n", t, count=1, flags=re.M | re.S)
    if not n:
        raise ValueError("Fame Checker: the list of people not found")
    t = _fn(t, "DestroyAllFlavorTextIcons", GONE)
    for a, b in (("].label", "].name"), ("].index", "].id"), ("gSaveBlock1Ptr->fameChecker", "gSaveBlock3Ptr->upcFameChecker"), ("GetTextSpeedSetting()", "GetPlayerTextSpeedDelay()"),
                 ("IsTextPrinterActive(", "IsTextPrinterActiveOnWindow("), ("NELEMS(", "ARRAY_COUNT("), ("LoadStdWindowFrameGfx();", "LoadMessageBoxAndBorderGfx();"),
                 ("    InitObjectEventPalettes(0);\n    gReservedSpritePaletteCount = 7;\n", "    FreeAllSpritePalettes();\n    gReservedSpritePaletteCount = 7;\n"
                  "    LoadPalette(gObjectEventPal_NpcBlue, OBJ_PLTT_ID(2), PLTT_SIZE_4BPP);\n"),
                 ("gSaveBlock3Ptr->upcFameChecker[i].unk_0_E = 0;", "")):
        t = t.replace(a, b)
    # the close-down destroys the six one by one too
    t = re.sub(r"        for \(i = 0; i < 6; i\+\+\)\n        \{\n            DestroySprite\(&gSprites\[sFameCheckerData->spriteIds\[i\]\]\);\n        \}\n", "        DestroyAllFlavorTextIcons();\n", t, count=1)
    t = t.replace("static void Task_DestroyAssetsAndCloseFameChecker(u8 taskId)\n{\n    u8 i;\n\n", "static void Task_DestroyAssetsAndCloseFameChecker(u8 taskId)\n{\n", 1)
    t = t.replace("static bool8 CreateAllFlavorTextIcons(u8 who);\n", "static bool8 CreateAllFlavorTextIcons(u8 who);\nstatic void DestroyAllFlavorTextIcons(void);\n", 1)
    t = t.replace("static bool8 CreateAllFlavorTextIcons(u8 who)\n{", OBJECT + "static bool8 CreateAllFlavorTextIcons(u8 who)\n{", 1)
    return HEAD.replace("@FONT@", "#undef FONT_NORMAL\n#define FONT_NORMAL FONT_OWN      // lines 14 apart, as the screen was drawn for\n" if font else "") + t.lstrip("\n")


def install(o, rom, tree: Path, dry_run: bool = False) -> str | None:
    from . import firered, text
    from .export import TABLES
    from .export_graphics import FRLG_TRAINER_PICS, new_pic_constant
    from .export_maps import T
    from .own_menus import FOLDER, _INCBIN, _esc, decode
    tree = Path(tree)
    fc, gh, ng, iu, ih, items = (tree / x for x in ("src/fame_checker.c", "include/global.h", "src/new_game.c", "src/item_use.c", "include/item_use.h", "src/data/items.h"))
    if not all(f.exists() for f in (fc, gh, ng, iu, ih, items)) or not used(tree) or "upcFameChecker" in gh.read_text():
        return None
    h = o.hack
    row = lambda name, n, k: struct.unpack_from(f"<{n}{k}", h, o.follow(o.symbols[name][0]))
    ids, pic_ids, gfx = row("sTrainerIdxs", 16, "H"), row("sFameCheckerTrainerPicIdxs", 16, "B"), row("sFameCheckerArrayNpcGraphicsIds", 96, "B")
    trainers = {t["id"]: t["name"] for t in firered.read_trainers(rom)}
    said: dict[str, str] = {}
    fr = {m[1]: "".join(re.findall(r'\.string "((?:[^"\\]|\\.)*)"', m[2])).rstrip("$")
          for m in re.finditer(r'^(\w+)::[^\n]*\n((?:\s*\.string "[^\n]*"\n)+)', o.source("data/text/fame_checker.inc"), re.M)}
    fr |= {m[1]: m[2] for m in re.finditer(r'const u8 (gFameChecker\w+)\[\] = _\("((?:[^"\\]|\\.)*)"\)', o.source("src/strings.c"))}
    src = o.source("src/fame_checker.c")
    for name in sorted(set(re.findall(r"\bgFameChecker(?!Bg|_)\w+", src))):
        if name not in fr:
            raise ValueError(f"Fame Checker: no text {name}")
        w = o.words(name)
        said[name] = w if w and w.isprintable() and not re.search("[\u3040-\u30ff]", w) else fr[name]
    others = ["gFameCheckerOakName", "gFameCheckerDaisyName", "gFameCheckerBillName", "gFameCheckerMrFujiName"]
    names = []
    for i, t in enumerate(ids):
        if t >= 0xFE00:
            names.append(f"sOwn_{others[(t - 0xFE00) & 3]}")
        else:
            said[f"Trainer{i}"] = trainers.get(t) or "?"
            names.append(f"sOwn_Trainer{i}")
    have = set(re.findall(r"\bTRAINER_PIC_\w+", (tree / "include/constants/trainers.h").read_text()))
    known = set(re.findall(r"\bOBJ_EVENT_GFX_\w+", (tree / "include/constants/event_objects.h").read_text()))

    def pic(i: int) -> str:
        title = TABLES["trainer_pic"].get(str(i))
        n = f"TRAINER_PIC_{re.sub(r'[^A-Z0-9]+', '_', title.upper()).strip('_')}" if title and i < FRLG_TRAINER_PICS else new_pic_constant(i)
        return n if n in have else "0"
    person = lambda i: next((g for g in (f"OBJ_EVENT_GFX_UPC_{i}", T["gfx"].get(str(i), "")) if g in known), "OBJ_EVENT_GFX_BOY")
    c = convert(src, names, [pic(i) for i in pic_ids], [person(i) for i in gfx], "FONT_OWN" in (tree / "include/text.h").read_text())
    at = tree / FOLDER / "fame_checker"

    def put(m):
        if not (o.root / m.group(3)).is_file():
            raise ValueError(f"{m.group(3)} is not in the pokefirered checkout (build it first)")
        if not dry_run:
            at.mkdir(parents=True, exist_ok=True)
            (at / f"{m.group(2)}.bin").write_bytes(o.picture(m.group(2), m.group(3)))
        return f'{m.group(1)}"{FOLDER}/fame_checker/{m.group(2)}.bin"{m.group(4)}'
    c = _INCBIN.sub(put, c)
    if 'INCBIN_U16("graphics/fame_checker/bg.gbapal")' in c:            # the pattern above does not know tables of rows
        c = c.replace('INCBIN_U16("graphics/fame_checker/bg.gbapal")', f'INCBIN_U16("{FOLDER}/fame_checker/gFameCheckerBgPals.bin")')
        if not dry_run:
            (at / "gFameCheckerBgPals.bin").write_bytes(o.picture("gFameCheckerBgPals", "graphics/fame_checker/bg.gbapal"))
    g, n, u, hh, it = gh.read_text(), ng.read_text(), iu.read_text(), ih.read_text(), items.read_text()
    m = re.search(r"^    \[ITEM_FAME_CHECKER\] =\n    \{\n.*?^    \},\n", it, re.M | re.S)
    start = "void NewGameInitData(void)\n{\n"
    if ROOM not in g or start not in n or not m or ".fieldUseFunc" not in m[0]:
        raise ValueError("Fame Checker: the expansion's source is not as expected")
    # after everything is cleared and before the scripts of the new game
    k = re.search(r"^    ResetGameStats\(\);\n|^    RunScriptImmediately\(", n[n.index(start):], re.M)
    if not k:
        raise ValueError("Fame Checker: no place in the new game")
    i = n.index(start) + k.start()
    if not dry_run:
        gh.write_text(g.replace(ROOM, FIELD + ROOM, 1))
        ng.write_text((n[:i] + "    ResetFameChecker();\n" + n[i:]).replace('#include "global.h"\n', '#include "global.h"\n#include "fame_checker.h"\n', 1))
        iu.write_text(u.replace('#include "global.h"\n', '#include "global.h"\n#include "fame_checker.h"\n', 1).rstrip("\n") + "\n" + USE)
        j = hh.rindex("#endif")
        ih.write_text(hh[:j] + "void ItemUseOutOfBattle_FameChecker(u8 taskId);\n" + hh[j:])
        items.write_text(it.replace(m[0], re.sub(r"\.fieldUseFunc = \w+", ".fieldUseFunc = ItemUseOutOfBattle_FameChecker", m[0]), 1))
        fc.write_text(c)
        (tree / "src/data/upc_own_fame_checker_text.h").write_text(
            "// The hack's own words for the Fame Checker (made by upc.own_fame_checker)\n"
            + "".join(f'static const u8 sOwn_{k}[] = _("{_esc(v).replace("DPAD_ANY", "DPAD_NONE")}");\n' + (f"#define {k} sOwn_{k}\n" if k.startswith("g") else "") for k, v in said.items()))
    return f"Fame Checker: FireRed's, with this game's people and pages ({len(said)} texts)"
