"""The type and kind of a move as pictures (upc.move_panel): the hack's routine is found by its shape, the port's sources are changed once."""
import struct
from pathlib import Path

import pytest

from upc import move_panel as mp


def hack(windows=((7, 26, 57, 3, 5), (8, 21, 55, 8, 6), (9, 21, 57, 5, 5))):
    d = bytearray(0x900400)
    at, tiles = 0x900000, 0x900200
    code = [0x2303, 0x2202, 0x2008, None, 0xF000, 0xF801, 0x23C0, 0x0019, 0x4369, None, 0x18C9, 0x230F, 0x9301, 0x3309, 0x2226]
    pool = at + 0x40
    lits = iter((0x08107D69, 0x08000000 + tiles))
    for i, h in enumerate(code):
        if h is None:
            struct.pack_into("<I", d, pool, next(lits))
            h = 0x4C00 | (pool - ((at + 2 * i + 4) & ~3)) // 4
            pool += 4
        struct.pack_into("<H", d, at + 2 * i, h)
    d[tiles:tiles + 576] = b"\x13" * 576
    for n, x, y, w, p in windows:
        struct.pack_into("<BBBBBBH", d, mp.WINDOWS + 8 * n, 0, x, y, w, 2, p, 0x290)
    return bytes(d)


def test_found_by_shape():
    p = mp.find(hack())
    assert p == {"kinds": 0x900200, "windows": {7: (26, 57, 3), 8: (21, 55, 8), 9: (21, 57, 5)}}
    assert mp.find(bytes(0x900400)) is None
    assert mp.find(hack(windows=((7, 0, 0, 0, 0), (8, 21, 55, 8, 6), (9, 21, 57, 5, 5)))) is None


def test_a_tree_that_is_not_expected_says_so(tmp_path):
    assert mp.apply(hack(), tmp_path) is None
    (tmp_path / "src").mkdir()
    for n in ("battle_bg", "battle_controller_player", "battle_z_move"):
        (tmp_path / "src" / f"{n}.c").write_text("nothing")
    with pytest.raises(ValueError):
        mp.apply(hack(), tmp_path)


def test_on_the_engine(tmp_path):
    trees = sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/src/battle_z_move.c"))
    if not trees:
        pytest.skip("needs the engine")
    (tmp_path / "src").mkdir()
    (tmp_path / "graphics/battle_interface").mkdir(parents=True)
    for n in ("battle_bg", "battle_controller_player", "battle_z_move"):
        (tmp_path / "src" / f"{n}.c").write_text((trees[0].parent / f"{n}.c").read_text())
    assert "pictures" in mp.apply(hack(), tmp_path)
    assert (tmp_path / "graphics/battle_interface/upc_move_kinds.4bpp").read_bytes() == b"\x13" * 576
    con = (tmp_path / "src/battle_controller_player.c").read_text()
    assert con.count("UpcShowMoveSigns(") == 2 and "gText_MoveInterfaceType" not in con
    assert mp.apply(hack(), tmp_path) is None              # once
