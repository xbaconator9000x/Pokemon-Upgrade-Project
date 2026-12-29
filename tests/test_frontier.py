"""The hack's own battle facilities (upc.frontier): the tables read from a real hack, and what is written for the port."""
import re
from pathlib import Path

import pytest

from upc import frontier

ROMS = Path("/home/claude/rom")


@pytest.mark.parametrize("name,men,teams", [("unbound", 154, 2000), ("radicalred", 142, 1500)])
def test_tables_of_real_hacks(name, men, teams):
    f = ROMS / f"{name}.gba"
    if not f.is_file():
        pytest.skip("needs the hack")
    t = frontier.read(f.read_bytes())
    assert len(t["men"]) == men and len(t["teams"]["all"]) >= teams and len(t["special"]) >= 10
    assert all(len(x["words"]) == 3 and all(x["words"]) for x in t["men"]) and len(t["circus"]) == 32
    for rows in t["teams"].values():
        assert all(s[11] and s[1] < 25 for s in rows)
    assert len(frontier.looks(f.read_bytes())) > 20


def test_other_games_have_none():
    assert frontier.read(bytes(0x1000010)) is None
    f = ROMS / "ashgray.gba"
    if f.is_file():
        assert not frontier.looks(f.read_bytes())


def test_engine_hooks(tmp_path):
    trees = sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/src/frontier_util.c"))
    if not trees:
        pytest.skip("needs the engine")
    root = trees[0].parent.parent
    files = [f"src/{n}.c" for n in ("frontier_util", "party_menu", "pokemon", "battle_script_commands", "battle_util", "battle_main")] + ["include/frontier_util.h"]
    for n in files:
        (tmp_path / n).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / n).write_text((root / n).read_text())
    rep: dict = {}
    frontier._engine(tmp_path, rep)
    assert "not_hooked" not in rep
    before = {n: (tmp_path / n).read_text() for n in files}
    frontier._engine(tmp_path, rep)
    assert before == {n: (tmp_path / n).read_text() for n in files}          # once is enough
    assert len(re.findall(r"UpcBattlerType\(", "".join(before.values()))) >= 6
