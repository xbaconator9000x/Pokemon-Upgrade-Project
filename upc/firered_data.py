"""Readers for the remaining FireRed gameplay tables: level-up learnsets, TM/HM and tutor compatibility, egg moves,
evolutions, move and item descriptions, species to national dex numbers and dex entries.

Like firered.py every table is found by content (a signature taken from the vanilla values of its first entries), not by
a fixed offset, so any ROM whose tables were only moved or edited after the first few entries is found. A table that
cannot be anchored raises RomError and `upc doctor` reports it.
"""

from __future__ import annotations

import struct

from . import firered, text
from .rom import Rom, RomError

NUM_SPECIES = firered.NUM_SPECIES
NUM_MOVES = firered.NUM_MOVES
NUM_TMHM = 58
NUM_TUTORS = 15
EGG_OFFSET = 20000
LEVEL_UP_END = 0xFFFF
EVO_STRUCT = 8
EVOS_PER_MON = 5
DEX_STRUCT = 0x24

# vanilla signature values (first TM/HM moves, first tutor moves, Bulbasaur/Ivysaur masks)
TM_SIG = (264, 337, 352, 347)
TUTOR_SIG = (5, 14, 25, 34, 38)
TMHM_MASK = 0x00E41E0884350720
TUTOR_MASK = 0x409A
FR_EVO_METHODS = {1: "FRIENDSHIP", 2: "FRIENDSHIP_DAY", 3: "FRIENDSHIP_NIGHT", 4: "LEVEL", 5: "TRADE", 6: "TRADE_ITEM",
                  7: "ITEM", 8: "LEVEL_ATK_GT_DEF", 9: "LEVEL_ATK_EQ_DEF", 10: "LEVEL_ATK_LT_DEF",
                  11: "LEVEL_SILCOON", 12: "LEVEL_CASCOON", 13: "LEVEL_NINJASK", 14: "LEVEL_SHEDINJA", 15: "BEAUTY"}


def _find_one(rom: Rom, sig: bytes, what: str) -> int:
    i = rom.find(sig)
    if i < 0:
        raise RomError(f"could not anchor {what}")
    return i


def anchor_level_up(rom: Rom) -> int:
    """gLevelUpLearnsets: the pointer table; find Bulbasaur's list and the pointer to it (species 1)."""
    start = 0
    while True:
        i = rom.find(struct.pack("<3H", 33 | 1 << 9, 45 | 4 << 9, 73 | 7 << 9), start)
        if i < 0:
            raise RomError("could not anchor level-up learnsets")
        ptr = struct.pack("<I", 0x08000000 + i)
        j = rom.find(ptr)
        while j >= 0:
            base = j - 4
            if base >= 0 and _plausible_ptr_table(rom, base, NUM_SPECIES):
                return base
            j = rom.find(ptr, j + 1)
        start = i + 1


def _plausible_ptr_table(rom: Rom, base: int, n: int) -> bool:
    if base + 4 * n > rom.size:
        return False
    for k in range(n):
        if rom.ptr_at(base + 4 * k) is None:
            return False
    return True


def read_level_up(rom: Rom) -> dict[int, list[tuple[int, int]]]:
    """species id -> [(level, move id)] in ROM order."""
    base = anchor_level_up(rom)
    rom.ledger.claim(base, 4 * NUM_SPECIES, "level_up_learnset_table")
    out: dict[int, list[tuple[int, int]]] = {}
    for sp in range(1, NUM_SPECIES):
        p = rom.ptr_at(base + 4 * sp)
        lst = []
        n = 0
        while p + 2 * n + 2 <= rom.size:
            v = rom.u16(p + 2 * n)
            n += 1
            if v == LEVEL_UP_END:
                break
            lst.append((v >> 9, v & 0x1FF))
            if n > 100:
                raise RomError(f"runaway level-up learnset for species {sp}")
        rom.ledger.claim(p, 2 * n, "level_up_learnset", f"species {sp}")
        out[sp] = lst
    return out


def anchor_tmhm_moves(rom: Rom) -> int:
    return _find_one(rom, struct.pack("<4H", *TM_SIG), "TM/HM move list")


def read_tmhm_moves(rom: Rom) -> list[int]:
    o = anchor_tmhm_moves(rom)
    rom.ledger.claim(o, 2 * NUM_TMHM, "tmhm_moves")
    return [rom.u16(o + 2 * i) for i in range(NUM_TMHM)]


def read_tmhm_learnsets(rom: Rom) -> dict[int, list[int]]:
    """species id -> move ids it can learn from TMs and HMs."""
    moves = read_tmhm_moves(rom)
    o = _find_one(rom, struct.pack("<QQQ", 0, TMHM_MASK, TMHM_MASK), "TM/HM compatibility") + 0
    rom.ledger.claim(o, 8 * NUM_SPECIES, "tmhm_learnsets")
    out = {}
    for sp in range(1, NUM_SPECIES):
        m = rom.u32(o + 8 * sp) | rom.u32(o + 8 * sp + 4) << 32
        out[sp] = [moves[i] for i in range(NUM_TMHM) if m >> i & 1]
    return out


def read_tutors(rom: Rom) -> tuple[list[int], dict[int, list[int]]]:
    mo = _find_one(rom, struct.pack("<5H", *TUTOR_SIG), "tutor move list")
    moves = [rom.u16(mo + 2 * i) for i in range(NUM_TUTORS)]
    lo = _find_one(rom, struct.pack("<3H", 0, TUTOR_MASK, TUTOR_MASK), "tutor compatibility")
    rom.ledger.claim(mo, 2 * NUM_TUTORS, "tutor_moves")
    rom.ledger.claim(lo, 2 * NUM_SPECIES, "tutor_learnsets")
    out = {}
    for sp in range(1, NUM_SPECIES):
        m = rom.u16(lo + 2 * sp)
        out[sp] = [moves[i] for i in range(NUM_TUTORS) if m >> i & 1]
    return moves, out


def read_egg_moves(rom: Rom) -> dict[int, list[int]]:
    """species id -> egg move ids. The list is `species + 20000, move, move, ... , species + 20000, ... 0xFFFF`."""
    o = _find_one(rom, struct.pack("<3H", 1 + EGG_OFFSET, 113, 130), "egg moves")
    out: dict[int, list[int]] = {}
    cur = None
    n = 0
    while True:
        v = rom.u16(o + 2 * n)
        n += 1
        if v == 0xFFFF:
            break
        if v > EGG_OFFSET:
            cur = v - EGG_OFFSET
            out[cur] = []
        elif cur is not None:
            out[cur].append(v)
        if n > 20000:
            raise RomError("runaway egg move list")
    rom.ledger.claim(o, 2 * n, "egg_moves")
    return out


def read_evolutions(rom: Rom) -> dict[int, list[dict]]:
    sig = struct.pack("<4H", 4, 16, 2, 0) + bytes(EVO_STRUCT * (EVOS_PER_MON - 1)) + struct.pack("<4H", 4, 32, 3, 0)
    o = _find_one(rom, sig, "evolution table") - EVO_STRUCT * EVOS_PER_MON
    rom.ledger.claim(o, EVO_STRUCT * EVOS_PER_MON * NUM_SPECIES, "evolution_table")
    out = {}
    for sp in range(1, NUM_SPECIES):
        lst = []
        for k in range(EVOS_PER_MON):
            q = o + (sp * EVOS_PER_MON + k) * EVO_STRUCT
            method, param, target = rom.u16(q), rom.u16(q + 2), rom.u16(q + 4)
            if method == 0:
                continue
            lst.append({"method": method, "param": param, "species": target})
        out[sp] = lst
    return out


def read_move_descriptions(rom: Rom) -> dict[int, str]:
    """move id -> description text in expansion source form (`\\n` line breaks). Moves 1..354 (index 0 is move 1)."""
    # the first description in vanilla starts "A physical attack"
    i = rom.find(text.encode("A physical attack", terminate=False))
    if i < 0:
        raise RomError("could not anchor move descriptions")
    j = rom.find(struct.pack("<I", 0x08000000 + i))
    if j < 0:
        raise RomError("could not anchor move descriptions")
    rom.ledger.claim(j, 4 * (NUM_MOVES - 1), "move_descriptions")
    out = {}
    for k in range(NUM_MOVES - 1):
        out[k + 1] = _text_at(rom, rom.ptr_at(j + 4 * k), "move_description_text")
    return out


def _text_at(rom: Rom, p: int | None, kind: str) -> str:
    if p is None:
        return ""
    e = rom.data.find(b"\xff", p)
    rom.ledger.claim(p, e - p + 1, kind)
    return text.to_source(rom.data[p:e + 1])[0]


def read_item_descriptions(rom: Rom) -> dict[int, str]:
    return {it["id"]: _text_at(rom, it["description_offset"], "item_description_text") for it in firered.read_items(rom)}


def read_species_to_dex(rom: Rom) -> list[int]:
    """National dex number per species id (index 0 is species 1 in the ROM; returned with a leading 0 for species 0)."""
    sig = struct.pack("<20H", *range(1, 21))
    start = 0
    while True:
        i = rom.find(sig, start)
        if i < 0:
            raise RomError("could not anchor species to national dex table")
        if rom.u16(i + 2 * 250) == 251 and rom.u16(i + 2 * 276) == 252:
            rom.ledger.claim(i, 2 * (NUM_SPECIES - 1), "species_to_dex")
            return [0] + [rom.u16(i + 2 * k) for k in range(NUM_SPECIES - 1)]
        start = i + 1


def read_dex_entries(rom: Rom) -> dict[int, dict]:
    """national dex number -> {category, height, weight, description (page 1)}."""
    cat = text.encode("SEED", terminate=False) + b"\xff"
    start = 0
    to_dex = read_species_to_dex(rom)
    top = max(to_dex)
    while True:
        i = rom.find(cat, start)
        if i < 0:
            raise RomError("could not anchor dex entries")
        # Bulbasaur is entry 1: height 7, weight 69; the entry before it is the placeholder
        if rom.u16(i + 12) == 7 and rom.u16(i + 14) == 69 and rom.ptr_at(i + 16) is not None:
            base = i - DEX_STRUCT
            break
        start = i + 1
    out = {}
    for d in range(1, top + 1):
        o = base + d * DEX_STRUCT
        out[d] = {
            "category": text.decode(rom.raw(o, 12)),
            "height": rom.u16(o + 12), "weight": rom.u16(o + 14),
            "description": _text_at(rom, rom.ptr_at(o + 16), "dex_text"),
            "description2": _text_at(rom, rom.ptr_at(o + 20), "dex_text"),
            "pokemon_scale": rom.u16(o + 26), "pokemon_offset": rom.s16(o + 28),
            "trainer_scale": rom.u16(o + 30), "trainer_offset": rom.s16(o + 32),
        }
    rom.ledger.claim(base, DEX_STRUCT * (top + 1), "dex_entries")
    return out
