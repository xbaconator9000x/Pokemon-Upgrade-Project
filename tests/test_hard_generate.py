from upc import hard_generate as hg


def test_levels_and_tiers():
    assert hg.new_level(15, False) == 16 and hg.new_level(100, True) == 100 and hg.new_level(5, False) == 6
    assert hg.tier_iv(15, False) == 9 and hg.tier_iv(60, True) == 31
    assert hg.heal_item(10, True) == "ITEM_POTION" and hg.heal_item(70, False) == "ITEM_FULL_RESTORE"


def test_names():
    assert hg.species_constant("Mr. Mime @ ITEM_X") == "SPECIES_MR_MIME"
    assert hg.species_constant("Zippy (Pikachu) (F)") == "SPECIES_PIKACHU"


def test_a_tree_without_data_is_left_alone(tmp_path):
    d = tmp_path / "src/data"
    d.mkdir(parents=True)
    (d / "trainers_frlg.party").write_text("=== TRAINER_X ===\nName: X\n")
    assert hg.apply(tmp_path)["hard_trainers"] == 0
    assert (d / "trainers_frlg.party").read_text() == "=== TRAINER_X ===\nName: X\n"
