"""Vanilla-derived FireRed (BPRE/BPGE) table anchoring and readers.

Tables are located by signature rather than hard-coded offsets, so the same code
finds them in v1.0, v1.1, and unmodified-table hacks. A hack that edits the very
first entries of a table will fail its anchor; that is reported, not guessed.
"""

from __future__ import annotations

import re

from . import literals, text
from .rom import ROM_BASE, Rom, RomError

NUM_SPECIES = 412  # the retail count; a hack can have more, see species_count
NUM_MOVES = 355
NUM_ITEMS = 375
NUM_TRAINERS = 743

SPECIES_NAME_LEN = 11
MOVE_NAME_LEN = 13
ITEM_STRUCT = 44
TRAINER_STRUCT = 40
BASESTATS_STRUCT = 28
MOVE_STRUCT = 12


def anchor_vote(rom: Rom, candidates: list[tuple[bytes, int]], what: str) -> int:
    return literals.track(rom, "vote:" + what, lambda: _anchor_vote_sig(rom, candidates, what))


def _anchor_vote_sig(rom: Rom, candidates: list[tuple[bytes, int]], what: str) -> int:
    """Find a table through several of its entries, so that a hack that edited one of the first few entries (a starter,
    say) is still found. `candidates` are (signature bytes, offset of that entry from the table start). Every place a
    signature occurs votes for the table start it implies; the start with most votes wins and needs at least one."""
    votes: dict[int, int] = {}
    for sig, back in candidates:
        start = 0
        while True:
            i = rom.find(sig, start)
            if i < 0:
                break
            if i - back >= 0:
                votes[i - back] = votes.get(i - back, 0) + 1
            start = i + 1
            if start > rom.size:
                break
    if not votes:
        raise RomError(f"could not anchor {what}")
    best = max(votes.values())
    # a moved table leaves its old copy behind: a start the ROM points at beats one it does not
    refs = rom.referenced()
    pointed = [o for o, v in votes.items() if o in refs and v >= min(2, best)]
    if pointed:
        top = max(votes[o] for o in pointed)
        return min(o for o in pointed if votes[o] == top)
    winners = [o for o, v in votes.items() if v == best]
    if len(winners) > 1 and best == 1:
        # several unrelated one-vote places: the first entry's signature is the best evidence, as before
        return min(winners)
    return winners[0]


# ---- anchors ---------------------------------------------------------------
def anchor_base_stats(rom: Rom) -> int:
    # Bulbasaur, Ivysaur, Venusaur: stats and types (so one edited starter does not hide the table)
    return anchor_vote(rom, [(bytes([45, 49, 49, 45, 65, 65, 12, 3]), BASESTATS_STRUCT),
                             (bytes([60, 62, 63, 60, 80, 80, 12, 3]), 2 * BASESTATS_STRUCT),
                             (bytes([80, 82, 83, 80, 100, 100, 12, 3]), 3 * BASESTATS_STRUCT)], "base stats")


def anchor_moves(rom: Rom) -> int:
    # the ROM's own header names the live table (Unbound's is at an odd address, with an old copy left behind where hacks usually put it)
    if rom.game_code in ("BPRE", "BPGE"):
        o = rom.u32(0x1CC) - 0x08000000
        if 0x200 < o < rom.size - 400 * MOVE_STRUCT and sum(
                (r := rom.raw(o + i * MOVE_STRUCT, 5))[2] < 24 and r[3] <= 100 and 0 < r[4] <= 64 for i in range(1, 101)) >= 95:
            return o
    # Pound, Karate Chop, Double Slap (effect, power, type, accuracy, pp)
    return anchor_vote(rom, [(bytes([0, 40, 0, 100, 35]), MOVE_STRUCT), (bytes([43, 50, 1, 100, 25]), 2 * MOVE_STRUCT),
                             (bytes([0, 15, 0, 85, 10]), 3 * MOVE_STRUCT)], "moves")


def anchor_names(rom: Rom, first: list[str], size: int, what: str) -> int:
    """A names table through its first three entries (ids 1, 2, 3), in the vanilla upper case or a hack's title case. The best
    match must really hold those names (two of three, since a hack may edit one), or a stray copy elsewhere would win."""
    def find() -> int:
        last = None
        for conv in (str.upper, str.title):
            try:
                o = _anchor_vote_sig(rom, [(text.encode(conv(n)), (k + 1) * size) for k, n in enumerate(first)], what)
                if sum(text.decode(rom.raw(o + (k + 1) * size, size)).strip().lower().startswith(n.lower())
                       for k, n in enumerate(first)) >= 2:
                    return o
                last = RomError(f"{what}: the best match does not hold the first names")
            except RomError as e:
                last = e
        raise last
    return literals.track(rom, "vote:" + what, find)


def anchor_species_names(rom: Rom) -> int:
    return anchor_names(rom, ["bulbasaur", "ivysaur", "venusaur"], SPECIES_NAME_LEN, "species names")


def anchor_move_names(rom: Rom) -> int:
    return anchor_names(rom, ["pound", "karate chop", "double slap"], MOVE_NAME_LEN, "move names")


def anchor_items(rom: Rom) -> int:
    o = anchor_names(rom, ["master ball", "ultra ball", "great ball"], ITEM_STRUCT, "items")
    # item 1's id field sits right after the 14-byte name
    if rom.u16(o + ITEM_STRUCT + 14) != 1:
        raise RomError("item table anchor failed validation")
    return o


def _trainer_like(rom: Rom, o: int, n: int = 100) -> bool:
    """An empty entry 0 followed by entries with a party of 1 to 6 behind a ROM pointer."""
    if o < 0 or o + (n + 1) * TRAINER_STRUCT > rom.size or rom.u32(o + 32) != 0:
        return False
    bad = 0
    for k in range(1, n + 1):
        e = o + k * TRAINER_STRUCT
        if not (rom.u8(e) < 4 and 0 < rom.u32(e + 32) <= 6 and rom.u32(e + 24) <= 1 and rom.ptr_at(e + 36) is not None):
            bad += 1
            if bad > n // 20:
                return False
    return True


def anchor_trainers(rom: Rom) -> int:
    """Trainer 104 is SAMMY in vanilla FireRed (name field at +4). Every place the name occurs is checked for the shape of a
    trainer table, since the word can also turn up in a hack's text. When the name was edited, or the table moved, a table
    of that shape that the ROM points at is used."""
    sig, back = text.encode("SAMMY"), 4 + 104 * TRAINER_STRUCT
    named, i = [], rom.find(sig)
    while i >= 0:
        if _trainer_like(rom, i - back):
            named.append(i - back)
        i = rom.find(sig, i + 1)
    refs = rom.referenced()
    pointed = [o for o in named if o in refs] or [o for o in sorted(refs) if o % 4 == 0 and _trainer_like(rom, o)]
    if pointed or named:
        return (pointed or named)[0]
    raise RomError("could not anchor trainers")


def _hdr_ok(rom: Rom, o: int | None, bare: bool = False) -> bool:
    """Whether `o` looks like a map header. `bare` also takes a map with no events at all, which hacks add; it is only used
    once the group table is known, since it makes a search of the whole ROM too easy to satisfy."""
    if o is None or o + 28 > rom.size:
        return False
    lay, ev, sc, con = (rom.ptr_at(o + 4 * i) for i in range(4))
    music, lid = rom.u16(o + 16), rom.u16(o + 18)
    if lay is None or (ev is None and not (bare and rom.u32(o + 4) == 0)):
        return False
    if rom.u32(o + 8) != 0 and sc is None:  # hack-added maps often have no map script table at all
        return False
    if rom.u32(o + 12) != 0 and con is None:
        return False
    no_music = (0xFFFF, 0x7FFF) if rom.is_rse_family else (0xFFFF,)  # Ruby, Sapphire and Emerald also use 0x7FFF
    return (music < 0x1000 or music in no_music) and lid < 0x400


def _group_ok(rom: Rom, arr: int | None, bare: bool = False) -> bool:
    """A map group array: points at a map header, or is a freed array a hack left in the table (an empty group)."""
    if arr is None:
        return False
    return _hdr_ok(rom, rom.ptr_at(arr), bare) or (arr + 4 <= rom.size and rom.u32(arr) in (0xF7F7F7F7, 0xFFFFFFFF))


# Overworld_GetMapHeaderByGroupAndId as every retail FireRed and LeafGreen compiles it; its literal word follows at once
_GET_MAP_HEADER = bytes.fromhex("00040904034a800b80180068890b091808687047")


def anchor_map_groups(rom: Rom) -> int:
    """Find gMapGroups: a table of pointers to arrays of pointers to map headers."""
    return map_group_table(rom)[0]


def map_group_table(rom: Rom) -> tuple[int, int, bool]:
    """(offset, key, rebuilt) of the map group table. Each word of the table XOR the key is a pointer to a group array; the key is 0
    unless a hack scrambled the table. The game's own map header lookup is asked first, since a hack that rebuilds the table
    can leave an old one behind that looks just as good. The whole ROM is searched only when that lookup says nothing. `rebuilt` means the hack replaced the lookup itself."""
    found = _groups_from_code(rom)
    if found:
        return found
    return literals.track(rom, "anchor_map_groups", lambda: _scan_map_groups(rom)), 0, False


def _group_array(rom: Rom, table: int, key: int, i: int) -> int | None:
    o = table + 4 * i
    if o < 0 or o + 4 > rom.size:
        return None
    v = rom.u32(o) ^ key
    return rom.off(v) if rom.is_ptr(v) else None


def _group_arrays(rom: Rom, table: int, key: int) -> list[int]:
    """The group arrays: walk until the table stops pointing at valid ones. A freed array at the end is not a group."""
    arrays: list[int] = []
    while len(arrays) < 256:
        a = _group_array(rom, table, key, len(arrays))
        if not _group_ok(rom, a, True):
            break
        arrays.append(a)
    while arrays and not _hdr_ok(rom, rom.ptr_at(arrays[-1]), True):
        arrays.pop()
    return arrays


def _thumb_literals(rom: Rom, o: int, limit: int = 32) -> list[int]:
    """The words a short Thumb function loads from its literal pool, up to its first return."""
    out = []
    for p in range(o, min(o + 2 * limit, rom.size - 1), 2):
        op = rom.u16(p)
        if op & 0xF800 == 0x4800:  # ldr rd, [pc, #imm]
            q = ((p + 4) & ~3) + 4 * (op & 0xFF)
            if q + 4 <= rom.size:
                out.append(rom.u32(q))
        if op & 0xFF87 == 0x4700:  # bx
            break
    return out


def _groups_from_code(rom: Rom) -> tuple[int, int, bool] | None:
    """Read the table from Overworld_GetMapHeaderByGroupAndId, at its retail place. Either the function is untouched and its
    literal names the table, or the hack overwrote its start with a jump (`ldr rN, [pc]; bx rN`) to a replacement, whose
    literals hold the table and, when the table is scrambled, the XOR key."""
    candidates: list[tuple[int, int, bool]] = []
    for slot in literals.slots(rom, "anchor_map_groups"):
        fn = slot - len(_GET_MAP_HEADER)
        if fn < 0 or slot + 4 > rom.size:
            continue
        if rom.raw(fn, len(_GET_MAP_HEADER)) == _GET_MAP_HEADER:
            t = rom.ptr_at(slot)
            if t is not None:
                candidates.append((t, 0, False))
            continue
        op = rom.u16(fn)
        if fn % 4 or op & 0xF8FF != 0x4800 or rom.u16(fn + 2) != 0x4700 | (op >> 8 & 7) << 3:
            continue
        target = rom.ptr_at(fn + 4)
        if target is None:
            continue
        words = _thumb_literals(rom, target & ~1)
        tables = [rom.off(w) for w in words if rom.is_ptr(w) and w % 4 == 0]
        candidates += [(t, k, True) for t in tables for k in [0] + [w for w in words if w != rom.off(t) + ROM_BASE]]
    best, size = None, 0
    for t, k, rebuilt in candidates:
        arrays = _group_arrays(rom, t, k)
        if len(arrays) >= 20 and len(arrays) > size:
            best, size = (t, k, rebuilt), len(arrays)
    return best


def _scan_map_groups(rom: Rom) -> int:
    runs: list[tuple[int, int]] = []
    lo, hi = 0x100000, rom.size - 4  # modern-compiler builds place data elsewhere, so scan the whole ROM
    for o in range(lo, hi, 4):
        n = 0
        while o + 4 * n + 4 <= rom.size and n < 256:
            arr = rom.ptr_at(o + 4 * n)
            if not _group_ok(rom, arr):
                break
            n += 1
        while n and not _hdr_ok(rom, rom.ptr_at(rom.ptr_at(o + 4 * (n - 1)))):  # a freed array at the end is not a group
            n -= 1
        if n >= 20 and _hdr_ok(rom, rom.ptr_at(rom.ptr_at(o))):
            runs.append((n, o))
    if not runs:
        raise RomError("could not anchor map groups")
    runs = [(n, o) for n, o in runs if _arrays_are_headers(rom, [rom.ptr_at(o + 4 * i) for i in range(n)])] or runs
    pointed = set(rom.live([o for _, o in runs]))
    return max((r for r in runs if r[1] in pointed), key=lambda r: (r[0], -r[1]))[1]


def _hole(rom: Rom, o: int) -> bool:
    """A slot a hack cleared in a group array (a deleted map)."""
    return o + 4 <= rom.size and rom.u32(o) in (0xFFFFFFFF, 0xF7F7F7F7, 0)


def _arrays_are_headers(rom: Rom, arrays: list[int]) -> bool:
    """In a real group table every word of every array points at a map header. A run inside one group array (whose words are
    headers, not arrays) passes the loose per-entry test but fails this one."""
    arrs = sorted(set(arrays) - {None})
    good = tot = 0
    for k, a in enumerate(arrs):
        if rom.u32(a) in (0xF7F7F7F7, 0xFFFFFFFF):
            continue
        end = arrs[k + 1] if k + 1 < len(arrs) else a + 4 * 64
        tot += 1
        good += all(_hole(rom, a + 4 * j) or _hdr_ok(rom, rom.ptr_at(a + 4 * j)) for j in range(max(1, min(256, (end - a) // 4))))
    return tot > 0 and good >= 0.8 * tot


# ---- readers ---------------------------------------------------------------
def species_count(rom: Rom) -> int:
    """How many species entries (id 0 included) the hack's data tables hold; never below the retail 412."""
    from . import species_names
    return species_names.species_count(rom) if rom is not None else NUM_SPECIES


def read_species(rom: Rom, count: int | None = None) -> list[dict]:
    count = species_count(rom) if count is None else count
    stats = anchor_base_stats(rom)
    names = anchor_species_names(rom)
    count = min(count, (rom.size - stats) // BASESTATS_STRUCT)
    rom.ledger.claim(stats, count * BASESTATS_STRUCT, "base_stats")
    rom.ledger.claim(names, count * SPECIES_NAME_LEN, "species_names")
    out = []
    for i in range(count):
        o = stats + i * BASESTATS_STRUCT
        r = rom.raw(o, BASESTATS_STRUCT)
        out.append(
            {
                "id": i,
                "name": text.decode(rom.raw(names + i * SPECIES_NAME_LEN, SPECIES_NAME_LEN)),
                "offset": o,
                "hp": r[0], "attack": r[1], "defense": r[2],
                "speed": r[3], "sp_attack": r[4], "sp_defense": r[5],
                "type1": r[6], "type2": r[7], "catch_rate": r[8], "exp_yield": r[9],
                "ev_yield": rom.u16(o + 10),
                "held_item1": rom.u16(o + 12), "held_item2": rom.u16(o + 14),
                "gender_ratio": r[16], "egg_cycles": r[17], "friendship": r[18],
                "growth_rate": r[19], "egg_group1": r[20], "egg_group2": r[21],
                "ability1": r[22], "ability2": r[23], "safari_flee": r[24],
                "color_flip": r[25], "hidden_ability": r[26],
            }
        )
    return out


def move_count(rom: Rom) -> int:
    """How many move ids (0 included) hold a move of the hack's: its names table, found when names were matched; else the retail 355."""
    return max(NUM_MOVES, getattr(rom, "_move_count", 0))


def read_moves(rom: Rom, count: int = NUM_MOVES) -> list[dict]:
    mv = anchor_moves(rom)
    names = anchor_move_names(rom)
    rom.ledger.claim(mv, NUM_MOVES * MOVE_STRUCT, "moves")
    rom.ledger.claim(names, NUM_MOVES * MOVE_NAME_LEN, "move_names")
    out = []
    for i in range(count):
        o = mv + i * MOVE_STRUCT
        r = rom.raw(o, MOVE_STRUCT)
        out.append(
            {
                "id": i,
                "name": text.decode(rom.raw(names + i * MOVE_NAME_LEN, MOVE_NAME_LEN)),
                "offset": o,
                "effect": r[0], "power": r[1], "type": r[2], "accuracy": r[3],
                "pp": r[4], "secondary_chance": r[5], "target": r[6],
                "priority": rom.s8(o + 7), "flags": r[8],
            }
        )
    return out


def item_count(rom: Rom) -> int:
    """Like move_count, for items."""
    return max(NUM_ITEMS, getattr(rom, "_item_count", 0))


def long_name(rom: Rom, o: int) -> str | None:
    """A name too long for its table (Unbound: Never-Melt Ice, Galarica Cuff) sits elsewhere, with a pointer in the entry's first four
    bytes; the rest of the entry is what was left of the cut-off name."""
    p = rom.ptr_at(o)
    if p is None or p + 24 > rom.size or (end := rom.raw(p, 24).find(b"\xff")) <= 0:
        return None
    long = text.decode(rom.raw(p, end + 1))
    return long if re.fullmatch(r"[A-Z][A-Za-z0-9é .,'’!?-]+", long) else None


def read_items(rom: Rom, count: int = NUM_ITEMS) -> list[dict]:
    base = anchor_items(rom)
    rom.ledger.claim(base, NUM_ITEMS * ITEM_STRUCT, "items")
    out = []
    for i in range(count):
        o = base + i * ITEM_STRUCT
        desc = rom.ptr_at(o + 20)
        out.append(
            {
                "id": i,
                "name": long_name(rom, o) or text.decode(rom.raw(o, 14)),
                "offset": o,
                "item_id_field": rom.u16(o + 14),
                "price": rom.u16(o + 16),
                "hold_effect": rom.u8(o + 18),
                "hold_effect_param": rom.u8(o + 19),
                "description_offset": desc,
                "importance": rom.u8(o + 24),
                "pocket": rom.u8(o + 26),
                "type": rom.u8(o + 27),
                "field_use_ptr": rom.u32(o + 28),
                "battle_usage": rom.u8(o + 32),
                "battle_use_ptr": rom.u32(o + 36),
                "secondary_id": rom.u8(o + 40),
            }
        )
    return out


def _party_entry_size(flags: int) -> int:
    # FireRed pads every party entry: 8 bytes (default moves) or 16 (custom moves).
    # Layout: iv u16, level u16, species u16, then [held item u16 if flag 2],
    # then moves[4] u16 if flag 1 (so moves sit at +6, or +8 when an item is present).
    # Verified empirically against all 743 trainers in v1.0 and v1.1.
    return 16 if flags & 1 else 8


def read_trainers(rom: Rom, count: int = NUM_TRAINERS) -> list[dict]:
    base = anchor_trainers(rom)
    rom.ledger.claim(base, count * TRAINER_STRUCT, "trainers")
    out = []
    for i in range(count):
        o = base + i * TRAINER_STRUCT
        flags = rom.u8(o)
        count = rom.u32(o + 32)
        party_off = rom.ptr_at(o + 36)
        party = []
        if party_off is not None and 0 < count <= 6:
            sz = _party_entry_size(flags)
            rom.ledger.claim(party_off, sz * count, "trainer_party", f"trainer {i}")
            for k in range(count):
                p = party_off + k * sz
                mon = {"iv": rom.u16(p), "level": rom.u16(p + 2), "species": rom.u16(p + 4)}
                q = p + 6
                if flags & 2:
                    mon["held_item"] = rom.u16(q)
                    q += 2
                if flags & 1:
                    mon["moves"] = [rom.u16(q + 2 * m) for m in range(4)]
                party.append(mon)
        out.append(
            {
                "id": i,
                "offset": o,
                "party_flags": flags,
                "trainer_class": rom.u8(o + 1),
                "gender_music": rom.u8(o + 2),
                "pic": rom.u8(o + 3),
                "name": text.decode(rom.raw(o + 4, 12)),
                "items": [rom.u16(o + 16 + 2 * k) for k in range(4)],
                "double_battle": rom.u32(o + 24),
                "ai_flags": rom.u32(o + 28),
                "party_offset": party_off,
                "party": party,
            }
        )
    from . import trainer_builds
    trainer_builds.attach(rom, out)
    return out


# ---- maps --------------------------------------------------------------------
def _read_events(rom: Rom, ev: int) -> dict:
    n_obj, n_warp, n_coord, n_bg = (rom.u8(ev + k) for k in range(4))
    rom.ledger.claim(ev, 20, "map_events")
    objs, warps, coords, bgs = [], [], [], []
    p = rom.ptr_at(ev + 4)
    if p is not None and n_obj and p + 24 * n_obj <= len(rom.data):
        rom.ledger.claim(p, 24 * n_obj, "object_events")
        for k in range(n_obj):
            o = p + 24 * k
            objs.append(
                {
                    "local_id": rom.u8(o), "graphics_id": rom.u8(o + 1), "graphics_hi": rom.u8(o + 3), "kind": rom.u8(o + 2),
                    "x": rom.s16(o + 4), "y": rom.s16(o + 6), "elevation": rom.u8(o + 8),
                    "movement_type": rom.u8(o + 9), "movement_range": rom.u8(o + 10),
                    "trainer_type": rom.u16(o + 12), "trainer_range_or_berry": rom.u16(o + 14),
                    "script_offset": rom.ptr_at(o + 16), "flag": rom.u16(o + 20),
                }
            )
    p = rom.ptr_at(ev + 8)
    if p is not None and n_warp and p + 8 * n_warp <= len(rom.data):
        rom.ledger.claim(p, 8 * n_warp, "warp_events")
        for k in range(n_warp):
            o = p + 8 * k
            warps.append(
                {
                    "x": rom.s16(o), "y": rom.s16(o + 2), "elevation": rom.u8(o + 4),
                    "warp_id": rom.u8(o + 5), "dest_map": rom.u8(o + 6), "dest_group": rom.u8(o + 7),
                }
            )
    p = rom.ptr_at(ev + 12)
    if p is not None and n_coord and p + 16 * n_coord <= len(rom.data):
        rom.ledger.claim(p, 16 * n_coord, "coord_events")
        for k in range(n_coord):
            o = p + 16 * k
            coords.append(
                {
                    "x": rom.u16(o), "y": rom.u16(o + 2), "elevation": rom.u8(o + 4),
                    "trigger_var": rom.u16(o + 6), "trigger_value": rom.u16(o + 8),
                    "script_offset": rom.ptr_at(o + 12),
                }
            )
    p = rom.ptr_at(ev + 16)
    if p is not None and n_bg and p + 12 * n_bg <= len(rom.data):
        rom.ledger.claim(p, 12 * n_bg, "bg_events")
        for k in range(n_bg):
            o = p + 12 * k
            bgs.append(
                {
                    "x": rom.u16(o), "y": rom.u16(o + 2), "elevation": rom.u8(o + 4),
                    "kind": rom.u8(o + 5), "data": rom.raw(o + 8, 4).hex(),
                    "script_offset": rom.ptr_at(o + 8) if rom.u8(o + 5) < 5 else None,
                }
            )
    return {"objects": objs, "warps": warps, "coords": coords, "bgs": bgs}


def read_layout(rom: Rom, lay_off: int) -> dict:
    w, ht = rom.s32(lay_off), rom.s32(lay_off + 4)
    implausible = not (0 < w <= 1024 and 0 < ht <= 1024)
    if implausible:  # the header's layout pointer lands on other data: keep the map, with a 1x1 stand-in layout
        w = ht = 1
    rom.ledger.claim(lay_off, 24, "map_layout")
    out = {
        "offset": lay_off, "width": w, "height": ht, "implausible": implausible,
        "border_offset": rom.ptr_at(lay_off + 8),
        "blockdata_offset": rom.ptr_at(lay_off + 12),
        "primary_tileset_offset": rom.ptr_at(lay_off + 16),
        "secondary_tileset_offset": rom.ptr_at(lay_off + 20),
    }
    if rom.game_code.startswith("BP"):       # FireRed and LeafGreen: the pattern outside the map has a size of its own
        bw, bh = rom.u8(lay_off + 24), rom.u8(lay_off + 25)
        if 0 < bw <= 8 and 0 < bh <= 8:
            out["border_width"], out["border_height"] = bw, bh
    if out["blockdata_offset"] is not None:
        rom.ledger.claim(out["blockdata_offset"], 2 * w * ht, "map_blockdata")
    return out


def layout_by_id(rom: Rom, maps: dict, lid: int) -> dict | None:
    """A layout by its number, for the ones only a script puts in place (setmaplayoutindex) and no map header names.
    gMapLayouts is found from the maps: their headers give both the number and the layout."""
    if "layout_table" not in maps:
        votes: dict[int, int] = {}
        pairs = {m["layout_id"]: m["layout_offset"] for m in maps["maps"] if m.get("layout_offset") is not None and m.get("layout_id")}
        for i in sorted(pairs)[::max(1, len(pairs) // 12)]:
            want, at = (pairs[i] + 0x08000000).to_bytes(4, "little"), -1
            while (at := rom.data.find(want, at + 1)) >= 0:
                if at % 4 == 0:
                    votes[at - 4 * (i - 1)] = votes.get(at - 4 * (i - 1), 0) + 1
        best = max(votes, key=votes.get, default=None)
        # an old copy that the hack stopped updating loses on the maps it no longer describes
        good = [t for t in votes if votes[t] > 3]
        if good:
            best = max(good, key=lambda t: sum(rom.ptr_at(t + 4 * (i - 1)) == o for i, o in pairs.items()))
        maps["layout_table"] = best if best is not None and votes[best] > 3 else None
    t = maps["layout_table"]
    off = rom.ptr_at(t + 4 * (lid - 1)) if t is not None and lid else None
    if off is None:
        return None
    out = read_layout(rom, off)
    return None if out["implausible"] or out["blockdata_offset"] is None else out


def read_maps(rom: Rom) -> dict:
    groups_off, key, rebuilt = map_group_table(rom)
    arrays = _group_arrays(rom, groups_off, key)
    rom.ledger.claim(groups_off, 4 * len(arrays), "map_groups")
    maps, layouts = [], {}
    for g, arr in enumerate(arrays):
        # arrays need not be in group order (a hack moves the one it adds maps to): the nearest array above bounds this one
        end = min((a for a in arrays if a > arr), default=None)
        others = {rom.ptr_at(a) for k, a in enumerate(arrays) if k != g}
        n = 0
        while True:
            o = arr + 4 * n
            if end is not None and o >= end:
                break
            h = rom.ptr_at(o)
            if rebuilt:  # written out whole: no holes, no stale copies to run into, and maps may be listed twice
                if not _hdr_ok(rom, h, True):
                    break
                n += 1
                continue
            if h is None and _hole(rom, o) and (end is not None or any(
                    (q := rom.ptr_at(o + 4 * k)) is not None and _hdr_ok(rom, q, True) for k in range(1, 64))):
                n += 1  # a deleted map; the group goes on after it
                continue
            if h is None or not _hdr_ok(rom, h, True) or (n and h in others):  # `others`: the old copy of a moved array
                break
            n += 1
        while n and rom.ptr_at(arr + 4 * (n - 1)) is None:
            n -= 1
        rom.ledger.claim(arr, 4 * n, "map_group_array", f"group {g}")
        for m in range(n):
            h = rom.ptr_at(arr + 4 * m)
            if h is None:  # the hole keeps its number so later maps keep theirs
                continue
            rom.ledger.claim(h, 28, "map_header", f"{g}.{m}")
            lay_off = rom.ptr_at(h)
            ev_off = rom.ptr_at(h + 4)
            scripts_off = rom.ptr_at(h + 8)
            con_off = rom.ptr_at(h + 12)
            if lay_off not in layouts:
                layouts[lay_off] = read_layout(rom, lay_off)
            entry = {
                "group": g, "num": m, "header_offset": h, "layout_offset": lay_off,
                "events_offset": ev_off, "scripts_offset": scripts_off,
                "connections_offset": con_off,
                "music": rom.u16(h + 16), "layout_id": rom.u16(h + 18),
                "region_section": rom.u8(h + 20), "cave": rom.u8(h + 21),
                "weather": rom.u8(h + 22), "map_type": rom.u8(h + 23),
                "tail": rom.raw(h + 24, 4).hex(),
            }
            if con_off is not None:
                cnt = rom.u32(con_off)
                lst = rom.ptr_at(con_off + 4)
                entry["connections"] = []
                if lst is not None and 0 < cnt <= 16:
                    rom.ledger.claim(con_off, 8, "map_connections")
                    rom.ledger.claim(lst, 12 * cnt, "map_connection_list")
                    for k in range(cnt):
                        q = lst + 12 * k
                        entry["connections"].append(
                            {"direction": rom.u32(q), "offset": rom.s32(q + 4),
                             "group": rom.u8(q + 8), "map": rom.u8(q + 9)}
                        )
            if ev_off is not None:
                entry["events"] = _read_events(rom, ev_off)
            maps.append(entry)
    out = {"group_table_offset": groups_off, "group_table_key": key, "groups": len(arrays), "maps": maps}
    _follow_layout_numbers(rom, out, layouts)
    out["layouts"] = sorted(layouts.values(), key=lambda x: x["offset"])
    return out


def _follow_layout_numbers(rom: Rom, maps: dict, layouts: dict) -> None:
    """A map header holds a layout pointer and a layout number. The game replaces the pointer with gMapLayouts[number - 1] when the map
    loads, so where a hack changed only one of them the number is what the player sees (32 maps of Ash Gray)."""
    lst = maps["maps"]
    found = {n: layout_by_id(rom, maps, n) for n in {m["layout_id"] for m in lst if m.get("layout_id")}}
    differ = [m for m in lst if (l := found.get(m["layout_id"])) and m["layout_offset"] is not None and l["offset"] != m["layout_offset"]]
    if 5 * len(differ) > len(lst):       # not the table the game uses
        return
    for m in differ:
        l = found[m["layout_id"]]
        m["header_layout_offset"], m["layout_offset"] = m["layout_offset"], l["offset"]
        layouts.setdefault(l["offset"], l)
