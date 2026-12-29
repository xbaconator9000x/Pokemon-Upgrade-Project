"""FireRed's shop and PC over the expansion's code."""
import re
from pathlib import Path

import pytest

from upc import own_shop as S

TREE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
pytestmark = pytest.mark.skipif(not TREE.exists(), reason="needs the expansion")


def test_shop():
    t = S.convert((TREE / "src/shop.c").read_text(), "graphics/x", "MONEY", True)
    assert "OverlapWithMenuBg" not in t and "sShopBuyMenuWindowTemplatesTM" in t and '_("MONEY")' in t
    assert re.search(r"\[WIN_ITEM_DESCRIPTION\] = \{ \.bg = 0, \.tilemapLeft = 5, \.tilemapTop = 14, \.width = 25", t)
    assert t.index("sUpcShopGfx[]") < t.index("static u8 CreateShopMenu(u8 martType)\n{")


def test_windows_of_the_two_screens_do_not_share_tiles():
    for rows in [*S.PLACES.values(), [(k, *v[:4], 15, v[4]) for k, v in S.WINDOWS_PC.items()]]:
        taken = []
        for name, left, top, w, h, pal, base in rows:
            assert left + w <= 30 and top + h <= 20
            taken.append((base, base + w * h, name))
        for a, b in zip(sorted(taken), sorted(taken)[1:]):
            assert a[1] <= b[0], (a, b)


def test_pc(tmp_path):
    for f in ("src/player_pc.c", "src/pokemon_storage_system.c"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text((TREE / f).read_text())
    assert S.computer(tmp_path)
    t = (tmp_path / "src/player_pc.c").read_text()
    assert "MENU_DECORATION,\n    MENU_TURNOFF\n};\n#define" not in t and "{ItemStorage_Toss} }" not in t
    assert S.computer(tmp_path) is None
