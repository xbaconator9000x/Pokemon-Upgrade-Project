from upc import hard_generate as hg

BLOCK = """=== TRAINER_X ===
Name: Ben
Class: Youngster Frlg
Pic: Youngster Frlg
Gender: Male
Music: Serious
Double Battle: No

SPECIES_RATTATA
Level: 15
IVs: 5 HP / 5 Atk / 5 Def / 5 SpA / 5 SpD / 5 Spe
- MOVE_TACKLE

SPECIES_EKANS
Level: 15
IVs: 5 HP / 5 Atk / 5 Def / 5 SpA / 5 SpD / 5 Spe
"""


def test_levels_and_tiers():
    assert hg.new_level(15, False) == 16 and hg.new_level(100, True) == 100 and hg.new_level(5, False) == 6
    assert hg.tier_iv(15, False) == 9 and hg.tier_iv(60, True) == 31


def test_copy_keeps_moves_adds_hard():
    out = hg.hard_copy(BLOCK)
    assert "Difficulty: Hard" in out and "- MOVE_TACKLE" in out
    assert "AI: Check Bad Move / Try To Faint / Check Viability / Smart Switching" in out
    assert out.count("@ ITEM_ORAN_BERRY") == 1  # never the same held item twice in a team
    assert "Level: 16" in out and "Force Setup" not in out


def test_boss_gets_boss_ai():
    out = hg.hard_copy(BLOCK.replace("Youngster Frlg", "Leader Frlg", 1).replace("Class: Leader Frlg\nPic: Youngster", "Class: Leader Frlg\nPic: Youngster"))
    assert "Force Setup First Turn" in out
