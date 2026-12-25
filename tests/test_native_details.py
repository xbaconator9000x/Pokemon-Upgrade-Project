"""Small rules of the native code carrier, each from a routine that went wrong once."""
import struct
from pathlib import Path

import pytest

from upc import export_scripts, hack_save_ids, idflow, relink, script_code, translate

ROMS = Path("/home/claude/rom")


def _code(*h):
    return struct.pack(f"<{len(h)}H", *h) + bytes(200)


def test_a_routine_without_a_push_is_code():
    slide = _code(0x2220, 0x5E83, 0x2B20, 0xDD02, 0x3B08, 0x8403, 0x4770, 0x2301, 0x85C3, 0xE7FB)       # a sprite that slides in (Unbound 09EBA98C)
    assert relink.leaf(slide, 0)
    assert not relink.leaf(_code(0x2D06, 0x2D06, 0x2D06, 0x2D06), 0)            # a picture
    assert not relink.leaf(bytes(64), 0)
    assert not relink.leaf(_code(0x2BFF, 0x0100, 0x0010, 0x4A01, 0x0100, 0x014B, 0xE600), 0)            # what moves a species learns
    assert not relink.leaf(_code(0x1C34, 0x4770), 0)                            # uses r4 without having kept it


def _linker(data: bytes):
    x = object.__new__(relink.Linker)
    x.d = data
    return x


def test_a_text_that_begins_with_a_button_is_a_text():
    raw = bytes.fromhex("f80cc7e3ead900f800c1e6d5d600f801cbe9dde8ff") + bytes(20)
    assert _linker(raw).text_size(0) == 21


def test_where_rows_got_longer():
    d = bytearray(0x400)
    for a, b in ((1, 2), (2, 3), (4, 5)):
        struct.pack_into("<3H", d, 128 * a, 4, 16, b)
    assert relink._row(bytes(d), 0, "evolution") == 128
    t = bytearray(20 * 160)
    t[20 * 150:20 * 150 + 4] = b"\x11\x11\x11\x11"
    t[20 * 151:20 * 152] = b"\xff" * 18 + b"\x03\x00"
    assert relink._row(bytes(t), 0, "mew 2 4 8 12 16 20 24") == 20


def test_numbers_in_native_code_get_a_place(tmp_path):
    f = tmp_path / "a.s"
    f.write_text("\t.global A\nA:\n.L0: .4byte UpcFr_FlagGet\n\t.2byte 0x23a0\n\t.2byte 0x015b\n"                          # 0xA0 << 5 = flag 0x1400
                 "\t.global B\nB:\n.L1: .4byte VarGet\n.L2: .4byte 0x5110\n.L3: .4byte 0x511f\n.L4: .4byte 0x5190\n")
    vars_, flags = hack_save_ids._native(f)
    assert vars_ == set(range(0x5110, 0x5120)) | {0x5190} and flags == {0x1400 >> 3}


def test_the_public_engines_variables_all_get_a_place(tmp_path):
    (tmp_path / "include").mkdir()
    (tmp_path / "include/global.h").write_text("u16 upcEngineVars[66];")
    vars_, flags = hack_save_ids._filled(tmp_path, list(range(0x5000, 0x5040)), [0x130, 0x131])
    assert set(vars_) == set(range(0x5000, 0x5200)) and len(flags) > 2 and {0x130, 0x131, 0x132} <= set(flags)
    assert 2 * len(vars_) + len(flags) + 2 * 66 + hack_save_ids.SB3_OTHERS <= hack_save_ids.SB3_MAX
    assert hack_save_ids._filled(tmp_path, [0x6000, 0x7010], [0x130]) == ([0x6000, 0x7010], [0x130])       # a hack that chose numbers of its own


def test_a_list_menu_whose_list_is_not_known_yet():
    translate.CFRU_LISTS.clear()
    translate.CFRU_LISTS_USED.clear()
    translate.CFRU_LISTS[6] = [0x08000000, 0x08000010]
    got = translate._dynamic_multichoice(["\tcall_if EQUAL, A", "\t@upc-cfrulist", "\twaitstate"], translate.Result())
    assert got[1:4] == ["\tspecial UpcListMenuPush", "\tdynmultistack 0, 0, FALSE, 6, FALSE, 0, DYN_MULTICHOICE_CB_NONE", "\tspecial UpcListMenuResult"]
    assert 6 in translate.CFRU_LISTS_USED and "[6] = {sUpcList6, 2}" in export_scripts._cfru_list_table()
    translate.CFRU_LISTS.clear()
    translate.CFRU_LISTS_USED.clear()


def test_the_number_of_a_list_is_no_item():
    n = next(i for i in range(0x1BC) if idflow.specials.fr_name(i) == "ListMenu")
    assert idflow.uses({"name": "special", "args": {"special_id": n}}, 0x8000) == [idflow.NUMBER]


def test_scripts_may_read_the_public_engines_clock():
    assert script_code.symbol(0x03005EA6) == ("gUpcFrRam+22", True)


def test_naming_screens_a_hack_added():
    if not (ROMS / "unbound.gba").exists():
        pytest.skip("needs the ROM")
    from upc import naming_kinds
    got = naming_kinds.kinds((ROMS / "unbound.gba").read_bytes())
    assert [k["title"] for k in got][:3] == ["Enter a Number", "Enter a Phrase", "Enter Password"] and got[0]["most"] == 4 and got[0]["page"] == 1
    assert naming_kinds.kinds((ROMS / "ghostgrey.gba").read_bytes()) == []


def test_a_routine_handed_a_pokemon_reads_it_through_the_port():
    if not (ROMS / "unbound.gba").exists() or not (ROMS / "fr10.gba").exists():
        pytest.skip("needs the ROMs")
    from upc.rom import Rom
    was, relink.BASE = relink.BASE, (ROMS / "fr10.gba").read_bytes()
    try:
        relink.begin(Rom((ROMS / "unbound.gba").read_bytes()))
        assert relink.LINKER.accept(0x08A08525)                     # goes through the team, and asks another routine about each
        reads = [i for i in relink.LINKER.funcs[0xA084D0]["ins"].values() if i[0] == "mon"]
        assert [(i[6], i[7]) for i in reads] == [(0x20, 2)]
        assert f"\tbl {relink.mon_thunk(reads[0])}\n" in relink.LINKER.assembly()
    finally:
        relink.BASE = was
        relink.LINKER = None
