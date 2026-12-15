from pathlib import Path

from upc import hack_save_ids


def _tree(tmp: Path) -> Path:
    (tmp / "data/maps/A").mkdir(parents=True)
    (tmp / "data/scripts").mkdir(parents=True)
    (tmp / "include").mkdir()
    (tmp / "src").mkdir()
    (tmp / "data/maps/A/scripts.inc").write_text(
        "A_Script::\n\tsetflag 0x9F3\n\tsetvar 0x50C4, 0x19\n\tcompare_var_to_value 0x50DF, 3\n"
        "\tcheckflag 0x18F5\n\tsetvar VAR_0x8000, 0x900\n\t.string \"0x5555$\"\n")
    (tmp / "data/maps/A/map.json").write_text('{"object_events": [{"flag": "0x9FA"}], "coord_events": [{"var": "0x5011"}]}')
    (tmp / "include/global.h").write_text("struct SaveBlock3\n{\n    u8 dexNavChain;\n}; /* max size 1624 bytes */\n")
    (tmp / "src/event_data.c").write_text("u16 *GetVarPointer(u16 id)\n{\n    return 0;\n}\n\nu8 *GetFlagPointer(u16 id)\n{\n    return 0;\n}\n")
    return tmp


def test_collects_hack_vars_and_flag_bytes(tmp_path):
    vars_, flags = hack_save_ids.collect(_tree(tmp_path))
    assert vars_ == [0x5011, 0x50C4, 0x50DF]
    assert flags == sorted({0x9F3 >> 3, 0x9FA >> 3, 0x18F5 >> 3})   # 0x900 in setvar is a value, not a flag


def test_install_adds_storage_and_routes_lookups(tmp_path):
    tree = _tree(tmp_path)
    assert hack_save_ids.install(tree) == (3, 3)
    assert "u16 upcHackVars[3];" in (tree / "include/global.h").read_text()
    ev = (tree / "src/event_data.c").read_text()
    assert "return UpcHackVarPointer(id);" in ev and "return UpcHackFlagPointer(id);" in ev
    assert "0x5011,0x50C4,0x50DF" in (tree / "src/upc_hack_save.c").read_text()


def test_bad_egg_report_matches_the_ash_gray_audit():
    # patrickfcarey/pokemon-ashgray-bugfix audit/d1-var-classification.md: 0x6000 is Box 2's 28th slot,
    # 0x6079 Box 3's first, 0x7014 Box 6's 11th
    w = hack_save_ids._where
    assert w(hack_save_ids.FR_SB1 + 0x1000 + 2 * (0x6000 - 0x4000)) == "Box 2 slot 28"
    assert w(hack_save_ids.FR_SB1 + 0x1000 + 2 * (0x6079 - 0x4000)) == "Box 3 slot 1"
    assert w(hack_save_ids.FR_SB1 + 0x1000 + 2 * (0x7014 - 0x4000)) == "Box 6 slot 11"
