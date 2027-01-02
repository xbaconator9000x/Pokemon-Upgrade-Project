"""make -j must not read heal_locations.json while mapjson writes it anew"""
from upc.export_heal import read_after_groups

RULES = """$(DATA_SRC_SUBDIR)/heal_locations.h: $(DATA_SRC_SUBDIR)/heal_locations.json $(DATA_SRC_SUBDIR)/heal_locations.json.txt
\t$(JSONPROC) $^ $@

$(C_BUILDDIR)/heal_location.o: c_dep += $(DATA_SRC_SUBDIR)/heal_locations.h

include/constants/heal_locations.h: $(DATA_SRC_SUBDIR)/heal_locations.json $(DATA_SRC_SUBDIR)/heal_locations.constants.json.txt
\t$(JSONPROC) $^ $@
"""


def test_heal_locations_wait_for_the_map_groups(tmp_path):
    f = tmp_path / "json_data_rules.mk"
    f.write_text(RULES)
    read_after_groups(tmp_path)
    once = f.read_text()
    assert [line.split("|")[1].strip() for line in once.splitlines() if "|" in line] == ["include/constants/map_groups.h"] * 2
    assert "c_dep += $(DATA_SRC_SUBDIR)/heal_locations.h\n" in once
    read_after_groups(tmp_path)
    assert f.read_text() == once
