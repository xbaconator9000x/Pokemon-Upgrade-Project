from pathlib import Path

from upc import resolve_newgame

OAK = """static void CB2_NewGameScene(void)
{
    RunTasks();
}

void StartNewGameSceneFrlg(void)
{
    gPlttBufferUnfaded[0] = RGB_BLACK;
    gPlttBufferFaded[0]   = RGB_BLACK;
    CreateTask(Task_NewGameScene, 0);
    SetMainCallback2(CB2_NewGameScene);
}

#define tSpriteTimer data[0]
"""
NEW = """void NewGameInitData(void)
{
    gDifferentSaveFile = TRUE;
    SetMoney(&gSaveBlock1Ptr->money, 3000);
}
"""


def _tree(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "src/oak_speech.c").write_text(OAK)
    (tmp_path / "src/new_game.c").write_text(NEW)
    return tmp_path


FOUND = {"skips_oak_intro": True, "starting_money": 5000, "player_name": "JAMES"}


def test_apply_writes_all_three_and_a_second_run_changes_nothing(tmp_path):
    t = _tree(tmp_path)
    r = resolve_newgame.apply(t, FOUND)
    assert r["failed"] == [] and len(r["applied"]) == 3
    oak, new = (t / "src/oak_speech.c").read_text(), (t / "src/new_game.c").read_text()
    assert "CB2_UpcSkipToNewGame" in oak and "CreateTask(Task_NewGameScene" not in oak and "#define tSpriteTimer" in oak
    assert "SetMoney(&gSaveBlock1Ptr->money, 5000);" in new
    assert 'sUpcDefaultPlayerName[] = _("JAMES")' in new and "StringCopy(gSaveBlock2Ptr->playerName, sUpcDefaultPlayerName)" in new
    resolve_newgame.apply(t, FOUND)
    assert (t / "src/oak_speech.c").read_text() == oak and (t / "src/new_game.c").read_text() == new


def test_apply_changes_a_name_already_written_and_reports_unmatched_source(tmp_path):
    t = _tree(tmp_path)
    resolve_newgame.apply(t, FOUND)
    resolve_newgame.apply(t, {"player_name": "JESSIE"})
    new = (t / "src/new_game.c").read_text()
    assert '_("JESSIE")' in new and "JAMES" not in new and new.count("sUpcDefaultPlayerName[]") == 1
    (t / "src/oak_speech.c").write_text("// nothing here\n")
    assert resolve_newgame.apply(t, {"skips_oak_intro": True})["failed"] == ["skip the Oak intro"]


def test_nothing_found_changes_nothing(tmp_path):
    t = _tree(tmp_path)
    assert resolve_newgame.apply(t, {}) == {"applied": [], "failed": []}
    assert (t / "src/oak_speech.c").read_text() == OAK


def test_rival_name_is_written_into_the_skip(tmp_path):
    t = _tree(tmp_path)
    resolve_newgame.apply(t, {"skips_oak_intro": True, "rival_name": "TERRY"})
    assert 'sUpcRivalName[] = _("TERRY")' in (t / "src/oak_speech.c").read_text()
    resolve_newgame.apply(t, {"skips_oak_intro": True, "rival_name": "TERRY"})
    assert (t / "src/oak_speech.c").read_text().count("sUpcRivalName[]") == 1
