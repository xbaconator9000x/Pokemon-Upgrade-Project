"""The scripts the engine itself starts (upc/export_engine_scripts.py)."""
import struct
from pathlib import Path

import pytest

from upc import export_engine_scripts as X
from upc.rom import Rom

BASE = Path("/home/claude/rom/fr10.gba")
TREE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
rom_ = pytest.mark.skipif(not BASE.exists(), reason="needs FireRed")
tree_ = pytest.mark.skipif(not TREE.exists(), reason="needs the expansion")


@rom_
def test_firered_itself_has_only_the_pc():
    assert X.read(Rom.load(BASE)) == {0x1A6955: 0x1A6955}


@rom_
def test_a_script_of_the_hacks_own_is_found_where_the_code_points():
    d = bytearray(BASE.read_bytes())
    d[0x800000:0x800002] = b"\x6a\x02"                        # lockall; end
    struct.pack_into("<I", d, X.NAMED_AT[0x1A8D97], 0x08800000)
    assert X.read(Rom(bytes(d)))[0x1A8D97] == 0x800000


@tree_
def test_every_label_is_in_the_expansion():
    for file, label, _ in X.SCRIPTS.values():
        assert f"{label}::" in (TREE / file).read_text(), label


@tree_
def test_the_label_leads_to_the_hacks_script_once(tmp_path):
    f = tmp_path / "data/scripts/pc.inc"
    f.parent.mkdir(parents=True)
    f.write_text((TREE / "data/scripts/pc.inc").read_text())
    assert X._lead(tmp_path, "data/scripts/pc.inc", "EventScript_PC", "Mine")
    assert "EventScript_PC::\n\tgoto Mine @" in f.read_text()
    assert not X._lead(tmp_path, "data/scripts/pc.inc", "EventScript_PC", "Mine")


def test_a_script_with_a_gap_is_not_used(tmp_path):
    f = tmp_path / "data/scripts/upc_x.inc"
    f.parent.mkdir(parents=True)
    f.write_text("A::\n\tlock\n\tgoto_if EQUAL, B\n\tend\n\nB::\n\tnop @ UNMAPPED special X #1\n\tend\n\nC::\n\tcall D\n\tend\n\nD::\n\treturn\n")
    assert X._flawed(tmp_path, "A").startswith("UNMAPPED") and X._flawed(tmp_path, "C") == "" and X._flawed(tmp_path, "Z") == "not written"


@rom_
@tree_
def test_pc_menu(tmp_path):
    f = tmp_path / "src/script_menu.c"
    f.parent.mkdir()
    f.write_text((TREE / "src/script_menu.c").read_text())
    assert X.pc_menu(Rom.load(BASE), tmp_path) and X.pc_menu(Rom.load(BASE), tmp_path)
    t = f.read_text()
    assert "PROF. OAK" in t and "sPCNameStrings" not in t and t.count("sText_UpcOaksPC[]") == 1
