"""make_hard.py PYODIDE FONT OUT: puts the Hard Mode Maker's page together in OUT, ready for any plain web server (and for its APK).

PYODIDE: the unpacked npm package    FONT: a .woff2 of Jersey 10"""
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
pyodide, font, out = map(Path, sys.argv[1:4])
if out.exists():
    shutil.rmtree(out)
shutil.copytree(root / "app/hardmode/web", out)
for n in ("style.css", "sw.js"):
    shutil.copy(root / "app/web" / n, out / n)
(out / "python").mkdir()
for n in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
    shutil.copy(pyodide / n, out / "python" / n)
shutil.copy(font, out / "jersey10.woff2")
shutil.copy(root / "THIRD_PARTY.md", out / "third-party.txt")
with zipfile.ZipFile(out / "code.zip", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for p in sorted((root / "upc").rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and "reviews" not in p.parts:
            z.writestr(zipfile.ZipInfo(p.relative_to(root).as_posix(), (2026, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
size, h = 0, hashlib.sha256()
files = sorted(p for p in out.rglob("*") if p.is_file() and p.name not in ("version.json", "sw.js"))
for p in files:
    h.update(p.read_bytes())
    size += p.stat().st_size
version = h.hexdigest()[:12]
(out / "version.json").write_text(json.dumps({"version": version, "files": [p.relative_to(out).as_posix() for p in files]}))
(out / "sw.js").write_text((out / "sw.js").read_text().replace("upgrade-VERSION", "hard-" + version))
print(f"{len(files)} files, {size / 1e6:.1f} MB, version {version}")
