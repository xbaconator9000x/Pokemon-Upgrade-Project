"""FireRed's option screen over the expansion's."""
from pathlib import Path

import pytest

from upc import own_option_menu as M

SRC = Path("/root/.cache/upc/pokefirered/src/option_menu.c")
TREE = Path("/root/.cache/upc/pokeemerald-expansion-c9a7ce3b25")


@pytest.mark.skipif(not SRC.exists(), reason="needs the pokefirered checkout")
def test_convert():
    t = M.convert(SRC.read_text(), {"gText_OptionMenuCancel": "Confirm"}, 12, "graphics/x", True)
    assert '_("Confirm")' in t and '_("TEXT SPEED")' in t and "{3, 2, 2, 2, 3, 12, 0}" in t
    assert "void CB2_InitOptionMenu(void)\n{\n    u8 i;" in t and "CB2_OptionsMenuFromStartMenu" not in t
    assert "GetUserWindowGraphics" not in t and "NELEMS" not in t and " gText_" not in t


@pytest.mark.skipif(not TREE.exists(), reason="needs the expansion")
def test_the_expansion_calls_it_by_that_name():
    assert "CB2_InitOptionMenu" in (TREE / "src/start_menu.c").read_text() and "void CB2_InitOptionMenu(void);" in (TREE / "include/option_menu.h").read_text()
