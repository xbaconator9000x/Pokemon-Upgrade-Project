"""The choices of an upgrade: one list for the command line and the app."""
import json
from pathlib import Path

import pytest

from upc import options, port, settings


def test_list_is_sound():
    keys = [o["key"] for s in options.SECTIONS for o in s["options"]]
    assert len(keys) == len(set(keys)) == len(options.OPTIONS)
    for o in options.OPTIONS.values():
        assert "choices" in o or "many" in o or o.get("text")
        if "choices" in o:
            assert len({str(c["value"]) for c in o["choices"]}) == len(o["choices"]) >= 2
            assert "set" not in o["choices"][0], o["key"]                 # nothing chosen, nothing changed
            assert all(c["help"].endswith(".") for c in o["choices"])
    json.dumps(options.SECTIONS)


def test_choices():
    assert options.port_arguments({"keep_cries": "engine", "add_gens": "4,mega", "add_species": "Persian, Lucario"}) == {
        "keep_cries": True, "include_gens": "4", "include_forms": "mega", "include_species": "Persian,Lucario"}
    assert options.switches({"day_night": "played"}) == {"OW_ENABLE_DNS": "TRUE", "OW_USE_FAKE_RTC": "TRUE"}
    for bad in ({"day_night": "noon"}, {"nothing": 1}, {"add_gens": "12"}):
        with pytest.raises(options.OptionError):
            options.check(bad)


def tree(tmp_path):
    c = tmp_path / "include/config"
    c.mkdir(parents=True)
    (c / "battle.h").write_text("#define B_CRIT_CHANCE   GEN_LATEST // why\n#define B_SCALED_EXP GEN_LATEST\n#define B_BOX (1)\n// Interface settings\n#define B_LAST_USED_BALL TRUE\n")
    (c / "overworld.h").write_text("#define OW_ENABLE_DNS  FALSE // night\n#define OW_USE_FAKE_RTC FALSE\n")
    (tmp_path / "include/constants").mkdir()
    (tmp_path / "include/constants/pokemon.h").write_text("#define SHINY_ODDS 2 // of 65536\n")
    s = tmp_path / "src"
    s.mkdir()
    (s / "battle_util.c").write_text("{\n    return TRUE; // upc: Exp. Share on the whole party, always\n}\n")
    (s / "battle_script_commands.c").write_text("a;\n   if (holdEffect == HOLD_EFFECT_EXP_SHARE) // upc: held Exp. Share bonus: x\n      more;\nb;\n")
    return tmp_path


def test_apply(tmp_path):
    t = tree(tmp_path)
    options.apply(t, {"rules": "gba", "day_night": "clock", "exp_share": "held", "shiny_odds": 128}, {"B_LAST_USED_BALL": "FALSE", "B_BOX": "2"})
    b, o = (t / "include/config/battle.h").read_text(), (t / "include/config/overworld.h").read_text()
    assert "#define B_CRIT_CHANCE   GEN_3 // why" in b and "B_SCALED_EXP GEN_LATEST" in b and "B_LAST_USED_BALL FALSE" in b and "B_BOX 2\n" in b
    assert "OW_ENABLE_DNS  TRUE // night" in o and "OW_USE_FAKE_RTC FALSE" in o
    assert "return FALSE; //" in (t / "src/battle_util.c").read_text() and (t / "src/battle_script_commands.c").read_text() == "a;\nb;\n"
    assert "SHINY_ODDS 128 //" in (t / "include/constants/pokemon.h").read_text()
    for bad in ({"NO_SUCH": "TRUE"}, {"B_BOX": "1\n#error"}):
        with pytest.raises(options.OptionError):
            options.apply(t, {}, bad)


def test_every_switch_is_in_the_engine():
    engine = sorted(Path.home().glob(".cache/upc/pokeemerald-expansion-*/include/config"))
    if not engine:
        pytest.skip("needs the engine")
    import re
    text = "".join(f.read_text() for f in engine[0].glob("*.h"))
    for o in options.OPTIONS.values():
        for c in o.get("choices", ()):
            for n in c.get("set", {}):
                assert n[0] == "@" or re.search(rf"^#define[ \t]+{n}[ \t]", text, re.M), n


def test_a_wrong_option_stops_the_port(tmp_path, capsys):
    assert port.run_easy("none.gba", str(tmp_path / "o"), choices={"day_night": "noon"}) == 2
    assert "day_night" in capsys.readouterr().err


def test_saved(tmp_path):
    f = tmp_path / "s.json"
    settings.save({**settings.load(f), "options": {"followers": "on"}}, f)
    assert settings.load(f)["options"] == {"followers": "on"} and settings.DEFAULTS["options"] == {}


def test_a_style_is_its_choices_and_those_beside_it_win():
    style = options.STYLES[0]
    assert options.check({"style": style["value"]}) == style["choices"]                       # each one is a real option and a real choice
    assert all(options.OPTIONS[k]["choices"][0]["value"] != v for k, v in style["choices"].items())      # and not what happens anyway: the app counts on it
    assert options.check({"style": "heart_soul", "tms": "once"})["tms"] == "once"
    with pytest.raises(options.OptionError):
        options.check({"style": "nope"})
