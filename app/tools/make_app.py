"""make_app.py PROGRAMS PYODIDE FONT OUT: puts the page together in OUT, ready for any plain web server (and for the APK's assets).

PROGRAMS: what app/toolchain made (*.js, *.wasm)    PYODIDE: the unpacked npm package    FONT: a .woff2 of Jersey 10"""
import gzip
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
programs, pyodide, font, out = map(Path, sys.argv[1:5])
web = root / "app/web"
if out.exists():
    shutil.rmtree(out)
shutil.copytree(web, out)
(out / "programs").mkdir()
for f in sorted(programs.glob("*")):
    if f.suffix in (".js", ".wasm"):
        shutil.copy(f, out / "programs" / f.name)
(out / "python").mkdir()
for n in ("pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"):
    shutil.copy(pyodide / n, out / "python" / n)
shutil.copy(font, out / "jersey10.woff2")
shutil.copy(root / "THIRD_PARTY.md", out / "third-party.txt")
shutil.copy(root / "upc/data/github/build.yml", out / "build.yml")
subprocess.run([sys.executable, str(root / "app/tools/pack_code.py"), str(out / "code.zip")], check=True)

# the parts of the C library the engine is compiled with and linked to
parts, gcc = [], Path(subprocess.run(["arm-none-eabi-gcc", "-print-file-name=include"], capture_output=True, text=True).stdout.strip())
for f in sorted(gcc.glob("*.h")):
    if f.name.startswith(("std", "limits", "float", "syslimits")):
        parts.append(("/sys/include/" + f.name, f.read_bytes()))
have = {p for p, _ in parts}
newlib = Path(subprocess.run(["arm-none-eabi-gcc", "-print-sysroot"], capture_output=True, text=True).stdout.strip() or "/usr/lib/arm-none-eabi") / "include"
if not (newlib / "string.h").exists():
    newlib = Path("/usr/lib/arm-none-eabi/include")
for f in sorted(newlib.resolve().rglob("*.h")):
    name = "/sys/include/" + f.relative_to(newlib.resolve()).as_posix()
    if "c++" not in f.parts and name not in have:
        parts.append((name, f.read_bytes()))
with tempfile.TemporaryDirectory() as d:
    engine = Path.home() / ".cache/upc"
    tree = next(p for p in engine.glob("pokeemerald-expansion-*") if (p / "libagbsyscall").is_dir())
    shutil.copytree(tree / "libagbsyscall", Path(d) / "sys")
    for name in ("include", "asm", "constants", "tools"):
        (Path(d) / name).symlink_to(tree / name)
    subprocess.run(["make", "-C", str(Path(d) / "sys"), "MODERN=1"], check=True, capture_output=True)
    libs = [Path(d) / "sys/libagbsyscall.a"] + [Path(subprocess.run(["arm-none-eabi-gcc", "-mthumb", f"-print-file-name={n}"], capture_output=True, text=True).stdout.strip()) for n in ("libgcc.a", "libc.a", "libnosys.a")]
    for a in libs:
        slim = Path(d) / a.name
        subprocess.run(["arm-none-eabi-objcopy", "-g", "-R", ".comment", str(a), str(slim)], check=True)
        parts.append(("/sys/lib/" + a.name, slim.read_bytes()))
blob = json.dumps([[p, len(b)] for p, b in parts]).encode() + b"\n" + b"".join(b for _, b in parts)
(out / "sys.bin.gz").write_bytes(gzip.compress(blob, 9, mtime=0))
sha = (root / "packs/quest_log/expansion/BASE_COMMIT").read_text().strip()
(out / "ui.js").write_text((out / "ui.js").read_text().replace("ENGINE_SHA", sha))
sys.path.insert(0, str(root))
from upc import options                                                   # noqa: E402
(out / "styles.json").write_text(json.dumps(options.STYLES, ensure_ascii=False, separators=(",", ":")))
(out / "options.json").write_text(json.dumps(options.SECTIONS, ensure_ascii=False, separators=(",", ":")))
(out / "ui.js").write_text((out / "ui.js").read_text().replace("SWITCHES_LEFT_OUT", " ".join(sorted(options.LEFT_OUT))))
version = re.search(r'versionName="([\d.]+)"', (root / "app/android/AndroidManifest.xml").read_text())[1]
news = (root / "app/news.txt").read_text().strip()                         # a sentence or two about this version, for people who still have an older one
(out / "ui.js").write_text((out / "ui.js").read_text().replace("APP_VERSION", version))
(out / "engine-url.txt").write_text(f"https://codeload.github.com/rh-hideout/pokeemerald-expansion/zip/{sha}\n")
size, h = 0, hashlib.sha256()
files = sorted(p for p in out.rglob("*") if p.is_file() and p.name not in ("version.json", "sw.js"))
for p in files:
    h.update(p.read_bytes()); size += p.stat().st_size
(out / "version.json").write_text(json.dumps({"version": h.hexdigest()[:12], "app": version, "news": news, "files": [p.relative_to(out).as_posix() for p in files]}))
(out / "sw.js").write_text((out / "sw.js").read_text().replace("VERSION", h.hexdigest()[:12]))
print(f"{len(files)} files, {size / 1e6:.1f} MB, version {h.hexdigest()[:12]}")
