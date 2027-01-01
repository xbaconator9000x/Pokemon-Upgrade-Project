import json
import shutil
import subprocess
import zipfile
from pathlib import Path

import pytest

from upc import app


def packed(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for n, d in files.items():
            z.writestr(n, d)
    return str(path)


def test_the_engine_files_come_back_and_the_games_own_stay(tmp_path):
    z = packed(tmp_path / "e.zip", {"engine-1/": "", "engine-1/Makefile": "theirs", "engine-1/src/a.c": "theirs", "engine-1/docs/x.md": "no", "engine-1/test/t.h": "yes", "engine-1/src/gone.c": "x"})
    tree = tmp_path / "game"
    (tree / "src").mkdir(parents=True)
    (tree / "src/a.c").write_text("mine")
    app.lay_out_source(str(tree), json.dumps(["Makefile", "src/a.c", "docs/x.md", "test/t.h"]), z)
    assert (tree / "src/a.c").read_text() == "mine" and (tree / "Makefile").read_text() == "theirs" and (tree / "test/t.h").exists()
    assert not (tree / "docs").exists() and not (tree / "src/gone.c").exists()


@pytest.mark.parametrize("top", ["", "My Game/", "repo-main/"])
def test_a_source_zip_from_elsewhere(tmp_path, top):
    z = packed(tmp_path / "s.zip", {top + "Makefile": "m", top + "include/constants/expansion.h": "h", top + "tools/agbcc/Makefile": "other", top + ".git/config": "no", top + "build/a.o": "no", top + "../up": "no"})
    app.unpack_source(str(tmp_path / "game"), z)
    assert sorted(p.relative_to(tmp_path / "game").as_posix() for p in (tmp_path / "game").rglob("*") if p.is_file()) == ["Makefile", "include/constants/expansion.h", "tools/agbcc/Makefile"]


def test_not_a_source(tmp_path):
    with pytest.raises(ValueError, match="no source in this zip"):
        app.unpack_source(str(tmp_path / "game"), packed(tmp_path / "s.zip", {"readme.txt": "hi"}))


@pytest.mark.skipif(not shutil.which("node"), reason="no node here")
def test_the_editor():
    r = subprocess.run(["node", str(Path(__file__).with_name("source_app.test.js"))], capture_output=True, text=True)
    assert r.stdout.strip() == "ok", r.stderr
