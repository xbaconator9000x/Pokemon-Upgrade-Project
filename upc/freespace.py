"""Free-space scan and pointer index."""

from __future__ import annotations

import re

from .rom import ROM_BASE, Rom


def find_free_space(rom: Rom, min_len: int = 64, fill: int = 0xFF) -> list[tuple[int, int]]:
    """Runs of `fill` bytes at least `min_len` long, as (offset, length)."""
    pat = re.compile(re.escape(bytes([fill])) + b"{%d,}" % min_len)
    return [(m.start(), m.end() - m.start()) for m in pat.finditer(rom.data)]


def pointer_index(rom: Rom) -> list[tuple[int, int]]:
    """Every 4-aligned word that points into the ROM, as (source, target) file offsets."""
    d = rom.data
    out = []
    lo, hi = ROM_BASE, ROM_BASE + rom.size
    for o in range(0, rom.size - 3, 4):
        v = d[o] | d[o + 1] << 8 | d[o + 2] << 16 | d[o + 3] << 24
        if lo <= v < hi:
            out.append((o, v - ROM_BASE))
    return out
