"""Exporter tests that need no ROM: synthetic trainers into a synthetic expansion tree."""
from pathlib import Path

from upc import export, text


def make_tree(tmp_path: Path) -> Path:
    c = tmp_path / "include/constants"
    c.mkdir(parents=True)
    (tmp_path / "src/data").mkdir(parents=True)
    (c / "opponents_frlg.h").write_text(
        "#define TRAINER_NONE 0\n#define TRAINER_YOUNGSTER_BEN 1\n#define TRAINER_LEADER_BROCK 2\n"
        "#define TRAINER_ELITE_FOUR_LORELEI 3\n")
    (c / "species.h").write_text("SPECIES_RATTATA SPECIES_GEODUDE SPECIES_ONIX SPECIES_LAPRAS")
    (c / "moves.h").write_text("MOVE_TACKLE MOVE_BIND MOVE_ROCK_TOMB")
    (c / "items.h").write_text("ITEM_HYPER_POTION")
    return tmp_path


def tr(tid, **kw):
    t = {"id": tid, "name": "X", "trainer_class": 57, "pic": 82, "gender_music": 0, "items": [0] * 4,
         "double_battle": 0, "ai_flags": 1, "party": []}
    t.update(kw)
    return t


def ids(const):
    return int(next(k for k, v in export.TABLES["trainers"].items() if v == const))


def test_trainer_ids_follow_expansion_numbering():
    # FireRed's Youngster Ben is 89; the expansion's FRLG constant list starts him at 1.
    assert ids("TRAINER_YOUNGSTER_BEN") == 89


def test_export_trainers(tmp_path):
    tree = make_tree(tmp_path)
    ben = tr(ids("TRAINER_YOUNGSTER_BEN"), name="BEN", items=[int(next(k for k, v in export.TABLES["items"].items() if v == "ITEM_HYPER_POTION")), 0, 0, 0], gender_music=0x81,
             party=[{"iv": 255, "level": 11, "species": 19, "held_item": 0}])
    brock = tr(ids("TRAINER_LEADER_BROCK"), name="BROCK", ai_flags=7,
               party=[{"iv": 0, "level": 14, "species": 95, "moves": [33, 20, 0, 0]}])
    dummy = tr(1, name="")  # RS dummy trainer with no expansion constant
    rep = export.export_trainers([dummy, ben, brock], tree)
    out = (tree / "src/data/trainers_frlg.party").read_text()
    assert "=== TRAINER_NONE ===" in out and "=== TRAINER_YOUNGSTER_BEN ===" in out
    assert "Gender: Female" in out and "Items: ITEM_HYPER_POTION" in out
    assert "AI: Check Bad Move / Check Viability / Try To Faint" in out
    assert "IVs: 31 HP / 31 Atk" in out
    assert "- MOVE_TACKLE\n- MOVE_BIND" in out
    assert rep["skipped_not_in_expansion"] == 1
    assert rep["kept_from_expansion"] == ["TRAINER_ELITE_FOUR_LORELEI"]


def test_text_accent():
    assert text.decode(bytes([0xBB + 15, 0x1B, 0xFF])) == "Pé"


def test_to_source_codes():
    # "Hi" newline-paragraph "{PLAYER}!"
    data = bytes([0xC2, 0xDD, 0xFB, 0xFD, 0x01, 0xAB, 0xFE, 0xFF])
    s, problems = text.to_source(data)
    assert s == "Hi\\p{PLAYER}!\\n" and not problems


def test_trainer_name_ampersand():
    assert text.decode(bytes([0xBB, 0x2D, 0xBC, 0xFF])) == "A&B"
