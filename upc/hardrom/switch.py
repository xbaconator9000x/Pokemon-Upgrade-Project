"""Normal and Hard in one ROM: a line on the game's own options screen, and a question when a new game starts.

The Hard trainers are a second table. Every routine that reads the table of trainers is copied twice, once with the old table's address and
once with the new one's, and its old place gets a jump to a few instructions that look at the option and go to one or the other.

The line is the one for the button mode (HELP, LR, L=A), and what it sets is a byte the save has already: Off is 0 and On is 1. The rest of the
game is told that the buttons are on LR, always: no help screen on L and R, and no L=A. Where that line can't be had, the one for the battle style
(Shift, Set) does it."""

from __future__ import annotations

import re
import struct
from collections import Counter

from .. import text
from .common import name_at, ptr, u16, u32

BASE = 0x08000000
BUTTONS, OPTIONS, STYLE_BIT, OWN_BIT = 0x13, 0x15, 2, 0x80         # places in the save block; the same in every one of these games


class NoSwitch(Exception):
    """This game can't have the switch; the message is for the person."""


# ---- where the save is -------------------------------------------------------------------------------------------------------------

def save_block(d: bytes) -> int:
    """gSaveBlock2Ptr: the address that code loads, follows, and then reads the player's gender (byte 8) or the options behind."""
    votes = Counter()
    for m in re.finditer(rb"(?=([\x00-\xff][\x48-\x4f](?:[\x00-\xff]{2})?[\x00-\x3f]\x68(?:[\x00-\xff]{2})?[\x00-\x3f][\x7a\x7d]))", d):
        o, s = m.start(), m[1]
        if o & 1:
            continue
        rd = s[1] & 7
        k = 2 if s[3] == 0x68 and s[2] >> 3 == rd else 4
        if k + 1 >= len(s) or s[k + 1] != 0x68 or s[k] >> 3 != rd:
            continue
        rb, last = s[k] & 7, u16(s, len(s) - 2)
        if last >> 3 & 7 != rb or last >> 6 & 31 not in (8, OPTIONS):
            continue
        w = (o + 4 & ~3) + 4 * s[0]
        v = u32(d, w) if w + 4 <= len(d) else 0
        if v >> 24 in (2, 3) and not v & 3:
            votes[v] += 3 if last >> 6 & 31 == OPTIONS else 1
    top = votes.most_common(2)
    if not top or top[0][1] < 6 or len(top) > 1 and top[1][1] * 2 > top[0][1]:
        raise NoSwitch("the place of the options in the save couldn't be found")
    return top[0][0]


# ---- the words on the options screen -------------------------------------------------------------------------------------------------

_CODES = rb"(?:\xfc(?:[\x01\x02\x03\x05\x06\x08\x0d\x0e\x11-\x14]|\x04[\x00-\xff]{2})[\x00-\xff]){0,3}"


def _whole(d: bytes, word: str) -> list:
    """(start, colour codes before it, places that point at it) of every text that is this word and that something points at."""
    out = []
    for m in re.finditer(rb"(" + _CODES + rb")" + re.escape(text.encode(word)), d):
        refs, w, i = [], struct.pack("<I", BASE + m.start()), 0
        while (i := d.find(w, i)) >= 0:
            if not i & 3:
                refs.append(i)
            i += 1
        if refs:
            out.append((m.start(), m[1], refs))
    return out


def style_line(d: bytes) -> dict:
    """The line for the battle style: {words: [(places that point at the old text, the new text)], over: [(place, bytes to write there)]}"""
    for style, shift, set_, new in (("BATTLE STYLE", "SHIFT", "SET", ("HARD MODE", "OFF", "ON")), ("Battle Style", "Shift", "Set", ("Hard Mode", "Off", "On")),
                                    ("Battle style", "Shift", "Set", ("Hard mode", "Off", "On"))):
        titles = _whole(d, style)
        if not titles:
            continue
        head = [(r, c + text.encode(new[0])) for _, c, r in titles]
        a, b = _whole(d, shift), _whole(d, set_)
        pairs = sorted((abs(x - y), i, j) for i, (_, _, r) in enumerate(a) for j, (_, _, q) in enumerate(b) for x in r for y in q)
        if pairs and pairs[0][0] <= 0x100:
            i, j = pairs[0][1:]
            return {"line": "style", "words": head + [(a[i][2], a[i][1] + text.encode(new[1])), (b[j][2], b[j][1] + text.encode(new[2]))], "over": []}
        # newer builds reach the two through the text before them: nothing to point elsewhere, but the new words are shorter
        two = list(re.finditer(rb"(" + _CODES[:-5] + rb"{2})" + re.escape(text.encode(shift)) + rb"\0{0,3}(" + _CODES[:-5] + rb"{2})" + re.escape(text.encode(set_)), d))
        if len(two) == 1:
            m = two[0]
            return {"line": "style", "words": head, "over": [(m.end(1), text.encode(new[1])), (m.end(2), text.encode(new[2]))]}
    raise NoSwitch("its options screen has no Button Mode or Battle Style line to use")


def _two_choices(d: bytes) -> list | None:
    """What makes the button mode have two choices instead of three: [(place, bytes)]"""
    # FireRed counts them in a table: text speed, battle scene, battle style, sound, buttons, frame, and what a hack adds. A hack with a menu
    # of its own leaves the old one behind
    counts = [m.start() for m in re.finditer(rb"\x03\0\x02\0\x02\0\x02\0\x03\0[\x02-\x40]\0", d) if not m.start() & 1 and pointed(d, m.start())]
    if 0 < len(counts) < 4:
        return [(o + 8, b"\2") for o in counts]
    # Emerald has a routine for each line; the ones for the text speed and the buttons are the same, in this order
    for shape in _THREE:
        found = list(re.finditer(shape, d, re.S))
        if len(found) == 2 and found[1].start() - found[0].start() < 0x1000:
            m = found[1]
            return [(m.start("last"), bytes([m["last"][0] - 1])), (m.start("wrap"), bytes([m["wrap"][0] - 1]))]
    return _in_one(d)


# "right: up to 1, one more, else back to 0; left: down to 0, else 2", as the compilers write it: Emerald's own, and the expansion's up to 1.7 or so
_THREE = [rb"\x00\xb5\x00\x06\x03\x0e.\x4a\xd1\x8d\x10\x20\x08\x40\x00\x28.\xd0(?P<last>\x01)\x2b.\xd8.{0,60}?\x20\x20\x08\x40\x00\x28.\xd0\x00\x2b.\xd0.{0,20}?(?P<wrap>\x02)\x23"]


def _in_one(d: bytes) -> list | None:
    """The same in the expansion, where the compiler has made the lines' routines part of one (and may leave the old ones there, unused). The
    buttons are the sixth of the menu's numbers, 18 bytes into the task, and the text speed the second, 10 bytes in: that tells them apart."""
    def keeps(o):                                        # goes on, through one jump, to store at 18
        for _ in range(16):
            h = u16(d, o)
            if h & 0xFFC0 == 0x8240:
                return True
            if h & 0xFFC0 == 0x8140:
                return False
            o = o + 4 + 2 * ((h & 0x7FF) - 2 * (h & 0x400)) if h >> 11 == 0x1C else o + 2
        return False
    # left, at 0: adds r3, #39; muls r3, ..; r0 = 2; adds r3, ..; strh r0, [r3, #18]
    wrap = [m for shape in (rb"(?P<two>\x02)\x20[\x00-\x3f]\x70\x27\x33[\x40-\x7f]\x43.[\x18\x19][\x40-\x7f]\x82",
                            rb"\x27\x33[\x40-\x7f]\x43(?P<two>\x02)\x20.[\x18\x19][\x40-\x7f]\x82") for m in re.finditer(shape, d, re.S)]
    if len(wrap) != 1:
        return None
    o = wrap[0].start("two")
    lo = max(0, o - 0x800)
    # right: past 1?
    last = [lo + m.start() for m in re.finditer(rb"\x01[\x28-\x2f](?:\x00\xd8.\xe0|.\xd9)", d[lo:o + 0x200], re.S) if not (lo + m.start()) & 1]
    last = [x for x in last if keeps(x + 4)]
    if len(last) != 1:
        return None
    # right and left at once, past 1: r.. = 2, r.. = 2
    both = set()
    for x in range(last[0] + 4, last[0] + 28, 2):
        for y in [x] + ([x + 4 + 2 * (d[x] - 2 * (d[x] & 0x80))] if d[x + 1] == 0xD1 else []):
            if d[y] == d[y + 2] == 2 and d[y + 1] >> 3 == d[y + 3] >> 3 == 4:
                both.add(y)
    if len(both) != 1:
        return None
    y = both.pop()
    return [(last[0], b"\0"), (o, b"\1"), (y, b"\1"), (y + 2, b"\1")]


def button_line(d: bytes) -> dict | None:
    """The same for the button mode, or None."""
    fewer = _two_choices(d)
    if fewer is None:
        return None
    for title, style_too, new in (("BUTTON MODE", "BATTLE STYLE", ("HARD MODE", "OFF", "ON")), ("Button Mode", "Battle Style", ("Hard Mode", "Off", "On")),
                                  ("Button mode", "Battle style", ("Hard mode", "Off", "On"))):
        titles = _whole(d, title)
        if not titles:
            continue
        head = [(r, c + text.encode(new[0])) for _, c, r in titles]
        lr = {r: c for _, c, refs in _whole(d, "LR") for r in refs}
        style = [r for _, _, refs in _whole(d, style_too) for r in refs]
        if sum(len(r) for r, _ in head) < len(style):    # a menu of the hack's own, without this line
            return None
        rows = [r - 8 for _, _, refs in _whole(d, "L=A") for r in refs if r - 4 in lr and name_at(d, ptr(d, r - 8), 12)]
        if rows:                                         # FireRed: a table of the three
            if len(fewer) < len(rows):
                return None
            return {"line": "button", "words": head + [(rows, text.encode(new[1])), ([r + 4 for r in rows], text.encode(new[2]))], "over": fewer}
        col = rb"(" + _CODES[:-5] + rb"{2})"             # Emerald: near one another, each with its colours
        last = list(re.finditer(col + re.escape(text.encode("L=A")), d))
        if len(last) != 1:
            return None
        lo = max(0, last[0].start() - 64)
        part, m = d[lo:last[0].end() + 64], last[0]
        a = [x for w in ("NORMAL", "Normal") for x in re.finditer(col + re.escape(text.encode(w)), part)]
        b = list(re.finditer(col + re.escape(text.encode("LR")), part))
        if len(a) == len(b) == 1:
            return {"line": "button", "words": head, "over": fewer + [(lo + a[0].end(1), text.encode(new[1])), (lo + b[0].end(1), text.encode(new[2])), (m.end(1), b"\xff")]}
    return None


def _button_tests(d: bytes, block: int) -> list:
    """Every `ldrb rd, [save, #buttons]` that a comparison follows: these ask what the buttons do. (The options screen's own only carry it.)"""
    out, w, i = set(), struct.pack("<I", block), 0
    while (i := d.find(w, i)) >= 0:
        for q in _loads(d, i) if not i & 3 else ():
            at, base = d[q + 1] & 7, None
            for o in range(q + 2, q + 26, 2):
                h = u16(d, o)
                if h & 0xFFC0 == 0x6800 and h >> 3 & 7 == at:
                    base = h & 7
                elif base is not None and h & 0xFFF8 == 0x7800 | BUTTONS << 6 | base << 3:
                    rd = h & 7
                    if any(u16(d, o + k) >> 8 == 0x28 | rd for k in (2, 4, 6)):
                        out.add((o, rd))
                    break
                elif h >> 12 == 0xD or h >> 11 in (0x1C, 0x1E) or h >> 8 == 0x47:
                    if h >> 11 != 0x1E and h >> 12 != 0xD:
                        break
        i += 1
    return sorted(out)


# ---- the question at the start --------------------------------------------------------------------------------------------------------

# WarpToPlayersRoom and WarpToTruck: the map a new game starts on, as numbers in the code
_FIRST = [rb"\x00\xb5\x81\xb0\x01\x22\x52\x42.\x20\x00\x90(?P<group>.)\x20(?P<map>.)\x21.\x23", rb"\x00\xb5\x81\xb0\x01\x23\x5b\x42\x00\x93(?P<group>.)\x20(?P<map>.)\x21\x1a\x1c",
          # the expansion: movs r2, #1; negs r2, r2; movs r3, r2; then the numbers, in either order
          rb"\x01\x22\x52\x42\x13\x00\x00\x92(?P<map>.)\x21(?P<group>.)\x20", rb"\x01\x22\x52\x42\x13\x00(?P<map>.)\x21\x00\x92(?P<group>.)\x20"]
DONE, FLAG = 0x400F, 0x03007FFA                      # a variable that is 0 again on every map; a byte only a reset looks at


def first_map(d: bytes) -> tuple[int, int] | None:
    hits = [m for shape in _FIRST for m in re.finditer(shape, d, re.S)]
    found = {(m["group"][0], m["map"][0]) for m in hits}
    if len(found) > 1:                                   # the one that does nothing else: two calls, and back
        found = {(m["group"][0], m["map"][0]) for m in hits if re.match(rb".[\xf0-\xf7].[\xf8-\xff].[\xf0-\xf7].[\xf8-\xff]\x01\xb0(?:\x01\xbc\x00\x47|\x00\xbd)", d[m.end():m.end() + 14], re.S)}
    return found.pop() if len(found) == 1 else None


def _message(*lines: str) -> bytes:
    """Text for a message box; an empty line between two pages."""
    pages = b"\xfb".join(b"\xfe".join(text.encode(x, False) for x in page.split("|")) for page in "|".join(lines).split("||"))
    return pages + b"\xff"


def question(d: bytes, header: int, block: int, line: str, at: int, lr: bool = False) -> bytes:
    """A new table of map scripts for the first map, for `at`: its own, with one more in front that asks. The table comes first."""
    old = ptr(d, header + 8)
    tables, frames = [], b""
    while old is not None and d[old] and len(tables) < 16:
        kind, p = d[old], u32(d, old + 1)
        if kind == 2:                                    # what runs when the player can walk: pairs of a variable and a value, and a script
            o = p - BASE
            while u16(d, o) and len(frames) < 512:
                frames += d[o:o + 8]
                o += 8
        else:
            tables.append((kind, p))
        old += 5
    head = 5 * (len(tables) + 1) + 1
    b = bytearray(head + 1 & ~1)
    here = lambda: BASE + at + len(b)                    # noqa: E731
    # the routines: is it a game that has only just begun (half a minute at most), clear the mark, on, off
    while (at + len(b)) % 4:
        b += b"\0"
    code = here()
    where, bit = {"own": (OPTIONS, OWN_BIT), "page": _menu().SPARE}.get(line, (OPTIONS, STYLE_BIT))
    get, put, bit = 0x7801 | where << 6, 0x7001 | where << 6, 0x2200 | bit
    if line == "button":
        on, off = (0x2101, 0x74C1, 0x4770, 0x46C0, 0x46C0), (0x2100, 0x74C1, 0x4770, 0x46C0, 0x46C0)
    else:
        on, off = (get, bit, 0x4311, put, 0x4770), (get, bit, 0x4391, put, 0x4770)
    body = [0x4810, 0x6800, 0x89C1, 0x7C02, 0x4311, 0xD105, 0x7C42, 0x2A1E, 0xD202, 0x2101, 0x480C, 0x7001, 0x4770, 0x46C0,
            0x480A, 0x2100, 0x7001, 0x4770,
            0x4807, 0x6800, *on, 0x46C0,
            0x4803, 0x6800, *off, 0x46C0]
    b += struct.pack(f"<{len(body)}H", *body) + struct.pack("<2I", block, FLAG)
    check, clear, yes, no = code + 1, code + 28 + 1, code + 36 + 1, code + 52 + 1
    if lr:                                               # and FireRed's L and R don't open the help screen unless you say so
        clear = here() + 1
        # *FLAG = 0; if (!save->buttons) save->buttons = 1
        b += struct.pack("<12H2I", 0x4805, 0x2100, 0x7001, 0x4805, 0x6800, 0x7CC1, 0x2900, 0xD101, 0x2101, 0x74C1, 0x4770, 0x46C0, FLAG, block)
    words_at = here()
    b += _message("Hard Mode gives trainers tougher", "teams and better moves.", "", "You can turn it on or off in the", "options whenever you like.", "", "Start in Hard Mode?")
    script = here()
    far = lambda k: script + k                           # noqa: E731
    # setvar DONE, 1; callnative check; compare the mark with 1; goto_if equal, ask; end
    b += struct.pack("<BHH", 0x16, DONE, 1) + struct.pack("<BI", 0x23, check) + struct.pack("<BIB", 0x1F, FLAG, 1) + struct.pack("<BBI", 0x06, 1, far(23)) + b"\x02"
    # ask: callnative clear; lockall; msgbox text, yes or no; compare the answer with yes; goto_if equal, yes
    b += struct.pack("<BI", 0x23, clear) + b"\x69" + struct.pack("<BBI", 0x0F, 0, words_at) + b"\x09\x05" + struct.pack("<BHH", 0x21, 0x800D, 1) + struct.pack("<BBI", 0x06, 1, far(58))
    # callnative off; goto out; yes: callnative on; out: closemessage; releaseall; end
    b += struct.pack("<BI", 0x23, no) + struct.pack("<BI", 0x05, far(63)) + struct.pack("<BI", 0x23, yes) + b"\x68\x6b\x02"
    while len(b) % 4:
        b += b"\0"
    rows = here()
    b += struct.pack("<HHI", DONE, 0, script) + frames + b"\0\0"
    o = 0
    for kind, p in tables + [(2, rows)]:
        struct.pack_into("<BI", b, o, kind, p)
        o += 5
    return bytes(b)


# ---- routines --------------------------------------------------------------------------------------------------------------------------

_CASE = {bytes.fromhex("5c09"): (1, False), bytes.fromhex("5609"): (1, True), bytes.fromhex("5a09"): (2, False), bytes.fromhex("5e09"): (2, True)}


def _case_table(d: bytes, target: int):
    """(size, signed) when target is one of the compiler's helpers for `switch`: their table stands right behind the call."""
    c = d[target:target + 24]
    if c[:4] != bytes.fromhex("02b47146"):               # push {r1}; mov r1, lr
        return None
    for k in range(4, 20, 2):
        v = _CASE.get(bytes([c[k + 1], c[k]]))
        if v:
            return v
    return None


class Part:
    def __init__(self, start: int, most: int):
        self.start, self.end, self.most = start, start, most
        self.code, self.calls, self.words, self.tables, self.into = set(), {}, set(), set(), set()
        self.away: dict = {}                             # the word that has its address -> (place, length) of a jump table that isn't by the code

    def holds(self, o: int) -> bool:
        return self.start <= o < self.end


class Routine:
    """What one routine consists of, by following it from its first instruction. A hack often patches a jump into the middle of one: to code of
    its own that jumps back to a fixed address. Such detours are parts of it as well, or a copy would come back into the original."""

    def __init__(self, d: bytes, start: int, most: int = 0x3000):
        self.d, self.parts, self.start = d, [Part(start, most)], start
        self.todo = [(self.parts[0], start)]
        while self.todo:
            self._follow(*self.todo.pop())
        for p in self.parts:
            p.end = p.end + 3 & ~3
            if p.words & p.code or any(w + 2 in p.code for w in p.words):
                raise ValueError("code and data on top of each other")
        self.end = self.parts[0].end

    @property
    def size(self) -> int:
        return sum(p.end - p.start + 12 * len(p.calls) + 12 + sum(4 * n for _, n in p.away.values()) for p in self.parts)

    def _far(self, t: int) -> None:
        """A jump to a fixed address: back into a part, or a detour not seen yet."""
        first = self.parts[0]
        if first.start <= t < first.start + max(first.end - first.start, 0x800) and t >= first.start:
            return self._go(first, t)
        if any(t in p.code for p in self.parts):
            return None
        if len(self.parts) > 24 or not 0 < t < len(self.d):
            raise ValueError("too many detours")
        p = Part(t, 0x1000)
        self.parts.append(p)
        self.todo.append((p, t))
        return None

    def _go(self, p: Part, t: int) -> None:
        p.into.add(t)
        self.todo.append((p, t))

    def _follow(self, p: Part, o: int) -> None:
        d, start, most = self.d, p.start, p.most
        held: dict = {}                                  # register -> the word it was just loaded with
        while o not in p.code:
            if not start <= o < start + most or o + 2 > len(d) or o & 1:
                raise ValueError("leaves")
            p.code.add(o)
            h, nxt = u16(d, o), o + 2
            p.end = max(p.end, nxt)
            if h >> 11 == 9:                             # ldr rd, [pc, #n]
                w = (o + 4 & ~3) + 4 * (h & 255)
                p.words.add(w)
                p.end = max(p.end, w + 4)
                v = held[h >> 8 & 7] = u32(d, w)
                first = self.parts[0]
                if p is not first and v & 1 and first.start < v - BASE - 1 < max(first.end, first.start + 0x400):     # where the detour goes back to
                    self._go(first, v - BASE - 1)
            elif h >> 12 == 0xD:
                c = h >> 8 & 15
                if c == 14:
                    raise ValueError("undefined")
                if c != 15:
                    self._go(p, o + 4 + 2 * ((h & 255) - 2 * (h & 128)))
            elif h >> 11 == 0x1C:                        # b
                self._go(p, o + 4 + 2 * ((h & 0x7FF) - 2 * (h & 0x400)))
                return
            elif h >> 11 == 0x1E:                        # bl
                g = u16(d, o + 2)
                if g >> 11 != 0x1F:
                    raise ValueError("half a call")
                t = o + 4 + (((h & 0x7FF) - 2 * (h & 0x400)) << 12) + 2 * (g & 0x7FF)
                if not 0 <= t < len(d):
                    raise ValueError("a call to nowhere")
                p.calls[o] = t
                p.code.add(o + 2)
                nxt = o + 4
                p.end = max(p.end, nxt)
                held = {}
                case = _case_table(d, t)
                if case:
                    size, signed = case
                    k, low = 0, 1 << 20
                    while k * size < low and k < 256:
                        v = int.from_bytes(d[nxt + k * size:nxt + (k + 1) * size], "little", signed=signed) * 2
                        if v <= 0:
                            raise ValueError("a table that can't be read")
                        low = min(low, v)
                        self._go(p, nxt + v)
                        k += 1
                    return
            elif h >> 11 in (0x1D, 0x1F) or h >> 8 == 0xDE:
                raise ValueError("no Thumb code")
            elif h & 0xFF87 == 0x4700:                   # bx
                v = held.get(h >> 3 & 15)
                if v is not None and v >> 24 in (8, 9):
                    if not v & 1:
                        raise ValueError("ARM code")
                    self._far(v - BASE - 1)
                return
            elif h >> 8 == 0xBD:                         # pop {pc}
                return
            elif h >> 8 == 0xBC:                         # pop
                for k in range(8):
                    if h >> k & 1:
                        held.pop(k, None)
            elif h & 0xFF87 in (0x4687, 0x4487):         # mov pc: to a fixed address, or by a table of them
                v = held.get(h >> 3 & 15)
                if v is not None and v >> 24 in (8, 9):
                    return self._far((v & ~1) - BASE)
                found = False
                for w in sorted(p.words):
                    t = u32(d, w) - BASE
                    if start < t < start + most and not t & 3 and start <= u32(d, t) - BASE < start + most:
                        k = t
                        while k + 4 <= len(d) and start <= u32(d, k) - BASE < start + most and k not in p.words and (k == t or k not in p.code):
                            p.tables.add(k)
                            self._go(p, u32(d, k) - BASE & ~1)
                            p.end = max(p.end, k + 4)
                            k += 4
                        found = True
                if not found:
                    n = next((u16(d, k) & 255 for k in range(o - 2, max(start, o - 20), -2) if u16(d, k) >> 11 == 5), None)            # cmp rx, #last
                    for w in sorted(p.words):
                        t = u32(d, w) - BASE
                        if n is not None and 0 < t < len(d) - 4 * n - 4 and not t & 3 and all(start <= (u32(d, t + 4 * k) & ~1) - BASE < start + most for k in range(n + 1)) and w not in p.away:
                            p.away[w] = (t, n + 1)
                            for k in range(n + 1):
                                self._go(p, (u32(d, t + 4 * k) & ~1) - BASE)
                            found = True
                            break
                if not found:
                    raise ValueError("a jump that can't be followed")
                return
            elif h >> 13 == 1 and h >> 11 != 5 or h >> 13 == 0:                         # these change a register
                held.pop(h >> 8 & 7 if h >> 13 else h & 7, None)
            o = nxt


def _starts(d: bytes, at: int, back: int = 0x1800):
    """Places before `at` where a routine may start, the nearest first: `push {..., lr}`."""
    for o in range(at, max(0, at - back), -2):
        if d[o + 1] == 0xB5:
            # a second push, for the high registers, isn't where it starts: mov lr, r9; mov r7, r8; push {r7, lr}
            for k in range(o - 2, o - 20, -2):
                h = u16(d, k)
                if h >> 8 == 0xB5:
                    break
                if h >> 12 in (0xD, 0xE, 0xF) or h >> 8 in (0x47, 0xBC, 0xBD):
                    yield o
                    break
            else:
                yield o


def _hooked(d: bytes, at: int, back: int = 0x1800):
    """The same for routines whose first instructions a hack has replaced: right behind another routine's end, ldr rn, [pc, #0]; bx rn; a place."""
    for o in range(at & ~3, max(4, at - back), -4):
        h, g = u16(d, o), u16(d, o + 2)
        if h & 0xF8FF == 0x4800 and g == 0x4700 | (h >> 8 & 7) << 3 and u32(d, o + 4) >> 24 in (8, 9):
            k = o - 2 if u16(d, o - 2) else o - 4
            if u16(d, k) & 0xFF87 == 0x4700 or u16(d, k) >> 8 == 0xBD or _loads(d, k & ~3):
                yield o


def routines(d: bytes, lo: int, hi: int) -> tuple[list, list, set]:
    """(the routines that load an address in the table, the loads that belong to none, places in code that others take the address from)"""
    n, out, lost, seen = len(d) // 4, {}, [], set()
    w = memoryview(d)[:n * 4].cast("I")
    a, b = BASE + lo, BASE + hi
    direct = [4 * k for k in range(n) if a <= w[k] < b and not lo <= 4 * k < hi]
    # hacks on CFRU take the table's address from where FireRed's own code has it
    aside = {BASE + p for p in direct if w[p // 4] == a and p < 0x200000 and _loads(d, p)}
    for k in range(n):
        if w[k] in aside or a <= w[k] < b and not lo <= 4 * k < hi:
            p = 4 * k
            for q in _loads(d, p):
                if any(q in x.code and p in x.words for r in out.values() for x in r.parts):
                    continue
                for s in (*_starts(d, q), *_hooked(d, q)):
                    if s in seen and s not in out:
                        continue
                    try:
                        r = out.get(s) or Routine(d, s)
                    except (ValueError, IndexError, struct.error):
                        seen.add(s)
                        continue
                    if any(q in x.code and p in x.words for x in r.parts):
                        out[s] = r
                        break
                else:
                    lost.append((q, p))
    return list(out.values()), lost, aside


def _loads(d: bytes, p: int) -> list:
    """The instructions that load the word at p."""
    return [o for o in range(max(0, p - 1024) & ~1, p, 2) if d[o + 1] >> 3 == 9 and (o + 4 & ~3) + 4 * d[o] == p]


def pointed(d: bytes, o: int) -> int:
    """How many instructions load this address."""
    n, w, i = 0, struct.pack("<I", BASE + o), 0
    while (i := d.find(w, i)) >= 0:
        n += not i & 3 and bool(_loads(d, i))
        i += 1
    return n


def _reads(d: bytes, r: Routine, lo: int, hi: int, field: int) -> bool:
    """Whether a routine takes a word from `field` bytes into an entry: ldr [.., #field], or an address with the field in it already."""
    if any(BASE + lo + field == u32(d, w) for p in r.parts for w in p.words):
        return True
    return any((h := u16(d, o)) >> 11 == 13 and (h >> 6 & 31) * 4 == field or h >> 11 == 6 and h & 255 == field for p in r.parts for o in p.code)


# ---- putting it together ---------------------------------------------------------------------------------------------------------------

def _copy(d: bytes, r: Routine, at: int, moved, call=lambda t: BASE + t + 1) -> bytes:
    """The routine as it has to be at `at` (which must sit in a word the way the old place does). `moved`: old address -> new, for the table; `call`: where a call to an
    old place goes. The detours come behind it, then small bridges for calls that are too far away from here."""
    places, end = {}, at
    for p in r.parts:
        while end % 4 != p.start % 4:
            end += 2
        places[p] = end
        end += p.end - p.start
    base = end + 3 & ~3
    out, tail, bridges = bytearray(base - at), bytearray(), {}

    def new(v):
        o = (v & ~1) - BASE
        for p in r.parts:
            if o in p.code or p.start < o < p.end and o in p.tables:
                return v + places[p] - p.start
        return moved(v)
    for p in r.parts:
        here = places[p]
        body = bytearray(d[p.start:p.end])
        for o, t in p.calls.items():
            if t in p.code:
                continue
            if t not in bridges:                         # push {r0, r1}; ldr r0, =target; str r0, [sp, #4]; pop {r0, pc}: spoils nothing
                bridges[t] = base + len(tail)
                tail += struct.pack("<4HI", 0xB403, 0x4801, 0x9001, 0xBD01, call(t))
            rel = bridges[t] - (here + o - p.start + 4)
            struct.pack_into("<2H", body, o - p.start, 0xF000 | rel >> 12 & 0x7FF, 0xF800 | rel >> 1 & 0x7FF)
        for w in p.words | p.tables:
            struct.pack_into("<I", body, w - p.start, new(u32(d, w)))
        for w, (t, n) in p.away.items():
            struct.pack_into("<I", body, w - p.start, BASE + base + len(tail))
            tail += struct.pack(f"<{n}I", *(new(u32(d, t + 4 * k)) for k in range(n)))
        out[here - at:here - at + len(body)] = body
    return bytes(out) + bytes(tail)


def plan(d: bytes, lo: int, hi: int, team: int, heads: dict | None = None) -> dict:
    """Everything the switch needs to know, or NoSwitch. lo to hi: the table of trainers; team: where an entry has the pointer to its team;
    heads: the maps, (group, number) -> header."""
    from . import menu                                   # it builds on this one
    block, why = save_block(d), ""
    line, own = None, None
    for kind, get in (("own", menu.line), ("page", menu.page)):
        try:
            own = get(d)
            line = {"line": kind, "words": [], "over": []}
            break
        except NoSwitch as e:
            why = why or str(e)
    line = line or button_line(d) or style_line(d)
    bit = menu.SPARE if line["line"] == "page" else (OPTIONS, OWN_BIT)
    over = list(line["over"])
    if line["line"] == "button":                         # to the rest of the game the buttons are on LR: movs rd, #1
        over += [(o, struct.pack("<H", 0x2001 | rd << 8)) for o, rd in _button_tests(d, block)]
    lr = False
    if own and own["kind"] in ("firered", "page"):       # the options of a new save: movs rd, #0; strb rd, [save, #buttons]; bx lr
        last = [m.start() for m in re.finditer(rb"\x00[\x20-\x27][\xc0-\xff]\x74\x70\x47", d[:0x200000]) if not m.start() & 1 and d[m.start() + 1] & 7 == d[m.start() + 2] & 7
                and struct.pack("<I", block) in d[m.start() + 6:m.start() + 16]]
        if len(last) == 1:
            lr = True
            over.append((last[0], b"\1"))
    start = first_map(d)
    found, lost, aside = routines(d, lo, hi)
    good, bad = [], []
    for r in found:
        p, first = r.parts[0], r.start + 2 * (r.start >> 1 & 1) + 12
        if u16(d, r.start) & 0xF8FF == 0x4800 and u16(d, r.start + 2) & 0xFF87 == 0x4700:      # a hack's own jump is there now: its place is free
            good.append(r)
        elif p.end < first + 2 or any(p.start < t < first for t in p.into) or any(w < first for w in p.words | p.tables):
            bad.append(r)
        else:
            good.append(r)
    good.sort(key=lambda r: r.start)
    for a, b in zip(good, good[1:]):
        if b.start < a.end:
            raise NoSwitch("its trainer code is woven together in a way that can't be split")
    if not any(_reads(d, r, lo, hi, team) for r in good):
        raise NoSwitch("the code that makes a trainer's team couldn't be found")
    return {"aside": aside, "line": line["line"], "words": line["words"], "over": over, "first": (heads or {}).get(start) if line["line"] != "style" else None, "own": own, "bit": bit, "not_own": why, "firered": lr or bool(own and own["kind"] == "firered"), "block": block, "routines": good, "bad": bad, "lost": lost, "lo": lo, "hi": hi}


def own_setting(d: bytes, lay: dict) -> bool:
    """Whether the game has a difficulty to choose of its own, with a set of Hard teams that is (nearly) empty: the routine that says which set a
    trainer comes from, which everything that reads the table asks, reads it from the save."""
    if not lay.get("few") or lay.get("base") is None:
        return False
    block, w, i = save_block(d), struct.pack("<I", BASE + lay["base"]), -1
    while (i := d.find(w, i + 1)) >= 0:
        for q in _loads(d, i) if not i & 3 else ():
            for s in _starts(d, q, 0x100):
                try:
                    r = Routine(d, s, 0x200)
                except (ValueError, IndexError, struct.error):
                    continue
                if r.end - s < 0x90 and i in r.parts[0].words and any(u32(d, x) == block for x in r.parts[0].words) and pointed_calls(d, s) >= 8:
                    return True
                break
    return False


def pointed_calls(d: bytes, target: int) -> int:
    """How many calls go to a routine, from the code around it that can reach it."""
    n, lo, hi = 0, max(0, target - 0x3FF000), min(len(d) - 4, target + 0x3FF000)
    for m in re.finditer(rb"[\x00-\xff][\xf0-\xf7][\x00-\xff][\xf8-\xff]", d[lo:hi]):
        o = lo + m.start()
        if not o & 1:
            h, g = u16(d, o), u16(d, o + 2)
            n += o + 4 + (((h & 0x7FF) - 2 * (h & 0x400)) << 12) + 2 * (g & 0x7FF) == target
    return n


def size_of(p: dict) -> int:
    return sum(2 * r.size + 56 for r in p["routines"]) + sum(len(t) + 4 for _, t in p["words"]) + 64 + (1200 if p["first"] else 0) + (_menu().size_of(p["own"]) if p["own"] else 0)


def _menu():
    from . import menu
    return menu


def install(out: bytearray, d: bytes, p: dict, at: int, table: int) -> bytes:
    """The code and words for `at`, with the jumps to them put in `out`. table: where the Hard table is."""
    b = bytearray(struct.pack("<I", BASE + table))       # for the code that takes the address from somewhere else
    lo, hi = BASE + p["lo"], BASE + p["hi"]
    hard = lambda v: v - p["lo"] + table if lo <= v < hi else BASE + at if v in p["aside"] else v          # noqa: E731
    for r in p["routines"]:
        places = []
        for moved in (lambda v: v, hard):
            while (at + len(b)) % 4 != r.start % 4:
                b += b"\0\0"
            places.append(at + len(b))
            b += _copy(d, r, at + len(b), moved)
        while (at + len(b)) % 4:
            b += b"\0\0"
        stub = at + len(b)
        # ldr ip, =save; ldr ip, [ip]; ldrb ip, [ip, #options]; tst ip, #style; ldreq ip, =normal; ldrne ip, =hard; bx ip
        # or, for the buttons: ldrb ip, [ip, #buttons]; teq ip, #1; the other way round
        ask = (0xE5DCC000 | OPTIONS, 0xE31C0000 | STYLE_BIT, 0x059FC008, 0x159FC008) if p["line"] == "style" else (0xE5DCC000 | p["bit"][0], 0xE31C0000 | p["bit"][1], 0x059FC008, 0x159FC008) if p["line"] in ("own", "page") else (0xE5DCC000 | BUTTONS, 0xE33C0001, 0x159FC008, 0x059FC008)
        b += struct.pack("<7I3I", 0xE59FC014, 0xE59CC000, *ask, 0xE12FFF1C, p["block"], BASE + places[0] + 1, BASE + places[1] + 1)
        s = r.start
        if s % 4:
            struct.pack_into("<H", out, s, 0x46C0)
            s += 2
        struct.pack_into("<2H2I", out, s, 0x4778, 0x46C0, 0xE51FF004, BASE + stub)      # bx pc; nop; ldr pc, [pc, #-4]
    if p["first"]:
        while (at + len(b)) % 4:
            b += b"\0"
        struct.pack_into("<I", out, p["first"] + 8, BASE + at + len(b))
        b += question(d, p["first"], p["block"], p["line"], at + len(b), p["firered"])
    if p["own"]:
        while (at + len(b)) % 4:
            b += b"\0"
        b += _menu().install(out, d, p["own"], at + len(b), p["block"])
    for o, new in p["over"]:
        out[o:o + len(new)] = new
    for refs, new in p["words"]:
        for w in refs:
            struct.pack_into("<I", out, w, BASE + at + len(b))
        b += new
    return bytes(b)
