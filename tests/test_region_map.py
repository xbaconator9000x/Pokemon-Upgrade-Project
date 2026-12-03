"""Region map layout exporter on a synthetic ROM and a synthetic tree (no real ROM needed)."""
import json
import struct

import pytest

from upc import export_region_map as rm
from upc.rom import ROM_BASE, Rom, RomError

NONE = rm.NONE_ID
KANTO = {(0, 4, 11): 88, (0, 4, 8): 89, (0, 4, 4): 90, (1, 7, 3): 91}
SEVII = {(0, 1, 2): 160, (0, 5, 6): 161, (0, 9, 9): 162}


def grid(squares):
    b = bytearray([NONE]) * rm.GRID_SIZE
    for (layer, x, y), v in squares.items():
        b[layer * rm.HEIGHT * rm.WIDTH + y * rm.WIDTH + x] = v
    return bytes(b)


def make_rom(grids, referenced=None):
    d = bytearray(0x4000)
    offs = [0x1000 + n * 0x400 for n in range(len(grids))]
    for o, g in zip(offs, grids):
        d[o:o + len(g)] = g
    for n, k in enumerate(range(len(grids)) if referenced is None else referenced):
        struct.pack_into("<I", d, 0x200 + 4 * n, ROM_BASE + offs[k])
    return Rom(bytes(d))


def c_grid(symbol, squares):
    g = grid(squares)
    layers = []
    for layer, label in enumerate(("LAYER_MAP", "LAYER_DUNGEON")):
        rows = []
        for y in range(rm.HEIGHT):
            start = layer * rm.HEIGHT * rm.WIDTH + y * rm.WIDTH
            rows.append("        {" + ", ".join(rm.section_name(v) for v in g[start:start + rm.WIDTH]) + "}, // row")
        layers.append(f"    [{label}] =\n    {{\n" + "\n".join(rows) + "\n    },")
    return f"static const u8 {symbol}[LAYER_COUNT][MAP_HEIGHT][MAP_WIDTH] = {{\n" + "\n".join(layers) + "\n};\n"


def make_tree(tmp_path):
    d = tmp_path / "src/data/region_map"
    d.mkdir(parents=True)
    (d / "layout_kanto.h").write_text(c_grid("sKanto", KANTO))
    (d / "layout_sevii.h").write_text(c_grid("sSevii", SEVII))
    ids = sorted({rm.section_name(v) for v in [*KANTO.values(), *SEVII.values(), 92]})
    (d / "region_map_sections.json").write_text(json.dumps({"map_sections": [{"id": i} for i in ids]}))
    return tmp_path


def read(tree):
    return {p.name: p.read_text() for p in (tree / "src/data/region_map").iterdir()}


def test_vanilla_changes_nothing(tmp_path):
    tree = make_tree(tmp_path)
    before = read(tree)
    rep = rm.export_region_map(make_rom([grid(KANTO), grid(SEVII)]), tree)
    assert rep["difference_counts"] == {} and rep["conflicts"] == [] and len(rep["regions"]) == 2
    assert read(tree) == before


def test_moved_and_added_squares_are_written(tmp_path):
    tree = make_tree(tmp_path)
    hack = dict(KANTO)
    del hack[0, 4, 4]
    hack[0, 5, 4] = 90   # moved
    hack[1, 2, 2] = 92   # added on the dungeon layer
    rom = make_rom([grid(hack), grid(SEVII)])
    before = read(tree)
    rep = rm.export_region_map(rom, tree, dry_run=True)
    assert rep["difference_counts"] == {"region_map_square": 3} and read(tree) == before
    rm.export_region_map(rom, tree)
    after = read(tree)
    assert after["layout_kanto.h"] == c_grid("sKanto", hack)  # formatting and comments kept
    assert after["layout_sevii.h"] == before["layout_sevii.h"]
    assert rm.export_region_map(rom, tree, dry_run=True)["difference_counts"] == {}


def test_repointed_grid_wins_over_the_unreferenced_old_one(tmp_path):
    tree = make_tree(tmp_path)
    hack = {**KANTO, (0, 10, 10): 92}
    rom = make_rom([grid(KANTO), grid(hack), grid(SEVII)], referenced=[1, 2])
    assert list(rm.find_grids(rom)) == [0x1400, 0x1800]
    assert rm.export_region_map(rom, tree)["difference_counts"] == {"region_map_square": 1}


def test_two_live_candidates_are_not_guessed(tmp_path):
    tree = make_tree(tmp_path)
    before = read(tree)
    rep = rm.export_region_map(make_rom([grid(KANTO), grid({**KANTO, (0, 10, 10): 92}), grid(SEVII)]), tree)
    assert any("several ROM grids" in c for c in rep["conflicts"]) and read(tree) == before


def test_section_the_tree_lacks_is_reported(tmp_path):
    tree = make_tree(tmp_path)
    before = read(tree)
    rep = rm.export_region_map(make_rom([grid({**KANTO, (0, 0, 0): 150}), grid(SEVII)]), tree)
    assert len(rep["unmapped"]) == 1 and read(tree) == before


def test_unreadable_tree_writes_nothing(tmp_path):
    rep = rm.export_region_map(make_rom([grid(KANTO)]), tmp_path)
    assert "nothing written" in rep["conflicts"][0]


def test_no_grid_in_rom():
    with pytest.raises(RomError):
        rm.find_grids(Rom(bytes(0x1000)))
