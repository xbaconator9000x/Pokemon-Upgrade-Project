"""The play rules from Heart and Soul: what they hook into, what they find out about a game, and that their words fit the screen."""
import re
from pathlib import Path

import pytest

from upc import options, play_rules as p

ENGINE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
engine = pytest.mark.skipif(not (ENGINE / "src/pokemon.c").exists(), reason="the engine isn't downloaded")


@engine
def test_every_hook_finds_its_place():
    r = p.apply(ENGINE, dry_run=True)
    assert r["failed"] == []
    assert not (ENGINE / "src/upc_play_rules.c").exists()


@engine
def test_caps_of_firered():
    caps, said = p.level_caps(ENGINE, p._scripts(ENGINE))
    assert caps[0] == [14, 21, 24, 29, 43, 43, 47, 50, 63] and caps[1][0] == 12 and "8 gym leaders" in said


def test_a_hook_that_does_not_fit_is_said(tmp_path):
    (tmp_path / "src").mkdir()
    f = tmp_path / "src/a.c"
    f.write_text('#include "global.h"\nint a;\nint b;\n')
    e = p.Edits(tmp_path, False)
    e.file("src/a.c", ("one", "int a;", "int c;"), ("two", "int z;", "int y;"))
    assert e.done == 1 and e.failed == ["two (src/a.c: 0 places instead of 1)"]
    assert f.read_text() == '#include "global.h"\n#include "upc_play_rules.h"\nint c;\nint b;\n'


PARTY = """=== TRAINER_ROCKY ===
Name: ROCKY
Class: Leader

SPECIES_ONIX
Level: 12

SPECIES_GEODUDE
Level: 10

=== TRAINER_KID ===
Name: KID
Class: Youngster

SPECIES_RATTATA
Level: 40
"""


def test_leaders_are_found_from_the_badge_back():
    s = """Gym_Rocky::
	trainerbattle_single TRAINER_ROCKY, A, B, Gym_Won
	end
Gym_Kid::
	trainerbattle_single TRAINER_KID, A, B
	end
Gym_Won::
	msgbox C
	goto Gym_Badge
Gym_Badge::
	setflag FLAG_BADGE01_GET
	end
"""
    assert p.leaders([s], p.teams(PARTY)) == {1: [12, 10]}


def test_who_is_given_away():
    lab = "Lab::\n\tsetvar VAR_TEMP_2, SPECIES_MEW\n\tend\nLab2::\n\tgivemon 0x4002, 5\n\tend\n"
    shop = "Shop::\n\tgivemon SPECIES_EEVEE, 25\n\tend\n"
    table = "#define A_STARTER (IS_FRLG ? SPECIES_BULBASAUR : SPECIES_TREECKO)\nstatic const u16 sStarterMon[3] =\n{\n    A_STARTER,\n    SPECIES_PICHU,\n};\n"
    assert p.given([shop, lab], table) == ["SPECIES_TREECKO", "SPECIES_PICHU", "SPECIES_MEW", "SPECIES_EEVEE"]
    assert p.asked_for(["a:\n\tcheckitem ITEM_TEA\n\tremoveitem ITEM_TEA\n\tcheckitem ITEM_NONE\n"]) == ["ITEM_TEA"]


def test_only_scripts_that_can_be_reached(tmp_path):
    m = tmp_path / "data/maps/Town_Frlg"
    m.mkdir(parents=True)
    (tmp_path / "data/scripts").mkdir()
    (m / "map.json").write_text('{"object_events": [{"script": "Town_Man"}]}')
    (m / "scripts.inc").write_text("Town_Man::\n\tcall Town_Gift\n\tend\n\nTown_Old::\n\tgivemon SPECIES_MEW, 5\n\tend\n\nTown_Gift::\n\tnop\nTown_Gift2::\n\tgivemon SPECIES_ABRA, 5\n\treturn\n")
    assert p.given(p._scripts(tmp_path), "") == ["SPECIES_ABRA"]


MENU = (p.DATA / "upc_play_rules_menu.c").read_text()


@engine
def test_words_fit_the_screen():
    fonts, chars = (ENGINE / "src/fonts.c").read_text(), (ENGINE / "charmap.txt").read_text()
    at = fonts.index("gFontNormalLatinGlyphWidths[] = {") + 33
    widths = [int(x) for x in re.findall(r"\d+", fonts[at:fonts.index("};", at)])]
    code = {"'": 0xB4}
    for m in re.finditer(r"^'(.)'\s*=\s*([0-9A-F]{2})\s*$", chars, re.M):
        code.setdefault(m[1], int(m[2], 16))

    def width(s):
        return sum(widths[code[c]] for c in s.replace("\\'", "'"))
    lines = [x for m in re.finditer(r'COMPOUND_STRING\("([^"{]*)"\)', MENU) for x in [m[1].split("\\n")]]
    assert len(lines) > 150
    assert [x for x in lines if len(x) > 2 or any(width(y) > 198 for y in x)] == []
    theirs = Path.home() / ".cache/upc/pokefirered/src/text.c"            # a game with FireRed's letters has the screen in those, and they are wider
    if theirs.exists():
        at = (f := theirs.read_text()).index("sFontNormalLatinGlyphWidths[]")
        frlg = [int(x) for x in re.findall(r"\d+", f[f.index("{", at):f.index("};", at)])]
        assert [y for x in lines for y in x if sum(frlg[code[c]] for c in y.replace("\\'", "'")) > 200] == []
    assert [m[1] for m in re.finditer(r'\.name\s*= COMPOUND_STRING\("([^"]*)"\)', MENU) if width(m[1]) > 94] == []


def test_nothing_chosen_is_the_plain_game():
    """An old save, or one converted from the original, has zeros there."""
    body = (p.DATA / "challenge_settings.h.txt").read_text()
    assert sum(int(n) for n in re.findall(r"u32 \w+:(\d+);", body)) == 64
    assert sum(int(n) for n in re.findall(r"u16 tx_Mode_\w+:(\d+);", body)) == 12
    assert "tx_Challenges_OneTypeChallenge:5;   // 0 = off" in body and "tx_Features_ShinyChance:3;  // 0 = the game's" in body
    assert "sEqualizerValues[] = {0," in (c := (p.DATA / "upc_play_rules.c").read_text()) and "sExpensiveMultipliers[] = {1," in c


def test_credit():
    for f in p.DATA.glob("*.c"):
        assert "Pokemon Heart and Soul" in f.read_text()[:400] and "TheXaman" in f.read_text()[:600]


def test_option():
    assert options.switches({"play_rules": "on"}) == {"@play_rules": "on"} and options.switches({"play_rules": "off"}) == {}


def test_leaders_by_name_when_scripts_pick_the_trainer():
    from upc import play_rules
    text = "".join(f"=== TRAINER_{n}_{d} ===\nName: {n}\nClass: Leader Frlg\n\nSPECIES_ABRA\nLevel: {lv + up}\n\n"
                   for n, lv in zip("ABCDEFGH", range(10, 90, 10)) for d, up in (("EASY", 0), ("HARD", 3), ("AGAIN", 40)))
    text += "=== TRAINER_X ===\nName: X\nClass: Magma Leader\n\nSPECIES_ABRA\nLevel: 99\n\n"
    assert [max(x) for x in play_rules.by_class(play_rules.teams(text))] == [13, 23, 33, 43, 53, 63, 73, 83]


def test_rayquaza_film_is_left_out_only_where_nothing_plays_it(tmp_path):
    from upc import prune_tables
    (tmp_path / "src").mkdir()
    m = tmp_path / "data/maps/UpcMap1_1"
    m.mkdir(parents=True)
    src = '#include "global.h"\n\nvoid DoRayquazaScene(u8 animId, bool8 endEarly, MainCallback exitCallback)\n{\n    x();\n}\n'
    (tmp_path / "src/rayquaza_scene.c").write_text(src)
    (m / "scripts.inc").write_text("\tspecial Script_DoRayquazaScene\n")
    assert not prune_tables.rayquaza(tmp_path)
    (m / "scripts.inc").write_text("\tend\n")
    assert prune_tables.rayquaza(tmp_path) and not prune_tables.rayquaza(tmp_path)
    assert "SetMainCallback2(exitCallback);\n        return;" in (tmp_path / "src/rayquaza_scene.c").read_text()


def test_leaders_the_engine_left_behind_do_not_count(tmp_path):
    """Ghost Grey: FireRed's are its own, and Emerald's names have a team of level 5"""
    who = {"BROCK": 14, "MISTY": 21, "ERIKA": 29, "BRAWLY": 5, "WATTSON": 5, "NORMAN": 5, "WINONA": 5, "WALLACE": 5, "FLANNERY": 5}
    party = p.teams("".join(f"=== TRAINER_LEADER_{n} ===\nName: {n}\nClass: Leader\n\nSPECIES_ABRA\nLevel: {lv}\n\n" for n, lv in who.items()))
    assert [max(x) for x in p.by_class(party)] == [14, 21, 29]
