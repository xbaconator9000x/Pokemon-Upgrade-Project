"""Quests, missions, the second START page and the new game script, read from the ROMs when they are there."""
from pathlib import Path

import pytest

from upc import export_newgame_script, firered_gfx, own_menus, own_missions, own_quests, own_start_menu, own_tools
from upc.rom import Rom

ROMS, MAP = Path("/home/claude/rom"), Path("/root/.cache/upc/pokefirered/pokefirered.map")


def original(n):
    if not (ROMS / f"{n}.gba").exists() or not MAP.exists():
        pytest.skip("needs the ROM and the built decomp")
    return own_menus.Original((ROMS / f"{n}.gba").read_bytes(), (ROMS / "fr10.gba").read_bytes(), MAP)


def test_odyssey_quests():
    o = original("odyssey")
    g = own_quests.find(o, own_start_menu.find_grid(o)["scripts"][5])
    assert len(g["quests"]) == 38 and g["quests"][0][0] == "Talk to me!" and g["quests"][0][2:4] == (0x1614, 0x1615)
    assert {q[4] for q in g["quests"]} == set(g["icons"])


def test_radical_red_second_page():
    g = own_tools.find_page(original("radicalred"))
    assert (g["nav"], g["pc"], g["flag"], g["off"], g["not_in"]) == ("Dexnav", "PC", 0x91E, 0x1073, 137)
    assert own_tools.find_page(original("odyssey")) is None


def test_unbound_bar_and_log():
    o = original("unbound")
    assert own_missions.find(o) and own_start_menu._bar_gates(o)["log"] == 0x2FB
    assert own_missions.find(original("odyssey")) is None


@pytest.mark.parametrize("n, at", [("unbound", 0x1E70DB0), ("ashgray", 0), ("radicalred", None), ("odyssey", None), ("fr10", None)])
def test_new_game_script(n, at):
    if not (ROMS / f"{n}.gba").exists():
        pytest.skip("needs the ROM")
    assert export_newgame_script.read(Rom.load(ROMS / f"{n}.gba")) == at


def test_second_palette_table():
    if not (ROMS / "unbound.gba").exists():
        pytest.skip("needs the ROM")
    assert len(firered_gfx.more_object_palettes(Rom.load(ROMS / "unbound.gba"))) == 104


def test_quest_picture_limits():
    # the arrays of the START bar must hold every entry it can have
    src = (Path(own_start_menu.__file__).parent / "start_menu_bar.c.txt").read_text()
    assert int(src.split("#define MAX_SHOWN")[1].split()[0]) >= 10


def test_pseudo_maps_do_not_share_a_number():
    from upc import export_item_scripts, export_step_scripts, relink
    owners = [m.OWNER for m in (export_item_scripts, export_step_scripts, export_newgame_script, relink)]
    assert len(set(owners)) == 4
    p = export_newgame_script.pseudo_map(4)
    assert f"{p['group']}.{p['num']}" == export_newgame_script.OWNER
