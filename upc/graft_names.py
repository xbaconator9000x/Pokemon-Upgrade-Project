"""Names for the routines and tables of a game that was compiled from pokeemerald-expansion, taken from a build of the same version."""
from __future__ import annotations

import bisect
import re
import struct
import subprocess
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from operator import eq
from pathlib import Path

from .lineup import ROM, Lineup, _words, calls

STARTS = (0xB5, 0xB4, 0x47, 0x4B, 0x23, 0xB0, 0x20, 0x48, 0x49, 0x21, 0x22)       # how a routine may begin
DATA_CALLS = ("GetMonData2", "GetMonData3", "GetBoxMonData2", "GetBoxMonData3", "SetMonData", "SetBoxMonData")
MIRROR = 0x02000000                                                               # the engine writes some script commands with the ROM's second address


def symbols(elf: Path) -> dict[str, tuple[int, int, str]]:
    """name -> (address, size, FUNC / OBJECT / NOTYPE)"""
    out: dict[str, tuple[int, int, str]] = {}
    for line in subprocess.run(["arm-none-eabi-readelf", "-sW", str(elf)], capture_output=True, text=True, check=True).stdout.splitlines():
        p = line.split()
        if len(p) == 8 and p[0][:-1].isdigit() and (p[3] in ("FUNC", "OBJECT") or p[3] == "NOTYPE" and p[7][0] not in "$."):
            a = int(p[1], 16)
            out.setdefault(p[7], (a & ~1 if p[3] == "FUNC" else a, int(p[2], 0), p[3]))
    return out


class Names:
    def __init__(self, base: bytes, hack: bytes, table: dict[str, tuple[int, int, str]], say=lambda s: None):
        self.base, self.hack, self.table = base, hack, table
        self.print = not isinstance(base, (bytes, bytearray))
        code = [(a - ROM, s, n) for n, (a, s, t) in table.items() if t == "FUNC" and a >> 24 in (8, 9) and s >= 4]
        self.line = Lineup(base, hack, code, min(len(hack), max(o + s for o, s, _ in code) + 0x80000) & ~3).run()
        self.functions = {o: s for o, s, _ in code}
        found = [o for o in self.functions if self.line.score.get(o, 0) > 0.95]
        self.same, self.all = len(found), len(self.functions)
        ends = sorted(self.line.to[o] + self.functions[o] for o in found if self.functions[o] >= 48) or [0]
        self.end = ends[int(0.998 * (len(ends) - 1))] + 0x2000 & ~3                            # where the hack's code ends, whatever a few chance matches say
        self.calls = calls(hack, 0x200, self.end)
        self.called = Counter(t for _, t in self.calls if 0x200 < t < self.end)
        self.words = _words(hack)
        starts = Counter(self.called)
        lo, hi = ROM + 0x200, ROM + self.end
        for x in [x - ROM - 1 for x in self.words if lo < x < hi and x & 1]:
            if hack[x + 1] in STARTS:
                starts[x] += 1
        self.starts, self.order = starts, sorted(starts)
        self.places = sorted(self.functions)
        self._tables: dict[int, int] | None = None

    # ---- one name
    def near(self, name: str):
        """The start of a routine near where most of it lines up: (address, how alike)"""
        a, size, _ = self.table[name]
        o = a - ROM
        t = self.line.to.get(o)
        if t is None:
            return None
        i = bisect.bisect_left(self.order, t)
        best = None
        mb, mh = self.line.mb, self.line.mh
        x = mb[o // 2:(o + size) // 2]
        for c in {s for s in self.order[max(0, i - 8):i + 8] if abs(s - t) <= 48} | {t}:
            y = mh[c // 2:(c + size + 16) // 2]
            q = sum(b.size for b in SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks()) / max(1, len(x))
            head = sum(map(eq, mb[o // 2:o // 2 + 6], mh[c // 2:c // 2 + 6])) / 6
            k = q + 0.3 * head + (0.1 if c in self.starts else 0)
            if best is None or k > best[0]:
                best = (k, c, q)
        return (ROM + best[1], best[2]) if best and best[2] >= 0.4 else None

    def _between(self, name: str) -> int | None:
        """A routine nothing else leads to stands between its neighbours, which a compiler leaves in the order of the source"""
        a, size, _ = self.table[name]
        o = a - ROM
        i = bisect.bisect_left(self.places, o)
        sure = lambda x: self.line.score.get(x, 0) > 0.9 and self.functions[x] >= 24
        before = next((x for x in reversed(self.places[max(0, i - 12):i]) if sure(x)), None)
        after = next((x for x in self.places[i + 1:i + 13] if sure(x)), None)
        if before is None or after is None:
            return None
        lo, hi = self.line.to[before] + self.functions[before] - 2, self.line.to[after]
        if not 0 < hi - lo < 3 * (after - before) + 2048:
            return None
        here = self.order[bisect.bisect_left(self.order, lo):bisect.bisect_left(self.order, hi)]
        ours = [x for x in self.places if before < x < after]
        if len(here) == len(ours):
            return ROM + here[ours.index(o)]
        x = self.line.mb[o // 2:(o + size) // 2]
        best = max(((sum(b.size for b in SequenceMatcher(None, x, self.line.mh[c // 2:(c + size + 16) // 2], autojunk=False).get_matching_blocks()) / max(1, len(x)), c) for c in here), default=(0, 0))
        return ROM + best[1] if best[0] >= 0.5 and size >= 24 else None

    def _in_table(self, a: int) -> int | None:
        """A routine that only a table of the engine names: the same place in the hack's table"""
        if self._tables is None:
            self._tables = {}
            for n, (at, size, t) in self.table.items():
                c = self.line.points.get(at) if t == "OBJECT" and at >> 24 in (8, 9) and size <= 0x4000 else None
                if not c:
                    continue
                there = c.most_common(1)[0][0]
                if there >> 24 not in (8, 9):
                    continue
                inside = self.base.tables.get(at, ()) if self.print else ((k, struct.unpack_from("<I", self.base, at - ROM + k)[0]) for k in range(0, size - 3, 4))
                for k, v in inside:
                    if v & 1 and v >> 24 == 8 and there - ROM + k + 4 <= len(self.hack):
                        h = struct.unpack_from("<I", self.hack, there - ROM + k)[0]
                        if h & 1 and h >> 24 == 8:
                            self._tables.setdefault(v, h)
        return self._tables.get(a | 1)

    def at(self, name: str) -> int | None:
        """The hack's address of something of the engine's, or None. A routine's is even."""
        if name not in self.table:
            return None
        a, _, t = self.table[name]
        if t != "FUNC":
            c = self.line.points.get(a)
            return c.most_common(1)[0][0] if c else None
        c = self.line.points.get(a | 1)
        if c:
            return c.most_common(1)[0][0] & ~1
        r = self.near(name)
        return r[0] if r else (self._in_table(a) or 0) & ~1 or self._between(name)

    def callers(self, address: int) -> int:
        o = (address & ~1) - ROM
        return self.called.get(o, 0) + self.words.count(address | 1)

    # ---- scripts
    def script_native(self, calls_what: str) -> int | None:
        """What `callnative` runs that calls a routine of the engine's (it is static, so the engine's build may not line up)"""
        want = self.at(calls_what)
        if want is None:
            return None
        seen = Counter(struct.unpack("<I", m[1])[0] for m in re.finditer(rb"(?s)\x23(...[\x08\x0a])", self.hack[0x100000:self.end + 0x600000]))      # some versions have a little more code behind the scripts
        inside = [a for a, t in self.calls if t == want - ROM]
        for v, _ in seen.most_common():                # noise too: only a routine that makes the call counts
            o = (v & ~(MIRROR | 1)) - ROM
            if v & 1 and 0x200 < o < self.end and any(o < a < o + 4096 for a in inside) and self.hack[o + 1] == 0xB5:
                return v
        return None

    # ---- numbers that moved
    def field_numbers(self, enum: dict[str, int]) -> tuple[dict[str, int], set[str]]:
        """MON_DATA_*: a game that took some out has other numbers for those that follow. (numbers, those not sure)"""
        fns = {self.table[n][0] - ROM for n in DATA_CALLS if n in self.table}
        base = sorted(self.base.second) if self.print else [x for x, y in calls(self.base, 0x200, self.line.end) if y in fns]
        pair: dict[int, Counter] = defaultdict(Counter)
        mb, mh = self.line.mb, self.line.mh
        for o, size in self.functions.items():
            i = bisect.bisect_left(base, o)
            xs = base[i:bisect.bisect_left(base, o + size)]
            if not xs or o not in self.line.to:
                continue
            t = self.line.to[o]
            a, b = mb[o // 2:(o + size) // 2], mh[t // 2:(t + size + size // 4 + 32) // 2]
            for m in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
                for x in xs:
                    k = (x - o) // 2
                    if m.a <= k < m.a + m.size:
                        p, q = self.base.second[x] if self.print else _second(self.base, x), _second(self.hack, t + 2 * (m.b + k - m.a))
                        if p is not None and q is not None:
                            pair[p][q] += 1
        known = {}
        for p, c in sorted(pair.items()):
            (q, n), total = c.most_common(1)[0], sum(c.values())
            if n >= 2 and n >= 0.7 * total:
                known[p] = q
        order = sorted(known)
        out, unsure = {}, set()
        for name, p in enum.items():
            if p in known:
                out[name] = known[p]
                continue
            i = bisect.bisect_left(order, p)
            lo = known[order[i - 1]] - order[i - 1] if i else 0
            hi = known[order[i]] - order[i] if i < len(order) else lo
            out[name] = p + lo
            if lo != hi:
                unsure.add(name)
        return out, unsure




def _second(rom: bytes, x: int) -> int | None:
    """The number a call at x is given as its second argument"""
    for k in range(1, 7):
        v = struct.unpack_from("<H", rom, x - 2 * k)[0]
        if v & 0xFF00 == 0x2100:
            return v & 255
        if v >> 8 in (0xBD, 0x47) or v & 0xF800 == 0xF800:
            return None
    return None
