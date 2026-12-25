"""A small Thumb interpreter: runs one routine of a ROM to see what it answers (where a hack keeps a variable, where its bag is).
Memory is the ROM, plus whatever was put into `ram`; nothing else of the console exists. It gives up on anything unusual."""
from __future__ import annotations

STOP = 0x08FFFFF0
M = 0xFFFFFFFF


class Gave(Exception):
    """The routine did something this does not do, or ran too long."""


class Thumb:
    def __init__(self, rom: bytes, ram: dict[int, int] | None = None):
        self.rom, self.mem, self.reads = rom, {}, set()
        for a, v in (ram or {}).items():
            self.write(a, 4, v)

    def read(self, a: int, n: int) -> int:
        a &= M
        if a % n:
            raise Gave("unaligned")
        if 0x08000000 <= a < 0x0A000000:
            o = a - 0x08000000
            return int.from_bytes(self.rom[o:o + n], "little")
        self.reads.add(a)
        return sum(self.mem.get(a + i, 0) << (8 * i) for i in range(n))

    def write(self, a: int, n: int, v: int) -> None:
        if not 0x02000000 <= a < 0x08000000:
            raise Gave("write to %08x" % a)
        for i in range(n):
            self.mem[a + i] = v >> (8 * i) & 255

    def call(self, at: int, *args: int, limit: int = 4000) -> int:
        r = [0] * 16
        r[:len(args)] = args
        r[13], r[14], pc = 0x03007E00, STOP | 1, at & ~1
        n = z = c = v = 0
        sx = lambda x, b: x - (1 << b) if x >> (b - 1) & 1 else x

        def add(a, b, k=0):
            nonlocal n, z, c, v
            s = a + b + k
            w = s & M
            n, z, c, v = w >> 31, w == 0, s >> 32, (~(a ^ b) & (a ^ w)) >> 31 & 1
            return w

        def nz(w):
            nonlocal n, z
            n, z = w >> 31, w == 0
            return w
        for _ in range(limit):
            if pc == STOP:
                return r[0]
            i = self.read(pc, 2)
            nxt, d, s = pc + 2, i & 7, i >> 3 & 7
            top = i >> 11
            if top < 3:                                            # shifts by a number
                k, x = i >> 6 & 31, r[s]
                if top == 0:
                    if k:
                        c = x >> (32 - k) & 1
                    r[d] = nz(x << k & M)
                elif top == 1:
                    k = k or 32
                    c = x >> (k - 1) & 1
                    r[d] = nz(x >> k)
                else:
                    k, y = k or 32, sx(x, 32)
                    c = y >> (k - 1) & 1
                    r[d] = nz(y >> k & M)
            elif top == 3:
                b = i >> 6 & 7
                b = b if i & 0x400 else r[b]
                r[d] = add(r[s], ~b & M, 1) if i & 0x200 else add(r[s], b)
            elif top < 8:
                d, k = i >> 8 & 7, i & 255
                if top == 4:
                    r[d] = nz(k)
                elif top == 5:
                    add(r[d], ~k & M, 1)
                else:
                    r[d] = add(r[d], k) if top == 6 else add(r[d], ~k & M, 1)
            elif i >> 10 == 16:                                    # between two registers
                op, a, b = i >> 6 & 15, r[d], r[s]
                if op in (2, 3, 4, 7):
                    k = b & 255
                    if op == 2:
                        c = (a >> (32 - k) & 1 if k <= 32 else 0) if k else c
                        a = a << k & M if k < 32 else 0
                    elif op == 3:
                        c = (a >> (k - 1) & 1 if k <= 32 else 0) if k else c
                        a = a >> k if k < 32 else 0
                    elif op == 4:
                        c = sx(a, 32) >> (min(k, 32) - 1) & 1 if k else c
                        a = sx(a, 32) >> min(k, 31) & M
                    else:
                        k &= 31
                        a = (a >> k | a << (32 - k)) & M if k else a
                        c = a >> 31 if k else c
                    r[d] = nz(a)
                elif op == 5:
                    r[d] = add(a, b, c)
                elif op == 6:
                    r[d] = add(a, ~b & M, c)
                elif op == 8:
                    nz(a & b)
                elif op == 9:
                    r[d] = add(0, ~b & M, 1)
                elif op == 10:
                    add(a, ~b & M, 1)
                elif op == 11:
                    add(a, b)
                else:
                    r[d] = nz({0: a & b, 1: a ^ b, 12: a | b, 13: a * b & M, 14: a & ~b & M, 15: ~b & M}[op])
            elif i >> 10 == 17:                                    # the high registers, and jumps
                op, d, s = i >> 8 & 3, i & 7 | i >> 4 & 8, i >> 3 & 15
                x = pc + 4 if s == 15 else r[s]
                if op == 3:
                    if not x & 1:
                        raise Gave("ARM code")
                    if i & 0x80:
                        r[14] = nxt | 1
                    nxt = x & ~1
                elif op == 1:
                    add(r[d], ~x & M, 1)
                else:
                    y = x if op == 2 else ((pc + 4 if d == 15 else r[d]) + x) & M
                    if d == 15:
                        nxt = y & ~1
                    else:
                        r[d] = y
            elif top == 9:
                r[i >> 8 & 7] = self.read((pc + 4 & ~3) + (i & 255) * 4, 4)
            elif i >> 12 == 5:
                a, op = (r[s] + r[i >> 6 & 7]) & M, i >> 9 & 7
                if op < 3:
                    self.write(a, (4, 2, 1)[op], r[d])
                else:
                    w = (1, 4, 2, 1, 2)[op - 3]
                    y = self.read(a, w)
                    r[d] = sx(y, 8 * w) & M if op in (3, 7) else y
            elif i >> 13 == 3 or i >> 12 == 8:
                w = 2 if i >> 12 == 8 else 1 if i & 0x1000 else 4
                a = (r[s] + (i >> 6 & 31) * w) & M
                if i & 0x800:
                    r[d] = self.read(a, w)
                else:
                    self.write(a, w, r[d])
            elif i >> 12 == 9:
                a, d = r[13] + (i & 255) * 4, i >> 8 & 7
                if i & 0x800:
                    r[d] = self.read(a, 4)
                else:
                    self.write(a, 4, r[d])
            elif i >> 12 == 10:
                r[i >> 8 & 7] = (r[13] if i & 0x800 else pc + 4 & ~3) + (i & 255) * 4
            elif i >> 8 == 0xB0:
                r[13] += (-1 if i & 0x80 else 1) * (i & 127) * 4
            elif i >> 9 in (0x5A, 0x5E):
                L = [k for k in range(8) if i >> k & 1] + ([14 if i >> 9 == 0x5A else 15] if i & 0x100 else [])
                if i >> 9 == 0x5A:
                    r[13] -= 4 * len(L)
                    for k, q in enumerate(L):
                        self.write(r[13] + 4 * k, 4, r[q])
                else:
                    for q in L:
                        y = self.read(r[13], 4)
                        r[13] += 4
                        if q == 15:
                            nxt = y & ~1
                        else:
                            r[q] = y
            elif i >> 12 == 12:
                b, L = i >> 8 & 7, [k for k in range(8) if i >> k & 1]
                a = r[b]
                for q in L:
                    if i & 0x800:
                        r[q] = self.read(a, 4)
                    else:
                        self.write(a, 4, r[q])
                    a += 4
                if not (i & 0x800 and b in L):
                    r[b] = a
            elif i >> 12 == 13 and i >> 8 & 15 < 14:
                k = i >> 8 & 15
                t = (z, c, n, v, c and not z, n == v, not z and n == v)[k >> 1]
                if bool(t) != bool(k & 1):
                    nxt = pc + 4 + sx(i & 255, 8) * 2
            elif top == 28:
                nxt = pc + 4 + sx(i & 0x7FF, 11) * 2
            elif top == 30:
                j = self.read(pc + 2, 2)
                if j >> 11 != 31:
                    raise Gave("long jump")
                r[14] = pc + 4 | 1
                nxt = pc + 4 + sx((i & 0x7FF) << 11 | j & 0x7FF, 22) * 2
            else:
                raise Gave(f"{i:04x} at {pc:08x}")
            pc = nxt
        raise Gave("too long")
