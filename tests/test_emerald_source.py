"""Games compiled from pokeemerald's source, brought back into the original's layout (upc/emerald_source.py)."""
import bisect
import struct
from pathlib import Path

import pytest

from upc import emerald_source as src
from upc import envsetup as es
from upc import graft, text

ROM = 0x08000000


def clean_rom() -> bytes:
    f = es.cache_dir() / "pokeemerald" / "pokeemerald.gba"
    if not f.is_file():
        pytest.skip("needs the clean Emerald in the cache")
    return f.read_bytes()


def linked_again(clean: src.Clean, at: int, more: bytes) -> bytes:
    """What a linker makes of the original with something new at `at`: everything behind it moves, and every address with it"""
    rom = bytearray(clean.rom)
    for s in clean.slots:
        v = struct.unpack_from("<I", rom, s)[0]
        if at <= v - ROM < len(rom):
            struct.pack_into("<I", rom, s, v + len(more))
    return bytes(rom[:at] + more + rom[at:])[:len(rom)]


def test_the_longest_run_that_rises():
    assert src.rising([(1, 10), (2, 50), (3, 20), (4, 30), (5, 5), (6, 40)]) == [(1, 10), (3, 20), (4, 30), (6, 40)]
    assert src.rising([]) == []


def test_the_shipped_layout_is_whole():
    c = src.Clean.shipped(b"\0" * src.END)
    assert len(c.functions) > 15000 and len(c.starts) > 70000 and len(c.slots) > 130000
    for xs in (c.starts, c.slots, [f[0] for f in c.functions]):
        assert xs == sorted(xs) and xs[-1] < src.END
    assert c.scripts[0] < c.scripts[1] and c.around(c.starts[5] + 1)[0] <= c.starts[5] + 1


def test_a_game_with_something_new_in_it_comes_back_as_the_original():
    clean = src.Clean.shipped(clean_rom())
    at = clean.starts[bisect.bisect_left(clean.starts, 0x3185C8)]                    # before the names of the species
    out, told = src.settle(linked_again(clean, at, b"\x5a" * 0x140), clean)
    assert sum(out[i:i + 4] != clean.rom[i:i + 4] for i in range(0, len(clean.rom), 4)) < 100
    assert told["things"] > 40000


def test_what_the_author_changed_is_kept():
    clean = src.Clean.shipped(clean_rom())
    edited = bytearray(clean.rom)
    edited[0x31977C + 13:0x31977C + 18] = text.encode("BONK")                        # the second name in gMoveNames
    game = linked_again(src.Clean(bytes(edited), [f[:2] for f in clean.functions], clean.starts, clean.slots, clean.scripts), 0x310030, b"\x01" * 0x80)
    out, _ = src.settle(game, clean)
    assert out[0x31977C + 13:0x31977C + 18] == text.encode("BONK")


def test_another_game_is_refused():
    clean = src.Clean.shipped(clean_rom())
    with pytest.raises(src.NotFromSource):
        src.settle(bytes(0x100) + bytes(range(256)) * 0x1000, clean)


def test_expansion_111_without_a_header_is_told_by_its_names():
    rom = bytearray(0x4000)
    rom[0xAC:0xB0] = b"BPEE"
    for at, size, names in ((0x1000, 260, graft.NAMED[0][1]), (0x2000, 80, graft.ITEM_NAMES)):
        for i, n in enumerate(names):
            d = text.encode(n)
            rom[at + i * size:at + i * size + len(d)] = d
    assert graft.version(bytes(rom)) is None
    d = text.encode("Poison Puppeteer")
    rom[0x3000:0x3000 + len(d)] = d
    assert graft.version(bytes(rom)) == (1, 11, 4)


def test_map_files_are_written_whole(tmp_path: Path):
    f = tmp_path / "tools/mapjson/mapjson.cpp"
    f.parent.mkdir(parents=True)
    f.write_text("void write_text_file(string filepath, string text) {\n    ofstream out_file(filepath, std::ofstream::binary);\n\n    out_file << text;\n\n    out_file.close();\n}\n")
    es.steady_build(tmp_path)
    once = f.read_text()
    assert "std::rename(part.c_str(), filepath.c_str())" in once and "out_file(part," in once
    es.steady_build(tmp_path)
    assert f.read_text() == once
