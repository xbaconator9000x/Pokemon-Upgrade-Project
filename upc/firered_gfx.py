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
    # copies of one table (the old one a hack leaves behind when it moves it) share most pictures. Each family gives its live
    # copy, and families are ordered by their lowest copy, which keeps front before back whichever of the two moved.
    families: list[list[int]] = []
    for o in _pic_tables(rom):
        refs = rom.referenced()
        fam = next((f for f in families if _same_entries(rom, f[0], o, 8)
                    and any((c in refs) != (o in refs) for c in f)), None)
        if fam:
            fam.append(o)
        else:
            families.append([o])
    if len(families) < 2:
        raise RomError("could not anchor front and back picture tables")
    front, back = (rom.live(f)[-1] for f in families[:2])
    return front, back


def species_pic_entries(rom: Rom) -> int:
    """Length of the live front picture table: 440 in the retail game (species plus Unown forms)."""
    return _run(rom, anchor_pics(rom)[0], 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == PIC_SIZE and rom.u16(p + 6) == k)


def _same_entries(rom: Rom, a: int, b: int, stride: int, n: int = 100) -> bool:
    """At least half of the pointers of entries 1 to n agree."""
    if max(a, b) + stride * (n + 1) > rom.size:
        return False
    return 2 * sum(rom.u32(a + stride * k) == rom.u32(b + stride * k) for k in range(1, n + 1)) >= n


def _pal_table(rom: Rom, base_tag: int) -> int:
    pat = rb"[\x00-\xff]{3}\x08" + re.escape((base_tag + 1).to_bytes(2, "little")) + rb"\x00\x00"
    found = []
    for m in re.finditer(pat, rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0 and _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == base_tag + k) >= MIN_RUN:
            found.append(o)
    if found:
        return rom.live(found)[0]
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
    idx = [anchor_icon_palette_indexes(rom)]
    sig = ICON_PAL_WINDOWS[0][1]
    i = rom.find(sig)
    while i >= 0 and len(idx) < 16:  # every copy of the index table: the icon table may not have moved with it
        idx.append(i - ICON_PAL_WINDOWS[0][0])
        i = rom.find(sig, i + 1)
    found = [o for o in (c - 4 * ICON_TABLE_ENTRIES for c in idx) if _ascending_ptrs(rom, o, 1, 250)]
    if not found:
        raise RomError("could not anchor the icon table")
    old = found[0]
    if old in rom.referenced():
        return old
    # not pointed at: the table was moved by itself; the live copy holds mostly the same pointers
    first = [rom.u32(old + 4 * k) for k in (1, 2, 3)]
    for p in sorted(rom.referenced()):
        if p % 4 == 0 and p != old and p + 16 <= rom.size and any(rom.u32(p + 4 * k) == first[k - 1] for k in (1, 2, 3)) \
                and _same_entries(rom, old, p, 4):
            return p
    return old


def anchor_footprints(rom: Rom) -> int:
    """gMonFootprintTable: entry 0 repeats entry 1 (Bulbasaur), then pointers ascend through the species."""
    from . import literals
    def table(a: int | None) -> bool:
        return a is not None and not a & 3 and a + 1000 <= rom.size and all(rom.is_ptr(rom.u32(a + 4 * k)) for k in range(1, 250))
    said = None if literals.RECORD is not None else literals.lookup(rom, "anchor_footprints")
    if not table(said):
        said = None
    mv = memoryview(rom.data[: rom.size // 4 * 4]).cast("I")
    found = [i * 4 for i in range(0, len(mv) - 260)
             if mv[i] == mv[i + 1] and rom.is_ptr(mv[i]) and _ascending_ptrs(rom, i * 4, 1, 250)]
    if found:
        live = rom.live(found)
        if len(live) > 1:
            # another ascending pointer table can sit alongside (FireRed has one at 0x25D7B4); footprints are sparse
            # 1-bit pictures, so the real table points at data with few bits set
            def density(a: int) -> float:
                bits = n = 0
                for sp in range(1, 252):
                    q = rom.ptr_at(a + 4 * sp)
                    if q is not None and q + FOOTPRINT_SIZE <= rom.size:
                        bits += sum(bin(b).count("1") for b in rom.raw(q, FOOTPRINT_SIZE))
                        n += 1
                return bits / n if n else 1e9
            live = sorted(live, key=density)
        # a hack that blanked footprints has no ascending table any more, only the look-alike: then what the Pokedex code reads is meant
        return live[0] if said is None or literals.past_retail(rom, live[0]) else said
    if said is not None:
        return said
    raise RomError("could not anchor the footprint table")


def anchor_icon_palette_indexes(rom: Rom) -> int:
    return anchor_vote(rom, [(sig, a) for a, sig in ICON_PAL_WINDOWS], "icon palette indexes")


def anchor_icon_palettes(rom: Rom) -> int:
    pat = rb"[\x00-\xff]{3}\x08" + ICON_PAL_TAG.to_bytes(2, "little") + rb"\x00\x00"
    found = [m.start() for m in re.finditer(pat, rom.data, re.S)
             if m.start() % 4 == 0 and rom.ptr_at(m.start() + 8) is not None and rom.u16(m.start() + 12) == ICON_PAL_TAG + 1]
    if found:
        return rom.live(found)[0]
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


def _trainer_table_runs(rom: Rom) -> tuple[tuple[int, int], tuple[int, int]]:
    """((front offset, entries), (palette offset, entries)) of the longest runs. A hack that adds trainer pictures repoints the
    tables to a longer copy in free space and leaves the old copy behind, so the longest run is the live one."""
    fronts, pals = [], []
    for m in re.finditer(rb"[\x00-\xff]{3}\x08[\x00\x10]\x08\x01\x00", rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0:
            n = _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) in (0x800, 0x1000) and rom.u16(p + 6) == k)
            if 100 <= n < MIN_RUN:
                fronts.append((o, n))
    for m in re.finditer(rb"[\x00-\xff]{3}\x08\x01\x00\x00\x00", rom.data, re.S):
        o = m.start() - 8
        if o >= 0 and o % 4 == 0:
            n = _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == k)
            if 100 <= n < MIN_RUN:
                pals.append((o, n))

    def best(runs):
        pointed = set(rom.live([o for o, _ in runs]))
        return max((r for r in runs if r[0] in pointed), key=lambda r: r[1], default=(None, 0))
    front, pal = best(fronts), best(pals)
    if front[0] is None or pal[0] is None:
        from . import literals
        f, q = literals.lookup(rom, "anchor_trainer_pics#0"), literals.lookup(rom, "anchor_trainer_pics#1")
        if f is None or q is None:
            raise RomError("could not anchor the trainer picture tables")
        front = (f, _run(rom, f, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) in (0x800, 0x1000) and rom.u16(p + 6) == k))
        pal = (q, _run(rom, q, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) == k))
    return front, pal


def anchor_trainer_pics(rom: Rom) -> tuple[int, int]:
    """gTrainerFrontPicTable (`{ptr, 0x800 or 0x1000, id}`) and gTrainerFrontPicPaletteTable (`{ptr, id}`): runs of about 150
    entries, told apart from the species tables (about 440) by their length."""
    (f, _), (p, _) = _trainer_table_runs(rom)
    return f, p


def trainer_pic_count(rom: Rom) -> int:
    """How many trainer pictures the ROM has: 148 in the retail game, more in a hack that added some."""
    (_, nf), (_, np) = _trainer_table_runs(rom)
    return min(nf, np)


def read_trainer_graphics(rom: Rom, count: int | None = None) -> dict[int, dict]:
    """trainer picture id -> {pic (first 0x800 bytes of 4bpp tiles: the 64x64 picture), pal (32 bytes)}."""
    front, pal = anchor_trainer_pics(rom)
    count = trainer_pic_count(rom) if count is None else count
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
    found: list[int] = []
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
            found.append(i * 4)
    if found:
        return rom.live(found)[0]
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


# ---- overworld object event graphics ---------------------------------------------------------------------------------
OBJ_GFX_ENTRIES = 152
OBJ_SIZES = (8, 16, 32, 64, 128)


def _plausible_obj_info(rom: Rom, p: int | None) -> bool:
    """A 0x24 byte ObjectEventGraphicsInfo: size, width and height make sense and the four tables are ROM pointers."""
    if p is None or p + 0x24 > rom.size:
        return False
    w, h = rom.s16(p + 8), rom.s16(p + 10)
    return (w in OBJ_SIZES and h in OBJ_SIZES and all(rom.ptr_at(p + k) is not None for k in (0x10, 0x14, 0x18, 0x1C)))


def anchor_object_graphics(rom: Rom) -> int:
    """gObjectEventGraphicsInfoPointers: a run of 152 pointers to plausible info structs. The first entry (the player) is
    the first info struct; the table is found as the run's start of at least 140 plausible entries."""
    found: list[int] = []
    o = 0
    while o + 4 * 140 <= rom.size:
        if _plausible_obj_info(rom, rom.ptr_at(o)):
            n = 1
            while o + 4 * (n + 1) <= rom.size and _plausible_obj_info(rom, rom.ptr_at(o + 4 * n)):
                n += 1
            if n >= 140:
                found.append(o)
            o += 4 * n
        else:
            o += 4
    if not found:
        raise RomError("could not anchor the object event graphics table")
    return rom.live(found)[0]


def anchor_object_palettes(rom: Rom) -> int:
    """sObjectEventSpritePalettes: a run of `{ptr, tag, 0}` entries with tags in 0x1100 to 0x11FF."""
    found = []
    for m in re.finditer(rb"[\x00-\xff]{3}\x08[\x00-\xff]\x11\x00\x00", rom.data, re.S):
        o = m.start()
        if o % 4 or o + 8 > rom.size:
            continue
        if o >= 8 and rom.ptr_at(o - 8) is not None and rom.u16(o - 4) >> 8 == 0x11:
            continue  # not the first entry
        n = _run(rom, o, 8, lambda p, k: rom.ptr_at(p) is not None and rom.u16(p + 4) >> 8 == 0x11 and rom.u16(p + 6) == 0)
        if n >= 15:
            found.append(o)
    if found:
        return rom.live(found)[0]
    raise RomError("could not anchor the object event palette table")


def more_object_palettes(rom: Rom) -> dict[int, int]:
    """A 16-bit sprite table outgrows the tags 0x1100 to 0x11FF: hacks with one can keep further tables, one for each high byte (Unbound: 0x12xx)."""
    out: dict[int, int] = {}
    d = rom.data
    for m in re.finditer(rb"[\x00-\xff]{3}[\x08\x09][\x00-\xff][\x12-\x1f]\x00\x00", d, re.S):
        o = m.start()
        if o % 4 or o >= 8 and rom.ptr_at(o - 8) is not None and d[o - 3] == d[o + 5] and d[o - 2:o] == b"\0\0":
            continue
        row, k = {}, 0
        while o + 8 * k + 8 <= rom.size and rom.ptr_at(o + 8 * k) is not None and d[o + 8 * k + 5] == d[o + 5] and d[o + 8 * k + 6:o + 8 * k + 8] == b"\0\0":
            row.setdefault(rom.u16(o + 8 * k + 4), rom.ptr_at(o + 8 * k))
            k += 1
        if k >= 15 and len(row) > k * 0.9:
            for tag, at in row.items():
                out.setdefault(tag, at)
    return out


_ALIAS_PAGES: dict[str, set[int]] = {}


def alias_pages(rom: Rom) -> set[int]:
    """Pages of a 16-bit sprite id table that point back at FireRed's own table (Ash Gray's page 2): id `page*256 + n`
    there is FireRed sprite n."""
    if rom.sha1 not in _ALIAS_PAGES:
        paged_object_graphics(rom)
    return _ALIAS_PAGES.get(rom.sha1, set())


def paged_object_graphics(rom: Rom) -> dict[int, int]:
    """Hacks that widen the object graphics id to 16 bits (Ash Gray, Rocket Edition, ...) keep a table of pages, each a
    table like FireRed's pointer table; the id's high byte picks the page. Returns {id: graphics info offset} for every
    entry of the pages past the first. The page table is found as a word pointing at FireRed's table followed by a
    pointer to a second table that is full of plausible infos."""
    base = anchor_object_graphics(rom)
    ref = 0x08000000 + base
    pages: dict[int, int] = {}
    best: dict[int, int] = {}
    for o in range(0, rom.size - 12, 4):
        if rom.u32(o) != ref:
            continue
        cand: dict[int, int] = {}
        alias: set[int] = set()
        for pg in range(1, 16):
            if o + 4 * pg + 4 > rom.size:
                break
            t = rom.ptr_at(o + 4 * pg)
            if t is None:
                continue
            if t == base:
                alias.add(pg)
                continue
            n = sum(1 for i in range(256) if t + 4 * i + 4 <= rom.size and _plausible_obj_info(rom, rom.ptr_at(t + 4 * i)))
            if n >= 40:
                cand[pg] = t
        if len(cand) > len(best):
            best = cand
            _ALIAS_PAGES[rom.sha1] = alias
    for pg, t in best.items():
        for i in range(256):
            if t + 4 * i + 4 > rom.size:
                break
            q = rom.ptr_at(t + 4 * i)
            if q is not None and _plausible_obj_info(rom, q):
                pages[pg * 256 + i] = q
    return pages


def read_object_graphics(rom: Rom, count: int = OBJ_GFX_ENTRIES, extra: dict[int, int] | None = None) -> dict[int, dict]:
    """object event graphics id -> {tag, w, h, sheet (frames side by side, raw 4bpp frame blocks), frames (distinct frame
    pictures in the pic table), pal (32 bytes) or None}.  The sheet starts at the lowest picture of the entry's pic table
    and runs on in frame-sized blocks; how many frames the sheet has is the tree's business (`frames` is only what the
    table points at)."""
    base = anchor_object_graphics(rom)
    pals = {}
    po = anchor_object_palettes(rom)
    k = 0
    while rom.ptr_at(po + 8 * k) is not None and rom.u16(po + 8 * k + 4) >> 8 == 0x11 and rom.u16(po + 8 * k + 6) == 0:
        pals[rom.u16(po + 8 * k + 4)] = rom.ptr_at(po + 8 * k)
        k += 1
    if extra or any((q := rom.ptr_at(base + 4 * i)) is not None and rom.u16(q + 2) >> 8 != 0x11 for i in range(1, count)):
        pals = {**more_object_palettes(rom), **pals}
    rom.ledger.claim(base, 4 * count, "graphics", "object event graphics table")
    rom.ledger.claim(po, 8 * k, "graphics", "object event palette table")
    infos = {i: rom.ptr_at(base + 4 * i) for i in range(count)}
    infos.update(extra or {})
    starts = sorted({q for q in (rom.ptr_at(p + 0x1C) for p in infos.values() if p is not None) if q is not None})
    out: dict[int, dict] = {}
    for i, p in infos.items():
        if p is None:
            continue
        w, h = rom.s16(p + 8), rom.s16(p + 10)
        images = rom.ptr_at(p + 0x1C)
        if images is None:
            continue
        size = rom.u16(images + 4)
        nxt = next((s for s in starts if s > images), images + 8 * 64)
        pics = []
        for j in range(min((nxt - images) // 8, 64)):
            d = rom.ptr_at(images + 8 * j)
            if d is None or rom.u16(images + 8 * j + 4) != size:
                break
            pics.append(d)
        tag = rom.u16(p + 2)
        g = {"tag": tag, "w": w, "h": h, "size": size, "pics": pics}
        pp = pals.get(tag)
        if pp is not None and pp + 32 <= rom.size:
            g["pal"] = rom.raw(pp, 32)
        out[i] = g
    return out


def object_sheet(rom: Rom, g: dict, frames: int) -> bytes | None:
    """`frames` frame blocks from the lowest picture of the entry, or None if the picture table has no usable picture."""
    if not g["pics"]:
        return None
    lo = min(g["pics"])
    if lo + frames * g["size"] > rom.size:
        return None
    return rom.raw(lo, frames * g["size"])


# ---- front and back picture coordinates ------------------------------------------------------------------------------
COORD_WINDOWS = {
    "front": [(1, "5510660a8704550d76098801650c7609"), (100, "4413550e76098801650d870d77046704"),
              (200, "550c350f77068803560a760974117803"), (300, "88027412860a660a6410870654107704")],
    "back": [(1, "6410760a860a660a77078704750f860a"), (100, "550e650d650d8707760a6608650c650c"),
             (200, "660a3608750c8705650f8410850f8705"), (300, "860883148608770664118608850d8704")],
}


COORD_STRIDE = 4  # the ROM pads each `{size, y_offset}` entry to four bytes


def _coord_sig(pairs: str) -> bytes:
    b = bytes.fromhex(pairs)
    return b"".join(b[i:i + 2] + b"\0\0" for i in range(0, len(b), 2))


def anchor_pic_coords(rom: Rom, which: str) -> int:
    """gMonFrontPicCoords / gMonBackPicCoords: `{size (tiles wide << 4 | tiles high), y_offset}` per species, found by vote
    over four windows of vanilla values."""
    return anchor_vote(rom, [(_coord_sig(sig), COORD_STRIDE * k) for k, sig in COORD_WINDOWS[which]], f"{which} picture coordinates")


def read_pic_coords(rom: Rom, count: int = NUM_SPECIES) -> dict[int, dict]:
    """species id -> {front: (size, y_offset), back: (size, y_offset)}."""
    out: dict[int, dict] = {i: {} for i in range(count + 1)}
    for which in ("front", "back"):
        o = anchor_pic_coords(rom, which)
        rom.ledger.claim(o, COORD_STRIDE * (count + 1), "graphics", f"{which} picture coordinates")
        for i in range(count + 1):
            out[i][which] = (rom.u8(o + COORD_STRIDE * i), rom.u8(o + COORD_STRIDE * i + 1))
    return out


def changed_vanilla_objects(rom: Rom, base: Rom, count: int = 152) -> set[int]:
    """The ids of FireRed's own overworld sprites that the hack redrew or recoloured (picture, size or palette)."""
    a, b = read_object_graphics(rom, count), read_object_graphics(base, count)
    out = set()
    for i in range(count):
        x, y = a.get(i), b.get(i)
        if not x or not y or not x["pics"] or not y["pics"]:
            continue
        if (x["w"], x["h"], x["size"], len(x["pics"])) != (y["w"], y["h"], y["size"], len(y["pics"])) or x.get("pal") != y.get("pal") \
                or any(rom.raw(p, x["size"]) != base.raw(q, y["size"]) for p, q in zip(x["pics"], y["pics"])):
            out.add(i)
    return out
