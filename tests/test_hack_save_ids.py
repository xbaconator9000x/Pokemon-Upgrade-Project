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


def test_ids_only_the_hacks_own_code_uses(tmp_path):
    tree = _tree(tmp_path)
    was = hack_save_ids.collect(tree)
    (tree / "asm").mkdir(exist_ok=True)
    (tree / "asm/upc_relinked.s").write_text("\t.syntax unified\n\t.global UpcCode_1\nUpcCode_1:\n.L1: .4byte VarSet\n.L2: .4byte 0x5022\n"
                                             "\t.global UpcCode_2\nUpcCode_2:\n.L3: .4byte 0x5044\n")
    (tree / "src/upc_relinked.c").write_text("u32 A(void) { return VarGet(0x50E1) + FlagGet(0x1234); }\n")
    vars_, flags = hack_save_ids.collect(tree)
    assert set(vars_) - set(was[0]) == {0x5022, 0x50E1} and set(flags) - set(was[1]) == {0x1234 >> 3}


def test_a_second_install_gives_places_to_what_came_after_the_maps(tmp_path):
    """The menus, the DexNav and the level cap are written after the maps: their numbers need places too."""
    tree = _tree(tmp_path)
    hack_save_ids.install(tree)
    (tree / "src/upc_menu.c").write_text("// UPC ids: 0x503A 0x1A00\n")
    (tree / "include/config").mkdir()
    (tree / "include/config/dexnav.h").write_text("#define DN_VAR_SPECIES 0x7e60\n#define DN_FLAG_SEARCHING 0x3ff0\n")
    assert hack_save_ids.install(tree) == (5, 5)
    g = (tree / "include/global.h").read_text()
    assert "u16 upcHackVars[5];" in g and "u8 upcHackFlags[5];" in g and g.count("upcHackVars") == 1
    c = (tree / "src/upc_hack_save.c").read_text()
    assert "0x7E60" in c and "Find(sVarIds, 5, id)" in c and "Find(sFlagBytes, 5, id >> 3)" in c
    assert (tree / "src/event_data.c").read_text().count("return UpcHackVarPointer(id);") == 1


def test_the_engines_own_variables_are_asked_for_first(tmp_path):
    tree = _tree(tmp_path)
    ev = tree / "src/event_data.c"
    ev.write_text(ev.read_text().replace("u16 *GetVarPointer(u16 id)\n{\n", "u16 *GetVarPointer(u16 id)\n{\n#if IS_FRLG\n    if (id >= UPC_ENGINE_VARS_START && id < 9)\n        return 0;\n#endif\n"))
    hack_save_ids.install(tree)
    t = ev.read_text()
    assert t.index("UPC_ENGINE_VARS_START") < t.index("return UpcHackVarPointer(id);")
