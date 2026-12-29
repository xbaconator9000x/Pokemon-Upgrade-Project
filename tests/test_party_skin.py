import pytest

from upc import party_skin


def test_png_has_palette_and_size(tmp_path):
    gfx = bytes([0x10] * 32 * 9)
    pal = (b"\x00\x00\xff\x7f") + bytes(348)
    party_skin.to_png(gfx, pal, tmp_path / "bg.png")
    Image = pytest.importorskip("PIL.Image")
    im = Image.open(tmp_path / "bg.png")
    assert im.size == (64, 16) and im.getpixel((0, 0)) == 0 and im.getpixel((1, 0)) == 1
    assert im.getpalette()[3:6] == [255, 255, 255]


def test_real_rom_if_present():
    import os
    f = "/home/claude/rom/fr10.gba"
    m = "/home/claude/pret/pokefirered/pokefirered.map"
    if not (os.path.exists(f) and os.path.exists(m)):
        return
    d = open(f, "rb").read()
    e = party_skin.extract(d, d, open(m).read())
    assert e and len(e["gPartyMenuBg_Tilemap"]) == 2048
