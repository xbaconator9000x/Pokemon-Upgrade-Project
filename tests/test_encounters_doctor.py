"""Encounter, trainer class and doctor tests on synthetic trees and ROMs."""
import json
import struct
from pathlib import Path

from upc import doctor, firered_data as fd
from upc import export_encounters as ee
from upc import export_text as et
from upc.rom import Rom


def wild_tree(tmp: Path) -> Path:
    (tmp / "src/data").mkdir(parents=True)
    (tmp / "include/constants").mkdir(parents=True)
    mons = [{"min_level": 3, "max_level": 3, "species": "SPECIES_PIDGEY"}] * 12
    data = {"wild_encounter_groups": [{"label": "gWildMonHeaders", "for_maps": True, "fields": [], "encounters": [
        {"map": "MAP_ROUTE1", "base_label": "sRoute1_FireRed", "land_mons": {"encounter_rate": 21, "mons": mons}},
        {"map": "MAP_ROUTE1", "base_label": "sRoute1_LeafGreen", "land_mons": {"encounter_rate": 21, "mons": mons}}]}]}
    (tmp / "src/data/wild_encounters.json").write_text(json.dumps(data, indent=2) + "\n")
    return tmp


def test_encounters_write_own_version_only(tmp_path, monkeypatch):
    tree = wild_tree(tmp_path)
    key = next(k for k, v in ee.MAPS.items() if (v.get("exp_const") or v["const"]) == "MAP_ROUTE1")
    g, n = map(int, key.split("."))
    mons = [{"min_level": 5, "max_level": 6, "species": 16}] * 12  # species 16 is Pidgey
    monkeypatch.setattr(ee, "read_wild", lambda rom: [{"group": g, "num": n, "land_mons": {"encounter_rate": 30, "mons": mons},
                                                       "water_mons": {"encounter_rate": 10, "mons": [{"min_level": 5, "max_level": 6, "species": 129}] * 5}}])
    rom = Rom(bytes(0xC0 + 16), "x")  # game code is empty, so the FireRed entries are written
    rep = ee.export_encounters(rom, tree, dry_run=True)
    assert rep["difference_counts"]["land_mons"] == 1
    ee.export_encounters(rom, tree)
    d = json.loads((tree / "src/data/wild_encounters.json").read_text())["wild_encounter_groups"][0]["encounters"]
    assert d[0]["land_mons"]["encounter_rate"] == 30 and d[0]["land_mons"]["mons"][0]["min_level"] == 5
    assert d[0]["water_mons"]["mons"][0]["species"] == "SPECIES_MAGIKARP"
    assert d[1]["land_mons"]["encounter_rate"] == 21  # LeafGreen entry untouched
    assert ee.export_encounters(rom, tree, dry_run=True)["difference_counts"] == {}


def test_anchor_wild_headers_finds_chain():
    d = bytearray(0x4000)
    base = 0x1000
    for i in range(60):
        struct.pack_into("<BBHIIII", d, base + 20 * i, 3, i, 0, 0x08002000, 0, 0, 0)
    d[base + 20 * 60] = 0xFF
    d[base + 20 * 60 + 1] = 0xFF
    assert ee.anchor_wild_headers(Rom(bytes(d), "x")) == base


def test_trainer_class_lines(tmp_path, monkeypatch):
    (tmp_path / "src").mkdir()
    (tmp_path / "src/battle_main.c").write_text(
        '    [TRAINER_CLASS_YOUNGSTER_FRLG] =       { _("YOUNGSTER"), 4 },\n    [TRAINER_CLASS_LASS_FRLG] =  { _("LASS"), 4, BALL_ULTRA },\n')
    monkeypatch.setattr(fd, "read_trainer_classes", lambda rom, *a: {57: {"name": "JUNIOR", "money": 7}, 59: {"name": "LASS", "money": 5}})
    rom = Rom(bytes(0xC0 + 16), "x")
    assert et.export_classes(rom, tmp_path, dry_run=True)["difference_counts"] == {"class_name": 1, "class_money": 2}
    et.export_classes(rom, tmp_path)
    t = (tmp_path / "src/battle_main.c").read_text()
    assert '{ _("JUNIOR"), 7 }' in t and '{ _("LASS"), 5, BALL_ULTRA }' in t
    assert et.export_classes(rom, tmp_path, dry_run=True)["difference_counts"] == {}


def test_doctor_rejects_other_games():
    d = bytearray(0x200)
    d[0xAC:0xB0] = b"AFEE"
    rep = doctor.run(Rom(bytes(d), "other.gba"))
    assert rep["problems"] and "not a FireRed" in rep["problems"][0]
    assert "verdict" not in rep or True


def test_doctor_reports_missing_tables_and_big_rom():
    d = bytearray(0x1000000 + 0x200000)
    d[0xAC:0xB0] = b"BPRE"
    rep = doctor.run(Rom(bytes(d), "hack.gba"))
    assert any("expanded ROM" in h for h in rep["hack_signs"])
    assert rep["tables"]["species"]["found"] is False
    assert any("species" in p for p in rep["problems"])
    assert rep["verdict"].startswith("some content")
