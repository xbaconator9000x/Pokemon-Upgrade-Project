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
