from upc import engine_vars


def tree(tmp_path):
    for d in ("include/constants", "src"):
        (tmp_path / d).mkdir(parents=True)
    (tmp_path / "include/constants/vars.h").write_text(
        '#define VAR_TEMP_1 0x4001\n#define VAR_PC_BOX_TO_SEND_MON 0x4036\n#define VAR_BIRCH_STATE   0x4049 // x\n#define VAR_DAYS 0x4040\n'
        "#define VAR_ONLY_IN_SCRIPTS 0x4050\n#define VAR_LOTAD_SIZE_RECORD 0x404F\n#define VAR_UNUSED_0x40FF 0x40FF\n#endif // GUARD_CONSTANTS_VARS_H\n")
    (tmp_path / "include/constants/vars_frlg.h").write_text(
        "#define VAR_PC_BOX_TO_SEND_MON_FRLG 0x4037\n#define VAR_HOF_BRAG_STATE 0x4049\n#define VAR_LOTAD_SIZE_RECORD 0x404F\n")
    (tmp_path / "include/global.h").write_text("struct SaveBlock3\n{\n}; /* max size 1624 bytes */\n")
    (tmp_path / "src/event_data.c").write_text("u16 *GetVarPointer(u16 id)\n{\n    return 0;\n}\n")
    (tmp_path / "src/a.c").write_text("VAR_TEMP_1 VAR_PC_BOX_TO_SEND_MON VAR_BIRCH_STATE VAR_DAYS VAR_LOTAD_SIZE_RECORD VAR_UNUSED_0x40FF VAR_HOF_BRAG_STATE")
    return tmp_path


def test_moves_only_what_the_engine_writes(tmp_path):
    t = tree(tmp_path)
    r = engine_vars.apply(t, taken=[0x7F01])
    assert r == {"firered_number": ["VAR_PC_BOX_TO_SEND_MON"], "own_place": ["VAR_BIRCH_STATE", "VAR_DAYS"], "from": 0x7E00}
    v = (t / "include/constants/vars.h").read_text()
    assert "#define VAR_PC_BOX_TO_SEND_MON VAR_PC_BOX_TO_SEND_MON_FRLG" in v and "#define VAR_DAYS 0x7e01" in v
    assert v.rstrip().endswith("#endif // GUARD_CONSTANTS_VARS_H")
    assert "upcEngineVars[2]" in (t / "include/global.h").read_text()
    assert engine_vars.apply(t) == {}          # a second run changes nothing
