from upc import resolve_newgame as rn


def test_start_map_needing_native_code(tmp_path):
    m = tmp_path / "data/maps/A"
    m.mkdir(parents=True)
    (m / "map.json").write_text('{\n  "id": "MAP_UPC_MAP_0_5"\n}')
    (m / "scripts.inc").write_text("\tnop @ UPC: callnative 0x09ED0FE9 is the hack's own code, not carried\n")
    assert rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")
    (m / "scripts.inc").write_text("\tend\n")
    assert not rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")


def test_constant_result_routine():
    import struct
    from types import SimpleNamespace
    from upc import translate
    code = struct.pack("<4H", 0x2007, 0x4B01, 0x8018, 0x4770) + struct.pack("<I", translate.GSPECIALVAR_RESULT)
    rom = SimpleNamespace(data=bytes(0x100) + code)
    assert translate.native_constant_result(rom, 0x08000101) == 7
    assert translate.native_constant_result(rom, 0x08000041) is None


def test_native_results_by_hand():
    from types import SimpleNamespace
    from upc import translate
    translate.NATIVE_RESULTS[0x09EC7B69] = 1
    try:
        res = translate.Result()
        cmds = [{"name": "callnative", "args": {"func": 0x09EC7B69}}, {"name": "waitstate", "args": {}}, {"name": "end", "args": {}, "offset": 0}]
        out = translate.translate_body(SimpleNamespace(data=b""), cmds, {}, res)
        assert out[0].startswith("\tsetvar VAR_RESULT, 1") and "waitstate" not in "".join(out)
    finally:
        translate.NATIVE_RESULTS.clear()
