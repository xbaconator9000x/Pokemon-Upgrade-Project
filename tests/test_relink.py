"""The hack's own routines, written out by upc.relink, have to be something the assembler takes."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from upc import relink
from upc.rom import Rom

ROMS = Path("/home/claude/rom")


@pytest.mark.parametrize("name", ["radicalred", "unbound"])
def test_the_relinked_code_assembles(name, tmp_path, monkeypatch):
    gas = shutil.which("arm-none-eabi-as")
    if not gas or not (ROMS / f"{name}.gba").exists() or not (ROMS / "fr10.gba").exists():
        pytest.skip("needs the ROMs and the assembler")
    monkeypatch.setattr(relink, "BASE", (ROMS / "fr10.gba").read_bytes())
    r = Rom((ROMS / f"{name}.gba").read_bytes())
    relink.begin(r)
    try:
        done = [i for i in range(0x1000) if relink.special(r, i)]
        assert len(done) > 40
        text = relink.LINKER.assembly()
        assert not re.search(r"gUpcHackRam_[0-9A-F]{8}\b", text) and set(re.findall(r"gUpcHackRam_\w+", text)) <= set(re.findall(r"gUpcHackRam_\w+", relink.LINKER.private_c()))
        (tmp_path / "a.s").write_text(text)
        p = subprocess.run([gas, "-mcpu=arm7tdmi", "-mthumb-interwork", "-o", str(tmp_path / "a.o"), str(tmp_path / "a.s")], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr[:2000]
    finally:
        relink.begin(Rom(relink.BASE))


def test_every_wrapper_can_be_written_out():
    for n, (c, _) in relink.WRAPPERS.items():
        relink.wrapper_code([n])
    text = relink.wrapper_code(relink.WRAPPERS)
    assert all(text.count(b) == 1 for _, b in relink.WRAPPERS.values() if b)
