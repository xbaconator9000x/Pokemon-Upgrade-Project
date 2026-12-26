"""The team builder of the generated Hard mode: a small invented world, and the rules it must not break."""
import copy
import re
from pathlib import Path

import pytest

from upc import hard_generate as hg
from upc import hard_moves as hm
from upc import hard_teams as ht


def mv(power, type_, cat="PHYSICAL", effect="HIT", **kw):
    return hm.Move(power=power, type=type_, category=cat, accuracy=kw.pop("accuracy", 100), effect=effect, **kw)


MOVES = {"MOVE_TACKLE": mv(40, "NORMAL"), "MOVE_GROWL": mv(0, "NORMAL", "STATUS", "STAT_CHANGE"), "MOVE_ROCK_SLIDE": mv(75, "ROCK"), "MOVE_ROCK_THROW": mv(50, "ROCK"),
         "MOVE_EARTHQUAKE": mv(100, "GROUND"), "MOVE_ICE_PUNCH": mv(75, "ICE"), "MOVE_SWORDS_DANCE": mv(0, "NORMAL", "STATUS", "STAT_CHANGE"),
         "MOVE_STEALTH_ROCK": mv(0, "ROCK", "STATUS", "STEALTH_ROCK"), "MOVE_SURF": mv(90, "WATER", "SPECIAL"), "MOVE_ICE_BEAM": mv(90, "ICE", "SPECIAL"),
         "MOVE_RAIN_DANCE": mv(0, "WATER", "STATUS", "WEATHER"), "MOVE_HYPER_BEAM": mv(150, "NORMAL", "SPECIAL", drawback=True), "MOVE_RECOVER": mv(0, "NORMAL", "STATUS", "RESTORE_HP"),
         "MOVE_CALM_MIND": mv(0, "PSYCHIC", "STATUS", "STAT_CHANGE"), "MOVE_PSYCHIC": mv(90, "PSYCHIC", "SPECIAL"), "MOVE_BODY_SLAM": mv(85, "NORMAL")}
ALL = set(MOVES)


def sp(types, atk=80, spa=50, spe=60, hp=70, abilities=("ABILITY_STURDY",), **kw):
    side = {m for m, x in MOVES.items() if x.category in ("STATUS", "PHYSICAL" if atk >= spa else "SPECIAL")}
    return hm.Species(hp, atk, 80, spa, 70, spe, types, level_up=[(1, "MOVE_TACKLE"), (1, "MOVE_GROWL"), (8, "MOVE_ROCK_THROW" if atk >= spa else "MOVE_SURF")],
                      taught=side, learnable=side, abilities=abilities, **kw)


SPECIES = {"SPECIES_PEBBLE": sp(("ROCK",)), "SPECIES_MOLE": sp(("GROUND",), spe=95), "SPECIES_BOULDER": sp(("ROCK", "GROUND"), atk=110, spe=30),
           "SPECIES_CRAG": sp(("ROCK",), hp=90), "SPECIES_SHALE": sp(("ROCK", "ICE")), "SPECIES_FISH": sp(("WATER",), atk=40, spa=95, abilities=("ABILITY_SWIFT_SWIM", "ABILITY_RUN_AWAY")),
           "SPECIES_EEL": sp(("WATER",), atk=40, spa=90, abilities=("ABILITY_DRIZZLE",)), "SPECIES_LEGEND": sp(("ROCK",), atk=150, rare=True)}
CHART = {("ROCK", "ICE"): 2.0, ("GROUND", "ROCK"): 2.0, ("WATER", "ROCK"): 2.0, ("WATER", "GROUND"): 2.0, ("ICE", "GROUND"): 2.0, ("GROUND", "ICE"): 1.0, ("ROCK", "GROUND"): 0.5, ("WATER", "WATER"): 0.5}
DATA = hm.Data(SPECIES, MOVES, CHART)


def trainer(const, klass, *mons, extra=""):
    out = [f"=== {const} ===\nName: X\nClass: {klass}\nPic: P\nGender: Male\nMusic: Serious\nDouble Battle: No\nAI: Check Bad Move{extra}"]
    for species, level, moves in mons:
        out.append("\n".join([species, f"Level: {level}", "IVs: 5 HP / 5 Atk / 5 Def / 5 SpA / 5 SpD / 5 Spe"] + ["- " + m for m in moves]))
    return "\n\n".join(out) + "\n"


CAMPERS = [trainer(f"TRAINER_CAMPER_{i}", "Hiker Frlg", (s, 30, ())) for i, s in enumerate(k for k in SPECIES if k != "SPECIES_LEGEND")] + [trainer("TRAINER_OLD", "Hermit", ("SPECIES_LEGEND", 50, ()))]


def world(*blocks):
    ts = [ht.parse(b, hg.BOSS_CLASSES, hg.MOVESET_BOSS_CLASSES, DATA) for b in blocks + tuple(CAMPERS)]
    w = ht.world_of(DATA, ts, None)
    w.meta = {}
    return w, ts


def built(block, members=True):
    w, ts = world(block)
    was = copy.deepcopy(ts[0])
    way = ht.build(w, ts[0], members)
    assert ht.lint(w, was, ts[0], way) == []
    return ts[0], way, ht.write(w, ts[0])


LEADER = trainer("TRAINER_LEADER_ROCKY", "Leader Frlg", ("SPECIES_PEBBLE", 40, ("MOVE_TACKLE", "MOVE_GROWL")), ("SPECIES_BOULDER", 43, ("MOVE_TACKLE", "MOVE_BODY_SLAM", "MOVE_GROWL")))


def test_a_leader_stays_who_he_is():
    t, _, text = built(LEADER)
    assert [m.species for m in t.mons if not m.added] == ["SPECIES_PEBBLE", "SPECIES_BOULDER"] and t.mons[-1].species == "SPECIES_BOULDER"
    assert len(t.mons) > 2 and all(set(SPECIES[m.species].types) & {"ROCK", "GROUND"} for m in t.mons)          # no fish joins a rock leader
    assert "SPECIES_LEGEND" not in [m.species for m in t.mons]
    assert max(m.level for m in t.mons) == t.mons[-1].level == hg.new_level(43, True)
    assert "Difficulty: Hard" in text and "AI: Smart Trainer / Prediction / Ace Pokemon" in text


def test_the_authors_moves_stay_and_filler_goes():
    t, _, _ = built(LEADER)
    ace = t.mons[-1]
    assert ace.chosen and "MOVE_BODY_SLAM" in ace.moves and "MOVE_GROWL" not in ace.moves and "MOVE_TACKLE" not in ace.moves
    assert {"MOVE_EARTHQUAKE", "MOVE_ROCK_SLIDE"} & set(ace.moves)
    ordinary, _, _ = built(trainer("TRAINER_HIKER_A", "Hiker Frlg", ("SPECIES_BOULDER", 45, ("MOVE_BODY_SLAM", "MOVE_GROWL", "MOVE_TACKLE", "MOVE_ICE_PUNCH"))))
    assert ordinary.mons[-1].moves == ["MOVE_BODY_SLAM", "MOVE_GROWL", "MOVE_TACKLE", "MOVE_ICE_PUNCH"]


def test_same_teams_choice_adds_nobody():
    t, _, _ = built(LEADER, members=False)
    assert [m.species for m in t.mons] == ["SPECIES_PEBBLE", "SPECIES_BOULDER"]


def test_a_rain_team_is_seen_and_served():
    t, way, _ = built(trainer("TRAINER_LEADER_WAVE", "Leader Frlg", ("SPECIES_FISH", 45, ()), ("SPECIES_FISH", 45, ()), ("SPECIES_FISH", 47, ())))
    assert way == "rain"
    assert any("MOVE_RAIN_DANCE" in m.moves or m.ability == "ABILITY_DRIZZLE" or "ABILITY_DRIZZLE" in SPECIES[m.species].abilities for m in t.mons)
    assert any(m.ability == "ABILITY_SWIFT_SWIM" for m in t.mons)


def test_items_follow_the_stage_and_are_not_repeated():
    t, _, _ = built(LEADER)
    items = [m.item for m in t.mons if m.item]
    assert len(items) == len(set(items)) and items
    young, _, text = built(trainer("TRAINER_LEADER_KID", "Leader Frlg", ("SPECIES_PEBBLE", 10, ())))
    assert {m.item for m in young.mons} <= {"ITEM_ORAN_BERRY", None} and "Items: ITEM_POTION" in text
    assert not any(any(m.evs.values()) for m in young.mons)


def test_a_major_trainer_of_a_plain_class():
    four = ("MOVE_EARTHQUAKE", "MOVE_ROCK_SLIDE", "MOVE_ICE_PUNCH", "MOVE_SWORDS_DANCE")
    b = trainer("TRAINER_X", "Pkmn Trainer 1", *[(s, 60, four) for s in ("SPECIES_PEBBLE", "SPECIES_MOLE", "SPECIES_BOULDER", "SPECIES_CRAG", "SPECIES_SHALE")])
    assert ht.parse(b, hg.BOSS_CLASSES, set(), DATA).boss
    assert ht.parse(trainer("TRAINER_X", "Hiker", ("SPECIES_PEBBLE", 5, ()), extra=" / Smart Trainer"), hg.BOSS_CLASSES, set(), DATA).boss
    assert not ht.parse(trainer("TRAINER_X", "Hiker", ("SPECIES_PEBBLE", 5, ())), hg.BOSS_CLASSES, set(), DATA).boss


def test_the_same_every_time():
    assert built(LEADER)[2] == built(LEADER)[2]


def test_stage_of_a_line():
    s = dict(SPECIES, SPECIES_BABY=sp(("ROCK",)), SPECIES_GROWN=sp(("ROCK",)))
    s["SPECIES_BABY"].evolves = [(25, "SPECIES_GROWN")]
    w = ht.World(hm.Data(s, MOVES, CHART, {"SPECIES_GROWN": ("SPECIES_BABY", 25)}), None, seen={"SPECIES_BABY": 5, "SPECIES_GROWN": 30})
    assert ht.stage(w, "SPECIES_GROWN", 12) == "SPECIES_BABY" and ht.stage(w, "SPECIES_BABY", 40) == "SPECIES_GROWN"


@pytest.mark.parametrize("name", ["ashgray", "unbound", "ghostgrey"])
def test_real_hacks_pass_the_lint(name):
    tree = Path(f"/tmp/p_{name}")
    if not (tree / "src/data/trainers_frlg.party").is_file():
        pytest.skip("needs a converted hack")
    data = hm.load(tree)
    blocks = [m[0] for m in hg._BLOCK.finditer((tree / "src/data/trainers_frlg.party").read_text()) if "Difficulty: Hard" not in m[0]]
    ts = [t for t in (ht.parse(b, hg.BOSS_CLASSES, hg.MOVESET_BOSS_CLASSES, data) for b in blocks) if t.mons]
    w = ht.world_of(data, ts, None, tree)
    wrong = []
    for t in ts:
        was = copy.deepcopy(t)
        wrong += ht.lint(w, was, t, ht.build(w, t))
        assert re.search(r"^Level: \d+$", ht.write(w, t), re.M)
    assert len(wrong) <= 2, wrong
