"""FireRed's Teachy TV, which the old man of Viridian City gives away: the expansion has the item and no programme.

pret/pokefirered's src/teachy_tv.c fitted to the expansion, with this hack's pictures and words. The Poke Dude talks and walks as he does; the
battle (or the look into the bag) in the middle of a lesson is left out, because it runs on a battle controller of its own the expansion has
not got: the lesson goes on with what he says after it."""
from __future__ import annotations

import json
import re
from pathlib import Path

HEAD = r"""// FireRed's Teachy TV (from pret/pokefirered), with this hack's own pictures and words. Made by upc.own_teachy_tv.
#include "global.h"
#include "bg.h"
#include "decompress.h"
#include "event_object_movement.h"
#include "field_effect.h"
#include "fieldmap.h"
#include "global.fieldmap.h"
#include "gpu_regs.h"
#include "item.h"
#include "item_menu.h"
#include "list_menu.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "overworld.h"
#include "palette.h"
#include "random.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "window.h"
#include "constants/event_objects.h"
#include "constants/field_effects.h"
#include "constants/items.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "upc_own_teachy_tv.h"
#include "data/upc_own_teachy_tv_text.h"

@FONT@#define CB2_BagMenuFromStartMenu CB2_ReturnToBagMenuPocket
#undef NUM_TILES_IN_PRIMARY
#undef NUM_METATILES_IN_PRIMARY
#undef NUM_PALS_IN_PRIMARY
#define NUM_TILES_IN_PRIMARY 640
#define NUM_METATILES_IN_PRIMARY 640
#define NUM_PALS_IN_PRIMARY 7

extern const struct MapLayout @LAYOUT@;
static const u32 gTeachyTv_Gfx[] = INCBIN_U32("graphics/teachy_tv/tiles.4bpp.lz");
static const u32 gTeachyTvScreen_Tilemap[] = INCBIN_U32("graphics/teachy_tv/screen.bin.lz");
static const u32 gTeachyTvTitle_Tilemap[] = INCBIN_U32("graphics/teachy_tv/title.bin.lz");
static const u32 gTeachyTv_Pal[] = INCBIN_U32("graphics/teachy_tv/tiles.gbapal.lz");

static bool32 RunTextPrinters_CheckActive(u32 windowId)
{
    RunTextPrinters();
    return IsTextPrinterActiveOnWindow(windowId);
}

static void ResetAllBgsCoordinatesAndBgCntRegs(void)
{
    u32 i;

    SetGpuReg(REG_OFFSET_DISPCNT, 0);
    for (i = 0; i < 4; i++)
    {
        SetGpuReg(REG_OFFSET_BG0CNT + 2 * i, 0);
        ChangeBgX(i, 0, BG_COORD_SET);
        ChangeBgY(i, 0, BG_COORD_SET);
    }
}

"""

HEADER = """#ifndef GUARD_UPC_OWN_TEACHY_TV_H
#define GUARD_UPC_OWN_TEACHY_TV_H

#include "main.h"

enum TeachyTvScript
{
    TTVSCR_BATTLE,
    TTVSCR_STATUS,
    TTVSCR_MATCHUPS,
    TTVSCR_CATCHING,
    TTVSCR_TMS,
    TTVSCR_REGISTER
};

void InitTeachyTvController(u8 mode, MainCallback cb);

#endif // GUARD_UPC_OWN_TEACHY_TV_H
"""

USE = """
static void CB2_UpcTeachyTvFromBag(void)
{
    InitTeachyTvController(0, CB2_ReturnToBagMenuPocket);
}

static void Task_UpcTeachyTvFromField(u8 taskId)
{
    if (!gPaletteFade.active)
    {
        CleanupOverworldWindowsAndTilemaps();
        InitTeachyTvController(0, CB2_ReturnToField);
        DestroyTask(taskId);
    }
}

void ItemUseOutOfBattle_TeachyTv(u8 taskId)
{
    if (gTasks[taskId].data[3] == 0)
    {
        gBagMenu->newScreenCallback = CB2_UpcTeachyTvFromBag;
        Task_FadeAndCloseBagMenu(taskId);
    }
    else
    {
        gFieldCallback = FieldCB_ReturnToFieldNoScript;
        FadeScreen(FADE_TO_BLACK, 0);
        gTasks[taskId].func = Task_UpcTeachyTvFromField;
    }
}
"""

PICTURES = {"gTeachyTv_Gfx": "tiles.4bpp.lz", "gTeachyTvScreen_Tilemap": "screen.bin.lz", "gTeachyTvTitle_Tilemap": "title.bin.lz", "gTeachyTv_Pal": "tiles.gbapal.lz"}
# what only the battle and the bag need
GONE = ("TeachyTvSetupBagItemsByOptionChosen", "TeachyTvPrepBattle", "TeachyTvPreBattleAnimAndSetBattleCallback", "TeachyTvRestorePlayerPartyCallback",
        "TeachyTvPostBattleFadeControl", "TeachyTvSetupPostBattleWindowAndObj", "CB2_ReturnToTeachyTV", "SetTeachyTvControllerModeToResume")


def used(tree: Path) -> bool:
    """Whether a script gives one away."""
    gives = re.compile(r"\bITEM_TEACHY_TV\b")
    return any(gives.search(f.read_text(errors="ignore")) for f in [*(Path(tree) / "data/maps").glob("*_Frlg/scripts.inc"), *(Path(tree) / "data/scripts").glob("upc_*.inc")])


def _swap(t: str, old: str, new: str, n: int = 1) -> str:
    if t.count(old) != n:
        raise ValueError(f"Teachy TV: {old[:50]!r} found {t.count(old)} times")
    return t.replace(old, new)


def convert(src: str, layout: str, font: bool) -> str:
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    for name in GONE:
        t, n = re.subn(r"^(?:static )?void " + name + r"\([^;{]*\)\n\{\n.*?^\}\n\n?", "", t, count=1, flags=re.M | re.S)
        if n != 1:
            raise ValueError(f"Teachy TV: {name} not found")
        t = re.sub(r"^static void " + name + r"\([^)]*\);\n", "", t, flags=re.M)
    t = re.sub(r"^static const u8 sWhereToReturnToFromBattle\[\] = \n\{.*?^\};\n\n", "", t, count=1, flags=re.M | re.S)
    t, n = re.subn(r"(^static void TTVcmd_TaskBattleOrFadeByOptionChosen\(u8 taskId\)\n\{\n).*?^\}\n", r"\1    ++gTasks[taskId].data[3];    // upc: the lesson in the middle needs a battle of its own\n}\n", t, count=1, flags=re.M | re.S)
    t, k = re.subn(r"        if \(sStaticResources\.mode == 2\)\n        \{\n.*?^        \}\n        else\n        \{\n(.*?)^        \}\n", lambda m: re.sub(r"^    ", "", m[1], flags=re.M), t, count=1, flags=re.M | re.S)
    if n != 1 or k != 1:
        raise ValueError("Teachy TV: the lessons are not as expected")
    t = t.replace("        .label = ", "        .name = ").replace("        .index = ", "        .id = ").replace("        .id = -2", "        .id = LIST_CANCEL")
    t = t.replace("LZDecompressWram(", "DecompressDataWithHeaderWram(").replace("GetTextSpeedSetting()", "GetPlayerTextSpeedDelay()").replace("&Route1_Layout", "&" + layout)
    t = _swap(t, "    LoadCompressedPalette(gTeachyTv_Pal, BG_PLTT_ID(0), 4 * PLTT_SIZE_4BPP);\n",
              "    {\n        u16 *palettes = Alloc(4 * PLTT_SIZE_4BPP);\n\n        DecompressDataWithHeaderWram(gTeachyTv_Pal, palettes);\n"
              "        LoadPalette(palettes, BG_PLTT_ID(0), 4 * PLTT_SIZE_4BPP);\n        Free(palettes);\n    }\n")
    t = re.sub(r"^        SetHelpContextDontCheckBattle\(\w+\);\n", "", t, flags=re.M)
    t = t.replace("MUS_TEACHY_TV_MENU", "MUS_RG_TEACHY_TV_MENU").replace("MUS_FOLLOW_ME", "MUS_RG_FOLLOW_ME")
    t = _swap(t, "    gTextFlags.autoScroll = 0;\n", "    gTextFlags.autoScroll = 0;\n    DeactivateAllTextPrinters();\n")
    # the lessons about machines and about registering an item: the port keeps machines in the bag from the start
    t = t.replace("if (!CheckBagHasItem(ITEM_TM_CASE, 1))", "if (FALSE)")
    t = re.sub(r"\(const void \*\)(layout->\w+->metatiles) \+ (\w+\[i\]) \* 16", r"\1 + \2 * 8", t)
    t = re.sub(r"\(const void \*\)(layout->\w+->metatiles) \+ \((\w+\[i\] - NUM_METATILES_IN_PRIMARY)\) \* 16", r"\1 + (\2) * 8", t)
    if "(const void *)layout" in t:
        raise ValueError("Teachy TV: the map's blocks are not as expected")
    return HEAD.replace("@FONT@", "#undef FONT_NORMAL\n#define FONT_NORMAL FONT_OWN\n" if font else "").replace("@LAYOUT@", layout) + t.lstrip("\n")


def install(o, tree: Path, dry_run: bool = False) -> str | None:
    from .own_menus import FOLDER, _esc
    tree = Path(tree)
    iu, ih, items, lay, mp = (tree / x for x in ("src/item_use.c", "include/item_use.h", "src/data/items.h", "data/layouts/layouts.json", "data/maps/Route1_Frlg/map.json"))
    if not all(f.exists() for f in (iu, ih, items, lay, mp)) or (tree / "src/upc_own_teachy_tv.c").exists() or not used(tree):
        return None
    want = json.loads(mp.read_text())["layout"]
    layout = next((x for x in json.loads(lay.read_text())["layouts"] if x.get("id") == want), None)
    if not layout or layout["width"] < 24 or layout["height"] < 15:
        return None
    name = layout["name"]
    src = o.source("src/teachy_tv.c")
    fr = {m[1]: "".join(re.findall(r'"((?:[^"\\]|\\.)*)"', m[2])) for m in re.finditer(r'const u8 (gTeachyTv\w+)\[\] = _\(((?:\s*"(?:[^"\\]|\\.)*")+)\)', o.source("src/data/text/teachy_tv.h"))}
    c = convert(src, name, "FONT_OWN" in (tree / "include/text.h").read_text())
    said = {}
    for k in sorted(set(re.findall(r"\bgTeachyTv(?:String|Text)_\w+", c))):
        w = o.words(k)
        said[k] = w if w and not re.search("[\u3040-\u30ff]", w) else fr[k]
    for k, f in PICTURES.items():
        c = _swap(c, f'"graphics/teachy_tv/{f}"', f'"{FOLDER}/teachy_tv/{k}.bin"')
    u, h, it = iu.read_text(), ih.read_text(), items.read_text()
    m = re.search(r"^    \[ITEM_TEACHY_TV\] =\n    \{\n.*?^    \},\n", it, re.M | re.S)
    if not m or ".fieldUseFunc" not in m[0]:
        raise ValueError("Teachy TV: the item is not as expected")
    if not dry_run:
        at = tree / FOLDER / "teachy_tv"
        at.mkdir(parents=True, exist_ok=True)
        for k, f in PICTURES.items():
            (at / f"{k}.bin").write_bytes(o.picture(k, f"graphics/teachy_tv/{f}"))
        (tree / "src/upc_own_teachy_tv.c").write_text(c)
        (tree / "include/upc_own_teachy_tv.h").write_text(HEADER)
        (tree / "src/data/upc_own_teachy_tv_text.h").write_text("// The hack's own words for the Teachy TV (made by upc.own_teachy_tv)\n" + "".join(
            f'static const u8 sOwn_{k}[] = _("{_esc(v)}");\n#define {k} sOwn_{k}\n' for k, v in said.items()))
        iu.write_text(u.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_own_teachy_tv.h"\n', 1).rstrip("\n") + "\n" + USE)
        j = h.rindex("#endif")
        ih.write_text(h[:j] + "void ItemUseOutOfBattle_TeachyTv(u8 taskId);\n" + h[j:])
        items.write_text(it.replace(m[0], re.sub(r"\.fieldUseFunc = \w+", ".fieldUseFunc = ItemUseOutOfBattle_TeachyTv", m[0]), 1))
    return f"Teachy TV: FireRed's programme with this game's words ({len(said)} texts; the battles in it are not shown)"
