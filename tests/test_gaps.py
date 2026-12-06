"""The symbol level gap scanner on a synthetic ROM, base and linker map."""
import struct

from upc import gaps

MAP = """
Linker script and memory map

 .text          0x08000100       0x40 build/firered/src/foo.o
                0x08000100                DoThing
                0x08000120                DoOther
 .rodata        0x08000200      0x100 build/firered/src/data.o
                0x08000200                gTypeEffectiveness
                0x08000210                gMonFrontPic_Bulbasaur
                0x08000230                gSomethingUnrelated
"""


def make(base_edit=None, move=None):
    d = bytearray(b"\xff" * 0x1000)
    d[0x100:0x140] = bytes(range(0x40))
    d[0x200:0x210] = b"\x01" * 16
    d[0x210:0x230] = b"\x02" * 32
    d[0x230:0x300] = b"\x03" * 0xD0
    struct.pack_into("<I", d, 0x400, 0x08000210)   # a pointer to the picture
    return d


def test_area_of_names():
    assert gaps.area_of("gTypeEffectiveness", "src/battle_main", False)[0] == "Type chart and type names"
    assert gaps.area_of("gTrainerBackPic_Red", "src/graphics", False)[0] == "Trainer back pictures"
    assert gaps.area_of("gTrainerBackPic_Red", "src/graphics", False)[3 - 1] != 0
    assert gaps.area_of("SomethingNew", "src/battle_util", True)[0] == "Battle engine"


def test_unchanged_hack_reports_nothing():
    base = make()
    res = gaps.scan(bytes(base), bytes(base), MAP)
    assert res["data"] == [] and res["code"] == []


def test_in_place_and_repointed_changes():
    base = make()
    hack = bytearray(base)
    hack[0x205] = 0x09                                    # the type chart edited in place
    hack[0x800:0x820] = b"\x07" * 32                      # a new picture in free space...
    struct.pack_into("<I", hack, 0x400, 0x08000800)       # ...that the pointer now uses
    res = gaps.scan(bytes(base), bytes(hack), MAP)
    by = {d["name"]: d for d in res["data"]}
    assert by["gTypeEffectiveness"]["how"] == "in place"
    assert by["gMonFrontPic_Bulbasaur"]["how"] == "repointed"
    assert "gSomethingUnrelated" not in by


def test_repointed_but_identical_is_not_a_change():
    base = make()
    hack = bytearray(base)
    hack[0x800:0x820] = base[0x210:0x230]                 # moved, same bytes
    struct.pack_into("<I", hack, 0x400, 0x08000800)
    assert gaps.scan(bytes(base), bytes(hack), MAP)["data"] == []


def test_changed_function_is_classified():
    base = make()
    hack = bytearray(base)
    hack[0x104] ^= 0xFF
    res = gaps.scan(bytes(base), bytes(hack), MAP)
    assert [c["name"] for c in res["code"]] == ["DoThing"] and res["code"][0]["area"] == "Other code"
