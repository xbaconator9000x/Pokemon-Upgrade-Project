import struct

from upc import relink
from upc.export_tilesets import lz77_compress


def test_packed_pictures_are_not_searched_for_addresses():
    picture = bytes(range(64)) + struct.pack("<I", 0x08001000) * 16
    blob = lz77_compress(picture)
    at = 0x800000
    # one literal-only group per 9 bytes: find a word-aligned place where the address survives whole
    rom = (bytes(at) + blob + bytes(64)).ljust(at + 0x1000, b"\0")
    ln = relink.Linker.__new__(relink.Linker)
    ln.d, ln.base, ln.known, ln.reach, ln.stubs, ln.scripts, ln.known_scripts = rom, rom, {}, {}, {}, set(), set()
    ln.text_size = lambda o: 0
    ln.targets = lambda: [at, at + 0x400]
    ln.pointer_like = lambda v: v >> 24 == 8
    ln._u32 = lambda p: struct.unpack_from("<I", rom, p)[0]
    need = []
    got = ln.data(at, need)
    assert got["size"] == relink.lz_size(rom, at) and not got["syms"] and not need
