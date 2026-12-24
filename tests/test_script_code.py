"""Items that run a script, the hacks' own script routines, memory read by address, and FireRed's rematches."""
import shutil
from pathlib import Path

import pytest

from upc import export_item_scripts as xi, export_rematch, native, script_code as sc, translate
from upc.rom import Rom

ROMS = Path("/home/claude/rom")
CACHE = Path("/root/.cache/upc/pokeemerald-expansion-c9a7ce3b25")


def rom(name):
    p = ROMS / f"{name}.gba"
    if not p.exists():
        pytest.skip("no ROM")
    return Rom(p.read_bytes())


def test_items_that_run_scripts():
    assert xi.read_item_scripts(rom("rocket")) == {356: 0x835DFD, 359: 0x8279A4, 374: 0x87C300}   # Flashlight, Silph Scope, Crowbar
    assert set(xi.read_item_scripts(rom("jj_official_v12"))) == {226}
    assert len(xi.read_item_scripts(rom("odyssey"))) == 10
    assert xi.read_item_scripts(rom("ashgray")) == {}


@pytest.mark.parametrize("name,addr,kind", [
    ("odyssey", 0x08EA27B1, "portrait_show"), ("odyssey", 0x09A06731, "portrait_hide"), ("odyssey", 0x09B03991, "party_set_level"),
    ("odyssey", 0x09B223F1, "dex_flag"), ("odyssey", 0x09B222C1, "evolve"), ("odyssey", 0x09B222F1, "find_species"), ("odyssey", 0x09A4F7F1, "change_species"),
    ("odyssey", 0x09A065C1, "party_remove"), ("jj_official_v12", 0x08956955, "party_remove"), ("jj_official_v12", 0x08853971, "glass_text_on"),
    ("jj_official_v12", 0x08853A81, "glass_text_off"), ("jj_official_v12", 0x08956629, "custom_mon"), ("ghostgrey", 0x0876ADC1, "trainer_pic_show"),
    ("ghostgrey", 0x0876AE61, "trainer_pic_hide"), ("ghostgrey", 0x09045881, "save_game"), ("ghostgrey", 0x08F69791, "object_xy"),
    ("rocket", 0x08827981, "party_level"), ("rocket", 0x0888A38D, "divide_up"), ("rocket", 0x08800D45, "soft_reset")])
def test_routines_are_recognised(name, addr, kind):
    assert native.callnative_kind(rom(name), addr) == kind
    assert sc.NATIVE_HELPERS[kind] in sc.HELPERS


def test_every_helper_is_written():
    assert set(sc.NATIVE_HELPERS.values()) | set(sc.SPECIAL_HELPERS.values()) <= set(sc.HELPERS)
    assert {x for v in sc.NEEDS.values() for x in v.split()} | set(sc.CFRU_SPECIALS.values()) - {*sc.raids.SPECIALS.values(), "UpcSecondTrainerText"} <= set(sc.HELPERS) | set(__import__("upc.export_scripts", fromlist=["HELPERS"]).HELPERS)
    assert sc.order(["UpcDexFlag", "UpcFindSpecies"]) == ["UpcHackNumbers", "UpcDexFlag", "UpcFindSpecies"]
    assert sc.order(["UpcCfruSetSpecies"]) == ["UpcHackNumbers", "UpcCfruMon", "UpcCfruSetSpecies"]


def test_cfru_specials():
    assert native.special_helper(rom("radicalred"), 0x10) == "UpcCfruSetIv"
    assert native.special_helper(rom("odyssey"), 0x10) is None


def test_memory_by_address():
    res = translate.Result()
    cmd = lambda n, **a: sc.ram_command({"name": n, "args": a}, res)
    assert cmd("setptr", value=1, ptr=0x020204B6) == ["\tsetptr 1, gWindows+2"]
    assert cmd("setptr", value=0, ptr=0x04000012) == ["\tsetptr 0, 0x4000012"]
    assert cmd("compare_ptr_to_value", ptr=0x0203F3A9, value=81) == ["\tspecial UpcRefreshRam", "\tcompare_ptr_to_value gUpcFrRam+1, 81"]
    assert cmd("setptr", value=8, ptr=0x020242D4) == ["\tsetptr 8, gParties+80"]
    assert cmd("setptr", value=0, ptr=0x0203B7D4)[0].startswith("\tnop")
    assert cmd("loadword", destIndex=0, value=0x02021D18) == ["\tloadword 0, gStringVar1+72"]
    assert cmd("loadword", destIndex=0, value=0x08123456) is None


def test_rematches(tmp_path):
    r = rom("rocket")
    if not CACHE.exists():
        pytest.skip("no cache")
    for q in ("src/vs_seeker.c", "src/battle_setup.c", "include/config/item.h", "include/constants/opponents_frlg.h", "include/constants/flags_frlg.h",
              "include/constants/flags.h"):
        (tmp_path / q).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(CACHE / q, tmp_path / q)
    rep = export_rematch.export_rematches(r, tmp_path)
    assert rep["rematches"] == 221 and "failed" not in rep
    v = (tmp_path / "src/vs_seeker.c").read_text()
    assert "{TRAINER_YOUNGSTER_BEN, TRAINER_YOUNGSTER_BEN_2, 0xFFFF, TRAINER_YOUNGSTER_BEN_3, TRAINER_YOUNGSTER_BEN_4, 0}" in v
    assert "/*RS*/" not in v and "gRematchTable" not in v
    assert "I_VS_SEEKER_CHARGING        FLAG_SYS_VS_SEEKER_CHARGING" in (tmp_path / "include/config/item.h").read_text()


def test_walking_scripts_and_swarms():
    from upc import export_step_scripts as xw
    assert xw.read_step_scripts(rom("ashgray")) == {"var": 0x407E, "scripts": {1: 0x840F9A, 2: 0x844DE8, 3: 0x8E8DD5}}
    assert xw.read_step_scripts(rom("ghostgrey"))["var"] == 0x500B
    assert xw.read_step_scripts(rom("fr10")) == {}
    r = rom("ashgray")
    assert [native.special_helper(r, i) for i in (0x51, 0x56, 0x57)] == ["UpcNextWildShinySet", "UpcSwarmOn", "UpcSwarmOff"]


def test_shiny_counter():
    assert sc.has_shiny_counter(rom("ghostgrey")) and sc.has_shiny_counter(rom("jj_official_v12"))
    assert not sc.has_shiny_counter(rom("odyssey")) and not sc.has_shiny_counter(rom("fr10"))


def test_cfru_facility_and_timers_by_number():
    from pathlib import Path
    from upc import native, script_code as sc
    from upc.rom import Rom
    for n, base in (("unbound", 0x50C1), ("radicalred", 0x5015)):
        p = Path(f"/home/claude/rom/{n}.gba")
        if not p.exists():
            continue
        r = Rom(p.read_bytes())
        assert sc.facility_vars(r) == base
        assert native.special_helper(r, 0x52) == "UpcFacilityPickTrainer" and native.special_helper(r, 0x49) == "UpcTimerStop"
    assert all(set(v.split()) <= set(sc.HELPERS) for v in sc.NEEDS.values())


def test_ash_gray_step_specials_are_known():
    from pathlib import Path
    from upc import native
    from upc.rom import Rom
    p = Path("/home/claude/rom/ashgray.gba")
    if p.exists():
        r = Rom(p.read_bytes())
        assert [native.special_helper(r, i) for i in (126, 127, 136, 151, 152)] == ["UpcTileId", "UpcTileTerrain", "UpcSafariSteps", "UpcRollGrass", "UpcRollWater"]


def test_a_constant_before_the_push_is_still_code():
    import struct
    code = struct.pack("<4H", 0x2300, 0xB570, 0x4C14, 0x8023) + b"\x01\x02" * 300
    assert not sc_module().is_no_code(code, 0, 0x08000001)
    assert sc_module().is_no_code(b"\xff" * 700, 0, 0x08000001)


def sc_module():
    from upc import script_code
    return script_code
