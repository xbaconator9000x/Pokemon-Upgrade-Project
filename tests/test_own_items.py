"""The words for finding an item, the PC's first items and the house trades, read from the retail game and hacks when they are on this machine."""
import struct
from pathlib import Path

import pytest

from upc import own_items as I

ROM = Path("/home/claude/rom")
ORDER = """enum InGameTradeID
{
    INGAME_TRADE_SEEDOT,
    INGAME_TRADE_MEOWTH,
    // FRLG
    INGAME_TRADE_MR_MIME,
    INGAME_TRADE_JYNX,
};
"""


def test_fireds_trades_come_first(tmp_path):
    f = tmp_path / "include/constants/trade.h"
    f.parent.mkdir(parents=True)
    f.write_text(ORDER)
    assert I.trade_order(tmp_path)
    t = f.read_text()
    assert t.index("MR_MIME") < t.index("JYNX") < t.index("SEEDOT") < t.index("MEOWTH")
    assert not I.trade_order(tmp_path)


@pytest.mark.skipif(not (ROM / "fr10.gba").exists(), reason="needs the ROMs")
def test_words_of_a_find(tmp_path):
    from tests.test_own_opening import _o
    o = _o("fr10")
    assert I._said(o, "Text_PutItemAway") == "{PLAYER} put the {STR_VAR_2}\\nin the {STR_VAR_3}."
    (tmp_path / "data/text").mkdir(parents=True)
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "data/text/obtain_item.inc").write_text('gText_PutItemInPocket::\n\t.string "{PLAYER} put away the {STR_VAR_2}\\n"\n\t.string "in the {STR_VAR_3} POCKET.$"\n')
    (tmp_path / "src/data/script_menu.h").write_text('    [STDSTRING_ITEMS] = COMPOUND_STRING("ITEMS"),\n')
    assert I.words(o, tmp_path)
    assert '"{PLAYER} put the {STR_VAR_2}\\nin the {STR_VAR_3}.$"' in (tmp_path / "data/text/obtain_item.inc").read_text()
    assert "ITEMS POCKET" in (tmp_path / "src/data/script_menu.h").read_text()


@pytest.mark.skipif(not (ROM / "rocket.gba").exists(), reason="needs the ROMs")
def test_a_menu_without_the_player():
    from tests.test_own_opening import _o
    from upc import own_start_menu as S
    assert S.entries(_o("rocket")) == ["POKEDEX", "POKEMON", "BAG", "SAVE", "OPTION", "EXIT"]


def test_a_call_into_fireds_own_code_keeps_its_name():
    import json
    from upc import native
    table = json.loads((Path(native.__file__).parent / "data/firered_routines.json").read_text())
    assert table["08054814"][0] == "PlayTimeCounter_Reset" and table["0805BE08"][0] == "UpcPlayerTransition"

    class Fake:
        data = bytearray(0x100000)
    Fake.data[0x54814:0x54814 + 12] = bytes.fromhex(table["08054814"][1])
    assert native.firered_routine(Fake, 0x08054815) == "PlayTimeCounter_Reset"
    Fake.data[0x54814] ^= 1                                    # the hack changed it: not the same routine any more
    assert native.firered_routine(Fake, 0x08054815) is None


@pytest.mark.skipif(not (ROM / "fr10.gba").exists(), reason="needs the ROMs")
def test_museum_fossils(tmp_path):
    from tests.test_own_opening import _o
    (tmp_path / "src").mkdir()
    f = tmp_path / "src/script_menu.c"
    f.write_text("""#include "constants/songs.h"
#define FOSSIL_PIC_PAL_NUM  13

bool8 OpenMuseumFossilPic(void)
{
    // u8 spriteId;
    return TRUE;
}

bool8 CloseMuseumFossilPic(void)
{
    // u8 taskId;
    return TRUE;
}

static void After(void) {}
""")
    assert I.museum(_o("fr10"), tmp_path)
    t = f.read_text()
    assert t.count("bool8 OpenMuseumFossilPic(void)") == 1 and "SPECIES_AERODACTYL" in t and "static void After(void) {}" in t
    assert (tmp_path / "graphics/upc/museum_kabutops.bin").stat().st_size == 2048
    assert (tmp_path / "graphics/upc/museum_aerodactyl_pal.bin").stat().st_size == 32
    assert I.museum(_o("fr10"), tmp_path) is None      # once


def test_radical_reds_short_trades():
    from tests.test_own_opening import _o
    r = I.short_trades(_o("radicalred"))
    assert len(r) == 9 and all(len(x) == 60 for x in r)
    assert [struct.unpack_from("<H", x, 0x38)[0] for x in r[:3]] == [162, 1164, 811]      # Furret, Snom, Carbink
