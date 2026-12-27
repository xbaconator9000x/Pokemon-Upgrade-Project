"""What a hack's author made up: abilities and moves written into the engine. And the pictures a build leaves out."""
import re
import struct
from pathlib import Path

import pytest

from upc import build_plan, new_abilities, new_moves
from upc import export_graphics as eg
from upc.rom import Rom

ENGINE = next(iter(sorted(Path.home().glob(".cache/upc/pokeemerald-expansion-*"))), None)
engine = pytest.mark.skipif(ENGINE is None, reason="the engine isn't downloaded")


def tree(tmp_path, names):
    for n in names:
        (tmp_path / n).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / n).write_text((ENGINE / n).read_text())
    return tmp_path


@engine
def test_every_ability_finds_its_place(tmp_path):
    files = {new_abilities.UTIL, new_abilities.MAIN, new_abilities.TURN, new_abilities.MOVE, new_abilities.SCRIPT, "include/constants/moves.h", "include/constants/abilities.h",
             *(str(p.relative_to(ENGINE)) for d in ("src", "include", "data") for p in (ENGINE / d).rglob("battle*.*") if p.is_file())}
    t = tree(tmp_path, files)
    got = new_abilities.apply(t, {k: f"ABILITY_UPC_{k}" for k in new_abilities.WHAT} | {"SOMETHINGELSE": "ABILITY_UPC_SOMETHINGELSE"})
    assert set(got["working"]) == set(new_abilities.WHAT) and list(got["name_only"]) == ["SOMETHINGELSE"]
    assert "case ABILITY_UPC_ABYSSGRACE:" in (t / new_abilities.UTIL).read_text()


def block(name, effect="EFFECT_HIT"):
    return f"    [MOVE_UPC_{name}] =\n    {{\n        .effect = {effect},\n        .power = 1,\n        .target = TARGET_USER,\n        .battleAnimScript = gBattleAnimMove_Pound,\n    }},\n"


@engine
def test_moves(tmp_path):
    t = tree(tmp_path, [new_moves.UTIL, new_moves.SCRIPTS, new_moves.COMMANDS])
    f = t / "src/data/moves_info.h"
    f.parent.mkdir(parents=True)
    f.write_text("{\n" + "".join(block(n) for n in ("TITAN_KILLER", "CHAIN_KILLER", "AD_NIHILO", "CHIME_BOOST", "DRACO_BARRAGE", "SUMMER_TANGO", "OTHER")) + "};\n")
    got = new_moves.apply(None, t)["moves"]
    assert set(got) == {"TITAN_KILLER", "CHAIN_KILLER", "AD_NIHILO", "CHIME_BOOST", "DRACO_BARRAGE", "SUMMER_TANGO"}
    part = {m[1]: m[2] for m in re.finditer(r"\[MOVE_UPC_(\w+)\] =\n(.*?)\n    \},", f.read_text(), re.S)}
    assert ".power = 120," in part["TITAN_KILLER"] and part["TITAN_KILLER"].count(".power") == 1
    assert ".argument = { .status = STATUS1_ANY }," in part["CHAIN_KILLER"] and "MOVE_EFFECT_CLEAR_SMOG" in part["AD_NIHILO"]
    assert ".target = TARGET_USER_AND_ALLY," in part["CHIME_BOOST"] and part["OTHER"] in block("OTHER")
    util, script = (t / new_moves.UTIL).read_text(), (t / new_moves.SCRIPTS).read_text()
    assert util.count("gBattleStruct->dynamicMoveCategory = DAMAGE_CATEGORY_NONE;") == (ENGINE / new_moves.UTIL).read_text().count("gBattleStruct->dynamicMoveCategory = DAMAGE_CATEGORY_NONE;")
    assert script.count("call BattleScript_UpcMore\n") == len(new_moves.AFTER) and "{ MOVE_UPC_SUMMER_TANGO, 0, 1," in (t / new_moves.COMMANDS).read_text()


@engine
def test_no_moves_no_change(tmp_path):
    t = tree(tmp_path, [new_moves.UTIL, new_moves.SCRIPTS, new_moves.COMMANDS, "src/data/moves_info.h"])
    assert new_moves.apply(None, t) == {"moves": []}
    assert all((t / n).read_text() == (ENGINE / n).read_text() for n in (new_moves.UTIL, new_moves.SCRIPTS, new_moves.COMMANDS))


def test_pictures_asked_for():
    names = {"graphics/a/front.png", "graphics/b.4bpp.smol"}
    asked = lambda p: build_plan._asked(p, names)  # noqa: E731
    assert asked("graphics/a/front.4bpp") is False and asked("graphics/b.4bpp.smol")
    assert asked(f"{build_plan.ASSETS}/graphics/a/front.png.4bpp.smol") and not asked(f"{build_plan.ASSETS}/graphics/c/front.png.4bpp.smol")


def test_outfit_backs():
    d = bytearray(0x300000)
    d[0xAC:0xB0] = b"BPRE"
    hook, k, pool, table = eg.OUTFIT_BACK, 0x200002, 0x200040, 0x210000
    d[k:k + len(hook)] = hook
    for at, value in ((k + 2, 0x4062), (k + 12, 0x08000000 + table)):
        struct.pack_into("<I", d, ((at + 4) & ~3) + 4 * d[at], value)
    for i in range(5):
        struct.pack_into("<II", d, table + 40 + 8 * i, 0x08220000 + 0x800 * i, 0x08230000)
    d[0x220000:0x222800] = b"\x12" * 0x2800
    d[table + 80:table + 120] = b"\xff" * 40
    var, looks = eg.read_outfit_backs(Rom(bytes(d)))
    assert var == 0x4062 and list(looks) == [1] and len(looks[1]["pic"]) == 0x2800
    assert eg.read_outfit_backs(Rom(bytes(0x300000))) is None
