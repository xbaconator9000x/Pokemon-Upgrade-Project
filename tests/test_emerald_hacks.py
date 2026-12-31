"""Emerald hacks: what the hack changed against the clean game, and nothing else. The tests that need the ROM build their own hack out of the clean one."""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from upc import emerald_base, port
from upc.build_plan import EMERALD, Game, party_file
from upc.emerald_scripts import put_block

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path(os.environ.get("UPC_CACHE", Path.home() / ".cache/upc"))
SOURCE = CACHE / "pokeemerald"
CLEAN = SOURCE / "pokeemerald.gba"
needs_clean = pytest.mark.skipif(not (SOURCE / ".upc-built").is_file(), reason="needs the built pret/pokeemerald in the cache")


def test_names():
    n = emerald_base.NAMES
    assert len(n["map_names"]) == 518 and len(n["layouts"]) == 441 and len(n["specials"]) == 527
    assert emerald_base.name("species", 277) == "SPECIES_TREECKO" and emerald_base.name("items", 13) == "ITEM_POTION"
    assert emerald_base.name("items", 52) is None                                        # an unused number
    assert n["steps"]["254"] == "step_end" if "254" in n["steps"] else len(n["steps"]) > 150


def test_a_block_is_replaced_and_its_neighbours_stay():
    t = "A::\n\tlock\n\tend\n\n\t.align 2\nB::\n\t.2byte 1\n\n\t.include \"x.inc\"\n"
    got = put_block(t, "A", ["\tnop", "\tend"])
    assert got == "A::\n\tnop\n\tend\n\n\t.align 2\nB::\n\t.2byte 1\n\n\t.include \"x.inc\"\n"
    assert put_block(got, "B", ["\t.2byte 2"]).endswith("B::\n\t.2byte 2\n\n\t.include \"x.inc\"\n")
    assert put_block(t, "C", ["\tend"]).endswith("C::\n\tend\n")


def test_which_game_a_tree_is_for(tmp_path):
    assert Game(tmp_path).rom == "pokefirered-release" and party_file(tmp_path).name == "trainers_frlg.party"
    (tmp_path / EMERALD).write_text("")
    g = Game(tmp_path)
    assert g.rom == "pokeemerald-release" and "-DEMERALD" in g.cpp and party_file(tmp_path).name == "trainers.party"


def test_a_compiled_game_is_told_from_an_edited_one():
    base = bytes((i * 7 + (i >> 9)) & 255 for i in range(0x1C1000))
    assert not port.compiled_anew(base, base)
    assert port.compiled_anew(bytes(0x1C1000), base)


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    engine = next(iter(sorted(CACHE.glob("pokeemerald-expansion-*"))), None)
    if engine is None:
        pytest.skip("needs the engine in the cache")
    d = tmp_path_factory.mktemp("em") / "tree"
    subprocess.run(["git", "clone", "-q", str(engine), str(d)], check=True)
    (d / EMERALD).write_text("")
    return d


def _export(rom: Path, tree: Path, report: Path) -> dict:
    subprocess.run([sys.executable, "-m", "upc", "export", str(rom), str(tree), "--all", "--modernise", "--keep-all-species", "--no-cries", "--base", str(CLEAN), "--decomp", str(SOURCE),
                    "--report", str(report)], cwd=ROOT, check=True, capture_output=True)
    return json.loads(report.read_text())


@needs_clean
def test_the_clean_game_changes_nothing_but_prices(tree, tmp_path):
    rep = _export(CLEAN, tree, tmp_path / "r.json")
    assert not [k for k, v in rep.items() if "failed" in v]
    assert {k: v["difference_counts"] for k, v in rep.items() if any((v.get("difference_counts") or {}).values())}.keys() - {"species_text", "moves_text", "items_text", "abilities_text"} == {"items"}      # the names are always the game's own
    said = subprocess.run(["git", "status", "--short"], cwd=tree, capture_output=True, text=True, check=True).stdout
    assert not re.search(r" (data/|graphics/(?!pokemon/)|src/data/(?:trainers|wild|region|tilesets|heal))", said)
    subprocess.run(["git", "checkout", "-q", "."], cwd=tree, check=True)
    shutil.rmtree(tree / "save-converter", ignore_errors=True)


@needs_clean
def test_one_change_of_each_kind(tree, tmp_path):
    hack = tmp_path / "hack.gba"
    subprocess.run([sys.executable, str(ROOT / "tools/harness/make_emerald_test.py"), str(CLEAN), str(SOURCE), str(hack)], check=True, capture_output=True)
    rep = _export(hack, tree, tmp_path / "r.json")
    assert not [k for k, v in rep.items() if "failed" in v]
    new = tree / "data/maps/UpcMap0_57"
    m, s = json.loads((new / "map.json").read_text()), (new / "scripts.inc").read_text()
    assert m["layout"] == "LAYOUT_UPC_442" and m["warp_events"][0]["dest_map"] == "MAP_LITTLEROOT_TOWN" and m["bg_events"][1]["item"] == "ITEM_POTION"
    assert "trainerbattle_single TRAINER_CALVIN_1" in s and "\tsetvar VAR_0x8000, SPECIES_TREECKO" in s and "\t.2byte ITEM_TM01\n\tpokemartlistend" in s
    town = json.loads((tree / "data/maps/LittlerootTown/map.json").read_text())
    assert town["warp_events"][0]["dest_map"] == "MAP_UPC_MAP0_57" and town["music"] == "MUS_FOLLOW_ME"
    assert town["object_events"][0].get("local_id")                                       # what the hack left alone keeps its names
    assert '.string "TESTVILLE 1$"' in (tree / "data/maps/LittlerootTown/scripts.inc").read_text()
    party = re.search(r"=== TRAINER_CALVIN_1 ===.*?(?=\n===)", (tree / "src/data/trainers.party").read_text(), re.S)[0]
    assert "Pic: Collector" in party and "SPECIES_PIKACHU" in party and "Class: Youngster" in party
    start = (tree / "src/new_game.c").read_text(), (tree / "src/overworld.c").read_text()
    assert "MAP_GROUP(MAP_UPC_MAP0_57)" in start[0] and "ExecuteTruckSequence;" not in start[1]
    assert "SPECIES_CHARMANDER)" in (tree / "src/starter_choose.c").read_text()
    changed = subprocess.run(["git", "status", "--short"], cwd=tree, capture_output=True, text=True, check=True).stdout
    for f in ("graphics/pokemon/bulbasaur/anim_front.png", "graphics/trainers/front_pics/hiker.png", "graphics/title_screen/", "sound/song_table.inc"):
        assert f in changed
    assert rep["encounters"]["difference_counts"] == {"land_mons": 1} and rep["region_map"]["difference_counts"] == {"place": 1}
