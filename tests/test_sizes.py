from upc import sizes


def test_kinds_and_gaps(tmp_path):
    m = tmp_path / "x.map"
    m.write_text("\n".join([
        ".text           0x08000000   0x300",
        "                0x08000000                Start",
        "                0x08000100                upc_song_3",
        "                0x08000300                Route1_EventScript_Sign",
        "                0x08000400                gTilesetFoo",
        "                0x08000500                gDataEnd",
    ]))
    r = sizes.read_map(m)
    assert r == {"code and other": 0x100, "songs": 0x200, "scripts, text and movement": 0x100, "map layouts and tilesets": 0x100}
    assert "total" in sizes.report(r, r)
