from upc import speech


def test_frame_matches_firered_layout():
    s = speech._frame(speech._in_menu)
    assert "(bg, 0, left - 2, top - 1, 1, 1)" in s and "(bg, 2, left, top - 1, width, 1)" in s
    assert "(bg, BG_TILE_V_FLIP(4), left + width + 1, top + 4, 1, 1)" in s and s.count("\n") == 26
    b = speech._frame(speech._in_battle)
    assert "(0, BG_TILE_V_FLIP(0x30 + 13), 2 + width + 1, 17, 1, 1, 7)" in b


def test_body_replaces_one_function():
    t = "void A(void)\n{\n    x();\n}\n\nvoid B(void)\n{\n    y();\n}\n"
    assert speech._body(t, "void A(void)", "    z();\n") == "void A(void)\n{\n    z();\n}\n\nvoid B(void)\n{\n    y();\n}\n"
    assert speech._body(t, "void C(void)", "") is None


def test_window_frames_come_from_the_games_routine(tmp_path):
    import struct
    (tmp_path / "graphics/text_window").mkdir(parents=True)
    (tmp_path / "graphics/text_window/1.png").write_bytes(b"")
    # ldr r1, [pc] ; lsls r0, #3 ; adds r0, r1 ; bx lr ; table
    code = struct.pack("<4HI", 0x4901, 0x00C0, 0x1840, 0x4770, 0x0800000C)
    table = b"".join(struct.pack("<II", 0x08000100 + 0x120 * i, 0x08000060) for i in range(10))
    hack = (code + table).ljust(0x100, b"\1") + b"".join(bytes([i * 17]) * 0x120 for i in range(10)) + bytes(64)
    assert speech.window_frames(hack, "                0x08000000                GetUserWindowGraphics\n", tmp_path) == ["window frames: the hack's own, all ten"]
    from upc.export_tilesets import png_to_tiles
    assert png_to_tiles((tmp_path / "graphics/text_window/3.png").read_bytes()) == bytes([34]) * 0x120
