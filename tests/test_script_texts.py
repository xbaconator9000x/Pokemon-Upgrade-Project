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
    rom, mp = Path("/home/claude/rom"), Path("/root/.cache/upc/pokefirered/pokefirered.map")
    if not (rom / "jj_official_v12.gba").exists() or not mp.exists():
        pytest.skip("needs the ROMs")
    c = {x["name"]: x["new"] for x in rs.script_texts((rom / "jj_official_v12.gba").read_bytes(), (rom / "fr10.gba").read_bytes(), mp.read_text())}
    assert c["Text_PlayedPokeFlute"].startswith("James played")
