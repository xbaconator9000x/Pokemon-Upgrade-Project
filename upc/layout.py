"""FireRed 1.1 and LeafGreen games in FireRed 1.0's layout.

The four games are one program with a few hundred things of another length, so everything behind those lies some bytes further. The rules that read
a hack's code, and the part that carries its own routines, know FireRed 1.0's addresses. `to_firered` gives the same game with everything where
FireRed 1.0 has it and every address in it corrected; what is the hack's own stays where it is. LeafGreen's words, pictures and tables stay
LeafGreen's: only the places change.

data/layouts.json.gz (tools/gen_layouts.py) has, for each game: runs [from, to, length], things too long for their place in FireRed 1.0
("apart": they go behind the end of the ROM), where the original keeps addresses and calls, and where things begin. The first are exact. An address
the hack wrote somewhere else is known by the clean ROM (it was not there) and by what it leads to."""
from __future__ import annotations

import bisect
import gzip
import json
import re
import struct
from itertools import accumulate
from pathlib import Path

from .rom import MOVED

ROM = 0x08000000
DATA = Path(__file__).parent / "data" / "layouts.json.gz"
SCRIPTS = (0x160000, 0x1E9000)                # the original's scripts and their texts
BATTLE = (0x1C6968, 0x1DC000)
TAKES_ADDRESS = {4, 5, 0x0F, 0x23, 0x24, 0x67, 0x78, 0x79}    # call, goto, loadword, callnative, gotonative, message ...


def steps(rows: list[int]) -> list[int]:
    return [b - a for a, b in zip([0] + rows, rows)]


class Moves:
    """offset -> offset, for what the original has; the hack's own stays."""

    def __init__(self, runs, apart, end: int) -> None:
        rows, at = [tuple(r) for r in runs], end
        self.apart = []
        for o, n in apart:
            at = (at + 3 & ~3) + (o & 3)
            rows.append((o, at, n))
            self.apart.append((o, at, n))
            at += n
        self.end = at
        self.rows = sorted(rows)
        self.first = [r[0] for r in self.rows]

    def run(self, o: int):
        i = bisect.bisect_right(self.first, o) - 1
        return self.rows[i] if i >= 0 and o < self.rows[i][0] + self.rows[i][2] else None

    def __call__(self, o: int) -> int:
        r = self.run(o)
        if r is None:                                                    # one past the end of a thing is its end
            r = self.run(o - 1)
            return o if r is None or r[1] == r[0] or r[0] + r[2] >= 0x700000 else o + r[1] - r[0]
        return o + r[1] - r[0]


def call_target(d: bytes, o: int) -> int | None:
    a, b = struct.unpack_from("<2H", d, o)
    if a >> 11 != 0x1E or b >> 11 != 0x1F:
        return None
    n = (a & 0x7FF) << 12 | (b & 0x7FF) << 1
    return o + 4 + n - (1 << 23 if n & 1 << 22 else 0)


def call(frm: int, to: int) -> bytes | None:
    n = to - frm - 4
    return struct.pack("<2H", 0xF000 | n >> 12 & 0x7FF, 0xF800 | n >> 1 & 0x7FF) if -(1 << 22) <= n < 1 << 22 else None


def key_of(rom) -> str | None:
    """The table a game needs, None for FireRed 1.0 and everything that is not one of the four."""
    k = f"{rom.game_code}{rom.revision}"
    return k if k in ("BPRE1", "BPGE0", "BPGE1") and not rom.code_moved and MOVED not in rom.data[0xB5:0xBB] else None


def load(key: str) -> dict:
    return json.loads(gzip.decompress(DATA.read_bytes()))[key]


def _packed(d: bytes, o: int) -> int | None:
    """The length of the LZ77 stream at o."""
    size, p, n = int.from_bytes(d[o + 1:o + 4], "little"), o + 4, 0
    if not 32 <= size <= 0x20000 or size & 3:
        return None
    try:
        while n < size:
            flags = d[p]
            p += 1
            for b in range(8):
                if n >= size:
                    break
                if flags & 0x80 >> b:
                    if ((d[p] & 15) << 8 | d[p + 1]) + 1 > n:
                        return None
                    n += (d[p] >> 4) + 3
                    p += 2
                else:
                    n, p = n + 1, p + 1
    except IndexError:
        return None
    return p - o


def _pictures(d: bytes, lo: int) -> list[tuple[int, int]]:
    """The compressed pictures something points at: noise, in which nothing is an address."""
    out, seen = [], set()
    for m in re.finditer(rb"(?=([\x00-\xff]{3}[\x08\x09]))", d):
        o = int.from_bytes(m[1], "little") - ROM
        if o < lo or o & 3 or o in seen or o + 8 > len(d) or d[o] != 0x10:
            continue
        seen.add(o)
        if n := _packed(d, o):
            out.append((o, o + n))
    p = rb"[\x00-\xff]{3}[\x08\x09]"                                      # and the maps themselves: width, height, border, blocks, two tilesets
    for m in re.finditer(rb"(?=([\x01-\xff][\x00\x01]\x00\x00[\x01-\xff][\x00\x01]\x00\x00" + p * 4 + rb"))", d):
        w, h, _, o = struct.unpack_from("<4I", m[1])
        o -= ROM
        if m.start() & 3 == 0 and w * h <= 0x2800 and o + 2 * w * h <= len(d):
            out.append((o, o + 2 * w * h))
    out.sort()
    joined: list[tuple[int, int]] = []
    for a, b in out:
        if joined and a <= joined[-1][1]:
            joined[-1] = (joined[-1][0], max(b, joined[-1][1]))
        else:
            joined.append((a, b))
    return joined


def _together(data: bytes, clean: bytes, t: dict, starts: list[int]) -> tuple[list, list]:
    """(runs, apart) for this hack: where it wrote across the border between two things that end up away from each other, both go
    behind the ROM in one piece."""
    rows = sorted([(o, to, n) for o, to, n in t["runs"]] + [(o, None, n) for o, n in t["apart"]], key=lambda r: r[0])
    cut = []
    for a, b in zip(rows, rows[1:]):
        x = b[0]
        if a[0] + a[2] != x or a[1] is None and b[1] is None or not 0x200 <= x or x < SCRIPTS[0] and x > 0x1000 or data[x - 8:x + 8] == clean[x - 8:x + 8]:
            continue
        i = bisect.bisect_left(starts, x)
        j = bisect.bisect_right(starts, x)
        lo, hi = starts[i - 1], starts[j] if j < len(starts) else x
        while i > 1 and x - lo < 0x2000 and data[lo:starts[i]] != clean[lo:starts[i]] and x - starts[i - 2] < 0x2000 and starts[i - 2] >= a[0]:     # all the hack rewrote around it
            i -= 1
            lo = starts[i - 1]
        while j + 1 < len(starts) and data[starts[j - 1]:hi] != clean[starts[j - 1]:hi] and starts[j + 1] - x < 0x2000 and starts[j + 1] <= b[0] + b[2]:
            j += 1
            hi = starts[j]
        if hi - lo < 0x8000:
            cut.append((max(lo, a[0]), min(hi, b[0] + b[2])))
    if not cut:
        return t["runs"], t["apart"]
    joined: list[list[int]] = []
    for lo, hi in cut:
        if joined and lo <= joined[-1][1]:
            joined[-1][1] = max(hi, joined[-1][1])
        else:
            joined.append([lo, hi])
    runs, apart = [], [[lo, hi - lo] for lo, hi in joined]
    for o, to, n in rows:
        parts, at = [], o
        for lo, hi in joined:
            if lo < o + n and hi > o:
                if at < lo:
                    parts.append((at, lo - at))
                at = max(at, hi)
        if at < o + n:
            parts.append((at, o + n - at))
        for x, k in parts:
            (runs.append([x, to + x - o, k]) if to is not None else apart.append([x, k]))
    return runs, sorted(apart)


def rebase(data: bytes, clean: bytes, t: dict) -> tuple[bytes, dict]:
    """(the ROM in the other layout, what was done). `clean` is the original of the game `data` was made from."""
    size = max(len(data), 0x1000000)
    data = data.ljust(size, b"\xff")
    starts = list(accumulate(t["starts"]))
    runs, apart = _together(data, clean, t, starts)
    here = Moves(runs, apart, size)
    tail = here.end - size
    if size == 0x2000000 and tail:                                       # no room behind the ROM: in the last stretch nothing uses
        free = data.rfind(b"\xff" * (tail + 64))
        if free < 0:
            raise ValueError("the ROM is full to the last byte")
        here = Moves(runs, apart, free + 32 & ~3)
    out = bytearray(max(size, here.end + 15 & ~15 if here.end > size else size))
    out[:] = data + b"\xff" * (len(out) - size)
    top = t["end"]
    out[:top] = bytes(top)
    for o, to, n in here.rows:
        if o >= 0xD00000:
            out[to:to + n] = data[o:o + n]
    for o, to, n in here.rows:
        if o < 0xD00000:
            out[to:to + n] = data[o:o + n]
    starts = set(starts)
    words, calls = list(accumulate(t["words"])), list(accumulate(t["calls"]))
    rep = {"addresses": 0, "calls": 0, "own": 0, "unsure": []}
    done: set[int] = set()

    def put(o: int, v: int) -> None:
        struct.pack_into("<I", out, here(o), v)
        done.update((o, o + 1, o + 2, o + 3))

    def moved(v: int) -> int:
        return ROM + here(v - ROM & ~1) + (v & 1) if (v - ROM) & 1 and here.run(v - ROM - 1) and v - ROM not in starts else ROM + here(v - ROM)

    for o in words:
        v = struct.unpack_from("<I", data, o)[0]
        if ROM <= v < ROM + 0x1000000:
            put(o, moved(v))
            rep["addresses"] += 1
    known_calls = set(calls)
    changed = lambda o: data[o:o + 4] != clean[o:o + 4]
    fresh = [o for o in range(0x200, 0x160000, 2) if data[o:o + 4] != clean[o:o + 4] and o not in known_calls]
    for o in calls + fresh:
        to = call_target(data, o)
        if to is None or not 0 <= to < size or here(o) - o == here(to) - to:
            continue
        if o not in known_calls and to not in starts and to < top:
            continue
        if c := call(here(o), here(to)):
            out[here(o):here(o) + 4] = c
            rep["calls"] += 1
    noise = _pictures(data, top)
    first = [a for a, _ in noise]
    end = len(data.rstrip(b"\xff"))
    maybe = []
    for m in re.finditer(rb"(?=([\x00-\xff]{3}\x08))", data[:end]):
        o = m.start()
        if o in done or o < 0x200 or o & 3 and not (SCRIPTS[0] <= o < SCRIPTS[1] or top <= o < 0xD00000 or o >= 0xEB0000):
            continue
        v = int.from_bytes(m[1], "little")
        at = v - ROM
        if moved(v) == v or not changed(o) and o < len(clean) and not top <= o < 0xD00000:
            continue
        i = bisect.bisect_right(first, o) - 1
        if i >= 0 and o < noise[i][1]:
            continue
        exact = at in starts or at & 1 and at - 1 in starts and at < SCRIPTS[0]
        script = SCRIPTS[0] <= at < SCRIPTS[1]
        said = data[o - 1] in TAKES_ADDRESS or data[o - 2] in (6, 7) and data[o - 1] <= 5 or data[o - 2] == 0x0F and data[o - 1] <= 3 or data[o - 3] in (0x4F, 0x50) and data[o - 1] == 0
        held = o + 4 <= top and clean[o + 3] == 8 and (was := int.from_bytes(clean[o:o + 4], "little") - ROM) in starts and was  # an address was here before
        row = o & 3 == 0 and max(m[1]) > 0x0F and (data[o - 1] in (8, 9) and data[o + 7:o + 8] in (b"\x08", b"\x09") or data[o - 5] in (8, 9) and data[o + 11:o + 12] in (b"\x08", b"\x09"))
        among = BATTLE[0] <= o < BATTLE[1] and BATTLE[0] <= at < BATTLE[1]      # moves' scripts and animations, the trainers' thinking
        if held or row or among or said and (script or exact and data[o - 1] in (0x23, 0x24)) or o & 3 == 0 and (exact or _loaded(data, o)):
            if not {o, o + 1, o + 2, o + 3} & done:
                put(o, moved(v))
                rep["own"] += 1
        elif exact:
            maybe.append((o, v, script))
    for o, v, script in maybe:                                           # a table in the scripts: its rows do not begin at a multiple of four
        if script and not {o, o + 1, o + 2, o + 3} & done and data[(o & ~3) + 3] not in (8, 9):
            put(o, moved(v))
            rep["own"] += 1
        else:
            rep["unsure"].append(o)
    rep["unsure"] = len(rep["unsure"])
    return bytes(out), rep


def _loaded(d: bytes, o: int) -> bool:
    """Is the word at o one that code in front of it loads (ldr rN, [pc, #n])?"""
    for p in range(max(0, o - 1024) & ~1, o, 2):
        if d[p + 1] >> 3 == 9 and (p + 4 & ~3) + 4 * d[p] == o:
            return True
    return False


def to_firered(data: bytes, clean: bytes, key: str, t: dict | None = None) -> tuple[bytes, dict]:
    """The game in FireRed 1.0's layout. Its header says so: it still is a LeafGreen game, but no longer revision 1 of anything."""
    out, rep = rebase(data, clean, t or load(key))
    out = bytearray(out)
    out[0xBC] = 0
    if key.startswith("BPGE"):
        out[0xAC:0xB0], out[0xB5:0xBB] = b"BPGE", MOVED
    return bytes(out), rep


def prepare(rom, base: str, map_file: str, folder: Path) -> tuple[str, str, str, dict]:
    """The three files the converter works from, written anew: (game, clean game, linker map, what was done)."""
    key, folder = key_of(rom), Path(folder)
    clean, t = Path(base).read_bytes(), load(key)
    folder.mkdir(parents=True, exist_ok=True)
    now, rep = to_firered(rom.data, clean, key, t)
    old, _ = to_firered(clean, clean, key, t)
    (folder / "game.gba").write_bytes(now)
    (folder / "clean.gba").write_bytes(old)
    (folder / Path(map_file).name).write_text(map_text(Path(map_file).read_text(), t, max(0x1000000, len(clean))))
    return str(folder / "game.gba"), str(folder / "clean.gba"), str(folder / Path(map_file).name), rep


def map_text(text: str, t: dict, size: int) -> str:
    """A linker map (or list of names) with the addresses of the other layout."""
    here = Moves(t["runs"], t["apart"], size)
    return re.sub(r"(\b0x(?:0{8})?|\b)(08[0-9a-f]{6})\b", lambda m: m[1] + f"{ROM + here(int(m[2], 16) - ROM):08x}", text)
