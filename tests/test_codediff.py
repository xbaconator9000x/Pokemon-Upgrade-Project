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
