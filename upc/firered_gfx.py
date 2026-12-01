"""Readers for FireRed's species graphics: front and back pictures, normal and shiny palettes, party icons with their
palette index, and footprints.

Like the other readers the tables are found by structure and content, not by offset: the picture tables are runs of
`{ptr, 0x0800, species}` entries (the first in the ROM is the front table, the second the back table), the palette
tables are runs of `{ptr, tag}` entries (tag = species for normal, species + 500 for shiny), the icon table is a pointer
array whose entries are 0x400 bytes apart, the footprint table is a pointer array whose entries are 0x20 apart, and the
icon palette index table is found by vote over four windows of vanilla values. A table that cannot be found raises
RomError and `upc doctor` reports it.
"""

from __future__ import annotations

import re

from .export_tilesets import lz77_decompress
from .firered import NUM_SPECIES, anchor_vote
from .rom import Rom, RomError

PIC_SIZE = 0x800          # 64x64 pixels, 4bpp
ICON_SIZE = 0x400         # 32x64 pixels (two frames), 4bpp
FOOTPRINT_SIZE = 0x20     # 16x16 pixels, 1bpp
SHINY_TAG = 500
ICON_PAL_TAG = 56000
ICON_TABLE_ENTRIES = 440  # species plus the Unown forms
MIN_RUN = 380             # a species table has 412 entries; trainer pictures (about 150) are not mistaken for it

# first species' icon palette indexes of the vanilla game, in four windows (index, values)
ICON_PAL_WINDOWS = [(1, bytes([1, 1, 1, 0, 0, 0, 0, 2, 2, 1, 1, 0])), (100, bytes([0, 0, 0, 1, 1, 1, 2, 2, 1, 2, 2, 1])),
                    (200, bytes([0, 0, 0, 1, 0, 2, 2, 2, 0, 0, 2, 0])), (300, bytes([0, 1, 1, 1, 2, 2, 1, 1, 1, 0, 0, 2]))]


def _run(rom: Rom, o: int, stride: int, ok) -> int:
    n = 0
    while o + stride * (n + 1) <= rom.size and ok(o + stride * n, n):
        n += 1
    return n


def _pic_tables(rom: Rom) -> list[int]:
    """File offsets of every `{ptr, 0x0800, species}` table with a long run, in ROM order."""
    found = []
    for m in re.finditer(rb"[\x00-\xff]{3}\x08\x00\x08\x01\x00", rom.data, re.S):
        o = m.start() - 8
        if o < 0 or o % 4:
            continue
        if _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == PIC_SIZE and rom.u16(p + 6) == k) >= MIN_RUN:
            found.append(o)
    return sorted(found)


def anchor_pics(rom: Rom) -> tuple[int, int]:
    t = _pic_tables(rom)
    if len(t) < 2:
        raise RomError("could not anchor front and back picture tables")
    return t[0], t[1]


def _pal_table(rom: Rom, base_tag: int) -> int:
    pat = rb"[\x00-\xff]{3}\x08" + re.escape((base_tag + 1).to_bytes(2, "little")) + rb"\x00\x00"
    for m in re.finditer(pat, rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0 and _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == base_tag + k) >= MIN_RUN:
            return o
    raise RomError(f"could not anchor the {'shiny ' if base_tag else ''}palette table")


def anchor_palettes(rom: Rom) -> tuple[int, int]:
    return _pal_table(rom, 0), _pal_table(rom, SHINY_TAG)


def _ascending_ptrs(rom: Rom, o: int, first: int, n: int) -> bool:
    """n pointers at file offset o + 4*first onward, all in the ROM and strictly ascending."""
    if o < 0 or o + 4 * (first + n) > rom.size:
        return False
    prev = 0
    for i in range(first, first + n):
        v = rom.u32(o + 4 * i)
        if not rom.is_ptr(v) or v <= prev:
            return False
        prev = v
    return True


def anchor_icons(rom: Rom) -> int:
    """gMonIconTable sits directly before gMonIconPaletteIndices (440 entries of 4 bytes) in the vanilla layout; the
    candidate must be a run of ROM pointers, ascending over the first 250 species (the data is stored in species order)."""
    o = anchor_icon_palette_indexes(rom) - 4 * ICON_TABLE_ENTRIES
    if not _ascending_ptrs(rom, o, 1, 250):
        raise RomError("could not anchor the icon table")
    return o


def anchor_footprints(rom: Rom) -> int:
    """gMonFootprintTable: entry 0 repeats entry 1 (Bulbasaur), then pointers ascend through the species."""
    mv = memoryview(rom.data[: rom.size // 4 * 4]).cast("I")
    for i in range(0, len(mv) - 260):
        if mv[i] == mv[i + 1] and rom.is_ptr(mv[i]) and _ascending_ptrs(rom, i * 4, 1, 250):
            return i * 4
    raise RomError("could not anchor the footprint table")


def anchor_icon_palette_indexes(rom: Rom) -> int:
    return anchor_vote(rom, [(sig, a) for a, sig in ICON_PAL_WINDOWS], "icon palette indexes")


def anchor_icon_palettes(rom: Rom) -> int:
    pat = rb"[\x00-\xff]{3}\x08" + ICON_PAL_TAG.to_bytes(2, "little") + rb"\x00\x00"
    for m in re.finditer(pat, rom.data, re.S):
        o = m.start()
        if o % 4 == 0 and rom.ptr_at(o + 8) is not None and rom.u16(o + 12) == ICON_PAL_TAG + 1:
            return o
    raise RomError("could not anchor the icon palette table")


def read_icon_palettes(rom: Rom) -> list[bytes]:
    o = anchor_icon_palettes(rom)
    return [rom.raw(rom.ptr_at(o + 8 * i), 32) for i in range(3)]


def _lz(rom: Rom, ptr_off: int | None, size: int) -> bytes | None:
    if ptr_off is None:
        return None
    try:
        d = lz77_decompress(rom.data, ptr_off)
    except ValueError:
        return None
    return d if len(d) == size else None


def read_species_graphics(rom: Rom, count: int = NUM_SPECIES) -> dict[int, dict]:
    """species id -> {front, back (0x800 bytes of 4bpp tiles), pal, shiny (32 bytes), icon (0x400 bytes of 4bpp tiles),
    icon_pal (index 0 to 2), footprint (32 bytes)}. A part that is missing or does not decompress is left out."""
    front, back = anchor_pics(rom)
    pal, shiny = anchor_palettes(rom)
    icons = anchor_icons(rom)
    prints = anchor_footprints(rom)
    ipi = anchor_icon_palette_indexes(rom)
    for o, n, what in ((front, 8 * count, "front pictures"), (back, 8 * count, "back pictures"), (pal, 8 * count, "palettes"),
                       (shiny, 8 * count, "shiny palettes"), (icons, 4 * count, "icons"), (prints, 4 * count, "footprints"),
                       (ipi, count, "icon palette indexes")):
        rom.ledger.claim(o, n, "graphics", what)
    out = {}
    for sp in range(1, count):
        g: dict = {}
        for key, base, size in (("front", front, PIC_SIZE), ("back", back, PIC_SIZE)):
            d = _lz(rom, rom.ptr_at(base + 8 * sp), size)
            if d is not None:
                g[key] = d
        for key, base in (("pal", pal), ("shiny", shiny)):
            d = _lz(rom, rom.ptr_at(base + 8 * sp), 32)
            if d is not None:
                g[key] = d
        ip = rom.ptr_at(icons + 4 * sp)
        if ip is not None and ip + ICON_SIZE <= rom.size:
            g["icon"] = rom.raw(ip, ICON_SIZE)
        fp = rom.ptr_at(prints + 4 * sp)
        if fp is not None and fp + FOOTPRINT_SIZE <= rom.size:
            g["footprint"] = rom.raw(fp, FOOTPRINT_SIZE)
        g["icon_pal"] = rom.u8(ipi + sp)
        out[sp] = g
    return out


# ---- trainer pictures and item icons ---------------------------------------------------------------------------------
TRAINER_PIC_COUNT = 148
ITEM_ICON_SIZE = 0x120    # 24x24 pixels, 4bpp
ITEM_ICON_ENTRIES = 375


def anchor_trainer_pics(rom: Rom) -> tuple[int, int]:
    """gTrainerFrontPicTable (`{ptr, 0x800 or 0x1000, id}`) and gTrainerFrontPicPaletteTable (`{ptr, id}`): runs of about 150
    entries, told apart from the species tables (about 440) by their length."""
    front = pal = None
    for m in re.finditer(rb"[\x00-\xff]{3}\x08[\x00\x10]\x08\x01\x00", rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0:
            n = _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) in (0x800, 0x1000) and rom.u16(p + 6) == k)
            if 100 <= n < MIN_RUN:
                front = o
                break
    for m in re.finditer(rb"[\x00-\xff]{3}\x08\x01\x00\x00\x00", rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0:
            n = _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == k)
            if 100 <= n < MIN_RUN:
                pal = o
                break
    if front is None or pal is None:
        raise RomError("could not anchor the trainer picture tables")
    return front, pal


def read_trainer_graphics(rom: Rom, count: int = TRAINER_PIC_COUNT) -> dict[int, dict]:
    """trainer picture id -> {pic (first 0x800 bytes of 4bpp tiles: the 64x64 picture), pal (32 bytes)}."""
    front, pal = anchor_trainer_pics(rom)
    rom.ledger.claim(front, 8 * count, "graphics", "trainer pictures")
    rom.ledger.claim(pal, 8 * count, "graphics", "trainer palettes")
    out = {}
    for i in range(count):
        g: dict = {}
        p = rom.ptr_at(front + 8 * i)
        try:
            d = lz77_decompress(rom.data, p) if p is not None else None
        except ValueError:
            d = None
        if d is not None and len(d) >= PIC_SIZE:
            g["pic"] = d[:PIC_SIZE]
        d = _lz(rom, rom.ptr_at(pal + 8 * i), 32)
        if d is not None:
            g["pal"] = d
        out[i] = g
    return out


def anchor_item_icons(rom: Rom) -> int:
    """gItemIconTable: 8-byte entries `{icon, palette}`, both LZ77 streams (0x120 and 0x20 bytes decompressed)."""
    data, size, base = rom.data, rom.size, 0x08000000

    def lz_ok(v: int, n: int) -> bool:
        o = v - base
        return 0 <= o < size - 4 and data[o] == 0x10 and data[o + 1] | data[o + 2] << 8 | data[o + 3] << 16 == n

    def ok(o: int) -> bool:
        return o + 8 <= size and lz_ok(rom.u32(o), ITEM_ICON_SIZE) and lz_ok(rom.u32(o + 4), 32)

    mv = memoryview(data[: size // 4 * 4]).cast("I")
    for i in range(len(mv) - 2):
        a = mv[i]
        if not base <= a < base + size or not ok(i * 4):
            continue
        if i >= 2 and ok((i - 2) * 4):
            continue
        n = 0
        while ok((i + 2 * n) * 4) and n < ITEM_ICON_ENTRIES:
            n += 1
        # a few entries (the unused slots and the TM/HM icons) may differ, so the run only has to be long
        if n >= 200:
            return i * 4
    raise RomError("could not anchor the item icon table")


def read_item_icons(rom: Rom, count: int = ITEM_ICON_ENTRIES) -> dict[int, dict]:
    o = anchor_item_icons(rom)
    rom.ledger.claim(o, 8 * count, "graphics", "item icons")
    out = {}
    for i in range(count):
        g: dict = {}
        d = _lz(rom, rom.ptr_at(o + 8 * i), ITEM_ICON_SIZE)
        if d is not None:
            g["icon"] = d
        d = _lz(rom, rom.ptr_at(o + 8 * i + 4), 32)
        if d is not None:
            g["pal"] = d
        out[i] = g
    return out
