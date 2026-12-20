import argparse
import json
from upc import settings


def test_roundtrip_and_unknown(tmp_path):
    f = tmp_path / "s.json"
    s = settings.load(f)
    assert s["modernise"] and s["shiny_odds"] == 16
    s["keep"] = ["B_X"]; s["shiny_odds"] = 8
    settings.save(s, f)
    assert settings.load(f)["shiny_odds"] == 8
    f.write_text(json.dumps({"nope": 1}))
    try:
        settings.load(f)
        assert False
    except ValueError:
        pass


def test_apply_keeps_cli_wins():
    a = argparse.Namespace(modernise=False, keep=["A"], keep_intro=False, shiny_odds=16, keep_cries=False, keep_all_species=False, dev=False)
    settings.apply_to_port_args(a, {**settings.DEFAULTS, "keep": ["B"], "shiny_odds": 8, "keep_intro": True})
    assert a.modernise and a.keep == ["A", "B"] and a.shiny_odds == 8 and a.keep_intro
    b = argparse.Namespace(modernise=True, keep=None, keep_intro=False, shiny_odds=4, keep_cries=False, keep_all_species=False, dev=False)
    settings.apply_to_port_args(b, {**settings.DEFAULTS, "shiny_odds": 8})
    assert b.shiny_odds == 4
