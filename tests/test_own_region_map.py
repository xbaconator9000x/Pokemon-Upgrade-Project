"""The hack's own Town Map, cave pictures and colours of the day (needs the ROMs; skipped without them)."""
import json

import pytest

from test_own_opening import _o, _tree, real
from upc import export_region_map, own_dns, own_region_map as M


@real
def test_kinds_of_visited_flags():
    assert M.read(_o("fr10"), None)["types"] == ""
    d = M.read(_o("ghostgrey"), None)
    assert d["types"] == "tool" and d["places"][133 - 88] == 0x3CD and d["places"][101 - 88] == 0xFFFF
    d = M.read(_o("unbound"), None)
    assert d["types"] == "cfru" and len(d["caves"]) == 24 and (99, 127) in d["alias"]
    assert d["spots"][0] == (0, 88, 3, 66, 40, 22, 10, 0)


@real
def test_dropped_sections_come_back(tmp_path):
    from upc.rom import Rom
    t = _tree(tmp_path, "src/data/region_map/region_map_sections.json")
    new = export_region_map.add_sections(Rom(_o("ghostgrey").hack), t, {88, 155})
    ids = {m["id"]: m.get("name") for m in json.loads((t / "src/data/region_map/region_map_sections.json").read_text())["map_sections"]}
    assert len(new) == 4 and ids["MAPSEC_SEVII_ISLE_6"] == "Mt. Silver"
    assert list(ids).index("MAPSEC_SEVII_ISLE_9") + 1 == list(ids).index("MAPSEC_SPECIAL_AREA")
    assert export_region_map.add_sections(Rom(_o("ghostgrey").hack), t, {88, 155}) == []


@real
def test_cave_pictures(tmp_path):
    t = _tree(tmp_path, "src/map_preview_screen.c")
    assert M.previews(_o("fr10"), t) is None
    (t / "src/data/region_map").mkdir(parents=True)
    (t / "src/data/region_map/region_map_sections.json").write_text(json.dumps({"map_sections": [{"id": "MAPSEC_MT_MOON"}, {"id": "MAPSEC_CERULEAN_CAVE"}]}))
    assert M.previews(_o("unbound"), t).startswith("cave pictures: 2 ")
    assert "MPS_COUNT" not in (t / "src/map_preview_screen.c").read_text()


@real
def test_colours_of_the_day():
    assert own_dns.cfru(_o("fr10").hack) is None and own_dns.classic(_o("fr10").hack) is None
    t = own_dns.cfru(_o("unbound").hack)
    assert len(t) == 144 and t[0] == (6, 0x4401) and t[70][0] == 0
    c = own_dns.classic(_o("jj_official_v12").hack)
    assert c["times"] == [360, 720, 1020, 1200, 1200] and c["tints"][0] == (False, False, True) and c["tints"][3] == (True, True, True)
