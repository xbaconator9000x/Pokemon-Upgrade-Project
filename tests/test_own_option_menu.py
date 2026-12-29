"""FireRed's option screen over the expansion's."""
from pathlib import Path

import pytest

from upc import own_option_menu as M

SRC = Path.home() / ".cache/upc/pokefirered/src/option_menu.c"
TREE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"


@pytest.mark.skipif(not SRC.exists(), reason="needs the pokefirered checkout")
def test_convert():
    t = M.convert(SRC.read_text(), {"gText_OptionMenuCancel": "Confirm"}, 12, "graphics/x", True)
    assert '_("Confirm")' in t and '_("TEXT SPEED")' in t and "{3, 2, 2, 2, 3, 12, 0}" in t
    assert "void CB2_InitOptionMenu(void)\n{\n    u8 i;" in t and "CB2_OptionsMenuFromStartMenu" not in t
    assert "GetUserWindowGraphics" not in t and "NELEMS" not in t and " gText_" not in t


@pytest.mark.skipif(not TREE.exists(), reason="needs the expansion")
def test_the_expansion_calls_it_by_that_name():
    assert "CB2_InitOptionMenu" in (TREE / "src/start_menu.c").read_text() and "void CB2_InitOptionMenu(void);" in (TREE / "include/option_menu.h").read_text()


RED = Path("/home/claude/rom/radicalred.gba")
BUILT = Path.home() / ".cache/upc/pokefirered/pokefirered.map"


@pytest.mark.skipif(not (RED.exists() and BUILT.exists() and TREE.exists()), reason="needs the hack and both checkouts")
def test_radical_red_has_two_pages(tmp_path):
    from upc.own_menus import Original
    for n in ("src/option_menu.c", "src/field_control_avatar.c", "src/party_menu.c", "include/text.h", "include/sound.h"):
        (tmp_path / n).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / n).write_bytes((TREE / n).read_bytes())
    said = M.apply(Original(RED.read_bytes(), Path("/home/claude/rom/fr10.gba").read_bytes(), BUILT), tmp_path)
    t = (tmp_path / "src/option_menu.c").read_text()
    assert "both pages" in said and "UpcTurnPage(1)" in t and "VarGet(0x509" in t
