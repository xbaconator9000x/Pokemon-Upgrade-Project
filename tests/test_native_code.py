from upc import resolve_newgame as rn
from pathlib import Path

import pytest



def test_start_map_needing_native_code(tmp_path):
    m = tmp_path / "data/maps/A"
    m.mkdir(parents=True)
    (m / "map.json").write_text('{\n  "id": "MAP_UPC_MAP_0_5"\n}')
    (m / "scripts.inc").write_text("\tnop @ UPC: callnative 0x09ED0FE9 is the hack's own code, not carried\n")
    assert rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")
    (m / "scripts.inc").write_text("\tend\n")
    assert not rn._needs_native_code(tmp_path, "MAP_UPC_MAP_0_5")


def test_constant_result_routine():
    import struct
    from types import SimpleNamespace
    from upc import translate
    code = struct.pack("<4H", 0x2007, 0x4B01, 0x8018, 0x4770) + struct.pack("<I", translate.GSPECIALVAR_RESULT)
    rom = SimpleNamespace(data=bytes(0x100) + code)
    assert translate.native_constant_result(rom, 0x08000101) == 7
    assert translate.native_constant_result(rom, 0x08000041) is None


def test_native_results_by_hand():
    from types import SimpleNamespace
    from upc import translate
    translate.NATIVE_RESULTS[0x09EC7B69] = 1
    try:
        res = translate.Result()
        cmds = [{"name": "callnative", "args": {"func": 0x09EC7B69}}, {"name": "waitstate", "args": {}}, {"name": "end", "args": {}, "offset": 0}]
        out = translate.translate_body(SimpleNamespace(data=b""), cmds, {}, res)
        assert out[0].startswith("\tsetvar VAR_RESULT, 1") and "waitstate" not in "".join(out)
    finally:
        translate.NATIVE_RESULTS.clear()


def _routine(name):
    """Lay out a routine from its signature: code at 0x100, literals at 0x180, the call veneers at 0x1C0."""
    import struct
    from upc import translate
    data = bytearray(0x200)
    data[0x1C0:0x1C4] = struct.pack("<2H", 0x4718, 0x4738)
    o, lit = 0x100, 0x180
    for t in translate.NATIVE_EQUIVALENTS[name]:
        if isinstance(t, int):
            data[o:o + 2] = struct.pack("<H", t)
        elif t[0] == "bl":
            off = (0x1C0 if t[1] == 0x4718 else 0x1C2) - (o + 4)
            data[o:o + 4] = struct.pack("<2H", 0xF000 | off >> 12 & 0x7FF, 0xF800 | off >> 1 & 0x7FF)
            o += 2
        else:
            data[o:o + 2] = struct.pack("<H", 0x4800 | t[0] << 8 | (lit - ((o + 4) & ~3)) // 4)
            data[lit:lit + 4] = struct.pack("<I", t[1])
            lit += 4
        o += 2
    return data


def test_native_equivalents():
    from types import SimpleNamespace
    from upc import translate
    for name in translate.NATIVE_EQUIVALENTS:
        rom = SimpleNamespace(data=bytes(_routine(name)))
        assert translate.native_equivalent(rom, 0x08000101) == name
        res = translate.Result()
        cmds = [{"name": "callnative", "args": {"func": 0x08000101}}, {"name": "compare_var_to_value", "args": {}}]
        out = translate.translate_body(rom, cmds[:1], {}, res)
        if name == "caught":  # no named species before it, so it is left alone
            assert out[0].startswith("\tnop @ UPC: callnative")
        else:
            assert out == translate._NATIVE_SCRIPTS[name]
    changed = _routine("caught")
    changed[0x180] ^= 4  # a different variable
    assert translate.native_equivalent(SimpleNamespace(data=bytes(changed)), 0x08000101) is None


def test_caught_species_number_is_translated():
    from types import SimpleNamespace
    from upc import translate
    rom = SimpleNamespace(data=bytes(_routine("caught")))
    cmds = [{"name": "setvar", "args": {"destination": 0x8000, "value": 243}}, {"name": "callnative", "args": {"func": 0x08000101}}]
    assert translate._setvar_family(cmds, 0, rom) == "species"


def test_caught_needs_a_named_species():
    from types import SimpleNamespace
    from upc import translate
    rom = SimpleNamespace(data=bytes(_routine("caught")))
    cmds = [{"name": "callnative", "args": {"func": 0x08000101}}]
    res = translate.Result()
    assert translate.translate_body(rom, cmds, {}, res)[0].startswith("\tnop")


def test_money_commands_with_ignore_byte_do_nothing():
    from upc import translate
    class FakeRom:
        def is_ptr(self, v):
            return False

    rom = FakeRom()
    res = translate.Result()
    cmd = {"name": "addmoney", "args": {"amount": 500, "disable": 6}, "offset": 0x100}
    line = translate.translate_command(rom, cmd, {"addmoney": ["amount", "disable"]}, res)
    assert "skipped" in line and not line.strip().startswith("addmoney")
    assert res.issues == [] and res.stats["noop"] == 1
    # a zero ignore byte is a real command and still translates
    res2 = translate.Result()
    cmd["args"]["disable"] = 0
    assert translate.translate_command(rom, cmd, {"addmoney": ["amount", "disable"]}, res2).strip().startswith("addmoney")


def test_trainer_from_variable_uses_helper():
    from upc import translate

    class FakeRom:
        def is_ptr(self, v):
            return False

    res = translate.Result()
    cmd = {"name": "trainerbattle", "args": {"type": 3, "trainer": 0x800D, "local_id": 0, "pointer1": 0}, "offset": 0x10}
    line = translate.translate_command(FakeRom(), cmd, {"trainerbattle_no_intro": []}, res)
    assert "special UpcTrainerFromVar" in line and "TRAINER_NONE" in line
    # the helper is told which variable, and reads it: the number in it is the hack's, so it goes through a table
    assert f"setvar VAR_0x8007, {0x800D}" in line
    from upc.export_scripts import HELPERS
    assert "VarGet(gSpecialVar_0x8007)" in HELPERS["UpcTrainerFromVar"] and "/*TRAINERS*/" in HELPERS["UpcTrainerFromVar"]
    assert res.issues == [] and res.stats["trainer_from_var"] == 1


def _special(name, i=0, var=None):
    from upc import translate

    class FakeRom:
        is_firered_family = True

        def is_ptr(self, v):
            return False
    ids = {translate.specials.fr_name(k): k for k in range(0x1A0)}
    args = {"special_id": ids[name]} | ({"output": var} if var else {})
    cmd = {"name": "specialvar" if var else "special", "args": args, "offset": 0x10}
    return translate.translate_command(FakeRom(), cmd, {"special": ["special_id"], "specialvar": ["output", "special_id"]}, translate.Result())


def test_specials_that_look_elsewhere_for_their_numbers():
    """FireRed's trades, tutors and PCs keep their numbers in other variables than the expansion's specials of the same name."""
    from upc.export_scripts import HELPERS
    from upc.translate import FIRERED_ARGUMENTS
    assert set(FIRERED_ARGUMENTS.values()) <= set(HELPERS)
    assert "UpcTradeInfo" in _special("GetInGameTradeSpeciesInfo", var=0x800D)
    assert "UpcTradeCreate" in _special("CreateInGameTradePokemon")
    assert "UpcMoveTutor" in _special("ChooseMonForMoveTutor")
    assert _special("AnimatePcTurnOff").split() == ["special", "UpcPcScreenOff"]


def test_cfru_tutors_past_the_table():
    from upc import firered, firered_data as fd
    from upc.rom import Rom
    f = Path("/home/claude/rom/unbound.gba")
    if not f.exists():
        pytest.skip("needs Unbound")
    rom = Rom(f.read_bytes())
    rom._item_count, rom._move_count = 700, 900
    names = {m["id"]: m["name"] for m in firered.read_moves(rom, 900)}
    assert [names[m] for m in fd.special_tutors(rom)][:4] == ["Draco Meteor", "Secret Sword", "Relic Song", "Volt Tackle"]


def test_unknown_script_commands_are_reported():
    import struct
    from upc import scripts
    f = Path("/home/claude/rom/fr10.gba")
    if not f.exists():
        pytest.skip("needs FireRed")
    from upc.rom import Rom
    d = bytearray(f.read_bytes())
    table = struct.unpack_from("<I", d, scripts.SCRIPT_TABLE_REF)[0] - 0x08000000
    said = {"scripts": {0: [{"opcode": 0x29, "name": "setflag"}, {"opcode": 0x46, "name": "checkitemspace"}]}}
    assert scripts.replaced_commands(Rom(bytes(d)), said) == {}
    for op in (0x29, 0x46):
        struct.pack_into("<I", d, table + 4 * op, 0x08F00001)
    assert scripts.replaced_commands(Rom(bytes(d)), said) == {"0x29 setflag": 1}
