"""make_base.py POKEFIRERED OUT: what the app has to know about the original games, from a built pret/pokefirered checkout.

For each game: where its routines and tables are (names and addresses) and where in the ROM each picture is. No content: the app cuts the pictures out of the player's own
ROM and fetches the source files, which it only reads, from pret/pokefirered itself (list.json says which)."""
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

GAMES = {"BPRE0": "pokefirered", "BPRE1": "pokefirered_rev1", "BPGE1": "pokeleafgreen_rev1", "BPGE0": "pokeleafgreen"}
TEXT = ("src/**/*.c", "src/**/*.h", "include/**/*.h", "data/text/fame_checker.inc")
CONTENT = ("src/data/items.h", "src/data/wild_encounters.h")                 # made by the build from the game's data; nothing here needs them
root, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, check=True).stdout
tracked = set(git("ls-files").splitlines())
texts = sorted({p.relative_to(root).as_posix() for g in TEXT for p in root.glob(g)})
made = {t: (root / t).read_text() for t in texts if t not in tracked and t not in CONTENT}
(out / "list.json").write_text(json.dumps({"commit": git("rev-parse", "HEAD").strip(), "files": [t for t in texts if t in tracked], "made": made}))
pictures = [p for d in ("graphics", "data") for p in (root / d).rglob("*") if p.suffix in (".lz", ".4bpp", ".8bpp", ".1bpp", ".gbapal", ".bin", ".rl") and p.is_file()]
for code, stem in GAMES.items():
    if not (root / f"{stem}.gba").exists():
        print("not built:", stem)
        continue
    rom, places = (root / f"{stem}.gba").read_bytes(), {}
    for p in pictures:
        d = p.read_bytes()
        if d and (at := rom.find(d)) >= 0:
            places[p.relative_to(root).as_posix()] = [at, len(d)]
    names = [f"{a} {k} {n}" for a, k, n in (l.split() for l in subprocess.run(["arm-none-eabi-nm", str(root / f"{stem}.elf")], capture_output=True, text=True, check=True).stdout.splitlines() if len(l.split()) == 3)
             if a[:2] in ("08", "02", "03") and not n.startswith(("$", ".L"))]
    data = {"stem": stem, "sha1": hashlib.sha1(rom).hexdigest(), "pictures": places, "sym": "\n".join(names), "map": (root / f"{stem}.map").read_text()}
    (out / f"{code}.json.gz").write_bytes(gzip.compress(json.dumps(data).encode(), 9, mtime=0))
    print(stem, len(places), "pictures", len(names), "names", (out / f"{code}.json.gz").stat().st_size)
