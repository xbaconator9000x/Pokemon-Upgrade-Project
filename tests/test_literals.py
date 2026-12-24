import pytest

from upc import literals
from upc.rom import Rom, RomError


def _rom(word_at: int, target: int):
    data = bytearray(0x1000)
    data[0xAC:0xB0] = b"BPRE"
    data[word_at:word_at + 4] = (0x08000000 + target).to_bytes(4, "little")
    return Rom(bytes(data))


def test_track_falls_back_to_the_code_word(monkeypatch):
    rom = _rom(0x100, 0x200)
    monkeypatch.setattr(literals, "_cache", {"BPRE0": {"vote:thing": [0x100]}})

    def fail():
        raise RomError("could not anchor thing")
    assert literals.track(rom, "vote:thing", fail) == 0x200
    assert literals.track(rom, "vote:thing", lambda: 0x300) == 0x200      # a copy nothing points at, like FireRed's spare list of TM moves
    data = bytearray(rom.data)
    data[0x104:0x108] = (0x08000300).to_bytes(4, "little")
    assert literals.track(Rom(bytes(data)), "vote:thing", lambda: 0x300) == 0x300      # the signature search wins when it works


def test_track_reraises_without_data(monkeypatch):
    rom = _rom(0x100, 0x200)
    monkeypatch.setattr(literals, "_cache", {})

    def fail():
        raise RomError("could not anchor thing")
    with pytest.raises(RomError):
        literals.track(rom, "vote:thing", fail)


def test_code_words_vote_for_the_address(monkeypatch):
    data = bytearray(0x1000)
    data[0xAC:0xB0] = b"BPRE"
    for slot, target in ((0x100, 0x400), (0x104, 0x400), (0x108, 0x500)):
        data[slot:slot + 4] = (0x08000000 + target).to_bytes(4, "little")
    monkeypatch.setattr(literals, "_cache", {"BPRE0": {"k": [0x100, 0x104, 0x108]}})
    assert literals.lookup(Rom(bytes(data)), "k") == 0x400


def test_wide_level_up_format():
    from upc import firered_data
    data = bytearray(0x1000)
    data[0xAC:0xB0] = b"BPRE"
    data[0x100:0x100 + 12] = bytes([33, 0, 1, 45, 0, 5, 0, 0, 0xFF, 0, 0, 0])
    lst, size = firered_data._level_up_list(Rom(bytes(data)), 0x100, 1, True)
    assert lst == [(1, 33), (5, 45)] and size == 9


def test_standard_level_up_format():
    from upc import firered_data
    data = bytearray(0x1000)
    data[0xAC:0xB0] = b"BPRE"
    data[0x100:0x106] = (((1 << 9) | 33).to_bytes(2, "little") + (((7 << 9) | 45)).to_bytes(2, "little") + b"\xff\xff")
    lst, size = firered_data._level_up_list(Rom(bytes(data)), 0x100, 1, False)
    assert lst == [(1, 33), (7, 45)] and size == 6
