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
