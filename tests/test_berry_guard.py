from upc import export_scripts as es


def test_num_berries_and_bad_operands(tmp_path):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/berries.h").write_text(
        "#define FOREACH_BERRY(F) \\\n    F(CHERI) \\\n    F(CHESTO)\n\n#define OTHER(x) x\n")
    assert es.num_berries(tmp_path) == 3
    assert es._bad_berry("0", 3) and es._bad_berry("0x9A", 3)
    assert not es._bad_berry("3", 3) and not es._bad_berry("ITEM_TO_BERRY(X)", 3)


def test_tree_id_past_the_save_array():
    assert es._bad_tree("128") and es._bad_tree("0xFF")
    assert not es._bad_tree("127") and not es._bad_tree("BERRY_TREE_X")
