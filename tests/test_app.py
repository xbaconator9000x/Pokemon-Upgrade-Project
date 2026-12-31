"""What the app needs of the converter: working without git, make and a compiler, and the same result on every machine."""
import base64
import re
import struct
import subprocess
from pathlib import Path

import pytest

from upc import battle_text, cfru_exp, envsetup, firered_data, obedience, trainer_battles, unbound_settings
from upc.build_plan import Rules, _make
from upc.export_tilesets import png_colours, read_png, write_png
from upc.rom import Rom

ROMS = Path("/home/claude/rom")
rom = lambda name: (ROMS / f"{name}.gba").read_bytes()
needs = lambda *names: pytest.mark.skipif(not all((ROMS / f"{n}.gba").exists() for n in names), reason="needs the games")


def test_patch(tmp_path):
    (tmp_path / "a.c").write_text("one\ntwo\nthree\nfour\n")
    p = "--- a/a.c\n+++ b/a.c\n@@ -2,2 +2,3 @@\n two\n+and a half\n three\n"
    envsetup.apply_patch(p, tmp_path)
    assert (tmp_path / "a.c").read_text() == "one\ntwo\nand a half\nthree\nfour\n"
    with pytest.raises(envsetup.SetupError):
        envsetup.apply_patch(p.replace(" two", " toe"), tmp_path)


def test_listings_are_sorted(tmp_path):
    for n in "cab":
        (tmp_path / n).write_text("")
    assert [p.name for p in tmp_path.iterdir()] == [p.name for p in tmp_path.glob("*")] == ["a", "b", "c"]


def test_no_outside_modules():
    for f in Path(envsetup.__file__).parent.glob("*.py"):
        assert not re.search(r"^\s*(?:from|import) (?:PIL|numpy|capstone)\b", f.read_text(), re.M), f.name


def test_png():
    colours = [(0, 0, 0), (8, 16, 24), (255, 255, 255)]
    png = write_png(3, [bytes([0, 1, 2]), bytes([2, 1, 0])], colours)
    assert read_png(png)[:2] == (3, 2) and [list(r) for r in read_png(png)[3]] == [[0, 1, 2], [2, 1, 0]] and png_colours(png) == colours


def test_picture_rules(tmp_path):
    (tmp_path / "graphics_file_rules.mk").write_text(
        "DIR := graphics/x\ntypes := fire water\n\n$(DIR)/logo.gbapal: %.gbapal: %.pal\n\t$(GFX) $< $@ -num_colors 224\n\n$(DIR)/all.4bpp: $(types:%=$(DIR)/%.4bpp) \\\n   $(DIR)/end.4bpp\n\t@cat $^ >$@\n")
    r = Rules(tmp_path)
    assert r.rule["graphics/x/all.4bpp"] == (["graphics/x/fire.4bpp", "graphics/x/water.4bpp", "graphics/x/end.4bpp"], "cat", [])
    assert _make("graphics/x/logo.gbapal", r, tmp_path, {})[1]["argv"] == ["gbagfx", "graphics/x/logo.pal", "graphics/x/logo.gbapal", "-num_colors", "224"]
    r.read_scan("a.o: b\nbuild/a.png.4bpp.smol: a.4bpp\n\t@mkdir -p 'build'\n\t$(SMOL) -w $< $@ \nendif\n")
    assert _make("build/a.png.4bpp.smol", r, tmp_path, {})[1]["argv"] == ["compresSmol", "-w", "a.4bpp", "build/a.png.4bpp.smol"]


@needs("fr10", "unbound", "radicalred", "odyssey", "rocket")
def test_who_obeys():
    ladder = {"base": 10, "flags": [(0x821, 30), (0x823, 50), (0x825, 70)]}
    assert obedience.read(rom("fr10")) == ladder
    assert obedience.read(rom("unbound")) == {"count": [20, 26, 32, 36, 45, 52, 57, 61], "traders": True}
    assert obedience.read(rom("rocket")) == {"always": True}
    red = obedience.read(rom("radicalred"))
    assert red["levels"][:3] == [16, 24, 29] and red["free"] == [0x104B, 0x1042, 0x1033] and len(red["bosses"]) == len(red["levels"]) - 2
    assert obedience.read(rom("odyssey"))["base"] == 100


@needs("fr10", "unbound", "radicalred")
def test_experience():
    assert cfru_exp.find(rom("fr10")) is None
    u, r = cfru_exp.find(rom("unbound")), cfru_exp.find(rom("radicalred"))
    assert (u["egg"], u["egg_var"], u["friendly_after"], u["trainer_after"]) == (15, 0x50F6, 0x82C, 0x82C)
    assert (r["egg"], r["egg_var"], r["friendly_after"], r["trainer_after"]) == (25, 0, 0, None)
    at = lambda d, f, s: struct.unpack_from("<H", d, f["yields"] + 2 * s)[0]
    assert at(rom("unbound"), u, 16) == 50 and at(rom("radicalred"), r, 25) == 608


@needs("fr10", "unbound", "ghostgrey")
def test_class_names():
    v = rom("fr10")
    assert min(firered_data.read_trainer_classes(Rom.load(ROMS / "fr10.gba"), v)) == 57                  # nothing new in the original
    u, g = (firered_data.read_trainer_classes(Rom.load(ROMS / f"{n}.gba"), v) for n in ("unbound", "ghostgrey"))
    assert u[14]["name"] == "Terror Granbull" and u[3]["name"] == "Agent" and g[6]["name"] == "Hive Cultist"


@needs("fr10", "unbound", "ghostgrey")
def test_around_a_battle():
    songs = trainer_battles.victory_songs(rom("fr10"))
    assert songs[84] == songs[90] == 312 and set(songs.values()) == {310, 312}
    assert len(set(trainer_battles.victory_songs(rom("unbound")).values())) == 6
    assert [c for c, *_ in trainer_battles.emblems(rom("unbound"))] == [85, 47, 14, 22, 26, 45, 31] and not trainer_battles.emblems(rom("ghostgrey"))
    assert battle_text.menu_words(rom("unbound"), rom("fr10")) == ["Fight", "Cube", "Pokémon", "Run"] and battle_text.menu_words(rom("ghostgrey"), rom("fr10")) is None


@needs("unbound")
def test_level_caps():
    caps = dict(unbound_settings.level_caps(rom("unbound")))
    assert [s[2] for s in caps[0]] == [20, 26, 32, 36, 40, 45, 52, 57, 61, 75] and [s[2] for s in caps[1]][:3] == [15, 22, 29]


@needs("unbound")
def test_background_goes_by_place():
    from upc import battle_places
    d = rom("unbound")
    heads = battle_places._headers(d)
    rows = battle_places.ask(d, {k: heads[k] for k in ((3, 1),)})
    assert rows[3, 1] == [0, 1, 2, 6, 43, 43, 4, 44, 44, 43]          # tall grass, long grass, sand, ... then the place's own two


def test_song_list(tmp_path):
    from upc.build_plan import _songs
    d = tmp_path / "sound/songs/midi"
    d.mkdir(parents=True)
    (d / "midi.cfg").write_text("mus_a.mid:  -E -R50\nmus_b:   -E -G_x\n\n")
    assert _songs(tmp_path) == {"mus_a": ["-E", "-R50"], "mus_b": ["-E", "-G_x"]}


@needs("fr10", "unbound", "ghostgrey")
def test_ball_colours(tmp_path):
    from upc import party_skin
    (tmp_path / "src").mkdir()
    f = tmp_path / "src/battle_anim_throw.c"
    code = "    [BALL_POKE] =\n    {\n        A(B, C),\n        .openFadeColor = RGB(31, 22, 30),\n    },\n    [BALL_BEAST] =\n    {\n        .openFadeColor = RGB(1, 2, 3),\n    },\n"
    f.write_text(code)
    assert not party_skin.ball_colours(rom("unbound"), rom("fr10"), tmp_path, False) and f.read_text() == code
    assert party_skin.ball_colours(rom("ghostgrey"), rom("fr10"), tmp_path, False) and f.read_text().count("RGB(21, 21, 21)") == 2


def test_version_is_told_to_older_apps():
    """what an older app looks for in the page's version.json comes from these"""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    assert re.search(r'versionName="\d+(\.\d+)+"', (root / "app/android/AndroidManifest.xml").read_text())
    assert 0 < len((root / "app/news.txt").read_text().strip()) <= 400
    ui = (root / "app/web/ui.js").read_text()
    assert "'APP_VERSION'" in ui and "checkAtStart();" in ui
