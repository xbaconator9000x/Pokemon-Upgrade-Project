"""A level cap that goes up with the player's victories (Radical Red).

The hack counts the flags of its bosses, looks the count up in a table of levels that ends in 100, and one or two more flags pick another table or add a few
levels. A second routine asks whether a Pokemon still gains experience: not at the cap, and not while certain flags are set. Both are read from the code."""
from __future__ import annotations

import re
import struct
from pathlib import Path

FLAG_GET = 0x0806E6D1


def _w(d: bytes, a: int) -> int:
    return int.from_bytes(d[a:a + 4], "little")


def _h(d: bytes, a: int) -> int:
    return int.from_bytes(d[a:a + 2], "little")


def _bl(d: bytes, a: int) -> int | None:
    """Where the bl at a goes."""
    x, y = _h(d, a), _h(d, a + 2)
    if x & 0xF800 != 0xF000 or y & 0xF800 != 0xF800:
        return None
    n = (x & 0x7FF) << 12 | (y & 0x7FF) << 1
    return a + 4 + (n - (1 << 23) if n & 0x400000 else n)


def _steps(d: bytes, a: int, size: int = 0x180) -> list[tuple[int, int | None, int]]:
    """(place of each call, the number in r0 if it is known, place of the call before) up to the routine's end."""
    out, r0, i, last, far = [], None, a, a, a
    while i < a + size:
        h = _h(d, i)
        if h >> 12 == 0xD and h >> 8 & 15 < 14 and h & 0x80 == 0:      # a branch ahead: there is more after a return before that place
            far = max(far, i + 4 + 2 * (h & 0xFF))
        if h >> 8 == 0x20:
            r0 = h & 0xFF
        elif h >> 11 == 9 and h >> 8 & 7 == 0:
            r0 = _w(d, (i + 4 & ~3) + 4 * (h & 0xFF))
        elif h & 0xF83F == 0 and r0 is not None:            # lsls r0, r0, #n
            r0 <<= h >> 6 & 31
        elif h >> 8 == 0x30 and r0 is not None:
            r0 += h & 0xFF
        elif _bl(d, i) is not None:
            out.append((i, r0, last))
            last, r0, i = i, None, i + 4
            continue
        elif (h >> 8 == 0xBD or h == 0x4770) and i >= far:
            break
        i += 2
    return out


def _flags(d: bytes, a: int) -> list[tuple[int, int]]:
    return [(at, v) for at, v, _ in _steps(d, a) if v is not None and 0 < v < 0x4000]


def _uses_flags(d: bytes, a: int, size: int) -> bool:
    return any(_w(d, p) == FLAG_GET for p in range(a & ~3, a + size, 4))


def _calls_to(d: bytes, t: int) -> list[int]:
    lo, hi = max(t - 0x3F0000 & ~1, 0), min(len(d) - 4, t + 0x3F0000)
    heads = struct.unpack_from(f"<{(hi - lo) // 2}H", d, lo)
    return [lo + 2 * i for i, h in enumerate(heads[:-1]) if h & 0xF800 == 0xF000 and _bl(d, lo + 2 * i) == t]


def find(d: bytes, base: bytes | None = None) -> dict | None:
    """{"count": flags, "clear": (flag, count) or None, "levels", "other": (flag, levels) or None, "more": (flag, n) or None, "blocked": flags}"""
    best = None
    words = struct.unpack(f"<{len(d) // 4}I", d[:len(d) // 4 * 4])
    for i, w in enumerate(words):
        t = w - 0x08000000
        if not 0x700000 < t < len(d) - 32 or not 5 <= d[t] <= 40:
            continue
        end = d.find(b"\x64", t, t + 32)
        if end - t < 7 or any(d[k] >= d[k + 1] for k in range(t, end)) or base is not None and d[t:end] == base[t:end]:
            continue
        # the routine that has the table's address in its literals: push, bl count, ldr r3, =table
        for p in range(4 * i - 0x80, 4 * i, 2):
            if p < 0 or _h(d, p) >> 8 != 0xB5 or (count := _bl(d, p + 2)) is None or not 0 < count < len(d) - 0x200:
                continue
            ld = _h(d, p + 6)
            if ld >> 11 != 9 or (p + 10 & ~3) + 4 * (ld & 0xFF) != 4 * i or not _uses_flags(d, p, 0x80) or not _uses_flags(d, count, 0x180):
                continue
            g = _read(d, p, count, t, end - t + 1)
            if g and (best is None or len(g["blocked"]) > len(best["blocked"])):
                best = g
    return best


def _read(d: bytes, p: int, count: int, table: int, n: int) -> dict | None:
    flags = _flags(d, count)
    clear = None
    if flags:                                               # `movs r4, #n; cmp r0, #0; bne end` after the first: the game is won
        a = flags[0][0] + 4
        if _h(d, a) >> 8 == 0x24 and _h(d, a + 2) == 0x2800 and _h(d, a + 4) >> 8 == 0xD1:
            clear = (flags[0][1], d[a])
            flags = flags[1:]
    if len(flags) + (clear is not None) != n - 1:
        return None
    g = {"count": [v for _, v in flags], "clear": clear, "levels": list(d[table:table + n]), "other": None, "more": None, "blocked": []}
    for at, v in _flags(d, p):
        code = [_h(d, x) for x in range(at + 4, at + 0x18, 2)]
        for k, h in enumerate(code[:9]):
            if h >> 11 == 9 or h >> 9 == 0x0E and h >> 6 & 7:           # ldr rN, =table   adds rN, rM, #k
                if h >> 11 == 9:
                    x = _w(d, (at + 4 + 2 * k + 4 & ~3) + 4 * (h & 0xFF)) - 0x08000000
                    if 0 < x < len(d) - n and d[x + n - 1] == 100 and g["other"] is None:
                        g["other"] = (v, list(d[x:x + n]))
                elif g["more"] is None:
                    g["more"] = (v, h >> 6 & 7)
                break
    # who asks for the cap to decide on experience: flags, then `cmp; adcs r4, r4`
    for c in _calls_to(d, p):
        if any(_h(d, x) == 0x4164 for x in range(c + 4, c + 10, 2)):
            start = next((x for x in range(c, c - 0x60, -2) if _h(d, x) >> 8 == 0xB5), None)
            if start is not None:
                g["blocked"] = [v for at, v in _flags(d, start) if at < c]
                g["asked"] = True
    return g if g.get("asked") else None


def apply(hack: bytes, base: bytes, tree: Path, dry_run: bool = False) -> str | None:
    from .export_rules import flag_const
    tree = Path(tree)
    src, conf = tree / "src/caps.c", tree / "include/config/caps.h"
    if not src.exists() or not conf.exists() or "UPC: the hack's level cap" in (t := src.read_text()) or (g := find(hack, base)) is None:
        return None
    name = lambda v: flag_const(tree, v)
    row = lambda x: "{ " + ", ".join(map(str, x)) + " }"
    body = ("u32 GetCurrentLevelCap(void)\n{\n    // UPC: the hack's level cap goes up with every boss beaten\n"
            f"    static const u16 sBosses[] = {{ {', '.join(name(v) for v in g['count'])} }};\n    static const u8 sLevels[] = {row(g['levels'])};\n"
            + (f"    static const u8 sOtherLevels[] = {row(g['other'][1])};\n" if g["other"] else "") + "    u32 i, beaten = 0, level;\n\n"
            "    for (i = 0; i < ARRAY_COUNT(sBosses); i++)\n        beaten += FlagGet(sBosses[i]) != 0;\n"
            + (f"    if (FlagGet({name(g['clear'][0])}))\n        beaten = {g['clear'][1]};\n" if g["clear"] else "")
            + (f"    if (FlagGet({name(g['other'][0])}))\n        return sOtherLevels[beaten];\n" if g["other"] else "") + "    level = sLevels[beaten];\n"
            + (f"    if (FlagGet({name(g['more'][0])}))\n        level = min(level + {g['more'][1]}, MAX_LEVEL);\n" if g["more"] else "") + "    return level;\n}\n")
    t, n = re.subn(r"^u32 GetCurrentLevelCap\(void\)\n\{.*?^\}\n", lambda _m: body, t, count=1, flags=re.M | re.S)
    if g["blocked"]:
        t, m = re.subn(r"(    u32 currentLevelCap = GetCurrentLevelCap\(\);\n\n)", lambda x: x[1] + "    if (" + " || ".join(f"FlagGet({name(v)})" for v in g["blocked"]) + ") // UPC: nobody learns anything then\n        return 0;\n", t, count=1)
        n += m - 1
    h = conf.read_text()
    for k, v in (("B_EXP_CAP_TYPE", "EXP_CAP_HARD"), ("B_LEVEL_CAP_TYPE", "LEVEL_CAP_FLAG_LIST"), ("B_RARE_CANDY_CAP", "TRUE")):
        h, m = re.subn(rf"^(#define {k}\s+)\S+", lambda x: x[1] + v, h, count=1, flags=re.M)
        n += m
    fight = tree / "src/battle_script_commands.c"
    b, m = re.subn(r"^( +)(?=if \(IsTradedMon\(&gParties\[B_TRAINER_PLAYER\]\[\*expMonId\]\)\)\n +\{\n +stringId = STRINGID_ABOOSTED)",
                   lambda x: f"{x[1]}if (gBattleStruct->battlerExpReward == 0 && wasSentOut) // UPC: the hack gives one point even at its level cap\n"
                             f"{x[1]}    gBattleStruct->battlerExpReward = 1;\n\n{x[1]}", fight.read_text(), count=1, flags=re.M)
    if n != 4 or m != 1:
        raise ValueError("level cap: the tree's cap code is not as expected")
    if not dry_run:
        src.write_text(t)
        conf.write_text(h)
        fight.write_text(b)
    return f"level cap: {g['levels'][0]} to {g['levels'][-2]}, one step for each of {len(g['count'])} bosses" + (", with a second list behind a flag" if g["other"] else "")
