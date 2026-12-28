"""upc.hardrom: the parts that need no ROM, and whole games where one is at hand (UPC_TEST_ROMS: a folder with .gba files)."""
import os
import struct
from collections import Counter
from pathlib import Path

import pytest

from upc import hardrom, text
from upc.hardrom import common, expansion, switch, write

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


def test_the_words_for_the_option():
    d = bytearray(b"\xff" * 0x400)
    for o, w in ((0x100, "BATTLE STYLE"), (0x120, "SHIFT"), (0x130, "SET")):
        d[o:o + len(text.encode(w))] = text.encode(w)
    struct.pack_into("<I", d, 0x40, BASE + 0x100)
    struct.pack_into("<2I", d, 0x60, BASE + 0x120, BASE + 0x130)
    assert switch.words(bytes(d)) == ([([0x40], text.encode("HARD MODE")), ([0x60], text.encode("OFF")), ([0x64], text.encode("ON"))], [])
    with pytest.raises(switch.NoSwitch):
        switch.words(b"\xff" * 0x400)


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
    lo, hi, _ = write.table_of(game, d)
    assert out[lo:hi] == d[lo:hi]                                        # the Normal trainers are untouched
    p = switch.plan(d, lo, hi, _)
    fine = {r.start + k for r in p["routines"] for k in range(14)} | {w + k for refs, _ in p["words"] for w in refs for k in range(4)} | {o + k for o, t in p["over"] for k in range(len(t))}
    at = out.find(write.MARK)
    assert all(d[i] in (0xFF, 0) and i >= at for i, (a, b) in enumerate(zip(d, out)) if a != b and i not in fine)
