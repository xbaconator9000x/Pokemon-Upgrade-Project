from upc import long_texts as lt


def tree(tmp_path, use):
    d = tmp_path / "data/maps/A"
    d.mkdir(parents=True)
    (tmp_path / "data/scripts").mkdir()
    page = '\t.string "' + "a" * 200 + '\\\\n"\n\t.string "' + "b" * 200 + '\\\\p"\n'
    page = page.replace("\\\\", "\\")
    (d / "scripts.inc").write_text(f"A_S::\n{use}\tend\n\nA_T::\n{page * 5}\t.string \"end$\"\n")
    return d / "scripts.inc"


def test_a_long_sign_is_shown_in_parts(tmp_path):
    f = tree(tmp_path, "\tsetspeaker Who\n\tmsgbox A_T, MSGBOX_SIGN\n")
    rep = lt.apply(tmp_path)
    t = f.read_text()
    assert rep["split"] == ["A_T"] and rep["left"] == []
    assert t.index("lockall") < t.index("message A_T_Page1") < t.index("message A_T_Page2") < t.index("msgbox A_T, MSGBOX_SIGN")
    assert t.count("setspeaker Who") == 3 and t.count('\\p$"') == 2
    for m in lt.LABEL.finditer(t):
        assert sum(map(lt.length, m[3].splitlines())) <= lt.ROOM
    assert lt.apply(tmp_path)["split"] == []


def test_a_short_text_stays(tmp_path):
    d = tmp_path / "data/maps/A"
    d.mkdir(parents=True)
    (d / "scripts.inc").write_text('A_T::\n\t.string "Hi$"\n')
    assert lt.apply(tmp_path)["split"] == [] and (d / "scripts.inc").read_text() == 'A_T::\n\t.string "Hi$"\n'
