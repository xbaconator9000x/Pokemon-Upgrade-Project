import struct

from upc import export_music, m4a


def _rom():
    r = bytearray(0x400)
    base = 0x08000000
    # voicegroup at 0x100: one square voice, one direct sound voice pointing at a sample at 0x200
    r[0x100:0x10C] = bytes([1, 60, 0, 0, 2, 0, 0, 0, 0xFF, 0, 0xFF, 0])
    r[0x10C:0x118] = bytes([0, 60, 0, 0]) + struct.pack("<I", base + 0x200) + bytes([0xFF, 0, 0xFF, 0])
    struct.pack_into("<HHIII", r, 0x200, 0, 0, 0x1000, 0, 3)      # WaveData header, 4 bytes of data
    # track at 0x180: VOICE 1, a note, then GOTO to itself
    r[0x180:0x18B] = bytes([0xBD, 1, 0xD4, 60, 100, 0xB2]) + struct.pack("<I", base + 0x180)[:4] + b"\0"
    r[0x18A] = 0
    # header at 0x300: 1 track, voicegroup 0x100, track pointer 0x180
    r[0x300:0x304] = bytes([1, 0, 0, 0])
    struct.pack_into("<II", r, 0x304, base + 0x100, base + 0x180)
    return bytes(r)


def test_read_song_follows_tracks_and_voices():
    r = _rom()
    s = m4a.read_song(r, 0x300)
    assert not s.problems
    assert s.tracks == 1 and s.voices == {0, 1}
    assert s.segments == [(0x180, 0x18A)] and s.slots == [0x186]


def test_voicegroup_samples_and_size():
    r = _rom()
    vg = m4a.read_voicegroup(r, 0x100, 2)
    assert vg.samples == [0x200] and vg.slots == [0x110]
    assert m4a.sample_size(r, 0x200) == 16 + 3 + 1


def test_collect_rebases_every_pointer():
    r = _rom()
    s = m4a.read_song(r, 0x300)
    regions, slots = export_music.collect(r, [s])
    asm = export_music.emit_asm(r, regions, slots, {"upc_song_9": 0x300, "upc_song_10": 0x300})
    assert "upc_song_9 = upc_blob_000300" in asm and "upc_song_10 = upc_blob_000300" in asm
    assert ".4byte upc_blob_000200" in asm       # the sample
    assert ".4byte upc_blob_000180" in asm       # the GOTO
    assert "0x08" not in asm.replace("0x08000", "")


def test_cry_const_and_compressed_size():
    assert export_music.cry_const("SPECIES_MR_MIME") == "Cry_MrMime"
    r = bytearray(64)
    struct.pack_into("<HHIII", r, 0, 1, 0, 0x1000, 0, 127)       # compressed, 128 samples = 2 blocks
    assert m4a.sample_size(bytes(r), 0) == 16 + 2 * 33


def test_find_cry_table_run():
    ent = bytes([0x20, 60, 0, 0]) + struct.pack("<I", 0x08000000 + 8) + bytes([0xFF, 0, 0xFF, 0])
    r = b"\0" * 8 + ent * 5
    assert export_music.find_cry_table(r, minimum=5) == (8, 5)


def test_every_key_group_that_starts_with_empty_voices_is_copied():
    r = bytearray(0x400)
    r[0x100:0x10C] = bytes([0x80, 60, 0, 0]) + struct.pack("<I", 0x08000200) + bytes(4)
    r[0x200:0x20C] = bytes([0, 60, 0, 0, 0, 0, 0, 0, 0xFF, 0xF5, 0, 0xA5])       # no sample
    r[0x20C:0x218] = bytes([1, 60, 0, 0, 2, 0, 0, 0, 0xFF, 0, 0xFF, 0])
    r[0x218] = 0x77                                                              # not a voice: the group ends
    vg = m4a.read_voicegroup(bytes(r), 0x200, 128, stop_invalid=True)
    assert vg.count == 2
