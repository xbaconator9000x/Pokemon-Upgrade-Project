import struct

from upc import battle_look as bl
from upc.export_tilesets import lz77_compress, lz77_decompress


def test_packed_length():
    d = lz77_compress(bytes(range(20)))
    assert bl.lz77_length(d + b"\xff" * 8, 0) == (len(d) + 3) & ~3


def test_takes_the_hacks_table(tmp_path):
    for d in ("src/data", "include/constants"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "src/data/battle_environment.h").write_text("const struct BattleEnvironment gBattleEnvironmentInfo[] =\n{\n" + "".join(
        f"    [BATTLE_ENVIRONMENT_{n}] =\n    {{\n        .entry = ENVIRONMENT_ENTRY(X),\n        .background = ENVIRONMENT_BACKGROUND(X),\n        .palette = p,\n    }},\n" for n in bl.ORDER) + "};\n")
    (tmp_path / "include/constants/map_types.h").write_text("#define MAP_BATTLE_SCENE_INDOOR_1 MAP_BATTLE_SCENE_NORMAL\n")
    blob = lz77_compress(bytes(range(96))).ljust(256, b"\0")
    table = 0x100
    hack = struct.pack("<I", 0x08000000 + table).ljust(0x100, b"\0") + struct.pack("<5I", *[0x08000400] * 5) * 20
    hack = hack.ljust(0x400, b"\0") + blob
    r = bl.backgrounds(hack, "                0x08000000                GetBattleTerrainGfxPtrs\n", tmp_path)
    assert r == ["battle backgrounds: the hack's own, 20 places, 1 map scenes"]
    t = (tmp_path / "src/data/battle_environment.h").read_text()
    assert "ENVIRONMENT_BACKGROUND(X)" not in t and t.count(".palette = sUpcBattle_400") == 20
    assert (tmp_path / "src/data/upc_battle_backgrounds.h").read_text().count("INCBIN") == 1
    assert "MAP_BATTLE_SCENE_AQUA" in (tmp_path / "include/constants/map_types.h").read_text()
    assert bl.backgrounds(hack, "                0x08000000                GetBattleTerrainGfxPtrs\n", tmp_path) == []


def test_printed_letters_are_painted_over():
    box = bytearray(b"\x22" * (32 * 64))
    box[32 * (32 + 8) + 0] = 0x31          # second block, second row, first tile: pixels 64 and 65 of line 8
    assert bl._paint_over(bytes(box), 4) == b"\x22" * (32 * 64)
    box[32 * (32 + 24)] = 0x31             # line 24 is the border of a small box
    assert bl._paint_over(bytes(box), 4)[32 * (32 + 24)] == 0x31
