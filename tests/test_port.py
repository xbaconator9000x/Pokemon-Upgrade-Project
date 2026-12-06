"""`upc port`: input checks, defaults and the chain. Synthetic ROMs and a near empty tree."""
import json

import pytest

from upc import cli, port


def rom(path, code=b"BPRE", rev=0):
    d = bytearray(0x200000)
    d[0xAC:0xB0] = code
    d[0xBC] = rev
    path.write_bytes(bytes(d))
    return str(path)


@pytest.fixture
def tree(tmp_path):
    t = tmp_path / "expansion"
    (t / "include/constants").mkdir(parents=True)
    (t / port.TREE_MARKER).write_text("")
    return str(t)


@pytest.mark.parametrize("code,rev,name", [(b"BPRE", 0, "pokefirered.map"), (b"BPRE", 1, "pokefirered_rev1.map"),
                                           (b"BPGE", 0, "pokeleafgreen.map"), (b"BPGE", 1, "pokeleafgreen_rev1.map")])
def test_decomp_supplies_map_and_base(tmp_path, tree, code, rev, name):
    d = tmp_path / "pokefirered"
    d.mkdir()
    (d / name).write_text("")
    rom(d / name.replace(".map", ".gba"), code, rev)
    p = port.plan(rom(tmp_path / "hack.gba", code, rev), tree, decomp=str(d))
    assert p["resolve"] and p["map"] == str(d / name) and p["base"].endswith(".gba")


def test_without_a_base_resolve_is_off(tmp_path, tree):
    assert not port.plan(rom(tmp_path / "hack.gba"), tree)["resolve"]


@pytest.mark.parametrize("case,message", [
    ("no_rom", "ROM not found"), ("tiny", "too small"), ("emerald", "Only FireRed"), ("no_tree", "expansion folder not found"),
    ("bad_tree", "does not look like"), ("map_only", "--map needs --base"), ("no_map", "linker map not found"),
    ("wrong_base", "same game and revision"), ("empty_decomp", "not found. Build"),
])
def test_bad_input_is_explained_and_writes_nothing(tmp_path, tree, capsys, monkeypatch, case, message):
    monkeypatch.chdir(tmp_path)
    hack = rom(tmp_path / "hack.gba")
    (tmp_path / "x.map").write_text("")
    (tmp_path / "empty").mkdir()
    (tmp_path / "tiny.gba").write_bytes(b"no")
    args = {"no_rom": ["nope.gba", tree], "tiny": ["tiny.gba", tree], "emerald": [rom(tmp_path / "e.gba", b"BPEE"), tree],
            "no_tree": [hack, "nowhere"], "bad_tree": [hack, "empty"], "map_only": [hack, tree, "--map", "x.map"],
            "no_map": [hack, tree, "--base", hack, "--map", "gone.map"],
            "wrong_base": [hack, tree, "--base", rom(tmp_path / "lg.gba", b"BPGE")],
            "empty_decomp": [hack, tree, "--decomp", "empty"]}[case]
    assert cli.main(["port-tree", *args]) == 2
    err = capsys.readouterr().err
    assert message in err and "Nothing was written" in err
    assert not (tmp_path / "upc-reports").exists()


def fake_commands(monkeypatch, report, calls):
    def export(a):
        calls.append(("export", a.all, a.base))
        print("noisy json")
        with open(a.report, "w") as f:
            json.dump(report, f)
        return 1

    def resolve(a):
        calls.append(("resolve", a.base, a.map))
        print("interface: gX from 0x1 -> a.png (found by content)")
        print("title screen: 0 files written, 0 already match, 0 skipped")
        return 0
    monkeypatch.setattr(cli, "cmd_export", export)
    monkeypatch.setattr(cli, "cmd_resolve", resolve)


def test_chains_export_then_resolve_then_the_build_hint(tmp_path, tree, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    fake_commands(monkeypatch, {"trainers": {"unmapped_pic": ["1"]}}, calls)
    hack = rom(tmp_path / "hack.gba")
    (tmp_path / "x.map").write_text("")
    assert cli.main(["port-tree", hack, tree, "--base", hack, "--map", "x.map"]) == 0  # unmapped values are a warning
    out = capsys.readouterr().out
    assert [c[0] for c in calls] == ["export", "resolve"] and calls[0][1:] == (True, hack)
    assert "make firered" in out and "unmapped_pic" in out and "title screen: 0 files" in out
    assert "noisy json" not in out and "gX from" not in out
    assert "gX from" in (tmp_path / "upc-reports/hack/resolve.log").read_text()


def test_a_failed_step_gives_exit_status_1(tmp_path, tree, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)
    calls = []
    fake_commands(monkeypatch, {"trainers": {}, "moves": {"failed": "RomError: gone"}}, calls)
    assert cli.main(["port-tree", rom(tmp_path / "hack.gba"), tree]) == 1
    out = capsys.readouterr().out
    assert "FAILED moves: RomError: gone" in out and "SKIPPED" in out and [c[0] for c in calls] == ["export"]


def test_a_crashed_export_stops_the_chain(tmp_path, tree, capsys, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def boom(a):
        raise KeyError("x")
    monkeypatch.setattr(cli, "cmd_export", boom)
    assert cli.main(["port-tree", rom(tmp_path / "hack.gba"), tree]) == 1
    assert "export did not finish" in capsys.readouterr().err


def test_export_exit_status_means_a_step_failed():
    """Unmatched trainer values are reported but are not a failure; only a failed step gives 1 (every real hack has some unmatched values)."""
    from upc import cli
    unmatched = {"trainers": {"unmapped_class": [44], "unknown_species": ["SPECIES_X"], "trainers_written": 624}}
    assert cli.export_status(unmatched) == (0, [], ["unknown_species", "unmapped_class"])
    assert cli.export_status({"trainers": {"trainers_written": 1}}) == (0, [], [])
    code, failed, _ = cli.export_status({"trainers": {}, "moves": {"failed": "RomError: gone"}})
    assert (code, failed) == (1, ["moves"])


@pytest.mark.parametrize("code,target", [(b"BPRE", "firered"), (b"BPGE", "leafgreen")])
def test_build_hint_names_the_games_make_target(tmp_path, tree, capsys, monkeypatch, code, target):
    """A LeafGreen ROM built with `make firered` came out as a FireRed game (FireRed title screen); the hint must say leafgreen."""
    monkeypatch.chdir(tmp_path)
    fake_commands(monkeypatch, {"trainers": {}}, [])
    port.run(rom(tmp_path / "hack.gba", code), tree)
    out = capsys.readouterr().out
    assert f"make {target} -j4" in out and f"poke{target}.gba" in out
    assert f"make {target} RELEASE=1" in out and f"poke{target}-release.gba" in out  # the blue error screen is a developer build only
