from upc import resolve_strings as rs, text

MAP = "                0x0000000008000010                gText_Save\n                0x0000000008000030                gText_Other\n"


def _rom(a: str, b: str) -> bytes:
    r = bytearray(b"\x00" * 0x10 + b"\xff" * 0x100)
    r[0x10:0x10 + len(text.encode(a))] = text.encode(a)
    r[0x30:0x30 + len(text.encode(b))] = text.encode(b)
    return bytes(r)


def test_changed_strings_reports_only_real_differences():
    base, hack = _rom("Would you like to save?", "KEEP"), _rom("Save your game?", "KEEP")
    ch = rs.changed_strings(hack, base, MAP)
    assert [(c["name"], c["old"], c["new"]) for c in ch] == [("gText_Save", "Would you like to save?", "Save your game?")]
    assert rs.changed_strings(base, base, MAP) == []


def test_apply_rewrites_only_the_original_wording(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "src/a.c").write_text('const u8 gText_Save[] = _("Would you like to save?");\nconst u8 gText_Keep[] = _("custom");\n')
    ch = [{"name": "gText_Save", "old": "Would you like to save?", "new": "Save your game?"},
          {"name": "gText_Keep", "old": "original", "new": "changed"}]
    rep = rs.apply(tmp_path, ch)
    assert rep["written"] == ["gText_Save"] and rep["kept"] == ["gText_Keep"]
    assert '_("Save your game?")' in (tmp_path / "src/a.c").read_text() and '_("custom")' in (tmp_path / "src/a.c").read_text()
    assert rs.apply(tmp_path, ch)["written"] == []  # second run: the text is already the hack's, so it is "kept"


def test_inc_text_block_is_rewritten_with_line_splits(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "data/text").mkdir(parents=True)
    f = tmp_path / "data/text/save.inc"
    f.write_text('gText_Confirm::\n\t.string "Would you like to save the game?$"\n\ngText_Over::\n\t.string "There is already a file.\\n"\n\t.string "Okay?$"\n')
    ch = [{"name": "gText_WouldSave", "old": "Would you like to save the game?", "new": "Save your game?"},
          {"name": "gText_Over", "old": "There is already a file.\\nOkay?", "new": "A save exists.\\nOverwrite?"}]
    rep = rs.apply(tmp_path, ch)
    assert sorted(rep["written"]) == ["gText_Over", "gText_WouldSave (by text)"]
    out = f.read_text()
    assert '.string "Save your game?$"' in out
    assert '.string "A save exists.\\n"\n\t.string "Overwrite?$"' in out


def test_repeated_wording_is_rewritten_everywhere_when_the_hack_agrees(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "src/m.c").write_text('static const u8 sA[] = _("OPTION");\nstatic const u8 sB[] = _("OPTION");\n')
    ch = [{"name": "gText_X", "old": "OPTION", "new": "OPTIONS"}, {"name": "gText_Y", "old": "OPTION", "new": "OPTIONS"}]
    rs.apply(tmp_path, ch)
    assert (tmp_path / "src/m.c").read_text().count('_("OPTIONS")') == 2
    ch[1]["new"] = "SETTINGS"
    (tmp_path / "src/m.c").write_text('static const u8 sA[] = _("OPTION");\nstatic const u8 sB[] = _("OPTION");\n')
    rs.apply(tmp_path, ch)
    assert '_("OPTION")' in (tmp_path / "src/m.c").read_text()


def test_one_change_with_several_unrelated_matches_is_left_alone(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "src/m.c").write_text('x = COMPOUND_STRING("BLACK");\ny = COMPOUND_STRING("BLACK");\n')
    rep = rs.apply(tmp_path, [{"name": "gText_Black", "old": "BLACK", "new": "GRAY"}])
    assert rep["ambiguous"] == ["gText_Black"] and rep["written"] == []
    assert (tmp_path / "src/m.c").read_text().count('"BLACK"') == 2


def test_compound_string_and_curly_apostrophe_match(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "src/m.c").write_text("t[] = { COMPOUND_STRING(\"A POKéMON's on the hook!\") };\n")
    rep = rs.apply(tmp_path, [{"name": "gText_Hook", "old": "A POKéMON’s on the hook!", "new": "Got one!"}])
    assert rep["written"] == ["gText_Hook (by text)"] and 'COMPOUND_STRING("Got one!")' in (tmp_path / "src/m.c").read_text()


def test_title_screen_assets_follow_the_game_version():
    from upc import resolve
    rom = bytearray(0x100)
    rom[0xAC:0xB0] = b"BPGE"
    assert resolve.game_version(bytes(rom)) == "leafgreen"
    rom[0xAC:0xB0] = b"BPRE"
    assert resolve.game_version(bytes(rom)) == "firered"
    lg = resolve.title_assets("leafgreen")
    assert lg["gGraphics_TitleScreen_BoxArtMonTiles"][0].endswith("/leafgreen/box_art_mon.png")
    assert resolve.title_assets("firered")["gGraphics_TitleScreen_BoxArtMonTiles"][0].endswith("/firered/box_art_mon.png")
    assert lg["gGraphics_TitleScreen_CopyrightPressStartTiles"][0].endswith("title_screen_frlg/copyright_press_start.png")


def test_resume_music_control_code_decodes():
    src, problems = text.to_source(bytes([0xBB, 0xFC, 0x18, 0xBC, 0xFF]))
    assert problems == [] and "{RESUME_MUSIC}" in src


def test_a_label_used_for_something_else_is_not_taken():
    from upc.resolve_strings import other_use
    assert other_use("NEXT LV.", " Confirm") and other_use("INFO", "4") and other_use("NORMAL", "The Fragrance of Dark Coffee")
    assert not other_use("CLOSE BAG", "Exit") and not other_use("MONEY", "Wallet") and not other_use("Not so bad", "\u2026")
