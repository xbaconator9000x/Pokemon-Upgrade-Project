import random

from upc import hard_moves as h


def mv(power, type_, cat, effect="HIT", **kw):
    return h.Move(power=power, type=type_, category=cat, accuracy=100, effect=effect, **kw)


MOVES = {
    "MOVE_TACKLE": mv(40, "NORMAL", "PHYSICAL"),
    "MOVE_BITE": mv(60, "DARK", "PHYSICAL"),
    "MOVE_ROCK_SLIDE": mv(75, "ROCK", "PHYSICAL"),
    "MOVE_EARTHQUAKE": mv(100, "GROUND", "PHYSICAL"),
    "MOVE_HYPER_BEAM": mv(150, "NORMAL", "SPECIAL", drawback=True),
    "MOVE_DIG": mv(80, "GROUND", "PHYSICAL", "SEMI_INVULNERABLE"),
    "MOVE_SWORDS_DANCE": mv(0, "NORMAL", "STATUS", "STAT_CHANGE"),
    "MOVE_GROWL": mv(0, "NORMAL", "STATUS", "STAT_CHANGE"),
    "MOVE_COUNTER": mv(1, "FIGHTING", "PHYSICAL", "REFLECT_DAMAGE"),
}
MOLE = h.Species(60, 100, 70, 40, 60, 95, ("GROUND",),
                 level_up=[(1, "MOVE_TACKLE"), (1, "MOVE_EARTHQUAKE"), (5, "MOVE_GROWL"), (10, "MOVE_BITE"),
                           (20, "MOVE_SWORDS_DANCE")],
                 taught={"MOVE_ROCK_SLIDE", "MOVE_EARTHQUAKE", "MOVE_HYPER_BEAM", "MOVE_DIG"})
DATA = h.Data({"SPECIES_MOLE": MOLE,
               "SPECIES_WOBBLE": h.Species(190, 33, 58, 33, 58, 33, ("PSYCHIC",), level_up=[(1, "MOVE_COUNTER")])},
              MOVES, {("ROCK", "FLYING"): 2.0, ("DARK", "GHOST"): 2.0, ("GROUND", "ROCK"): 2.0})


def boss_set(level, seed="x", current=()):
    return h.moveset(DATA, "SPECIES_MOLE", level, "boss", list(current), random.Random(seed))


def test_boss_gets_stab_setup_and_coverage():
    got = boss_set(50)
    assert got[0] == "MOVE_EARTHQUAKE" and "MOVE_SWORDS_DANCE" in got and "MOVE_ROCK_SLIDE" in got
    assert "MOVE_HYPER_BEAM" not in got and "MOVE_DIG" not in got
    assert len(got) == len(set(got)) == 4


def test_strong_moves_wait_for_the_level():
    got = boss_set(12)
    assert "MOVE_EARTHQUAKE" not in got and "MOVE_ROCK_SLIDE" not in got and "MOVE_SWORDS_DANCE" not in got


def test_signature_move_and_team_variety():
    assert "MOVE_BITE" in boss_set(12, current=["MOVE_BITE"])
    data = h.Data({"SPECIES_MOLE": h.Species(60, 60, 70, 40, 60, 40, ("GROUND",),
                                             level_up=[(2, "MOVE_TACKLE"), (3, "MOVE_TOXIC"), (4, "MOVE_YAWN")])},
                  {**MOVES, "MOVE_TOXIC": mv(0, "POISON", "STATUS"), "MOVE_YAWN": mv(0, "NORMAL", "STATUS")}, {})
    used: set = set()
    for slot in range(2):
        h.moveset(data, "SPECIES_MOLE", 20, "boss", [], random.Random(slot), used)
    assert used == {"MOVE_TOXIC", "MOVE_YAWN"}


def test_lighter_tiers():
    assert h.tier_of(10, False) == "basic" and h.tier_of(30, False) == "trained" and h.tier_of(50, False) == "veteran"
    rng = random.Random(1)
    assert h.moveset(DATA, "SPECIES_MOLE", 10, "basic", [], rng) is None
    assert h.moveset(DATA, "SPECIES_MOLE", 30, "trained", ["MOVE_TACKLE"], rng) is None  # the hack's own moves stay
    assert "MOVE_ROCK_SLIDE" not in h.moveset(DATA, "SPECIES_MOLE", 30, "trained", [], rng)  # no TMs
    assert h.moveset(DATA, "SPECIES_WOBBLE", 50, "boss", [], rng) is None


def test_nature_and_evs():
    moves = boss_set(50)
    assert h.nature(DATA, "SPECIES_MOLE", moves, random.Random(0)) == "Jolly"
    assert h.evs(DATA, "SPECIES_MOLE", moves, 50, "boss") == {"Atk": 252, "Spe": 252, "HP": 4}
    assert h.evs(DATA, "SPECIES_MOLE", moves, 15, "boss") == {} == h.evs(DATA, "SPECIES_MOLE", moves, 30, "trained")
    assert sum(h.evs(DATA, "SPECIES_MOLE", moves, 50, "veteran").values()) == 256


def test_readers():
    moves = h.read_moves("""    [MOVE_THUNDERBOLT] =
    {
        .effect = EFFECT_HIT,
        .power = B_UPDATED_MOVE_DATA >= GEN_6 ? 90 : 95,
        .type = TYPE_ELECTRIC,
        .accuracy = 100,
        .category = DAMAGE_CATEGORY_SPECIAL,
    },
""")
    assert moves["MOVE_THUNDERBOLT"].power == 90 and moves["MOVE_THUNDERBOLT"].type == "ELECTRIC"
    chart = h.read_chart("""#define PSN_RS X(0.5)
gTypeEffectivenessTable[2][2] =
{
    [TYPE_BUG] = {______, PSN_RS},
    [TYPE_POISON] = {X(2.0), ______},
};""")
    assert chart == {("BUG", "POISON"): 0.5, ("POISON", "BUG"): 2.0}
