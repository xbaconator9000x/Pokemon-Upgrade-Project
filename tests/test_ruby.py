"""Ruby and Sapphire games: what can be checked without their ROMs."""
import json
import struct
from pathlib import Path

from upc import emerald_base, ruby, ruby_pictures, ruby_title, savecv, text
from upc.export_tilesets import tiles_to_png

R = json.loads((Path(ruby.__file__).parent / "data" / "ruby_names.json").read_text())
E = emerald_base.NAMES


def test_names_are_rubys_only_inside():
    was = E["flags"]["2048"] if "2048" in E["flags"] else None
    with ruby.names():
        assert ruby.NAMES_ARE_RUBYS() and emerald_base.name("flags", 0x800) == "FLAG_SYS_POKEMON_GET"
        text.INSTEAD["EVIL_TEAM"] = "MAGMA"
        assert text.to_source(bytes([0xFD, 0x08, 0xFF]))[0] == "MAGMA"
    assert not ruby.NAMES_ARE_RUBYS() and E["flags"].get("2048") == was and not text.INSTEAD


def test_every_flag_variable_and_trainer_has_a_place_of_its_own():
    for kind in ("flags", "vars", "trainers"):
        got = [v for v in R[kind].values()]
        assert not [v for v in got if v[0] == "?"] and len(set(got)) == len(got), kind
    assert R["flags"]["2250"] == "FLAG_DAILY_PICKED_LOTO_TICKET"                    # the ones wiped each day stay among those
    assert R["flags"]["2055"] == "FLAG_BADGE01_GET" and R["trainers"]["265"] == "TRAINER_ROXANNE_1"


def test_every_map_and_layout_is_known():
    assert len(R["map_names"]) == 394 and R["map_names"]["0.9"] == "LittlerootTown"
    assert sum(n[0] == "?" for n in R["map_names"].values()) == 44                 # Ruby has these and Emerald does not
    assert len(R["specials"]) == len(R["special_names"]) == 343


def test_packed_ends_with_its_data():
    raw = bytes([0x10, 9, 0, 0, 0b01000000, 7, 0x40, 0x00, 5]) + b"after"          # 7, then 7 seven times, then 5
    assert ruby_title.packed(raw, 0) == raw[:9] + b"\0\0\0"


def test_a_frame_of_a_sheet_is_replaced(tmp_path):
    tiles = b"".join(bytes([k]) * 32 for k in range(16))                           # two frames of 2 by 4 tiles side by side
    (tmp_path / "a.png").write_bytes(tiles_to_png(tiles, None, 4))
    s = ruby_pictures.Sheet(tmp_path, "a.png", 2, 4)
    assert s.count == 2 and s.frame(1)[:32] == bytes([2]) * 32
    assert not s.put(1, s.frame(1)) and s.put(1, bytes(256)) and s.changed
    assert s.frame(1) == bytes(256) and s.frame(0)[:32] == bytes(32) and s.frame(0)[32:64] == bytes([1]) * 32


def test_a_save_finds_its_flags_under_new_numbers():
    f = {"flags": [0, 300], "vars": [300, 512], "trainerRematches": [812, 100]}
    sb1 = bytearray(1000)
    sb1[0x807 >> 3] |= 1 << (0x807 & 7)                                           # the first badge
    struct.pack_into("<H", sb1, 300 + 2 * 0x20, 77)
    got = savecv.renumber(bytes(sb1), f, {k: v for k, v in f.items()}, {"flag_numbers": {str(0x807): 0x867}, "var_numbers": {str(0x4020): 0x4050}})
    assert got["flags"][0x867 >> 3] == 1 << (0x867 & 7) and sum(got["flags"]) == 1 << (0x867 & 7)
    assert struct.unpack_from("<H", got["vars"], 2 * 0x50)[0] == 77


def test_a_flag_ruby_leaves_unused_gets_one_of_emeralds(tmp_path):
    with ruby.names():
        n = next(k for k in range(0x300, 0x500) if str(k) not in E["flags"])
        got = emerald_base.name("flags", n)
        assert got.startswith("FLAG_") and got not in R["flags"].values() and emerald_base.name("flags", n) == got
        assert emerald_base.name("vars", 0x40F0) and emerald_base.name("vars", 0x8004) and emerald_base.name("flags", 0x1000) is None
        (tmp_path / ruby.GIVEN).write_text(json.dumps({k: E[k].given for k in ("flags", "vars")}))
    with ruby.names(tmp_path):
        assert dict(E["flags"])[str(n)] == got and E["flags"].given and got not in E["flags"].free


def test_flags_and_variables_the_engine_itself_counts_with():
    with ruby.names():
        assert [emerald_base.name("vars", v) for v in (0x4021, 0x4022, 0x4048, 0x404A)] == ["VAR_REPEL_STEP_COUNT", "VAR_ICE_STEP_COUNT", "VAR_ASH_GATHER_COUNT", "VAR_CRUISE_STEP_COUNT"]
        assert emerald_base.name("flags", 0x832) == "FLAG_SYS_TV_START"
        assert emerald_base.name("flags", 0x500 + 265) == "(TRAINER_FLAGS_START + TRAINER_ROXANNE_1)" and not E["flags"].given
