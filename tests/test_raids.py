"""Raid dens, partners and two-trainer battles of CFRU hacks, read from the ROMs."""
from pathlib import Path

import pytest

from upc import export_graphics, partners, raids
from upc.rom import Rom

ROMS = Path("/home/claude/rom")


def _rom(name):
    p = ROMS / f"{name}.gba"
    if not p.exists():
        pytest.skip("no ROM")
    return p.read_bytes()


def test_tables():
    u = raids.read(_rom("unbound"))
    assert len(u["places"]) == 32 and u["flag"] == 0x1800 and u["here"] == {0x68, 0x7B, 0x7E, 0x9D, 0xBD}
    assert [p["name"] for p in u["partners"]][:3] == ["Cathy", "Ginger", "Abimbola"] and bytes(u["levels"]) == raids.LEVELS
    r = raids.read(_rom("radicalred"))
    assert r["here"] is None and len(r["partners"]) == 8 and list(r["levels"][2:4]) == [20, 25]
    assert raids.read(_rom("ashgray")) is None


def test_backs_and_their_palettes():
    own = export_graphics.read_own_back_frames(Rom(_rom("unbound")))
    assert len(own) >= 20 and all(len(g["pal"]) == 32 and len(g["pic"]) in (0x2000, 0x2800) for g in own.values())
    assert export_graphics.read_own_back_frames(Rom(_rom("odyssey"))) == {}


def test_the_variables_come_from_the_scripts():
    text = "\tsetflag 0x9F4\n\tsetvar 0x50BE, 0xCD\n\tsetvar 0x50BF, 0x27\n\tsetvar 0x50C0, 9\n"
    assert partners.variables(text, 0x9F4) == (0x50BE, {0xCD}, {0x27: 9})
    assert partners.variables(text, 0x123) is None
    published = "\tsetflag 0x909\n\tsetvar 0x5011, 0x37\n\tsetvar 0x5012, 2\n\tsetvar 0x5010, 0x36\n"
    assert partners.variables(published, 0x909) == (0x5010, {0x36}, {0x37: 2})


def test_a_partner_picked_by_code():
    text = "\tcallnative UpcNative_09ECA490__s8005\n\tcopyvar 0x50BF, VAR_0x8000\n\tsetvar 0x50C0, 8\n"
    assert partners.picked(text, 0x50BE, _rom("unbound")) == {326: 8, 327: 8, 328: 8}


def test_partner_team_is_put_in_and_taken_out(tmp_path):
    from upc import partners
    (tmp_path / "src").mkdir(); (tmp_path / "include").mkdir()
    (tmp_path / "src/battle_main.c").write_text('#include "global.h"\nstatic void ReturnFromBattleToOverworld(void)\n{\n    X();\n}\n')
    (tmp_path / "src/upc_raids.c").write_text('#include "global.h"\n        FillPartnerParty(gPartnerTrainerId);\n')
    assert partners.team(tmp_path) == [] and partners.team(tmp_path) == []
    raid = (tmp_path / "src/upc_raids.c").read_text()
    assert raid.count("UpcPartnerTeamIn();") == 1 and raid.index("UpcPartnerTeamIn();") < raid.index("FillPartnerParty(")
    assert (tmp_path / "src/battle_main.c").read_text().count("UpcPartnerTeamOut();") == 1


def test_a_screen_of_another_drawing_is_left_alone():
    from upc.resolve_interface import _same_screen
    was = bytes(range(200)) * 2
    assert _same_screen(was, was) and _same_screen(was[:300] + bytes(100), was)
    assert not _same_screen(was + was, was) and not _same_screen(bytes(400), was)
