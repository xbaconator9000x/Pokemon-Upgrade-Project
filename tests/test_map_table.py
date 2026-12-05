"""The map group table is read through the game's map header lookup, including a replaced and scrambled one."""
import struct

import pytest

from upc import firered, literals
from upc.rom import Rom

B = 0x08000000
SLOT = 0x5524C  # the literal word of Overworld_GetMapHeaderByGroupAndId in FireRed 1.0
FN = SLOT - len(firered._GET_MAP_HEADER)


def put(d, at, value):
    struct.pack_into("<I", d, at, value)


def header(d, at, events=True):
    put(d, at, B + 0x1000)  # layout
    put(d, at + 4, B + 0x1100 if events else 0)


def world(table, key, sizes, headers=0x120000, arrays=0x130000):
    """A group table of `sizes`; returns the ROM bytes. Every word of the table is XORed with `key`."""
    d = bytearray(0x200000)
    d[0xAC:0xB0] = b"BPRE"
    put(d, 0x1000, 2), put(d, 0x1004, 2), put(d, 0x100C, B + 0x1200)
    h, a = headers, arrays
    for g, n in enumerate(sizes):
        put(d, table + 4 * g, (B + a) ^ key)
        for _ in range(n):
            header(d, h)
            put(d, a, B + h)
            h, a = h + 28, a + 4
        put(d, a, 0xF7F7F7F7)
        a += 4
    put(d, table + 4 * len(sizes), 0xF7F7F7F7)
    return d


def hook(d, table, key, at=0x180000):
    """`ldr r2, [pc]; bx r2` over the lookup, leading to one that XORs the table's words with `key`."""
    struct.pack_into("<HHI", d, FN, 0x4A00, 0x4710, B + at + 1)
    code = (0x4B03, 0x0080, 0x58C2, 0x4B03, 0x0089, 0x4053, 0x58C8, 0x4770)
    struct.pack_into("<8H", d, at, *code)
    put(d, at + 16, B + table), put(d, at + 20, key)


def test_literal_slot_is_known():
    assert SLOT in literals.slots(Rom(bytes(world(0x140000, 0, [1]))), "anchor_map_groups")


@pytest.mark.parametrize("key", [0, 0x00B749DE])
def test_replaced_lookup(key):
    sizes = [2] * 24
    d = world(0x140000, key, sizes)
    hook(d, 0x140000, key)
    old = world(0x150000, 0, [3] * 30, 0x160000, 0x170000)  # a longer table left behind
    d[0x150000:0x180000] = old[0x150000:0x180000]
    maps = firered.read_maps(Rom(bytes(d)))
    assert (maps["group_table_offset"], maps["group_table_key"]) == (0x140000, key)
    assert maps["groups"] == 24 and len(maps["maps"]) == 48


def test_replaced_lookup_reads_maps_without_events_and_listed_twice():
    d = world(0x140000, 0x1234, [3] * 22)
    hook(d, 0x140000, 0x1234)
    put(d, 0x120000 + 28 + 4, 0)  # map 0.1 has no events
    d[0x130008:0x13000C] = d[0x130010:0x130014]  # map 0.2 is also the first map of group 1
    maps = firered.read_maps(Rom(bytes(d)))["maps"]
    assert [(m["group"], m["num"]) for m in maps[:4]] == [(0, 0), (0, 1), (0, 2), (1, 0)]
    assert "events" not in maps[1] and len(maps) == 66


def test_untouched_lookup_names_the_table():
    d = world(0x140000, 0, [1] * 22)
    old = world(0x150000, 0, [3] * 30, 0x160000, 0x170000)
    d[0x150000:0x180000] = old[0x150000:0x180000]
    d[FN:SLOT] = firered._GET_MAP_HEADER
    put(d, SLOT, B + 0x140000)
    assert firered.anchor_map_groups(Rom(bytes(d))) == 0x140000


def test_without_the_lookup_the_rom_is_searched():
    assert firered.map_group_table(Rom(bytes(world(0x140000, 0, [2] * 24)))) == (0x140000, 0, False)


def test_vanilla_var_names_survive_a_tree_that_defines_them_by_expression():
    from upc import export_maps as em
    tree = em._tree_vars("#define VARS_START 0x4000\n#define VAR_TEMP_0 (VARS_START + 0x0)\n"
                         "#define VAR_NEW_NAME 0x4050\n#define VAR_REUSED 0x4060\n")
    assert em._var_name(0x4000, "VAR_TEMP_0", *tree) == "VAR_TEMP_0"
    assert em._var_name(0x4050, "VAR_GONE", *tree) == "VAR_NEW_NAME"
    assert em._var_name(0x4070, "VAR_REUSED", *tree) == "0x4070"
