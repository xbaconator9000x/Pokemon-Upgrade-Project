"""Ruby, Sapphire and Emerald reader, on synthetic ROMs; real ROMs are used when UPC_EMERALD_ROM points at one."""
import os
import struct

import pytest

from upc import cli, doctor, emerald, firered as fr, text
from upc.rom import Rom

CODES = [b"BPEE", b"AXVE", b"AXPE"]
SPECIES, MOVES, ABILITIES, ITEMS, STATS, MOVE_DATA = 0x1000, 0x4000, 0x6000, 0x8000, 0x10000, 0x14000


def build(code=b"BPEE", title=False):
    d = bytearray(0x20000)
    d[0xAC:0xB0] = code
    case = str.title if title else str.upper

    def put(o, b):
        d[o:o + len(b)] = b

    for base, size, names in ((SPECIES, 11, ["bulbasaur", "ivysaur", "venusaur"]),
                              (MOVES, 13, ["pound", "karate chop", "double slap"]),
                              (ABILITIES, 13, ["stench", "drizzle", "speed boost"]),
                              (ITEMS, 44, ["master ball", "ultra ball", "great ball"])):
        for k, n in enumerate(names, 1):
            put(base + k * size, text.encode(case(n)))
    for k in (1, 2, 3):
        struct.pack_into("<H", d, ITEMS + k * 44 + 14, k)
    for k, s in enumerate([(45, 49, 49, 45, 65, 65, 12, 3), (60, 62, 63, 60, 80, 80, 12, 3),
                           (80, 82, 83, 80, 100, 100, 12, 3)], 1):
        put(STATS + k * 28, bytes(s))
    for k, s in enumerate([(0, 40, 0, 100, 35), (43, 50, 1, 100, 25), (0, 15, 0, 85, 10)], 1):
        put(MOVE_DATA + k * 12, bytes(s))
    return d


@pytest.mark.parametrize("code", CODES)
def test_doctor_reads_the_name_tables(code):
    rep = doctor.run(Rom(bytes(build(code)), "x.gba"))
    t = rep["tables"]
    for name, off in (("species_names", SPECIES), ("move_names", MOVES), ("ability_names", ABILITIES),
                      ("items", ITEMS), ("base_stats", STATS), ("move_data", MOVE_DATA)):
        assert t[name]["found"] and t[name]["offset"] == off, name
    assert t["items"]["entries"] == emerald.NUM_ITEMS[code.decode()]
    assert not t["trainers"]["found"] and not t["maps"]["found"]
    assert rep["verdict"].startswith("partly readable: 6 of 8")
    out = doctor.render(rep)
    assert "TABLE    species_names: 0x1000, 412 entries (BULBASAUR, IVYSAUR, VENUSAUR)" in out


def test_a_single_chance_match_is_not_a_data_table():
    d = build()
    d[MOVE_DATA + 12:MOVE_DATA + 29] = bytes(17)  # only the third signature is left
    rep = doctor.run(Rom(bytes(d), "x.gba"))
    assert not rep["tables"]["move_data"]["found"]


def test_longer_item_table_is_a_hack_sign():
    d = build()
    for k in range(377, 380):
        struct.pack_into("<H", d, ITEMS + k * 44 + 14, k)
    rep = doctor.run(Rom(bytes(d), "x.gba"))
    assert "items: 380 entries, retail has 377" in rep["hack_signs"]


@pytest.mark.parametrize("code", CODES)
def test_noise_does_not_crash(code):
    d = bytearray(os.urandom(0x40000))
    d[0xAC:0xB0] = code
    doctor.render(doctor.run(Rom(bytes(d), "noise.gba")))


@pytest.mark.parametrize("code,ok", [(b"BPEE", True), (b"BPRE", False)])
def test_no_music_value_by_game(code, ok):
    d = bytearray(0x1000)
    d[0xAC:0xB0] = code
    struct.pack_into("<IIIIHH", d, 0x100, 0x08000200, 0x08000300, 0, 0, 0x7FFF, 1)
    assert fr._hdr_ok(Rom(bytes(d)), 0x100) is ok


@pytest.mark.parametrize("command", ["extract", "export"])
def test_export_and_extract_still_refuse(tmp_path, command):
    p = tmp_path / "e.gba"
    p.write_bytes(bytes(build()))
    assert cli.main([command, str(p), str(tmp_path / "out")]) == 2
    assert not (tmp_path / "out").exists()


@pytest.mark.skipif(not os.environ.get("UPC_EMERALD_ROM"), reason="set UPC_EMERALD_ROM to a clean Ruby, Sapphire or Emerald")
def test_clean_retail_rom():
    rep = doctor.run(Rom.load(os.environ["UPC_EMERALD_ROM"]))
    assert not rep["problems"] and not rep["hack_signs"], rep
    assert rep["verdict"].startswith("clean retail ROM")


def test_trainer_delta_writes_only_changed_parties(tmp_path, monkeypatch):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "include/constants/opponents.h").write_text("#define TRAINER_NONE 0\n#define TRAINER_A 1\n#define TRAINER_B 2\n")
    (tmp_path / "include/constants/species.h").write_text("#define SPECIES_RATTATA 19\n")
    (tmp_path / "include/constants/moves.h").write_text("#define MOVE_TACKLE 33\n")
    (tmp_path / "include/constants/items.h").write_text("")
    stock = ("=== TRAINER_NONE ===\nName: PH\n\nRattata\nLevel: 1\n\n=== TRAINER_A ===\nName: A\nClass: Hiker\nPic: Hiker\n"
             "AI: Basic Trainer\n\nRattata\nLevel: 5\n\n=== TRAINER_B ===\nName: B\nClass: Hiker\nPic: Hiker\n\nRattata\nLevel: 6\n")
    (tmp_path / "src/data/trainers.party").write_text(stock)
    from upc.export import TABLES
    monkeypatch.setitem(TABLES["species"], "19", "SPECIES_RATTATA")

    def tr(i, level):
        return {"id": i, "name": "X", "party_flags": 0, "trainer_class": 2, "gender_music": 0, "pic": 0, "items": [0] * 4,
                "double_battle": 0, "ai_flags": 7, "party": [{"iv": 0, "level": level, "species": 19}]}
    vanilla, hack = object(), object()
    recs = {id(vanilla): [tr(0, 1), tr(1, 5), tr(2, 6)], id(hack): [tr(0, 1), tr(1, 5), tr(2, 9)]}
    monkeypatch.setattr(emerald, "trainer_table", lambda rom: {"entries": 3})
    monkeypatch.setattr(fr, "read_trainers", lambda rom, n=0: recs[id(rom)])
    assert emerald.export_trainers(vanilla, tmp_path, base=vanilla)["changed"] == []
    rep = emerald.export_trainers(hack, tmp_path, base=vanilla)
    assert rep["changed"] == ["TRAINER_B"]
    t = (tmp_path / "src/data/trainers.party").read_text()
    assert "Level: 9" in t and "AI: Basic Trainer" in t and "Level: 5" in t
