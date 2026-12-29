"""Choice boxes: FireRed's numbers mean other boxes in the expansion, and hacks reword and add them."""
import json
import struct
from pathlib import Path

import pytest

from upc import own_choices as oc, text
from upc.rom import Rom

HEADER = """enum MultichoiceId
{
    MULTI_BRINEY_ON_DEWFORD,
    MULTI_YESNO,
    MULTI_HOF_EGGS_VICTORIES_QUIT
};
"""
DATA = """struct MultichoiceListStruct
{
    const struct MenuAction *list;
    u8 count;
};

static const struct MultichoiceListStruct sMultichoiceLists[] =
{
    [MULTI_BRINEY_ON_DEWFORD]          = MULTICHOICE(MultichoiceList_BrineyOnDewford),
    [MULTI_YESNO]                      = MULTICHOICE(MultichoiceList_YesNo),
};
"""


def game(boxes):
    d = bytearray(0x500000)
    d[0xAC:0xB0] = b"BPRE"
    struct.pack_into("<I", d, oc.TABLE_REF, 0x08400000)
    at = 0x410000
    for n, lines in enumerate(boxes):
        words = []
        for l in lines:
            raw = text.encode(l)
            d[at:at + len(raw)] = raw
            words.append(at)
            at += len(raw) + 1
        at = at + 3 & ~3
        struct.pack_into("<IB", d, 0x400000 + 8 * n, 0x08000000 + at, len(lines))
        for w in words:
            struct.pack_into("<II", d, at, 0x08000000 + w, 0)
            at += 8
    return Rom(bytes(d))


def boxes():
    return [["YES", "NO"]] + [["EXIT"]] * 64 + [["STEAL", "BUY", "QUIT"]]


@pytest.fixture(autouse=True)
def clean():
    oc.begin()
    yield
    oc.begin()


def test_the_same_box_is_the_expansions_and_others_are_carried():
    rom = game(boxes())
    assert oc.constant(rom, 0, "MULTI_YESNO") == "MULTI_YESNO"
    assert oc.constant(rom, 65, None) == "MULTI_UPC_65"
    assert oc.constant(rom, 14, "MULTI_GAME_CORNER_POKEMON_PRIZES") == "MULTI_UPC_14"      # reworded
    assert oc.constant(rom, 48, None) == "MULTI_UPC_48"                                    # no counterpart, not a bare number
    assert oc.constant(rom, 90, None) is None
    assert oc.USED[65] == ["STEAL", "BUY", "QUIT"]


def test_they_go_behind_the_expansions_once(tmp_path):
    h, c = tmp_path / "include/constants/script_menu.h", tmp_path / "src/data/script_menu.h"
    for f, t in ((h, HEADER), (c, DATA)):
        f.parent.mkdir(parents=True)
        f.write_text(t)
    rom = game(boxes())
    oc.constant(rom, 65, None)
    oc.install(tmp_path)
    first = h.read_text(), c.read_text()
    assert "MULTI_HOF_EGGS_VICTORIES_QUIT,\n" in first[0] and first[0].index("MULTI_UPC_65,") < first[0].index("};")
    assert first[1].index("MultichoiceList_Upc65[]") < first[1].index("sMultichoiceLists") < first[1].index("[MULTI_UPC_65]")
    oc.install(tmp_path)
    assert (h.read_text(), c.read_text()) == first
    oc.begin()
    oc.constant(rom, 48, None)
    oc.constant(rom, 65, None)
    oc.install(tmp_path)
    assert h.read_text().count("MULTI_UPC_") == 2 and c.read_text().count("COMPOUND_STRING") == 4


def test_every_paired_number_has_firereds_words():
    pairs = json.loads((Path(oc.__file__).parent / "data/script_values.json").read_text())["categories"]["multichoice"]
    assert all(int(n) == 0xFF or oc.RETAIL[int(n)] for n in pairs)
    assert oc.RETAIL[49][:1] == ["POKéMON JUMP"] and pairs["49"] == "MULTI_WIRELESS_MINIGAME"
