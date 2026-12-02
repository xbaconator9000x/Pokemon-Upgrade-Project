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


def test_map_json_from_synthetic_header():
    from upc import export_maps as em
    ent = em.T["maps"]["3.0"]  # Pallet Town in the vanilla group order
    assert ent["const"] == "MAP_PALLET_TOWN" and ent["exp"]["name"] == "PalletTown_Frlg"
    lay = next(k for k, v in em.T["layouts"].items() if v["id"] == "LAYOUT_PALLET_TOWN")
    m = {"group": 3, "num": 0, "layout_id": int(lay), "music": 300, "region_section": 88, "cave": 0, "weather": 2,
         "map_type": 1, "tail": "01010000", "connections_offset": 1, "connections": [{"direction": 2, "offset": 0, "group": 3, "map": 19}],
         "events": {"objects": [{"local_id": 1, "graphics_id": 23, "kind": 0, "x": 3, "y": 10, "elevation": 3,
                                 "movement_type": 2, "movement_range": 0x41, "trainer_type": 0, "trainer_range_or_berry": 0,
                                 "script_offset": 0x1000, "flag": 0}],
                    "warps": [], "coords": [], "bgs": []}}
    rep = {}
    out = em.map_json(m, ent, None, rep)
    assert out["music"] == "MUS_RG_PALLET" and out["region_map_section"] == "MAPSEC_PALLET_TOWN"
    assert out["connections"][0]["direction"] == "up"
    o = out["object_events"][0]
    assert o["graphics_id"] == "OBJ_EVENT_GFX_WOMAN_1_FRLG" and o["movement_range_x"] == 1 and o["movement_range_y"] == 4
    assert o["script"] == "PalletTown_EventScript_SignLady" and o["local_id"] == "LOCALID_PALLET_SIGN_LADY"


def test_translator_refers_to_maps_by_name():
    from upc import translate
    assert translate._map_ref(3, 0) == "MAP_PALLET_TOWN"
    assert translate._map_ref(0x7F, 0x7F) == "MAP_DYNAMIC"
    assert translate._map_ref(200, 5) == "MAP_UPC_UNMAPPED_200_5"  # a hack's own map: a placeholder the exporter defines
    assert (200, 5) in translate.UNMAPPED_MAP_REFS
    translate.UNMAPPED_MAP_REFS.clear()
