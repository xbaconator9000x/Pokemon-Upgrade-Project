from upc import difficulty_menu as dm


def _tree(tmp_path, hard=True):
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "include/config/battle.h").write_text("#define B_VAR_DIFFICULTY            0     // comment\n")
    (tmp_path / "include/constants/vars.h").write_text("#define VAR_UNUSED_0x4083 0x4083\n#define VAR_UNUSED_0x4084 0x4084\n")
    (tmp_path / "src/new_game.c").write_text('#include "global.h"\n\nvoid NewGameInitData(void)\n{\n    x();\n}\n')
    (tmp_path / "src/data/trainers_frlg.party").write_text("=== A ===\nDifficulty: Hard\n" if hard else "=== A ===\n")
    return tmp_path


def test_skips_without_hard_trainers(tmp_path):
    assert dm.apply(_tree(tmp_path, hard=False))["applied"] == []


def test_fixed_hard(tmp_path):
    t = _tree(tmp_path)
    res = dm.apply(t, "hard")
    assert not res["failed"]
    assert "B_VAR_DIFFICULTY            VAR_UNUSED_0x4083" in (t / "include/config/battle.h").read_text()
    assert "VarSet(B_VAR_DIFFICULTY, DIFFICULTY_HARD)" in (t / "src/new_game.c").read_text()


def test_menu_screen_text(tmp_path):
    src = dm._screen_source()
    assert "HARD" in src and "NORMAL" in src and "UpcSetBattleMode" not in src and "No level caps" in src


def test_skips_a_variable_firered_scripts_use_under_another_name(tmp_path):
    """0x4083 is "unused" in Emerald but is the Lost Cave scene variable in FireRed, which sets it to 1 (Normal)."""
    t = _tree(tmp_path)
    (t / "include/constants/vars_frlg.h").write_text("#define VAR_MAP_SCENE_LOST_CAVE 0x4083\n")
    (t / "include/config/battle.h").write_text("#define B_VAR_DIFFICULTY            VAR_UNUSED_0x4083     // old choice\n")
    assert dm.find_var(t) == "VAR_UNUSED_0x4084"
    assert not dm.apply(t, "hard")["failed"]
    assert "VAR_UNUSED_0x4084" in (t / "include/config/battle.h").read_text()


def test_skips_a_variable_a_script_uses_as_a_number(tmp_path):
    t = _tree(tmp_path)
    (t / "data").mkdir()
    (t / "data/scripts.inc").write_text("\tsetvar 0x4083, 1\n")
    assert dm.find_var(t) == "VAR_UNUSED_0x4084"


def test_menu_follows_the_oak_speech_when_the_intro_is_kept(tmp_path):
    t = _tree(tmp_path)
    oak = t / "src/oak_speech.c"
    oak.write_text('#include "global.h"\n\nstatic void Task_OakSpeech_FreeResources(u8 taskId)\n{\n'
                   "    SetMainCallback2(CB2_NewGame);\n    DestroyTask(taskId);\n}\n")
    assert not dm.apply(t, "menu")["failed"]
    assert "SetMainCallback2(CB2_UpcDifficultyMenu);" in oak.read_text()
