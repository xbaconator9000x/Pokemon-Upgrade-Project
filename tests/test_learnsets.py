"""Learnset, evolution, egg move and text export tests on a synthetic ROM and a synthetic expansion tree."""
import json
import struct
from pathlib import Path

from upc import export_learnsets as el
from upc import export_text as et
from upc import firered_data as fd
from upc.rom import Rom


def synth_rom() -> Rom:
    """A zero-filled 'ROM' holding just the tables the readers anchor on: Bulbasaur and Ivysaur rows."""
    d = bytearray(0x20000)
    # level-up lists and the pointer table (412 pointers, species 1 -> Bulbasaur's list)
    bulb = struct.pack("<4H", 33 | 1 << 9, 45 | 4 << 9, 73 | 7 << 9, 0xFFFF)
    ivy = struct.pack("<4H", 33 | 1 << 9, 45 | 1 << 9, 73 | 7 << 9, 0xFFFF)
    d[0x100:0x108] = bulb
    d[0x110:0x118] = ivy
    for sp in range(412):
        struct.pack_into("<I", d, 0x1000 + 4 * sp, 0x08000000 + (0x110 if sp == 2 else 0x100))
    # evolutions: Bulbasaur -> Ivysaur at 16, Ivysaur -> Venusaur at 32
    ev = 0x4000
    struct.pack_into("<4H", d, ev + 40, 4, 16, 2, 0)
    struct.pack_into("<4H", d, ev + 80, 4, 32, 3, 0)
    # TM/HM move list and learnsets
    struct.pack_into("<58H", d, 0x8000, *([264, 337, 352, 347] + list(range(1, 55))))
    struct.pack_into("<3Q", d, 0x9000, 0, fd.TMHM_MASK, fd.TMHM_MASK)
    # tutors
    struct.pack_into("<15H", d, 0xA000, 5, 14, 25, 34, 38, 68, 69, 102, 118, 135, 138, 86, 153, 157, 164)
    struct.pack_into("<4H", d, 0xA100, 0, fd.TUTOR_MASK, fd.TUTOR_MASK, fd.TUTOR_MASK)
    # egg moves
    struct.pack_into("<6H", d, 0xB000, 20001, 113, 130, 20004, 52, 0xFFFF)
    return Rom(bytes(d), "synthetic")


def test_readers_on_synthetic_rom():
    r = synth_rom()
    lu = fd.read_level_up(r)
    assert lu[1] == [(1, 33), (4, 45), (7, 73)]
    assert lu[2][1] == (1, 45)
    assert fd.read_evolutions(r)[1] == [{"method": 4, "param": 16, "species": 2}]
    assert fd.read_tmhm_moves(r)[:2] == [264, 337]
    assert 264 in fd.read_tmhm_learnsets(r)[1] or len(fd.read_tmhm_learnsets(r)[1]) > 0
    moves, tut = fd.read_tutors(r)
    assert moves[1] == 14 and tut[1] == [14, 34, 38, 102, 164]
    assert fd.read_egg_moves(r) == {1: [113, 130], 4: [52]}


def test_evolution_entries_maps_methods():
    rep = {}
    sp = lambda i: {2: "SPECIES_IVYSAUR", 3: "SPECIES_X", 4: "SPECIES_Y", 5: "SPECIES_Z"}.get(i)
    it = lambda i: "ITEM_FIRE_STONE" if i == 82 else None
    evos = [{"method": 4, "param": 16, "species": 2}, {"method": 7, "param": 82, "species": 3},
            {"method": 5, "param": 0, "species": 4}, {"method": 3, "param": 0, "species": 5},
            {"method": 14, "param": 20, "species": 3}, {"method": 13, "param": 20, "species": 4}, {"method": 99, "param": 0, "species": 2}]
    out = el.evolution_entries(290, evos, sp, it, rep)
    assert out[0] == "{EVO_LEVEL, 16, SPECIES_IVYSAUR}"
    assert out[1] == "{EVO_ITEM, ITEM_FIRE_STONE, SPECIES_X}"
    assert out[2] == "{EVO_TRADE, 0, SPECIES_Y}"
    assert "IF_TIME, TIME_NIGHT" in out[3] and "IF_MIN_FRIENDSHIP" in out[3]
    assert out[4] == "{EVO_SPLIT_FROM_EVO, SPECIES_Y, SPECIES_X}"
    assert rep["unmapped"] == ["species 290: evolution method 99 (0, 0)"]


def test_cfru_evolution_methods():
    rep = {"unmapped": []}
    sp, it, mv = (lambda i: f"SPECIES_{i}"), (lambda i: f"ITEM_{i}"), (lambda i: f"MOVE_{i}")
    evos = [{"method": 26, "param": 246, "species": 5}, {"method": 21, "param": 33, "species": 6}, {"method": 35, "param": 36, "species": 7, "extra": 728},
            {"method": 28, "param": 25, "species": 8, "extra": 0x1114}, {"method": 16, "param": 50, "species": 9}, {"method": 27, "param": 223, "species": 1}]
    out = el.evolution_entries(1, evos, sp, it, rep, mv)
    assert out == ["{EVO_LEVEL, 0, SPECIES_5, CONDITIONS({IF_KNOWS_MOVE, MOVE_246})}", "{EVO_LEVEL, 33, SPECIES_6, CONDITIONS({IF_GENDER, MON_FEMALE})}",
                   "{EVO_LEVEL, 36, SPECIES_7, CONDITIONS({IF_HOLD_ITEM, ITEM_728})}", "{EVO_LEVEL, 25, SPECIES_8, CONDITIONS({IF_UPC_HOURS, 17, 20})}",
                   "{EVO_LEVEL, 50, SPECIES_9, CONDITIONS({IF_WEATHER, WEATHER_RAIN})}", "{EVO_LEVEL, 50, SPECIES_9, CONDITIONS({IF_WEATHER, WEATHER_FOG})}",
                   "{EVO_LEVEL, 0, SPECIES_1, CONDITIONS({IF_SPECIES_IN_PARTY, SPECIES_223})}"]
    assert rep["unmapped"] == []


def test_items_used_to_evolve_work_from_the_bag(tmp_path):
    (tmp_path / "src/data").mkdir(parents=True)
    p = tmp_path / "src/data/items.h"
    p.write_text("    [ITEM_METAL_COAT] =\n    {\n        .type = EVO_HELD_ITEM_TYPE,\n        .fieldUseFunc = EVO_HELD_ITEM_FIELD_FUNC,\n    },\n")
    assert el._usable_items(tmp_path, {"ITEM_METAL_COAT"}) == ["ITEM_METAL_COAT"]
    t = p.read_text()
    assert "ItemUseOutOfBattle_EvolutionStone" in t and "ITEM_USE_PARTY_MENU" in t and "gItemEffect_EvoItem" in t


def test_evo_span_skips_preprocessor_branches():
    body = ("        .evolutions = EVOLUTION({EVO_LEVEL, 20, SPECIES_A},\n"
            "                            #if X\n                                {EVO_SPLIT, SPECIES_A, SPECIES_B, CONDITIONS({C, 1})}),\n"
            "                            #else\n                                {EVO_SPLIT, SPECIES_A, SPECIES_B}),\n"
            "                            #endif\n    },\n")
    (s, e, tail), = list(el._evo_span(body))
    assert tail and body[e:].lstrip().startswith("},")


def make_tree(tmp: Path) -> Path:
    for sub in ("src/data/pokemon/species_info", "src/data/pokemon/level_up_learnsets", "include/constants", "include/config"):
        (tmp / sub).mkdir(parents=True)
    (tmp / "src/data/pokemon/species_info/gen_1_families.h").write_text(
        "    [SPECIES_BULBASAUR] =\n    {\n        .speciesName = _(\"Bulbasaur\"),\n"
        "        .levelUpLearnset = sBulbasaurLevelUpLearnset,\n"
        "        .evolutions = EVOLUTION({EVO_LEVEL, 15, SPECIES_IVYSAUR}),\n    },\n")
    (tmp / "src/data/pokemon/level_up_learnsets/gen_1.h").write_text(
        "static const struct LevelUpMove sBulbasaurLevelUpLearnset[] = {\n    LEVEL_UP_MOVE( 1, MOVE_TACKLE),\n    LEVEL_UP_END\n};\n")
    (tmp / "include/constants/species.h").write_text("")
    (tmp / "include/constants/moves.h").write_text("")
    (tmp / "include/constants/items.h").write_text("")
    return tmp


def test_level_up_and_evolutions_roundtrip(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    monkeypatch.setattr(fd, "read_level_up", lambda rom: {1: [(1, 33), (4, 45)]})
    monkeypatch.setattr(fd, "read_evolutions", lambda rom: {1: [{"method": 4, "param": 16, "species": 2}]})
    r = Rom(bytes(0x100), "x")
    rep = el.export_level_up(r, tree, dry_run=True)
    assert rep["difference_counts"] == {"level_up": 1}
    assert "MOVE_GROWL" not in (tree / "src/data/pokemon/level_up_learnsets/gen_1.h").read_text()
    el.export_level_up(r, tree)
    assert "LEVEL_UP_MOVE( 4, MOVE_GROWL)" in (tree / "src/data/pokemon/level_up_learnsets/gen_1.h").read_text()
    assert el.export_level_up(r, tree, dry_run=True)["difference_counts"] == {}
    assert el.export_evolutions(r, tree, dry_run=True)["difference_counts"] == {"evolutions": 1}
    el.export_evolutions(r, tree)
    assert "{EVO_LEVEL, 16, SPECIES_IVYSAUR}" in (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    assert el.export_evolutions(r, tree, dry_run=True)["difference_counts"] == {}


def test_text_helpers():
    assert et.title("POKé BALL") == "Poké Ball"
    assert et.title("HO-OH") == "Ho-Oh"
    assert et.norm("Pokémon\\nin a\\pbox") == et.norm("POKéMON IN A BOX")
    rep = {}
    body = '        .name = COMPOUND_STRING("Pound"),\n        .description = COMPOUND_STRING(\n            "Old\\n"\n            "text."),\n'
    new = et.text_field(body, "description", "COMPOUND_STRING", "New words\\nhere.", rep, "MOVE_POUND", False, True)
    assert '"New words\\n"' in new and '"here."' in new
    assert rep["differences"]["description"] == ["MOVE_POUND"]
    assert et.text_field(new, "description", "COMPOUND_STRING", "NEW WORDS HERE.", {}, "x", False, True) == new
    assert et.text_field(body, "name", "COMPOUND_STRING", "POUND", {}, "x", False, False) == body


def test_item_line_add_change_remove():
    rep = {}
    body = "        .expYield = 64,\n"
    added = et._item_line(body, "itemRare", "ITEM_LEFTOVERS", rep, "S", False, "expYield")
    assert ".itemRare = ITEM_LEFTOVERS," in added
    changed = et._item_line(added, "itemRare", "ITEM_ORAN_BERRY", rep, "S", False, "expYield")
    assert "ITEM_ORAN_BERRY" in changed and "LEFTOVERS" not in changed
    assert "itemRare" not in et._item_line(changed, "itemRare", None, rep, "S", False, "expYield")


def test_tmhm_moves_rewrite(tmp_path, monkeypatch):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/tms_hms.h").write_text(
        "#define FOREACH_TM(F) \\\n    F(FOCUS_PUNCH) \\\n    F(DRAGON_CLAW)\n\n#define FOREACH_HM(F) \\\n    F(CUT) \\\n    F(FLY)\n")
    (tmp_path / "include/constants/moves.h").write_text("")
    monkeypatch.setattr(fd, "NUM_TM", 2)
    monkeypatch.setattr(fd, "read_tmhm_moves", lambda rom: [264, 337, 15, 19])  # Focus Punch, Dragon Claw, Cut, Fly
    r = Rom(bytes(0x100), "x")
    assert el.export_tmhm_moves(r, tmp_path, dry_run=True)["difference_counts"] == {}
    monkeypatch.setattr(fd, "read_tmhm_moves", lambda rom: [264, 337, 15, 57])  # HM02 becomes Surf
    assert el.export_tmhm_moves(r, tmp_path, dry_run=True)["difference_counts"] == {"foreach_hm": 1}
    el.export_tmhm_moves(r, tmp_path)
    assert "F(SURF)" in (tmp_path / "include/constants/tms_hms.h").read_text()
    assert el.export_tmhm_moves(r, tmp_path, dry_run=True)["difference_counts"] == {}


def test_anchor_vote_survives_an_edited_first_entry():
    from upc import firered
    d = bytearray(0x1000)
    a, b, c = bytes([1, 2, 3, 4, 5]), bytes([6, 7, 8, 9, 10]), bytes([11, 12, 13, 14, 15])
    base = 0x200
    d[base + 5:base + 10] = a  # entry 1
    d[base + 10:base + 15] = b
    d[base + 15:base + 20] = c
    cands = [(a, 5), (b, 10), (c, 15)]
    assert firered.anchor_vote(Rom(bytes(d), "x"), cands, "t") == base
    d[base + 5:base + 10] = bytes(5)  # the first entry was edited: the other two still agree
    assert firered.anchor_vote(Rom(bytes(d), "x"), cands, "t") == base
    try:
        firered.anchor_vote(Rom(bytes(0x100), "x"), cands, "t")
    except Exception as e:
        assert "could not anchor" in str(e)
    else:
        raise AssertionError("expected an anchor failure")


def test_level_up_anchor_with_edited_bulbasaur():
    r = synth_rom()
    d = bytearray(r.data)
    d[0x100:0x102] = struct.pack("<H", 99 | 1 << 9)  # Bulbasaur's first move edited
    # the table in the synthetic ROM points species 2 (Ivysaur) at a list with levels 1,1,1 in vanilla; give it that shape
    d[0x110:0x118] = struct.pack("<4H", 33 | 1 << 9, 45 | 1 << 9, 73 | 1 << 9, 0xFFFF)
    lu = fd.read_level_up(Rom(bytes(d), "x"))
    assert lu[2][2] == (1, 73)
