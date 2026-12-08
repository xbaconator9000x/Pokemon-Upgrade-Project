from upc import species_names as sn


def test_norm_keeps_gender_signs_apart():
    assert sn.norm("Nidoran♀") == "nidoranf" and sn.norm("Nidoran♂") == "nidoranm"
    assert sn.norm("Mr. Mime") == sn.norm("MR MIME") == "mrmime"


def test_tree_species_prefers_base_and_alias(tmp_path):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "src/data/pokemon/species_info").mkdir(parents=True)
    (tmp_path / "include/constants/species.h").write_text(
        "    SPECIES_FOO_NORMAL = 1,\n    SPECIES_FOO = SPECIES_FOO_NORMAL,\n    SPECIES_FOO_MEGA = 2,\n")
    (tmp_path / "src/data/pokemon/species_info/gen_1.h").write_text(
        '    [SPECIES_FOO_NORMAL] =\n    {\n        .speciesName = _("Foo"),\n    },\n'
        '    [SPECIES_FOO_MEGA] =\n    {\n        .speciesName = _("Foo"),\n    },\n')
    of: dict = {}
    assert sn.tree_species(tmp_path, of)["foo"] == "SPECIES_FOO" and of["SPECIES_FOO"] == "foo"


def test_tree_names_picks_the_shortest_constant(tmp_path):
    f = tmp_path / "moves_info.h"
    f.write_text('    [MOVE_HIDDEN_POWER_FIRE] =\n    {\n        .name = COMPOUND_STRING("Hidden Power"),\n    },\n'
                 '    [MOVE_HIDDEN_POWER] =\n    {\n        .name = COMPOUND_STRING("Hidden Power"),\n    },\n')
    out = sn._tree_names([f], r"^    \[(MOVE_\w+)\]\s*=", r'\.name\s*=\s*COMPOUND_STRING\("([^"]*)"\)', "moves")
    assert out == {"hiddenpower": "MOVE_HIDDEN_POWER"}


def test_scripts_follow_the_hack_numbering(monkeypatch):
    from types import SimpleNamespace
    from upc import export_scripts, species_names
    monkeypatch.setitem(species_names.RENUMBERED, 541, "SPECIES_TORNADUS")
    me = SimpleNamespace(values={"decoded_args": {"species": {"playmoncry": "species"}}, "categories": {"species": {"1": "SPECIES_BULBASAUR"}}},
                         ctx_hint=SimpleNamespace(setvar="species"), rep={}, _defined=lambda cat, name, v: name)
    assert export_scripts.Plan._value(me, "setvar", "value", 541) == "SPECIES_TORNADUS"
    assert export_scripts.Plan._value(me, "setvar", "value", 1) == "SPECIES_BULBASAUR"
