"""upc.hardrom: the parts that need no ROM, and whole games where one is at hand (UPC_TEST_ROMS: a folder with .gba files)."""
import os
import struct
from collections import Counter
from pathlib import Path

import pytest

from upc import hardrom, text
from upc.hardrom import common, expansion, menu, switch, write

ROMS = sorted(Path(os.environ["UPC_TEST_ROMS"]).glob("*.gba")) if os.environ.get("UPC_TEST_ROMS") else []


def test_old_and_cut_names_find_their_constants():
    ref = common.Reference()
    for name, const in (("DOUBLESLAP", "MOVE_DOUBLE_SLAP"), ("FAINT ATTACK", "MOVE_FEINT_ATTACK"), ("SELFDESTRUCT", "MOVE_SELF_DESTRUCT"), ("Hi Jump Kick", "MOVE_HIGH_JUMP_KICK")):
        assert ref.const("moves", name) == [const]
    assert ref.const("items", "X SPECIAL") == ["ITEM_X_SP_ATK"]
    assert ref.const("species", "NIDORAN♀") == ["SPECIES_NIDORAN_F"]


def test_forms_of_one_name_are_told_apart_by_type_and_stats():
    ref = common.Reference()
    got = common.name_species(ref, {26: ("Raichu", [60, 85, 50, 110, 95, 85], ("ELECTRIC", "PSYCHIC")), 27: ("Raichu", [60, 90, 55, 110, 90, 80], ("ELECTRIC",)), 900: ("Bogsnapper", [1] * 6, ("WATER",))})
    assert got == {26: "SPECIES_RAICHU_ALOLA", 27: "SPECIES_RAICHU", 900: "SPECIES_OWN_900"}


@pytest.mark.parametrize("far", [False, True])
def test_the_width_of_a_table_comes_from_known_names(far):
    names = [f"Thing{chr(65 + i % 26)}{chr(65 + i // 26)}" for i in range(60)]
    for i, n in ((1, "Pound"), (2, "Karate Chop"), (7, "Fire Punch"), (10, "Scratch"), (57, "Surf")):
        names[i] = n
    d, words = bytearray(0x4000), bytearray()
    for i, n in enumerate(names):
        e = text.encode(n)
        if far:
            struct.pack_into("<I", d, 0x100 + 48 * i + 4, 0x08000000 + 0x2000 + len(words))
            words += e
        else:
            d[0x100 + 48 * i + 4:0x100 + 48 * i + 4 + len(e)] = e
    d[0x2000:0x2000 + len(words)] = words
    assert expansion.table_of_names(bytes(d), 0x100, ["Pound", "Karate Chop", "Fire Punch", "Scratch", "Surf"], 80, 80) == (48, 4, far)


def test_room_for_the_teams():
    used = bytes(range(1, 251)) * 800                                          # 200000 bytes
    assert write._space(used + b"\xff" * 5000, 2000) == ((200000 + 0x1FF) & ~0xFF, 205000)        # the empty end
    at, length = write._space(used, 2000)                                     # none: behind the end
    assert at >= len(used) and at + 2000 <= length
    inside = used[:100000] + b"\xff" * 0x30000 + used
    at, length = write._space(inside, 2000)
    assert 100000 < at < 100000 + 0x30000 and length == len(inside)
    with pytest.raises(common.NotRead):
        write._space(b"\1" * 0x2000000, 2000)


def test_what_is_no_game_is_refused():
    with pytest.raises(hardrom.NotRead):
        hardrom.read(b"PK\3\4" + bytes(0x200000))
    with pytest.raises(hardrom.NotRead, match="already has a Hard mode"):
        hardrom.read(bytes(0xB2) + b"\x96" + bytes(0x100000) + write.MARK)


@pytest.mark.parametrize("rom", ROMS, ids=lambda p: p.stem)
def test_a_whole_game(rom, monkeypatch):
    d = rom.read_bytes()
    try:
        game = hardrom.read(d)
        out, rep = hardrom.make(d, option=False)
    except hardrom.NotRead as e:
        pytest.skip(str(e))
    assert rep["lint"] == []
    # read back, the game has the teams that were meant
    monkeypatch.setattr(write, "MARK", b"\0no such mark anywhere\0")
    new = hardrom.read(out)
    want = Counter((r["n"], tuple((m[0], m[1], m[2]) for m in r["H"])) for r in rep["table"]["trainers"])
    got = Counter((f.name, tuple((new.names[m.species], m.level, new.names.get(m.item, "")) for m in f.mons)) for f in new.fights)
    assert want == got
    # and nothing changed but the trainers' entries and one empty stretch
    spots = {f.at + k for f in game.fights for k in range(-40, 60)}
    at = out.find(b"UPC HARD MODE 1\0")
    changed = [i for i, (a, b) in enumerate(zip(d, out)) if a != b]
    block = [i for i in changed if i not in spots]
    assert all(i >= at for i in block)
    assert all(d[i] in (0xFF, 0) for i in block)


BASE = 0x08000000


def code(*halves):
    return struct.pack(f"<{len(halves)}H", *halves)


def patched():
    """A routine that loads the table's address, with a detour in its middle that comes back to a fixed place, and a call."""
    d = bytearray(0x4000)
    # 0x100: push {r4, lr}; ldr r3, =detour; bx r3; nop | 0x10c: detour's word | 0x110: ldr r0, =table; ldr r1, [r0, #36]; bl 0x200; pop {r4, pc}
    d[0x100:0x108] = code(0xB510, 0x4B02, 0x4718, 0x46C0)
    struct.pack_into("<I", d, 0x10C, BASE + 0x1801)
    d[0x110:0x11A] = code(0x4802, 0x6A41, 0xF000, 0xF874, 0xBD10)
    struct.pack_into("<I", d, 0x11C, BASE + 0x1000)
    d[0x200:0x202] = code(0x4770)
    # the detour: movs r2, #1; ldr r7, =0x110; bx r7
    d[0x1800:0x1806] = code(0x2201, 0x4F01, 0x4738)
    struct.pack_into("<I", d, 0x1808, BASE + 0x111)
    return bytes(d)


def test_a_routine_takes_its_detour_along():
    d = patched()
    r = switch.Routine(d, 0x100)
    assert [p.start for p in r.parts] == [0x100, 0x1800] and r.end == 0x120
    at = 0x3000
    got = switch._copy(d, r, at, lambda v: v + 0x500 if v == BASE + 0x1000 else v)
    word = lambda o: struct.unpack_from("<I", got, o)[0]                 # noqa: E731
    assert word(0x0C) == BASE + at + 0x20 + 1                            # out to the detour's copy
    assert word(0x20 + 8) == BASE + at + 0x11                            # and back into this copy, not the original
    assert word(0x1C) == BASE + 0x1500                                   # the other table
    assert struct.pack("<I", BASE + 0x201) in got                        # the call still goes where it went


def words_at(d, *places):
    for o, w in places:
        d[o:o + len(text.encode(w))] = text.encode(w)


def test_the_line_for_the_battle_style():
    d = bytearray(b"\xff" * 0x400)
    words_at(d, (0x100, "BATTLE STYLE"), (0x120, "SHIFT"), (0x130, "SET"))
    struct.pack_into("<I", d, 0x40, BASE + 0x100)
    struct.pack_into("<2I", d, 0x60, BASE + 0x120, BASE + 0x130)
    assert switch.button_line(bytes(d)) is None
    assert switch.style_line(bytes(d)) == {"line": "style", "over": [], "words": [([0x40], text.encode("HARD MODE")), ([0x60], text.encode("OFF")), ([0x64], text.encode("ON"))]}
    with pytest.raises(switch.NoSwitch):
        switch.style_line(b"\xff" * 0x400)


def test_the_live_code_for_the_buttons_is_found_not_the_leftover():
    """The expansion's: right past 1 goes to 0, left at 0 goes to 2, stored 18 bytes in (buttons) or 10 bytes in (text speed)."""
    def lines(place):
        right = code(0x2E01, 0xD90D, 0x2F00, 0xD103, 0x2000, place | 0x07 | 1 << 3, 0x4770, 0x46C0, 0x2102, 0x2302, 0x4770)
        left = code(0x3327, 0x4343, 0x2002, 0x18E3, place | 3 << 3, 0x4770)
        return right + left
    d = bytes(0x200) + lines(0x8240) + lines(0x8140) + bytes(0x200)
    assert sorted(switch._in_one(d)) == [(0x200, b"\0"), (0x210, b"\1"), (0x212, b"\1"), (0x21A, b"\1")]
    assert switch._in_one(d + lines(0x8240)) is None                      # not sure which: hands off


@pytest.mark.parametrize("rom", ROMS, ids=lambda p: p.stem)
def test_a_whole_game_with_the_option(rom):
    d = rom.read_bytes()
    try:
        game = hardrom.read(d)
        out, rep = hardrom.make(d)
    except hardrom.NotRead as e:
        pytest.skip(str(e))
    if not rep["option"]:
        assert rep["no_option"]
        return
    if rep["line"] == "difficulty":                                       # the game's own Hard setting: only empty places are filled
        lay = game.layout
        normal = range(lay["zero"], lay["zero"] + lay["few"] * lay["step"])
        assert out[normal.start:normal.stop] == d[normal.start:normal.stop]
        assert all(a in (0, 0xFF) for a, b in zip(d, out) if a != b)
        assert sum(f.at + lay["few"] * lay["step"] < len(out) and out[f.at + lay["few"] * lay["step"] + 3] in (8, 9) for f in game.fights) == len(game.fights)
        return
    lo, hi, team = write.table_of(game, d)
    assert out[lo:hi] == d[lo:hi]                                        # the Normal trainers are untouched
    p = switch.plan(d, lo, hi, team, game.heads)
    fine = {r.start + k for r in p["routines"] for k in range(14)} | {w + k for refs, _ in p["words"] for w in refs for k in range(4)} | {o + k for o, t in p["over"] for k in range(len(t))}
    fine |= {p["first"] + 8 + k for k in range(4)} if p["first"] else set()
    fine |= {p["own"]["top"] + k for k in range(10)} if p["line"] == "own" else {w + k for w in p["own"]["places"] for k in range(4)} if p["line"] == "page" else set()
    assert rep["line"] == p["line"] and rep["asks"] == bool(p["first"])
    at = out.find(write.MARK)
    assert all(d[i] in (0xFF, 0) and i >= at for i, (a, b) in enumerate(zip(d, out)) if a != b and i not in fine)
    # every jump goes to the Normal copy with the option off and to the Hard one with it on
    unicorn = pytest.importorskip("unicorn")
    from unicorn.arm_const import UC_ARM_REG_CPSR, UC_ARM_REG_PC, UC_ARM_REG_SP
    mu = unicorn.Uc(unicorn.UC_ARCH_ARM, unicorn.UC_MODE_ARM)
    mu.mem_map(BASE, 0x2000000)
    mu.mem_map(0x02000000, 0x40000)
    mu.mem_map(0x03000000, 0x8000)
    mu.mem_write(BASE, out)
    mu.mem_write(p["block"], struct.pack("<I", 0x02001000))
    saves = ((0x13, 0), (0x13, 1)) if p["line"] == "button" else ((p["bit"][0], 0x7F), (p["bit"][0], 0x80)) if p["line"] in ("own", "page") else ((0x15, 0), (0x15, 2))
    for r in p["routines"]:
        went = []
        for place, value in saves:
            mu.mem_write(0x02001000, bytes(0x20))
            mu.mem_write(0x02001000 + place, bytes([value]))
            mu.reg_write(UC_ARM_REG_CPSR, 0x3F)
            mu.reg_write(UC_ARM_REG_SP, 0x03007F00)
            mu.emu_start(BASE + r.start | 1, 0, count=(4 if r.start % 4 else 3) + 7)
            went.append(mu.reg_read(UC_ARM_REG_PC) - BASE)
        assert at <= went[0] < went[1] < at + 0x200000                    # the Normal copy is written first


def test_the_code_for_the_line_has_every_address():
    for kind, last in (("firered", 14), ("emerald", 11), ("page", 9)):
        c = menu._CODE[kind]
        assert {n for n, _ in c["words"].values()} - {0} == set(range(1, last))
        if kind == "page":
            assert c["starts"]["my_page"] % 4 == 0
            continue
        assert {"my_print", "my_setreg", "my_keys"} <= set(c["starts"])


@pytest.mark.parametrize("rom", ROMS, ids=lambda p: p.stem)
def test_the_copied_options_screen_is_whole(rom):
    """Every call and pointer among the screen's routines stays among the copies; none of it leads back into the old ones."""
    d = rom.read_bytes()
    try:
        p = menu.line(d)
    except switch.NoSwitch as e:
        pytest.skip(str(e))
    out, at = bytearray(d), 0x1000000 if len(d) <= 0x1000000 else len(d)
    b = menu.install(out, d, p, at, switch.save_block(d))
    assert len(b) <= menu.size_of(p)
    words = [struct.unpack_from("<I", b, k)[0] for k in range(0, len(b) & ~3, 4)]
    old = {BASE + s + 1 for s in p["all"]}
    assert not old & set(words)
    assert [i for i, (x, y) in enumerate(zip(d, out)) if x != y and not p["top"] <= i < p["top"] + 10] == []


@pytest.mark.parametrize("rom", ROMS, ids=lambda p: p.stem)
def test_the_way_to_the_options(rom):
    """Every game has it, whatever its options screen looks like: only pointers to the screen change, and they go to the page."""
    d = rom.read_bytes()
    p = menu.page(d)
    out, at = bytearray(d), 0x1000000 if len(d) <= 0x1000000 else 0x1F00000
    b = menu.install(out, d, p, at, 0x0300500C)
    assert len(b) <= menu.size_of(p) and p["places"]
    for w in p["places"]:
        assert struct.unpack_from("<I", d, w)[0] == p["options"] and struct.unpack_from("<I", out, w)[0] == BASE + at + menu._CODE["page"]["starts"]["my_page"] + 1
    assert {i & ~3 for i, (x, y) in enumerate(zip(d, out)) if x != y} <= set(p["places"])


def test_room_in_a_full_game():
    d = b"\1" * 0x1000 + b"\xff" * 0x3000 + b"\1" * 0x1000 + b"\xff" * 0x5000 + b"\1"
    g = write._Gaps(d)
    got = [g.take(1000) for _ in range(30)]
    assert all(d[o - 1:o + 1001] == b"\xff" * 1002 for o in got) and len({o // 0x4000 for o in got}) > 1
    with pytest.raises(common.NotRead):
        g.take(0x5000)


def test_tables_are_found_by_what_they_look_like():
    from upc.hardrom import shape
    # 24 bytes an entry, stats first: Tangela is 5th and Larvitar 38th here
    d = bytearray(0x101000)
    base = 0x100100
    for i, b in ((5, (65, 55, 115, 60, 100, 40)), (38, (50, 64, 50, 41, 45, 50)), (13, (60, 40, 80, 40, 60, 45))):
        d[base + 24 * i:base + 24 * i + 6] = bytes(b)
    assert shape._vote(bytes(d), {5: bytes((65, 55, 115, 60, 100, 40)), 38: bytes((50, 64, 50, 41, 45, 50)), 13: bytes((60, 40, 80, 40, 60, 45))}, range(20, 49, 2), 0x100000, len(d)) == (3, 24, base)


def test_a_party_with_a_layout_of_its_own():
    from upc.hardrom import shape
    mons = {0: 12, 1: 20, 2: 16, 3: 24}
    d, entries = bytearray(0x400), []
    names, items = {k: "x" for k in range(1, 401)}, {k: "x" for k in range(1, 400)}
    for n in range(240):
        flags = n % 4
        at = len(d)
        b = bytearray(mons[flags])
        struct.pack_into("<IHHH", b, 0, 0xFFFFFFFE if n % 9 == 0 else 0, 100 + n % 150, 5 + n % 90, 1 + n * 7 % 400)
        o = 10
        if flags & 2:
            struct.pack_into("<H", b, o, 1 + n % 300)
            o += 2
        if flags & 1:
            struct.pack_into("<4H", b, o, 33, 40 + n % 300, 0, 0)
        d += b
        entries.append((flags, 1, at))
    ways = shape._party(bytes(d), entries, names, names, items)
    assert ways == {f: {"size": mons[f], "iv": 4, "level": 6, "species": 8, "item": 10 if f & 2 else None, "moves": (12 if f & 2 else 10) if f & 1 else None} for f in range(4)}
