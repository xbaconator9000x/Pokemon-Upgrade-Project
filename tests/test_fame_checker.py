"""FireRed's Fame Checker, fitted to the expansion."""
from pathlib import Path

import pytest

from upc import own_fame_checker as F

SRC = Path.home() / ".cache/upc/pokefirered/src/fame_checker.c"


@pytest.mark.skipif(not SRC.exists(), reason="needs the pokefirered checkout")
def test_convert():
    names = [f"sOwn_Trainer{i}" for i in range(16)]
    c = F.convert(SRC.read_text(), names, ["TRAINER_PIC_X"] * 16, ["OBJ_EVENT_GFX_BOY"] * 96, True)
    assert "gSaveBlock1Ptr" not in c and "gTrainers[" not in c and "sTrainerIdxs" not in c
    assert "gSaveBlock3Ptr->upcFameChecker[i].pickState" in c and "FONT_OWN" in c
    assert c.count("OBJ_EVENT_GFX_BOY") == 96 and c.count("CreateObjectGraphicsSprite(") == 1
    assert c.count("DestroyAllFlavorTextIcons();") == 2


def test_only_where_scripts_tell_it_something(tmp_path):
    d = tmp_path / "data/maps/Town_Frlg"
    d.mkdir(parents=True)
    (d / "scripts.inc").write_text("\tlock\n")
    assert not F.used(tmp_path)
    (d / "scripts.inc").write_text("\tspecial SetFlavorTextFlagFromSpecialVars\n")
    assert F.used(tmp_path)
