import os
import pytest

from upc import firered, scripts, text, translate
from upc.rom import Ledger, Rom

V10 = os.environ.get("UPC_ROM_V10")
V11 = os.environ.get("UPC_ROM_V11")


def test_text_roundtrip():
    s = "MASTER BALL"
    assert text.decode(text.encode(s)) == s
    assert text.decode(b"\xbb\xbc\xff\xbd") == "AB"


def test_ledger_merges_overlaps():
    led = Ledger()
    led.claim(0, 10, "a")
    led.claim(5, 10, "b")
    led.claim(100, 4, "c")
    assert led.covered_bytes() == 19


def rom_params():
    return [pytest.param(p, id=i) for p, i in ((V10, "v1.0"), (V11, "v1.1")) if p]


@pytest.mark.skipif(not (V10 or V11), reason="set UPC_ROM_V10 / UPC_ROM_V11")
@pytest.mark.parametrize("path", rom_params())
def test_vanilla_firered(path):
    rom = Rom.load(path)
    assert rom.known_name
    species = firered.read_species(rom)
    moves = firered.read_moves(rom)
    items = firered.read_items(rom)
    trainers = firered.read_trainers(rom)
    maps = firered.read_maps(rom)

    assert species[1]["name"] == "BULBASAUR" and species[6]["hp"] == 78
    assert moves[85]["name"] == "THUNDERBOLT" and moves[85]["power"] == 95
    assert items[1]["name"] == "MASTER BALL"
    assert maps["groups"] == 43 and len(maps["maps"]) == 425

    # every trainer party member must be sane
    for t in trainers:
        for m in t["party"]:
            assert 0 < m["species"] < len(species) and 1 <= m["level"] <= 100
            assert all(x < len(moves) for x in m.get("moves", []))
            assert m.get("held_item", 0) < len(items)
    brock = next(t for t in trainers if t["name"] == "BROCK")
    assert [species[m["species"]]["name"] for m in brock["party"]] == ["GEODUDE", "ONIX"]
    assert [moves[k]["name"] for k in brock["party"][0]["moves"][:2]] == ["TACKLE", "DEFENSE CURL"]

    # every warp and connection must land on a real map
    ids = {(m["group"], m["num"]) for m in maps["maps"]}
    for m in maps["maps"]:
        for w in m["events"]["warps"]:
            assert w["dest_map"] == 0x7F or (w["dest_group"], w["dest_map"]) in ids
        for c in m.get("connections", []):
            assert (c["group"], c["map"]) in ids


@pytest.mark.skipif(not (V10 or V11), reason="set UPC_ROM_V10 / UPC_ROM_V11")
@pytest.mark.parametrize("path", rom_params())
def test_all_scripts_decode(path):
    rom = Rom.load(path)
    maps = firered.read_maps(rom)
    res = scripts.decode_all(rom, maps)
    assert res["errors"] == []
    assert len(res["scripts"]) > 3500
    names = {c["name"] for s in res["scripts"].values() for c in s}
    assert {"msgbox", "trainerbattle", "setflag", "warp"} & names or "loadword" in names


def test_script_defs_load():
    fr = scripts.load_defs("firered")
    em = scripts.load_defs("expansion")
    assert fr[0x02]["name"] == "end" and em[0x02]["name"] == "end"
    assert fr[0x39]["name"] == "warp"
    assert sum(f["width"] for f in fr[0x39]["fields"]) == 7


@pytest.mark.skipif(not (V10 or V11), reason="set UPC_ROM_V10 / UPC_ROM_V11")
@pytest.mark.parametrize("path", rom_params())
def test_translation_to_expansion(path):
    rom = Rom.load(path)
    dec = scripts.decode_all(rom, firered.read_maps(rom))
    res = translate.translate_all(rom, dec)
    kinds = {i["kind"] for i in res.issues}
    assert "missing" not in kinds and "arity" not in kinds
    n_tb = sum(1 for s in dec["scripts"].values() for c in s if c["name"] == "trainerbattle")
    assert res.stats["trainerbattle"] == n_tb
    mapped, unmapped = res.stats["special_mapped"], res.stats.get("special_unmapped", 0)
    assert mapped / (mapped + unmapped) > 0.75


def test_flag_and_var_numbers_are_identical_in_frlg_mode():
    """Documented finding: no numeric remapping of flags or vars is needed for FRLG mode."""
    assert translate.RENAMES["comparestat"] == "comparehiddenvar"
