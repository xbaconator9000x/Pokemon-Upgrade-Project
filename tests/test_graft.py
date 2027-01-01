"""The play rules for games that were compiled from pokeemerald-expansion (upc/graft.py). No ROM is needed here"""
import random
import re
import struct
from pathlib import Path
from types import SimpleNamespace

import pytest

from upc import graft
from upc.lineup import ROM, Lineup

DATA = Path(graft.__file__).parent / "data"


def test_version_is_read_from_the_header():
    rom = bytearray(0x1000)
    assert graft.version(bytes(rom)) is None
    rom[0x1FC:0x205] = b"RHHEXP" + bytes((1, 14, 4))
    assert graft.version(bytes(rom)) == (1, 14, 4)


@pytest.mark.parametrize("fmt", ["<2H", "<2I"])
def test_the_rules_go_where_no_block_of_the_save_is(fmt):
    def table(second, full, parts):
        rows = [(0, second)] + [(i * full, full) for i in range(3)] + [(3 * full, parts)] + [(i * full, full) for i in range(9)]
        return b"\x11" * 64 + b"".join(struct.pack(fmt, *r) for r in rows) + b"\x22" * 64
    assert graft.save_place(table(3884, 3968, 3664)) == (0, 3968 - graft.KEPT)
    assert graft.save_place(table(2508, 4084, 2504)) == (0, 4084 - graft.KEPT)
    assert graft.save_place(table(3960, 3968, 3000)) == (4, 3968 - graft.KEPT)       # the second block's last sector
    assert graft.save_place(table(3960, 3968, 3964)) is None
    assert graft.save_place(b"\x00" * 4096) is None


def test_the_settings_are_as_long_as_the_place_they_get():
    text = (DATA / "play_rules/challenge_settings.h.txt").read_text()
    bits = 0
    for w in map(int, re.findall(r"u32 \w+:(\d+);", text)):
        if bits // 32 != (bits + w - 1) // 32:
            bits = (bits + 31) // 32 * 32
        bits += w
    assert "nuzlockeEncounterFlags[32]" in text
    assert graft.KEPT == 4 + (bits + 31) // 32 * 4 + 64 + 4


def test_empty_space():
    assert graft.empty(b"\x01" * 0x10000 + b"\xff" * 0x10000, 0x8000) == ROM + 0x10200
    assert graft.empty(b"\x01" * 0x10000, 0x8000) == ROM + 0x10000         # the ROM can grow
    assert graft.empty(b"\x01" * 0x2000000, 0x8000) is None


def _patch(code: list[int], words: tuple = ()) -> graft.Patch:
    rom = struct.pack(f"<{len(code)}H", *code) + b"\0" * 256
    return graft.Patch(rom, SimpleNamespace(table={"f": (ROM, 2 * len(code), "FUNC")}, words=list(words), calls=[]))


def test_a_routine_is_only_hooked_if_its_start_can_move():
    assert _patch([0xB510, 0x2001, 0x2102, 0x2203, 0x2304, 0xBD10]).hook("f", ROM, False)
    assert not _patch([0xB510, 0x2001, 0x2102, 0x2203, 0x2304, 0xE7FA]).hook("f", ROM, False)      # jumps back to its second instruction
    assert not _patch([0xB510, 0x4487, 0x2102, 0x2203, 0x2304, 0xBD10]).hook("f", ROM, False)      # add pc, r0
    p = _patch([0xB510, 0x2001, 0x2102, 0xF000, 0xF800, 0xBD10])                                     # a call goes over whole
    assert p.hook("f", ROM, False) and f".word 0x{ROM + 10 | 1:08x}" in "\n".join(p.asm)
    assert not _patch([0xB510] * 8).hook("f", None, False)
    p = _patch([0xB510, 0x2001, 0x2102, 0x2203, 0x2304, 0xE7FA], (0, ROM | 1))                       # but if others only write down where it is, they get another address
    assert p.hook("f", ROM, False) and p.told == {"f": [4]}


def test_moved_code_keeps_what_it_loads_and_calls():
    p = _patch([0x4801, 0xF000, 0xF802, 0x4770, 0x1234, 0x0800, 0, 0])
    assert p.hook("f", ROM, False)
    asm = "\n".join(p.asm)
    assert ".word 0x08001234" in asm and "bl V_f_2" in asm and f"0x{ROM + 2 + 4 + 4 | 1:08x}" in asm


def test_every_hook_has_its_routine_and_every_row_exists():
    code = (DATA / "graft/graft.c").read_text()
    menu = (DATA / "play_rules/upc_play_rules_menu.c").read_text()
    for n in graft.HOOKS:
        assert re.search(rf"\bHook_{n}\(", code), n
    for n in graft.BEFORE:
        assert re.search(rf"\bPre_{n}\(", code), n
    for n in [*graft.COMMANDS.values(), *graft.SPECIALS.values()]:
        assert re.search(rf"\b{n}\(", code), n
    for rows in [*graft.HOOKS.values(), *graft.BEFORE.values(), graft.NEVER]:
        for tab, item in rows or ():
            assert re.search(rf"\b{tab}\b", menu) and re.search(rf"\b{item}\b", menu), item


def test_lineup_follows_code_that_moved_and_names_other_addresses():
    r = random.Random(1)
    bodies = [[r.randrange(0x1800, 0x3FFF) for _ in range(30)] for _ in range(12)]

    def build(order, data, gap):
        out, at = b"\xc0\x46" * 256, {}
        for i in order:
            out += b"\xc0\x46" * gap
            out += b"\0" * (-len(out) % 4)
            at[i] = len(out)
            out += struct.pack("<30H", *bodies[i]) + struct.pack("<I", data + 16 * i)
        return out + b"\0" * 64, at
    a, at_a = build(range(12), 0x02001000, 2)
    b, at_b = build([5, 3, 4, 0, 1, 2, 11, 10, 9, 8, 7, 6], 0x02003330, 6)
    x = Lineup(a, b, [(o, 64, f"f{i}") for i, o in at_a.items()], len(b)).run()
    assert {i: x.to[at_a[i]] for i in at_a} == at_b
    assert x.where(0x02001000 + 16 * 7) == 0x02003330 + 16 * 7


@pytest.mark.parametrize("name", ["ReadFlash", "CB2_NewGame"])
@pytest.mark.parametrize("at", [ROM + 0x100, ROM + 0x102])
def test_the_jump_reads_its_own_target(name, at):
    code = graft._entry(name, at, 0x09ABCDE1)
    i = next(i for i in range(0, 6, 2) if struct.unpack_from("<H", code, i)[0] & 0xFF00 == 0x4B00)
    lit = ((at + i + 4) & ~3) + 4 * code[i] - at
    assert struct.unpack_from("<I", code, lit)[0] == 0x09ABCDE1 and lit + 4 == len(code)
    assert struct.unpack_from("<H", code, i + 2)[0] == 0x4718          # bx r3
