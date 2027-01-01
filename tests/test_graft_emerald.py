"""The play rules for a game with an engine of its own (upc/graft_emerald.py)."""
import json
import re
import struct

import pytest

from upc import graft
from upc import graft_emerald as own


def test_a_game_is_known_by_its_header():
    rom = bytearray(0x200)
    rom[0xAC:0xB0], rom[0x108:0x11F] = b"MONE", b"pokemon emerald version"
    assert own.profile(bytes(rom))["key"] == "monomyth" and graft.takes(bytes(rom))
    rom[0xAC:0xB0] = b"BPEE"
    assert own.profile(bytes(rom)) is None and graft.takes(bytes(rom)) is None


def test_every_hook_has_its_routine():
    on, before, off = graft.hooks(own.VERSION)
    c = (graft.DATA / "graft/graft.c").read_text()
    for n in on:
        assert re.search(rf"\bHook_{n}\(", c), n
    for n in before:
        assert re.search(rf"\bvoid Pre_{n}\(", c), n
    menu = (graft.DATA / "play_rules/upc_play_rules_menu.c").read_text()
    assert all(re.search(rf"\b{row}\b", menu) for _, row in off)
    for f in own.GAMES.glob("*.json"):
        p = json.loads(f.read_text())
        assert all(int(x, 16) >> 24 in (2, 3, 8, 9) for x in p["names"].values()) and {"code", "title", "base", "headers"} <= set(p)
        assert {n for n in on if on[n] is None} <= set(p["names"])


def test_the_rules_fit_behind_the_boxes():
    full = 0xF80
    parts = [(0, 0xF68)] + [(i * full, full) for i in range(4)] + [(i * full, full) for i in range(8)] + [(8 * full, 0x878)]
    rom = b"\0" * 64 + b"".join(struct.pack("<2H", *x) for x in parts) + b"\0" * 64
    assert graft.save_place(rom) is None
    assert graft.save_place(rom, True) == (13, full - graft.KEPT)


class _Names:
    def __init__(self, code: bytes, at: int, calls):
        self.hack, self.calls, self.where = code, calls, at

    def at(self, name):
        return 0x08000000 + self.where


def test_the_heap_is_what_initheap_is_told():
    # ldr r0, [pc, #4]; movs r1, #0xE0; lsls r1, r1, #9; bl
    code = struct.pack("<4H", 0x46C0, 0x4801, 0x21E0, 0x0249) + struct.pack("<I", 0x02000000)
    assert own.heap(_Names(b"\0" * 64 + code, 0x400, [(64 + 8, 0x400)])) == (0x02000000, 0x1C000)


def test_the_tables_are_written_for_the_rules():
    t = {"count": 4, "moves": {1: (40, 35)}, "species": {
        1: {"const": "SPECIES_BULBASAUR", "hp": 45, "types": [12, 3], "abilities": [65], "learns": [(1, 1)], "to": [3], "rare": False, "form": False},
        3: {"const": "SPECIES_OWN_3", "hp": 60, "types": [0, 0], "abilities": [], "learns": [(1, 1)], "to": [], "rare": True, "form": True}}}
    c = own.tables(t)
    assert "[3] = {.natDexNum = 999, .preEvolution = 1" in c and "[1] = {.natDexNum = 1," in c and ".isOtherLook = 1" in c and "[1]={40,35}" in c
