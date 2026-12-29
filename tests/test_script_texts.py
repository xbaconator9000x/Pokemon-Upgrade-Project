"""What the original's shared scripts say, in the hack's words."""
from pathlib import Path

from upc import resolve_strings as rs




def test_put_by_label_and_by_words(tmp_path):
    (tmp_path / "data/text").mkdir(parents=True)
    (tmp_path / "data/scripts").mkdir()
    f = tmp_path / "data/scripts/flavor.inc"
    f.write_text('Text_Shelf::\n\t.string "Crammed full of\\n"\n\t.string "POKéMON books.$"\n\nOther_Label:\n\t.string "Crammed full of POKéMON\\n"\n\t.string "books.$"\n\n'
                 'Text_Sign::\n\t.string "Something else$"\n')
    changed = [{"name": "Text_Shelf", "old": "Crammed full of\\nPOKéMON books.", "new": "Crammed full of\\nPokémon books."},
               {"name": "Text_Sign", "old": "A sign", "new": "A new sign"}]
    assert rs.apply_scripts(tmp_path, changed) == ["Text_Shelf", "Other_Label"]
    t = f.read_text()
    assert t.count('"Pokémon books.$"') == 2 and "Something else$" in t


def test_carried_from_a_real_hack():
    import pytest
    rom, mp = Path("/home/claude/rom"), Path.home() / ".cache/upc/pokefirered/pokefirered.map"
    if not (rom / "jj_official_v12.gba").exists() or not mp.exists():
        pytest.skip("needs the ROMs")
    c = {x["name"]: x["new"] for x in rs.script_texts((rom / "jj_official_v12.gba").read_bytes(), (rom / "fr10.gba").read_bytes(), mp.read_text())}
    assert c["Text_PlayedPokeFlute"].startswith("James played")


def test_spelling_is_learnt_and_used(tmp_path):
    told = [{"name": f"Text_{i}", "old": "The POKéMON of a TRAINER", "new": "The Pokémon of a Trainer"} for i in range(9)] + \
           [{"name": "Text_x", "old": "BAG and all", "new": "Something quite different"}]
    words = rs.spelling(told)
    assert words == {"POKéMON": "Pokémon", "TRAINER": "Trainer"}
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "data/text").mkdir(parents=True)
    c = tmp_path / "src/strings.c"
    c.write_text('const u8 a[] = _("Release a POKéMON\\nand {STR_VAR_1}!");\nconst u8 b[] = _("POKéMON");\nconst u8 d[] = _("BATTLE POKéMON");\n')
    names = tmp_path / "src/data/items.h"
    names.write_text('_("TRAINER X")')
    inc = tmp_path / "data/text/a.inc"
    inc.write_text('A::\n\t.string "Hello, POKéMON\\n"\n\t.string "TRAINER!$"\n')
    assert rs.respell(tmp_path, words, {rs._loose("POKéMON")}) == 2
    t = c.read_text()
    assert "a Pokémon\\nand {STR_VAR_1}" in t and '_("POKéMON")' in t and '_("BATTLE POKéMON")' in t      # one the hack kept, one it never wrote
    assert names.read_text() == '_("TRAINER X")'
    assert inc.read_text().count("Trainer!$") == 1


def test_every_text_of_the_same_place_is_in_the_expansion():
    """The table is by the expansion's words: one it reworded would silently stay Emerald's."""
    from pathlib import Path

    import pytest

    from upc import resolve_strings as R
    tree = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
    if not tree.exists():
        pytest.skip("needs the expansion")
    said = {R._loose(m.group(2)) for f in (tree / "src").glob("*.c") for m in R._LITERAL.finditer(f.read_text())}
    assert not [k for k in R.SAME_PLACE if R._loose(k) not in said]


def test_lines_about_buttons_are_read():
    from upc import resolve_strings as R
    from upc.text import encode
    assert R._source(b"\xf8\x00" + encode("Exit")) == "{A_BUTTON}Exit"


def test_labels_follow_the_hack(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/a.c").write_text('const u8 gText_Cancel9[] = _("CANCEL");\nconst u8 gText_Fly[] = _("FLY");\n')
    assert rs.respell(tmp_path, {}, {"CANCEL"}, label={"CANCEL": "Cancel"}) == 1
    assert (tmp_path / "src/a.c").read_text() == 'const u8 gText_Cancel9[] = _("Cancel");\nconst u8 gText_Fly[] = _("FLY");\n'
