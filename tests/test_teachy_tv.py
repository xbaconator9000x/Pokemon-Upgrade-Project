"""FireRed's Teachy TV, fitted to the expansion."""
from pathlib import Path

import pytest

from upc import own_teachy_tv as T

SRC = Path.home() / ".cache/upc/pokefirered/src/teachy_tv.c"


@pytest.mark.skipif(not SRC.exists(), reason="needs the pokefirered checkout")
def test_convert():
    c = T.convert(SRC.read_text(), "Route1_X_Layout", True)
    for gone in ("CB2_InitBattle", "InitPokedude", "LZDecompress", ".label", "&Route1_Layout", "sWhereToReturn", "HELPCONTEXT"):
        assert gone not in c, gone
    assert "extern const struct MapLayout Route1_X_Layout;" in c and "++gTasks[taskId].data[3];" in c
    assert c.count("{") == c.count("}")


def test_only_where_it_is_given(tmp_path):
    d = tmp_path / "data/maps/Town_Frlg"
    d.mkdir(parents=True)
    (d / "scripts.inc").write_text("\tgiveitem ITEM_POTION\n")
    assert not T.used(tmp_path)
    (d / "scripts.inc").write_text("\tgiveitem ITEM_TEACHY_TV\n")
    assert T.used(tmp_path)
