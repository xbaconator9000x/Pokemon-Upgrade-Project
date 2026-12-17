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
