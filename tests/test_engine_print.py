"""What the app knows of a clean build instead of the build (upc/engine_print.py)."""
import random
import struct

from upc.engine_print import LIST, Print, squash
from upc.graft_names import Names
from upc.lineup import ROM, masked


def build(at: int, seed: int = 5):
    """Twenty routines one behind the other from `at` on, each calling the next and naming a thing in RAM: (ROM, symbols)"""
    r, rom, table = random.Random(seed), bytearray(0x4000), {}
    size = 96
    for i in range(20):
        o = at + i * size
        code = [0xB510] + [r.randrange(0x2000, 0x2800) for _ in range(40)]
        to = at + (i + 1) % 20 * size
        off = to - (o + 2 * 10 + 4)
        code[10], code[11] = 0xF000 | off >> 12 & 0x7FF, 0xF800 | off >> 1 & 0x7FF
        struct.pack_into(f"<{len(code)}H", rom, o, *code)
        struct.pack_into("<I", rom, o + 88, 0x02001000 + 4 * i)
        table[f"Routine{i}"] = (ROM + o, size, "FUNC")
        table[f"gThing{i}"] = (0x02001000 + 4 * i, 4, "OBJECT")
    return bytes(rom), table


def test_a_print_survives_the_file_and_cannot_be_turned_back():
    rom, table = build(0x400)
    p = Print.take(rom, table, ("Routine3",), {"version": "1.14.4"})
    q = Print.load(p.dump())
    assert list(q.mb) == list(p.mb) and q.ref == p.ref and q.second == p.second and q.table == p.table and q.more == {"version": "1.14.4"}
    assert max(LIST) < 4096 and LIST[0] == 0 and 0 not in LIST[1:]                      # each stands for about 16 instructions
    assert list(squash(masked(rom[0x400:0x440]))) != list(masked(rom[0x400:0x440]))


def test_a_game_is_lined_up_with_a_print_as_with_the_build():
    rom, table = build(0x400)
    game, real = build(0x1A00)
    full, short = Names(rom, game, table), Names(Print.load(Print.take(rom, table).dump()), game, table)
    for n in table:
        assert full.at(n) == short.at(n) == real[n][0], n
