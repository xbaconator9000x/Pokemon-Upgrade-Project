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


def test_register_makes_new_tilesets_for_hack_made_offsets(tmp_path):
    import sys
    sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
    from test_tilesets import make_rom, make_tree
    (tmp_path / "data/maps").mkdir(parents=True)
    (tmp_path / "data/maps/map_groups.json").write_text(json.dumps({"group_order": []}))
    (tmp_path / "data/event_scripts.s").write_text('\t.include "data/maps/A_Frlg/scripts.inc"\n')
    make_tree(tmp_path, False)
    lay = {"offset": 100, "width": 4, "height": 4, "primary_tileset_offset": 0x1000, "secondary_tileset_offset": 0x1040}
    maps = {"layouts": [lay], "maps": [{"group": 43, "num": 1, "layout_id": 7, "layout_offset": 100}]}
    T = {"maps": {}, "layouts": {}}
    rep = export_newmaps.register(maps, tmp_path, T, [{}], rom=make_rom())
    e = T["layouts"]["7"]["exp"]
    assert (e["primary_tileset"], e["secondary_tileset"]) == ("gTileset_Upc_1000", "gTileset_Upc_1040")
    assert len(rep["new_tileset_defs"]) == 2 and not rep["new_tilesets"]
    rep = export_newmaps.register(maps, tmp_path, {"maps": {}, "layouts": {}}, [{}], rom=make_rom())
    assert "gTileset_Upc_1000 =" in (tmp_path / "src/data/tilesets/headers.h").read_text()
    assert (tmp_path / "src/data/tilesets/headers.h").read_text().count("gTileset_Upc_1000 =") == 1
    # a garbage offset is not a tileset: it still falls back, reported
    lay["secondary_tileset_offset"] = 0x1800
    rep = export_newmaps.register({"layouts": [lay], "maps": [{"group": 43, "num": 9, "layout_id": 8, "layout_offset": 100}]},
                                  tmp_path, {"maps": {}, "layouts": {}}, [{}], rom=make_rom())
    assert rep["new_tilesets"]


def test_tileset_names_follow_the_vanilla_offset_table():
    # 0x2d4c74 is gTileset_GenericBuilding1 in retail v1.0 and 0x2d4c8c is the lab: a hack that repoints a layout follows the offset
    assert export_newmaps.tileset_names(0)[0x2d4c74] == "gTileset_GenericBuilding1"
    assert export_newmaps.tileset_names(0)[0x2d4c8c] == "gTileset_Lab_Frlg"


def test_v1_1_table_exists_and_differs_in_offsets():
    r0, r1 = export_newmaps.tileset_names(0), export_newmaps.tileset_names(1)
    assert set(r0.values()) == set(r1.values())  # the same tilesets
    assert r0 != r1                              # at different offsets


def test_every_revision_and_version_has_a_table():
    tabs = [export_newmaps.tileset_names(r, c) for c in ("BPRE", "BPGE") for r in (0, 1)]
    assert all(len(t) >= 60 for t in tabs)
    assert len({tuple(sorted(t)) for t in tabs}) >= 3  # offsets differ between builds
