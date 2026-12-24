import json

from upc.export_maps import _clones_without_target


def test_stand_ins_need_a_person(tmp_path):
    def put(name, objs):
        d = tmp_path / "data/maps" / name
        d.mkdir(parents=True)
        (d / "map.json").write_text(json.dumps({"id": "MAP_" + name, "name": name, "object_events": objs}))
    clone = lambda k: {"type": "clone", "x": 1, "y": -3, "target_local_id": k, "target_map": "MAP_B"}
    put("A", [clone("1"), clone("0"), {"type": "object"}, clone("2"), clone("LOCALID_X")])
    put("B", [{"type": "object"}])
    assert len(_clones_without_target(tmp_path)) == 2
    a = json.loads((tmp_path / "data/maps/A/map.json").read_text())["object_events"]
    assert [o.get("x") for o in a] == [1, -200, None, -200, 1]


def test_string_buffers():
    from upc import script_code
    assert script_code.symbol(0x02021D18)[0] == "gStringVar4" and script_code.symbol(0x02021D04)[0] == "gStringVar3"
