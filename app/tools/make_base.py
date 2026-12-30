"""make_base.py CHECKOUT OUT: what the app has to know about the original games, from a built pret/pokefirered,
pret/pokeemerald or pret/pokeruby checkout.

For each game: where its routines and tables are (names and addresses) and where in the ROM each picture is. No content: the app cuts the pictures out of the player's own
ROM and fetches the source files, which it only reads, from pret itself (list.json, list-emerald.json or list-ruby.json says which)."""
import gzip
import hashlib
import json
import subprocess
import sys
from pathlib import Path

EMERALD = {"BPEE0": "pokeemerald"}
RUBY = {f"{c}{r}": f"{s}_rev{r}" if r else s for c, s in (("AXVE", "pokeruby"), ("AXPE", "pokesapphire")) for r in range(3)}
GAMES = {"BPRE0": "pokefirered", "BPRE1": "pokefirered_rev1", "BPGE1": "pokeleafgreen_rev1", "BPGE0": "pokeleafgreen"}
TEXT = ("src/**/*.c", "src/**/*.h", "include/**/*.h", "data/text/fame_checker.inc")
CONTENT = ("src/data/items.h", "src/data/wild_encounters.h")                 # made by the build from the game's data; nothing here needs them
root, out = Path(sys.argv[1]), Path(sys.argv[2])
emerald = (root / "pokeemerald.gba").exists()
ruby = (root / "pokeruby.gba").exists()
if emerald or ruby:
    GAMES = EMERALD if emerald else RUBY
out.mkdir(parents=True, exist_ok=True)
git = lambda *a: subprocess.run(["git", "-C", str(root), *a], capture_output=True, text=True, check=True).stdout
tracked = set(git("ls-files").splitlines())
texts = sorted({p.relative_to(root).as_posix() for g in TEXT for p in root.glob(g)})
made = {t: (root / t).read_text() for t in texts if t not in tracked and t not in CONTENT}
(out / ("list-emerald.json" if emerald else "list-ruby.json" if ruby else "list.json")).write_text(json.dumps({"commit": git("rev-parse", "HEAD").strip(), "files": [t for t in texts if t in tracked], "made": made}))
pictures = [p for d in ("graphics", "data") for p in (root / d).rglob("*") if p.suffix in (".lz", ".4bpp", ".8bpp", ".1bpp", ".gbapal", ".bin", ".rl") and p.is_file()]


def packed(rom: bytes, at: int) -> int:
    """How long a compressed picture is where it lies."""
    size, o, n = int.from_bytes(rom[at + 1:at + 4], "little"), at + 4, 0
    while n < size:
        flags = rom[o]
        o += 1
        for b in range(8):
            if n >= size:
                break
            if flags & 0x80 >> b:
                n += (rom[o] >> 4) + 3
                o += 2
            else:
                n, o = n + 1, o + 1
    return o - at


def named(rom: bytes, stem: str) -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from upc import resolve_interface
    from upc.emerald_base import Ref
    from upc.rom import Rom
    ref = Ref(Rom(rom), Rom(rom), root, stem)
    found, _ = resolve_interface.decomp_assets(root, rom, ref.every_name, ())
    return {a["path"]: [a["off"], packed(rom, a["off"]) if a["lz"] else len(a["data"])] for a in found}


for code, stem in GAMES.items():
    if not (root / f"{stem}.gba").exists():
        print("not built:", stem)
        continue
    rom, places = (root / f"{stem}.gba").read_bytes(), {}
    for p in pictures:
        d = p.read_bytes()
        if d and (at := rom.find(d)) >= 0:
            places[p.relative_to(root).as_posix()] = [at, len(d)]
    if emerald or ruby:                                                     # its pictures are only built on the way into an object: found by name instead
        places |= named(rom, stem)
    names = [f"{a} {k} {n}" for a, k, n in (l.split() for l in subprocess.run(["arm-none-eabi-nm", str(root / f"{stem}.elf")], capture_output=True, text=True, check=True).stdout.splitlines() if len(l.split()) == 3)
             if a[:2] in ("08", "02", "03") and not n.startswith(("$", ".L"))]
    data = {"stem": stem, "sha1": hashlib.sha1(rom).hexdigest(), "pictures": places, "sym": "\n".join(names), "map": (root / f"{stem}.map").read_text()}
    (out / f"{code}.json.gz").write_bytes(gzip.compress(json.dumps(data).encode(), 9, mtime=0))
    print(stem, len(places), "pictures", len(names), "names", (out / f"{code}.json.gz").stat().st_size)
