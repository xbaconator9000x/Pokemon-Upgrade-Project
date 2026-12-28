"""Normal and Hard in one ROM, on the game's own option for the battle style (Shift or Set).

The Hard trainers are a second table. Every routine that reads the table of trainers is copied twice, once with the old table's address and
once with the new one's, and its old place gets a jump to a few instructions that look at the option and go to one or the other. The option
is in the save already, on the options screen already, and only its words change: Hard Mode, Off and On. Off is Shift and On is Set, as they
are the same setting to the game."""

from __future__ import annotations

import re
import struct
from collections import Counter

from .. import text
from .common import name_at, u16, u32

BASE = 0x08000000
OPTIONS, STYLE_BIT = 0x15, 2                        # the save block's second byte of options; the same in every one of these games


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


def words(d: bytes) -> tuple[list, list]:
    """([(places that point at the old text, the new text)], [(place, new text to write over the old one)])"""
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
            return head + [(a[i][2], a[i][1] + text.encode(new[1])), (b[j][2], b[j][1] + text.encode(new[2]))], []
        # newer builds reach the two through the text before them: nothing to point elsewhere, but the new words are shorter
        two = list(re.finditer(rb"(" + _CODES[:-5] + rb"{2})" + re.escape(text.encode(shift)) + rb"\0{0,3}(" + _CODES[:-5] + rb"{2})" + re.escape(text.encode(set_)), d))
        if len(two) == 1:
            m = two[0]
            return head, [(m.end(1), text.encode(new[1])), (m.end(2), text.encode(new[2]))]
    raise NoSwitch("its options screen has no Battle Style line to use")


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
        return sum(p.end - p.start + 12 * len(p.calls) + 12 for p in self.parts)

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
                    raise ValueError("a jump that can't be followed")
                return
            elif h >> 13 == 1 and h >> 11 != 5 or h >> 13 == 0:                         # these change a register
                held.pop(h >> 8 & 7 if h >> 13 else h & 7, None)
            o = nxt


def _starts(d: bytes, at: int, back: int = 0x1800):
    """Places before `at` where a routine may start, the nearest first: `push {..., lr}`."""
    for o in range(at, max(0, at - back), -2):
        if d[o + 1] == 0xB5:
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
                for s in _starts(d, q):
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

def _copy(d: bytes, r: Routine, at: int, moved) -> bytes:
    """The routine as it has to be at `at` (which must sit in a word the way the old place does). `moved`: old address -> new, for the table.
    The detours come behind it, then small bridges for calls that are too far away from here."""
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
                tail += struct.pack("<4HI", 0xB403, 0x4801, 0x9001, 0xBD01, BASE + t + 1)
            rel = bridges[t] - (here + o - p.start + 4)
            struct.pack_into("<2H", body, o - p.start, 0xF000 | rel >> 12 & 0x7FF, 0xF800 | rel >> 1 & 0x7FF)
        for w in p.words | p.tables:
            struct.pack_into("<I", body, w - p.start, new(u32(d, w)))
        out[here - at:here - at + len(body)] = body
    return bytes(out) + bytes(tail)


def plan(d: bytes, lo: int, hi: int, team: int) -> dict:
    """Everything the switch needs to know, or NoSwitch. lo to hi: the table of trainers; team: where an entry has the pointer to its team."""
    (say, over), block = words(d), save_block(d)
    found, lost, aside = routines(d, lo, hi)
    good, bad = [], []
    for r in found:
        p, first = r.parts[0], r.start + 2 * (r.start >> 1 & 1) + 12
        if p.end < first + 2 or any(p.start < t < first for t in p.into) or any(w < first for w in p.words | p.tables):
            bad.append(r)
        else:
            good.append(r)
    good.sort(key=lambda r: r.start)
    for a, b in zip(good, good[1:]):
        if b.start < a.end:
            raise NoSwitch("its trainer code is woven together in a way that can't be split")
    if not any(_reads(d, r, lo, hi, team) for r in good):
        raise NoSwitch("the code that makes a trainer's team couldn't be found")
    return {"aside": aside, "words": say, "over": over, "block": block, "routines": good, "bad": bad, "lost": lost, "lo": lo, "hi": hi}


def size_of(p: dict) -> int:
    return sum(2 * r.size + 56 for r in p["routines"]) + sum(len(t) + 4 for _, t in p["words"]) + 64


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
        b += struct.pack("<7I3I", 0xE59FC014, 0xE59CC000, 0xE5DCC000 | OPTIONS, 0xE31C0000 | STYLE_BIT, 0x059FC008, 0x159FC008, 0xE12FFF1C,
                         p["block"], BASE + places[0] + 1, BASE + places[1] + 1)
        s = r.start
        if s % 4:
            struct.pack_into("<H", out, s, 0x46C0)
            s += 2
        struct.pack_into("<2H2I", out, s, 0x4778, 0x46C0, 0xE51FF004, BASE + stub)      # bx pc; nop; ldr pc, [pc, #-4]
    for o, new in p["over"]:
        out[o:o + len(new)] = new
    for refs, new in p["words"]:
        for w in refs:
            struct.pack_into("<I", out, w, BASE + at + len(b))
        b += new
    return bytes(b)
