"""A game with FireRed's own code that was built again from source: no table may be read from its retail address."""
import struct

import pytest

from upc import basegame, export_rules as r, port, text
from upc.rom import Rom


def rebuilt(chart=True):
    d = bytearray(b"\x11\x22\x33\x44" * 0x200000)
    d[0xAC:0xB0], d[0xBC] = b"BPRE", 0
    d[0x100:0x104] = struct.pack("<I", 4)
    if chart:
        rows = [t for t in r.VANILLA["type_chart"] if t[0] != 0xFE]
        rows[0] = (rows[0][0], rows[0][1], 20)                                   # the hack's own change
        blob = b"".join(bytes(t) for t in rows[:-2]) + b"\xfe\xfe\x00" + b"".join(bytes(t) for t in rows[-2:]) + b"\xff\xff\x00"
        d[0x300000:0x300000 + len(blob)] = blob
    names = b"".join((text.encode(n).rstrip(b"\xff") + b"\xff").ljust(7, b"\0") for n in ["PLAIN"] + r.VANILLA["type_names"][1:])
    d[0x310000:0x310000 + len(names)] = names
    e = bytearray(r.VANILLA["elevation"])
    e[r.VANILLA["elevation"].index(8)] = 9
    d[0x320000:0x320000 + len(e)] = e
    return bytes(d)


def test_tables_are_found_by_their_contents():
    rom = Rom(rebuilt())
    assert rom.code_moved and rom.source_built == "FireRed"
    assert r.table_offset(rom, "gTypeEffectiveness") == 0x300000
    assert r.table_offset(rom, "gTypeNames") == 0x310000
    assert r.table_offset(rom, "gEnemyMonElevation") == 0x320000
    changed, problems = r.chart_changes(rom)
    assert len(changed) == 1 and not problems


def test_a_table_that_cannot_be_found_is_left_out():
    with pytest.raises(r.MovedTable):
        r.table_offset(Rom(rebuilt(chart=False)), "gTypeEffectiveness")


def test_rules_in_code_are_not_guessed(tmp_path):
    assert "skipped" in r.export_field_rules(Rom(rebuilt()), tmp_path)


def test_an_edited_rom_is_not_a_rebuilt_one():
    import json
    d = bytearray(rebuilt())
    for o, w, _ in json.loads(basegame._FP.read_text())["0"]:
        d[o:o + 4] = struct.pack("<I", w)
    assert not Rom(bytes(d)).code_moved
    assert not basegame.code_moved(b"\0" * 0xAC + b"BPRE" + b"\0" * 0x200000)      # an empty test ROM


def test_field_rules_twice_into_one_tree(tmp_path, monkeypatch):
    p = tmp_path / "include/config/item.h"
    p.parent.mkdir(parents=True)
    p.write_text("#define I_REUSABLE_TMS          FALSE       // x\n")
    monkeypatch.setattr(r, "read_field_rules", lambda d: {"reusable_tms": True})
    rom = Rom(b"\0" * 0xAC + b"BPRE" + b"\0" * 0x200)
    assert r.export_field_rules(rom, tmp_path)["difference_counts"]["field_rules"] == 1
    again = r.export_field_rules(rom, tmp_path)
    assert "failed" not in again and again["difference_counts"]["field_rules"] == 0


def test_the_conversion_says_no(tmp_path, capsys):
    p = tmp_path / "g.gba"
    p.write_bytes(rebuilt())
    assert port.run_easy(str(p), str(tmp_path / "out")) == 2
    out = capsys.readouterr()
    assert "compiled from the FireRed source code" in out.out + out.err


def test_a_rebuilt_game_with_the_same_build_as_base_goes_on(tmp_path, capsys):
    p = tmp_path / "g.gba"
    p.write_bytes(rebuilt())
    (tmp_path / "out").write_text("in the way")                                   # stops it at the next check
    port.run_easy(str(p), str(tmp_path / "out"), base=str(p))
    out = capsys.readouterr()
    assert "compiled from" not in out.out + out.err


def test_the_expansions_own_trainerbattle_keeps_its_layout():
    from upc import scripts
    d = bytearray(0x200)
    d[0x100:0x104] = b"\x5c\x24\x00\xa5"
    c, end = scripts.decode_command(Rom(bytes(d)), 0x100, scripts.load_defs("expansion"))
    assert c["args"]["trainer_a"] == 0xA5 and end == 0x100 + 41
