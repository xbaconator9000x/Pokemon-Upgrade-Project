"""The report a tester sends from the app: what goes into it (port.gaps) and, in report.test.js, how it reads and who takes it."""
import shutil
import subprocess
from pathlib import Path

import pytest

from upc import port


@pytest.mark.skipif(not shutil.which("node"), reason="no node here")
def test_report_and_relay():
    r = subprocess.run(["node", str(Path(__file__).with_name("report.test.js"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_gaps_names_what_was_left_and_not_what_is_usual():
    got = port.gaps({"species_names": {"unmatched": ["5 Chillet"], "matched": 400}, "avatar": {"skipped": "no avatar override in InitPlayerAvatar"},
                     "maps": {"unmapped_gfx": [], "scripts": {"commands_left_out": {"count": 0, "names": []}, "text_kept_as_bytes": {"count": 9, "sample": ["a", "b"]}}},
                     "encounters": {"unmapped": [f"MAP_{i}" for i in range(500)]}})
    assert got[:2] == [{"what": "species names unmatched", "count": 1, "which": "5 Chillet"}, {"what": "maps scripts text kept as bytes", "count": 9, "which": "a, b"}]
    assert got[2]["count"] == 500 and len(got[2]["which"]) < 370 and len(got) == 3


def test_page_keeps_the_browsers_own_functions():
    """ui.js is a plain script, so a function called `open` in it would replace window.open, which the links to GitHub use."""
    import re
    names = set(re.findall(r"^(?:async )?function (\w+)", (Path(__file__).parents[1] / "app/web/ui.js").read_text(), re.M))
    assert not names & {"open", "close", "stop", "print", "find", "focus", "blur", "alert", "confirm", "prompt", "scroll", "fetch", "name", "status"} - {"find"}
