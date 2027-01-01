"""Run once by the workflow "Build the game": makes the whole source out of the upload and the engine it belongs to, and commits it."""
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

new, upload, repo = Path(sys.argv[1]), sys.argv[2], Path(".")


def stop(said: str):
    print(said)
    if "GITHUB_STEP_SUMMARY" in os.environ:
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(said + "\n")
    sys.exit(1)


if (repo / "Makefile").exists():
    stop(f"There's a game in this repo already, and unpacking {upload} would write over what you changed. Make a new repo for it, and delete {upload} from this one.")
about = json.loads((new / "upc-github/game.json").read_text())
url = f"https://codeload.github.com/{about['engine']}/tar.gz/{about['commit']}"
print("Getting the engine:", url)
engine = Path(os.environ.get("RUNNER_TEMP", "/tmp")) / "engine"
with tarfile.open(fileobj=io.BytesIO(urllib.request.urlopen(url, timeout=300).read())) as t:
    t.extractall(engine, filter="data")
engine = next(engine.iterdir())
shutil.rmtree(engine / ".github", ignore_errors=True)     # its own workflows are for its own repo, and a workflow may not write any
for f in about["gone"]:
    (engine / f).unlink(missing_ok=True)
for d in sorted((d for d in engine.rglob("*") if d.is_dir()), reverse=True):
    if not any(d.iterdir()):
        d.rmdir()
for source in (engine, new):
    shutil.copytree(source, repo, dirs_exist_ok=True, symlinks=True)
(repo / upload).unlink()

git = lambda *a: subprocess.run(["git", *a], check=True)
git("config", "user.name", "github-actions[bot]")
git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
git("add", "-A", "-f", ".")                               # also what the engine has git ignore: some of the game's pictures are of those kinds
git("commit", "-q", "-m", f"{about['name']}: the source")
git("push", "-q", "origin", "HEAD")
print("Done:", about["name"])
