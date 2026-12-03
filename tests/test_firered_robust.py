import struct

from upc import firered
from upc.rom import Rom


def test_event_table_pointing_past_the_end_of_the_rom_is_skipped():
    """Ash Gray has a map header whose event table sits at the very end of the ROM."""
    data = bytearray(0x1000)
    ev = 0x100
    data[ev:ev + 4] = bytes([0, 3, 0, 0])                     # three warps
    struct.pack_into("<I", data, ev + 8, 0x08000000 + 0xFFE)   # table would run past the end
    ev_out = firered._read_events(Rom(bytes(data)), ev)
    assert ev_out["warps"] == []
