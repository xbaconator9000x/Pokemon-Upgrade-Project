from upc import export_scripts as xs


def test_helper_installed_only_when_used(tmp_path):
    (tmp_path / "data/maps/A").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "data").mkdir(exist_ok=True)
    (tmp_path / "data/specials.inc").write_text("\tdef_special Foo\n")
    f = tmp_path / "data/maps/A/scripts.inc"
    f.write_text("\tnop\n")
    assert xs.install_helpers(tmp_path) == []
    f.write_text("\tspecial UpcCheckPartyMove\n")
    assert xs.install_helpers(tmp_path) == ["UpcCheckPartyMove"]
    assert "def_special UpcCheckPartyMove" in (tmp_path / "data/specials.inc").read_text()
    xs.install_helpers(tmp_path)
    assert (tmp_path / "data/specials.inc").read_text().count("UpcCheckPartyMove") == 1
    assert (tmp_path / "src/upc_script_helpers.c").exists()


def test_easy_chat_helper_and_both_helpers(tmp_path):
    (tmp_path / "data/maps/A").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "data/specials.inc").write_text("\tdef_special Foo\n")
    (tmp_path / "data/maps/A/scripts.inc").write_text("\tspecial UpcShowEasyChatMessage\n\tspecial UpcCheckPartyMove\n")
    assert xs.install_helpers(tmp_path) == ["UpcCheckPartyMove", "UpcShowEasyChatMessage"]
    c = (tmp_path / "src/upc_script_helpers.c").read_text()
    assert "void UpcShowEasyChatMessage" in c and "void UpcCheckPartyMove" in c


def test_pc_specials_renamed():
    from upc import translate
    assert {"CreatePCMenu", "HallOfFamePCBeginFade"} <= translate.WAITS_ITSELF
    import json
    from pathlib import Path
    d = json.loads((Path(translate.__file__).parent / "data/script_values.json").read_text())
    assert d["special_renames"]["CreatePCMenu"] == "ScriptMenu_CreatePCMultichoice"
