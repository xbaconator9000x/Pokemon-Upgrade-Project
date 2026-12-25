"""Where a hack keeps things in its save, asked of the ROM; and a save in the longer sectors of the Complete FireRed Upgrade."""
import struct
from pathlib import Path

import pytest

from upc import savecv, saveshape, thumb

ROM = Path("/home/claude/rom")


def test_the_interpreter_runs_a_routine():
    # push {lr}; lsls r0,#16; lsrs r0,#16; ldr r1,[pc,#4]; adds r0,r0,r1; pop {r1}; bx r1; .word 0x02000100
    code = struct.pack("<8HI", 0xB500, 0x0400, 0x0C00, 0x4902, 0x1840, 0xBC02, 0x4708, 0, 0x02000100)
    assert thumb.Thumb(code).call(0x08000001, 0x12340005) == 0x02000105
    with pytest.raises(thumb.Gave):
        thumb.Thumb(struct.pack("<H", 0xE7FE) * 4).call(0x08000000)


def _shape(name):
    from tests.test_own_opening import _o
    from upc.rom import Rom
    o = _o(name)
    return saveshape.read(Rom(o.hack), {k: v[0] for k, v in o.symbols.items()}, [0x5000], [0x120])


@pytest.mark.skipif(not (ROM / "radicalred.gba").exists(), reason="needs the ROMs")
def test_what_the_roms_say():
    r = _shape("radicalred")
    assert r["sectors"][1] == [0x0202552C, 0xFF0] and len(r["boxes"]) == 25 and r["plain"] and r["bag_plain"]
    assert r["tucked"][0] == [0, 0xF24, 0x0203B174, 0xCC] and r["tucked"][3] == [30, 0, 0x0203C038, 0xFF0]
    assert r["bag"][0] == [0x0203BB20, 450] and r["coins"] == 0x0203B814 and r["vars"]["20480"] == 0x0203B374
    r = _shape("odyssey")
    assert [x[2] for x in r["tucked"]] == [0x0203C100, 0x0203C1CC, 0x0203C424] and r["plain"] and "boxes" not in r
    r = _shape("fr10")
    assert not r["tucked"] and r["sectors"] == savecv.FIRERED and not r["plain"] and "coins" not in r


def _save(rows, mem, tucked):
    raw = bytearray(b"\xff" * 0x20000)
    for sid, (a, n) in enumerate(rows):
        d = mem[a - savecv.RAM:a - savecv.RAM + n].ljust(0xFF4, b"\0")
        raw[sid * 4096:(sid + 1) * 4096] = d + struct.pack("<HHII", sid, savecv.checksum(d[:n]), savecv.SIG, 3)
    for sid, at, a, n in tucked:
        raw[sid * 4096 + at:sid * 4096 + at + n] = mem[a - savecv.RAM:a - savecv.RAM + n]
    return bytes(raw)


def test_memory_comes_back_from_long_sectors():
    rows = [[saveshape.SB2, 0xF24]] + [[saveshape.SB1 + 0xFF0 * k, n] for k, n in enumerate((0xFF0, 0xFF0, 0xFF0, 0xD98))] + \
           [[saveshape.PC + 0xFF0 * k, 0xFF0 if k < 8 else 0x450] for k in range(9)]
    tucked = [[0, 0xF24, 0x0203B174, 0xCC], [4, 0xD98, 0x0203B240, 0x258], [13, 0x450, 0x0203B498, 0xBA0], [30, 0, 0x0203C038, 0xFF0], [31, 0, 0x0203D028, 0xFF0]]
    mem = bytearray((i * 31 + (i >> 8)) & 0xFF for i in range(0x40000))
    got, own = savecv.memory(_save(rows, mem, tucked), {"sectors": rows, "tucked": tucked})
    assert own
    for a, n in rows + [[0x0203B174, 0xEC4 + 2 * 0xFF0]]:
        assert got[a - savecv.RAM:a - savecv.RAM + n] == mem[a - savecv.RAM:a - savecv.RAM + n]
    got, own = savecv.memory(_save(savecv.FIRERED, mem, []), {"sectors": rows, "tucked": tucked})      # from before the hack changed its save
    assert not own and got[0x2552C:0x2552C + 0xF80] == mem[0x2552C:0x2552C + 0xF80]


def test_a_packed_mon_unfolds():
    moves = 33 | 45 << 10 | 1000 << 20 | 7 << 30
    raw = struct.pack("<II", 5, 9) + b"\xbb" * 10 + bytes([2, 2]) + b"\xbc" * 7 + b"\x01" + struct.pack("<HHIBBB", 700, 13, 12345, 0b0100, 70, 12) \
        + moves.to_bytes(5, "little") + bytes([1, 2, 3, 4, 5, 6]) + struct.pack("<BBHI", 0, 88, 50 | 4 << 11, 0x3FFFFFFF | 1 << 31)
    assert len(raw) == 58
    x = savecv.unpack_mon(raw, {"33": 35, "45": 40, "1000": 10, "7": 15})
    assert len(x) == 80 and struct.unpack_from("<4H4B", x, 0x2C) == (33, 45, 1000, 7, 35, 48, 10, 15)
    out = savecv.convert_open_mon(x, {"species": {"700": 701}, "items": {}, "moves": {}}, True)
    from tests.test_savecv import decode
    d = decode(out)
    assert (d["species"], d["item"], d["exp"], d["ball"], d["ability"], d["level"]) == (701, 13, 12345, 10, 2, 50)
