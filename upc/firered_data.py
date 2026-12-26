"""Readers for the remaining FireRed gameplay tables: level-up learnsets, TM/HM and tutor compatibility, egg moves,
evolutions, move and item descriptions, species to national dex numbers and dex entries.

Like firered.py every table is found by content (a signature taken from the vanilla values of its first entries), not by
a fixed offset, so any ROM whose tables were only moved or edited after the first few entries is found. A table that
cannot be anchored raises RomError and `upc doctor` reports it.
"""

from __future__ import annotations

import struct

from . import firered, text
from .firered import anchor_vote
from . import literals
from .rom import Rom, RomError

NUM_SPECIES = firered.NUM_SPECIES
NUM_MOVES = firered.NUM_MOVES
NUM_TM = 50
NUM_HM = 8
NUM_TMHM = NUM_TM + NUM_HM
NUM_TUTORS = 15
EGG_OFFSET = 20000
LEVEL_UP_END = 0xFFFF
EVO_STRUCT = 8
EVOS_PER_MON = 5
EVOS_PER_MON_WIDE = 16
FORM_CHANGE_METHODS = (253, 254)  # CFRU's Gigantamax and Mega entries, which are not evolutions
DEX_STRUCT = 0x24

# vanilla signature values (first TM/HM moves, first tutor moves, Bulbasaur/Ivysaur masks)
TM_SIG = (264, 337, 352, 347)
TUTOR_SIG = (5, 14, 25, 34, 38)
TMHM_MASK = 0x00E41E0884350720
TUTOR_MASK = 0x409A
FR_EVO_METHODS = {1: "FRIENDSHIP", 2: "FRIENDSHIP_DAY", 3: "FRIENDSHIP_NIGHT", 4: "LEVEL", 5: "TRADE", 6: "TRADE_ITEM",
                  7: "ITEM", 8: "LEVEL_ATK_GT_DEF", 9: "LEVEL_ATK_EQ_DEF", 10: "LEVEL_ATK_LT_DEF",
                  11: "LEVEL_SILCOON", 12: "LEVEL_CASCOON", 13: "LEVEL_NINJASK", 14: "LEVEL_SHEDINJA", 15: "BEAUTY"}


def _find_all(rom: Rom, sig: bytes) -> list[int]:
    out, i = [], rom.find(sig)
    while i >= 0 and len(out) < 64:
        out.append(i)
        i = rom.find(sig, i + 1)
    return out


def _find_one(rom: Rom, sig: bytes, what: str) -> int:
    """The first place `sig` occurs that the ROM points at (the live copy of a moved table), else the first place."""
    def find():
        found = _find_all(rom, sig)
        if not found:
            raise RomError(f"could not anchor {what}")
        return rom.live(found)[0]
    return literals.track(rom, "find:" + what, find)


def anchor_level_up(rom: Rom) -> int:
    """gLevelUpLearnsets: the pointer table. Bulbasaur's, Ivysaur's and Venusaur's lists are found by content, then the
    pointers to them (species 1, 2 and 3) vote for the table start, so one edited starter does not hide the table."""
    lists = [(1, [(1, 33), (4, 45), (7, 73)]), (2, [(1, 33), (1, 45), (1, 73)]), (3, [(1, 33), (1, 45), (1, 73)])]
    votes: dict[int, int] = {}
    for idx, ents in lists:
        sig = struct.pack("<3H", *[(lv << 9) | mv for lv, mv in ents])
        start = 0
        while True:
            i = rom.find(sig, start)
            if i < 0:
                break
            ptr = struct.pack("<I", 0x08000000 + i)
            j = rom.find(ptr)
            while j >= 0:
                base = j - 4 * idx
                if base >= 0 and _plausible_ptr_table(rom, base, NUM_SPECIES):
                    votes[base] = votes.get(base, 0) + 1
                j = rom.find(ptr, j + 1)
            start = i + 1
    if not votes:
        raise RomError("could not anchor level-up learnsets")
    return max(rom.live(list(votes)), key=votes.get)


def _plausible_ptr_table(rom: Rom, base: int, n: int) -> bool:
    if base + 4 * n > rom.size:
        return False
    for k in range(n):
        if rom.ptr_at(base + 4 * k) is None:
            return False
    return True


def _level_up_list(rom: Rom, p: int, sp: int, wide: bool) -> tuple[list[tuple[int, int]], int]:
    """One species' list. The retail format is a u16 per move (level << 9 | move) ending in 0xFFFF; some hacks (Unbound) use
    three bytes per move (u16 move, u8 level) ending in an entry whose level byte is 0xFF."""
    lst, n, step = [], 0, 3 if wide else 2
    while p + step * n + step <= rom.size:
        v = rom.u16(p + step * n)
        if (rom.u8(p + 3 * n + 2) == 0xFF) if wide else (v == LEVEL_UP_END):
            n += 1
            break
        lst.append((rom.u8(p + 3 * n + 2), v) if wide else (v >> 9, v & 0x1FF))
        n += 1
        if n > 100:
            raise RomError(f"runaway level-up learnset for species {sp}")
    return lst, step * n


def read_level_up(rom: Rom, count: int | None = None) -> dict[int, list[tuple[int, int]]]:
    """species id -> [(level, move id)] in ROM order. An added species whose list cannot be read is left out."""
    count = firered.species_count(rom) if count is None else count
    base = anchor_level_up(rom)
    rom.ledger.claim(base, 4 * count, "level_up_learnset_table")
    out: dict[int, list[tuple[int, int]]] = {}
    wide = False
    for sp in range(1, count):
        p = rom.ptr_at(base + 4 * sp)
        try:
            lst, size = _level_up_list(rom, p, sp, wide)
        except RomError:
            if sp >= NUM_SPECIES:
                continue
            if wide or sp != 1:
                raise
            wide = True
            lst, size = _level_up_list(rom, p, sp, wide)
        rom.ledger.claim(p, size, "level_up_learnset", f"species {sp}")
        out[sp] = lst
    return out


def anchor_tmhm_moves(rom: Rom) -> int:
    return anchor_vote(rom, [(struct.pack("<4H", *TM_SIG), 0), (struct.pack("<4H", 46, 92, 258, 339), 8),
                             (struct.pack("<4H", 218, 76, 231, 85), 40)], "TM/HM move list")


def machines(rom: Rom) -> dict | None:
    """More than FireRed's 50 TMs (CFRU: 120): the engine reads the four tables through the words at fixed places, each species' TM row
    is 16 bytes, and the tutor rows are as many words as the tutors need. None for a hack with FireRed's tables."""
    if getattr(rom, "game_code", "") != "BPRE" or rom.revision != 0:
        return None
    if not hasattr(rom, "_machines"):
        rom._machines = None
        try:
            names = [i["name"].strip() for i in firered.read_items(rom, max(firered.item_count(rom), firered.NUM_ITEMS)) if i["pocket"] == 4]
        except RomError:
            names = []
        num = lambda k: max([int(n[2:]) for n in names if n[:2] == k and n[2:].isdigit()], default=0)
        tm, hm = num("TM"), num("HM")
        at = [rom.ptr_at(o) for o in (0x125A8C, 0x43C68, 0x120BE4, 0x120C30)]
        if NUM_TM < tm <= 120 and 0 < hm <= 8 and None not in at:
            tutors = (at[0] - at[2]) // 2 if 0 < at[0] - at[2] <= 2 * 192 else NUM_TUTORS
            rom._machines = {"tm": tm, "hm": hm, "moves": at[0], "learn": at[1], "tutors": tutors, "tutor_moves": at[2], "tutor_learn": at[3], "tutor_row": 4 * max(2, (tutors + 31) // 32)}
    return rom._machines


def num_tm(rom: Rom) -> int:
    w = machines(rom)
    return w["tm"] if w else NUM_TM


def _rows(rom: Rom, at: int, size: int, moves: list[int]) -> dict[int, list[int]]:
    out = {}
    for sp in range(1, firered.species_count(rom)):
        o = at + size * sp
        if o + size > rom.size:
            break
        m = int.from_bytes(rom.raw(o, size), "little")
        out[sp] = [x for i, x in enumerate(moves) if m >> i & 1 and x]
    return out


def read_tmhm_moves(rom: Rom) -> list[int]:
    if w := machines(rom):
        return [rom.u16(w["moves"] + 2 * i) for i in range(w["tm"] + w["hm"])]
    o = anchor_tmhm_moves(rom)
    rom.ledger.claim(o, 2 * NUM_TMHM, "tmhm_moves")
    return [rom.u16(o + 2 * i) for i in range(NUM_TMHM)]


def read_tmhm_learnsets(rom: Rom) -> dict[int, list[int]]:
    """species id -> move ids it can learn from TMs and HMs."""
    moves = read_tmhm_moves(rom)
    if w := machines(rom):
        return _rows(rom, w["learn"], 16, moves)
    # Bulbasaur and Ivysaur, Ivysaur and Venusaur, Charmander and Charmeleon: one edited starter does not hide the table
    o = anchor_vote(rom, [(struct.pack("<2Q", TMHM_MASK, TMHM_MASK), 8), (struct.pack("<2Q", TMHM_MASK, 0x00E41E0886354730), 16),
                          (struct.pack("<2Q", 0x00A61EA4CC510623, 0x00A61EA4CC510623), 32)], "TM/HM compatibility")
    rom.ledger.claim(o, 8 * NUM_SPECIES, "tmhm_learnsets")
    out = {}
    for sp in range(1, NUM_SPECIES):
        m = rom.u32(o + 8 * sp) | rom.u32(o + 8 * sp + 4) << 32
        out[sp] = [moves[i] for i in range(NUM_TMHM) if m >> i & 1]
    return out


def special_tutors(rom: Rom) -> list[int]:
    """CFRU's tutors past the table (Draco Meteor, the pledges and the like): GetExpandedTutorMove returns their moves from a `switch`."""
    d = rom.data
    if not machines(rom) or d[0x120BA8:0x120BAC] != bytes.fromhex("00490847"):
        return []
    f = struct.unpack_from("<I", d, 0x120BAC)[0] - 0x08000001
    w = machines(rom)["tutors"]
    if not 0 < f < len(d) - 0x60 or d[f:f + 3] != b"\x03\x00" + bytes([w]) or d[f + 3] != 0x3B or d[f + 7] != 0x2B:
        return []                       # movs r3, r0; subs r3, #tutors; push {lr}; cmp r3, #last; bhi; movs r0, r3; bl switch
    n, table, out = d[f + 6] + 1, f + 16, []
    for i in range(n):
        o, r3 = table + 2 * d[table + i], 0
        for _ in range(8):
            h = struct.unpack_from("<H", d, o)[0]
            o += 2
            if h >> 8 == 0x23:
                r3 = h & 0xFF
            elif h >> 8 == 0x33:
                r3 += h & 0xFF
            elif h >> 11 == 0 and h & 0x3F == 0x1B:
                r3 <<= h >> 6 & 31
            elif h >> 8 == 0x4B:
                r3 = struct.unpack_from("<I", d, ((o + 2) & ~3) + 4 * (h & 0xFF))[0]
            elif h >> 11 == 0x1C:
                o += 2 + 2 * ((h & 0x7FF) - ((h & 0x400) << 1))
            else:
                break
        out.append(r3 if 0 < r3 < 1024 else 0)
    return out


def read_tutors(rom: Rom) -> tuple[list[int], dict[int, list[int]]]:
    if hasattr(rom, "emerald_tutors"):
        return rom.emerald_tutors
    if w := machines(rom):
        moves = [rom.u16(w["tutor_moves"] + 2 * i) for i in range(w["tutors"])]
        return moves, _rows(rom, w["tutor_learn"], w["tutor_row"], moves)
    if rom.revision == 0 and rom.raw(0x120BA8, 8) == bytes.fromhex("40000149405a7047") and rom.raw(0x120BE8, 6) == bytes.fromhex("074a0732d208"):
        # Hex Maniac Advance's expandable tutors: as many moves as the count beside the code says, a species' row in bytes
        at, learn, n = rom.ptr_at(0x120BB0), rom.ptr_at(0x120C04), rom.u32(0x120C08)
        if at is not None and learn is not None and 0 < n <= 256:
            moves = [rom.u16(at + 2 * i) for i in range(n)]
            rom.ledger.claim(at, 2 * n, "tutor_moves")
            return moves, _rows(rom, learn, (n + 7) // 8, moves)
    mo = anchor_vote(rom, [(struct.pack("<5H", *TUTOR_SIG), 0), (struct.pack("<5H", 68, 69, 102, 118, 135), 10)], "tutor move list")
    moves = [rom.u16(mo + 2 * i) for i in range(NUM_TUTORS)]
    lo = anchor_vote(rom, [(struct.pack("<4H", 0, TUTOR_MASK, TUTOR_MASK, TUTOR_MASK), 0),
                           (struct.pack("<3H", 0x60FF, 0x60FF, 0x60FF), 8)], "tutor compatibility")
    rom.ledger.claim(mo, 2 * NUM_TUTORS, "tutor_moves")
    rom.ledger.claim(lo, 2 * NUM_SPECIES, "tutor_learnsets")
    out = {}
    for sp in range(1, NUM_SPECIES):
        m = rom.u16(lo + 2 * sp)
        out[sp] = [moves[i] for i in range(NUM_TUTORS) if m >> i & 1]
    return moves, out


def read_egg_moves(rom: Rom) -> dict[int, list[int]]:
    """species id -> egg move ids. The list is `species + 20000, move, move, ... , species + 20000, ... 0xFFFF`."""
    o = anchor_vote(rom, [(struct.pack("<3H", 1 + EGG_OFFSET, 113, 130), 0), (struct.pack("<3H", 4 + EGG_OFFSET, 187, 246), 18),
                          (struct.pack("<3H", 7 + EGG_OFFSET, 243, 114), 36)], "egg moves")
    if firered.species_count(rom) > NUM_SPECIES and o not in rom.referenced():
        # an expanded hack leaves the retail list behind and builds a longer one: follow the code to it
        live = literals.lookup(rom, "vote:egg moves")
        if live is not None and live in rom.referenced() and rom.u16(live) > EGG_OFFSET:
            o = live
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


def _wide_evolutions(rom: Rom) -> int | None:
    """The start of a table with 16 slots per species (CFRU hacks such as Unbound), found by two members of a starter line
    sitting exactly one such row apart. None for the retail 5 slot table."""
    row = EVO_STRUCT * EVOS_PER_MON_WIDE
    for sp, first, second in ((1, (4, 16, 2), (4, 32, 3)), (4, (4, 16, 5), (4, 36, 6))):
        a, b = struct.pack("<3H", *first), struct.pack("<3H", *second)
        found = [i - sp * row for i in _find_all(rom, a) if i >= sp * row and rom.raw(i + row, len(b)) == b]
        found = [o for o in found if o in rom.referenced()]
        if found:
            return found[0]
    return None


def read_evolutions(rom: Rom, count: int | None = None) -> dict[int, list[dict]]:
    count = firered.species_count(rom) if count is None else count
    slots, o = EVOS_PER_MON_WIDE, _wide_evolutions(rom)
    if o is None:
        slots, per = EVOS_PER_MON, EVO_STRUCT * EVOS_PER_MON
        o = anchor_vote(rom, [(struct.pack("<4H", 4, 16, 2, 0), per), (struct.pack("<4H", 4, 32, 3, 0), 2 * per),
                              (struct.pack("<4H", 4, 16, 5, 0), 4 * per), (struct.pack("<4H", 4, 36, 6, 0), 5 * per)],
                        "evolution table")
    count = min(count, (rom.size - o) // (EVO_STRUCT * slots))
    rom.ledger.claim(o, EVO_STRUCT * slots * count, "evolution_table")
    out = {}
    for sp in range(1, count):
        lst = []
        for k in range(slots):
            q = o + (sp * slots + k) * EVO_STRUCT
            method, param, target = rom.u16(q), rom.u16(q + 2), rom.u16(q + 4)
            if method == 0:
                continue
            lst.append({"method": method, "param": param, "species": target})
            if method > 6 and rom.u16(q + 6) and slots == EVOS_PER_MON_WIDE:
                lst[-1]["extra"] = rom.u16(q + 6)
        out[sp] = lst
    if slots == EVOS_PER_MON_WIDE and any({30, 31} <= {e["method"] for e in lst} for lst in out.values()):
        # CFRU without its three critical hits method (Radical Red): what follows it sits one lower. Toxel's two natures show it.
        for lst in out.values():
            for e in lst:
                e["method"] += 30 <= e["method"] < 200
    return out


def _ptr_table_by_text_sig(rom: Rom, firsts: list[tuple[str, int]], what: str) -> int:
    """A table of pointers to strings: `firsts` are (beginning of a string, its index). Every pointer to such a string
    votes for the table start, so one edited string does not hide the table."""
    votes: dict[int, int] = {}
    for beg, idx in firsts:
        enc = text.encode(beg, terminate=False)
        start = 0
        while True:
            i = rom.find(enc, start)
            if i < 0:
                break
            ptr = struct.pack("<I", 0x08000000 + i)
            j = rom.find(ptr)
            while j >= 0:
                if j - 4 * idx >= 0:
                    votes[j - 4 * idx] = votes.get(j - 4 * idx, 0) + 1
                j = rom.find(ptr, j + 1)
            start = i + 1
    if not votes:
        raise RomError(f"could not anchor {what}")
    return max(rom.live(list(votes)), key=votes.get)


def _ptr_table_by_text(rom: Rom, firsts: list[tuple[str, int]], what: str) -> int:
    return literals.track(rom, "text:" + what, lambda: _ptr_table_by_text_sig(rom, firsts, what))


def read_move_descriptions(rom: Rom, count: int = NUM_MOVES) -> dict[int, str]:
    """move id -> description text in expansion source form (`\\n` line breaks). Moves 1..354 (index 0 is move 1)."""
    j = _ptr_table_by_text(rom, [("A physical attack", 0), ("The foe is attacked", 1), ("The foe is slapped", 2),
                                 ("The foe is hit with", 3)], "move descriptions")
    rom.ledger.claim(j, 4 * (NUM_MOVES - 1), "move_descriptions")
    out = {k + 1: _text_at(rom, rom.ptr_at(j + 4 * k), "move_description_text") for k in range(NUM_MOVES - 1)}
    for k in range(NUM_MOVES - 1, count - 1):         # the hack's own: only what reads as a text
        p = rom.ptr_at(j + 4 * k) if j + 4 * k + 4 <= rom.size else None
        e = rom.data.find(b"\xff", p) if p is not None else -1
        if p is not None and 0 < e - p < 200:
            out[k + 1] = _text_at(rom, p, "move_description_text")
    return out


def _text_at(rom: Rom, p: int | None, kind: str) -> str:
    if p is None:
        return ""
    e = rom.data.find(b"\xff", p)
    rom.ledger.claim(p, e - p + 1, kind)
    return text.to_source(rom.data[p:e + 1])[0]


def read_item_descriptions(rom: Rom) -> dict[int, str]:
    """Item descriptions by id. A pointer that does not lead to text (J&J QoL points Rare Candy's at 300+ bytes of sample data) is left out,
    so the expansion keeps its own description."""
    out = {}
    for it in firered.read_items(rom, firered.item_count(rom)):
        p = it["description_offset"]
        if p is not None:
            e = rom.data.find(b"\xff", p)
            if e < 0 or e - p > 300:
                continue
        out[it["id"]] = _text_at(rom, p, "item_description_text")
    return out


def read_species_to_dex(rom: Rom) -> list[int]:
    """National dex number per species id (index 0 is species 1 in the ROM; returned with a leading 0 for species 0)."""
    sig = struct.pack("<20H", *range(1, 21))
    def find():
        found = [i for i in _find_all(rom, sig) if i + 2 * NUM_SPECIES <= rom.size
                 and rom.u16(i + 2 * 250) == 251 and rom.u16(i + 2 * 276) == 252]
        if not found:
            raise RomError("could not anchor species to national dex table")
        return rom.live(found)[0]
    i = literals.track(rom, "species_to_dex", find)
    rom.ledger.claim(i, 2 * (NUM_SPECIES - 1), "species_to_dex")
    return [0] + [rom.u16(i + 2 * k) for k in range(NUM_SPECIES - 1)]


def read_dex_entries(rom: Rom) -> dict[int, dict]:
    """national dex number -> {category, height, weight, description (page 1)}."""
    cat = text.encode("SEED", terminate=False) + b"\xff"
    start = 0
    to_dex = read_species_to_dex(rom)
    top = max(to_dex)
    bases: list[int] = []
    while len(bases) < 16:
        i = rom.find(cat, start)
        if i < 0:
            break
        # Bulbasaur, Ivysaur, Venusaur are entries 1 to 3 ("SEED", height and weight); one edited entry is tolerated
        for idx, (h, w) in ((1, (7, 69)), (2, (10, 130)), (3, (20, 1000))):
            if rom.u16(i + 12) == h and rom.u16(i + 14) == w and rom.ptr_at(i + 16) is not None:
                if i - idx * DEX_STRUCT >= 0 and i - idx * DEX_STRUCT not in bases:
                    bases.append(i - idx * DEX_STRUCT)
                break
        start = i + 1
    def pick():
        if not bases:
            raise RomError("could not anchor dex entries")
        return rom.live(bases)[0]
    base = literals.track(rom, "dex_entries", pick)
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


# ---- trainer classes -------------------------------------------------------------------------------------------------
CLASS_NAME_LEN = 13
CLASS_YOUNGSTER = 57
MONEY_SIG = bytes([84, 25, 0, 0, 87, 25, 0, 0, 97, 25, 0, 0, 81, 4, 0, 0])


def read_trainer_classes(rom: Rom, vanilla: bytes | None = None) -> dict[int, dict]:
    """class id -> {name, money}. Names are 13 bytes each, the money table is {class, money, 2 pad} until class 0xFF. The first 57 are left from Ruby and
    Sapphire and nobody in FireRed has them; hacks give them new names, so they are read too where they differ from the original's (`vanilla`)."""
    # entry 0 is "{PKMN} TRAINER" (0x53 0x54 is the PKMN control code), and entry 1 repeats it
    t = bytes([0x53, 0x54, 0]) + text.encode("TRAINER")
    base = _find_one(rom, t, "trainer class names")
    def ok(b):
        return b is not None and b + (CLASS_YOUNGSTER + 1) * CLASS_NAME_LEN <= rom.size and \
            text.decode(rom.raw(b + CLASS_YOUNGSTER * CLASS_NAME_LEN, 9)).lower() == "youngster"
    named = [b for b in _find_all(rom, t) if ok(b)]
    if named:
        base = rom.live(named)[0]
    if not ok(base):
        base = literals.lookup(rom, "find:trainer class names")      # a hack that edited or moved the names
        if not ok(base):
            raise RomError("trainer class names failed validation")
    mo = _find_one(rom, MONEY_SIG, "trainer class money")
    money = {}
    q = mo
    while rom.u8(q) != 0xFF and q - mo < 4 * 200:
        money[rom.u8(q)] = rom.u8(q + 1)
        q += 4
    rom.ledger.claim(mo, q - mo + 4, "trainer_money")
    rom.ledger.claim(base, CLASS_NAME_LEN * 107, "trainer_class_names")
    def name(c):  # 0x53 0x54 is the {PKMN} control code
        raw = rom.raw(base + c * CLASS_NAME_LEN, CLASS_NAME_LEN)
        far = int.from_bytes(raw[:4], "little") - 0x08000000                # a name too long for its place: the place has the address of it
        if 0 <= far < rom.size:
            raw = rom.raw(far, min(64, rom.size - far))
        return "{PKMN}".join(text.decode(x + b"\xff") for x in raw.split(b"\xff")[0].split(b"\x53\x54"))
    ids = list(range(CLASS_YOUNGSTER, 107))
    if vanilla and (b0 := vanilla.find(t)) >= 0:
        at = lambda d, b, c: bytes(d[b + c * CLASS_NAME_LEN:b + (c + 1) * CLASS_NAME_LEN]).split(b"\xff")[0]
        ids = [c for c in range(2, CLASS_YOUNGSTER) if at(rom.data, base, c) != at(vanilla, b0, c)] + ids
    return {c: {"name": name(c), "money": money.get(c)} for c in ids}


# ---- map section (region map) names ------------------------------------------------------------------------------------
KANTO_MAPSEC_START = 88


def read_mapsec_names(rom: Rom) -> dict[int, str]:
    """map section id (88 = Pallet Town and up) -> name, from the pointer table sMapNames. Pallet Town's name is
    pointed at from several tables; the right one has Viridian City's name in the next slot."""
    pal, nxt = text.encode("PALLET TOWN"), text.encode("VIRIDIAN CITY")
    tables: list[int] = []
    i = rom.find(pal)
    while i >= 0:
        ptr = struct.pack("<I", 0x08000000 + i)
        k = rom.find(ptr)
        while k >= 0:
            q = rom.ptr_at(k + 4)
            if q is not None and rom.raw(q, len(nxt)) == nxt:
                tables.append(k)
            k = rom.find(ptr, k + 1)
        i = rom.find(pal, i + 1)
    def pick():
        if not tables:
            raise RomError("could not anchor map section names")
        return rom.live(tables)[0]
    j = literals.track(rom, "mapsec_names", pick)
    from .export_maps import T as _T
    count = max(int(k) for k in _T["mapsec"]) + 1 - KANTO_MAPSEC_START
    out = {}
    for n in range(count):
        p = rom.ptr_at(j + 4 * n)
        e = rom.data.find(b"\xff", p) if p is not None else -1
        if p is None or e < 0 or e - p > 30:
            break
        out[KANTO_MAPSEC_START + n] = text.to_source(rom.data[p:e + 1])[0]
    rom.ledger.claim(j, 4 * len(out), "mapsec_names")
    return out


# ---- abilities ------------------------------------------------------------------------------------------------------
NUM_ABILITIES = 78
ABILITY_NAME_LEN = 13


def ability_name_size(rom: Rom, base: int) -> int:
    """13 bytes a name, or 17 where the engine was built for longer ones (CFRU)."""
    fits = lambda n: sum(text.decode(rom.raw(base + i * n, n)).strip().lower().startswith(w) for i, w in ((1, "stench"), (2, "drizzle"), (3, "speed boost")))
    return 17 if fits(17) > fits(ABILITY_NAME_LEN) else ABILITY_NAME_LEN


def read_abilities(rom: Rom) -> dict[int, dict]:
    """ability id -> {name, description}; names are 13 bytes each, descriptions a pointer table."""
    base = firered.anchor_names(rom, ["stench", "drizzle", "speed boost"], ABILITY_NAME_LEN, "ability names")
    j = _ptr_table_by_text(rom, [("Helps repel wild", 1), ("Summons rain in battle", 2), ("Gradually boosts", 3)], "ability descriptions")
    rom.ledger.claim(base, ABILITY_NAME_LEN * NUM_ABILITIES, "ability_names")
    rom.ledger.claim(j, 4 * NUM_ABILITIES, "ability_descriptions")
    size = ability_name_size(rom, base)
    return {i: {"name": text.decode(rom.raw(base + i * size, size)),
                "description": _text_at(rom, rom.ptr_at(j + 4 * i), "ability_description_text")} for i in range(NUM_ABILITIES)}
