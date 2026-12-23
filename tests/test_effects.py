"""Move effect export tests: synthetic expansion tree and synthetic ROM move table (no ROM needed)."""
from upc import export_effects as ee
from upc import firered
from upc.export import TABLES
from upc.rom import Rom

ID = {v["name"]: int(k) for k, v in ee.EFFECTS["effects"].items()}
MOVE = {v: int(k) for k, v in TABLES["moves"].items()}

MOVES_INFO = """\
    [MOVE_FIRE_PUNCH] =
    {
        .name = COMPOUND_STRING("Fire Punch"),
        .effect = EFFECT_HIT,
        .power = 75,
        .type = TYPE_FIRE,
        .target = TARGET_SELECTED,
        .additionalEffects = ADDITIONAL_EFFECTS({
            .moveEffect = MOVE_EFFECT_BURN,
            .chance = 10,
        }),
        .contestEffect = CONTEST_EFFECT_HIGHLY_APPEALING,
    },

    [MOVE_POUND] =
    {
        .name = COMPOUND_STRING("Pound"),
        .effect = EFFECT_HIT,
        .power = 40,
        .additionalEffects = ADDITIONAL_EFFECTS({
            .moveEffect = MOVE_EFFECT_FLINCH,
            .chance = B_UPDATED_MOVE_DATA >= GEN_2 ? 20 : 30,
        }),
        .contestEffect = CONTEST_EFFECT_HIGHLY_APPEALING,
    },

    [MOVE_RAZOR_WIND] =
    {
        .effect = EFFECT_TWO_TURNS_ATTACK,
    #if B_UPDATED_MOVE_DATA >= GEN_4
        .criticalHitStage = 1,
    #else
        .criticalHitStage = 0,
    #endif
        .argument.twoTurnAttack = { .stringId = STRINGID_PKMNWHIPPEDWHIRLWIND },
        .contestEffect = CONTEST_EFFECT_HIGHLY_APPEALING,
    },

    [MOVE_ACID] =
    {
        .effect = EFFECT_HIT,
        .power = 40,
            .additionalEffects = ADDITIONAL_EFFECTS({
            .moveEffect = MOVE_EFFECT_STAT_MINUS,
            .spDef = 1,
            .chance = 10,
        }),
        .contestEffect = CONTEST_EFFECT_HIGHLY_APPEALING,
    },

    [MOVE_TAKE_DOWN] =
    {
        .effect = EFFECT_RECOIL,
        .argument = { .recoilPercentage = 25 },
        .contestEffect = CONTEST_EFFECT_HIGHLY_APPEALING,
    },
"""


def make_tree(tmp_path):
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/config/battle.h").write_text("#define B_UPDATED_MOVE_DATA GEN_LATEST\n")
    (tmp_path / "include/constants/pokemon.h").write_text("enum { GEN_1 = 1, GEN_2, GEN_3, GEN_4, GEN_5, GEN_6, GEN_7, GEN_8, GEN_9, GEN_LATEST = GEN_9 };\n"
                                                         "#define GEN_LATEST GEN_9\n")
    (tmp_path / "include/constants/moves.h").write_text("")
    (tmp_path / "src/data/moves_info.h").write_text(MOVES_INFO)
    return tmp_path


def rom_moves(monkeypatch, spec):
    mv = [{"id": MOVE[n], "effect": ID[e], "secondary_chance": c} for n, e, c in spec]
    monkeypatch.setattr(firered, "read_moves", lambda rom, *a: mv)


def test_resolve_and_canon():
    env = {"GEN_2": 2, "GEN_9": 9, "B_UPDATED_MOVE_DATA": "GEN_9"}
    assert ee.resolve_text("B_UPDATED_MOVE_DATA >= GEN_2 ? 20 : 30", env) == "20"
    assert ee.canon("B_UPDATED_MOVE_DATA >= GEN_2", env) == "1"
    assert ee.canon("TRUE", {"TRUE": 1}) == "1"
    assert ee.parse_argument("{ .a = 1, .b = X }", {}) == {"a": "1", "b": "X"}


def test_parse_additional_and_fields():
    body = MOVES_INFO.split("[MOVE_POUND]")[1]
    env = {"GEN_2": 2, "GEN_9": 9, "B_UPDATED_MOVE_DATA": "GEN_9"}
    assert ee.parse_additional(body, env) == [{"moveEffect": "MOVE_EFFECT_FLINCH", "chance": "20"}]


def test_table_covers_every_vanilla_effect_but_unused():
    assert len(ee.EFFECTS["effects"]) >= 209
    assert all(n.startswith("EFFECT_UNUSED") for n in ee.EFFECTS["no_vanilla_move"].values())


def test_roundtrip(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    # the ROM: Fire Punch paralyses 30 %, Pound is a plain hit, Razor Wind is a high critical two-turn move, Take Down recoils
    rom_moves(monkeypatch, [("MOVE_FIRE_PUNCH", "EFFECT_PARALYZE_HIT", 30), ("MOVE_POUND", "EFFECT_HIT", 0),
                            ("MOVE_RAZOR_WIND", "EFFECT_RAZOR_WIND", 0), ("MOVE_TAKE_DOWN", "EFFECT_RECOIL", 0)])
    r = Rom(bytes(0x100), "x")
    rep = ee.export_move_effects(r, tree, dry_run=True)
    assert rep["difference_counts"]["additionalEffects"] == 2
    assert rep["difference_counts"]["criticalHitStage"] == 1
    assert "MOVE_EFFECT_BURN" in (tree / "src/data/moves_info.h").read_text()
    ee.export_move_effects(r, tree)
    out = (tree / "src/data/moves_info.h").read_text()
    fire = out.split("[MOVE_FIRE_PUNCH]")[1].split("[MOVE_POUND]")[0]
    assert "MOVE_EFFECT_PARALYSIS" in fire and ".chance = 30," in fire and "BURN" not in fire
    pound = out.split("[MOVE_POUND]")[1].split("[MOVE_RAZOR_WIND]")[0]
    assert "additionalEffects" not in pound
    wind = out.split("[MOVE_RAZOR_WIND]")[1].split("[MOVE_TAKE_DOWN]")[0]
    assert wind.count(".criticalHitStage = 1,") == 2 and "STRINGID_PKMNWHIPPEDWHIRLWIND" in wind  # both branches, message kept
    assert ee.export_move_effects(r, tree, dry_run=True)["difference_counts"] == {}
    assert ee.export_move_effects(r, tree)["difference_counts"] == {}
    assert (tree / "src/data/moves_info.h").read_text() == out


def test_misindented_additional_effects_is_replaced_not_duplicated(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom_moves(monkeypatch, [("MOVE_ACID", "EFFECT_DEFENSE_DOWN_HIT", 10)])
    ee.export_move_effects(Rom(bytes(0x100), "x"), tree)
    acid = (tree / "src/data/moves_info.h").read_text().split("[MOVE_ACID]")[1].split("[MOVE_TAKE_DOWN]")[0]
    assert acid.count("additionalEffects") == 1 and ".defense = 1," in acid and "spDef" not in acid


def test_effect_change_rewrites_argument_and_effect(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom_moves(monkeypatch, [("MOVE_TAKE_DOWN", "EFFECT_HIT", 0), ("MOVE_POUND", "EFFECT_FLINCH_HIT", 10)])
    r = Rom(bytes(0x100), "x")
    ee.export_move_effects(r, tree)
    out = (tree / "src/data/moves_info.h").read_text()
    td = out.split("[MOVE_TAKE_DOWN]")[1]
    assert "EFFECT_HIT" in td and "recoilPercentage" not in td
    pound = out.split("[MOVE_POUND]")[1].split("[MOVE_RAZOR_WIND]")[0]
    assert ".chance = 10," in pound and "MOVE_EFFECT_FLINCH" in pound
    assert ee.export_move_effects(r, tree, dry_run=True)["difference_counts"] == {}


def test_zero_chance_drops_the_effect_and_unmapped_is_listed(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom_moves(monkeypatch, [("MOVE_FIRE_PUNCH", "EFFECT_BURN_HIT", 0)])
    monkeypatch.setattr(firered, "read_moves", lambda rom, *a: [{"id": MOVE["MOVE_FIRE_PUNCH"], "effect": 0x60, "secondary_chance": 0},
                                                            {"id": MOVE["MOVE_POUND"], "effect": ID["EFFECT_HIT"], "secondary_chance": 0}])
    rep = ee.export_move_effects(Rom(bytes(0x100), "x"), tree)
    assert rep["unmapped_effects"] == {"96": ["MOVE_FIRE_PUNCH"]}
    assert "MOVE_EFFECT_BURN" in (tree / "src/data/moves_info.h").read_text()  # unmapped effect: left alone
