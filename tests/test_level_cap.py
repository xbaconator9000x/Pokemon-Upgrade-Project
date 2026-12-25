"""The hack's own level cap and team menu entries, read from the ROM when it is there."""
from pathlib import Path

import pytest

from upc import level_cap

ROMS = Path("/home/claude/rom")


def rom(n):
    p = ROMS / f"{n}.gba"
    if not p.exists():
        pytest.skip("needs the ROM")
    return p.read_bytes()


def test_radical_red_cap():
    g = level_cap.find(rom("radicalred"), rom("fr10"))
    assert g["levels"][:4] == [15, 22, 27, 34] and g["levels"][-1] == 100
    assert len(g["count"]) == 16 and g["clear"] == (0x82C, 17)
    assert g["other"][0] == 0x1034 and g["more"] == (0x1033, 3)
    assert g["blocked"] == [0x1042, 0x104B, 0x1079]


@pytest.mark.parametrize("n", ["unbound", "odyssey", "rocket", "ghostgrey", "ashgray", "jj_official_v12"])
def test_others_have_none(n):
    assert level_cap.find(rom(n), rom("fr10")) is None


def test_flags_after_an_early_return_are_read():
    # beq over `pop {pc}`: the code goes on behind it
    d = bytes.fromhex("10b5" "00d0" "10bd" "0720" "00f000f8" "10bd") + bytes(16)
    assert level_cap._flags(d, 0) == [(8, 7)]
