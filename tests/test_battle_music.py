import os
from pathlib import Path

import pytest

from upc import export_rules as r

ROMS = Path("/home/claude/rom")


def _rom(name):
    p = ROMS / name
    if not p.is_file():
        pytest.skip(f"{name} not available")
    return p.read_bytes()


def test_vanilla_has_no_custom_battle_music():
    assert r.read_battle_music(bytes(0x200000)) is None
    assert r.read_battle_music(_rom("fr10.gba")) is None


def test_jj_class_and_set_tables_are_read():
    b = r.read_battle_music(_rom("jj_official_v12.gba"))
    assert b["var"] == 0x40F6
    assert (23, 377) in b["pairs"]
    assert b["rows"][0] == [298, 320, 297, 296, 299]
    assert len(b["rows"]) == 5


def test_the_same_code_is_found_in_the_other_builds():
    for n in ("jj_qol_rc125.gba", "rocket.gba"):
        assert r.read_battle_music(_rom(n))["var"] >= 0x4000


def test_avatar_override_flag_is_read():
    assert r.read_avatar_override(_rom("jj_official_v12.gba")) == 0x406
    assert r.read_avatar_override(_rom("fr10.gba")) is None


def test_scripted_moveset_variable_is_read():
    assert r.read_scripted_moveset(_rom("jj_official_v12.gba")) == 0x40FF
    assert r.read_scripted_moveset(_rom("fr10.gba")) is None


def test_bag_capacity_detection():
    from upc import export_rules as r
    want = {"fr10": (42, None), "jj_qol_rc125": (250, None), "odyssey": (400, None), "unbound": (None, [450, 75, 50, 128, 75])}
    for name, (items, table) in want.items():
        p = Path(f"/home/claude/rom/{name}.gba")
        if not p.exists():
            continue
        d = p.read_bytes()
        assert r.read_items_capacity(d) == items
        assert r.read_pocket_table(d) == table
