from pathlib import Path

from upc import prune_sound as ps


def _tree(tmp: Path) -> Path:
    (tmp / "sound/songs/midi").mkdir(parents=True)
    (tmp / "sound/voicegroups").mkdir(parents=True)
    (tmp / "data").mkdir()
    (tmp / "src").mkdir()
    (tmp / "sound/song_table.inc").write_text("\tsong mus_keep, MUSIC_PLAYER_BGM, 0\n\tsong upc_song_9, MUSIC_PLAYER_BGM, 0\n")
    (tmp / "sound/songs/midi/midi.cfg").write_text("mus_keep.mid: -E -G_a\nmus_gone.mid: -E -G_b\n")
    for n in ("mus_keep", "mus_gone"):
        (tmp / f"sound/songs/midi/{n}.mid").write_bytes(b"MThd")
    (tmp / "sound/voicegroups/a.inc").write_text("voice_group a\n\tvoice_directsound 60, 0, DirectSoundWaveData_x, 1, 2, 3, 4\n")
    (tmp / "sound/voicegroups/b.inc").write_text("voice_group b\n\tvoice_directsound 60, 0, DirectSoundWaveData_y, 1, 2, 3, 4\n")
    (tmp / "sound/voice_groups.inc").write_text('.include "sound/voicegroups/a.inc"\n.include "sound/voicegroups/b.inc" @ used by a test track\n')
    (tmp / "sound/direct_sound_data.inc").write_text(
        'DirectSoundWaveData_x::\n\t.incbin "x.bin"\n\nDirectSoundWaveData_y::\n\t.incbin "y.bin"\n\n')
    (tmp / "x.bin").write_bytes(b"1")
    (tmp / "y.bin").write_bytes(b"22")
    return tmp


def test_replaced_song_and_what_only_it_used_go(tmp_path):
    t = _tree(tmp_path)
    rep = ps.apply(t)
    assert rep["songs_removed"] == 1 and rep["voicegroup_files_removed"] == 1 and rep["samples_removed"] == 1
    assert not (t / "sound/songs/midi/mus_gone.mid").exists() and (t / "sound/songs/midi/mus_keep.mid").exists()
    assert "b.inc" not in (t / "sound/voice_groups.inc").read_text()      # include with a trailing comment too
    d = (t / "sound/direct_sound_data.inc").read_text()
    assert "DirectSoundWaveData_x" in d and "DirectSoundWaveData_y" not in d


def test_a_name_used_outside_the_sound_data_stays(tmp_path):
    t = _tree(tmp_path)
    (t / "src/x.c").write_text("extern u8 DirectSoundWaveData_y[]; extern u8 voicegroup_b[];")
    rep = ps.apply(t)
    assert rep["voicegroup_files_removed"] == 0 and rep["samples_removed"] == 0
