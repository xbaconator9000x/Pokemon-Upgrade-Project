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
