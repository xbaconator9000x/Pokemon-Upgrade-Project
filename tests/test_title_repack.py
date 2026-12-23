"""Title pictures longer than the expansion's are repacked together with their tilemaps."""
import random
import struct

import pytest

from upc import resolve


def tile(seed, bpp):
    return bytes(random.Random(seed).randrange(256) for _ in range(8 * bpp))


def screen(tiles, tilemap, bpp):
    """What the tilemap shows: each entry's palette bits and pixels, flips applied."""
    per = 8 * bpp
    return [(e >> 12, resolve._flip_tile(tiles[(e & 0x3FF) * per:((e & 0x3FF) + 1) * per], bpp, e >> 10 & 1, e >> 11 & 1))
            for e in struct.unpack(f"<{len(tilemap) // 2}H", tilemap)]


@pytest.mark.parametrize("bpp", [4, 8])
def test_repack_keeps_the_screen(bpp):
    blank, a, b = bytes(8 * bpp), tile(1, bpp), tile(2, bpp)
    unused = [tile(s, bpp) for s in range(10, 20)]
    tiles = b"".join([blank, *unused, a, b, a, resolve._flip_tile(a, bpp, True, False), resolve._flip_tile(b, bpp, True, True)])
    tilemap = struct.pack("<8H", 0, 11, 12, 13, 14, 15 | 0x3000, 14 | 0x800, 11 | 0x400)
    new, newmap = resolve.repack_tiles(tiles, tilemap, bpp, 4)
    assert len(new) == 4 * 8 * bpp and new[:8 * bpp] == blank
    assert screen(new, newmap, bpp) == screen(tiles, tilemap, bpp)


def test_flip_swaps_the_pixels_of_a_4bpp_byte():
    t = bytes([0x21, 0, 0, 0]) + bytes(28)
    assert resolve._flip_tile(t, 4, True, False)[:4] == bytes([0, 0, 0, 0x12])
    assert resolve._flip_tile(t, 4, False, True)[28:] == bytes([0x21, 0, 0, 0])


def test_repack_refuses_what_it_cannot_show():
    tiles = b"".join(tile(s, 4) for s in range(6))
    with pytest.raises(ValueError, match="6 different tiles"):
        resolve.repack_tiles(tiles, struct.pack("<6H", *range(6)), 4, 4)
    with pytest.raises(ValueError, match="past the picture"):
        resolve.repack_tiles(tiles, struct.pack("<H", 9), 4, 64)


def lz(data):
    """An LZ77 stream of literals only."""
    out = bytearray(struct.pack("<I", 0x10 | len(data) << 8))
    for i in range(0, len(data), 8):
        out += b"\0" + data[i:i + 8]
    return bytes(out)


@pytest.mark.parametrize("fits", [True, False])
def test_resolver_carries_a_longer_picture_with_its_tilemap(tmp_path, monkeypatch, fits):
    art = "gGraphics_TitleScreen_CopyrightPressStart"
    assets = resolve.title_assets("firered")
    png, binf = (tmp_path / assets[art + k][0] for k in ("Tiles", "Map"))
    png.parent.mkdir(parents=True)
    png.write_bytes(resolve._indexed_png(bytes(4 * 32), 4, 2, []))  # room for 4 tiles
    binf.write_bytes(bytes(8))
    shown = [0, 7, 8, 7] if fits else [1, 2, 3, 4]
    tiles = bytes(32) + b"".join(tile(s, 4) for s in range(8))
    hack = bytearray(0x4000)
    for at, data in ((0x1000, lz(tiles)), (0x2000, lz(struct.pack("<4H", *shown)))):
        hack[at:at + len(data)] = data
    monkeypatch.setattr(resolve, "title_pointers", lambda *a: {art + "Tiles": 0x1000, art + "Map": 0x2000})
    monkeypatch.setattr(resolve, "LAYER_TILES", 4)
    before = png.read_bytes(), binf.read_bytes()
    rep = resolve.resolve_title_screen(bytes(hack), bytes(0x4000), "", tmp_path)
    if fits:
        assert {w["symbol"] for w in rep["written"]} == {art + "Tiles", art + "Map"}
        assert binf.read_bytes() == struct.pack("<4H", 0, 1, 2, 1)
        assert len(resolve._png_pixels(png.read_bytes())) == 16
    else:
        assert not rep["written"] and (png.read_bytes(), binf.read_bytes()) == before
        assert any("5 different tiles" in s for s in rep["skipped"])
