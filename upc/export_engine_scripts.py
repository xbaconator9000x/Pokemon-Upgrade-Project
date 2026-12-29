"""The scripts the engine itself starts, as the hack has them: the PC, waking up after a whiteout, the water's edge, a waterfall, an egg that
hatches, the end of a Safari game.

No map leads to these, so the export of the maps' scripts never met them, and the ports ran the expansion's: after a whiteout Ghost Grey's
healer spoke as a Pokemon Center nurse, Ash Gray's hero was welcomed home by FireRed's mother wherever he woke up, and no port's PC had
PROF. OAK's entry (the expansion has Emerald's PC). Each one that differs from FireRed's is exported with the maps' scripts, and the
expansion's label leads to it."""
from __future__ import annotations

import hashlib
import re
import struct
from pathlib import Path

from .rom import Rom

OWNER = "255.251"
# FireRed 1.0's script -> (the expansion's file, its label, how much of a difference counts: "always", "text" or "order" of commands)
SCRIPTS = {
    0x1A6955: ("data/scripts/pc.inc", "EventScript_PC", "always"),
    0x1A8D97: ("data/scripts/pkmn_center_nurse_frlg.inc", "EventScript_AfterWhiteOutHeal_Frlg", "text"),
    0x1A8DD8: ("data/event_scripts.s", "EventScript_AfterWhiteOutMomHeal", "text"),
    0x1A6AC8: ("data/scripts/surf.inc", "EventScript_UseSurf", "order"),
    0x1A6B0D: ("data/scripts/surf.inc", "EventScript_CurrentTooFast", "order"),
    0x1BE2B7: ("data/scripts/field_move_scripts.inc", "EventScript_UseWaterfall", "order"),
    0x1BE2FF: ("data/scripts/field_move_scripts.inc", "EventScript_CannotUseWaterfall", "order"),
    0x1BF546: ("data/scripts/day_care.inc", "EventScript_EggHatch", "text"),
    0x1BFBAA: ("data/scripts/safari_zone.inc", "SafariZone_EventScript_RetirePrompt", "order"),
    0x1BFBC5: ("data/scripts/safari_zone.inc", "SafariZone_EventScript_TimesUp", "order"),
    0x1BFBD7: ("data/scripts/safari_zone.inc", "SafariZone_EventScript_OutOfBalls", "order"),
    0x1BFB87: ("data/scripts/safari_zone.inc", "SafariZone_EventScript_OutOfBallsMidBattle", "order"),
}
# where FireRed 1.0's code has a script's address: a hack that wrote its own elsewhere changed these
NAMED_AT = {0x1a8d97: 0x7f5cc, 0x1a8dd8: 0x7f5ec, 0x1a6ac8: 0x6d5a0, 0x1a6b0d: 0x6d56c, 0x1be2b7: 0x6d5d4, 0x1be2ff: 0x6d5dc, 0x1bf546: 0x6d71c, 0x1bfbaa: 0xa0f48, 0x1bfbc5: 0xa0f38, 0x1bfbd7: 0xa0fb4, 0x1bfb87: 0xa0f8c}
# FireRed's own, by mark()
VANILLA = {0x1a6955: "8c8bf611de0d", 0x1a8d97: "da0d93317d1c", 0x1a8dd8: "cf7e550e21ed", 0x1a6ac8: "78bec42a8f5d", 0x1a6b0d: "87dba88783b1", 0x1be2b7: "d4dae50c8048", 0x1be2ff: "87dba88783b1", 0x1bf546: "305b120c22a3", 0x1bfbaa: "bdb7ea9e15a6", 0x1bfbc5: "3b950ba8b7ed", 0x1bfbd7: "3b950ba8b7ed", 0x1bfb87: "6282154bb3f6"}
WHITEOUT_TASK, SETUP_SCRIPT = 0x7F45C, 0x08069AE5       # Task_RushInjuredPokemonToCenter; ScriptContext_SetupScript
HOME, FROM_VARS = "home", "vars"                        # besides a heal point's number


def _word(d: bytes, o: int) -> int:
    return struct.unpack_from("<I", d, o)[0]


def _shape(rom: Rom, at: int, texts: bool, depth: int = 3, seen: set | None = None) -> list | None:
    """What the script does, whatever the addresses: its commands and the ones it leads to, with the words of its texts if `texts`."""
    from . import scripts, text
    seen = seen if seen is not None else set()
    if at in seen or depth < 0:
        return ["again"]
    seen.add(at)
    try:
        cmds, _ = scripts.decode_script(rom, at, scripts.defs_for(rom))
    except Exception:                         # noqa: BLE001 - not a script
        return None
    if not cmds:
        return None
    out, k = [], 0
    while k < len(cmds):
        c = cmds[k]
        if c["name"] == "special" and 0x187 in c["args"].values() and [x["name"] for x in cmds[k + 1:k + 3]] == ["compare_var_to_value", "goto_if"]:
            k += 3                            # "is the quest log playing?", in every script; hacks wrote over where it leads
            continue
        k += 1
        row = [c["name"]]
        for arg, v in c["args"].items():
            if not isinstance(v, int) or v >> 24 not in (8, 9) or (v & 0x1FFFFFF) >= rom.size:
                row.append(v)
            elif arg == "destination":
                if (inner := _shape(rom, v & 0x1FFFFFF, texts, depth - 1, seen)) is None:
                    return None
                row.append(inner)
            elif texts and c["name"] in ("loadword", "message"):
                row.append(text.decode(rom.data[v & 0x1FFFFFF:(v & 0x1FFFFFF) + 600]))
        out.append(row)
    return out


def mark(shape: list) -> str:
    return hashlib.sha1(repr(shape).encode()).hexdigest()[:12]


def _runs(rom: Rom, p: int) -> bool:
    return p >> 24 in (8, 9) and (p & 0x1FFFFFF) + 8 < rom.size and _shape(rom, p & 0x1FFFFFF, False, 0) is not None


def whiteout_table(rom: Rom) -> dict:
    """Unbound picks what runs after a whiteout by the heal point: {"center", "home", "vars", number: script}."""
    d = rom.data
    if struct.unpack_from("<2H", d, WHITEOUT_TASK) != (0x4900, 0x4708):       # ldr r1, [pc]; bx r1
        return {}
    f = (_word(d, WHITEOUT_TASK + 4) & 0x1FFFFFE)
    if f + 0x240 > len(d):
        return {}
    lits = [_word(d, o) for o in range(f + 3 & ~3, f + 0x240, 4)]
    if SETUP_SCRIPT not in lits:
        return {}
    for x in lits:                            # the table is a member: what the code names lies up to 0x40 bytes before it
        if x >> 24 not in (8, 9) or x & 3 or (x & 0x1FFFFFF) + 0x80 > len(d):
            continue
        for off in range(0, 0x44, 4):
            t = (x & 0x1FFFFFF) + off
            if _word(d, t) != 0x081A8DD8 or not all(_runs(rom, _word(d, t + 4 * i)) for i in range(3)):
                continue
            rows = []
            while len(rows) < 64 and _runs(rom, p := _word(d, t + 4 * len(rows))):
                rows.append(p & 0x1FFFFFF)
            center = max(rows[2:], key=rows[2:].count)
            return {"center": center, HOME: rows[0], FROM_VARS: rows[1]} | {i: p for i, p in enumerate(rows) if i > 1 and p != center}
    return {}


def read(rom: Rom) -> dict:
    """{FireRed's script: the hack's}, for the ones that say or do something else; the whiteout's rows under their names."""
    if rom.game_code != "BPRE" or rom.revision != 0 or rom.size < 0x1C0000 or rom.code_moved:
        return {}
    out: dict = {}
    for at, (_, _, how) in SCRIPTS.items():
        now = at
        if at in NAMED_AT:
            v = _word(rom.data, NAMED_AT[at])
            now = v & 0x1FFFFFF if v != 0x08000000 + at and _runs(rom, v) else at
        shape = _shape(rom, now, how != "order")
        if shape is None:
            continue
        if how == "always" or mark(shape) != VANILLA[at]:
            out[at] = now
    if table := whiteout_table(rom):
        out[0x1A8D97], out[0x1A8DD8] = table["center"], table[HOME]
        out |= {k: v for k, v in table.items() if k == FROM_VARS or isinstance(k, int)}
    return out


def pseudo_map(found: dict) -> dict:
    return {"group": 255, "num": 251, "scripts_offset": None, "events": {"objects": [], "coords": [], "warps": [],
            "bgs": [{"kind": 0, "x": i, "y": 0, "elevation": 0, "script_offset": s} for i, s in enumerate(found.values())]}}


def _flawed(tree: Path, label: str) -> str:
    """Why the script cannot stand in for the expansion's: something in it, or in what it leads to, has no counterpart here."""
    blocks: dict[str, str] = {}
    for f in [*(Path(tree) / "data/maps").glob("*/scripts.inc"), *(Path(tree) / "data/scripts").glob("upc_*.inc")]:
        parts = re.split(r"^(\w+)::[^\n]*\n", f.read_text(errors="ignore"), flags=re.M)
        blocks |= dict(zip(parts[1::2], parts[2::2]))
    todo, seen = [label], set()
    while todo:
        x = todo.pop()
        if x in seen or x not in blocks:
            continue
        seen.add(x)
        if m := re.search(r"UNMAPPED[^\n]*", blocks[x]):
            return m[0]
        todo += re.findall(r"\b(?:goto|call)(?:_if\w*)?\b[^\n]*?(\w+)[ \t]*(?:@[^\n]*)?$", blocks[x], re.M)
    return "" if label in blocks else "not written"


def _lead(tree: Path, file: str, label: str, to: str) -> bool:
    p = Path(tree) / file
    if not p.exists():
        return False
    t = p.read_text()
    new, n = re.subn(rf"^{label}::[^\n]*\n(?!\tgoto {to} )", lambda m: f"{label}::\n\tgoto {to} @ upc: the hack's own\n\tend\n\n", t, count=1, flags=re.M)
    if n:
        p.write_text(new)
    return bool(n)


PC_MENU = """// UPC: FireRed's menu: PROF. OAK's PC once there is a Pokedex, and the Hall of Fame after him
static const u8 sText_UpcOaksPC[] = _("@OAK@");

static void CreatePCMultichoice(void)
{
    const u8 *names[5];
    u32 i, count = 0, pixelWidth = 0;
    u8 windowId;

    StringExpandPlaceholders(gStringVar4, gText_PlayersPC);
    names[count++] = FlagGet(FLAG_SYS_PC_LANETTE) ? gText_BillsPc : gText_SomeonesPC;
    names[count++] = gStringVar4;
    if (FlagGet(FLAG_SYS_POKEDEX_GET) || FlagGet(FLAG_SYS_GAME_CLEAR))
        names[count++] = sText_UpcOaksPC;
    if (FlagGet(FLAG_SYS_GAME_CLEAR))
        names[count++] = gText_HallOfFame;
    names[count++] = gText_LogOff;

    for (i = 0; i < count; i++)
        pixelWidth = DisplayTextAndGetWidth(names[i], pixelWidth);
    windowId = CreateWindowFromRect(0, 0, ConvertPixelWidthToTileWidth(pixelWidth), count * 2);
    SetStandardWindowBorderStyle(windowId, FALSE);
    for (i = 0; i < count; i++)
    {
        if (i == 1)
            PrintPlayerNameOnWindow(windowId, names[i], 8, 17);
        else
            AddTextPrinterParameterized(windowId, FONT_NORMAL, names[i], 8, 1 + 16 * i, TEXT_SKIP_DRAW, NULL);
    }
    InitMenuInUpperLeftCornerNormal(windowId, count, 0);
    CopyWindowToVram(windowId, COPYWIN_FULL);
    InitMultichoiceCheckWrap(FALSE, count, windowId, MULTI_PC);
}
"""


def pc_menu(rom: Rom, tree: Path) -> bool:
    """The menu FireRed's PC script counts by: 2 is PROF. OAK's PC, which the expansion's has not."""
    from .own_menus import _esc, decode
    f = Path(tree) / "src/script_menu.c"
    if not f.exists():
        return False
    t = f.read_text()
    if "sText_UpcOaksPC" in t:
        return True
    raw = rom.data[0x417BD3:0x417BD3 + 24]
    word = decode(raw) if 0xFF in raw else None
    new, n = re.subn(r"^static void CreatePCMultichoice\(void\)\n\{.*?^\}\n", lambda m: PC_MENU.replace("@OAK@", _esc(word if word and re.search("[A-Za-z]{2}", word) else "PROF. OAK'S PC")),
                     t, count=1, flags=re.S | re.M)
    new = re.sub(r"^static const u8 \*const sPCNameStrings\[\] =\n\{.*?^\};\n+", "", new, count=1, flags=re.S | re.M)
    if n:
        f.write_text(new)
    return bool(n)


RESPAWN = "// UPC: is the place to wake up the one the scripts left in the three variables?\nbool32 UpcRespawnFromVars(void)\n{\n"


def _by_place(tree: Path, labels: dict) -> bool:
    """The hack chooses by heal point: scripts for a place kept in variables, and for some points of their own."""
    rows = {k: v for k, v in labels.items() if k == FROM_VARS or isinstance(k, int) and k not in SCRIPTS}
    fx, hl, hh = (Path(tree) / x for x in ("src/field_screen_effect.c", "src/heal_location.c", "include/heal_location.h"))
    if not rows:
        return True
    if not all(f.exists() for f in (fx, hl, hh)):
        return False
    t, h, head = fx.read_text(), hl.read_text(), hh.read_text()
    if "UpcWhiteoutScript" in t:
        return True
    at = "            DestroyTask(taskId);\n            if (gTasks[taskId].tIsPlayerHouse)\n"
    if at not in t:
        return False
    from .export_heal import VANILLA_COUNT
    # numbers are FireRed's: the first twenty follow HEAL_LOCATION_PALLET_TOWN in order
    body = "".join(f"    case {f'HEAL_LOCATION_PALLET_TOWN + {k - 1}' if k <= VANILLA_COUNT else f'HEAL_LOCATION_UPC_{k}'}:\n        return {v};\n" for k, v in rows.items() if isinstance(k, int))
    code = "".join(f"extern const u8 {v}[];\n" for v in sorted(set(rows.values())))
    code += "\n// UPC: what the hack runs at this heal point, NULL for the usual\nstatic const u8 *UpcWhiteoutScript(void)\n{\n"
    if FROM_VARS in rows:
        code += f"    if (UpcRespawnFromVars())\n        return {rows[FROM_VARS]};\n"
        h = h.rstrip("\n") + "\n\n" + RESPAWN + "    return FALSE;\n}\n"       # resolve.resolve_whiteout_vars, which knows the variables, writes the answer
        head = head.replace("#endif", "bool32 UpcRespawnFromVars(void);\n\n#endif", 1)
    if body:
        code += f"    switch (GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation))\n    {{\n{body}    }}\n"
    code += "    return NULL;\n}\n\n"
    head_at = t.index("static void Task_RushInjuredPokemonToCenter(u8 taskId)\n{")
    t = t[:head_at] + code + t[head_at:]
    t = t.replace(at, "            DestroyTask(taskId);\n            if (UpcWhiteoutScript() != NULL)\n                ScriptContext_SetupScript(UpcWhiteoutScript());\n"
                      "            else if (gTasks[taskId].tIsPlayerHouse)\n", 1)
    for inc in ("heal_location.h", "constants/heal_locations.h"):
        if f'#include "{inc}"' not in t:
            t = t.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
    fx.write_text(t)
    hl.write_text(h)
    hh.write_text(head)
    return True


def install(rom: Rom, tree: Path, plan, found: dict) -> dict:
    if not found or OWNER not in plan.maps:
        return {}
    labels = {k: plan.maps[OWNER]["root_label"].get(("bg", i)) for i, k in enumerate(found)}
    rep: dict = {"scripts": {}, "left": {}}
    fine = {}
    for k, label in labels.items():
        name = SCRIPTS[k][1] if k in SCRIPTS else f"whiteout {k}"
        why = _flawed(tree, label) if label else "not written"
        if not why and k in SCRIPTS and not (k != 0x1A6955 or pc_menu(rom, tree)):
            why = "the expansion's PC menu is not as expected"
        if not why and k in SCRIPTS and not _lead(tree, SCRIPTS[k][0], SCRIPTS[k][1], label):
            why = "the expansion has no such script"
        if why:
            rep["left"][name] = why
        else:
            rep["scripts"][name] = fine[k] = label
    if not _by_place(tree, fine):
        rep["left"]["whiteout by heal point"] = "the expansion's code is not as expected"
    return rep if rep["left"] else {"scripts": rep["scripts"]}
