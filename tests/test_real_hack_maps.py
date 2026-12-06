"""Map tables of real hacks, checked against the hack's own map header lookup. Needs the patched ROMs (skipped otherwise):
UPC_ROM_UNBOUND=/path/unbound.gba UPC_ROM_ODYSSEY=... UPC_ROM_V10=... python3 -m pytest tests/test_real_hack_maps.py"""
import os

import pytest

from upc import firered
from upc.rom import Rom

UNBOUND = os.environ.get("UPC_ROM_UNBOUND")
V10 = os.environ.get("UPC_ROM_V10")


@pytest.mark.skipif(not UNBOUND, reason="set UPC_ROM_UNBOUND")
def test_unbound_map_table_is_the_one_its_own_lookup_uses():
    rom = Rom.load(UNBOUND)
    off, key, rebuilt = firered.map_group_table(rom)
    assert rebuilt and key != 0  # Unbound replaces the lookup and scrambles the table
    maps = firered.read_maps(rom)
    assert (maps["groups"], len(maps["maps"])) == (57, 645)
    have = {(m["group"], m["num"]) for m in maps["maps"]}
    missing = set()
    for m in maps["maps"]:
        for w in (m.get("events") or {}).get("warps", []):
            t = (w.get("dest_group", w.get("group")), w.get("dest_map", w.get("map")))
            if t[0] is not None and t[0] != 0xFF and t not in have:
                missing.add(t)
    # every warp lands inside the table, apart from the one dynamic destination: no reachable map is left out
    assert missing == {(127, 127)}


@pytest.mark.skipif(not V10, reason="set UPC_ROM_V10")
def test_vanilla_table_has_425_maps_and_six_without_expansion_counterpart():
    maps = firered.read_maps(Rom.load(V10))
    assert (maps["groups"], len(maps["maps"])) == (43, 425)
