"""Module level comparison of a hack ROM with the vanilla one, from a (synthetic) linker map."""
from upc import codediff

MAP = """\
 .text          0x08000100       0x20 build/firered/src/title_screen.o
                0x08000100                CB2_InitTitleScreen
                0x08000110                TitleScreenHelper
 .text          0x08000120       0x10 build/firered/src/main_menu.o
                0x08000120                CB2_InitMainMenu
 .rodata        0x08000130       0x10 build/firered/src/main_menu.o
 .text.long_name_section
                0x08000140       0x10 build/firered/src/new_game.o
                0x08000140                NewGameInitData
"""


def rom(patch=None):
    d = bytearray(range(256)) * 2
    for off, val in (patch or {}).items():
        d[off] = val
    return bytes(d)


def test_map_parsing_reads_sections_and_symbols():
    s = codediff.parse_map(MAP)
    assert {(e["obj"].split("/")[-1], e["size"]) for e in s} >= {("title_screen.o", 0x20), ("new_game.o", 0x10)}
    assert [n for _, n in codediff.parse_symbols(MAP)] == ["CB2_InitTitleScreen", "TitleScreenHelper", "CB2_InitMainMenu", "NewGameInitData"]
    assert codediff.module("build/firered/src/title_screen.o") == "src/title_screen"


def test_changed_bytes_are_attributed_to_module_and_function():
    r = codediff.diff(rom(), rom({0x112: 0xFF, 0x135: 0xEE, 0x141: 0xDD}), MAP)
    assert set(r) == {"src/title_screen", "src/main_menu", "src/new_game"}
    assert r["src/title_screen"]["code_changed"] == 1 and r["src/title_screen"]["functions"] == ["TitleScreenHelper"]
    assert r["src/main_menu"]["data_changed"] == 1 and r["src/main_menu"]["code_changed"] == 0
    assert r["src/new_game"]["functions"] == ["NewGameInitData"]


def test_identical_roms_report_nothing():
    assert codediff.diff(rom(), rom(), MAP) == {}


def test_follow_names_repointed_data_and_hooks():
    syms = [(0x100, "CB2_InitTitleScreen"), (0x200, "gGraphics_TitleScreen_Logo")]
    base = bytearray(b"\xff" * 0x400)
    base[0x100:0x140] = bytes(range(0x40))
    base[0x200:0x210] = bytes(16)
    base[0x120:0x124] = (0x08000200).to_bytes(4, "little")  # literal pointing at the logo graphics
    hack = bytearray(base)
    hack[0x120:0x124] = (0x08000300).to_bytes(4, "little")  # repointed into free space
    hack[0x100:0x104] = bytes([0x00, 0x4B, 0x18, 0x47])  # ldr r3,[pc,#0]; bx r3
    hack[0x104:0x108] = (0x08000341).to_bytes(4, "little")  # jump to new code (Thumb)
    hack[0x340:0x344] = bytes([0x70, 0x47, 0, 0])  # bx lr
    mp = " .text 0x08000100 0x100 build/src/title_screen.o\n 0x08000100 CB2_InitTitleScreen\n .rodata 0x08000200 0x10 build/src/title_screen.o\n 0x08000200 gGraphics_TitleScreen_Logo\n"
    r = codediff.follow(bytes(base), bytes(hack), mp, {"CB2_InitTitleScreen"})["CB2_InitTitleScreen"]
    assert r["repointed"][0]["old"] == "gGraphics_TitleScreen_Logo" and r["repointed"][0]["new_is_free_space"]
    assert r["hooks"][0]["target"] == 0x340 and "new content" in r["hooks"][0]["target_symbol"]


def test_resolver_png_roundtrips_pixels_and_palette_text():
    from upc import resolve
    from upc.export_tilesets import read_png
    tiles = bytes((i * 7) & 0xFF for i in range(32 * 6))
    w, h, depth, px = read_png(resolve._indexed_png(tiles, 4, 3, [(0, 0, 0)] * 16))
    assert (w, h, depth) == (24, 16, 4) and px[0][0] == tiles[0] & 15 and px[0][1] == tiles[0] >> 4
    t8 = bytes(range(64)) * 2
    w, h, depth, px = read_png(resolve._indexed_png(t8, 8, 2, [(0, 0, 0)] * 256))
    assert (w, h, depth) == (16, 8, 8) and px[0][:8] == list(range(8)) and px[0][8:16] == list(range(8))
    assert resolve._pal_text(b"\x1f\x00" + bytes(30), 1, None).splitlines()[3] == "255 0 0"
