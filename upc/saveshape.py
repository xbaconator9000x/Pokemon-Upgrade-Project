"""How a FireRed hack lays out its save, asked of the ROM itself: the table that cuts the save blocks into sectors, the memory some engines tuck
into the unused ends of sectors and into sectors 30 and 31, and - by running the game's own small routines (thumb.py) - where each variable,
flag, bag pocket, the Coins and the Pokedex marks live. The save converter then only has to put the old memory back together and look there."""
from __future__ import annotations

import re
import struct

from .thumb import Gave, Thumb

SB2, SB1, PC = 0x02024588, 0x0202552C, 0x02029314
POINTERS = {0x03005008: SB1, 0x0300500C: SB2, 0x03005010: PC}
LAYOUT_AT, LAYOUT_USED = 0x3FEC94, 0xDA23C          # sSaveSlotLayout, and the word in CheckSaveFile's neighbour that points at it
TUCKED = (0xF24, 0xD98, 0x450)                       # where the blocks end in sectors 0, 4 and 13 when a sector holds 0xFF0 bytes
TUCKED_KNOWN = 0x0203B174                            # Complete FireRed Upgrade and JPAN's save block
SCRATCH = 0x0203F800
POCKET_LIMITS = (600, 100, 100, 200, 200)


def _memory_words(d: bytes) -> dict[int, list[int]]:
    """Every word of the ROM that is an address in the last pages of the work RAM, with its places."""
    out: dict[int, list[int]] = {}
    for m in re.finditer(rb"[\x80-\xff]\x03\x02", d):
        i = m.start() - 1
        if not i & 3:
            out.setdefault(int.from_bytes(d[i:i + 4], "little"), []).append(i)
    return out


def _near(a: list[int], b: list[int], n: int = 0x200) -> bool:
    return any(abs(x - y) < n for x in a for y in b)


def sectors(d: bytes) -> list[list[int]]:
    """[memory, size] of each of the 14 sectors of a save."""
    at = struct.unpack_from("<I", d, LAYOUT_USED)[0] - 0x08000000
    if not 0 < at < len(d) - 56:
        at = LAYOUT_AT
    t = struct.unpack_from("<28H", d, at)
    base = [SB2] + [SB1] * 4 + [PC] * 9
    rows = [[base[i] + t[2 * i], t[2 * i + 1]] for i in range(14)]
    if t[0] or not all(0 < s <= 0xFF0 for _, s in rows):
        raise ValueError("the table of save sectors is not where FireRed has it")
    return rows


def tucked(words: dict[int, list[int]], rows: list[list[int]]) -> list[list[int]]:
    """[sector id, offset in it, memory, size] of what is kept in the ends of sectors 0, 4 and 13, and in sectors 30 and 31."""
    out = []
    if (rows[0][1], rows[4][1], rows[13][1]) == TUCKED:
        sizes = [0xFF0 - x for x in TUCKED]
        base = None
        for p in sorted(words):
            if _near(words[p], words.get(p + sizes[0], [])) and _near(words[p], words.get(p + sizes[0] + sizes[1], [])):
                base = p
                break
        for p in sorted(words):                              # JPAN's own version copies downwards and keeps the last word of each part
            if base is None and _near(words[p], words.get(p + sizes[1], [])) and _near(words[p], words.get(p + sizes[1] + sizes[2], [])):
                base = p + 4 - sizes[0]
        if base is None and len(words.get(TUCKED_KNOWN, [])) > 2:
            base = TUCKED_KNOWN
        if base:
            for sid, at, n in zip((0, 4, 13), TUCKED, sizes):
                out.append([sid, at, base, n])
                base += n
    for p in sorted(words):
        if rows[1][1] == 0xFF0 and _near(words[p], words.get(p + 0xFF0, []), 0x40):
            out += [[30, 0, p, 0xFF0], [31, 0, p + 0xFF0, 0xFF0]]
            break
    return out


def boxes(d: bytes) -> list[int]:
    """The memory of each box, in a game with boxes of packed 58 byte Pokemon."""
    i = d.find(struct.pack("<3I", *(PC + 4 + 30 * 58 * k for k in range(3))))
    out = []
    while i > 0 and 0x02020000 <= (p := struct.unpack_from("<I", d, i + 4 * len(out))[0]) < 0x02040000 and len(out) < 40 and p != PC + 0x8344:
        out.append(p)
    return out


def read(rom, where: dict[str, int], var_ids: list[int], flag_bytes: list[int]) -> dict:
    """`where`: the routines by name. Anything the ROM does not tell is left out, and the converter then does as for FireRed."""
    d = bytes(rom.data)
    rows, words = sectors(d), _memory_words(d)
    out: dict = {"sectors": rows, "tucked": tucked(words, rows)}

    def run(name: str, *args: int, mem: dict | None = None) -> tuple[int, Thumb] | None:
        if name not in where:
            return None
        t = Thumb(d, POINTERS | (mem or {}))
        try:
            return t.call(where[name], *args), t
        except Gave:
            return None
    ewram = lambda a: 0x02000000 <= a < 0x02040000
    out["vars"] = {str(i): g[0] for i in var_ids if (g := run("GetVarPointer", i)) and ewram(g[0])}
    out["flags"] = {str(b): g[0] for b in flag_bytes if (g := run("GetFlagAddr", 8 * b)) and ewram(g[0])}
    if g := run("SetBagPocketsPointers"):
        pockets = [(g[1].read(0x0203988C + 8 * i, 4), g[1].read(0x0203988C + 8 * i + 4, 1)) for i in range(5)]
        if all(ewram(a) and n for a, n in pockets):
            row = []
            for i, (a, n) in enumerate(pockets):             # a pocket of more than 255 places has them counted modulo 256
                gap = min((b - a for b, _ in pockets if b > a), default=0)
                while n + 256 <= POCKET_LIMITS[i] and gap >= 4 * (n + 256):
                    n += 256
                row.append([a, n])
            out["bag"] = row
            q = run("GetBagItemQuantity", SCRATCH, mem={SCRATCH: 7, SB2 + 0xF20: 0x12345678})
            out["bag_plain"] = bool(q and q[0] == 7)
    if (g := run("GetCoins")) and (far := [a for a in g[1].reads if PC <= a < 0x02040000]):
        out["coins"] = min(far)
    seen, own = [], []
    for what, lst in ((2, seen), (3, own)):
        for n in (1, 385):
            if g := run("GetSetPokedexFlag", n, what):
                lst.append(sorted(a for a, v in g[1].mem.items() if v and ewram(a) and a < SCRATCH and a not in POINTERS))
        if len(lst) == 2 and lst[0] and lst[1] and lst[1][0] == lst[0][0] + 48:
            out["seen" if what == 2 else "caught"] = lst[0][0]
    # Pokemon whose data is neither shuffled nor encrypted: write a species and see where it lands
    m = SCRATCH
    g = run("SetBoxMonData", m, 11, m + 0x100, mem={m: 6, m + 4: 0x11223344, m + 0x10: 0x02020000, m + 0x100: 0x0101})
    out["plain"] = bool(g and g[1].read(m + 0x20, 2) == 0x0101)
    if b := boxes(d):
        out["boxes"], out["plain"] = b, True
        if 0x0203C75C in words:
            out["dexnav"] = 0x0203C75C
    return out
