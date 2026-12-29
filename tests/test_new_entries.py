"""Names shortened to fit the ROM, forms told apart, and the moves, items and species that are the hack's own."""
import json
import shutil
from pathlib import Path

import pytest

from upc import battle_scripts as bs, export_new, firered, firered_data as fd, relink, species_names as sn
from upc.export import TABLES
from upc.export_effects import EFFECTS
from upc.rom import Rom

ROMS = Path("/home/claude/rom")
CACHE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
tree_ = pytest.mark.skipif(not CACHE.exists(), reason="needs the expansion")


@pytest.fixture(autouse=True)
def tables():
    from upc.export_species import ST
    keep = {k: dict(v) for k, v in TABLES.items()}, {k: dict(v) if isinstance(v, dict) else v for k, v in ST.items()}
    yield
    for d in (sn.RENUMBERED, sn.LOST, sn.UNMATCHED, sn.SHORTENED):
        d.clear()
    for t, k in ((TABLES, keep[0]), (ST, keep[1])):
        for n, v in k.items():
            if isinstance(v, dict):
                t[n].clear()
                t[n].update(v)


def rom(name):
    p = ROMS / f"{name}.gba"
    if not p.exists() or not CACHE.exists():
        pytest.skip("no ROM or no expansion")
    return Rom(p.read_bytes())


def test_shortened():
    full = {"High Horsepower": "A", "Kowtow Cleave": "B", "Grassy Terrain": "C", "Grassy Glide": "D", "Toxic": "E", "Toxic Thread": "F"}
    assert sn.shortened("HiHorsepower", full) == "A"
    assert sn.shortened("Kow. Cleave", full) == "B"
    assert sn.shortened("Gras Terrain", full) == "C"
    assert sn.shortened("Solar Flame", full) is None


def test_names_of_a_cfru_hack():
    r = rom("radicalred")
    sn.apply(r, CACHE)
    sn.apply_moves(r, CACHE)
    assert set(sn.UNMATCHED["moves"].values()) == {"Leech Fang", "Metal Bash", "Aqua Fang", "Astral Bomb", "Banned Spell", "Sonic Slash", "DracoBarrage"}
    assert firered.species_count(r) == 1376
    sp = TABLES["species"]
    assert sp["1208"] == "SPECIES_MEOWTH_GALAR" and sp["1271"] == "SPECIES_GROWLITHE_HISUI" and sp["546"].startswith("SPECIES_ARCEUS")
    assert 1276 in sn.LOST and 1375 in sn.LOST          # Doduo's other form and Chillet
    m = fd.machines(r)
    assert (m["tm"], m["hm"], m["tutors"], m["tutor_row"]) == (120, 8, 128, 16)
    assert len(fd.read_tmhm_learnsets(r)) == 1375


def test_no_two_species_share_a_slot():
    r = rom("ghostgrey")
    sn.apply(r, CACHE)
    used = [TABLES["species"][str(i)] for i in sn.hack_names(r) if str(i) in TABLES["species"]]
    assert len(used) == len(set(used)) and TABLES["species"]["287"] == "SPECIES_BLASTOISE" != TABLES["species"]["9"]


def test_vanilla_changes_nothing():
    r = rom("fr10")
    before = {k: dict(TABLES[k]) for k in ("species", "moves", "items")}
    sn.apply(r, CACHE)
    sn.apply_moves(r, CACHE)
    assert not sn.LOST and not sn.UNMATCHED["moves"] and not sn.UNMATCHED["items"]
    assert TABLES["species"] == before["species"]


def test_effects_of_the_hacks_own_scripts():
    r = rom("odyssey")
    mv = {m["name"]: m for m in firered.read_moves(r, 477)}
    of = lambda n: bs.choose(r, mv[n], EFFECTS["effects"].get(str(mv[n]["effect"])), lambda e: EFFECTS["effects"].get(str(e)))[0]
    assert of("Cell Shield")["additional"] == [{"attack": "1", "defense": "1", "spDef": "1", "moveEffect": "STAT_CHANGE_EFFECT_PLUS"}]
    assert of("Fukubari")["additional"][0]["moveEffect"] == "MOVE_EFFECT_SLEEP"
    assert of("Azure Flood")["effect"] == "EFFECT_HIT"            # FireRed's effect 55 raises accuracy
    assert of("Thunderbolt") == EFFECTS["effects"]["6"]


def test_entries_are_written(tmp_path):
    r = rom("odyssey")
    for f in ("include/constants", "src/data", "include/graphics.h", "data/battle_anim_scripts.s"):
        s, d = CACHE / f, tmp_path / f
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(s, d) if s.is_dir() else shutil.copyfile(s, d)
    sn.apply(r, tmp_path)
    sn.apply_moves(r, tmp_path)
    rep = export_new.add(r, tmp_path)
    assert rep["moves"]["Water Bomb"] == "MOVE_UPC_WATER_BOMB" and rep["items"]["Tent"] == "ITEM_UPC_TENT"
    h = (tmp_path / "include/constants/moves.h").read_text()
    assert h.index("MOVE_UPC_WATER_BOMB") < h.index("MOVES_COUNT_GEN9,")
    assert "[ITEM_UPC_TENT] =" in (tmp_path / "src/data/items.h").read_text()
    assert TABLES["moves"]["409"] == "MOVE_UPC_WATER_BOMB"


def test_relinked_routines():
    r, base = rom("unbound"), rom("fr10")
    import json
    link = relink.Linker(r.data, base.data)
    assert link.targets()
    assert all(isinstance(v, tuple) and len(v) == 2 for v in relink.WRAPPERS.values())
    assert json.loads(json.dumps(sorted(relink.SAFE)))


def test_an_added_species_is_an_entry_of_its_own(tmp_path):
    r = rom("ashgray")
    for f in ("include/constants", "src/data", "graphics/pokemon/tentacruel", "graphics/pokemon/onix", "data/battle_anim_scripts.s", "include/graphics.h"):
        s, d = CACHE / f, tmp_path / f
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(s, d) if s.is_dir() else shutil.copyfile(s, d)
    sn.apply(r, tmp_path)
    sn.apply_moves(r, tmp_path)
    rep = export_new.add(r, tmp_path)
    assert len(rep["species"]) == 3
    c = TABLES["species"]["253"]
    t = (tmp_path / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    from upc.export_species import _blocks
    got = {n: t[a:b] for n, a, b in _blocks(t, "SPECIES_")}
    assert got[c].count(".baseHP") == 1 == got["SPECIES_ONIX"].count(".baseHP") and ".evolutions" not in got[c] and ".formSpeciesIdTable" not in got[c]


@tree_
def test_species_written_by_a_macro_get_an_entry_with_fields(tmp_path):
    from upc import unroll
    from upc.export_species import _blocks
    d = CACHE / "src/data/pokemon/species_info"
    for f, want in (("gen_2_families.h", "SPECIES_UNOWN_B"), ("gen_6_families.h", "SPECIES_FLOETTE_RED"), ("gen_8_families.h", "SPECIES_ALCREMIE_STRAWBERRY_RUBY_CREAM")):
        t, done = unroll.unroll((d / f).read_text())
        got = {n: t[a:b] for n, a, b in _blocks(t, "SPECIES_")}
        assert want in done and got[want].count("        .baseHP ") == 1 == got[want].count(".speciesName") and "##" not in got[want] and "\\\n" not in got[want]
        assert unroll.unroll(t) == (t, [])


def test_a_family_known_by_another_name_is_kept(tmp_path):
    from upc import prune_species
    r = rom("radicalred")
    (tmp_path / "include").mkdir()
    shutil.copytree(CACHE / "include/constants", tmp_path / "include/constants")
    shutil.copytree(CACHE / "src/data/pokemon", tmp_path / "src/data/pokemon")
    used, fam = prune_species.in_use(r, tmp_path), prune_species.families(tmp_path)
    for f in ("P_FAMILY_PUMPKABOO", "P_FAMILY_WISHIWASHI", "P_FAMILY_DEOXYS"):
        assert fam[f] & used, f

def test_a_layout_only_a_script_uses_is_named_and_written(tmp_path):
    """Seafoam B4F with its current stopped has no map header of its own: the script names it by FireRed's number."""
    from upc import firered, export_scripts as xs
    r = rom("radicalred")
    maps = firered.read_maps(r)
    lay = firered.layout_by_id(r, maps, 279)
    assert (lay["width"], lay["height"]) == (38, 24) and firered.layout_by_id(r, maps, 2399) is None
    p = xs.Plan.__new__(xs.Plan)
    p.rom, p.rom_maps, p.rep = r, maps, {}
    assert p._value("setmaplayoutindex", "index", 279) == "LAYOUT_SEAFOAM_ISLANDS_B4F_CURRENT_STOPPED" and 279 in xs.SCRIPT_LAYOUTS
    assert p._value("setmaplayoutindex", "index", 2399) == "LAYOUT_NONE"
    assert p._value("setstepcallback", "stepCbId", 4) == "STEP_CB_ICEFALL_CAVE"


@tree_
def test_every_firered_movement_becomes_a_step():
    """A movement the expansion has no word for used to vanish, and the character ended a tile short."""
    import re
    from upc import export_scripts as xs
    have = set(re.findall(r"create_movement_action (\w+)", (CACHE / "asm/macros/movement.inc").read_text()))
    for m in set(xs.MOVE["macro"].values()):
        assert m in have or set(xs.MOVE_STAND_INS[m]) <= have, m


def test_maps_the_expansion_names_differently_are_still_reached():
    from upc import translate
    assert translate._MAP_NAMES["2.59"] == "MAP_NAVEL_ROCK_HARBOR_FRLG" and translate._MAP_NAMES["1.39"] == "MAP_VICTORY_ROAD_1F_FRLG"


def test_expandable_tutors_are_read():
    moves, learn = fd.read_tutors(rom("ghostgrey"))
    assert len(moves) == 35 and moves[5:8] == [7, 8, 9] and learn[1] and max(learn) > 300


@tree_
def test_more_than_255_object_palettes_can_be_searched():
    from upc.export_newobjects import _wide_palette_search
    t = _wide_palette_search((CACHE / "src/event_object_movement.c").read_text())
    assert "u8 i = FindObjectEventPaletteIndexByTag" not in t and "u16 i = FindObjectEventPaletteIndexByTag" not in t
    f = t[t.index("static u32 FindObjectEventPaletteIndexByTag(u16 tag)\n{"):]
    assert "u32 i;" in f[:200] and "return 0xFFFF;" in f[:400]


@tree_
def test_no_entry_swallows_the_next():
    from upc.export_species import _blocks
    from upc.export_learnsets import _move_description
    t = (CACHE / "src/data/moves_info.h").read_text()
    b = list(_blocks(t, "MOVE_"))
    assert len(b) > 900 and all(x[2] <= y[1] for x, y in zip(b, b[1:]))
    assert "BINDING_TURNS" not in _move_description(t, "INFESTATION")


def test_a_group_of_new_maps_stays_within_a_signed_byte(tmp_path):
    from upc import export_newmaps as nm, firered
    from upc.export_maps import T
    import copy
    r = rom("ghostgrey")
    (tmp_path / "data/maps").mkdir(parents=True)
    shutil.copyfile(CACHE / "data/maps/map_groups.json", tmp_path / "data/maps/map_groups.json")
    (tmp_path / "data/event_scripts.s").write_text('\t.include "data/maps/PalletTown_Frlg/scripts.inc"\n')
    rep = nm.register(firered.read_maps(r), tmp_path, copy.deepcopy(T), [])
    g = json.loads((tmp_path / "data/maps/map_groups.json").read_text())
    mine = [k for k in g["group_order"] if "UpcHack" in k]
    assert rep["new_maps"] > 256 and len(mine) == 3 and all(len(g[k]) <= 127 for k in g["group_order"]) and len(g["group_order"]) < 127
    assert sum(len(g[k]) for k in mine) == rep["new_maps"]


@tree_
def test_the_trainers_a_hack_put_in_unused_slots_are_carried(tmp_path):
    from upc import export, firered
    for f in ("include/constants", "src/data"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(CACHE / f, tmp_path / f)
    r = rom("ashgray")
    rep = export.export_trainers(firered.read_trainers(r), tmp_path)
    assert rep["slots_added"] > 100
    order = export.trainer_order(tmp_path)
    party = (tmp_path / "src/data/trainers_frlg.party").read_text()
    assert len(order) == len(set(order)) <= 768 and all(f"=== {c} ===" in party for c in order)
    assert "#define TRAINERS_COUNT_FRLG" in (tmp_path / "include/constants/opponents_frlg.h").read_text()
    from upc import savemap
    ids = savemap.trainer_ids(tmp_path)
    assert len(set(ids.values())) == len(ids) > 730
    from upc.export_scripts import trainer_flag
    assert trainer_flag(0x567) == "TRAINER_FLAGS_START + " + export.TABLES["trainers"][str(0x67)]


@tree_
def test_ghost_greys_second_counter(tmp_path):
    from upc import export_rules
    (tmp_path / "src").mkdir()
    shutil.copyfile(CACHE / "src/play_time.c", tmp_path / "src/play_time.c")
    assert export_rules.export_seconds_counter(rom("ghostgrey"), tmp_path) == {"flag": "0x4c8", "variable": "0x40d5"}
    assert export_rules.read_seconds_counter(rom("ashgray")) is None


def test_a_wider_sprite_gets_the_shape_that_goes_with_it():
    from upc.export_newobjects import _shape
    b = "    .width = 16,\n    .height = 32,\n    .oam = &gObjectEventBaseOam_16x32,\n    .subspriteTables = sOamTables_16x32,\n"
    got = _shape(b, 32, 32)
    assert ".oam = &gObjectEventBaseOam_32x32" in got and ".subspriteTables = sOamTables_32x32" in got
    assert _shape(b, 16, 32) == b and _shape(b, 128, 64) == b


def test_every_ai_flag_a_trainer_can_have_is_one_the_expansion_knows():
    import json
    import re
    from pathlib import Path

    import pytest
    h = next(iter((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/include/constants/battle_ai.h")), None)
    if h is None:
        pytest.skip("needs the expansion")
    have = set(re.findall(r"#define (AI_FLAG_\w+)", h.read_text()))
    t = json.loads((Path(__file__).parent.parent / "upc/data/frlg_tables.json").read_text())
    flags = next(v for k, v in t.items() if isinstance(v, dict) and "Check Bad Move" in v.values())
    assert not [n for n in flags.values() if n and "AI_FLAG_" + n.upper().replace(" ", "_") not in have]


def test_a_neighbour_past_the_edge_is_left_out():
    from upc import export_maps as x
    x.SIZES.clear()
    x.SIZES.update({(45, 0): (11, 9), (3, 70): (38, 40)})
    m = {"group": 45, "num": 0}
    try:
        assert x._never_meets(m, {"group": 3, "map": 70, "direction": 2, "offset": 63})
        assert not x._never_meets(m, {"group": 3, "map": 70, "direction": 2, "offset": -10})
    finally:
        x.SIZES.clear()


def test_text_is_read_where_the_hack_points_not_where_it_used_to_be():
    from upc import resolve_strings as r
    enc = lambda s: bytes(0xFE if c == "\n" else 0xBB + ord(c) - 65 for c in s) + b"\xff"
    ptr = lambda o: (0x08000000 + o).to_bytes(4, "little")
    base = bytearray(0x400)
    base[0x100:0x107] = enc("YES\nNO")
    base[0x20:0x2C] = b"\x01\x02\x03\x04" + ptr(0x100) + b"\x05\x06\x07\x08"
    hack = bytearray(base)
    hack[0x100:0x107] = enc("SI\nNO") + b"\xff"          # a leftover translation, no longer pointed at
    hack[0x200:0x208] = enc("YEP\nNO")
    hack[0x24:0x28] = ptr(0x200)
    m = "                0x0000000008000100                gText_YesNo\n"
    assert [c["new"] for c in r.changed_strings(bytes(hack), bytes(base), m)] == ["YEP\\nNO"]
    hack[0x24:0x28] = ptr(0x100)                            # still pointed at: the text in place counts
    assert [c["new"] for c in r.changed_strings(bytes(hack), bytes(base), m)] == ["SI\\nNO"]
    hack[0x20:0x24] = hack[0x28:0x2C] = b"\0\0\0\0"        # everything around the pointer replaced: it may be anything
    hack[0x24:0x28] = ptr(0x200)
    assert r._followed(bytes(base), bytes(hack), 0x100, [0x24]) is None


def test_a_song_moved_to_another_channel_keeps_it(tmp_path):
    from upc import export_music as e
    (tmp_path / "sound").mkdir()
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "sound/song_table.inc").write_text("\tsong mus_dummy, MUSIC_PLAYER_BGM, 0\n\tsong mus_rg_obtain_berry, MUSIC_PLAYER_SE2, 2\n\tsong mus_rg_obtain_tmhm, MUSIC_PLAYER_SE2, 2\n")
    (tmp_path / "include/constants/songs.h").write_text("#endif\n")
    e._register(tmp_path, [(262, None, 0, 0, "edited"), (261, None, None, 2, "edited")], {"skipped": []})
    t = (tmp_path / "sound/song_table.inc").read_text()
    assert "upc_song_262, MUSIC_PLAYER_BGM, 0" in t and "upc_song_261, MUSIC_PLAYER_SE2, 2" in t


def test_a_menu_in_another_order_keeps_its_words():
    from upc import resolve_strings as r
    enc = lambda s: bytes(0 if c == " " else 0xBB + ord(c) - 65 for c in s) + b"\xff"
    base = enc("WITHDRAW ITEM") + enc("DEPOSIT ITEM") + enc("CANCEL")
    a, b = 0, 14
    refs = {a: [0x100], b: [0x108]}
    assert r._swapped(base, {a: enc("DEPOSIT ITEM"), b: enc("WITHDRAW ITEM")}, refs) == {a, b}
    assert r._swapped(base, {a: enc("TAKE OUT"), b: enc("PUT AWAY")}, refs) == set()
