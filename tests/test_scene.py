"""The app's picture made from the picked game (app/web/scene.js). The games themselves are only on the developer's machine."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROMS = Path("/home/claude/rom")
RUN = """
const S = require(process.argv[1]), b = new Uint8Array(process.argv[2] === '-' ? 0x200000 : require('fs').readFileSync(process.argv[2]));
if (process.argv[2] === '-') { b.set([66, 80, 82, 69], 0xAC); for (let i = 0x1000; i < b.length; i++) b[i] = i * 7919 >> 5; }
const r = S.read(b);
console.log(JSON.stringify(r && { frames: r.player.frames.length, towns: r.towns.map(t => ({ w: t.w, h: t.h, size: t.below.length, path: t.path })) }));
"""
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node isn't installed")


def read(rom):
    return json.loads(subprocess.run(["node", "-e", RUN, str(ROOT / "app/web/scene.js"), str(rom)], capture_output=True, text=True, check=True).stdout)


def test_a_file_that_makes_no_sense_leaves_the_own_picture():
    assert read("-") is None


@pytest.mark.parametrize("name", ["fr10", "fr11", "lg11", "em", "ashgray", "ghostgrey", "unbound", "odyssey", "radicalred", "rocket"])
def test_towns(name):
    rom = ROMS / f"{name}.gba"
    if not rom.exists():
        pytest.skip("no such game here")
    got = read(rom)
    assert got["frames"] == 9 and len(got["towns"]) >= 3
    for t in got["towns"]:
        assert t["size"] == t["w"] * t["h"] and len(t["path"]) > 10
        assert all(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1 for a, b in zip(t["path"], t["path"][1:]))       # one block at a time
        assert t["path"][-1][1] == t["path"][-2][1] - 1                                                      # up through the door
