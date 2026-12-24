"""Moving tiles (flowers, water, fountains): what the hack's own code copies into video memory, frame by frame.

A tileset's animation is code: a callback that, on some frames, asks for a run of tiles to be copied from the ROM. The converter used to
keep the expansion's callbacks and frames, so a hack that redrew its flowers got FireRed's over them, with FireRed's water in the corners.

Here the game's own routine is run instead (InitTilesetAnimations once, then UpdateTilesetAnimations for every frame until the pattern
repeats) and the copies it asks for are written down. That covers callbacks the hack wrote and engines that replaced the whole system
(CFRU's and Ash Gray's record tables), without knowing how any of them work. The result is a table for each tileset and one small
player in the port's src/tileset_anims.c.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

EW, IW, ROM = 0x02000000, 0x03000000, 0x08000000
M32 = 0xFFFFFFFF
FAKE_LAYOUT, STACK = 0x0203F800, IW + 0x7F00
MAP_HEADER = 0x02036DFC                                   # gMapHeader (FireRed)
SAVE_BLOCKS = ((0x03005008, 0x0202552C), (0x0300500C, 0x02024588))
UPDATE = 0x0806FFBC                                       # UpdateTilesetAnimations in FireRed 1.0; InitTilesetAnimations is 0x20 before it
_UPDATE_CODE = re.compile(rb"\x10\xb5....\x14\x4a\x10\x88\x01\x30\x10\x80\x13\x49\x00\x04\x00\x0c\x09\x88\x88\x42", re.S)
VRAM, VRAM_END = 0x06000000, 0x06008000                   # the 1024 tiles of the map's background


class Lost(Exception):
    """The code did something this small machine does not do."""


class Cpu:
    """Enough of a Thumb processor to run the game's own routines on a blank memory."""

    def __init__(self, rom: bytes):
        self.rom, self.ew, self.iw = rom, bytearray(0x40000), bytearray(0x8000)

    def _at(self, a: int):
        k = a >> 24
        if k == 2:
            return self.ew, a & 0x3FFFF
        if k == 3:
            return self.iw, a & 0x7FFF
        if 8 <= k < 10:
            return self.rom, a - ROM
        return None, 0

    def rd(self, a: int, n: int) -> int:
        m, o = self._at(a)
        return 0 if m is None else int.from_bytes(m[o:o + n], "little")

    def wr(self, a: int, v: int, n: int) -> None:
        m, o = self._at(a)
        if m is not None and m is not self.rom:
            m[o:o + n] = (v & ((1 << 8 * n) - 1)).to_bytes(n, "little")

    def _swi(self, n: int, r: list) -> None:
        if n == 6:
            a, b = ((x ^ 0x80000000) - 0x80000000 for x in r[:2])
            if not b:
                raise Lost("division by zero")
            q = abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
            r[0], r[1], r[3] = q & M32, (a - q * b) & M32, abs(q)
        elif n in (0xB, 0xC):
            size = 4 if n == 0xC or r[2] & 1 << 26 else 2
            for i in range(r[2] & 0x1FFFFF):
                self.wr(r[1] + size * i, self.rd(r[0] + (0 if r[2] & 1 << 24 else size * i), size), size)
        else:
            raise Lost(f"swi {n}")

    def call(self, pc: int, r0: int = 0, r1: int = 0, budget: int = 40000) -> int:
        r = [r0, r1] + [0] * 14
        r[13], r[14] = STACK, 1
        N = Z = C = V = False
        rom, rd, wr = self.rom, self.rd, self.wr
        pc &= ~1
        for _ in range(budget):
            if pc < 0x100:
                return r[0]
            m, o = self._at(pc)
            if m is None or o + 2 > len(m):
                raise Lost(f"ran into {pc:#x}")
            w = m[o] | m[o + 1] << 8
            nxt, t = pc + 2, w >> 11
            d, s = w & 7, w >> 3 & 7
            res = None
            if t < 3:                                     # shifts by a number
                k, v = w >> 6 & 31, r[s]
                if t == 0:
                    if k:
                        C = bool(v >> (32 - k) & 1)
                    res = v << k & M32
                elif t == 1:
                    k = k or 32
                    C, res = bool(v >> (k - 1) & 1), v >> k
                else:
                    k = k or 32
                    sv = v - (1 << 32) if v >> 31 else v
                    C, res = bool(sv >> (k - 1) & 1), sv >> k & M32
                r[d] = res
            elif t == 3 or t in (4, 5, 6, 7):
                if t == 3:
                    a, b, sub = r[s], (w >> 6 & 7 if w & 0x400 else r[w >> 6 & 7]), w & 0x200
                    dst = d
                else:
                    dst = w >> 8 & 7
                    a, b, sub = r[dst], w & 255, t in (5, 7)
                    if t == 4:
                        a, sub = 0, 0
                if sub:
                    res = (a - b) & M32
                    C, V = a >= b, bool(((a ^ b) & (a ^ res)) >> 31)
                else:
                    res = (a + b) & M32
                    if t != 4:
                        C, V = a + b > M32, bool((~(a ^ b) & (a ^ res)) >> 31 & 1)
                if t != 5:
                    r[dst] = res
            elif t == 8 and not w & 0x400:                # register arithmetic
                op, a, b = w >> 6 & 15, r[d], r[s]
                keep = True
                if op == 0: res = a & b
                elif op == 1: res = a ^ b
                elif op in (2, 3, 4, 7):
                    k = b & 255
                    if op == 2:
                        if k: C = bool(a << k >> 32 & 1)
                        res = a << k & M32 if k < 33 else 0
                    elif op == 3:
                        if k: C = bool(a >> (k - 1) & 1)
                        res = a >> k
                    elif op == 4:
                        sv, k2 = (a - (1 << 32) if a >> 31 else a), min(k, 32)
                        if k: C = bool(sv >> (k2 - 1) & 1)
                        res = sv >> k2 & M32
                    else:
                        k &= 31
                        res = (a >> k | a << (32 - k)) & M32 if k else a
                        if b & 255: C = bool(res >> 31)
                elif op in (5, 6):
                    b2 = b if op == 5 else ~b & M32
                    full = a + b2 + C
                    res = full & M32
                    C, V = full > M32, bool((~(a ^ b2) & (a ^ res)) >> 31 & 1)
                elif op == 8: res, keep = a & b, False
                elif op == 9:
                    res = -b & M32
                    C, V = b == 0, b == 0x80000000
                elif op == 10:
                    res, keep = (a - b) & M32, False
                    C, V = a >= b, bool(((a ^ b) & (a ^ res)) >> 31)
                elif op == 11:
                    res, keep = (a + b) & M32, False
                    C, V = a + b > M32, bool((~(a ^ b) & (a ^ res)) >> 31 & 1)
                elif op == 12: res = a | b
                elif op == 13: res = a * b & M32
                elif op == 14: res = a & ~b
                else: res = ~b & M32
                if keep:
                    r[d] = res
            elif t == 8:                                  # high registers and bx
                op, h, q = w >> 8 & 3, w >> 3 & 15, w >> 4 & 8 | d
                v = pc + 4 if h == 15 else r[h]
                if op == 3:
                    if v and not v & 1 and v > 0x100:
                        raise Lost("ARM code")
                    if w & 0x80:
                        r[14] = pc + 3
                    nxt = v & ~1
                elif op == 1:
                    a = r[q]
                    x = (a - v) & M32
                    N, Z, C, V = bool(x >> 31), not x, a >= v, bool(((a ^ v) & (a ^ x)) >> 31)
                else:
                    v = v if op == 2 else ((pc + 4 if q == 15 else r[q]) + v) & M32
                    if q == 15:
                        nxt = v & ~1
                    else:
                        r[q] = v
            elif t == 9:
                r[w >> 8 & 7] = rd((pc + 4 & ~3) + (w & 255) * 4, 4)
            elif t in (10, 11):
                a, op = (r[s] + r[w >> 6 & 7]) & M32, w >> 9 & 7
                if op < 3: wr(a, r[d], (4, 2, 1)[op])
                elif op == 3:
                    v = rd(a, 1); r[d] = v | 0xFFFFFF00 if v & 128 else v
                elif op == 7:
                    v = rd(a, 2); r[d] = v | 0xFFFF0000 if v & 0x8000 else v
                else: r[d] = rd(a, {4: 4, 5: 2, 6: 1}[op])
            elif 12 <= t <= 17:
                size = (4, 4, 1, 1, 2, 2)[t - 12]
                a = (r[s] + (w >> 6 & 31) * size) & M32
                if t & 1: r[d] = rd(a, size)
                else: wr(a, r[d], size)
            elif t in (18, 19):
                a = (r[13] + (w & 255) * 4) & M32
                if t == 19: r[w >> 8 & 7] = rd(a, 4)
                else: wr(a, r[w >> 8 & 7], 4)
            elif t in (20, 21):
                r[w >> 8 & 7] = ((pc + 4 & ~3) if t == 20 else r[13]) + (w & 255) * 4 & M32
            elif w >> 8 == 0xB0:
                r[13] += (w & 127) * (-4 if w & 128 else 4)
            elif w >> 9 == 0x5A:                          # push
                lst = [i for i in range(8) if w >> i & 1] + ([14] if w & 256 else [])
                r[13] -= 4 * len(lst)
                for k, i in enumerate(lst):
                    wr(r[13] + 4 * k, r[i], 4)
            elif w >> 9 == 0x5E:                          # pop
                for i in [i for i in range(8) if w >> i & 1]:
                    r[i] = rd(r[13], 4)
                    r[13] += 4
                if w & 256:
                    nxt = rd(r[13], 4) & ~1
                    r[13] += 4
            elif t in (24, 25):
                b = w >> 8 & 7
                a = r[b]
                lst = [i for i in range(8) if w >> i & 1]
                for k, i in enumerate(lst):
                    if t == 24: wr(a + 4 * k, r[i], 4)
                    else: r[i] = rd(a + 4 * k, 4)
                if t == 24 or b not in lst:
                    r[b] = a + 4 * len(lst) & M32
            elif t in (26, 27):
                k = w >> 8 & 15
                if k == 15:
                    self._swi(w & 255, r)
                elif k == 14:
                    raise Lost("not an instruction")
                elif (Z, not Z, C, not C, N, not N, V, not V, C and not Z, not C or Z, N == V, N != V, not Z and N == V, Z or N != V)[k]:
                    nxt = pc + 4 + 2 * ((w & 255) - (256 if w & 128 else 0))
            elif t == 28:
                nxt = pc + 4 + 2 * ((w & 0x7FF) - (0x800 if w & 0x400 else 0))
            elif t == 30:
                w2 = m[o + 2] | m[o + 3] << 8
                k = (w & 0x7FF) << 12 | (w2 & 0x7FF) << 1
                r[14] = pc + 5
                nxt = pc + 4 + k - (1 << 23 if k & 1 << 22 else 0)
            else:
                raise Lost(f"{w:#06x} at {pc:#x}")
            if res is not None:
                N, Z = bool(res >> 31), not res
            pc = nxt
        raise Lost("never came back")


def find(rom) -> int | None:
    """UpdateTilesetAnimations of this ROM: by its code, or where FireRed 1.0 has it when the hack rewrote the routine."""
    m = _UPDATE_CODE.search(rom.data)
    if m:
        return ROM + m.start()
    return UPDATE if rom.game_code == "BPRE" and rom.revision == 0 else None


def record(rom, tileset: int, secondary: bool, limit: int = 1024) -> tuple[int, list[tuple]] | None:
    """(length of the pattern in frames, [(frame, order, first tile, bytes, ROM offset)]) of the tileset header at `tileset`, or None when its
    code cannot be followed. A tileset that does not move gives (0, [])."""
    upd = find(rom)
    if upd is None:
        return None
    lit = lambda a: struct.unpack_from("<I", rom.data, a - ROM)[0]
    count, queue = lit(upd - 0x70), lit(upd - 0x6C)       # AppendTilesetAnimToBuffer's two addresses
    if count >> 24 != 3 or queue >> 24 not in (2, 3):   # the hack rewrote that routine too
        count, queue = 0x03000FAC, 0x02037108
    longest = count + (8 if secondary else 4)
    cpu = Cpu(rom.data)
    for at, to in SAVE_BLOCKS:
        cpu.wr(at, to, 4)
    cpu.wr(MAP_HEADER, FAKE_LAYOUT, 4)
    cpu.wr(FAKE_LAYOUT + (20 if secondary else 16), ROM + tileset, 4)
    by: dict[int, list] = {}
    try:
        cpu.call(upd - 0x20)
        n = cpu.rd(longest, 2) or limit
        total = min(n, 4 * limit)
        for f in range(1, total + 1):
            cpu.call(upd)
            for i in range(min(cpu.rd(count, 1), 20)):
                src, dest, size = cpu.rd(queue + 12 * i, 4), cpu.rd(queue + 12 * i + 4, 4), cpu.rd(queue + 12 * i + 8, 2)
                if VRAM <= dest < VRAM_END and ROM < src < ROM + rom.size - size and size and not dest & 31 and dest + size <= VRAM_END:
                    by.setdefault(f, []).append(((dest - VRAM) // 32, size, src - ROM))
                elif size:
                    return None                           # from RAM, or to somewhere that is not the map's tiles
            if f in (limit, 2 * limit) and n > f and by:  # a long count is usually a short pattern many times over
                p = _repeats(by, f, n)
                if p and 2 * p <= f:
                    return _cut(by, p)
    except Lost:
        return None
    return _cut(by, _repeats(by, total, n) or total) if by else (0, [])


def _repeats(by: dict[int, list], seen: int, count: int) -> int | None:
    """The shortest length that explains frames 1 to `seen`, and that fits the game's own count (`count` frames, then from the start)."""
    first = min(by)
    for p in range(1, seen + 1):
        if not count % p and first <= p and all(by.get(f) == by.get(f - p) for f in range(p + 1, seen + 1)):
            return p
    return None


def _cut(by: dict[int, list], p: int) -> tuple[int, list]:
    return p, sorted((f % p, k, *s) for f in range(1, p + 1) for k, s in enumerate(by.get(f, [])))


PLAYER = """
// UPC: the hack's own moving tiles. Each table was written down from the hack's code (upc.tileset_anims): on `time` of every `length`
// frames, `size` bytes of tiles go to tile `tile` of the map.
struct UpcTileStep { u16 time; u16 tile; u16 size; const u16 *tiles; };
struct UpcTileAnim { u16 length; u16 count; const struct UpcTileStep *steps; };

static EWRAM_DATA const struct UpcTileAnim *sUpcPrimaryAnim = NULL;
static EWRAM_DATA const struct UpcTileAnim *sUpcSecondaryAnim = NULL;

static void UpcPlayTiles(const struct UpcTileAnim *anim, u16 timer)
{
    u32 lo = 0, hi = anim->count;

    while (lo < hi)
    {
        u32 mid = (lo + hi) / 2;
        if (anim->steps[mid].time < timer)
            lo = mid + 1;
        else
            hi = mid;
    }
    for (; lo < anim->count && anim->steps[lo].time == timer; lo++)
        AppendTilesetAnimToBuffer(anim->steps[lo].tiles, (u16 *)(BG_VRAM + TILE_OFFSET_4BPP(anim->steps[lo].tile)), anim->steps[lo].size);
}

static void UpcPrimaryTiles(u16 timer)
{
    UpcPlayTiles(sUpcPrimaryAnim, timer);
}

static void UpcSecondaryTiles(u16 timer)
{
    UpcPlayTiles(sUpcSecondaryAnim, timer);
}

static void UpcStartPrimary(const struct UpcTileAnim *anim)
{
    sUpcPrimaryAnim = anim;
    sPrimaryTilesetAnimCounter = 0;
    sPrimaryTilesetAnimCounterMax = anim->length;
    sPrimaryTilesetAnimCallback = UpcPrimaryTiles;
}

static void UpcStartSecondary(const struct UpcTileAnim *anim)
{
    sUpcSecondaryAnim = anim;
    sSecondaryTilesetAnimCounter = 0;
    sSecondaryTilesetAnimCounterMax = anim->length;
    sSecondaryTilesetAnimCallback = UpcSecondaryTiles;
}
"""
MARK = "// UPC: the hack's own moving tiles."


def export(rom, tree: Path, plan: dict[str, int], secondary: dict[str, bool]) -> dict:
    """Give every tileset in `plan` (expansion name -> ROM offset of its header) the hack's animation. A tileset whose code cannot be
    followed keeps the expansion's callback and is reported."""
    tree = Path(tree)
    src, heads, protos = tree / "src/tileset_anims.c", tree / "src/data/tilesets/headers.h", tree / "include/tileset_anims.h"
    if not (src.exists() and heads.exists() and protos.exists()) or MARK in src.read_text():
        return {}
    c, h, p = src.read_text(), heads.read_text(), protos.read_text()
    out, frames, rep = [PLAYER], {}, {"moving": [], "still": 0, "kept_the_expansions": []}
    folder = tree / "data/tilesets/upc_anims"
    for name, off in sorted(plan.items()):
        m = re.search(r"const struct Tileset " + name + r"\s*=\s*\{.*?\};", h, re.S)
        got = record(rom, off, secondary[name]) if m else None
        if got is None:
            rep["kept_the_expansions"].append(name)
            continue
        length, steps = got
        cb = "NULL"
        if steps:
            short = name.replace("gTileset_", "")
            cb = f"InitTilesetAnim_Upc_{short}" if not short.startswith("Upc_") else f"InitTilesetAnim_{short}"
            for _, _, _, size, at in steps:
                if (at, size) not in frames:
                    frames[at, size] = f"sUpcTiles_{at:x}_{size:x}"
                    folder.mkdir(parents=True, exist_ok=True)
                    (folder / f"{at:x}_{size:x}.bin").write_bytes(rom.raw(at, size))
                    out.append(f'static const u16 {frames[at, size]}[] = INCBIN_U16("data/tilesets/upc_anims/{at:x}_{size:x}.bin");\n')
            out.append(f"\nstatic const struct UpcTileStep sUpcSteps_{short}[] =\n{{\n"
                       + "".join(f"    {{{f}, {t}, {size}, {frames[at, size]}}},\n" for f, _, t, size, at in steps) + "};\n"
                       f"static const struct UpcTileAnim sUpcAnim_{short} = {{{length}, {len(steps)}, sUpcSteps_{short}}};\n\n"
                       f"void {cb}(void)\n{{\n    UpcStart{'Secondary' if secondary[name] else 'Primary'}(&sUpcAnim_{short});\n}}\n\n")
            p = p.replace("#endif", f"void {cb}(void);\n#endif", 1) if p.count("#endif") == 1 else p.rstrip().rsplit("#endif", 1)[0] + f"void {cb}(void);\n#endif\n"
            rep["moving"].append(f"{name}: {len({(t, s) for _, _, t, s, _ in steps})} places, {length} frames")
        else:
            rep["still"] += 1
        body = re.sub(r"(\.callback\s*=\s*)\w+", rf"\g<1>{cb}", m[0])
        h = h.replace(m[0], body, 1)
    src.write_text(c.rstrip("\n") + "\n" + "".join(out))
    heads.write_text(h)
    protos.write_text(p)
    return rep
