"""Unbound's Game Settings."""
import re
from pathlib import Path

import pytest

from upc import own_unbound_options as M

ROM = Path("/home/claude/rom/unbound.gba")


@pytest.mark.skipif(not ROM.exists(), reason="needs the hack")
def test_tables():
    d = ROM.read_bytes()
    assert d[M.HOOK[0]:M.HOOK[0] + 8] == M.HOOK[1]
    t, songs = M.data(d, {150: "SPECIES_MEWTWO"})
    assert t.count(", KIND_") == len(M.SETTINGS) and 'COMPOUND_STRING("Skip Cutscenes")' in t and "KIND_NOTFLAG, 2, 0x16e3" in t
    themes = {n: re.search(rf"s{n}Themes\[\] =\n\{{\n(.*?)\n\}};", t, re.S)[1].count("\n") + 1 for n in M.THEMES}
    assert all(k > 5 for k in themes.values()), themes
    assert songs and "Default" in t
