import json

from upc import follower_twin as t


def tree(p):
    for n, s in {"include/constants/species.h": "SPECIES_PIKACHU SPECIES_SPEAROW SPECIES_LATIAS SPECIES_ODDISH\n",
                 "include/constants/event_objects.h": "OBJ_EVENT_GFX_LATIAS,\nOBJ_EVENT_GFX_NURSE,\nOBJ_EVENT_GFX_UPC_259,\nOBJ_EVENT_GFX_UPC_260,\n",
                 "data/maps/A/scripts.inc": "A_1::\n\tcall A_2\n\tend\n\nA_2::\n\tplaymoncry SPECIES_PIKACHU, 1\n\treturn\n\nA_3::\n\tplaymoncry SPECIES_SPEAROW, 1\n\tend\n",
                 "data/maps/A/map.json": json.dumps({"object_events": [{"graphics_id": "OBJ_EVENT_GFX_UPC_259", "script": s} for s in ("A_1", "A_1", "A_3")]
                                                     + [{"graphics_id": "OBJ_EVENT_GFX_UPC_260", "script": s} for s in ("A_1", "A_3")]
                                                     + [{"graphics_id": "OBJ_EVENT_GFX_NURSE", "script": "A_1"}]}),
                 t.CODE: "x\n" + t.ANCHOR + "    return TRUE;\n}\n"}.items():
        (p / n).parent.mkdir(parents=True, exist_ok=True)
        (p / n).write_text(s)
    return p


def test_the_cries_say_which_pokemon_a_sprite_is(tmp_path):
    assert t.sprite_species(tree(tmp_path)) == {"OBJ_EVENT_GFX_LATIAS": "SPECIES_LATIAS", "OBJ_EVENT_GFX_UPC_259": "SPECIES_PIKACHU"}


def test_written_once(tmp_path):
    p = tree(tmp_path)
    assert t.apply(p) == 2 and t.apply(p) == 0
    s = (p / t.CODE).read_text()
    assert "{OBJ_EVENT_GFX_UPC_259, SPECIES_PIKACHU}," in s and s.count("if (UpcFollowerHasTwin())\n        return FALSE;") == 1
