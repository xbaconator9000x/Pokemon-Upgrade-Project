"""CFRU's battle flags: numbers read from the ROM, bound to the expansion's switches."""
import shutil
from pathlib import Path

import pytest

from upc import export_cfru as c
from upc.rom import Rom

ROMS = Path("/home/claude/rom")
CACHE = Path("/root/.cache/upc/pokeemerald-expansion-c9a7ce3b25")


def test_numbers():
    if not (ROMS / "radicalred.gba").exists():
        pytest.skip("no ROM")
    rr = c.read_battle_flags((ROMS / "radicalred.gba").read_bytes())
    assert rr["NO_RUNNING"] == 0x903 and rr["DISABLE_BAG"] == 0x915             # the published numbers
    un = c.read_battle_flags((ROMS / "unbound.gba").read_bytes())
    assert len(un) == 47 and un["NO_CATCHING"] == 0x8E2 and un["NO_CATCHING_AND_RUNNING"] == 0x26B
    assert c.read_battle_flags((ROMS / "odyssey.gba").read_bytes()) == {}


@pytest.mark.parametrize("name", ["unbound", "radicalred"])
def test_apply(tmp_path, name):
    p = ROMS / f"{name}.gba"
    if not p.exists() or not CACHE.exists():
        pytest.skip("no ROM or expansion cache")
    for f in ("src/event_data.c", "src/battle_script_commands.c", "src/battle_util.c", "src/pokemon.c", "src/wild_encounter.c", "src/battle_main.c",
              "src/script_pokemon_util.c", "include/config/battle.h", "include/config/wild_encounter.h", "include/config/pokemon.h", "include/constants/flags_frlg.h",
              "include/constants/flags.h"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(CACHE / f, tmp_path / f)
    rep = c.export_battle_flags(Rom(p.read_bytes()), tmp_path)
    assert "failed" not in rep and len(rep["carried"]) >= 13
    assert "WE_FLAG_NO_RUNNING           0 " not in (tmp_path / "include/config/wild_encounter.h").read_text()
    m = (tmp_path / "src/battle_main.c").read_text()
    assert m.index("static void UpcClearBattleFlags") < m.index("    UpcClearBattleFlags();")
