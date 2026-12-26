"""CFRU's trainer battles, spreads and levels (upc/trainer_builds.py, upc/scripts.py)."""
import struct
from pathlib import Path

import pytest

from upc import export_scripts, scripts, trainer_builds as tb, translate
from upc.rom import Rom

ROMS = Path("/home/claude/rom")


def rom(name):
    p = ROMS / f"{name}.gba"
    if not p.exists():
        pytest.skip(f"no {name}")
    return Rom(p.read_bytes())


def test_hidden_power_ivs():
    for kind, bits in ((10, 40), (12, None), (17, 63)):
        ivs = tb.hidden_power_ivs(kind)
        b = sum((v & 1) << i for i, v in enumerate(ivs))
        assert b * 15 // 63 == kind - 2 and min(ivs) >= 30


def test_lines_are_in_the_party_files_order():
    out = tb.lines({"ivs": [31, 30, 29, 28, 27, 26], "evs": [6, 252, 0, 0, 0, 252], "nature": "Jolly"}, "ABILITY_LEVITATE")
    assert out == ["IVs: 31 HP / 30 Atk / 29 Def / 27 SpA / 26 SpD / 28 Spe", "EVs: 6 HP / 252 Atk / 252 Spe", "Jolly Nature", "Ability: ABILITY_LEVITATE"]


@pytest.mark.parametrize("name,rows,flag", [("unbound", 141, 0x9FC), ("radicalred", 154, 0x90E)])
def test_the_tables_are_found(name, rows, flag):
    r = rom(name)
    b = tb.read(r)
    assert len(b.rows) >= rows and b.rows[1]["evs"] == [6, 252, 0, 0, 0, 252] and b.class_ivs[0x54] == 31
    assert tb.level_flag(r.data) == flag


def test_a_game_with_fireds_builder_keeps_its_rule():
    assert tb.read(rom("odyssey")) is None and tb.read(rom("fr10")) is None


def test_cfru_battle_types_are_read_and_written():
    r = rom("unbound")
    o = 0x1E99974
    cmd, nxt = scripts.decode_command(r, o, scripts.defs_for(r))
    assert cmd["args"]["type"] == 13 and nxt == o + 14 and r.is_ptr(cmd["args"]["pointer2"])
    res = translate.Result()
    line = translate.translate_command(r, cmd, {}, res)
    assert line.startswith("\ttrainerbattle LOCALID_NONE, ") and line.endswith("TRUE, FALSE, FALSE, 0x80") and line.count(",") == 20


def test_a_script_keeps_what_comes_before_junk():
    d = bytearray(b"\xff" * 0x400)
    d[0x300:0x304] = bytes([0x5A, 0x6A, 0xF0, 0xFF])      # faceplayer, lock, and nothing FireRed has
    cmds, _ = scripts.decode_script(Rom(bytes(d)), 0x300, scripts.load_defs())
    assert [c["name"] for c in cmds][-1] == "end" and len(cmds) == 3
    with pytest.raises(scripts.ScriptError):
        scripts.decode_script(Rom(bytes(d)), 0x310, scripts.load_defs())


def test_backwards_and_diagonal_steps():
    r = rom("unbound")
    every = {f"{a}_{b}" for a in ("face", "walk_slow_stairs", "walk_slow", "walk", "walk_fast") for b in ("down", "up", "left", "right")}
    every |= {f"{a}_{b}" for a in ("walk_diag", "walk_slow_diag") for b in ("southwest", "southeast", "northwest", "northeast")}
    every |= {"lock_facing_direction", "unlock_facing_direction"}
    m = export_scripts.more_moves(r, every)
    assert m[0xB7] == ["face_up", "lock_facing_direction", "walk_fast_down", "unlock_facing_direction"]
    assert m[0xC9][2] == "walk_slow_diag_northeast"
    assert export_scripts.more_moves(rom("radicalred"), every) == {}


def test_text_variables():
    from upc import string_vars
    assert string_vars.read(rom("unbound").data) == [0, 32, 64, 96, 128, 160, 260]
    assert string_vars.read(rom("odyssey").data) is None
