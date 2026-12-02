import json
from upc import export_newmaps, resolve_newgame


def _maps():
    lay = {"offset": 100, "width": 4, "height": 4, "primary_tileset_offset": 1, "secondary_tileset_offset": 2}
    mp = lambda g, n: {"group": g, "num": n, "layout_id": 7, "layout_offset": 100}
    return {"layouts": [lay], "maps": [mp(43, 1), mp(43, 2)]}


def test_register_names_new_maps_once_and_writes_a_group(tmp_path):
    (tmp_path / "data/maps").mkdir(parents=True)
    (tmp_path / "data/maps/map_groups.json").write_text(json.dumps({"group_order": []}))
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data/event_scripts.s").write_text('\t.include "data/maps/A_Frlg/scripts.inc"\nrest\n')
    T = {"maps": {}, "layouts": {}}
    other = {}
    rep = export_newmaps.register(_maps(), tmp_path, T, [other])
    assert rep["new_maps"] == 2 and rep["new_layouts"] == 1
    assert T["maps"]["43.1"]["exp_const"] == "MAP_UPC_MAP_43_1" and other["43.1"] == "MAP_UPC_MAP_43_1"
    mg = json.loads((tmp_path / "data/maps/map_groups.json").read_text())
    assert mg[export_newmaps.GROUP] == ["UpcMap43_1_Frlg", "UpcMap43_2_Frlg"]
    export_newmaps.register(_maps(), tmp_path, T, [other])  # known now: nothing new, include not duplicated
    assert (tmp_path / "data/event_scripts.s").read_text().count("UpcMap43_1_Frlg/scripts.inc") == 1


def test_map_const_uses_generated_name_for_hack_maps():
    assert resolve_newgame.map_const(43, 1) == "MAP_UPC_MAP_43_1"
    assert resolve_newgame.map_const(3, 0).startswith("MAP_")
