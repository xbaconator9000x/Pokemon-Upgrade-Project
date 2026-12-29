"""The hack's splash screen and whether the opening film plays."""
import shutil
from pathlib import Path

import pytest

from upc import resolve_boot as b

ROMS, C = Path("/home/claude/rom"), (Path.home() / ".cache/upc")


@pytest.mark.parametrize("name,skips,splash", [("odyssey", True, True), ("jj_official_v12", True, False), ("unbound", False, True), ("ashgray", False, False)])
def test_boot(tmp_path, name, skips, splash):
    tree = C / "pokeemerald-expansion-c9a7ce3b25"
    if not (ROMS / f"{name}.gba").exists() or not tree.exists():
        pytest.skip("no ROM or caches")
    (tmp_path / "src").mkdir()
    shutil.copy(tree / b.SRC, tmp_path / b.SRC)
    shutil.copytree(tree / "graphics/intro_frlg", tmp_path / "graphics/intro_frlg")
    d = C / "pokefirered"
    out = b.apply((ROMS / f"{name}.gba").read_bytes(), (ROMS / "fr10.gba").read_bytes(), (d / "pokefirered.map").read_text(), tmp_path, d)
    assert any("title screen" in x for x in out) == skips and any("own splash" in x for x in out) == splash, out
    assert ("UPC: no film" in (tmp_path / b.SRC).read_text()) == skips
    assert any("film ends" in x for x in out) == (name == "unbound")
