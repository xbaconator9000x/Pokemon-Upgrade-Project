import json
import struct

from upc import basegame
from upc.rom import Rom


def _rom(code: bytes, version: int) -> bytes:
    fp = json.loads(basegame._FP.read_text())["1"]
    d = bytearray(max(o for o, _, _ in fp) + 4096)
    for off, a, b in fp:
        struct.pack_into("<I", d, off, (a, b)[version])
    d[0xAC:0xB0] = code
    d[0xBC] = 1
    return bytes(d)


def test_detects_the_base_game_of_a_renamed_hack():
    assert basegame.detect(_rom(b"PUVV", 0), 1)[0] == "BPRE"
    assert basegame.detect(_rom(b"PUVV", 1), 1)[0] == "BPGE"
    assert Rom(_rom(b"PUVV", 0)).game_code == "BPRE"
    assert Rom(_rom(b"PUVV", 0)).header_code == "PUVV"


def test_unrelated_data_is_not_a_game():
    assert basegame.detect(bytes(0x2000000), 1) is None
    assert Rom(bytes(0x2000000)).game_code != "BPRE"
