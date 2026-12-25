"""The DexNav, and the second page some Complete FireRed Upgrade hacks put in the START menu (Radical Red: Dexnav and a PC to carry along).

The DexNav is the expansion's own. It needs flags and variables; the hack's flag shows it, the others are the port's (hack_save_ids gives them storage)."""
from __future__ import annotations

import re
from pathlib import Path

GAME_NAMES = {"SEARCHING": 0x3FF0, "DETECTOR": 0x3FF1, "SPECIES": 0x7E60, "STEPS": 0x7E61}
FLAG_GET, STORAGE = 0x0806E6D1, 0x0808CDE5
OPEN = """
// UPC: from a START menu of the hack's own, with the field already put away
void UpcDexNav_Open(void)
{
    DexNavGuiInit(CB2_ReturnToFieldWithOpenMenu);
}
"""


def enable(tree: Path, flag: str, dry_run: bool = False) -> bool:
    """Turn the expansion's DexNav on behind the hack's flag."""
    conf, src, h = Path(tree) / "include/config/dexnav.h", Path(tree) / "src/dexnav.c", Path(tree) / "include/dexnav.h"
    if not (conf.exists() and src.exists() and h.exists()):
        return False
    t, n = conf.read_text(), 0
    for k, v in (("DEXNAV_ENABLED", "TRUE"), ("DN_FLAG_SEARCHING", f"{GAME_NAMES['SEARCHING']:#x}"), ("DN_FLAG_DEXNAV_GET", flag), ("DN_FLAG_DETECTOR_MODE", f"{GAME_NAMES['DETECTOR']:#x}"),
                 ("DN_VAR_SPECIES", f"{GAME_NAMES['SPECIES']:#x}"), ("DN_VAR_STEP_COUNTER", f"{GAME_NAMES['STEPS']:#x}")):
        t, m = re.subn(rf"^(#define {k}\s+)\S+", lambda x: x[1] + v, t, count=1, flags=re.M)
        n += m
    s, d = src.read_text(), h.read_text()
    if "UpcDexNav_Open" not in s:
        s = s.rstrip("\n") + "\n" + OPEN
        d = re.sub(r"^(void Task_OpenDexNavFromStartMenu\(u8 taskId\);\n)", r"\1void UpcDexNav_Open(void);\n", d, count=1, flags=re.M)
    if n != 6 or "UpcDexNav_Open" not in d:
        return False
    if not dry_run:
        conf.write_text(t)
        src.write_text(s)
        h.write_text(d)
        search_levels(tree)
    return True


def search_levels(tree: Path, dry_run: bool = False) -> bool:
    """The search level each Pokemon has gained. The expansion can keep them, but one byte for each of its species is more than its spare save
    block holds; here there is one for each number of the National Pokedex, as in the hacks, in the unused end of the PC's sectors. Emerald's
    room for placing furniture, which a FireRed port never opens, gives the memory."""
    tree = Path(tree)
    conf, st, g, dn, ng, deco = (tree / p for p in ("include/config/dexnav.h", "include/pokemon_storage_system.h", "include/global.h", "src/dexnav.c", "src/new_game.c",
                                                    "src/decoration.c"))
    if not all(f.exists() for f in (conf, st, g, dn, ng, deco)):
        return False
    field = "#if USE_DEXNAV_SEARCH_LEVELS == TRUE\n    u8 dexNavSearchLevels[NUM_SPECIES];\n#endif\n"
    old = "gSaveBlock3Ptr->dexNavSearchLevels"
    steps = [(g, field, ""),
             (st, "    /*0x8432*/ struct Pokemon fusions[MAX_FUSION_STORAGE];\n", "    /*0x8432*/ struct Pokemon fusions[MAX_FUSION_STORAGE];\n    u8 dexNavSearchLevels[NATIONAL_DEX_COUNT + 1]; // upc\n"),
             (dn, f"{old}[species]", "gPokemonStoragePtr->dexNavSearchLevels[SpeciesToNationalPokedexNum(species)]"),
             (dn, f"{old}[gDexNavSpecies]", "gPokemonStoragePtr->dexNavSearchLevels[SpeciesToNationalPokedexNum(gDexNavSpecies)]"),
             (ng, old, "gPokemonStoragePtr->dexNavSearchLevels")]
    texts = {f: f.read_text() for f in (conf, st, g, dn, ng, deco)}
    for f, a, b in steps:
        if a not in texts[f]:
            return False
        texts[f] = texts[f].replace(a, b)
    for f, inc in ((st, "constants/pokedex.h"), (dn, "pokemon_storage_system.h"), (deco, "help_system.h"), (ng, "pokemon_storage_system.h")):
        if f'#include "{inc}"' not in texts[f]:
            texts[f] = re.sub(r"^(#define GUARD_\w+\n)" if f == st else r'^(#include "global.h"\n)', lambda m: m[1] + f'#include "{inc}"\n', texts[f], count=1, flags=re.M)
    room, n = re.subn(r"^(?:static )?EWRAM_DATA (?:static )?(struct \w+) sPlaceDecorationGraphicsDataBuffer = \{(?:0)?\};",
                      r"#define sPlaceDecorationGraphicsDataBuffer (*(\1 *)gDecompressionBuffer) // upc: never opened in a FireRed port", texts[deco], count=1, flags=re.M)
    texts[conf], k = re.subn(r"^(#define USE_DEXNAV_SEARCH_LEVELS\s+)FALSE", r"\1TRUE", texts[conf], count=1, flags=re.M)
    if not n or not k:
        return False
    texts[deco] = room
    if not dry_run:
        for f, t in texts.items():
            f.write_text(t)
    return True


def find_page(o) -> dict | None:
    """What the second page holds: the words of its entries and of the way there and back, and its flags."""
    from .own_start_menu import _hook, _word, _words
    build = _hook(o, 0x6ED54)
    if build is None:
        return None
    d, lits = o.hack, []
    for p in range(build & ~3, min(build + 0x300, len(o.hack) - 4), 4):
        lits.append(_word(d, p))
    table = next((v - 0x08000000 + 8 for p in range((build - 0x300) & ~3, build + 0x300, 4) if 0 < (v := _word(d, p)) - 0x08000000 < len(d) - 0x100 and v & 3 == 0
                  and _word(d, v - 0x08000000 + 8 + 13 * 4 + 4) == 0x0806F411), None)
    if table is None:
        return None
    entry = lambda i: (_words(o, _word(d, table + 52 + 8 * i) - 0x08000000), _word(d, table + 56 + 8 * i) - 0x08000001)
    (nav, _), (pc, routine), (more, _), (back, _) = (entry(i) for i in (9, 10, 11, 12))
    if not all((nav, more, back)):
        return None
    carries = pc is not None and 0 < routine < len(d) - 0x40 and STORAGE in {_word(d, p) for p in range(routine & ~3, routine + 0x40, 4)}
    # ldr r0, =flag; FlagGet: the page is there when the first is set (after the Pokedex), and empty when the other one is
    asked = [_word(d, (p + 4 & ~3) + 4 * d[p]) for p in range(build, build + 0x140, 2) if d[p + 1] == 0x48 and (p + 4 & ~3) + 4 * d[p] < len(d) - 4]
    k = next((i for i in range(len(asked) - 2) if 0x900 <= asked[i] < 0x2000 and asked[i + 1] == 0x829 and 0x900 <= asked[i + 2] < 0x2000), None)
    if k is None:
        return None
    where = next((d[p] for p in range(build, build + 0x140, 2) if d[p + 1] == 0x28 and 88 <= d[p] < 0xF0), None)      # cmp r0, #map section
    return {"nav": nav, "pc": pc if carries else None, "more": more, "back": back, "flag": asked[k], "off": asked[k + 2], "not_in": where,
            "help": {n: _words(o, _word(d, table + 4 * i) - 0x08000000) for n, i in (("DEXNAV", 9), ("UPC_PC", 10), ("UPC_MORE", 11), ("UPC_BACK", 12))}}


PAGE = """
// UPC: the hack's second page
static EWRAM_DATA bool8 sUpcTools = FALSE;

static bool32 UpcToolsThere(void)
{
    return FlagGet(@FLAG@) && FlagGet(FLAG_SYS_POKEDEX_GET);
}

static void UpcBuildTools(void)
{
    if (!FlagGet(@OFF@))
    {
        AddStartMenuAction(MENU_ACTION_DEXNAV);
@PC@    }
    AddStartMenuAction(MENU_ACTION_UPC_BACK);
}

"""
PC = """        if (@WHERE@)
            AddStartMenuAction(MENU_ACTION_UPC_PC);
"""
TURN = """static void Task_UpcOpenPc(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    CleanupOverworldWindowsAndTilemaps();
    DestroyTask(taskId);
    UpcOpenPcFromMenu();
}

static bool8 StartMenuUpcPcCallback(void)
{
    CreateTask(Task_UpcOpenPc, 0);
    return TRUE;
}

static bool32 UpcTurnPage(bool32 tools)
{
    s8 index = 0;

    if (tools == sUpcTools || !UpcToolsThere() || IsOverworldLinkActive() || InUnionRoom() || GetSafariZoneFlag())
        return FALSE;
    PlaySE(SE_SELECT);
    ClearStdWindowAndFrame(GetStartMenuWindowId(), TRUE);
    RemoveStartMenuWindow();
    sUpcTools = tools;
    BuildStartMenuActions();
    DrawStdWindowFrame(AddStartMenuWindow(sNumStartMenuActions), FALSE);
    while (!PrintStartMenuActions(&index, 2))
        ;
    sStartMenuCursorPos = InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, IS_FRLG ? 0 : 9, IS_FRLG ? 15 : 16, sNumStartMenuActions, 0);
    UpcStartHelp(FALSE);
    CopyWindowToVram(GetStartMenuWindowId(), COPYWIN_FULL);
    return TRUE;
}

static bool8 HandleStartMenuInput(void)
{
    if (JOY_NEW(DPAD_RIGHT) && UpcTurnPage(TRUE))
        return FALSE;
    if ((JOY_NEW(DPAD_LEFT) || JOY_NEW(B_BUTTON)) && UpcTurnPage(FALSE))
        return FALSE;

"""
STORE = """// UPC: the PC the player carries along
static EWRAM_DATA bool8 sUpcFromMenu = FALSE;

void UpcOpenPcFromMenu(void)
{
    sUpcFromMenu = TRUE;
    EnterPokeStorage(OPTION_MOVE_MONS);
}

static void CB2_ExitPokeStorage(void)
{
    if (sUpcFromMenu)
    {
        sUpcFromMenu = FALSE;
        sPreviousBoxOption = GetCurrentBoxOption();
        SetMainCallback2(CB2_ReturnToFieldWithOpenMenu);
        return;
    }
"""


def page(o, t: str, tree: Path, dry_run: bool = False) -> tuple[str, str | None]:
    """The second page put into src/start_menu.c, and the storage system told where to go back to."""
    from .export_rules import flag_const
    from .resolve_strings import _esc
    g = find_page(o)
    if g is None:
        return t, None
    tree = Path(tree)
    flag, off, store, over = flag_const(tree, g["flag"]), flag_const(tree, g["off"]), tree / "src/pokemon_storage_system.c", tree / "include/pokemon_storage_system.h"
    s, h = store.read_text(), over.read_text()

    def once(x: str, a: str, b: str) -> str:
        if x.count(a) != 1:
            raise ValueError(f"START menu: {a.strip()[:50]!r} is there {x.count(a)} times")
        return x.replace(a, b)
    u = once(t, "    MENU_ACTION_DEXNAV,\n", "    MENU_ACTION_DEXNAV,\n    MENU_ACTION_UPC_PC,\n    MENU_ACTION_UPC_MORE,\n    MENU_ACTION_UPC_BACK,\n")
    say = lambda w: f'COMPOUND_STRING("{_esc(w)}")'
    u, n = re.subn(r"^    \[MENU_ACTION_DEXNAV\].*\n", lambda _m: f"    [MENU_ACTION_DEXNAV]          = {{{say(g['nav'])}, {{.u8_void = StartMenuDexNavCallback}}}},\n"
                   f"    [MENU_ACTION_UPC_PC]          = {{{say(g['pc'] or '-')}, {{.u8_void = StartMenuUpcPcCallback}}}},\n"
                   f"    [MENU_ACTION_UPC_MORE]        = {{{say(g['more'])}, {{.u8_void = StartMenuExitCallback}}}},\n"
                   f"    [MENU_ACTION_UPC_BACK]        = {{{say(g['back'])}, {{.u8_void = StartMenuExitCallback}}}},\n", u, count=1, flags=re.M)
    where = _section(g["not_in"])
    pc = PC.replace("@WHERE@", f"gMapHeader.regionMapSectionId != {where}" if where else "TRUE") if g["pc"] else ""
    u = once(u, "static bool8 StartMenuDexNavCallback(void);\n", "static bool8 StartMenuDexNavCallback(void);\nstatic bool8 StartMenuUpcPcCallback(void);\n")
    u = once(u, "    if (DN_FLAG_DEXNAV_GET != 0 && FlagGet(DN_FLAG_DEXNAV_GET))\n        AddStartMenuAction(MENU_ACTION_DEXNAV);\n\n", "")
    u = once(u, "static void BuildNormalStartMenu(void)\n{\n", PAGE.replace("@FLAG@", flag).replace("@OFF@", off).replace("@PC@", pc).lstrip("\n")
             + "static void BuildNormalStartMenu(void)\n{\n    if (!UpcToolsThere())\n        sUpcTools = FALSE;\n    if (sUpcTools)\n    {\n        UpcBuildTools();\n        return;\n    }\n")
    a = u.index("static void BuildNormalStartMenu(void)\n{")
    u = u[:a] + u[a:].replace("    AddStartMenuAction(MENU_ACTION_EXIT);\n", "    AddStartMenuAction(UpcToolsThere() ? MENU_ACTION_UPC_MORE : MENU_ACTION_EXIT);\n", 1)
    u = re.sub(r"if \(!FlagGet\((\w+)\)\)( // UPC: the hack can hide it\n\s+AddStartMenuAction\(MENU_ACTION_BAG)", rf"if (!FlagGet(\1) && !FlagGet({off}))\2", u, count=1)
    u = once(u, "static bool8 HandleStartMenuInput(void)\n{\n", TURN)
    u = once(u, "void ShowStartMenu(void)\n{\n", "void ShowStartMenu(void)\n{\n    sUpcTools = FALSE;\n")
    if "    default: break;\n    }\n    if (d == NULL)" in u:
        cases = "".join(f"    case MENU_ACTION_{k}: d = {say(w)}; break;\n" for k, w in g["help"].items() if w)
        u = u.replace("    default: break;\n    }\n    if (d == NULL)", cases + "    default: break;\n    }\n    if (d == NULL)", 1)
    if '#include "pokemon_storage_system.h"' not in u:
        u = u.replace('#include "global.h"\n', '#include "global.h"\n#include "pokemon_storage_system.h"\n', 1)
    s = once(s, "static void CB2_ExitPokeStorage(void)\n{\n", STORE)
    named = lambda x: re.subn(r"^(#define GUARD_POKEMON_STORAGE_SYSTEM_H\n)", r"\1\nvoid UpcOpenPcFromMenu(void);\n", x, count=1, flags=re.M)
    m = named(h)[1]
    menu = tree / "src/menu.c"
    w = once(menu.read_text(), "IS_FRLG ? (numActions * 2) - 1 :", "IS_FRLG ? (numActions * 2) - (numActions > 3) :")       # three lines of 15 need the whole of it
    if n != 1 or m != 1 or not enable(tree, flag, dry_run):
        raise ValueError("START menu: the second page does not go into this source")
    if not dry_run:
        store.write_text(s)
        menu.write_text(w)
        over.write_text(named(over.read_text())[0])      # (enable has changed it since)
    return u, f"its second page ({g['nav']}" + (f", {g['pc']}" if g["pc"] else "") + ")"


def _section(v: int | None) -> str | None:
    from .export_maps import T
    return T["mapsec"].get(str(v)) if v is not None else None
