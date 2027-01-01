"""Two builds of one source next to each other: which address of the one is which address of the other.

A game made from pokeemerald-expansion has no address in common with any other, but its header says which version it was built from. That version,
built again, has the names. Code is matched by its instructions without the addresses in them; every matched routine then says where the things it
names are (its literal pool and its calls), and those lead to the routines and tables that are left."""
from __future__ import annotations

import struct
import sys
from array import array
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from operator import eq

ROM = 0x08000000
GRAM = 8                                                    # halfwords
STEP = 1                                                    # of a long routine, one text in so many is looked up


def _array(kind: str, d: bytes) -> array:
    a = array(kind)
    a.frombytes(d[:len(d) & ~3])
    if sys.byteorder == "big":
        a.byteswap()
    return a


def _words(d: bytes) -> array:
    return _array("I", d)


def masked(d: bytes) -> array:
    """The halfwords of the code, with whatever holds an address blank."""
    h = _array("H", d)
    out = array("i", h)
    for i in [i for i, x in enumerate(h) if x & 0xF800 == 0xF000]:
        if i + 1 < len(h) and h[i + 1] & 0xF800 == 0xF800:
            out[i] = out[i + 1] = -1
    for i, x in enumerate(_words(d)):
        if 0x02000000 <= x < 0x02040000 or 0x03000000 <= x < 0x03008000 or 0x08000000 <= x < 0x0A000000:
            out[2 * i] = out[2 * i + 1] = -2
    return out


def calls(d: bytes, lo: int, hi: int) -> list[tuple[int, int]]:
    """(place, target) of every BL between two offsets."""
    h = _array("H", d[lo:hi])
    out = []
    for i in [i for i, x in enumerate(h) if x & 0xF800 == 0xF000]:
        if i + 1 < len(h) and h[i + 1] & 0xF800 == 0xF800:
            t = h[i] & 0x7FF
            at = lo + 2 * i
            out.append((at, at + 4 + ((t - 0x800 if t & 0x400 else t) << 12) + ((h[i + 1] & 0x7FF) << 1)))
    return out


class Lineup:
    """`functions`: [(offset, size, name)] of the base, `code`: how far its code goes (hack_code: the other's)."""

    def __init__(self, base: bytes, hack: bytes, functions: list[tuple[int, int, str]], hack_code: int):
        self.base, self.hack = base, hack
        self.functions = sorted(set(functions))
        self.end = max(o + s for o, s, _ in self.functions)
        self.hack_code = hack_code
        self.to: dict[int, int] = {}                          # offset of a routine -> where the hack has it
        self.score: dict[int, float] = {}
        self.points: dict[int, Counter] = defaultdict(Counter)   # an address the base's code names -> what the hack's names there
        self._lined: dict = {}
        self.alike: dict[int, float] = {}                     # how much of a changed routine is still there
        if isinstance(base, (bytes, bytearray)):
            self.mb, self.mh = masked(base[:self.end + 64 & ~3]), masked(hack[:hack_code & ~3])
            wb = _words(base)
            self.named = lambda x: wb[x // 4]                 # the address that stands at x in the base
            self.goes = lambda x: _bl(base, x)
        else:                                                 # a print of it (engine_print)
            from .engine_print import squash
            self.mb, self.mh = base.mb, squash(masked(hack[:hack_code & ~3]))
            self.named = base.ref.get
            self.goes = lambda x: base.ref[x] - ROM - 1 if x in base.ref else None

    def like(self, o: int, size: int, at: int) -> float:
        n = size // 2
        a, b = self.mb[o // 2:o // 2 + n], self.mh[at // 2:at // 2 + n]
        return sum(map(eq, a, b)) / max(1, len(a))

    def seeds(self) -> None:
        w = array("i").itemsize
        tb, th = self.mb.tobytes(), self.mh.tobytes()
        texts: dict[bytes, int] = {}                          # a few instructions in a row -> where the hack has them (-1: nowhere yet, -2: in more than one place)
        asked = {}
        for o, size, _ in self.functions:
            mine = []
            for i in range(o // 2, max(o // 2 + 1, (o + size) // 2 - GRAM + 1), STEP if size >= 64 else 1):
                m = self.mb[i:i + GRAM]
                if len(m) == GRAM and sum(x <= 0 for x in m) <= GRAM // 2:        # runs of nothing say nothing
                    k = tb[w * i:w * (i + GRAM)]
                    texts[k] = -1
                    mine.append((i, k))
            asked[o] = mine
        n = w * GRAM
        for i in range(0, len(th) - n + 1, w):
            k = th[i:i + n]
            if k in texts:
                texts[k] = i // w if texts[k] == -1 else -2
        for o, size, _ in self.functions:
            votes = Counter(texts[k] - i + o // 2 for i, k in asked[o] if texts[k] >= 0)
            if votes:
                (at, c), total = votes.most_common(1)[0], sum(votes.values())
                if c >= max(2, 0.3 * total) and at >= 0:
                    self._take(o, size, 2 * at)

    def _take(self, o: int, size: int, at: int, least: float = 0.0) -> bool:
        s = self.like(o, size, at)
        if s < least or s <= self.score.get(o, -1):
            return False
        self.to[o], self.score[o] = at, s
        return True

    def _pairs(self, o: int, n: int, at: int):
        """Halfwords that correspond: place by place in a routine that is the same, else by lining the two texts up."""
        a, b = self.mb[o // 2:(o + n) // 2], self.mh[at // 2:(at + n) // 2]
        if self.score[o] > 0.97 and len(a) == len(b):
            return [(i, i) for i, (x, y) in enumerate(zip(a, b)) if x < 0 and x == y]
        key = (o, at)
        if key not in self._lined:
            b = self.mh[at // 2:(at + n + n // 4 + 32) // 2]
            m = SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks()
            self._lined[key] = (sum(x.size for x in m) / max(1, len(a)), [(x.a + k, x.b + k) for x in m if x.size >= 3 for k in range(x.size) if a[x.a + k] < 0])
        self.alike[o], pairs = self._lined[key]
        return pairs if self.alike[o] >= 0.3 else []

    def spread(self) -> int:
        """What the matched routines name, side by side."""
        self.points = defaultdict(Counter)
        wh = _words(self.hack)
        size = {o: s for o, s, _ in self.functions}
        for o, at in self.to.items():
            for i, j in self._pairs(o, size[o], at):
                x, y = o + 2 * i, at + 2 * j
                kind = self.mb[x // 2]
                if kind == -2 and x % 4 == 0 and y % 4 == 0:
                    self.points[self.named(x)][wh[y // 4]] += 1
                elif kind == -1:
                    ta, tb = self.goes(x), _bl(self.hack, y)
                    if ta is not None and tb is not None:
                        self.points[ROM + ta + 1][ROM + tb + 1] += 1
        new = 0
        for o, s, _ in self.functions:
            c = self.points.get(ROM + o + 1)
            if c:
                at = (c.most_common(1)[0][0] - ROM) & ~1
                if self.to.get(o) != at and (o not in self.to or c.most_common(1)[0][1] >= 2 or self.like(o, s, at) > self.score[o]):
                    self.to[o], self.score[o] = at, self.like(o, s, at)
                    new += 1
        return new

    def run(self) -> "Lineup":
        self.seeds()
        for _ in range(12):
            if not self.spread():
                break
        return self

    def where(self, address: int) -> int | None:
        """An address of the base (as the code writes it) -> the hack's."""
        c = self.points.get(address)
        return c.most_common(1)[0][0] if c else None


def _bl(d: bytes, x: int) -> int | None:
    a, b = struct.unpack_from("<HH", d, x)
    if a & 0xF800 != 0xF000 or b & 0xF800 != 0xF800:
        return None
    t = a & 0x7FF
    return x + 4 + ((t - 0x800 if t & 0x400 else t) << 12) + ((b & 0x7FF) << 1)
