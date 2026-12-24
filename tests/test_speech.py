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
