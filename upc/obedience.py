"""Which Pokemon do as they are told, and up to which level.

The engine follows the newest games: a Pokemon the player caught himself disobeys too, going by the level it was met at, and each badge is worth ten levels. In
FireRed only traded ones do, and it is the second, fourth, sixth and eighth badge that count. Hacks change the levels, take the check out, or (CFRU) count the
badges. The rule is read from the ROM."""
from __future__ import annotations

import struct
from pathlib import Path

from .level_cap import _bl, _h, _w

START, CHECK, LADDER, END = 0x1D438, 0x1D484, 0x1D486, 0x1D4BE          # IsMonDisobedient: the traded check, the rungs, behind them
OTHER_TRAINER, CANCELER, BADGE1, BADGE8 = 0x08044289, 0x0801D761, 0x820, 0x827
COMMANDS = 0x15A28                                                          # where the address of the battle script commands is


def _lit(d: bytes, a: int) -> int | None:
    return _w(d, (a + 4 & ~3) + 4 * (_h(d, a) & 0xFF)) if _h(d, a) >> 11 == 9 else None


def _rungs(d: bytes, a: int, end: int) -> list[tuple[int | None, int]]:
    """(badge flag or None, level) in the order the code sets them."""
    out, flag, until = [], None, 0
    while a < end:
        h, v = _h(d, a), _lit(d, a)
        if a >= until > 0:
            flag, until = None, 0
        if v is not None and BADGE1 <= v < BADGE8:
            flag, until = v, 0
        elif h >> 8 == 0xD0 and flag:                                      # beq: not that badge
            until = a + 4 + 2 * (h & 0xFF)
        elif h >> 8 == 0x26:                                               # movs r6, #level
            out.append((flag if until else None, h & 0xFF))
        elif h & 0xFF87 == 0x4700:
            break
        a += 2
    return out


def read(d: bytes) -> dict:
    """{always: True} or {flags: [(flag, level)], base} or {count: [level by number of badges 0..7]}."""
    if d[0xAC:0xAF] == b"BPE":                                             # Emerald has FireRed's ladder
        return {"base": 10, "flags": [(0x821, 30), (0x823, 50), (0x825, 70)]}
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
                        return {"count": levels}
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


def apply(tree: Path, d: bytes, dry_run: bool = False, keep: tuple = ()) -> list[str]:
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
    r = read(d)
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
    if not dry_run:
        f.write_text(t[:a] + new + "\n" + t[b:])
        conf.write_text(c.replace(old, "#define B_OBEDIENCE_MECHANICS           GEN_3     ", 1))
    return ["obedience: " + said]
