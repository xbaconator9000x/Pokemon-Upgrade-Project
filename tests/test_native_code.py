from upc import resolve_newgame as rn


def test_start_map_needing_native_code(tmp_path):
    m = tmp_path / "data/maps/A"
    m.mkdir(parents=True)
    (m / "map.json").write_text('{\n  "id": "MAP_UPC_MAP_0_5"\n}')
    (m / "scripts.inc").write_text("\tnop @ UPC: callnative 0x09ED0FE9 is the hack's own code, not carried\n")
    assert rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")
    (m / "scripts.inc").write_text("\tend\n")
    assert not rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")
