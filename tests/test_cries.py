import struct

from upc import export_music as em, romsize, tree_sound

BASE = 0x08000000


def test_cry_indexer_knows_retail_and_species_numbering():
    base = bytearray(0x400)
    base[0x100:0x10C] = em.CRY_ID_CODE
    struct.pack_into("<I", base, 0x124, BASE + 0x200)
    struct.pack_into("<H", base, 0x200, 290)        # first Hoenn species
    retail = em.cry_indexer(bytes(base), bytes(base))
    assert (retail(1), retail(251), retail(252), retail(277)) == (0, 250, None, 290)
    hack = bytearray(base)
    hack[0x100:0x108] = em.TRAMPOLINE + struct.pack("<I", BASE + 0x301)
    hack[0x300:0x308] = em.CRY_ID_IS_SPECIES
    assert em.cry_indexer(bytes(hack), bytes(base))(1000) == 1000
    hack[0x300] = 0xFF
    assert em.cry_indexer(bytes(hack), bytes(base)) is None


def _tree(tmp_path, monkeypatch, estimate):
    (tmp_path / "sound").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "sound/cry_tables.inc").write_text("\tcry Cry_Turtwig\n\tcry_reverse Cry_Turtwig\n")
    (tmp_path / "sound/direct_sound_data.inc").write_text(
        'Cry_Turtwig::\n.if TESTING == FALSE\n\t.incbin "sound/direct_sound_samples/cries/turtwig.bin"\n.endif\n')
    swaps = [("Cry_Turtwig", False, 0x20, b"abcd", "SPECIES_TURTWIG"), ("Cry_Turtwig", True, 0x30, b"abcd", "SPECIES_TURTWIG")]
    monkeypatch.setattr(em, "plan_cries", lambda *a: (swaps, []))
    monkeypatch.setattr(romsize, "estimate", lambda tree: estimate)


def test_cries_that_fit_share_one_sample_and_drop_the_old_one(tmp_path, monkeypatch):
    _tree(tmp_path, monkeypatch, 1000)
    rep = em.export_cries(b"", tmp_path, b"x", species={})
    assert len(rep["changed"]) == 2 and rep["bytes_added"] == 4 and rep["left_out"] is None
    assert (tmp_path / "sound/cry_tables.inc").read_text() == "\tcry upc_cry_0\n\tcry_reverse upc_cry_0\n"
    assert "Cry_Turtwig" not in (tmp_path / "sound/direct_sound_data.inc").read_text()


def test_cries_that_would_overflow_are_left_out_with_a_warning(tmp_path, monkeypatch, capsys):
    _tree(tmp_path, monkeypatch, romsize.LIMIT)
    rep = em.export_cries(b"", tmp_path, b"x", species={})
    assert rep["changed"] == [] and "32 MB" in rep["left_out"] and "warning" in capsys.readouterr().err
    assert "Cry_Turtwig" in (tmp_path / "sound/cry_tables.inc").read_text()
    assert not (tmp_path / "data/upc_cries.s").exists()


def test_wave_data_matches_the_build_layout(tmp_path):
    def chunk(i, d):
        return i + struct.pack("<I", len(d)) + d + b"\0" * (len(d) & 1)

    body = b"WAVE" + chunk(b"fmt ", struct.pack("<HHIIHH", 1, 1, 8000, 8000, 1, 8)) + chunk(b"data", bytes([128, 129, 127]))
    f = tmp_path / "a.wav"
    f.write_bytes(b"RIFF" + struct.pack("<I", len(body)) + body)
    assert tree_sound.wave_data(f) == struct.pack("<IIII", 0, 8000 * 1024, 0, 3) + bytes([0, 1, 255, 0])
    assert tree_sound.compressed_cry_size(f) == 18
