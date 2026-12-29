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


def test_bag_capacity_clamps_to_saveblock1(tmp_path):
    from upc import export_rules as r
    from upc.rom import Rom
    p = Path("/home/claude/rom/jj_qol_rc125.gba")
    if not p.exists():
        pytest.skip("no ROM")
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/global.h").write_text(
        "#define BAG_ITEMS_COUNT 30\n#define BAG_KEYITEMS_COUNT 30\n#define BAG_POKEBALLS_COUNT 16\n"
        "#define BAG_TMHM_COUNT 64\n#define BAG_BERRIES_COUNT 46\n")
    rep = r.export_bag_capacity(Rom(p.read_bytes()), tmp_path)
    assert rep["pockets"] == {"BAG_ITEMS_COUNT": 84}
    assert rep["clamped_to_fit_saveblock1"]["BAG_ITEMS_COUNT"] == {"hack": 250, "port": 84}
    # with the expansion's save switches there is room for all of it
    (tmp_path / "include/config").mkdir()
    (tmp_path / "include/config/save.h").write_text("#define FREE_MYSTERY_EVENT_BUFFERS          FALSE   // x\n#define FREE_MYSTERY_GIFT                   FALSE\n")
    rep = r.export_bag_capacity(Rom(p.read_bytes()), tmp_path)
    assert rep["pockets"] == {"BAG_ITEMS_COUNT": 250} and rep["left_out_of_the_save"] == ["FREE_MYSTERY_EVENT_BUFFERS"]
    assert "BUFFERS          TRUE" in (tmp_path / "include/config/save.h").read_text()


def test_modern_tm_prices(tmp_path):
    import shutil
    from upc import export_rules as r
    from upc.rom import Rom
    p = Path("/home/claude/rom/jj_qol_v12_patcher.gba")
    cache = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
    if not p.exists() or not cache.exists():
        pytest.skip("no ROM or expansion cache")
    d = p.read_bytes()
    assert r.read_tm_prices(d)[:3] == [6000, 7000, 6000]
    assert r.read_tm_prices(Path("/home/claude/rom/fr10.gba").read_bytes()) is None
    for f in ["src/item.c", "include/constants/tms_hms.h"]:
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(cache / f, tmp_path / f)
    (tmp_path / "src/upc_battle_mode_menu.c").write_text("#define UPC_FLAG_CLASSIC_MODE FLAG_UNUSED_X\n")
    assert r.export_modern_tm_prices(Rom(d), tmp_path)["tm_prices"] == 50


def test_item_description_pointer_that_is_not_text():
    from upc import firered_data as fd
    from upc.rom import Rom
    p = Path("/home/claude/rom/jj_qol_v12_patcher.gba")
    if not p.exists():
        pytest.skip("no ROM")
    desc = fd.read_item_descriptions(Rom(p.read_bytes()))
    assert 68 not in desc and 69 in desc          # Rare Candy points at sample data in the QoL v1.2 ROM; the rest read


def test_map_music_table():
    from upc import export_rules as r
    p = Path("/home/claude/rom/rocket.gba")
    if not p.exists():
        pytest.skip("no ROM")
    rows = r.read_map_music(p.read_bytes())
    assert len(rows) == 8 and rows[0] == (3, 46, 274, 0x4054, 0)
    assert r.read_map_music(Path("/home/claude/rom/fr10.gba").read_bytes()) is None


def test_field_rules_and_flag_moveset():
    from upc import export_rules as r
    want = {"fr10": {}, "jj_official_v12": {"run": "always"}, "rocket": {"no_escape": 105, "force_shiny": 255},
            "odyssey": {"run": "auto", "national_dex": True, "wait_keys": True, "reusable_tms": True},
            "radicalred": {"run": "always", "fast_is_instant": True, "reusable_tms": True},
            "unbound": {"run": "auto_b_walks", "text_speed": 1, "wait_keys": True, "force_shiny": 255, "reusable_tms": True}}
    for n, w in want.items():
        p = Path(f"/home/claude/rom/{n}.gba")
        if p.exists():
            assert r.read_field_rules(p.read_bytes()) == {**w, **({} if n == "fr10" else {"no_help": True})}, n
            assert r.read_flag_moveset(p.read_bytes()) == (0x2B4 if n == "odyssey" else None), n


def test_rows_end_where_the_songs_do():
    assert r.read_battle_music(_rom("ghostgrey.gba"))["rows"] == [[298, 0, 297, 296, 299]]
    assert len(r.read_battle_music(_rom("odyssey.gba"))["rows"]) == 2


def test_a_routine_of_its_own_is_asked():
    b = r.read_played_music(_rom("unbound.gba"))
    assert (b["trainer"], b["species"], b["wild"][150]) == (421, 420, 340)
    b = r.read_played_music(_rom("radicalred.gba"))
    assert (b["trainer"], b["species"], b["wild"][243]) == (297, 298, 330)
    assert b["trainers"][179][1] == 331 and r.read_played_music(_rom("fr10.gba")) is None
