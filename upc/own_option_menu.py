"""FireRed's option screen, with the hack's words and colours.

The expansion shows Emerald's in FireRed mode: every choice side by side on a violet ground. FireRed has one choice in sight, the title in a box
of its own, what the buttons do along the top, and A leaves like B. Taken from pret/pokefirered's src/option_menu.c; the settings themselves are
the same ones in both.

Radical Red's own has two pages (L and R) without a Cancel line: music on or off, what R does in the field, wild double battles, and how the game was
begun (its difficulty and the like, to read, not to change). `radical_red` adds them."""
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
    from . import own_unbound_options
    from .own_menus import FOLDER
    if said := own_unbound_options.apply(o, tree, dry_run):
        return said
    f = Path(tree) / "src/option_menu.c"
    if not f.exists() or "upc.own_option_menu" in (was := f.read_text()) or "own_unbound_options" in was or "CB2_InitOptionMenu" not in was:
        return None
    if any(n not in o.symbols for n in (*TABLES, "sOptionMenuPalette", "sOptionMenuItemCounts")):
        raise ValueError("own option menu: the original's tables are not in its symbols")
    n = int.from_bytes(o.hack[(a := o.symbols["sOptionMenuItemCounts"][0] - 0x08000000) + 10:a + 12], "little")
    t = convert(o.source("src/option_menu.c"), words(o), n if 1 <= n <= 20 else 10, f"{FOLDER}/option_menu", "FONT_OWN" in (Path(tree) / "include/text.h").read_text())
    said, field = "", None
    if o.hack[RED[0]:RED[0] + 8] == RED[1]:
        font = "FONT_OWN" in t
        t, field = radical_red(o, t, tree)
        t = t.replace("FONT_NORMAL", "FONT_OWN") if font else t
        said = ", both pages of them"
    if not dry_run:
        if field:
            (Path(tree) / "src/field_control_avatar.c").write_text(field)
            pm = Path(tree) / "src/party_menu.c"
            if "CB2_UpcPartyFromField" not in pm.read_text():
                pm.write_text(pm.read_text().rstrip("\n") + "\n" + PARTY)
        at = Path(tree) / FOLDER / "option_menu"
        at.mkdir(parents=True, exist_ok=True)
        (at / "option_menu.gbapal").write_bytes(o.picture("sOptionMenuPalette", "graphics/misc/option_menu.gbapal"))
        f.write_text(t)
    return f"the option screen: FireRed's, with the hack's words{said}"


RED = 0x088388, bytes.fromhex("00480047a9ff0a09")        # CB2_OptionsMenuFromStartMenu there: where it jumps in Radical Red 4.1
RED_NAMES, RED_HINTS = 0x11480F8, (0x10FFECC, 0x10FFEF2)       # the fourteen lines; what the buttons do on either page
RED_VALUES = {"Speed": (2, 3), "OnOff": (5, 2), "Style": (7, 2), "Buttons": (9, 3), "R": (12, 3), "OffOn": (15, 2), "Difficulty": (17, 4), "Species": (21, 3), "Random": (24, 2)}

RED_C = """
// UPC: Radical Red's second page, and the lines of its own on the first
static void UpcReadPages(void)
{
    u16 *own = sOptionMenuPtr->own;

    sOptionMenuPtr->page = 0;
    if (!FlagGet(@FREE_STYLE@))         // Set is the rule but in the easy game
        sOptionMenuPtr->option[MENUITEM_BATTLESTYLE] = OPTIONS_BATTLE_STYLE_SET;
    sOptionMenuPtr->option[MENUITEM_SOUND] = gDisableMusic;
    sOptionMenuPtr->option[MENUITEM_CANCEL] = VarGet(@R_VAR@) < 3 ? VarGet(@R_VAR@) : 0;
    own[0] = FlagGet(@DOUBLES@);
    own[1] = FlagGet(@FREE_STYLE@) ? 0 : FlagGet(@RESTRICTED@) ? 2 : FlagGet(@HARDCORE@) ? 3 : 1;
    own[2] = FlagGet(@SCALED@) ? 2 : FlagGet(@SPECIES@) ? 0 : 1;
    own[3] = !FlagGet(@ABILITIES@);
    own[4] = !FlagGet(@MOVES@);
    own[5] = !FlagGet(@GRIND@);
    own[6] = !FlagGet(@PLUS@);
}

static void UpcSavePages(void)
{
    gDisableMusic = sOptionMenuPtr->option[MENUITEM_SOUND];
    VarSet(@R_VAR@, sOptionMenuPtr->option[MENUITEM_CANCEL]);
    if (sOptionMenuPtr->own[0])
        FlagSet(@DOUBLES@);
    else
        FlagClear(@DOUBLES@);
}

static const u8 *UpcValue(u32 selection)
{
    static const u8 *const *const sFirst[MENUITEM_COUNT] = {sTextSpeedOptions, sBattleSceneOptions, sBattleStyleOptions, sUpcOnOff, sButtonTypeOptions, NULL, sUpcR};
    static const u8 *const *const sSecond[MENUITEM_COUNT] = {sUpcOffOn, sUpcDifficulty, sUpcSpecies, sUpcRandom, sUpcRandom, sUpcOnOff, sUpcOnOff};

    return sOptionMenuPtr->page ? sSecond[selection][sOptionMenuPtr->own[selection]] : sFirst[selection][sOptionMenuPtr->option[selection]];
}

static u8 UpcSwitch(s32 by)
{
    u32 at = sOptionMenuPtr->cursorPos, count = sOptionMenuPtr->page ? 2 : sOptionMenuItemCounts[at];
    u16 *value = sOptionMenuPtr->page ? &sOptionMenuPtr->own[at] : &sOptionMenuPtr->option[at];

    if (sOptionMenuPtr->page ? at != 0 : at == MENUITEM_BATTLESTYLE && !FlagGet(@FREE_STYLE@))
    {
        PlaySE(SE_FAILURE);
        return 0;
    }
    *value = (*value + count + by) % count;
    return !sOptionMenuPtr->page && at == MENUITEM_FRAMETYPE ? 2 : 4;
}

static u8 UpcTurnPage(u32 page)
{
    u32 i;

    if (sOptionMenuPtr->page == page)
        return 0;
    PlaySE(SE_SELECT);
    sOptionMenuPtr->page = page;
    sOptionMenuPtr->cursorPos = 0;
    LoadOptionMenuItemNames();
    for (i = 0; i < MENUITEM_COUNT; i++)
        BufferOptionMenuString(i);
    OptionMenu_PickSwitchCancel();
    return 3;
}

"""
PARTY = """
// UPC: opened with R in the field
void CB2_UpcPartyFromField(void)
{
    InitPartyMenu(PARTY_MENU_TYPE_FIELD, PARTY_LAYOUT_SINGLE, PARTY_ACTION_CHOOSE_MON, FALSE, PARTY_MSG_CHOOSE_MON, Task_HandleChooseMonInput, CB2_ReturnToField);
}
"""
RED_FIELD = """// UPC: the option menu says what R does
void CB2_UpcPartyFromField(void);
static EWRAM_DATA MainCallback sUpcROpens = NULL;

static void CB2_UpcRBag(void)
{
    GoToBagMenu(ITEMMENULOCATION_FIELD, POCKETS_COUNT, CB2_ReturnToField);
}

static void Task_UpcROpens(u8 taskId)
{
    if (!gPaletteFade.active)
    {
        CleanupOverworldWindowsAndTilemaps();
        SetMainCallback2(sUpcROpens);
        DestroyTask(taskId);
    }
}

static bool32 UpcRButton(void)
{
    switch (VarGet(@R_VAR@))
    {
    case 1:
        if (CalculatePlayerPartyCount() == 0)
            return FALSE;
        sUpcROpens = CB2_UpcPartyFromField;
        break;
    case 2:
        sUpcROpens = CB2_UpcRBag;
        break;
    default:
        return TryStartDexNavSearch();
    }
    LockPlayerFieldControls();
    FreezeObjectEvents();
    gFieldCallback = FieldCB_ReturnToFieldNoScript;
    FadeScreen(FADE_TO_BLACK, 0);
    CreateTask(Task_UpcROpens, 0);
    return TRUE;
}

"""


def _swap(t: str, a: str, b: str) -> str:
    if t.count(a) != 1:
        raise ValueError(f"own option menu: {a.splitlines()[0].strip()} not found once")
    return t.replace(a, b)


def radical_red(o, t: str, tree: Path) -> tuple[str, str | None]:
    """The converted screen with Radical Red's two pages, and what R opens in the field's code."""
    from .export_rules import flag_const
    from .own_menus import _esc, decode
    word = lambda at: decode(o.hack[(p := int.from_bytes(o.hack[at:at + 4], "little") & 0x1FFFFFF):p + 90]) or "?"
    names = [word(RED_NAMES + 4 * i) for i in range(14)]
    values = {k: [word(RED_NAMES - 0x78 + 4 * (i + n)) for n in range(c)] for k, (i, c) in RED_VALUES.items()}
    hints = [decode(o.hack[a:a + 90]) for a in RED_HINTS]
    if "?" in names or not all(hints):
        raise ValueError("Radical Red's option lines are not where they were")
    ids = {"FREE_STYLE": 0x1033, "RESTRICTED": 0x103C, "HARDCORE": 0x1034, "SCALED": 0x93A, "SPECIES": 0x940, "ABILITIES": 0x942, "MOVES": 0x941, "GRIND": 0x1032, "PLUS": 0x103D, "DOUBLES": 0x910}

    def fill(s: str) -> str:
        for k, v in ids.items():
            s = s.replace(f"@{k}@", flag_const(tree, v))
        return s.replace("@R_VAR@", "0x509A")
    row = lambda name, vs: f"static const u8 *const {name}[] = {{{', '.join(f'COMPOUND_STRING({chr(34)}{_esc(v)}{chr(34)})' for v in vs)}}};\n"
    tables = "".join(row(f"sUpc{k}", values[k]) for k in ("OnOff", "R", "OffOn", "Difficulty", "Species", "Random")) + row("sUpcNames", names) + row("sUpcHints", hints)
    t = _swap(t, "    /*0x12*/ u8 loadPaletteState;\n", "    /*0x12*/ u8 loadPaletteState;\n    u8 page;\n    u16 own[MENUITEM_COUNT];\n")
    t = re.sub(r"(sOptionMenuItemCounts\[MENUITEM_COUNT\] = \{[\d, ]+), 0\}", r"\1, 3}", t, count=1)
    at = t.index("// Functions\n")
    t = t[:at] + tables + "\n" + t[at:]
    at = t.index("static u8 OptionMenu_ProcessInput(void)\n{")
    t = t[:at] + fill(RED_C.lstrip("\n")) + t[at:]
    t = _swap(t, "static void UpdateSettingSelectionDisplay(u16 selection);\n", "static void UpdateSettingSelectionDisplay(u16 selection);\nstatic void UpcReadPages(void);\nstatic void UpcSavePages(void);\n")
    t = _swap(t, "    SetHelpContext(HELPCONTEXT_OPTIONS);\n", "    UpcReadPages();\n    SetHelpContext(HELPCONTEXT_OPTIONS);\n")
    t = _swap(t, "    FREE_AND_SET_NULL(sOptionMenuPtr);\n", "    UpcSavePages();\n    FREE_AND_SET_NULL(sOptionMenuPtr);\n")
    t = _swap(t, "    gSaveBlock2Ptr->optionsSound = sOptionMenuPtr->option[MENUITEM_SOUND];\n", "")
    t, n = re.subn(r"    u16 current;\n    u16 \*curr;\n    if \(JOY_REPEAT\(DPAD_RIGHT\)\)\n    \{.*?\n    \}\n    else if \(JOY_REPEAT\(DPAD_LEFT\)\)\n    \{.*?\n    \}\n    else if",
                   "    if (JOY_REPEAT(DPAD_RIGHT))\n        return UpcSwitch(1);\n    else if (JOY_REPEAT(DPAD_LEFT))\n        return UpcSwitch(-1);\n    else if (JOY_NEW(R_BUTTON))\n        return UpcTurnPage(1);\n"
                   "    else if (JOY_NEW(L_BUTTON))\n        return UpcTurnPage(0);\n    else if", t, count=1, flags=re.S)
    t, m = re.subn(r"    switch \(selection\)\n    \{\n    case MENUITEM_TEXTSPEED:\n.*?    case MENUITEM_FRAMETYPE:\n(.*?)        break;\n    default:\n        break;\n    \}\n",
                   lambda k: "    if (sOptionMenuPtr->page == 0 && selection == MENUITEM_FRAMETYPE)\n    {\n" + k[1] + "    }\n    else\n    {\n        AddTextPrinterParameterized3(1, FONT_NORMAL, x, y, dst, -1, UpcValue(selection));\n    }\n",
                   t.replace("FONT_OWN", "FONT_NORMAL"), count=1, flags=re.S)
    if n != 1 or m != 1:
        raise ValueError("own option menu: the original's source is not as expected")
    t = _swap(t, "sOptionMenuItemsNames[i], 8,", "sUpcNames[sOptionMenuPtr->page * MENUITEM_COUNT + i], 8,")
    t = re.sub(r"^static const u8 \*const sOptionMenuItemsNames\[MENUITEM_COUNT\] =\n\{.*?^\};\n\n", "", t, count=1, flags=re.S | re.M)
    t = re.sub(r"^static const u8 \*const sSoundOptions\[\] =\n\{.*?^\};\n\n", "", t, count=1, flags=re.S | re.M)
    t = t.replace("sOwn_PickSwitchCancel, 0)", "sUpcHints[sOptionMenuPtr->page], 0)").replace("0, sOwn_PickSwitchCancel)", "0, sUpcHints[sOptionMenuPtr->page])")
    t = re.sub(r"^static const u8 sOwn_(?:PickSwitchCancel|SoundMono|SoundStereo|Sound|TextSpeed|BattleScene|BattleStyle|ButtonMode|Frame|OptionMenuCancel)\[\] = .*\n", "", t, flags=re.M)
    t = t.replace('#include "help_system.h"\n', '#include "event_data.h"\n#include "help_system.h"\n', 1).replace('#include "constants/rgb.h"\n', '#include "constants/rgb.h"\n#include "constants/songs.h"\n', 1)
    if "gDisableMusic" not in (Path(tree) / "include/sound.h").read_text():
        t = t.replace("static EWRAM_DATA struct OptionMenu *sOptionMenuPtr", "extern bool8 gDisableMusic;\n\nstatic EWRAM_DATA struct OptionMenu *sOptionMenuPtr", 1)
    f = Path(tree) / "src/field_control_avatar.c"
    c, call = f.read_text(), "    if (input->pressedRButton && TryStartDexNavSearch())"
    head = "int ProcessPlayerFieldInput(struct FieldInput *input)\n{"
    if call in c and head in c:
        i = c.index(head)
        c = (c[:i] + fill(RED_FIELD) + c[i:]).replace(call, "    if (input->pressedRButton && UpcRButton())", 1)
        for inc in ("event_object_movement.h", "field_screen_effect.h", "field_weather.h", "item_menu.h", "item_use.h", "menu.h", "overworld.h", "palette.h", "pokemon.h", "task.h"):
            if f'#include "{inc}"' not in c:
                c = c.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
        return t, c
    return t, None
