import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "tools/force_battle_patch.py"
INTRO = '#include "global.h"\n\nvoid f(void)\n{\n    {\n        InitHeap(gHeap, HEAP_SIZE);\n    }\n}\n'


def test_player_option_and_undo(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / "include").mkdir()
    (tmp_path / "include/battle_setup.h").write_text("TRAINER_BATTLE_PARAM")
    intro = tmp_path / "src/intro.c"
    intro.write_text(INTRO)
    run = lambda *a: subprocess.run([sys.executable, str(TOOL), str(tmp_path), *a], check=True, capture_output=True)
    run("--trainer", "TRAINER_X", "--difficulty", "2", "--player", "SPECIES_GENGAR:50:MOVE_SPLASH:1")
    s = intro.read_text()
    assert "SPECIES_GENGAR, 50" in s and "SetMonMoveSlot(&gPlayerParty[0], MOVE_SPLASH, 0)" in s
    assert "u16 hp = 1;" in s and "FLAG_BADGE08_GET" in s and "VarSet(B_VAR_DIFFICULTY, 2)" in s
    run("--undo")
    assert "UPC TEST ONLY" not in intro.read_text()
