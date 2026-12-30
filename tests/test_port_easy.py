"""`upc port ROM OUT_DIR`: the checks before anything is written, the summary, and the chain with the slow parts faked."""
import json

import pytest

from upc import cli, envsetup, port


def rom(path, code=b"BPRE", rev=0, fill=0):
    d = bytearray([fill]) * 0x200000
    d[0xAC:0xB0] = code
    d[0xBC] = rev
    path.write_bytes(bytes(d))
    return str(path)


@pytest.fixture(autouse=True)
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("UPC_CACHE", str(tmp_path / "cache"))


@pytest.mark.parametrize("name,code,message", [
    ("hack.zip", b"BPRE", "zip"), ("hack.bps", b"BPRE", "patch"),
    ("x.gba", b"AAAA", "not FireRed"), ("gone.gba", None, "ROM not found")])
def test_bad_roms_are_explained(tmp_path, capsys, name, code, message):
    path = str(tmp_path / name)
    if code:
        rom(tmp_path / name, code)
    assert cli.main(["port", path, str(tmp_path / "out"), "--no-build"]) == 2
    assert message in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def test_a_ruby_of_another_revision_is_explained(tmp_path, capsys):
    assert cli.main(["port", rom(tmp_path / "r.gba", b"AXVE", 5), str(tmp_path / "out"), "--no-build"]) == 2
    assert "no Ruby of revision 5" in capsys.readouterr().err


def test_a_folder_with_other_files_is_not_clobbered(tmp_path, capsys):
    out = tmp_path / "out"
    out.mkdir()
    (out / "mine.txt").write_text("keep")
    assert cli.main(["port", rom(tmp_path / "h.gba"), str(out), "--no-build"]) == 2
    assert "not empty" in capsys.readouterr().err and (out / "mine.txt").read_text() == "keep"


def test_missing_tools_stop_with_the_install_line(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(envsetup, "missing", lambda checks=None: [envsetup.Check("arm-none-eabi-gcc", False, "not found")])
    assert cli.main(["port", rom(tmp_path / "h.gba"), str(tmp_path / "out")]) == 3
    err = capsys.readouterr().err
    assert "arm-none-eabi-gcc" in err and "apt-get install" in err and "brew install" in err and "WSL" in err
    assert not (tmp_path / "out").exists()


def test_check_env_status(monkeypatch, capsys):
    monkeypatch.setattr(envsetup, "check_env", lambda: [envsetup.Check("make", True, "GNU Make")])
    assert cli.main(["check-env"]) == 0
    monkeypatch.setattr(envsetup, "check_env", lambda: [envsetup.Check("arm-none-eabi-gcc", False, "not found")])
    assert cli.main(["check-env"]) == 1
    out = capsys.readouterr().out
    assert "MISSING arm-none-eabi-gcc" in out and "Debian/Ubuntu" in out and "macOS" in out and "Windows" in out


def test_cache_folder_and_packs():
    assert envsetup.cache_dir().name == "cache"
    assert len(envsetup.base_commit()) == 40
    assert (envsetup.packs_dir() / "help_system" / "expansion" / "delete.txt").is_file()


def test_vanilla_targets():
    assert envsetup.vanilla_names(b"BPRE", 1) == ("firered_rev1", "pokefirered_rev1")
    assert envsetup.vanilla_names(b"BPGE", 0) == ("leafgreen", "pokeleafgreen")
    with pytest.raises(envsetup.SetupError):
        envsetup.vanilla_names(b"BPRE", 2)


def test_summary_lines():
    rep = {"maps": {"maps_written": 419, "new_maps": {"new_maps": 3}}, "trainers": {"trainers_written": 10, "bad_party_entries": ["a"]},
           "species": {"difference_counts": {"hp": 5, "type": 2}}, "moves": {"failed": "boom"},
           "music": {"new": ["s1"], "edited": []}, "cries": {"changed": [], "left_out": ["x"]},
           "maps2": {}, "species_pruned": {"disabled": 3, "species_disabled": 9}}
    c = port.carried_lines(rep)
    assert "419 maps written" in c and "7 species data changes" in c and "3 new maps your hack added" in c
    assert not any("move changes" in x for x in c)   # a failed step is not carried
    n = port.not_carried_lines(rep, resolved=False)
    assert any("1 broken Pokémon in trainers" in x for x in n) and any("the resolve step did not finish" in x for x in n) and any("custom code" in x for x in n)
    assert any("cries" in x for x in n)


def test_summary_names_what_is_missing():
    rep = {"species_names": {"unmatched": ["252 TENTACRUEL (a form the expansion does not have)", "300 CHILLET", "412 Bad Egg"]}, "new_entries": {"species": {"252 TENTACRUEL": "SPECIES_UPC_TENTACRUEL"}},
           "maps": {"scripts": {"translation_issue_count": 2, "commands_left_out": {"count": 1, "names": ["SetBattleTowerParty"]}}}}
    n = port.not_carried_lines(rep, resolved=True)
    assert "1 script command the new engine has nothing for: SetBattleTowerParty" in n and "1 of your hack's Pokémon with no match in the new engine: Chillet" in n
    assert "1 Pokémon and forms of your hack's own: Tentacruel" in port.carried_lines(rep)


def test_chain_with_the_slow_parts_faked(tmp_path, capsys, monkeypatch):
    out = tmp_path / "out"

    def make_tree(dest, plain=False, source=None, say=print):
        (dest / "include/constants").mkdir(parents=True)
        (dest / port.TREE_MARKER).write_text("")
    v = tmp_path / "vanilla"
    v.mkdir()
    hack = rom(tmp_path / "h.gba", rev=1)
    rom(v / "pokefirered_rev1.gba", rev=1)
    (v / "pokefirered_rev1.map").write_text("")
    calls = []

    def export(a):
        calls.append(("export", a.base, a.no_cries, a.keep_all_species))
        json.dump({"trainers": {"trainers_written": 1}}, open(a.report, "w"))
        return 0

    def resolve(a):
        calls.append(("resolve", a.base, a.map))
        print("title screen: 1 files written, 0 already match, 0 skipped")
        return 0
    monkeypatch.setattr(envsetup, "missing", lambda checks=None: [])
    monkeypatch.setattr(envsetup, "make_tree", make_tree)
    monkeypatch.setattr(envsetup, "ensure_vanilla", lambda g, r, say=print, jobs=None: (v / "pokefirered_rev1.gba", v / "pokefirered_rev1.map"))
    monkeypatch.setattr(cli, "cmd_export", export)
    monkeypatch.setattr(cli, "cmd_resolve", resolve)
    assert cli.main(["port", hack, str(out), "--no-build", "--keep-cries", "--keep-all-species"]) == 0
    text = capsys.readouterr().out
    assert [c[0] for c in calls] == ["export", "resolve"] and calls[0][2:] == (True, True)
    assert "FireRed revision 1" in text and "unmodified retail game" in text and "Not built (--no-build)" in text
    assert (out / "upc-reports" / "export.json").is_file()
