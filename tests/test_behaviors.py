"""Tile behaviours a hack adds: found by running its own checks, and written into the tree."""
import re
import shutil
from pathlib import Path

import pytest

from upc import export_behaviors as b
from upc.rom import Rom

ROMS = Path("/home/claude/rom")
CACHE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"


def _rom(name):
    p = ROMS / f"{name}.gba"
    if not p.exists():
        pytest.skip("no ROM")
    return Rom(p.read_bytes())


def test_vanilla_checks_run():
    d = _rom("fr10").data
    assert b.accepted(d, "MetatileBehavior_IsJumpEast") == {0x38}
    assert b.accepted(d, "MetatileBehavior_IsLongGrass") == set()


def test_two_way_ledges_and_stairs_in_odyssey():
    f = b.analyse(_rom("odyssey"), {0x7D, 0x7E, 0xB0, 0xB5, 0x02})
    assert f["map"] == {0x7D: "MB_UPC_JUMP_EAST_WEST", 0x7E: "MB_UPC_JUMP_NORTH_SOUTH", 0xB0: "MB_UPC_STAIRS_B0", 0xB5: "MB_UPC_STAIRS_B5"}


def test_unbound_tiles():
    f = b.analyse(_rom("unbound"), {0x7F, 0xA4, 0xA5, 0xA6, 0xA8, 0xAA})
    assert f["map"][0xA5] == "MB_ROCK_CLIMB" and f["map"][0xA8] == "MB_UPC_LADDER" and f["map"][0x7F] == "MB_UPC_JUMP_ANY"
    assert 0xA4 in f["messages"] and f["unknown"] == [0xAA]


def test_undefined_ids_are_plain_floor():
    f = b.analyse(_rom("ashgray"), {0xED, 0xB0, 0x02})   # 0xED would be a stair warp in the expansion, 0xB0 a secret base PC
    assert f["map"] == {0xED: "MB_NORMAL", 0xB0: "MB_NORMAL"}


def test_install(tmp_path):
    if not CACHE.exists():
        pytest.skip("no expansion cache")
    for f in ("include/constants/metatile_behaviors.h", "include/config/overworld.h", "src/metatile_behavior.c",
              "src/event_object_movement.c", "src/field_control_avatar.c", "data/event_scripts.s"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(CACHE / f, tmp_path / f)
    (tmp_path / "data/scripts").mkdir(exist_ok=True)
    names = {0x7D: "MB_UPC_JUMP_EAST_WEST", 0x7F: "MB_UPC_JUMP_ANY", 0xA5: "MB_ROCK_CLIMB", 0xA6: "MB_UPC_LAVA", 0xA8: "MB_UPC_LADDER",
             0xED: "MB_NORMAL", **{k: f"MB_UPC_STAIRS_{k:02X}" for k in b.STAIRS}}
    table, rep = b.install(tmp_path, {"map": names, "messages": {}, "unknown": []})
    assert "failed" not in rep and table[0xED] == 0 and table[0xA5] == 239 and 239 < table[0xB0] < 255
    assert "UpcStairsDirection" in (tmp_path / "src/event_object_movement.c").read_text()
    h = (tmp_path / "include/constants/metatile_behaviors.h").read_text()
    assert len(re.findall("MB_UPC_", h)) == 10


def test_heal_locations(tmp_path):
    import json
    from upc import export_heal as h
    if not CACHE.exists():
        pytest.skip("no expansion cache")
    p = tmp_path / "src/data/heal_locations.json"
    p.parent.mkdir(parents=True)
    shutil.copy(CACHE / "src/data/heal_locations.json", p)
    assert h.export_heal_locations(_rom("fr10"), tmp_path)["changed"] == []         # the reader agrees with the expansion's own FireRed data
    assert len(h.export_heal_locations(_rom("ashgray"), tmp_path)["changed"]) >= 16
    pewter = next(r for r in json.loads(p.read_text())["heal_locations"] if r["id"] == "HEAL_LOCATION_PEWTER_CITY")
    assert (pewter["x"], pewter["y"]) != (17, 26)
    assert h.script_name(_rom("ghostgrey"), 21) == "HEAL_LOCATION_UPC_21" and h.script_name(_rom("fr10"), 21) == "HEAL_LOCATION_NONE"


def test_whiteout_map_numbers(tmp_path):
    from upc import export_heal as h
    s = h.map_switch(_rom("ashgray"), tmp_path)
    assert "case 0x10: return MAP_ROUTE4_POKEMON_CENTER_1F;" in s                   # raw, 0x10 is Sidney's room in the expansion


def test_furniture_says_firereds_words(tmp_path):
    from upc.export_behaviors import furniture
    f = tmp_path / "src/field_control_avatar.c"
    f.parent.mkdir()
    f.write_text('#include "global.h"\n#include "metatile_behavior.h"\n\nstatic void A(void)\n{\n        return EventScript_BookShelf;\n        return EventScript_ShopShelf;\n}\n')
    assert furniture(tmp_path) == 2
    t = f.read_text()
    assert "return IS_FRLG ? EventScript_Bookshelf : EventScript_BookShelf;" in t and "extern const u8 EventScript_PokeMartShelf[];" in t
    assert furniture(tmp_path) == 0


def test_behaviour_numbers_name_the_same_thing():
    """FireRed's shop shelf, impressive machine and grassy slope: the numbers the expansion gives their names (its own maps use others)."""
    import json
    from pathlib import Path
    m = json.loads((Path(__file__).parent.parent / "upc/data/metatile_behaviors.json").read_text())["map"]
    assert (m["130"], m["160"], m["209"]) == (0xE5, 0xAF, 0xC9)
