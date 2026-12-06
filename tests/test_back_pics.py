"""Trainer back pictures on a synthetic FireRed ROM and tree."""
import hashlib
import struct

import pytest

from upc import export_graphics as eg
from upc import export_rules as er
from upc.export_tilesets import png_palette, png_to_tiles, tiles_to_png
from upc.rom import ROM_BASE, Rom

SL = er.SLOTS["BPRE0"]["tables"]
SIZES = {name: size for _, name, size in eg.BACK_PICS}
PICS_AT, PALS_AT, DATA_AT = 0x240000, 0x241000, 0x250000


def pic_bytes(name, seed):
    return bytes((seed * 7 + i * 3) % 256 for i in range(SIZES[name]))


def pal_bytes(seed):
    return b"".join(struct.pack("<H", (seed * 37 + i * 1111) & 0x7FFF) for i in range(16))


def make_rom(changed=(), size_override=None):
    d = bytearray(b"\xff" * 0x300000)
    d[0xAC:0xB0], d[0xBC] = b"BPRE", 0
    for slot in SL["gTrainerBackPicTable"]["slots"]:
        struct.pack_into("<I", d, slot, ROM_BASE + PICS_AT)
    for slot in SL["gTrainerBackPicPaletteTable"]["slots"]:
        struct.pack_into("<I", d, slot, ROM_BASE + PALS_AT)
    at = DATA_AT
    for i, name, size in eg.BACK_PICS:
        seed = 100 + i if name in changed else i
        struct.pack_into("<IHH", d, PICS_AT + 8 * i, ROM_BASE + at, (size_override or {}).get(name, size), i)
        d[at:at + size] = pic_bytes(name, seed)
        at += size
        struct.pack_into("<II", d, PALS_AT + 8 * i, ROM_BASE + at, i)
        d[at:at + 32] = pal_bytes(seed)
        at += 32
    return Rom(bytes(d))


def make_tree(tmp_path):
    d = tmp_path / eg.BACK_DIR
    d.mkdir(parents=True)
    for i, name, size in eg.BACK_PICS:
        (d / f"{name}.png").write_bytes(tiles_to_png(bytes(size), pal_bytes(50), 8))
    return tmp_path


@pytest.fixture(autouse=True)
def retail_hashes(monkeypatch):
    h = {str(i): {"pic": hashlib.sha1(pic_bytes(n, i)).hexdigest(), "pal": hashlib.sha1(pal_bytes(i)).hexdigest()}
         for i, n, _ in eg.BACK_PICS}
    monkeypatch.setitem(er.SLOTS["BPRE0"], "back_pics", h)


def test_retail_pictures_change_nothing(tmp_path):
    tree = make_tree(tmp_path)
    before = {p.name: p.read_bytes() for p in (tree / eg.BACK_DIR).iterdir()}
    rep = eg.export_trainer_back_pictures(make_rom(), tree)
    assert rep["difference_counts"] == {} and rep["bad_size"] == []
    assert {p.name: p.read_bytes() for p in (tree / eg.BACK_DIR).iterdir()} == before


def test_changed_picture_and_palette_are_written(tmp_path):
    tree = make_tree(tmp_path)
    rep = eg.export_trainer_back_pictures(make_rom(changed=("red", "old_man")), tree)
    assert rep["differences"]["pic"] == ["old_man", "red"]
    red = (tree / eg.BACK_DIR / "red.png").read_bytes()
    assert png_to_tiles(red) == pic_bytes("red", 100) and png_palette(red) == pal_bytes(100)
    assert png_to_tiles((tree / eg.BACK_DIR / "leaf.png").read_bytes()) == bytes(SIZES["leaf"])   # untouched
    again = eg.export_trainer_back_pictures(make_rom(changed=("red", "old_man")), tree)
    assert again["difference_counts"] == {}


def test_a_picture_with_other_frame_count_is_left_alone(tmp_path):
    tree = make_tree(tmp_path)
    rep = eg.export_trainer_back_pictures(make_rom(changed=("red",), size_override={"red": 0x2000}), tree)
    assert rep["bad_size"] == ["red: not a 0x2800 byte picture"]
    assert png_to_tiles((tree / eg.BACK_DIR / "red.png").read_bytes()) == bytes(SIZES["red"])


def test_dry_run_writes_nothing(tmp_path):
    tree = make_tree(tmp_path)
    before = (tree / eg.BACK_DIR / "red.png").read_bytes()
    rep = eg.export_trainer_back_pictures(make_rom(changed=("red",)), tree, dry_run=True)
    assert rep["differences"]["pic"] == ["red"] and (tree / eg.BACK_DIR / "red.png").read_bytes() == before
