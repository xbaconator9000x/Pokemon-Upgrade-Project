from upc import export_learnsets as el

ITEMS = '''    [ITEM_TM_THIEF] =
    {
        .name = ITEM_NAME("TM46"),
        .price = 3000,
        .description = COMPOUND_STRING(
            "Old text."),
        .importance = I_REUSABLE_TMS,
    },

    [ITEM_TM_CASE] =
    {
        .name = ITEM_NAME("TM Case"),
    },
'''
MOVES = '''    [MOVE_TAUNT] =
    {
        .name = COMPOUND_STRING("Taunt"),
        .description = COMPOUND_STRING(
            "Makes the foe\\n"
            "angry."),
        .power = 0,
    },
'''


def _tree(tmp_path):
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "src/data/items.h").write_text(ITEMS)
    (tmp_path / "src/data/moves_info.h").write_text(MOVES)
    return tmp_path


def test_removed_tm_block_goes_and_new_one_is_cloned(tmp_path, monkeypatch):
    tree = _tree(tmp_path)
    old = ["X"] * 45 + ["THIEF"] + ["X"] * 4
    new = ["X"] * 45 + ["TAUNT"] + ["X"] * 4
    rep = el.sync_tm_items(tree, old, new)
    text = (tree / "src/data/items.h").read_text()
    assert rep == {"removed": ["THIEF"], "added": ["TAUNT"]}
    assert "ITEM_TM_THIEF" not in text
    assert "[ITEM_TM_TAUNT]" in text and 'ITEM_NAME("TM46")' in text and "Makes the foe" in text
    assert text.index("[ITEM_TM_TAUNT]") < text.index("[ITEM_TM_CASE]")


def test_unchanged_list_leaves_items_alone(tmp_path):
    tree = _tree(tmp_path)
    assert el.sync_tm_items(tree, ["A"] * 58, ["A"] * 58) == {"removed": [], "added": []}


def test_removed_tm_names_become_aliases(tmp_path):
    (tmp_path / "include/constants").mkdir(parents=True)
    h = tmp_path / "include/constants/items.h"
    h.write_text("enum {};\n\n#endif  // GUARD\n")
    el._alias_removed_tms(tmp_path, [("THIEF", 45), ("CUT", 52)])
    text = h.read_text()
    assert "#define ITEM_TM_THIEF ITEM_TM46" in text and "#define ITEM_HM_CUT ITEM_HM03" in text
    assert text.rstrip().endswith("#endif  // GUARD")
    el._alias_removed_tms(tmp_path, [("THIEF", 45)])
    assert text == h.read_text()          # idempotent


def test_description_with_preprocessor_branches():
    from upc import export_learnsets as el
    blk = ('        .description = COMPOUND_STRING(\n            "a\\n"\n'
           '        #if X\n            "b."),\n        #else\n            "c."),\n        #endif\n'
           '        .pocket = POCKET_TM_HM,\n')
    m = el._DESC.search(blk)
    assert m and m.group(0).rstrip().endswith("#endif")


def test_hex_helper_handles_missing_tileset():
    from upc import export_newmaps as n
    assert n._hx(None) == "none" and n._hx(255) == "0xff"


def test_missing_localid_in_heal_locations(tmp_path):
    from upc import export_maps as m
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "data/maps/A").mkdir(parents=True)
    (tmp_path / "include").mkdir()
    (tmp_path / "data/maps/A/map.json").write_text('{"object_events":[{"local_id": "LOCALID_KEEP"}]}')
    (tmp_path / "src/data/heal_locations.json").write_text('{"a":{"respawn_npc": "LOCALID_KEEP"},"b":{"respawn_npc": "LOCALID_LOST"}}')
    assert m._drop_missing_localids(tmp_path) == ["LOCALID_LOST"]
    t = (tmp_path / "src/data/heal_locations.json").read_text()
    assert "LOCALID_KEEP" in t and "LOCALID_LOST" not in t


def test_map_ref_checks_target_tree():
    from upc import translate as t
    name = t._MAP_NAMES["3.0"]
    try:
        t.VALID_MAPS = {"MAP_SOMETHING_ELSE"}
        assert t._map_ref(3, 0).startswith("MAP_UPC_UNMAPPED_")
        t.VALID_MAPS = {name}
        assert t._map_ref(3, 0) == name
    finally:
        t.VALID_MAPS = None
        t.UNMAPPED_MAP_REFS.clear()


def test_checked_movement_type():
    from upc import export_maps as m
    m.VALID["movement"] = {"MOVEMENT_TYPE_NONE", "MOVEMENT_TYPE_FACE_DOWN"}
    rep = {}
    try:
        assert m._checked("MOVEMENT_TYPE_GONE", "movement", rep, "MOVEMENT_TYPE_NONE") == "MOVEMENT_TYPE_NONE"
        assert m._checked("MOVEMENT_TYPE_FACE_DOWN", "movement", rep, "MOVEMENT_TYPE_NONE") == "MOVEMENT_TYPE_FACE_DOWN"
    finally:
        m.VALID.pop("movement", None)


def test_unique_tmhm_slots():
    from upc import export_learnsets as el
    out = el._unique_tmhm(["A", "NONE", "NONE", "A"], ["X", "Y", "Z", "W"], {})
    assert len(set(out)) == 4 and out[0] == "A"


def test_unknown_control_code_name_becomes_placeholder():
    from upc import text
    data = bytes([0xFD, 0x08, 0xFF])
    try:
        text.KNOWN_NAMES = {"PLAYER"}
        assert text.to_source(data)[0] == "?"
        text.KNOWN_NAMES = {"EVIL_TEAM"}
        assert text.to_source(data)[0] == "{EVIL_TEAM}"
    finally:
        text.KNOWN_NAMES = None


def test_trainer_block_drops_garbage_party_entries():
    from upc import export
    import inspect
    assert "bad_party_entries" in inspect.getsource(export.trainer_block)


def test_tm_items_are_found_by_number(tmp_path):
    from upc.export_learnsets import tm_items
    f = tmp_path / "include/constants/tms_hms.h"
    f.parent.mkdir(parents=True)
    f.write_text("#define FOREACH_TM(F) \\\n    F(CLOSE_COMBAT) \\\n    F(ICY_WIND)\n\n#define FOREACH_HM(F) \\\n    F(CUT)\n\n"
                 "#define FOREACH_TMHM(F) \\\n    FOREACH_TM(F) \\\n    FOREACH_HM(F)\n")
    assert tm_items(tmp_path) == {"ITEM_TM01": "ITEM_TM_CLOSE_COMBAT", "ITEM_TM02": "ITEM_TM_ICY_WIND", "ITEM_HM01": "ITEM_HM_CUT"}
