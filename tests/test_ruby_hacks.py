"""What a real Ruby hack (Snakewood) needed that clean Ruby did not. No game is needed."""
import struct
from pathlib import Path

from upc import battle_text, emerald_base, emerald_graphics, emerald_scripts, hack_save_ids, literals, obedience, ruby, text
from upc.rom import Rom


def _rom(code: bytes, data: bytes = b"") -> Rom:
    d = bytearray(0x1000000)
    d[0xAC:0xB0] = code
    d[0x200:0x200 + len(data)] = data
    return Rom(bytes(d))


def test_a_hacks_things_may_lie_in_the_middle_of_ruby():
    r = _rom(b"AXVE")
    assert literals.past_retail(r, 0x800000) and not literals.past_retail(r, 0x600000) and not literals.past_retail(r, 0xD80000)


def test_rubys_text_colours_get_their_place_in_the_engines_palette():
    said = lambda n: text.to_source(bytes([0xFC, 1, n, 0xBB, 0xFF]))[0]
    assert said(5) == "{COLOR 5}A" and said(1) == "{COLOR 1}A"
    try:
        text.COLOURS.update(ruby.COLOURS)
        assert [said(n) for n in (1, 2, 6, 9)] == ["{COLOR 2}A", "{COLOR 4}A", "{COLOR 9}A", "{COLOR 10}A"]
    finally:
        text.COLOURS.clear()
    assert said(1) == "{COLOR 1}A"


def test_ruby_numbers_the_blanks_of_its_battle_messages_another_way():
    data = bytes([0xFD, 0x10, 0xFD, 0x2A, 0xFF])
    assert battle_text.decode(data, {}, battle_text.RUBYS) == "{B_SCR_NAME_WITH_PREFIX}{B_BUFF3}"
    assert battle_text.decode(data, {}) != battle_text.decode(data, {}, battle_text.RUBYS)
    assert battle_text.decode(bytes([0xFD, 0x2B, 0xFF]), {}, battle_text.RUBYS) is None


def _ladder(badge1: int, own_too: bool = False) -> bytes:
    """beq out; ldr r0, =badge 8; bl FlagGet; movs r6, #10; then three times ldr, bl, lsls, cmp, beq, movs r6, #n"""
    code, lits = [0xE000 if own_too else 0xD000, ("lit", badge1 + 7), 0xF000, 0xF800, 0x260A], []
    for n, l in ((1, 30), (3, 50), (5, 70)):
        code += [("lit", badge1 + n), 0xF000, 0xF800, 0x0600, 0x2800, 0xD000, 0x2600 | l]
    code += [0x4770] * 24
    out, pool = b"", len(code) * 2 + (len(code) * 2) % 4
    for i, c in enumerate(code):
        if isinstance(c, tuple):
            at = pool + 4 * len(lits)
            lits.append(c[1])
            c = 0x4800 | (at - ((0x200 + 2 * i + 4 & ~3) - 0x200)) // 4
        out += struct.pack("<H", c)
    return out.ljust(pool, b"\0") + b"".join(struct.pack("<I", v) for v in lits)


def test_who_disobeys_is_read_from_ruby_and_emerald():
    for code, badge1 in ((b"AXVE", 0x807), (b"BPEE", 0x867)):
        d = _rom(code, _ladder(badge1)).data
        assert obedience.read_rse(d, 0x200, badge1) == {"base": 10, "flags": [(0x821, 30), (0x823, 50), (0x825, 70)]}
        assert obedience.read_rse(_rom(code, _ladder(badge1, True)).data, 0x200, badge1) == {"always": True}
    assert obedience.read_rse(_rom(b"AXVE").data, 0x200, 0x807) is None


def test_the_forms_that_lie_one_after_another_are_told_apart():
    pics = emerald_graphics._by_form({"gMonBackPic_Castform": b"".join(bytes([i]) * 0x800 for i in range(4)), "gMonPalette_Castform": bytes(range(128)), "gMonIcon_Castform": b"icon",
                                      "gMonFrontPic_Mrmime": b"x", "gMonBackPic_Deoxys": b"n" * 0x800 + b"s" * 0x800})
    assert pics["gMonBackPic_CastformSnowy"] == b"\3" * 0x800 and pics["gMonPalette_CastformSunny"] == bytes(range(32, 64)) and pics["gMonIcon_CastformNormal"] == b"icon"
    assert pics["gMonFrontPic_MrMime"] == b"x" and pics["gMonBackPic_DeoxysNormal"] == b"n" * 0x800 and "gMonIcon_CastformSunny" not in pics


def test_a_routine_that_makes_the_next_pokemon_shiny_is_known():
    turn = bytes.fromhex("07b50348016801225140016007bd") + b"\0\0" + struct.pack("<I", 0x0203F000)
    use = bytes.fromhex("79603960") + struct.pack("<I", 0x0203F000)
    assert emerald_scripts.shiny_switch(_rom(b"AXVE", turn + use), 0x08000201)
    assert not emerald_scripts.shiny_switch(_rom(b"AXVE", turn), 0x08000201)


def test_flags_past_the_special_ones_are_the_hacks_own_in_an_emerald_tree():
    assert hack_save_ids._own_flag(0x40D0, True) and not hack_save_ids._own_flag(0x40D0, False) and not hack_save_ids._own_flag(0x4010, True)


def test_faithful_is_off_unless_asked_for():
    assert emerald_base.Ref.faithful is False
    assert Path(battle_text.DATA.parent / "rs_battle_text.json").exists()


def test_people_keep_the_numbers_the_scripts_call_them_by(tmp_path):
    import json
    import shutil
    import pytest
    from upc import object_numbers
    stock = sorted(x for x in (Path.home() / ".cache/upc").glob("pokeemerald-expansion-*") if x.is_dir())
    if not stock:
        pytest.skip("no expansion cache")
    for f in ("src/overworld.c", "include/overworld.h", "src/event_object_movement.c", "src/item_ball.c", "include/constants/event_objects.h", "data/maps/DewfordTown/map.json"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(stock[-1] / f, tmp_path / f)
    (tmp_path / "src/data").mkdir()
    f = tmp_path / "data/maps/DewfordTown/map.json"
    j = json.loads(f.read_text())
    j["object_events"] = [{"script": "a"}, {"script": "b", "local_id": "LOCALID_SOMEBODY"}, {"script": "c"}]
    f.write_text(json.dumps(j))
    assert object_numbers.odd([{"local_id": 1}, {"local_id": 2}]) is None and object_numbers.odd([{"local_id": 1}, {"local_id": 3}]) == [1, 3]
    assert object_numbers.apply(tmp_path, {"DewfordTown": [1, 3, 5], "Nowhere": [2]}) == 1
    assert "{1, 3, 5}" in (tmp_path / object_numbers.TABLE).read_text()
    assert "#define LOCALID_SOMEBODY 3\n" in (tmp_path / "include/constants/event_objects.h").read_text() and "LOCALID_SOMEBODY" not in f.read_text()
    for g in ("overworld.c", "event_object_movement.c", "item_ball.c"):
        assert "UpcObjectNumber(" in (tmp_path / "src" / g).read_text()


def test_rubys_memory_is_not_the_engines():
    from collections import defaultdict
    from types import SimpleNamespace
    s = emerald_scripts.Scripts.__new__(emerald_scripts.Scripts)
    s.ref, s.rep, s.pokes = SimpleNamespace(map_text="                0x020234cc                gStringVar4\n                0x02025734                gSaveBlock1\n"), defaultdict(list), False
    ask = lambda n, **a: s.memory(n, a, {k: v for k, v in a.items() if v >= 0x02000000})
    assert ask("loadword", destIndex=0, value=0x020234CC) == "\tloadword 0, gStringVar4" and not s.pokes
    assert ask("setptr", value=0x27, ptr=0x02025736) == "\tcallnative UpcSetPlayerPosByte\n\t.byte 2, 39" and s.pokes
    assert ask("setptr", value=1, ptr=0x02030000).startswith("\tnop @ UPC") and len(s.rep["issues"]) == 1
