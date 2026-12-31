"""Which Pokemon do as they are told, and up to which level.

The engine follows the newest games: a Pokemon the player caught himself disobeys too, going by the level it was met at, and each badge is worth ten levels. In
FireRed only traded ones do, and it is the second, fourth, sixth and eighth badge that count. Hacks change the levels, take the check out, or (CFRU) count the
badges. The rule is read from the ROM."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .level_cap import _bl, _h, _w

START, CHECK, LADDER, END = 0x1D438, 0x1D484, 0x1D486, 0x1D4BE          # IsMonDisobedient: the traded check, the rungs, behind them
OTHER_TRAINER, CANCELER, BADGE1, BADGE8 = 0x08044289, 0x0801D761, 0x820, 0x827
COMMANDS = 0x15A28                                                          # where the address of the battle script commands is


def _lit(d: bytes, a: int) -> int | None:
    return _w(d, (a + 4 & ~3) + 4 * (_h(d, a) & 0xFF)) if _h(d, a) >> 11 == 9 else None


def _rungs(d: bytes, a: int, end: int, badge1: int = 0x820) -> list[tuple[int | None, int]]:
    """(badge flag or None, level) in the order the code sets them."""
    out, flag, until = [], None, 0
    while a < end:
        h, v = _h(d, a), _lit(d, a)
        if a >= until > 0:
            flag, until = None, 0
        if v is not None and badge1 <= v < badge1 + 7:
            flag, until = v - badge1 + BADGE1, 0
        elif h >> 8 == 0xD0 and flag:                                      # beq: not that badge
            until = a + 4 + 2 * (h & 0xFF)
        elif h >> 8 == 0x26:                                               # movs r6, #level
            out.append((flag if until else None, h & 0xFF))
        elif h & 0xFF87 == 0x4700:
            break
        a += 2
    return out


def _limit(d: bytes) -> dict | None:
    """Radical Red: nothing above the level its bosses beaten allow does as it is told, whoever caught it."""
    from . import level_cap
    cap = level_cap.find(d)
    if not cap:
        return None
    n = len(cap["levels"])
    for f in range(0x1000000, min(len(d), 0x1400000) - 16, 2):              # push; bl count; ldr r3, =table; ldrb r0, [r3, r0]; pop
        if _h(d, f) == 0xB510 and _h(d, f + 6) >> 8 == 0x4B and _h(d, f + 8) == 0x5C18 and _h(d, f + 10) == 0xBD10 and _bl(d, f + 2) is not None:
            table = (_lit(d, f + 6) or 0) - 0x08000000
            if not 0 < table < len(d) - n or list(d[table:table + n]) != sorted(d[table:table + n]) or d[table + n - 1] != 100:
                continue
            for c in level_cap._calls_to(d, f):
                if any(_h(d, x) & 0xF8FF == 0x2864 for x in range(c + 4, c + 0x20, 2)):                  # cmp rX, #100
                    free = [v for x in range(c - 0x30, c, 2) if _h(d, x) >> 8 == 0x48 and (v := _lit(d, x)) and 0x200 < v < 0x4000]      # ldr r0, =flag
                    return {"bosses": cap["count"], "clear": cap["clear"], "levels": list(d[table:table + n]), "free": free}
    return None


def read_rse(d: bytes, start: int, badge1: int) -> dict | None:
    """Ruby, Sapphire and Emerald ask the same questions in the same order. None: the hack's routine is another one."""
    last = next((a for a in range(start, start + 0x100, 2) if _lit(d, a) == badge1 + 7 and _bl(d, a + 2) is not None), None)
    if last is None:
        return None
    if _h(d, last - 2) >> 11 == 0x1C:                                      # b instead of beq behind "is it somebody else's?"
        return {"always": True}
    rungs = _rungs(d, last + 2, last + 0x44, badge1)
    if not any(f is None for f, _ in rungs):
        return None
    return {"base": next(l for f, l in rungs if f is None), "flags": [(f, l) for f, l in rungs if f is not None]}


def read(d: bytes) -> dict:
    """{always: True} or {flags: [(flag, level)], base} or {count: [level by number of badges 0..7], traders: those of in-game trades obey} or
    {bosses: flags, clear, levels: by bosses beaten, free: flags}, a limit for every Pokemon."""
    command = _w(d, _w(d, COMMANDS) - 0x08000000)
    if command != CANCELER:                                                # a routine of the hack's own
        at = -1
        while (at := d.find(struct.pack("<I", OTHER_TRAINER), at + 1)) >= 0:
            use = next((a for a in range(max(0, at - 0x400), at, 2) if _lit(d, a) == OTHER_TRAINER), None)
            if use is None or not any(_lit(d, a) == BADGE8 for a in range(use, use + 0x40, 2)):
                continue
            for a in range(use, use + 0x100, 2):
                if _h(d, a) & 0xF8FF == 0x2807 and _bl(d, a + 6) is not None:                 # cmp rX, #7; bhi; movs r0, rX; bl to the table of distances behind it
                    table, levels = a + 10, []
                    for n in range(8):
                        to = table + 2 * struct.unpack_from("b", d, table + n)[0]
                        levels.append(_h(d, to) & 0xFF if _h(d, to) >> 11 == 4 else None)
                    if None not in levels:
                        first = next((x for x in range(use + 4, use + 0x14, 2) if _h(d, x) >> 11 == 9), None)      # a second question before the badges
                        return {"count": levels, "traders": bool(first and _bl(d, first + 2) is not None and _h(d, first + 6) == 0x2800 and _h(d, first + 8) >> 8 == 0xD1)}
        if limit := _limit(d):
            return limit
        return {"always": True}
    if _h(d, CHECK) >> 11 == 0x1C:                                         # b instead of beq
        return {"always": True}
    a, end = LADDER, END
    for i in range(LADDER, END, 2):                                        # ldr rX, =somewhere; bx/mov pc
        v = _lit(d, i)
        if v is not None and v & 1 and 0x08000000 < v < 0x08000000 + len(d) and _h(d, i + 2) & 0xFF87 == 0x4700:
            a, end = v - 0x08000001, v - 0x08000001 + 0x80
            break
    rungs = _rungs(d, a, end)
    base = next((l for f, l in rungs if f is None), 10)
    return {"base": base, "flags": [(f, l) for f, l in rungs if f is not None]}


def apply(tree: Path, d: bytes, dry_run: bool = False, keep: tuple = (), start: int | None = None) -> list[str]:
    """`start`: where Ruby, Sapphire or Emerald has its IsMonDisobedient."""
    if "B_OBEDIENCE_MECHANICS" in keep:
        return []
    f, conf = tree / "src/battle_util.c", tree / "include/config/battle.h"
    if not f.exists() or not conf.exists():
        return []
    t, c = f.read_text(), conf.read_text()
    head, tail = "    obedienceLevel = 10;\n", "    if (B_OBEDIENCE_MECHANICS >= GEN_8\n"
    old = "#define B_OBEDIENCE_MECHANICS           GEN_LATEST"
    if "upc: whom the hack" in t:
        return []
    if t.count(head) != 1 or t.count(tail) != 1 or c.count(old) != 1:
        return ["obedience: the engine's code is not in the expected shape, left alone"]
    if start is not None:
        r = read_rse(d, start, 0x867 if d[0xAC:0xAF] == b"BPE" else 0x807)
        if r is None:
            return ["obedience: the hack has a routine of its own, left as the engine's"]
    else:
        r = read(d)
    if "bosses" in r:
        from .export_rules import flag_const
        name = lambda v: flag_const(tree, v)
        ask = "    if (B_OBEDIENCE_MECHANICS < GEN_8 && !IsOtherTrainer("
        if t.count(ask) != 1:
            return ["obedience: the engine's code is not in the expected shape, left alone"]
        new = ("    { // upc: whom the hack lets disobey: everything over the level its beaten bosses allow\n"
               f"        static const u16 sUpcBosses[] = {{{', '.join(map(name, r['bosses']))}}};\n        static const u8 sUpcLevels[] = {{{', '.join(map(str, r['levels']))}}};\n"
               "        u32 i, beaten = 0;\n\n        for (i = 0; i < ARRAY_COUNT(sUpcBosses); i++)\n            beaten += FlagGet(sUpcBosses[i]) != 0;\n"
               + (f"        if (FlagGet({name(r['clear'][0])}))\n            beaten = {r['clear'][1]};\n" if r["clear"] else "")
               + f"        if (gBattleMons[gBattlerAttacker].level <= sUpcLevels[beaten]{''.join(f' || FlagGet({name(v)})' for v in r['free'])})\n            return OBEYS;\n"
               "        return DISOBEYS_LOAFS;\n    }\n\n")
        if not dry_run:
            f.write_text(t.replace(ask, new + ask, 1))
        return [f"obedience: nothing over level {r['levels'][0]} to {r['levels'][-2]} obeys, one step for each of {len(r['bosses'])} bosses"]
    if r.get("always"):
        new, said = "    return OBEYS; // upc: whom the hack lets disobey: nobody\n\n    obedienceLevel = 10;\n", "every Pokemon obeys, as in the hack"
    elif "count" in r:
        new = ("    { // upc: whom the hack lets disobey: traded ones, by the number of badges\n        static const u8 sUpcLevels[] = {" + ", ".join(map(str, r["count"])) + "};\n        u32 badge, badges = 0;\n\n"
               "        for (badge = FLAG_BADGE01_GET; badge <= FLAG_BADGE08_GET; badge++)\n            badges += FlagGet(badge) != 0;\n"
               "        obedienceLevel = sUpcLevels[min(badges, ARRAY_COUNT(sUpcLevels) - 1)];\n    }\n")
        said = "traded Pokemon only, up to level " + ", ".join(map(str, r["count"])) + " with 0 to 7 badges"
    else:
        new = f"    obedienceLevel = {r['base']}; // upc: whom the hack lets disobey: traded ones\n\n" + "".join(
            f"    if (FlagGet(FLAG_BADGE{x - BADGE1 + 1:02}_GET))\n        obedienceLevel = {l};\n" for x, l in r["flags"])
        said = f"traded Pokemon only, up to level {r['base']}" + "".join(f", {l} with badge {x - BADGE1 + 1}" for x, l in r["flags"])
    a, b = t.index(head), t.index(tail)
    trade = tree / "src/trade.c"
    if r.get("traders") and trade.exists() and "static void CreateInGameTradePokemonInternal(" in (tr := trade.read_text()):
        new = "    if (UpcIsInGameTradeMon(&GetBattlerParty(gBattlerAttacker)[gBattlerPartyIndexes[gBattlerAttacker]]))\n        return OBEYS; // upc: what a trader in the game gave\n\n" + new
        body = ("// upc: did somebody in the game trade this one?\nbool32 UpcIsInGameTradeMon(struct Pokemon *mon)\n{\n    u32 i, id = GetMonData(mon, MON_DATA_OT_ID);\n    u8 name[PLAYER_NAME_LENGTH + 1];\n\n"
                "    GetMonData(mon, MON_DATA_OT_NAME, name);\n    for (i = 0; i < ARRAY_COUNT(sIngameTrades); i++)\n    {\n        if (sIngameTrades[i].otId == id && !StringCompare(sIngameTrades[i].otName, name))\n            return TRUE;\n    }\n    return FALSE;\n}\n\n")
        if not dry_run:
            tr = re.sub(r"^static void CreateInGameTradePokemonInternal\([^;{]*\)\n\{", lambda m: body + m[0], tr, count=1, flags=re.M)
            trade.write_text(tr)
            h = tree / "include/trade.h"
            h.write_text(h.read_text().replace("#endif", "bool32 UpcIsInGameTradeMon(struct Pokemon *mon);\n\n#endif", 1))
            if '#include "trade.h"' not in t:
                t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "trade.h"\n', 1)
                a, b = t.index(head), t.index(tail)
        said += "; those of traders in the game always obey"
    if not dry_run:
        f.write_text(t[:a] + new + "\n" + t[b:])
        conf.write_text(c.replace(old, "#define B_OBEDIENCE_MECHANICS           GEN_3     ", 1))
    return ["obedience: " + said]
