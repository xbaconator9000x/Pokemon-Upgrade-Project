import shutil

import pytest

from upc import own_lists, translate
from upc.export_scripts import HELPERS

from pathlib import Path

TREE = next(iter((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/")), None) if (Path.home() / ".cache/upc").is_dir() else None


class Plain:
    size = 0


def test_every_list_has_its_words():
    said = own_lists.labels(Plain())
    assert {n: len(v) for n, v in said.items()} == {n: v[0] for n, v in own_lists.LISTS.items()}
    assert said[1][0] == "11F" and said[1][-1] == "EXIT"


def test_firereds_list_goes_through_the_helper():
    assert translate.FIRERED_ARGUMENTS["ListMenu"] == "UpcListMenu" in HELPERS
    assert translate.specials.to_expansion("ReturnToListMenu") == "ScrollableMultichoice_TryReturnToList"


@pytest.mark.skipif(TREE is None, reason="needs the expansion's source")
def test_installs_behind_the_expansions_own(tmp_path):
    for f in ("include/constants/field_specials.h", "src/field_specials.c"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TREE / f, tmp_path / f)
    assert own_lists.install(Plain(), tmp_path)
    c = (tmp_path / "src/field_specials.c").read_text()
    h = (tmp_path / "include/constants/field_specials.h").read_text()
    assert c.count("case SCROLL_MULTI_UPC_") == c.count("[SCROLL_MULTI_UPC_") == len(own_lists.LISTS)
    assert h.index("SCROLL_MULTI_SILPHCO_FLOORS") < h.index("SCROLL_MULTI_UPC_0") < h.index("SCROLL_MULTI_UPC_6")
    assert "sScrollableMultichoiceOptions[task->tScrollMultiId][i]" in c
    assert own_lists.install(Plain(), tmp_path)         # twice does nothing more
    assert (tmp_path / "src/field_specials.c").read_text() == c


def test_a_coins_box_is_closed_where_another_script_opened_it():
    out = ["\thidemoneybox", "\thidecoinsbox", "\trelease"]
    assert translate._dynamic_multichoice(list(out), None) == out
