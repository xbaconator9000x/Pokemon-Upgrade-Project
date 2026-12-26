"""The START menu as the hack has it: its help texts, a clock over the field, entries it hides, and for hacks that made a START menu of
their own (Odyssey's grid, Unbound's bar of icons) that menu, with the hack's pictures."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .resolve_strings import _bytes_at, _esc

FILE = "src/start_menu.c"
HELP = ("POKEDEX", "POKEMON", "BAG", "PLAYER", "SAVE", "OPTION", "EXIT", "RETIRE_SAFARI")


def _word(rom: bytes, at: int) -> int:
    return int.from_bytes(rom[at:at + 4], "little")


def _hook(o, at: int) -> int | None:
    """Where the hack jumps from the start of a routine (`ldr rN, [pc]; bx rN` and the address), as a ROM offset."""
    if o.hack[at:at + 4] == o.base[at:at + 4] or o.hack[at + 1] not in range(0x48, 0x50) or o.hack[at + 3] != 0x47:
        return None
    v = _word(o.hack, (at + 4 & ~3) + 4 * o.hack[at]) - 0x08000001
    return v if 0 < v < len(o.hack) and not v & 1 else None


def _words(o, at: int) -> str | None:
    from .own_menus import decode
    b = _bytes_at(o.hack, at) if 0 < at < len(o.hack) else None
    return decode(b) if b else None


def help_texts(o, t: str) -> tuple[str, str | None]:
    if "upc: start menu help" not in t or "sStartMenuDescPointers" not in o.symbols:
        return t, None
    table, n = o.follow(o.symbols["sStartMenuDescPointers"][0]), 0
    action = o.follow(o.symbols["sStartMenuActionTable"][0]) if "sStartMenuActionTable" in o.symbols else None
    names = dict(_ENTRIES)
    names[0x0806F555] = HELP[-1]
    for i, k in enumerate(HELP):
        if action is not None and action + 8 * i + 8 <= len(o.hack):    # Rocket keeps the entries in another order, and their texts with them
            k = names.get(_word(o.hack, action + 8 * i + 4), k)
        w = _words(o, _word(o.hack, table + 4 * i) - 0x08000000)
        if w:
            t, c = re.subn(rf'(sUpcStartHelp_{k}\[\] = _\()"(?:[^"\\]|\\.)*"', lambda m: f'{m[1]}"{_esc(w)}"', t, count=1)
            n += c
    if o.base[0x6F102:0x6F104] == b"\x09\xd1" and o.hack[0x6F102:0x6F104] == b"\xc0\x46":     # no longer asks which button mode is on
        t = t.replace(" || gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_NORMAL)\n        return;", ")\n        return;", 1)
    return t, "the hack's help texts" if n else None


def hidden_entries(o, t: str, tree: Path) -> tuple[str, str | None]:
    """CFRU's flags that take the bag, the player and Save out of the menu: three in a row, asked by the routine that builds it."""
    from .export_rules import flag_const
    at = _hook(o, 0x6ED54)
    if at is None:
        return t, None
    f = next((p for p in range(at & ~3, at + 0x300, 4) if 0x200 < (a := _word(o.hack, p)) < 0x2000 and _word(o.hack, p + 4) == a + 1 and _word(o.hack, p + 8) == a + 2), None)
    if f is None:
        return t, None
    first, done = _word(o.hack, f), 0
    head, body = t.split("static void BuildNormalStartMenu(void)\n{", 1)
    for i, k in enumerate(("BAG", "PLAYER", "SAVE")):
        new = body.replace(f"\n    AddStartMenuAction(MENU_ACTION_{k});", f"\n    if (!FlagGet({flag_const(tree, first + i)})) // UPC: the hack can hide it\n        AddStartMenuAction(MENU_ACTION_{k});", 1)
        done += new != body
        body = new
    return head + "static void BuildNormalStartMenu(void)\n{" + body, "entries its flags hide" if done == 3 else None


_ENTRIES = {0x0806F411: "POKEDEX", 0x0806F44D: "POKEMON", 0x0806F481: "BAG", 0x0806F4B5: "PLAYER", 0x0806F4E9: "SAVE", 0x0806F4FD: "OPTION", 0x0806F541: "EXIT"}


def entries(o) -> list[str] | None:
    """The entries of the ordinary START menu as the hack's own routine lists them, when it only took some away or put them in another order."""
    from .saveshape import POINTERS, SB1
    from .thumb import Gave, Thumb
    if _hook(o, 0x6ED54) is not None:
        return None
    t = Thumb(o.hack, POINTERS)
    t.mem |= {SB1 + 0xEE0 + i: 0xFF for i in range(0x120)}                 # every flag set: the Pokedex and Pokemon entries too
    try:
        t.call(0x0806EDB1)
    except Gave:
        return None
    out = [_ENTRIES.get(_word(o.hack, 0x3A7344 + 8 * t.read(0x020370F6 + i, 1) + 4)) for i in range(t.read(0x020370F5, 1))]
    return out if out and None not in out and len(set(out)) == len(out) else None


def arranged(o, t: str) -> tuple[str, str | None]:
    want = entries(o)
    if want is None or want == list(_ENTRIES.values()):
        return t, None
    head, rest = t.split("static void BuildNormalStartMenu(void)\n{\n", 1)
    k = rest.index("\n}\n")
    if rest[:k].count("AddStartMenuAction(") != 9:
        return t, None
    flags = {"POKEDEX": "FLAG_SYS_POKEDEX_GET", "POKEMON": "FLAG_SYS_POKEMON_GET"}
    body = "".join((f"    if (FlagGet({flags[x]}) == TRUE)\n    " if x in flags else "") + f"    AddStartMenuAction(MENU_ACTION_{x});\n" for x in want)
    gone = [x.capitalize() for x in _ENTRIES.values() if x not in want]
    return head + "static void BuildNormalStartMenu(void)\n{ // UPC: the entries this game has\n" + body.rstrip("\n") + rest[k:], \
        "its entries" + (f" (no {', '.join(gone)})" if gone else "")


CLOCK = """
// UPC: the hack's clock beside the menu
static EWRAM_DATA u8 sUpcClockWindowId = 0;
static EWRAM_DATA u8 sUpcClockSecond = 0;
static const struct WindowTemplate sUpcClockWindow = { .bg = 0, .tilemapLeft = @X@, .tilemapTop = @Y@, .width = @W@, .height = @H@, .paletteNum = @PAL@, .baseBlock = @BLOCK@ };

static void UpcPrintClock(void)
{
    static const u8 sFormat[] = _("@FORMAT@");

    RtcCalcLocalTime();
    sUpcClockSecond = gLocalTime.seconds;
    ConvertIntToDecimalStringN(gStringVar1, gLocalTime.hours, STR_CONV_MODE_LEFT_ALIGN, 3);
    ConvertIntToDecimalStringN(gStringVar2, gLocalTime.minutes, STR_CONV_MODE_LEADING_ZEROS, 2);
    ConvertIntToDecimalStringN(gStringVar3, gLocalTime.seconds, STR_CONV_MODE_LEADING_ZEROS, 2);
    StringExpandPlaceholders(gStringVar4, sFormat);
    FillWindowPixelBuffer(sUpcClockWindowId - 1, PIXEL_FILL(1));
    AddTextPrinterParameterized(sUpcClockWindowId - 1, FONT_NORMAL, gStringVar4, 4, 3, TEXT_SKIP_DRAW, NULL);
    CopyWindowToVram(sUpcClockWindowId - 1, COPYWIN_GFX);
}

static void UpcShowClock(void)
{
    sUpcClockWindowId = AddWindow(&sUpcClockWindow) + 1;
    PutWindowTilemap(sUpcClockWindowId - 1);
    DrawStdWindowFrame(sUpcClockWindowId - 1, FALSE);
    UpcPrintClock();
}

static void UpcHideClock(void)
{
    if (sUpcClockWindowId != 0)
    {
        ClearStdWindowAndFrameToTransparent(sUpcClockWindowId - 1, FALSE);
        CopyWindowToVram(sUpcClockWindowId - 1, COPYWIN_GFX);
        RemoveWindow(sUpcClockWindowId - 1);
        sUpcClockWindowId = 0;
    }
}

"""


def clock(o, t: str) -> tuple[str, str | None]:
    """A window with the time, drawn by the routine that builds the menu: found by its text and the window it names beside it."""
    key = b"\xfd\x02\xf0\xfd\x03\xf0\xfd\x04\xff"
    i = o.hack.find(key)
    if i < 0:
        return t, None
    a = i
    while i - a < 16 and o.hack[a - 1] != 0xFF:
        a -= 1
    fmt = _words(o, a)
    ref = o.hack.find((0x08000000 + a).to_bytes(4, "little"))
    if not fmt or ref < 0:
        return t, None
    for p in range(ref - 4, ref - 0x80, -4):
        q = _word(o.hack, p) - 0x08000000
        if not 0x100000 < q < len(o.hack) - 8:
            continue
        bg, x, y, w, h, pal, block = struct.unpack_from("<6BH", o.hack, q)
        if bg == 0 and 0 < x < 28 and 0 < y < 18 and 4 <= w <= 28 and 2 <= h <= 4 and pal == 15 and 0 < block < 0x400:
            break
    else:
        return t, None
    c = CLOCK
    for k, v in {"X": x, "Y": y, "W": w, "H": h, "PAL": pal, "BLOCK": hex(block), "FORMAT": _esc(fmt)}.items():
        c = c.replace(f"@{k}@", str(v))
    u = t.replace("static void RemoveExtraStartMenuWindows(void)\n{\n", c.lstrip("\n") + "static void RemoveExtraStartMenuWindows(void)\n{\n    UpcHideClock();\n", 1)
    m = re.search(r"\n(        sStartMenuCursorPos = InitMenuNormal\(GetStartMenuWindowId\(\)[^\n]*\n)", u)
    k = "static bool8 HandleStartMenuInput(void)\n{\n"
    if u == t or not m or u.count(k) != 1:
        return t, None
    u = u.replace(m[1], m[1] + "        if (GetSafariZoneFlag() == FALSE && !IsOverworldLinkActive() && InUnionRoom() == FALSE)\n            UpcShowClock();\n", 1)
    u = u.replace(k, k + "    if (sUpcClockWindowId != 0)\n    {\n        RtcCalcLocalTime();\n        if (gLocalTime.seconds != sUpcClockSecond)\n            UpcPrintClock();\n    }\n\n", 1)
    u = u.replace("static bool8 StartMenuSaveCallback(void)\n{\n", "static bool8 StartMenuSaveCallback(void)\n{\n    UpcHideClock();\n", 1)
    if '#include "rtc.h"' not in u:
        u = u.replace('#include "global.h"\n', '#include "global.h"\n#include "rtc.h"\n', 1)
    return u, "its clock"


# ---- a page of buttons two wide (Odyssey) ----
GRID_H = """#ifndef GUARD_UPC_START_MENU_GRID_H
#define GUARD_UPC_START_MENU_GRID_H

#define UPC_START_MENU_GRID IS_FRLG     // FALSE: the expansion's START menu

void UpcGrid_Open(void);
void UpcGrid_FromField(void);

#endif
"""
_GRID_OPEN = {0: "OpenDex", 1: "OpenParty", 2: "OpenBag", 3: "OpenCard", 4: "OpenSave", 7: "OpenOptions"}      # 5: a list of quests, 6: leaving the Safari Zone
_GRID_CODE = bytes.fromhex("0e4b db79 10b5 7f2b".replace(" ", ""))


def find_grid(o) -> dict | None:
    """The hack's menu is one piece of code with its data behind it; ShowStartMenu jumps to its start."""
    if o.hack[0x6F258:0x6F260] == o.base[0x6F258:0x6F260]:
        return None
    at = next((v for p in range(0x6F260, 0x6F274, 4) if 0 < (v := _word(o.hack, p) - 0x08000001) < len(o.hack) - 0x5000 and o.hack[v:v + 8] == _GRID_CODE), None)
    if at is None:
        return None
    items, scripts, table, icons = [], {}, at + 0x1C0, at + 0x45EC
    for i in range(8):
        n, name, flag, a, b = struct.unpack_from("<5I", o.hack, table + 20 * i)
        gfx, size, tag, pal, _ = struct.unpack_from("<IHHIH", o.hack, icons + 40 * i)
        w = _words(o, name - 0x08000000)
        if n != i or w is None or not 0 < gfx - 0x08000000 < len(o.hack) or not 0 < pal - 0x08000000 < len(o.hack):
            return None
        items.append((i, w, flag, gfx - 0x08000000, pal - 0x08000000))
        scripts[i] = a - 0x08000000
    art = {"bg.4bpp.lz": (at + 0x2EC, 0), "bg.bin.lz": (at + 0x40C, 0), "bg.gbapal": (at + 0x570, 32), "text.gbapal": (0x41F408, 32), "button.4bpp": (at + 0xEF0, 0x2000),
           "button.gbapal": (at + 0x2EF0, 32), "close.4bpp": (at + 0x9B0, 0x100), "close.gbapal": (at + 0xAB0, 32), "bar.4bpp": (at + 0x3F90, 0x200), "bar.gbapal": (at + 0x4190, 32)}
    if any(o.hack[at + x] != 0x10 for x in (0x2EC, 0x40C)):
        return None
    return {"items": items, "art": art, "scripts": scripts}


def grid(o, tree: Path, dry_run: bool = False) -> str | None:
    from .battle_look import lz77_length
    from .export_rules import flag_const
    g = find_grid(o)
    if g is None:
        return None
    tree, folder = Path(tree), "graphics/upc_own/start_menu"
    files = {n: o.hack[a:a + (size or lz77_length(o.hack, a))] for n, (a, size) in g["art"].items()}
    icons = rows = ""
    left = []
    from . import own_quests
    opens = dict(_GRID_OPEN)
    if quests := own_quests.apply(o, tree, g["scripts"][5], dry_run):
        opens[5] = "UpcQuests_Open"
    for i, name, flag, gfx, pal in g["items"]:
        if i not in opens:
            left += [name.capitalize()] if i == 5 else []
            continue
        files[f"icon_{i}.4bpp"], files[f"icon_{i}.gbapal"] = o.hack[gfx:gfx + 0x400], o.hack[pal:pal + 32]
        icons += f'static const u32 sGridIcon{i}_Gfx[] = INCBIN_U32("@DIR@/icon_{i}.4bpp");\nstatic const u16 sGridIcon{i}_Pal[] = INCBIN_U16("@DIR@/icon_{i}.gbapal");\n'
        rows += f'    {{ COMPOUND_STRING("{_esc(name)}"), {flag_const(tree, flag) if flag else 0}, sGridIcon{i}_Gfx, sGridIcon{i}_Pal, {opens[i]} }},\n'
    src = (Path(__file__).parent / "start_menu_grid.c.txt").read_text().replace("@ICONS@", icons).replace("@ITEMS@", rows).replace("@DIR@", folder)
    if quests:
        src = src.replace('#include "upc_start_menu_grid.h"\n', '#include "upc_quests.h"\n#include "upc_start_menu_grid.h"\n', 1)
    menu, over, script = tree / FILE, tree / "src/overworld.c", tree / "data/scripts/std_msgbox.inc"
    t, w, s = menu.read_text(), over.read_text(), script.read_text()
    a = t.replace("void ShowStartMenu(void)\n{\n", "void ShowStartMenu(void)\n{\n    if (UPC_START_MENU_GRID && UpcPlainField())\n    {\n        UpcGrid_FromField();\n        return;\n    }\n", 1)
    a = a.replace("static void BuildStartMenuActions(void)\n{\n", PLAIN + "static void BuildStartMenuActions(void)\n{\n", 1).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_start_menu_grid.h"\n', 1)
    b = w.replace("void CB2_ReturnToFieldWithOpenMenu(void)\n{\n", "void CB2_ReturnToFieldWithOpenMenu(void)\n{\n    if (UPC_START_MENU_GRID && UpcPlainField())\n    {\n        UpcGrid_Open();\n        return;\n    }\n", 1)
    b = b.replace('#include "start_menu.h"\n', '#include "start_menu.h"\n#include "upc_start_menu_grid.h"\n', 1)
    h = tree / "include/start_menu.h"
    d = h.read_text().replace("void ShowStartMenu(void);\n", "void ShowStartMenu(void);\nbool32 UpcPlainField(void);\n", 1)
    if a.count("UpcPlainField") != 2 or "UpcGrid_Open" not in b or "upc_start_menu_grid.h" not in b or "UpcPlainField" not in d:
        return "START menu: the hack's page of buttons left out (the expansion's source is not what this expects)"
    if not dry_run:
        (tree / folder).mkdir(parents=True, exist_ok=True)
        for n, raw in files.items():
            (tree / folder / n).write_bytes(raw)
        (tree / "src/upc_start_menu_grid.c").write_text(src)
        (tree / "include/upc_start_menu_grid.h").write_text(GRID_H)
        menu.write_text(a)
        over.write_text(b)
        h.write_text(d)
        script.write_text(s.rstrip("\n") + SAVE_SCRIPT)
    return "START menu: the hack's own page of buttons" + (f", with its list of {quests} quests" if quests else "") + (f" (without {', '.join(left)})" if left else "")


# ---- a bar of pictures along the bottom (Unbound) ----
BAR_H = """#ifndef GUARD_UPC_START_MENU_BAR_H
#define GUARD_UPC_START_MENU_BAR_H

#define UPC_START_MENU_BAR IS_FRLG      // FALSE: the expansion's START menu

void UpcBar_Again(void);
void UpcBar_FromField(void);

#endif
"""
# what the hack's routine for an entry is in FireRed, and here
_BAR_OPEN = {0x6F410: ("OpenDex", 0x829), 0x6F44C: ("OpenParty", 0x828), 0x6F480: ("OpenBag", 0), 0x6F4E8: ("NULL", 0), 0x6F4B4: ("OpenCard", 0), 0x6F4FC: ("OpenOptions", 0)}


_MISSION_LOG, _DEXNAV = 0x1D768, 10325780


def _bar_gates(o) -> dict | None:
    """The flags that show or hide entries of Unbound's bar, when the routine that fills it is the one known: DexNav, the Mission Log (shown),
    Cube, Save and the card (hidden)."""
    lits = {_word(o.hack, a) for a in range(0xA0BAD4, 0xA0BAF4, 4)}
    if not {0x1503, 0x829, 0x828, 0x1502, 0x2FB, 0x1501} <= lits or _word(o.hack, 0xA0C1AC + 4) != 0x170A and 0x170A not in {_word(o.hack, a) for a in range(0xA0C1A0, 0xA0C1C0, 4)}:
        return None
    return {"dexnav": 0x1503, "log": 0x2FB, "OpenBag": 0x1500, "NULL": 0x1502, "OpenCard": 0x1501, "ready": 0x170A}


def find_bar(o) -> dict | None:
    from .resolve import lz77_decompress
    code = _hook(o, 0x6F01C)
    if code is None:
        return None
    found = {}
    for p in range(code & ~3, min(code + 0x800, len(o.hack) - 4), 4):
        v = _word(o.hack, p) - 0x08000000
        if 0 < v < len(o.hack) - 4 and o.hack[v] == 0x10 and not v & 3 and (size := int.from_bytes(o.hack[v + 1:v + 4], "little")) in (0x1E0, 0x500, 0x20):
            found.setdefault(size, v)
    if set(found) != {0x1E0, 0x500, 0x20}:
        return None
    # the entries: (name, colours' tag, picture, ...) and the routine; the pictures' two sheets are listed right before them
    named = lambda p: _words(o, _word(o.hack, p + 4) - 0x08000000) is not None and _word(o.hack, p + 8) >> 16 <= 16
    at = o.hack.find((0x0806F44D).to_bytes(4, "little"), code)
    while at > 0 and (at & 3 or not named(at)):
        at = o.hack.find((0x0806F44D).to_bytes(4, "little"), at + 1)
    while at > 0x100 and named(at - 16):
        at -= 16
    if at < 0:
        return None
    tag, rows = _word(o.hack, at + 8) & 0xFFFF, []
    for p in range(at, at + 16 * 16, 16):
        fn, name, look, place = struct.unpack_from("<4I", o.hack, p)
        w = _words(o, name - 0x08000000)
        if w is None:
            break
        rows.append((fn - 0x08000001 if rows else 0x6F410, w, (look & 0xFFFF) - tag, look >> 16, place & 0xFFFF))
    sheets = {}
    for p in range(at - 0x80, at, 4):
        v, k = _word(o.hack, p) - 0x08000000, _word(o.hack, p + 4)
        if 0 < v < len(o.hack) and k >> 16 in (tag, tag + 1) and o.hack[v] == 0x10 and k & 0xFFFF == int.from_bytes(o.hack[v + 1:v + 4], "little"):
            sheets[(k >> 16) - tag] = v
    pals = {}
    for p in range(at - 0x80, at, 4):
        v, k = _word(o.hack, p) - 0x08000000, _word(o.hack, p + 4)
        if 0 < v < len(o.hack) - 32 and k in (tag, tag + 1) and not any(b & 0x80 for b in o.hack[v + 1:v + 32:2]):
            pals.setdefault(k - tag, v)
    if set(sheets) != {0, 1} or set(pals) != {0, 1}:
        return None
    return {"rows": rows, "tiles": found[0x1E0], "map": lz77_decompress(o.hack, found[0x500]), "pal": lz77_decompress(o.hack, found[0x20]), "sheets": sheets, "pals": pals}


def bar(o, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_missions, own_tools
    from .battle_look import lz77_length
    from .export_rules import flag_const
    b = find_bar(o)
    if b is None:
        return None
    tree, folder = Path(tree), "graphics/upc_own/start_menu"
    raw = lambda a: o.hack[a:a + lz77_length(o.hack, a)]
    rows, seen, left = "", set(), []
    order = [r for r in b["rows"]]
    places = []
    gates = _bar_gates(o)
    missions = own_missions.apply(o, tree, dry_run)
    for fn, name, sheet, frame, place in order:
        if place not in places and 0x5000 <= place < 0x5100:
            places.append(place)
        if fn == _MISSION_LOG and gates and missions and "UpcMissions_Open" not in seen:
            seen.add("UpcMissions_Open")
            rows += f'    {{ COMPOUND_STRING("{_esc(name)}"), {sheet}, {frame}, {flag_const(tree, gates["log"])}, 0, 0, {place:#x}, UpcMissions_Open }},\n'
            continue
        if fn == _MISSION_LOG and gates:        # the hack never puts this one (the Costume Box) in the bar
            continue
        if fn == _DEXNAV and gates and own_tools.enable(tree, flag_const(tree, gates["dexnav"]), dry_run):
            seen.add("UpcDexNav_Open")
            rows += f'    {{ COMPOUND_STRING("{_esc(name)}"), {sheet}, {frame}, {flag_const(tree, gates["dexnav"])}, FLAG_SYS_POKEDEX_GET, 0, {place:#x}, UpcDexNav_Open }},\n'
            continue
        if fn not in _BAR_OPEN:
            left += [name] if name not in ("Exit", "Retire", "{PLAYER}") else []
            continue
        opens, flag = _BAR_OPEN[fn]
        if opens in seen:
            continue
        seen.add(opens)
        rows += f'    {{ COMPOUND_STRING("{_esc(name)}"), {sheet}, {frame}, {flag_const(tree, flag) if flag else 0}, 0, {flag_const(tree, gates[opens]) if gates and opens in gates else 0}, {place:#x}, {opens} }},\n'
    if len(seen) < 5 or len(places) < 5:
        return None
    # the menu's colours are those of the text box the player picked; a new game's are in a list of them
    pal = b["pal"]
    for p in (0x1FD9094,):
        if _word(o.hack, 0x1ED7B9C) == 0x08000000 + p:
            pal = o.hack[p:p + 32]
    files = {"bar.4bpp.lz": raw(b["tiles"]), "bar.bin": b["map"][16 * 32:20 * 64], "bar.gbapal": pal,
             **{f"icons_{i}.4bpp.lz": raw(b["sheets"][i]) for i in (0, 1)}, **{f"icons_{i}.gbapal": o.hack[b["pals"][i]:b["pals"][i] + 32] for i in (0, 1)}}
    src = (Path(__file__).parent / "start_menu_bar.c.txt").read_text().replace("@ITEMS@", rows).replace("@INIT@", f"{gates['ready'] if gates else 0x170A:#x}")
    src = src.replace("@PLACES@", ", ".join(f"{p:#x}" for p in places)).replace("@HINT@", "UpcMissions_Hint()" if missions else "NULL")
    if missions:
        src = src.replace('#include "upc_start_menu_bar.h"\n', '#include "upc_missions.h"\n#include "upc_start_menu_bar.h"\n', 1)
    src = src.replace("@IDS@", " ".join(f"{x:#x}" for x in [*places, *((v for v in gates.values()) if gates else (0x170A,))]))
    src = src.replace("@DIR@", folder)
    menu, script, h = tree / FILE, tree / "data/scripts/std_msgbox.inc", tree / "include/start_menu.h"
    t, s, d = menu.read_text(), script.read_text(), h.read_text()
    a = t.replace("void ShowStartMenu(void)\n{\n", "void ShowStartMenu(void)\n{\n    if (UPC_START_MENU_BAR && UpcPlainField())\n    {\n        UpcBar_FromField();\n        return;\n    }\n", 1)
    a = a.replace("static bool8 FieldCB_ReturnToFieldStartMenu(void)\n{\n", "static bool8 FieldCB_ReturnToFieldStartMenu(void)\n{\n    if (UPC_START_MENU_BAR && UpcPlainField())\n    {\n        UpcBar_Again();\n        return TRUE;\n    }\n", 1)
    a = a.replace("static void BuildStartMenuActions(void)\n{\n", PLAIN + "static void BuildStartMenuActions(void)\n{\n", 1).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_start_menu_bar.h"\n', 1)
    d = d.replace("void ShowStartMenu(void);\n", "void ShowStartMenu(void);\nbool32 UpcPlainField(void);\n", 1)
    if a.count("UpcPlainField") != 3 or "UpcPlainField" not in d:
        return "START menu: the hack's bar of pictures left out (the expansion's source is not what this expects)"
    if not dry_run:
        (tree / folder).mkdir(parents=True, exist_ok=True)
        for n, data in files.items():
            (tree / folder / n).write_bytes(data)
        (tree / "src/upc_start_menu_bar.c").write_text(src)
        (tree / "include/upc_start_menu_bar.h").write_text(BAR_H)
        menu.write_text(a)
        h.write_text(d)
        script.write_text(s.rstrip("\n") + SAVE_SCRIPT)
    return "START menu: the hack's own bar of pictures" + (f" (without {', '.join(left)})" if left else "")


SAVE_SCRIPT = "\n\nUpcEventScript_SaveFromMenu::\n\tlockall\n\tspecial SaveGame\n\twaitstate\n\treleaseall\n\tend\n"


PLAIN = """// UPC: where the hack's own START menu is used
bool32 UpcPlainField(void)
{
    return !IsOverworldLinkActive() && !InUnionRoom() && !GetSafariZoneFlag() && !InBattlePike() && CurrentBattlePyramidLocation() == PYRAMID_LOCATION_NONE && !InMultiPartnerRoom();
}

"""


SAVE_INFO = """static void ShowSaveInfoWindow(void)
{
    // UPC: as FireRed has it: the place in the middle, small names of the lines, the plain frame
    static const u8 grey[] = { TEXT_COLOR_WHITE, TEXT_COLOR_DARK_GRAY, TEXT_COLOR_LIGHT_GRAY };
    static const struct { u8 id; const u8 *name; } lines[] =
    {
        { SAVE_MENU_NAME, COMPOUND_STRING("@PLAYER@") },
        { SAVE_MENU_BADGES, COMPOUND_STRING("@BADGES@") },
        { SAVE_MENU_CAUGHT, COMPOUND_STRING("@DEX@") },
        { SAVE_MENU_PLAY_TIME, COMPOUND_STRING("@TIME@") },
    };
    u32 i, y = 14;

    sSaveInfoWindowId = AddWindow(&sSaveInfoWindowTemplate);
    LoadStdWindowGfx(sSaveInfoWindowId, 0x21D, BG_PLTT_ID(13));
    DrawStdFrameWithCustomTileAndPalette(sSaveInfoWindowId, FALSE, 0x21D, 13);
    BufferSaveMenuText(SAVE_MENU_LOCATION, gStringVar4, TEXT_COLOR_BLUE);
    AddTextPrinterParameterized3(sSaveInfoWindowId, FONT_NORMAL, (112 - GetStringWidth(FONT_NORMAL, gStringVar4, 0)) / 2, 0, grey, TEXT_SKIP_DRAW, gStringVar4);
    for (i = 0; i < ARRAY_COUNT(lines); i++)
    {
        if (lines[i].id == SAVE_MENU_CAUGHT && !FlagGet(FLAG_SYS_POKEDEX_GET))
            continue;
        AddTextPrinterParameterized3(sSaveInfoWindowId, FONT_SMALL, 2, y, grey, TEXT_SKIP_DRAW, lines[i].name);
        BufferSaveMenuText(lines[i].id, gStringVar4, TEXT_COLOR_DARK_GRAY);
        AddTextPrinterParameterized3(sSaveInfoWindowId, lines[i].id == SAVE_MENU_NAME ? FONT_NORMAL : FONT_SMALL, 60, y, grey, TEXT_SKIP_DRAW, gStringVar4);
        y += 14;
    }
    CopyWindowToVram(sSaveInfoWindowId, COPYWIN_GFX);
}
"""


def save_info(o, t: str) -> tuple[str, str | None]:
    names = {k: _words(o, o.follow(o.symbols[n][0])) for k, n in (("PLAYER", "gSaveStatName_Player"), ("BADGES", "gSaveStatName_Badges"), ("DEX", "gSaveStatName_Pokedex"), ("TIME", "gSaveStatName_Time")) if n in o.symbols}
    if len(names) != 4 or not all(names.values()):
        return t, None
    new = SAVE_INFO
    for k, w in names.items():
        new = new.replace(f"@{k}@", _esc(w))
    u, n = re.subn(r"^static void ShowSaveInfoWindow\(void\)\n\{\n.*?^\}\n", lambda m: new, t, count=1, flags=re.S | re.M)
    u, k = re.subn(r"(sSaveInfoWindowTemplate = \{\n.*?\.height = )10(,\n\s+\.paletteNum = )15", r"\g<1>9\g<2>13", u, count=1, flags=re.S)
    if not n or not k:
        return t, None
    if '#include "text_window.h"' not in u:
        u = u.replace('#include "global.h"\n', '#include "global.h"\n#include "text_window.h"\n', 1)
    return u, "what it shows when saving"


SAVE_WORDS = {"gText_ConfirmSave": "gText_WouldYouLikeToSaveTheGame", "gText_AlreadySavedFile": "gText_AlreadySaveFile_WouldLikeToOverwrite", "gText_SavingDontTurnOff": "gText_SavingDontTurnOffThePower",
              "gText_PlayerSavedGame": "gText_PlayerSavedTheGame", "gText_SaveError": "gText_SaveFailed2", "gText_DifferentSaveFile": "gText_DifferentGameFile"}


def save_words(o, tree: Path, dry_run: bool = False) -> bool:
    """What is said while saving. The expansion's names for these lines belong to other lines of FireRed's."""
    from .resolve_strings import _inc_lines
    f = Path(tree) / "data/text/save.inc"
    if not f.exists():
        return False
    t = u = f.read_text()
    for ours, theirs in SAVE_WORDS.items():
        w = _words(o, o.follow(o.symbols[theirs][0])) if theirs in o.symbols else None
        if w:
            u = re.sub(rf"(^{ours}::\n)(?:\t\.string .*\n?)+", lambda m: m[1] + "\n".join(_inc_lines(w)) + "\n", u, count=1, flags=re.M)
    if u != t and not dry_run:
        f.write_text(u)
    return u != t


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    f = Path(tree) / FILE
    if not f.exists():
        return None
    t = f.read_text()
    if "UPC: START menu as the hack has it" in t:
        return None
    from . import own_tools
    said = ["its words when saving"] if save_words(o, tree, dry_run) else []
    for step in (help_texts, arranged, lambda o, t: hidden_entries(o, t, tree), clock, save_info, lambda o, t: own_tools.page(o, t, tree, dry_run)):
        t, what = step(o, t)
        if what:
            said.append(what)
    if not dry_run and said:
        f.write_text(t.rstrip("\n") + "\n// UPC: START menu as the hack has it\n")
    return "; ".join(x for x in (grid(o, tree, dry_run), bar(o, tree, dry_run), "START menu: " + ", ".join(said) if said else None) if x) or None
