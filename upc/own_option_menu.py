"""FireRed's option screen, with the hack's words and colours.

The expansion shows Emerald's in FireRed mode: every choice side by side on a violet ground. FireRed has one choice in sight, the title in a box
of its own, what the buttons do along the top, and A leaves like B. Taken from pret/pokefirered's src/option_menu.c; the settings themselves are
the same ones in both. The screens Unbound and Radical Red put in its place are in own_hack_options.py."""
from __future__ import annotations

import re
from pathlib import Path

HEAD = """// FireRed's option screen (pret/pokefirered, src/option_menu.c), put over the expansion's by upc.own_option_menu
#include "global.h"
#include "bg.h"
#include "gpu_regs.h"
#include "help_system.h"
#include "international_string_util.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "option_menu.h"
#include "overworld.h"
#include "palette.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "window.h"
#include "gba/m4a_internal.h"
#include "constants/rgb.h"

"""
# FireRed's label -> what it says in the original
WORDS = {"gText_TextSpeed": "TEXT SPEED", "gText_BattleScene": "BATTLE SCENE", "gText_BattleStyle": "BATTLE STYLE", "gText_Sound": "SOUND", "gText_ButtonMode": "BUTTON MODE",
         "gText_Frame": "FRAME", "gText_OptionMenuCancel": "CANCEL", "gText_TextSpeedSlow": "SLOW", "gText_TextSpeedMid": "MID", "gText_TextSpeedFast": "FAST",
         "gText_BattleSceneOn": "ON", "gText_BattleSceneOff": "OFF", "gText_BattleStyleShift": "SHIFT", "gText_BattleStyleSet": "SET", "gText_SoundMono": "MONO",
         "gText_SoundStereo": "STEREO", "gText_ButtonTypeHelp": "HELP", "gText_ButtonTypeLR": "LR", "gText_ButtonTypeLEqualsA": "L=A", "gText_Option": "OPTION",
         "gText_FrameType": "TYPE", "gText_PickSwitchCancel": "{DPAD_UPDOWN}PICK {DPAD_LEFTRIGHT}SWITCH {A_BUTTON}{B_BUTTON}CANCEL"}
# where the tables name them: the hacks change the table as often as the text
TABLES = {"sOptionMenuItemsNames": ("gText_TextSpeed", "gText_BattleScene", "gText_BattleStyle", "gText_Sound", "gText_ButtonMode", "gText_Frame", "gText_OptionMenuCancel"),
          "sTextSpeedOptions": ("gText_TextSpeedSlow", "gText_TextSpeedMid", "gText_TextSpeedFast"), "sBattleSceneOptions": ("gText_BattleSceneOn", "gText_BattleSceneOff"),
          "sBattleStyleOptions": ("gText_BattleStyleShift", "gText_BattleStyleSet"), "sSoundOptions": ("gText_SoundMono", "gText_SoundStereo"),
          "sButtonTypeOptions": ("gText_ButtonTypeHelp", "gText_ButtonTypeLR", "gText_ButtonTypeLEqualsA")}


def words(o) -> dict[str, str]:
    from .own_menus import decode
    said = {}
    for table, names in TABLES.items():
        at = o.symbols[table][0] - 0x08000000
        for i, n in enumerate(names):
            p = int.from_bytes(o.hack[at + 4 * i:at + 4 * i + 4], "little")
            raw = o.hack[p & 0x1FFFFFF:(p & 0x1FFFFFF) + 40] if p >> 24 in (8, 9) else b""
            w = decode(raw) if 0xFF in raw else None
            said[n] = w if w and "\\n" not in w else o.words(n) or WORDS[n]
    for n in ("gText_Option", "gText_FrameType", "gText_PickSwitchCancel"):
        said[n] = o.words(n) or WORDS[n]
    return said


def convert(src: str, said: dict[str, str], frames: int, folder: str, font: bool) -> str:
    from .own_menus import _esc
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    t = t.replace("// can't include the one in menu_helpers.h since Task_OptionMenu needs bool32 for matching\nbool32 IsActiveOverworldLinkBusy(void);\n", "")
    t = t.replace("CB2_InitOptionMenu", "CB2_RunOptionMenu").replace("void CB2_OptionsMenuFromStartMenu(void)", "void CB2_InitOptionMenu(void)")
    for a, b in (('INCBIN_U16("graphics/misc/option_menu.gbapal")', f'INCBIN_U16("{folder}/option_menu.gbapal")'),
                 ("{3, 2, 2, 2, 3, 10, 0}", f"{{3, 2, 2, 2, 3, {frames}, 0}}"),
                 ("GetUserWindowGraphics(sOptionMenuPtr->option[MENUITEM_FRAMETYPE])->palette", "GetWindowFrameTilesPal(sOptionMenuPtr->option[MENUITEM_FRAMETYPE])->pal"),
                 ("GetUserWindowGraphics(", "GetWindowFrameTilesPal("), ("LoadStdWindowGfxOnBg(1, 0x1B3, BG_PLTT_ID(3));", "LoadStdWindowGfx(WIN_TEXT_OPTION, 0x1B3, BG_PLTT_ID(3));"),
                 ("NELEMS(", "ARRAY_COUNT("), ("JOY_REPT(", "JOY_REPEAT("), ("    gFieldCallback = FieldCB_DefaultWarpExit;\n", ""), ("((bool32)IsActiveOverworldLinkBusy()) == TRUE", "MenuHelpers_IsLinkActive() == TRUE"),
                 ("    OptionMenu_InitCallbacks();\n        break;\n    case 1:", "    OptionMenu_InitCallbacks();\n        break;\n    case 1:"),
                 ("{TEXT_DYNAMIC_COLOR_6, TEXT_COLOR_WHITE, TEXT_COLOR_DARK_GRAY}", "{15, 1, 2}"), ("FillWindowPixelRect(1, 1, x,", "FillWindowPixelRect(1, PIXEL_FILL(1), x,")):
        if a not in t:
            raise ValueError(f"own option menu: {a.splitlines()[0].strip()} not found")
        t = t.replace(a, b)
    # the texts are this file's own: the expansion's strings of the same name carry Emerald's colours
    said = {k: said.get(k) or WORDS[k] for k in WORDS}
    texts = "".join(f'static const u8 sOwn_{k[6:]}[] = _("{_esc(v)}");\n' for k, v in said.items())
    t = re.sub(r"\b(" + "|".join(sorted(WORDS, key=len, reverse=True)) + r")\b", lambda m: "sOwn_" + m[1][6:], t)
    t = t.replace("// Data Definitions\n", "// Data Definitions\n" + texts + "\n", 1)
    if font:
        t = t.replace("FONT_NORMAL", "FONT_OWN")
    return HEAD + t.lstrip("\n")


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    from .own_menus import FOLDER
    f = Path(tree) / "src/option_menu.c"
    if not f.exists() or "upc.own_option_menu" in (was := f.read_text()) or "CB2_InitOptionMenu" not in was:
        return None
    if any(n not in o.symbols for n in (*TABLES, "sOptionMenuPalette", "sOptionMenuItemCounts")):
        raise ValueError("own option menu: the original's tables are not in its symbols")
    n = int.from_bytes(o.hack[(a := o.symbols["sOptionMenuItemCounts"][0] - 0x08000000) + 10:a + 12], "little")
    t = convert(o.source("src/option_menu.c"), words(o), n if 1 <= n <= 20 else 10, f"{FOLDER}/option_menu", "FONT_OWN" in (Path(tree) / "include/text.h").read_text())
    if not dry_run:
        at = Path(tree) / FOLDER / "option_menu"
        at.mkdir(parents=True, exist_ok=True)
        (at / "option_menu.gbapal").write_bytes(o.picture("sOptionMenuPalette", "graphics/misc/option_menu.gbapal"))
        f.write_text(t)
    return "the option screen: FireRed's, with the hack's words"
