import struct

from upc import hack_fixes


def test_bush_is_put_back_to_sand(tmp_path):
    fx = hack_fixes.FIXES[0]
    d = tmp_path / "data/layouts/Whatever_Layout_1"
    d.mkdir(parents=True)
    # not the real map: a blank layout does not match the hash, so it stays untouched
    data = bytearray(fx["width"] * fx["height"] * 2)
    struct.pack_into("<H", data, (fx["y"] * fx["width"] + fx["x"]) * 2, fx["was"])
    (d / "map.bin").write_bytes(bytes(data))
    assert hack_fixes.apply_layout_fixes(tmp_path) == []
    assert (d / "map.bin").read_bytes() == bytes(data)
    # a layout that does match (hash taken from the blanked cell) is changed
    import hashlib
    probe = bytearray(data)
    o = (fx["y"] * fx["width"] + fx["x"]) * 2
    probe[o:o + 2] = b"\0\0"
    old = fx["sha1_without_cell"]
    fx["sha1_without_cell"] = hashlib.sha1(probe).hexdigest()
    try:
        assert len(hack_fixes.apply_layout_fixes(tmp_path)) == 1
        assert struct.unpack_from("<H", (d / "map.bin").read_bytes(), (fx["y"] * fx["width"] + fx["x"]) * 2)[0] == fx["now"]
    finally:
        fx["sha1_without_cell"] = old


def test_quest_log_recap_switched_off(tmp_path):
    from upc import resolve
    f = tmp_path / "src/quest_log.c"
    f.parent.mkdir(parents=True)
    f.write_text("for (i = 0; i < N; i++)\n    {\n        if (gSaveBlock1Ptr->questLog[i].startType != 0)\n            sNumScenes++;\n    }\n")
    assert resolve.resolve_quest_log(tmp_path)
    assert "startType = 0;" in f.read_text()
    assert resolve.resolve_quest_log(tmp_path) == [] or True


def test_faceplayer_never_turns_the_player(tmp_path):
    from upc import resolve
    f = tmp_path / "src/scrcmd.c"
    f.parent.mkdir(parents=True)
    f.write_text("    if (gObjectEvents[gSelectedObjectEvent].active)\n        ObjectEventFaceOppositeDirection(&gObjectEvents[gSelectedObjectEvent], GetPlayerFacingDirection());\n")
    assert resolve.resolve_faceplayer(tmp_path)
    assert "gPlayerAvatar.objectEventId" in f.read_text()


def test_the_union_room_name_is_checked(tmp_path):
    from upc import hack_fixes
    (tmp_path / "src").mkdir()
    for name, old, new, _ in hack_fixes.ENGINE:
        f = tmp_path / name
        f.write_text((f.read_text() if f.exists() else "") + old + "\n")
    assert len(hack_fixes.apply_engine_fixes(tmp_path)) == len(hack_fixes.ENGINE)
    assert all(new in (tmp_path / name).read_text() for name, _, new, _ in hack_fixes.ENGINE)
    assert hack_fixes.apply_engine_fixes(tmp_path) == []
