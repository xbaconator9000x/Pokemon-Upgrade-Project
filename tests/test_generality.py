"""Synthetic LeafGreen and FireRed v1.1 hacks: moved tables (old copy left behind), extra maps, songs, species and
trainers. Each test is a case that was read wrongly or crashed before."""
import json
import random
import struct

import pytest

from upc import cli, doctor, export_maps, export_music, export_newmaps, firered, firered_data as fd, resolve
from upc import export_encounters as ee, firered_gfx as fg, text
from upc.rom import Rom

B = 0x08000000


def blank(size=0x200000, code=b"BPGE", rev=0):
    d = bytearray(size)
    d[0xAC:0xB0] = code
    d[0xBC] = rev
    return d


def point(d, at, target):
    struct.pack_into("<I", d, at, B + target)


@pytest.mark.parametrize("code,rev", [(b"BPGE", 0), (b"BPGE", 1), (b"BPRE", 1)])
def test_moved_species_names_beat_the_stale_copy(code, rev):
    d = blank(code=code, rev=rev)
    names = b"".join(text.encode(n).ljust(11, b"\0") for n in ("??????????", "BULBASAUR", "IVYSAUR", "VENUSAUR"))
    d[0x1000:0x1000 + len(names)] = names
    d[0x90000:0x90000 + len(names)] = names
    point(d, 0x400, 0x90000)
    assert firered.anchor_species_names(Rom(bytes(d))) == 0x90000


def test_moved_table_with_an_edited_starter():
    d = blank()
    names = b"".join(text.encode(n).ljust(11, b"\0") for n in ("??????????", "BULBASAUR", "IVYSAUR", "VENUSAUR"))
    d[0x1000:0x1000 + len(names)] = names
    d[0x90000:0x90000 + len(names)] = names.replace(text.encode("BULBASAUR"), text.encode("SPROUTLET"))
    point(d, 0x400, 0x90000)
    assert firered.anchor_species_names(Rom(bytes(d))) == 0x90000


def put_trainers(d, base, n=105, name_at=104):
    for k in range(1, n):
        o = base + 40 * k
        struct.pack_into("<I", d, o + 32, 1)
        point(d, o + 36, 0x100)
    d[base + 40 * name_at + 4:base + 40 * name_at + 10] = text.encode("SAMMY")


def test_trainers_ignore_the_name_in_text_and_follow_a_move():
    d = blank()
    d[0x1800:0x1806] = text.encode("SAMMY")  # a hack's dialogue, before the table
    put_trainers(d, 0x10000)
    point(d, 0x400, 0x10000)
    assert firered.anchor_trainers(Rom(bytes(d))) == 0x10000
    put_trainers(d, 0x90000)
    point(d, 0x400, 0x90000)
    assert firered.anchor_trainers(Rom(bytes(d))) == 0x90000
    d[0x90000 + 40 * 104 + 4:0x90000 + 40 * 104 + 10] = text.encode("RENEE")  # moved and renamed
    assert firered.anchor_trainers(Rom(bytes(d))) == 0x90000


def test_doctor_counts_trainers_after_the_retail_ones():
    d = blank()
    put_trainers(d, 0x10000, n=746)
    point(d, 0x400, 0x10000)
    rep = doctor.run(Rom(bytes(d), "lg.gba"))
    assert any(s.startswith("3 trainers follow") for s in rep["hack_signs"])


def put_maps(d, moved_group=None):
    """32 groups of two maps; the arrays are contiguous at 0x120000. `moved_group` gets a third map in a new array."""
    header = lambda i: 0x130000 + 28 * i
    point(d, 0x200, 0x100000 + 0x10000)  # gMapGroups at 0x110000
    for i in range(70):
        struct.pack_into("<II", d, header(i), B + 0x140000, B + 0x140100)
    struct.pack_into("<ii", d, 0x140000, 4, 4)
    for g in range(32):
        arr = 0x120000 + 8 * g
        point(d, arr, header(2 * g))
        point(d, arr + 4, header(2 * g + 1))
        point(d, 0x110000 + 4 * g, arr)
    if moved_group is not None:
        for k, i in enumerate((2 * moved_group, 2 * moved_group + 1, 65)):
            point(d, 0x180000 + 4 * k, header(i))
        point(d, 0x110000 + 4 * moved_group, 0x180000)


@pytest.mark.parametrize("group", [0, 5, 31])
def test_a_map_added_by_moving_one_group_array(group):
    d = blank()
    put_maps(d, group)
    got = firered.read_maps(Rom(bytes(d)))
    counts = [sum(m["group"] == g for m in got["maps"]) for g in range(32)]
    assert counts == [3 if g == group else 2 for g in range(32)]


def test_moved_longer_group_table_is_not_shadowed_by_the_old_one():
    d = blank()
    put_maps(d)
    d[0x1A0000:0x1A0000 + 128] = d[0x110000:0x110000 + 128]
    point(d, 0x200, 0x1A0000)
    assert firered.anchor_map_groups(Rom(bytes(d))) == 0x1A0000


def test_wild_headers_of_added_map_groups_and_a_moved_table():
    d = blank()
    for base, n in ((0x1000, 60), (0x90000, 61)):
        for i in range(n):
            struct.pack_into("<BBHIIII", d, base + 20 * i, 3 if i < 60 else 70, i, 0, B + 0x2000, 0, 0, 0)
        d[base + 20 * n:base + 20 * n + 2] = b"\xff\xff"
    point(d, 0x400, 0x90000)
    assert ee.anchor_wild_headers(Rom(bytes(d))) == 0x90000


def put_songs(d, base, n):
    for i in range(n):
        struct.pack_into("<IHH", d, base + 8 * i, B + 0x100, 0, 0)
    point(d, 0x400, base)


def test_moved_song_table_of_equal_length_and_extra_songs():
    d = blank()
    put_songs(d, 0x10000, 347)
    put_songs(d, 0x90000, 347)
    assert export_music.find_song_table(bytes(d)) == (0x90000, 347)
    put_songs(d, 0xA0000, 360)
    rep = doctor.run(Rom(bytes(d), "lg.gba"))
    assert any("360 entries" in s for s in rep["hack_signs"])


def test_registering_songs_twice_changes_nothing(tmp_path):
    (tmp_path / "sound").mkdir()
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "sound/song_table.inc").write_text("\tsong mus_a, MUSIC_PLAYER_BGM, 0\n")
    (tmp_path / "include/constants/songs.h").write_text("#define MUS_A 0\n#endif\n")
    todo = [(347, None, 0, 0, "new")]
    export_music._register(tmp_path, todo, {"skipped": []})
    first = [(tmp_path / p).read_text() for p in ("sound/song_table.inc", "include/constants/songs.h")]
    export_music.NEW_SONGS.clear()
    export_music._register(tmp_path, todo, {"skipped": []})
    assert [(tmp_path / p).read_text() for p in ("sound/song_table.inc", "include/constants/songs.h")] == first
    assert export_music.NEW_SONGS[347] == "MUS_UPC_347"
    export_music.NEW_SONGS.clear()


def test_added_song_without_music_export_is_not_written_as_a_number():
    export_music.NEW_SONGS.clear()
    rep = {}
    assert export_maps._name("music", 900, rep) == "MUS_NONE" and rep["unmapped_music"] == {900}


def put_pics(d, base, n, first):
    for k in range(n):
        struct.pack_into("<IHH", d, base + 8 * k, B + first + 4 * k, 0x800, k)


def test_moved_front_pictures_with_extra_species_keep_front_before_back():
    d = blank()
    put_pics(d, 0x10000, 440, 0x40000)  # old front, left behind
    put_pics(d, 0x20000, 440, 0x50000)  # back, never moved
    put_pics(d, 0x90000, 450, 0x40000)  # new longer front
    point(d, 0x400, 0x90000)
    point(d, 0x404, 0x20000)
    rom = Rom(bytes(d), "lg.gba")
    assert fg.anchor_pics(rom) == (0x90000, 0x20000)
    assert fg.species_pic_entries(rom) == 450
    assert any("450 entries" in s for s in doctor.run(rom)["hack_signs"])


def test_moved_dex_numbers():
    d = blank()
    nums = list(range(1, 252)) + [0] * 25 + list(range(252, 387))
    blob = struct.pack(f"<{len(nums)}H", *nums)
    d[0x1000:0x1000 + len(blob)] = blob
    d[0x90000:0x90000 + len(blob)] = blob
    point(d, 0x400, 0x90000)
    rom = Rom(bytes(d))
    fd.read_species_to_dex(rom)
    assert rom.ledger.entries[-1][0] == 0x90000


def test_unlisted_revision_keeps_the_games_own_tileset_table():
    assert export_newmaps.tileset_names(7, "BPGE") == export_newmaps.tileset_names(0, "BPGE")


def test_resolve_refuses_the_wrong_base(tmp_path, capsys):
    (tmp_path / "hack.gba").write_bytes(blank(0x200, b"BPGE", 1))
    (tmp_path / "base.gba").write_bytes(blank(0x200, b"BPRE", 0))
    (tmp_path / "x.map").write_text("")
    for cmd in (["resolve", str(tmp_path / "hack.gba"), str(tmp_path)], ["codediff", str(tmp_path / "hack.gba")]):
        assert cli.main(cmd + ["--base", str(tmp_path / "base.gba"), "--map", str(tmp_path / "x.map")]) == 2
    assert "BPGE revision 1" in capsys.readouterr().err
    assert resolve.base_mismatch(bytes(blank(0x200)), bytes(blank(0x200))) is None


def test_export_reports_failed_tables_and_carries_on(tmp_path, capsys):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/opponents_frlg.h").write_text("#define TRAINER_NONE 0\n")
    (tmp_path / "t.gba").write_bytes(blank(0x400, b"BPGE", 1))
    rc = cli.main(["export", str(tmp_path / "t.gba"), str(tmp_path), "--all", "--report", str(tmp_path / "r.json")])
    rep = json.loads((tmp_path / "r.json").read_text())
    assert rc == 1
    assert all("failed" in rep[k] for k in ("trainers", "maps", "species", "encounters", "graphics"))


@pytest.mark.parametrize("code,rev", [(b"BPGE", 0), (b"BPRE", 1)])
def test_doctor_runs_on_random_noise(code, rev):
    d = bytearray(random.Random(rev).randbytes(0x40000))
    d[0xAC:0xB0], d[0xBC] = code, rev
    rep = doctor.run(Rom(bytes(d), "noise.gba"))
    assert rep["problems"]
    doctor.render(rep)


@pytest.mark.parametrize("code,rev", [(b"BPGE", 1), (b"BPRE", 1)])
def test_resolve_of_an_unchanged_rom_writes_nothing(tmp_path, code, rev):
    (tmp_path / "x.gba").write_bytes(blank(0x1000, code, rev))
    (tmp_path / "x.map").write_text("")
    tree = tmp_path / "tree"
    tree.mkdir()
    x = str(tmp_path / "x.gba")
    assert cli.main(["resolve", x, str(tree), "--base", x, "--map", str(tmp_path / "x.map")]) == 0
    assert not list(tree.rglob("*"))
