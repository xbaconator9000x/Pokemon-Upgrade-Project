from upc import battle_menu, resolve_newgame, text


def _tree(t):
    (t / "include/constants").mkdir(parents=True)
    (t / "include/constants/flags.h").write_text(
        "#define FLAG_UNUSED_0x001 0x1\n#define FLAG_UNUSED_0x020 0x20\n#define FLAG_UNUSED_0x021 0x21\n#define FLAG_UNUSED_D (DAILY_FLAGS_START + 1)\n")
    (t / "src").mkdir()
    (t / "src/other.c").write_text("FlagSet(FLAG_UNUSED_0x020);\n")
    (t / "src/oak_speech.c").write_text('#include "global.h"\nvoid StartNewGameSceneFrlg(void)\n{\n    old();\n}\n')
    (t / "src/new_game.c").write_text('#include "global.h"\n\nvoid NewGameInitData(void)\n{\n    gDifferentSaveFile = TRUE;\n}\n\nvoid Other(void)\n{\n}\n')
    (t / "src/overworld.c").write_text('#include "global.h"\n\nvoid CB2_ContinueSavedGame(void)\n{\n    go();\n}\n')
    return t


def test_screen_is_hooked_once_with_a_free_permanent_flag(tmp_path):
    t = _tree(tmp_path)
    resolve_newgame.apply(t, {"skips_oak_intro": True})
    r = battle_menu.apply(t)
    assert r["failed"] == []
    assert "#define UPC_FLAG_CLASSIC_MODE FLAG_UNUSED_0x021" in (t / "src/upc_battle_mode_menu.c").read_text()
    new = (t / "src/new_game.c").read_text()
    assert "gDifferentSaveFile = TRUE;\n    UpcStoreBattleMode();" in new
    assert "{\n    UpcLoadBattleMode();" in (t / "src/overworld.c").read_text()
    assert "SetMainCallback2(CB2_UpcBattleModeMenu);" in (t / "src/oak_speech.c").read_text()
    before = {p.name: p.read_text() for p in (t / "src").glob("*.c")}
    assert battle_menu.apply(t)["failed"] == []
    assert {p.name: p.read_text() for p in (t / "src").glob("*.c")} == before


def test_screen_reports_a_missing_new_game_path(tmp_path):
    assert "the new game path to the screen" in battle_menu.apply(_tree(tmp_path))["failed"]


def test_the_hack_screen_is_recognised_by_its_words():
    words = b"".join(text.encode(w) for w in ("BATTLE MODE", "CLASSIC", "MODERN"))
    assert resolve_newgame.has_battle_mode_screen(words, b"")
    assert not resolve_newgame.has_battle_mode_screen(words, words)
    assert not resolve_newgame.has_battle_mode_screen(b"", b"")
