"""Moving a game into another version's layout (LeafGreen and FireRed 1.1 into FireRed 1.0)."""
import struct
from pathlib import Path

import pytest

from upc import layout
from upc.rom import Rom, is_fr10

ROM = 0x08000000


def table(runs, words=(), calls=(), starts=(), end=0x300000):
    return {"runs": runs, "apart": [], "end": end, "words": layout.steps(list(words)), "calls": layout.steps(list(calls)), "starts": layout.steps(sorted(starts))}


def game():
    d = bytearray(b"\xff" * 0x1000000)
    d[:0x300000] = bytes(0x300000)
    d[0x201000:0x201010] = b"first thing, ok."
    d[0x201010:0x201020] = b"second thing, ok"
    struct.pack_into("<I", d, 0x400, ROM + 0x201010)                 # code that loads it
    d[0x1000:0x1004] = layout.call(0x1000, 0x3000)
    return d


# everything from 0x201010 on lies 0x40 further, and so does the code from 0x2000
RUNS = [[0, 0, 0x2000], [0x2000, 0x2040, 0x1FF010 - 0x40], [0x201010, 0x201050, 0x1000]]
T = table(RUNS, words=[0x400], calls=[0x1000], starts=[0x3000, 0x201000, 0x201010])


def test_what_the_original_has_moves_with_every_address():
    d = game()
    out, rep = layout.rebase(bytes(d), bytes(d), T)
    assert out[0x201050:0x201060] == b"second thing, ok"
    assert struct.unpack_from("<I", out, 0x400)[0] == ROM + 0x201050
    assert layout.call_target(out, 0x1000) == 0x3040
    assert rep["addresses"] == 1 and rep["calls"] == 1


def test_the_hacks_own_stays_and_its_addresses_follow():
    clean, d = bytes(game()), game()
    d[0x800000:0x800008] = struct.pack("<II", ROM + 0x201010, ROM + 0x800100)       # a table of its own: one into the original, one to itself
    out, rep = layout.rebase(bytes(d), clean, T)
    assert struct.unpack_from("<II", out, 0x800000) == (ROM + 0x201050, ROM + 0x800100)
    assert rep["own"] == 1


def test_a_linker_map_is_translated():
    text = "                0x08201010                gThing\n .text          0x0000000008003000      0x100 src/a.o\n082010100 no address\n"
    got = layout.map_text(text, T, 0x1000000)
    assert "0x08201050                gThing" in got and "0x0000000008003040" in got and "082010100 no" in got


def test_full_to_the_last_byte_says_so():
    d = bytes(0x2000000)
    with pytest.raises(ValueError):
        layout.rebase(d, d, {**T, "apart": [[0x201010, 16]]})


def test_the_tables_are_there_for_three_games_and_mark_the_result(tmp_path):
    for key in ("BPRE1", "BPGE0", "BPGE1"):
        t = layout.load(key)
        assert t["runs"][0][:2] == [0, 0] and len(t["words"]) > 60000
    d = bytearray(b"\0" * 0x1000000)
    d[0xAC:0xB0], d[0xBC] = b"BPGE", 1
    out, _ = layout.to_firered(bytes(d), bytes(d), "BPGE1")
    f = tmp_path / "x.gba"
    f.write_bytes(out)
    rom = Rom.load(f)
    assert rom.game_code == "BPGE" and is_fr10(rom) and layout.key_of(rom) is None
    assert Path(layout.DATA).stat().st_size < 400_000


def test_a_leafgreen_tree_is_built_as_leafgreen(tmp_path):
    from upc import build_plan, codediff
    assert build_plan.Game(tmp_path).rom == "pokefirered-release"
    (tmp_path / build_plan.LEAFGREEN).touch()
    g = build_plan.Game(tmp_path)
    assert g.rom == "pokeleafgreen-release" and "-DLEAFGREEN" in g.cpp and "-cBPGE" in g.header and g.maps == "firered"
    # what LeafGreen keeps behind the 16 MB is still a name of the list
    assert codediff.parse_symbols("                0x09019ecc                gLogo\n") == [(0x1019ECC, "gLogo")]
