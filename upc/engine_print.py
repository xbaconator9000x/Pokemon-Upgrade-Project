"""What has to be known of a clean build to line a game up with it, without the build.

On a phone nobody can build an engine first. So the app has a print of each: of every instruction a hash of 12 bits, which 16 different
ones share (enough to tell where it is in a game, and nothing that could be run or read), where its routines begin and what they are called, and which address stands where. It
takes the place of the clean ROM in lineup.Lineup and graft_names.Names. tools/gen_engine_print.py writes them."""
from __future__ import annotations

import gzip
import json
import struct
from array import array
from itertools import accumulate

from .lineup import ROM, _bl, _words, masked

LIST = [0] + [((x * 0x9E3779B1 & 0xFFFFFFFF) >> 13) % 4095 + 1 for x in range(1, 65536)]       # with 8 bits a changed game is lined up wrongly here and there


def squash(m: array) -> array:
    """Masked halfwords -> their hashes; what is an address stays blank and nothing stays nothing"""
    h = LIST
    return array("i", [h[x] if x > 0 else x for x in m])


class Print:
    """`mb`: the hashes; `ref`: place -> the address that stands there (in code; of a call, where it goes); `tables`: {address of a table: [(how far in, routine)]};
    `second`: {place of a call: number it is given as its second argument}; `table`: as graft_names.symbols"""

    def __init__(self, mb: array, ref: dict[int, int], tables: dict[int, list[tuple[int, int]]], second: dict[int, int | None], table: dict[str, tuple[int, int, str]], more: dict | None = None):
        self.mb, self.ref, self.tables, self.second, self.table, self.more = mb, ref, tables, second, table, more or {}

    @classmethod
    def take(cls, rom: bytes, table: dict[str, tuple[int, int, str]], ask: tuple[str, ...] = (), more: dict | None = None) -> "Print":
        from .graft_names import _second
        code = [(a - ROM, s) for a, s, t in table.values() if t == "FUNC" and a >> 24 in (8, 9) and s >= 4]
        end = max(o + s for o, s in code)
        m = masked(rom[:end + 64 & ~3])
        w = _words(rom[:end + 64 & ~3])
        ref: dict[int, int] = {}
        for i, x in enumerate(m):
            if x == -1 and (t := _bl(rom, 2 * i)) is not None:
                ref[2 * i] = ROM + t + 1
            elif x == -2 and not i & 1:
                ref[2 * i] = w[i // 2]
        inside = bytearray(len(m))                     # only routines are asked about: what lies between them is left out
        for o, s in code:
            e = min(len(m), (o + s + 33) // 2)         # and a little behind: a short routine is told by the one that follows too
            inside[o // 2:e] = b"\1" * (e - o // 2)
        mb = squash(m)
        for i in range(len(mb)):
            if not inside[i]:
                mb[i] = 0
        ref = {o: v for o, v in ref.items() if inside[o // 2]}
        covered = {o // 2 + k for o in ref for k in (0, 1)}
        for i, x in enumerate(mb):
            if x < 0 and i not in covered:
                mb[i] = 0
        tables = {}
        for a, size, t in table.values():
            if t == "OBJECT" and a >> 24 in (8, 9) and size <= 0x4000:
                mine = [(k, v) for k, v in ((k, struct.unpack_from("<I", rom, a - ROM + k)[0]) for k in range(0, size - 3, 4)) if v & 1 and v >> 24 == 8]
                if mine:
                    tables[a] = mine
        want = {table[n][0] | 1 for n in ask if n in table}
        second = {o: _second(rom, o) for o, v in ref.items() if v in want and mb[o // 2] == -1}
        return cls(mb, ref, tables, second, table, more)

    # ---- as a file
    def dump(self) -> bytes:
        calls = sorted(o for o in self.ref if self.mb[o // 2] == -1)
        words = sorted(o for o in self.ref if self.mb[o // 2] == -2)
        steps = lambda xs: [b - a for a, b in zip([0, *xs], xs)]  # noqa: E731
        kinds = ("FUNC", "OBJECT", "NOTYPE")
        rows = sorted((a, s, kinds.index(t), n) for n, (a, s, t) in self.table.items())
        head = {"len": len(self.mb), "calls": steps(calls), "to": steps([self.ref[o] for o in calls]), "words": steps(words), "at": steps([self.ref[o] for o in words]),
                "tables": [[a, [x for p in t for x in p]] for a, t in sorted(self.tables.items())], "second": sorted(self.second.items()),
                "names": [steps([r[0] for r in rows]), [r[1] for r in rows], [r[2] for r in rows], " ".join(r[3] for r in rows)], "more": self.more}
        j = json.dumps(head, separators=(",", ":")).encode()
        xs = [x if x > 0 else 0 for x in self.mb] + [0] * (len(self.mb) & 1)
        return gzip.compress(struct.pack("<I", len(j)) + j + bytes(x & 255 for x in xs) + bytes(a >> 8 | b >> 8 << 4 for a, b in zip(xs[::2], xs[1::2])), 9, mtime=0)

    @classmethod
    def load(cls, data: bytes) -> "Print":
        d = gzip.decompress(data)
        n = struct.unpack_from("<I", d)[0]
        h = json.loads(d[4:4 + n])
        size = h["len"] + 1 & ~1
        high = d[4 + n + size:]
        mb = array("i", [x | (high[i >> 1] >> 4 * (i & 1) & 15) << 8 for i, x in enumerate(d[4 + n:4 + n + h["len"]])])
        run = lambda xs: list(accumulate(xs))  # noqa: E731
        ref = dict(zip(run(h["calls"]), run(h["to"])))
        for o in ref:
            mb[o // 2] = mb[o // 2 + 1] = -1
        words = dict(zip(run(h["words"]), run(h["at"])))
        for o in words:
            mb[o // 2] = mb[o // 2 + 1] = -2
        kinds = ("FUNC", "OBJECT", "NOTYPE")
        a, s, t, names = h["names"]
        return cls(mb, ref | words, {a: list(zip(x[::2], x[1::2])) for a, x in h["tables"]}, dict(h["second"]), {m: (x, y, kinds[z]) for x, y, z, m in zip(run(a), s, t, names.split(" "))}, h["more"])
