"""Species, move and item export tests: synthetic expansion tree, synthetic ROM readers (no ROM needed)."""
from pathlib import Path

import pytest

from upc import export_species as es
from upc import firered
from upc.export import TABLES


def test_evaluate_numbers_defines_and_ternaries():
    env = {"GEN_5": 5, "GEN_8": 8, "GEN_9": 9, "P_UPDATED_EXP_YIELDS": "GEN_9", "STANDARD_FRIENDSHIP": "(P_FR >= GEN_8 ? 50 : 70)",
           "P_FR": 9, "X": 3}
    assert es.evaluate("64", env) == 64
    assert es.evaluate("(P_UPDATED_EXP_YIELDS >= GEN_5) ? 142 : 141", env) == 142
    assert es.evaluate("STANDARD_FRIENDSHIP", env) == 50
    assert es.evaluate("(X == 1 || X >= GEN_5) ? 1 : 2", env) == 2
    assert es.evaluate("(X == 3 && P_FR == 9) ? 1 : 2", env) == 1
    assert es.evaluate("PERCENT_FEMALE(12.5)", env) == 31
    assert es.evaluate("PERCENT_FEMALE(100)", env) == 254
    assert es.evaluate("SOMETHING_UNKNOWN", env) is None


STOCK_SPECIES = """\
#if P_FAMILY_BULBASAUR
    [SPECIES_BULBASAUR] =
    {
        .baseHP        = 45,
        .baseAttack    = 49,
        .baseDefense   = 49,
        .baseSpeed     = 45,
        .baseSpAttack  = 65,
        .baseSpDefense = 65,
        .types = MON_TYPES(TYPE_GRASS, TYPE_POISON),
        .catchRate = 45,
        .expYield = (P_UPDATED_EXP_YIELDS >= GEN_5) ? 64 : 64,
        .evYield_SpAttack = 1,
        .genderRatio = PERCENT_FEMALE(12.5),
        .eggCycles = 20,
        .friendship = STANDARD_FRIENDSHIP,
        .growthRate = GROWTH_MEDIUM_SLOW,
        .eggGroups = MON_EGG_GROUPS(EGG_GROUP_MONSTER, EGG_GROUP_GRASS),
        .abilities = { ABILITY_OVERGROW, ABILITY_NONE, ABILITY_CHLOROPHYLL },
        .speciesName = _("Bulbasaur"),
    },
#endif
"""


def make_tree(tmp_path: Path) -> Path:
    (tmp_path / "src/data/pokemon/species_info").mkdir(parents=True)
    (tmp_path / "src/data/pokemon/species_info/gen_1_families.h").write_text(STOCK_SPECIES)
    c = tmp_path / "include/config"
    c.mkdir(parents=True)
    (c / "pokemon.h").write_text("#define P_UPDATED_EXP_YIELDS GEN_9\n")
    k = tmp_path / "include/constants"
    k.mkdir(parents=True)
    (k / "pokemon.h").write_text("#define STANDARD_FRIENDSHIP 50\nenum { GEN_1 = 1, GEN_5 = 5, GEN_9 = 9 };\n")
    return tmp_path


def rom_species(**kw):
    s = {"id": 1, "name": "BULBASAUR", "hp": 45, "attack": 49, "defense": 49, "speed": 45, "sp_attack": 65, "sp_defense": 65,
         "type1": 12, "type2": 3, "catch_rate": 45, "exp_yield": 64, "ev_yield": 1 << 8, "gender_ratio": 31, "egg_cycles": 20,
         "friendship": 50, "growth_rate": 3, "egg_group1": 1, "egg_group2": 7, "ability1": 65, "ability2": 0}
    s.update(kw)
    return s


@pytest.fixture
def fake_rom(monkeypatch):
    def install(species):
        monkeypatch.setattr(firered, "read_species", lambda rom: species)
    return install


def test_identical_values_report_no_differences_and_change_nothing(tmp_path, fake_rom):
    tree = make_tree(tmp_path)
    fake_rom([rom_species()])
    rep = es.export_species(None, tree)
    assert rep["difference_counts"] == {} and rep["species_matched"] == 1
    text = (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    assert es.evaluate("STANDARD_FRIENDSHIP", es.config_values(tree)) == 50 and "        .friendship = 50,\n" in text      # the number, not what a config makes of it
    assert "        .expYield = 64,\n" in text and "        .baseHP        = 45,\n" in text


def test_hack_values_override_and_dry_run_only_reports(tmp_path, fake_rom):
    tree = make_tree(tmp_path)
    f = tree / "src/data/pokemon/species_info/gen_1_families.h"
    fake_rom([rom_species(hp=100, type1=10, type2=10, ev_yield=(2 << 0) | (1 << 6), egg_group2=1, ability2=22, gender_ratio=255,
                          catch_rate=3, friendship=70)])
    rep = es.export_species(None, tree, dry_run=True)
    assert f.read_text() == STOCK_SPECIES
    assert set(rep["difference_counts"]) >= {"baseHP", "types", "evYield_HP", "evYield_SpAttack", "eggGroups", "abilities", "genderRatio", "catchRate", "friendship"}
    rep = es.export_species(None, tree)
    t = f.read_text()
    assert ".baseHP        = 100," in t or ".baseHP = 100," in t.replace("  ", " ")
    assert ".types = MON_TYPES(TYPE_FIRE)," in t
    assert ".eggGroups = MON_EGG_GROUPS(EGG_GROUP_MONSTER, EGG_GROUP_MONSTER)," in t
    assert ".abilities = { ABILITY_OVERGROW, ABILITY_INTIMIDATE, ABILITY_CHLOROPHYLL }," in t  # hidden slot kept
    assert ".genderRatio = MON_GENDERLESS," in t and ".catchRate = 3," in t and ".friendship = 70," in t
    assert ".evYield_SpAttack = 0," in t and ".evYield_HP = 2," in t and ".evYield_Speed = 1," in t
    assert ".speciesName = _(\"Bulbasaur\")" in t  # names are not exported
    # second run: nothing left to change
    before = t
    es.export_species(None, tree)
    assert f.read_text() == before


def test_species_without_name_or_block_are_listed(tmp_path, fake_rom):
    tree = make_tree(tmp_path)
    fake_rom([rom_species(), rom_species(id=4, name="CHARMANDER")])
    rep = es.export_species(None, tree)
    assert rep["not_in_tree"] == ["SPECIES_CHARMANDER"]


STOCK_MOVES = """\
    [MOVE_TACKLE] =
    {
        .name = COMPOUND_STRING("Tackle"),
        .power = B_UPDATED_MOVE_DATA >= GEN_7 ? 40 : 35,
        .type = TYPE_NORMAL,
        .accuracy = 100,
        .pp = 35,
        .priority = 0,
    },
"""


def test_moves(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    (tree / "src/data/moves_info.h").write_text(STOCK_MOVES)
    (tree / "include/config/battle.h").write_text("#define B_UPDATED_MOVE_DATA GEN_9\n")
    tackle = int(next(k for k, v in TABLES["moves"].items() if v == "MOVE_TACKLE"))
    mv = {"id": tackle, "power": 35, "type": 0, "accuracy": 95, "pp": 35, "priority": 0}
    monkeypatch.setattr(firered, "read_moves", lambda rom, *a: [mv])
    rep = es.export_moves(None, tree)
    assert rep["difference_counts"] == {"accuracy": 1, "power": 1}
    t = (tree / "src/data/moves_info.h").read_text()
    assert ".power = 35," in t and ".accuracy = 95," in t and ".pp = 35," in t


def test_items(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    (tree / "src/data").mkdir(exist_ok=True)
    (tree / "src/data/items.h").write_text("    [ITEM_POTION] =\n    {\n        .name = ITEM_NAME(\"Potion\"),\n        .price = (I_PRICE >= GEN_7) ? 200 : 300,\n    },\n")
    (tree / "include/config/item.h").write_text("#define I_PRICE GEN_9\n")
    potion = int(next(k for k, v in TABLES["items"].items() if v == "ITEM_POTION"))
    monkeypatch.setattr(firered, "read_items", lambda rom, *a: [{"id": potion, "price": 300}])
    rep = es.export_items(None, tree)
    assert rep["difference_counts"] == {"price": 1}
    assert ".price = 300," in (tree / "src/data/items.h").read_text()


def test_nested_fields_are_not_touched(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    nested = "        .additionalEffects = ADDITIONAL_EFFECTS({\n            .moveEffect = X,\n            .accuracy = 100,\n        }),\n    },\n"
    (tree / "src/data/moves_info.h").write_text(STOCK_MOVES.replace("    },\n", nested))
    (tree / "include/config/battle.h").write_text("#define B_UPDATED_MOVE_DATA GEN_9\n")
    tackle = int(next(k for k, v in TABLES["moves"].items() if v == "MOVE_TACKLE"))
    monkeypatch.setattr(firered, "read_moves", lambda rom, *a: [{"id": tackle, "power": 35, "type": 0, "accuracy": 95, "pp": 35, "priority": 0}])
    es.export_moves(None, tree)
    t = (tree / "src/data/moves_info.h").read_text()
    assert "            .accuracy = 100," in t and "        .accuracy = 95," in t


def test_second_export_is_a_no_op_for_a_ternary_ev_line(tmp_path, fake_rom):
    tree = make_tree(tmp_path)
    f = tree / "src/data/pokemon/species_info/gen_1_families.h"
    f.write_text(STOCK_SPECIES.replace(".evYield_SpAttack = 1,", ".evYield_SpAttack = (P_UPDATED_EXP_YIELDS >= GEN_8) ? 1 : 2,"))
    fake_rom([rom_species(ev_yield=3 << 8)])
    es.export_species(None, tree)
    t = f.read_text()
    assert t.count(".evYield_SpAttack") == 1 and ".evYield_SpAttack = 3," in t
    assert es.export_species(None, tree, dry_run=True)["difference_counts"] == {}


def test_old_names_resolve_through_constant_aliases(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    (tree / "include/constants/moves.h").write_text("enum {\n    MOVE_FEINT_ATTACK = 1,\n    MOVE_FAINT_ATTACK = MOVE_FEINT_ATTACK, // Pre-Gen VI name\n};\n")
    assert es.aliases(tree, "moves.h", "MOVE_") == {"MOVE_FAINT_ATTACK": "MOVE_FEINT_ATTACK"}
    assert es.aliases(tree, "missing.h", "X_") == {}


def test_move_target_and_flags(tmp_path):
    tree = make_tree(tmp_path)
    (tree / "src/data").mkdir(parents=True, exist_ok=True)
    (tree / "src/data/moves_info.h").write_text(
        "    [MOVE_POUND] =\n    {\n        .power = 40,\n        .type = TYPE_NORMAL,\n        .accuracy = 100,\n        .pp = 35,\n        .priority = 0,\n"
        "        .target = TARGET_OPPONENT,\n        .makesContact = TRUE,\n        .ignoresProtect = B_UPDATED_MOVE_FLAGS >= GEN_6,\n    },\n")
    (tree / "include/constants/moves.h").write_text("")
    (tree / "include/constants/items.h").write_text("")
    (tree / "include/constants/species.h").write_text("")
    pound = {"id": 1, "power": 40, "type": 0, "accuracy": 100, "pp": 35, "priority": 0, "target": 8, "flags": 2 | 4}
    import upc.firered as fr
    orig = fr.read_moves
    fr.read_moves = lambda rom, *a: [pound]
    try:
        rep = es.export_moves(None, tree, dry_run=True)
        assert rep["difference_counts"] == {"target": 1, "makesContact": 1, "magicCoatAffected": 1, "mirrorMoveBanned": 1} or \
            set(rep["difference_counts"]) >= {"target", "makesContact"}
        es.export_moves(None, tree)
        t = (tree / "src/data/moves_info.h").read_text()
        assert ".target = TARGET_BOTH" in t and ".makesContact" not in t and ".magicCoatAffected = TRUE" in t and ".mirrorMoveBanned = TRUE" in t
        assert es.export_moves(None, tree, dry_run=True)["difference_counts"] == {}
    finally:
        fr.read_moves = orig


def test_delta_mode_writes_only_what_the_hack_changed(tmp_path, monkeypatch):
    """Emerald: the vanilla ROM as `base` writes nothing; a hack writes only the fields it changed."""
    tree = make_tree(tmp_path)
    f = tree / "src/data/pokemon/species_info/gen_1_families.h"
    vanilla, hack = object(), object()
    recs = {id(vanilla): [rom_species(hp=40, friendship=70)], id(hack): [rom_species(hp=40, friendship=70, attack=99)]}
    monkeypatch.setattr(firered, "read_species", lambda rom, count=None: recs[id(rom)])
    es.export_species(vanilla, tree, base=vanilla)
    assert f.read_text() == STOCK_SPECIES  # no-op although hp and friendship differ from the tree
    rep = es.export_species(hack, tree, base=vanilla)
    t = f.read_text()
    assert rep["difference_counts"] == {"baseAttack": 1}
    import re
    assert re.search(r"\.baseAttack\s*=\s*99,", t) and re.search(r"\.baseHP\s*=\s*45,", t)
