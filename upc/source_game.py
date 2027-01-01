"""A game that was compiled from pret's source of FireRed, LeafGreen, Ruby, Sapphire or Emerald, brought back into the original's layout.

Such a game is the original with its author's changes, but nothing is where the original has it, and everything else here knows the original's places.
`settle` writes the same game the way a hack made by editing the ROM looks: the original's ROM, in it what the author changed, and behind it what is
new or no longer fits, with every address pointing there.

How: the clean source is built too, and linked so that it says where each of its addresses stands. Its code is lined up with the game's (lineup), which
tells where the game keeps whatever the code names. From there the walk follows the addresses: two things that correspond hold addresses that
correspond. Between two places that both lie equally far from the original's, everything does."""
from __future__ import annotations

import bisect
import gzip
import json
import re
import struct
from collections import Counter, defaultdict, deque
from itertools import accumulate
from pathlib import Path

from . import envsetup as es
from .lineup import ROM, Lineup, _bl, _words

DATA = Path(__file__).parent / "data" / "source_layouts"
STEMS = {b"BPEE\0": "pokeemerald", b"BPRE\0": "pokefirered", b"BPRE\1": "pokefirered_rev1", b"BPGE\0": "pokeleafgreen", b"BPGE\1": "pokeleafgreen_rev1",
         **{c + bytes([r]): f"poke{n}" + (f"_rev{r}" if r else "") for c, n in ((b"AXVE", "ruby"), (b"AXPE", "sapphire")) for r in range(3)}}
NAMES = {b"BPEE": "Emerald", b"BPRE": "FireRed", b"BPGE": "LeafGreen", b"AXVE": "Ruby", b"AXPE": "Sapphire"}
END = 0x1000000                                       # the original's length: what doesn't fit goes behind it
OP_ADDRESS = {0x04: 1, 0x05: 1, 0x06: 2, 0x07: 2, 0x0F: 2, 0x23: 1, 0x24: 1, 0x67: 1, 0x4F: 3, 0x50: 3, 0x5C: 0, 0x86: 1, 0x87: 1, 0x88: 1, 0x78: 1, 0xBA: 1, 0xBB: 2, 0xBC: 2, 0xBD: 1, 0xBE: 1, 0xBF: 2, 0x85: 2, 0xDB: 1,
              0xC8: 1, 0x3A: 0}      # script command -> how far behind it its address stands (0: not one place)


# routines a new game begins with
BEGIN = {"warp": ("WarpToTruck", "WarpToPlayersRoom"), "data": ("NewGameInitData",), "pay": ("SetMoney",), "scene": ("StartNewGameScene",), "first": ("CB2_NewGame",)}


def stem(rom: bytes) -> str | None:
    """Which original this is, as pret's builds are called"""
    return STEMS.get(rom[0xAC:0xB0] + rom[0xBC:0xBD])


class NotFromSource(Exception):
    """Why a game can't be brought into the original's layout, in words for the player."""

    def __init__(self, why: str, alike: float = 0):
        super().__init__(why)
        self.alike = alike                             # how much of the original's code is in it


class Clean:
    """The clean build: its ROM, where its things begin and where its addresses stand."""

    def __init__(self, rom: bytes, functions: list[tuple[int, int]], starts: list[int], slots: list[int], scripts: tuple[int, int], names: dict[str, int] | None = None):
        self.rom, self.names = rom, names or {}
        self.functions = [(o, s, "") for o, s in functions]
        self.starts, self.slots, self.scripts = starts, slots, scripts
        self.begin = {k: next((self.names[n] for n in ns if n in self.names), None) for k, ns in BEGIN.items()}
        self.code = max(o + s for o, s in functions if s < 0x10000 and o < scripts[0]) + 3 & ~3 if scripts[0] else 0

    @classmethod
    def shipped(cls, rom: bytes) -> "Clean":
        """pret/pokeemerald's, for the original ROM (data/source_layouts, tools/gen_source_layout.py): places only, nothing of the game"""
        d = json.loads(gzip.decompress((DATA / f"{stem(rom) or 'pokeemerald'}.json.gz").read_bytes()))
        run = lambda k: list(accumulate(d[k]))  # noqa: E731
        out = cls(rom, list(zip(run("functions"), d["sizes"])), run("starts"), run("slots"), tuple(d["scripts"]))
        out.begin = d["begin"]
        return out

    @classmethod
    def read(cls, elf: Path, rom: Path) -> "Clean":
        import subprocess
        things, slots = [], []
        for line in subprocess.run(["arm-none-eabi-readelf", "-sW", str(elf)], capture_output=True, text=True, check=True).stdout.splitlines():
            p = line.split()
            if len(p) == 8 and p[0][:-1].isdigit() and p[3] in ("FUNC", "OBJECT", "NOTYPE") and p[7][0] not in "$." and int(p[1], 16) >> 24 in (8, 9):
                things.append(((int(p[1], 16) & ~1 if p[3] == "FUNC" else int(p[1], 16)) - ROM, int(p[2], 0), p[3], p[7]))
        for line in subprocess.run(["arm-none-eabi-readelf", "-rW", str(elf)], capture_output=True, text=True, check=True).stdout.splitlines():
            p = line.split()
            if len(p) >= 3 and p[2] == "R_ARM_ABS32" and int(p[0], 16) >> 24 in (8, 9):
                slots.append(int(p[0], 16) - ROM)
        d = rom.read_bytes()
        count = Counter(t[3] for t in things)
        names = {n: o for o, _, _, n in things if count[n] == 1}
        functions = sorted({(o, s) for o, s, k, _ in things if k == "FUNC" and s >= 4})
        begin = names.get("gScriptCmdTable", 0)
        return cls(d, functions, sorted({t[0] for t in things if t[0] < len(d)}), sorted(slots),
                   (begin, max((o for o, _, _, n in things if ("EventScript_" in n or "_Text_" in n) and o < begin + 0x200000), default=0)), names)

    print = twins = None                               # of a build that is only known by its print: see printed()

    def print_of(self, clean: "Clean") -> bytes:
        """What to know of this build to do without it: an engine_print.Print, and which of the original's things are where in it"""
        from .engine_print import Print
        o = SettleOther(clean, self.rom, self)
        o._twins()
        step = lambda xs: [b - a for a, b in zip([0, *xs], xs)]  # noqa: E731
        both = sorted(o.data.items())
        target = [struct.unpack_from("<I", self.rom, s)[0] for s in self.slots]
        more = {"functions": [step([f[0] for f in self.functions]), [f[1] for f in self.functions]], "starts": step(self.starts), "slots": step(self.slots), "target": step(target), "scripts": self.scripts,
                "data": [step([a for a, _ in both]), step([b for _, b in both]), [o._shared(a, b) for a, b in both]], "code": [step(x) for x in zip(*sorted(o.code_twins.items()))], "size": len(self.rom)}
        return Print.take(self.rom, {f"~{i}": (ROM + a, s, "FUNC") for i, (a, s, _) in enumerate(self.functions)}, (), more).dump()

    @classmethod
    def printed(cls, data: bytes, clean: "Clean") -> "Clean":
        """The build again from its print and the original ROM: its data, which is the original's, in its places. Its code stays unknown."""
        from .engine_print import Print
        p = Print.load(data)
        m, run = p.more, lambda xs: list(accumulate(xs))  # noqa: E731
        rom = bytearray(m["size"])
        a, b, n = run(m["data"][0]), run(m["data"][1]), m["data"][2]
        for x, y, z in zip(a, b, n):
            rom[y:y + z] = clean.rom[x:x + z]
        slots = run(m["slots"])
        for s, v in zip(slots, run(m["target"])):
            struct.pack_into("<I", rom, s, v)
        out = cls(bytes(rom), list(zip(run(m["functions"][0]), m["functions"][1])), run(m["starts"]), slots, tuple(m["scripts"]))
        out.print, out.twins = p, (dict(zip(a, b)), dict(zip(run(m["code"][0]), run(m["code"][1]))), dict(zip(a, n)))
        return out

    def around(self, o: int) -> tuple[int, int]:
        """(start, end) of the named thing at o"""
        i = bisect.bisect_right(self.starts, o) - 1
        return self.starts[max(0, i)], self.starts[i + 1] if i + 1 < len(self.starts) else len(self.rom)


def rising(pairs: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """The longest run of pairs in which both rise: a source is compiled in its own order, so what stands out of it was matched by chance"""
    tails, prev, idx = [], {}, []
    for k, (_, h) in enumerate(pairs):
        i = bisect.bisect_left(tails, h)
        prev[k] = idx[i - 1] if i else None
        if i == len(tails):
            tails.append(h)
            idx.append(k)
        else:
            tails[i], idx[i] = h, k
    out, k = [], idx[-1] if idx else None
    while k is not None:
        out.append(pairs[k])
        k = prev[k]
    return out[::-1]


class Settle:
    def __init__(self, clean: Clean, hack: bytes):
        self.clean, self.base, self.hack = clean, clean.rom, hack
        self.used = len(hack.rstrip(b"\xff\0"))
        b = clean
        self.line = Lineup(b.print or b.rom, hack, b.functions, min(len(hack), b.code + 0x100000) & ~3).run()
        self._in_order()
        sure = [o for o, s, _ in b.functions if self.line.score.get(o, 0) > 0.95 and s >= 16]
        self.alike = len(sure) / max(1, sum(s >= 16 for _, s, _ in b.functions))
        self.votes: dict[int, Counter] = defaultdict(Counter)      # a thing of the original -> where the game may have it
        self.at: dict[int, int] = {}
        self.routines: dict[int, Counter] = defaultdict(Counter)   # the same for routines that tables name
        named = {struct.unpack_from("<I", self.base, s)[0] for s in clean.slots} | {ROM + o + 1 for o, _, _ in clean.functions}       # some numbers of the code only look like addresses
        self.points = {a: c for a, c in self.line.points.items() if a in named}

    def _in_order(self) -> None:
        """Routines that look alike, told apart by their neighbours"""
        line, fs = self.line, sorted((o, s) for o, s, _ in self.clean.functions)
        good = rising([(o, line.to[o]) for o, s in fs if line.score.get(o, 0) > 0.9 and s >= 12])
        kept = dict(good)
        for o in [o for o in line.to if o not in kept]:
            del line.to[o]
            line.score.pop(o, None)
        for (a, x), (b, y) in zip(good, good[1:]):
            i = bisect.bisect_right(fs, (a, 1 << 30))
            while i < len(fs) and fs[i][0] < b:
                o, n = fs[i]
                i += 1
                for h in ({o + x - a, o + y - b}):     # as far away as the one before, or the one behind
                    if line.like(o, n, h) >= (0.5 if y - x == b - a else 0.9):
                        line.to[o], line.score[o] = h, line.like(o, n, h)
                        break
        line.spread()

    def changed(self) -> list[int]:
        """The original's routines that are not in the game as they were: changed or gone"""
        if self.clean.print:
            return [o for o, s, _ in self.clean.functions if s >= 8 and 0 < self.line.score.get(o, 0) < 0.999]
        own = Lineup(self.clean.rom, self.clean.rom, self.clean.functions, self.clean.code).run()      # some can't be told even from themselves (ARM code)
        return [o for o, s, _ in self.clean.functions if s >= 8 and own.score.get(o, 0) >= 0.999 and self.line.score.get(o, 0) < 0.999]

    # ---- which thing is which
    def _valid(self, v: int) -> bool:
        return ROM + 0x200 <= v < ROM + self.used

    def _pair(self, a: int, b: int, weight: int, todo: deque) -> None:
        """What the original has at a, the game has at b (addresses)."""
        if not self._valid(b) or not ROM + self.clean.code <= a < ROM + len(self.base):
            return
        o, h = a - ROM, b - ROM
        start = self.clean.around(o)[0]
        if h - (o - start) < 0x200:
            return
        self.votes[start][h - (o - start)] += weight
        best = self.votes[start].most_common(1)[0][0]
        if self.at.get(start) != best:
            self.at[start] = best
            todo.append(start)

    def compare(self, start: int, there: int) -> tuple[int, list[tuple[int, int]]]:
        """(how many bytes from the start on are the same but for addresses, the addresses that stand side by side)"""
        end = self.clean.around(start)[1]
        a, b = self.base[start:end], self.hack[there:there + end - start]
        i, j = bisect.bisect_left(self.clean.slots, start), bisect.bisect_left(self.clean.slots, end)
        at, same, pairs = 0, None, []
        for s in [x - start for x in self.clean.slots[i:j]] + [len(a)]:
            if same is None and a[at:s] != b[at:s]:
                same = next((at + k for k in range(min(s, len(b)) - at) if a[at + k] != b[at + k]), min(s, len(b)))
            if s < len(a):
                if s + 4 > len(b):
                    break
                pairs.append((s, struct.unpack_from("<I", a, s)[0], struct.unpack_from("<I", b, s)[0]))
                at = s + 4
        same = len(a) if same is None else same
        if same < len(a):                             # changed: a table keeps its shape, a script doesn't
            good = sum(self._valid(y) or y == 0 for _, _, y in pairs)
            if not (pairs and good >= 0.9 * len(pairs) and not self.clean.scripts[0] <= start < self.clean.scripts[1]):
                pairs = [p for p in pairs if p[0] < same]
        return same, [(x, y) for _, x, y in pairs]

    def walk(self) -> None:
        todo: deque = deque()
        for a, c in self.points.items():
            if ROM + self.clean.code <= a < ROM + len(self.base):
                b, n = c.most_common(1)[0]
                self._pair(a, b, 4 * n, todo)
        done = set()
        while todo:
            start = todo.popleft()
            there = self.at[start]
            if (start, there) in done:
                continue
            done.add((start, there))
            same, pairs = self.compare(start, there)
            whole = same == self.clean.around(start)[1] - start
            for x, y in pairs:
                if x & 1 and ROM < x < ROM + self.clean.code:
                    if y & 1:
                        self.routines[x - ROM - 1][y - ROM - 1] += 1
                elif x >> 24 == 8:
                    self._pair(x, y, 3 if whole else 1, todo)

    def code_at(self) -> dict[int, int]:
        """offset of a routine -> the game's, for all that can be told"""
        fs = [(o, s) for o, s, _ in self.clean.functions]
        sure = {o: self.line.to[o] for o, s in fs if self.line.score.get(o, 0) > 0.95 and s >= 24}
        for o, c in self.routines.items():
            sure.setdefault(o, c.most_common(1)[0][0])
        for a, c in self.line.points.items():          # by those who call it
            if a & 1 and a - ROM - 1 < self.clean.code:
                sure.setdefault(a - ROM - 1, c.most_common(1)[0][0] - ROM - 1)
        out, order = dict(sure), sorted(sure)
        for a, b in zip(order, order[1:]):             # between two that lie equally far away
            if sure[b] - sure[a] == b - a:
                i = bisect.bisect_right(fs, (a, 1 << 30))
                while i < len(fs) and fs[i][0] < b:
                    out[fs[i][0]] = fs[i][0] + sure[a] - a
                    i += 1
        for o, h in self.line.to.items():
            if self.line.score.get(o, 0) > 0.6 or self.line.alike.get(o, 0) > 0.6:
                out.setdefault(o, h)
        return out

    # ---- which stretches lie side by side
    def stretches(self) -> list[tuple[int, int, int]]:
        """[(from, to, how much further the game has it)] of the original's data"""
        known = sorted(self.at.items())
        keep = rising(known)
        while True:                                    # and one that stands out between two that lie equally far away
            far = [h - b for b, h in keep]
            odd = {j for n in (1, 2, 3) for k in range(1, len(keep) - n) if far[k - 1] == far[k + n] and all(far[j] != far[k - 1] for j in range(k, k + n)) for j in range(k, k + n)}
            if not odd:
                break
            keep = [p for k, p in enumerate(keep) if k not in odd]
        self.kept = keep
        out = []
        for (b0, h0), (b1, h1) in zip(keep, keep[1:]):
            if h1 - h0 == b1 - b0:
                if out and out[-1][1] == b0 and out[-1][2] == h0 - b0:
                    out[-1] = (out[-1][0], b1, h0 - b0)
                else:
                    out.append((b0, b1, h0 - b0))
            else:                                      # something between them changed its length; what is still whole up to there counts
                same = self.compare(b0, h0)[0]
                e = self.clean.around(b0)[1]
                while same < e - b0 <= same + 3 and not self.base[e - 1]:      # only filled up to where the next may stand, and that is elsewhere now
                    e -= 1
                # in a table nothing says where it ends, so one with room behind it may have grown; a script or a text ends by itself
                if same == e - b0 and h0 + same <= h1 and (self.clean.scripts[0] < b0 <= self.clean.scripts[1] or h1 - h0 - same < 4):
                    if out and out[-1][1] == b0 and out[-1][2] == h0 - b0:
                        out[-1] = (out[-1][0], e, h0 - b0)
                    else:
                        out.append((b0, e, h0 - b0))
        return out

    def find(self) -> None:
        self.walk()
        self.runs, self.code = self.stretches(), self.code_at()

    # ---- writing
    def write(self) -> bytes:
        self.find()
        runs = self.runs
        by_hack = sorted((a + d, b + d, a) for a, b, d in runs)
        firsts = [r[0] for r in by_hack]
        back = self._back = {h: o for o, h in self.code.items()}
        # what has no place in the original's layout, one behind the other
        apart, at, last = [], END, 0
        for h0, h1, _ in [*by_hack, (self.used + 3 & ~3, 0, 0)]:
            if h0 > last:
                a = last & ~3
                for m in [*re.finditer(rb"\x00{16384,}|\xff{16384,}", self.hack[a:h0]), None]:          # what only fills up stays behind
                    e = h0 if m is None else (last & ~3) + m.start() + 1027 & ~3
                    apart.append((a, e, at))
                    at = at + e - a + 3 & ~3
                    if m is not None:
                        a = (last & ~3) + m.end() & ~3
            last = max(last, h1)
        if at > 2 * END:
            raise NotFromSource(f"what its author changed or added is {(at - END) / 1e6:.0f} MB, and there is room for 16", self.alike)
        starts = [r[0] for r in apart]

        def to(v: int) -> int:
            """An address of the game's -> where it is now"""
            h = v - ROM
            if h & 1 and h & ~1 in back:
                return ROM + back[h & ~1] + 1
            i = bisect.bisect_right(firsts, h) - 1
            if i >= 0 and h < by_hack[i][1]:
                return ROM + by_hack[i][2] + h - by_hack[i][0]
            i = bisect.bisect_right(starts, h) - 1
            return ROM + apart[i][2] + h - apart[i][0] if i >= 0 and h <= apart[i][1] else v
        self.to = to
        self.memory = self._memory(runs)
        out = bytearray(self.base) + b"\xff" * (at - END)
        slots, lookup = self.clean.slots, bisect.bisect_left
        # the original's places
        for a, b, d in runs:
            out[a:b] = self.hack[a + d:b + d]
            for s in slots[lookup(slots, a):lookup(slots, b)]:
                v = struct.unpack_from("<I", self.hack, s + d)[0]
                if s + 4 <= b and (self._valid(v) or v in self.memory):
                    struct.pack_into("<I", out, s, self.memory[v] if v in self.memory else to(v))
        # what the original's code and the things that moved away are asked for
        inside = [r[0] for r in runs]
        where = dict(self.kept)
        for s in slots:
            i = bisect.bisect_right(inside, s) - 1
            if i >= 0 and s < runs[i][1]:
                continue
            v = struct.unpack_from("<I", self.base, s)[0]
            if not ROM + self.clean.code <= v < ROM + len(self.base):
                continue
            o = v - ROM
            start = self.clean.around(o)[0]
            if start in where:
                struct.pack_into("<I", out, s, to(ROM + where[start] + o - start))
        self._code(out, to)
        self._beginning(out, to)
        # the rest, behind
        noise = self._noise()
        self._first, self._known, self._scripts = [n[0] for n in noise], {h for _, h in self.kept}, self._script_part()
        for a, b, w in apart:
            out[w:w + b - a] = self.hack[a:b]
            self._addresses(out, a, b, w, to, noise)
        self.apart = apart
        return bytes(out)

    def _memory(self, runs) -> dict[int, int]:
        """The game's variables -> the original's: they move as well, with every new one"""
        votes: dict[int, Counter] = defaultdict(Counter)
        ram = lambda v: 0x02000000 <= v < 0x02040000 or 0x03000000 <= v < 0x03008000  # noqa: E731
        slots, lookup = self.clean.slots, bisect.bisect_left
        for a, b, d in runs:
            for s in slots[lookup(slots, a):lookup(slots, b)]:
                x, y = struct.unpack_from("<I", self.base, s)[0], struct.unpack_from("<I", self.hack, s + d)[0] if s + d + 4 <= len(self.hack) else 0
                if ram(x) and ram(y):
                    votes[y][x] += 1
        for a, c in self.points.items():
            if ram(a):
                for y, n in c.items():
                    if ram(y):
                        votes[y][a] += n
        return {y: c.most_common(1)[0][0] for y, c in votes.items()}

    def _code(self, out: bytearray, to) -> None:
        """Routines the author changed without changing their length: numbers in them, and what they name"""
        fs = sorted((o, s) for o, s, _ in self.clean.functions if o in self.line.to)
        slots = self.clean.slots
        for (o, s), (n, _) in zip(fs, fs[1:]):
            h = self.line.to[o]
            if n - o < s or self.line.to[n] - h != n - o or not 0.5 < self.line.score[o] < 1:
                continue
            for k in range(0, n - o, 2):
                a, b = self.line.mb[(o + k) // 2], self.line.mh[(h + k) // 2]
                if a != b and a >= 0 and b >= 0:
                    out[o + k:o + k + 2] = self.hack[h + k:h + k + 2]
            self._named(out, slots[bisect.bisect_left(slots, o):bisect.bisect_left(slots, n)], h - o, to)

    def _named(self, out: bytearray, slots: list[int], d: int, to) -> None:
        for s in slots:
            if not s & 3 and s + d + 4 <= len(self.hack):
                v = struct.unpack_from("<I", self.hack, s + d)[0]
                if v in self.memory or self._valid(v):
                    struct.pack_into("<I", out, s, self.memory[v] if v in self.memory else to(v))

    def _beginning(self, out: bytearray, to) -> None:
        """What a new game begins with stands in a few routines: where, with how much money, and what plays meanwhile. They are read by what they
        do, since they are often longer than they were, and the original's are written to do the same."""
        from .emerald_data import _arguments
        from .rom import Rom
        at = {k: v for k, v in self.clean.begin.items() if v is not None}
        sizes = {o: s for o, s, _ in self.clean.functions}
        hack, base = (Rom(x, "") for x in (self.hack, self.base))
        if at.get("warp") in self.code:
            w, h = at["warp"], self.code[at["warp"]]
            was, now = _arguments(base, w, sizes[w]), _arguments(hack, h, 60)
            if now and was and [x & 0xFFFF for x in now] != [x & 0xFFFF for x in was]:
                group, num, wid, x, y = (v & 0xFFFF for v in now)
                s = lambda v: v - (0x10000 if v & 0x8000 else 0)  # noqa: E731
                x, y, wid = s(x), s(y), s(wid) if wid < 0x80 else -1
                # mov and neg say all of it, up to the two calls; nobody runs this, it is only read
                put = lambda r, v: [0x2000 | r << 8 | (v if v >= 0 else -v) & 255, *([0x4240 | r << 3 | r] if v < 0 else [])]  # noqa: E731
                code = [*put(3, y), 0x9300, *put(3, x), *put(2, wid), *put(0, group), *put(1, num)]
                for c in [t for t in (_bl(self.base, k) for k in range(w, w + sizes[w] - 2, 2)) if t is not None][:2]:
                    n = c - (w + 4 + 2 * len(code)) - 4
                    code += [0xF000 | n >> 12 & 0x7FF, 0xF800 | n >> 1 & 0x7FF]
                if max(map(abs, (x, y, group, num, wid))) < 256 and 4 + 2 * len(code) <= sizes[w] + 2:
                    struct.pack_into(f"<{len(code)}H", out, w + 4, *code)
        pools = lambda d, o, n: [struct.unpack_from("<I", d, k)[0] for k in range(o + 3 & ~3, o + n - 3, 4)]  # noqa: E731
        if at.get("data") in self.code:
            o, n = at["data"], self.code[at["data"]]
            place = next((k for k in range(o + 3 & ~3, o + sizes[o] - 3, 4) if base.u32(k) == 3000), None)
            pay, amount = self.code.get(at.get("pay", -1)), None
            if pay is not None:
                for k in range(n, min(n + 0x300, len(self.hack) - 4), 2):
                    if _bl(self.hack, k) == pay:
                        amount = self._second(hack, k, n)
                        break
            elif (theirs := [v for v in pools(self.hack, n, sizes[o] + 64) if 0 < v < 1000000]) and 3000 not in theirs:       # Ruby writes it by itself
                new = [v for v in theirs if v not in pools(self.base, o, sizes[o]) and not 0xB000 <= v <= 0xF7FF and v % 10 == 0]
                amount = new[0] if len(new) == 1 else None
            if place and amount is not None and amount < 1000000:
                struct.pack_into("<I", out, place, amount)
        # which routine comes next, or plays while the first map comes up: one named in the place of another
        code = lambda v: v & 1 and ROM < v < ROM + self.used and v - ROM - 1 in self._back  # noqa: E731
        for key in ("scene", "first"):
            if at.get(key) not in self.code:
                continue
            o, n = at[key], self.code[at[key]]
            own = {k: base.u32(k) for k in range(o + 3 & ~3, o + sizes[o] - 3, 4) if base.u32(k) & 1 and base.u32(k) >> 24 == 8}
            theirs = list(dict.fromkeys(to(v) for v in pools(self.hack, n, sizes[o] + 8) if code(v)))
            gone, new = [k for k, v in own.items() if v not in theirs], [v for v in theirs if v not in own.values()]
            if len(gone) == 1 and new:
                struct.pack_into("<I", out, gone[0], new[0])

    def _second(self, hack, call: int, start: int) -> int | None:
        """The number a call is given as its second argument"""
        for k in range(call - 2, max(start, call - 16), -2):
            v, more = struct.unpack_from("<2H", self.hack, k)
            if v >> 8 == 0x49:
                return hack.u32((k + 4 & ~3) + 4 * (v & 255))
            if v >> 8 == 0x21:                         # and a shift somewhere before the call
                up = [x >> 6 & 31 for x in struct.unpack_from(f"<{(call - k) // 2}H", self.hack, k) if x & 0xF83F == 0o11]
                return (v & 255) << (up[0] if up else 0)
        return None

    def _noise(self) -> list[tuple[int, int]]:
        """Pictures, sounds and maps of the game: in them nothing is an address"""
        from .layout import _pictures
        out = _pictures(self.hack, 0x200)
        w = _words(self.hack[:self.used + 3 & ~3])
        for v in {x - ROM for x in w if self._valid(x) and not x & 3}:
            if v + 16 <= self.used:
                kind, rate, loop, size = w[v // 4], w[v // 4 + 1], w[v // 4 + 2], w[v // 4 + 3] if v // 4 + 3 < len(w) else 0
                if kind in (0, 1, 0x40000000) and 0x80000 <= rate < 0x8000000 and loop <= size and 64 < size < 0x100000 and v + 16 + size <= self.used:      # a sample
                    out.append((v + 16, v + 17 + size))
        try:
            from . import firered as fr
            from .rom import Rom
            rom = Rom(self.hack, "")
            for l in fr.read_maps(rom)["layouts"]:
                for t in (l["primary_tileset_offset"], l["secondary_tileset_offset"]):
                    if t is None:
                        continue
                    tiles, pals, metas, attrs = (rom.ptr_at(t + 4 + 4 * i) for i in range(4))
                    out += [(p, p + n) for p, n in ((tiles if not rom.u8(t) else None, 0x4000), (pals, 512), (metas, 0x2000), (attrs, 0x400)) if p is not None]
        except Exception:  # noqa: BLE001 - only makes the rest more careful
            pass
        # a picture is one thing: none goes on over the next that is known
        known = sorted(h for _, h in self.kept)
        out = sorted((a, min(b, next(iter(known[i:i + 1]), b))) for a, b in out for i in [bisect.bisect_right(known, a)])
        joined: list[tuple[int, int]] = []
        for a, b in out:
            if joined and a <= joined[-1][1]:
                joined[-1] = (joined[-1][0], max(b, joined[-1][1]))
            else:
                joined.append((a, b))
        return joined

    def _addresses(self, out: bytearray, a: int, b: int, w: int, to, noise) -> None:
        first = self._first

        def quiet(h: int) -> bool:
            i = bisect.bisect_right(first, h + 3) - 1
            return not (i >= 0 and h < noise[i][1])
        if a < self.clean.code:                       # its code: literal pools
            a2 = min(b, self.clean.code + 0x100000)
        hack, known, memory = self.hack, self._known, self.memory
        words = struct.unpack_from(f"<{(b - a) // 4}I", hack, a)
        good = [self._valid(v) for v in words]
        columns = self._columns(a, b)
        for i, v in enumerate(words):
            if good[i] and (i in columns or quiet(a + 4 * i)) and (i in columns or v - ROM in known or v & 1 and v - ROM - 1 < self.clean.code + 0x100000 or any(good[max(0, i - 8):i]) or any(good[i + 1:i + 9]) or not v & 3):
                struct.pack_into("<I", out, w + 4 * i, to(v))
            elif v in memory and quiet(a + 4 * i):
                struct.pack_into("<I", out, w + 4 * i, memory[v])
        # scripts: their addresses stand anywhere, behind certain commands
        lo, hi = self._scripts
        k = max(a, lo)
        while k < min(b, hi) - 6:
            gap = OP_ADDRESS.get(hack[k])
            if gap:
                v = struct.unpack_from("<I", hack, k + gap)[0]
                if (k + gap) & 3 and (self._valid(v) or v in memory):
                    struct.pack_into("<I", out, w + k + gap - a, memory[v] if v in memory else to(v))
                    k += gap + 4
                    continue
            k += 1

    def _columns(self, a: int, b: int) -> set[int]:
        """Words of a longer table that stand where its lines in the original have an address"""
        from math import gcd
        out: set[int] = set()
        if not hasattr(self, "_places"):
            self._places = sorted((h, o) for o, h in self.kept)
        i = bisect.bisect_left(self._places, (a, 0))
        slots = self.clean.slots
        while i < len(self._places) and self._places[i][0] < b:
            h, o = self._places[i]
            i += 1
            e = min(b, self._places[i][0] if i < len(self._places) else b)
            mine = slots[bisect.bisect_left(slots, o):bisect.bisect_left(slots, self.clean.around(o)[1])]
            g = gcd(*(x - mine[0] for x in mine)) if len(mine) > 1 else 0
            if g > 4 and not g & 3 and not (h + mine[0] - o) & 3 and e - h < 0x4000:
                out.update((k - a) // 4 for k in range(h + mine[0] - o, e - 3, g))
        return out

    def _script_part(self) -> tuple[int, int]:
        inside = [h for o, h in self.kept if self.clean.scripts[0] <= o < self.clean.scripts[1]]
        return (inside[0], inside[-1] + 0x4000) if inside else (0, 0)


class SettleOther(Settle):
    """The same for a game made with another compiler. It is lined up with the clean game made with that one (`build`), and that with the original:
    both are of one source, so the names say what is what, and the walk what has no name of its own. The files lie in another order there."""

    def __init__(self, clean: Clean, hack: bytes, build: Clean):
        self.other = Settle(build, hack)
        self.clean, self.base, self.hack = clean, clean.rom, hack
        self.points = {}
        self.used, self.alike, self.build = self.other.used, self.other.alike, build

    def _twins(self) -> None:
        """What of the original is what in the clean game of the other compiler"""
        clean, build = self.clean, self.build
        if build.twins:
            self.data, self.code_twins, _ = build.twins
            return
        two = object.__new__(Settle)
        two.clean, two.base, two.hack, two.used = clean, clean.rom, build.rom, len(build.rom.rstrip(b"\xff\0"))
        two.votes, two.at, two.routines = defaultdict(Counter), {}, defaultdict(Counter)
        same = {o: build.names[n] for n, o in clean.names.items() if n in build.names}
        two.points = {ROM + o: Counter({ROM + h: 100}) for o, h in same.items() if o >= clean.code}
        two.walk()
        self.data = {o: h for o, h in two.at.items() if h >= build.code}
        self.data.update({o: h for o, h in same.items() if o >= clean.code})
        # the compiler's own library stands behind the scripts: that is code, and each compiler has its own
        library = [(o, o + n) for o, n, _ in clean.functions if o >= clean.code]
        if library:
            lo, hi = min(library)[0], max(e for _, e in library)
            self.data = {o: h for o, h in self.data.items() if not lo <= o < hi}
        fs = {o for o, _, _ in clean.functions}
        self.code_twins = {o: h for o, h in same.items() if o in fs}
        for o, c in two.routines.items():
            self.code_twins.setdefault(o, c.most_common(1)[0][0])

    def find(self) -> None:
        self._twins()
        o = self.other
        o.find()
        self.code = {a: o.code[b] for a, b in self.code_twins.items() if b in o.code}
        kept = dict(o.kept)
        ins = [r[0] for r in o.runs]
        self.kept, self.runs, taken = [], [], set()
        for a, b in sorted(self.data.items()):
            i = bisect.bisect_right(ins, b) - 1
            run = o.runs[i] if i >= 0 and b < o.runs[i][1] else None
            if run is None:
                if b in kept:
                    self.kept.append((a, kept[b]))
                continue
            self.kept.append((a, b + run[2]))
            if b in taken:                             # two names for one thing: it has one place
                continue
            taken.add(b)
            n = min(self._shared(a, b), run[1] - b)
            if n <= 0:
                continue
            d = b + run[2] - a
            if self.runs and self.runs[-1][1] == a and self.runs[-1][2] == d:
                self.runs[-1] = (self.runs[-1][0], a + n, d)
            else:
                self.runs.append((a, a + n, d))

    def _shared(self, a: int, b: int) -> int:
        """How much of the thing at a both clean games have. What has no name counts to the thing before it: a compiler's own tables, that only
        its own code uses."""
        clean, build = self.clean, self.build
        if build.twins:
            return build.twins[2].get(a, 0)
        n, m = clean.around(a)[1] - a, build.around(b)[1] - b
        if n == m:
            return n
        n, k = min(n, m), 0
        at = {s - a for s in clean.slots[bisect.bisect_left(clean.slots, a):bisect.bisect_left(clean.slots, a + n)]}
        while k < n:
            if k in at:
                if k + 4 > n:
                    break
                x, y = (struct.unpack_from("<I", r, o + k)[0] - ROM for r, o in ((clean.rom, a), (build.rom, b)))
                if 0 < x < len(clean.rom):
                    start = clean.around(x)[0]
                    if x < clean.code:
                        own = self.code_twins.get(x & ~1, -2) + (x & 1)
                    else:
                        own = self.data.get(start, -1 << 30) + x - start
                    if own != y:
                        break
                k += 4
            elif clean.rom[a + k] != build.rom[b + k]:
                break
            else:
                k += 1
        return k & ~3 if k < n else n

    def changed(self) -> list[int]:
        twin = {b: a for a, b in self.code_twins.items()}
        return sorted({twin[o] for o in self.other.changed() if o in twin})

    def _script_part(self) -> tuple[int, int]:
        return self.other._script_part()

    def _code(self, out: bytearray, to) -> None:
        """Numbers the author changed in a routine: they are put into the original's where it is clear which are meant"""
        if self.build.print:
            return
        o, twin = self.other, {b: a for a, b in self.code_twins.items()}
        size = {a: s for a, s, _ in self.clean.functions}
        number = lambda h: h >> 13 == 1  # noqa: E731 - mov, cmp, add, sub with a number
        for f, s, _ in self.build.functions:
            if f not in o.line.to or f not in twin or not 0.5 < o.line.score.get(f, 0) < 1:
                continue
            h, a = o.line.to[f], twin[f]
            mine = struct.unpack_from(f"<{s // 2}H", self.build.rom, f)
            his = struct.unpack_from(f"<{s // 2}H", self.hack, h)
            code = [k for k in range(s // 2) if o.line.mb[f // 2 + k] >= 0]
            if any(mine[k] != his[k] and o.line.mb[f // 2 + k] != o.line.mh[h // 2 + k] and not (number(mine[k]) and mine[k] >> 8 == his[k] >> 8) for k in code):
                continue                               # more than numbers
            news: dict[int, set] = defaultdict(set)
            for k in code:
                if number(mine[k]):
                    news[mine[k] & 255].add(his[k] & 255)
            places = [k for k in range(a, a + size.get(a, 0), 2) if number(struct.unpack_from("<H", out, k)[0]) and self.clean_code(k)]
            for old, new in news.items():
                here = [k for k in places if out[k] == old]
                if len(new) == 1 and new != {old} and len(here) == sum(number(mine[k]) and mine[k] & 255 == old for k in code):
                    for k in here:
                        out[k] = next(iter(new))

    def clean_code(self, k: int) -> bool:
        """Is there an instruction at k, not a number the code keeps beside it?"""
        if not hasattr(self, "_pools"):
            self._pools = {s & ~3 for s in self.clean.slots if s < self.clean.code}
        return k & ~3 not in self._pools


def settle(rom: bytes, clean: Clean, build: Clean | None = None) -> tuple[bytes, dict]:
    """build: the clean game made with the compiler the author used, where that was another one"""
    s = SettleOther(clean, rom, build) if build else Settle(clean, rom)
    if s.alike < 0.25:
        raise NotFromSource(f"only {s.alike:.0%} of the original's routines are in it", s.alike)
    out = s.write()
    if len(s.kept) < len(clean.starts) // 4:
        raise NotFromSource(f"only {len(s.kept)} of the original's {len(clean.starts)} things were found in it, so little of Emerald is left", s.alike)
    return out, {"routines": round(s.alike, 3), "things": len(s.kept), "in_place": sum(b - a for a, b, _ in s.runs), "behind": sum(b - a for a, b, _ in s.apart), "settle": s}


MODERN = Path("/modern.gz")                            # where the app puts the print of the other build


def prepare(rom, base: Path, out: Path, say=print) -> tuple[str, dict]:
    """The game in the original's layout, written to `out`: (its path, what there is to tell)"""
    from . import text
    if all(any(text.encode(n).rstrip(b"\xff") in rom.data for n in (w, w.upper())) for w in ("Intrepid Sword", "Grookey")) and rom.data[0xAC:0xAE] == b"BP":
        raise NotFromSource("it was made with a pokeemerald-expansion older than 1.7, which has the engine already and doesn't say which one it is")
    clean = Clean.shipped(base.read_bytes())
    try:
        data, told = settle(rom.data, clean)
    except NotFromSource as first:
        if first.alike > 0.4:                          # it is this compiler's, so the other one has nothing to say
            raise
        say("      not with the compiler of the originals, so with the newer one")
        try:
            print_ = MODERN.read_bytes() if MODERN.is_file() else es.engine_print(f"{stem(clean.rom)}-modern.gz", say)
        except (es.SetupError, OSError) as e:
            raise NotFromSource(f"{first}, and the notes on the newer compiler's build could not be fetched ({e})") from None
        try:
            data, told = settle(rom.data, clean, Clean.printed(print_, clean))
        except NotFromSource as second:                # the one it is nearer to says why
            raise (first if first.alike >= second.alike else second) from None
    told["changed"] = told.pop("settle").changed()
    out.mkdir(parents=True, exist_ok=True)
    f = out / "game.gba"
    f.write_bytes(data)
    return str(f), told
