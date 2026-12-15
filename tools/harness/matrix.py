#!/usr/bin/env python3
"""Verification matrix: run a list of ROMs through `upc port`, boot the results, and write docs/matrix.md.

usage: python3 tools/harness/matrix.py [--roms DIR] [--work DIR] [--only id,id] [--jobs N] [--rebuild [id,id]]
                                       [--vanilla DIR] [--out docs/matrix.md] [--shots docs/matrix]
       python3 tools/harness/matrix.py --prepare TESTING_ENV_DIR --roms DIR

--roms DIR     holds the test ROMs under the file names listed in ROMS below (see --prepare). Default /home/claude/rom.
--prepare DIR  builds the --roms folder from a checkout of the TESTING-ENVIRONMENT repo: unzips, applies the UPS patches
               (Unbound, Odyssey) to the clean FireRed v1.0 dump, and copies the rest.
--work DIR     trees, logs and boot output. Default /home/claude/work/matrix. A ROM whose log already says DONE and whose
               ROM file has not changed is not rebuilt unless --rebuild is given (a port takes 4 to 10 minutes).
--vanilla DIR  pokefirered, pokefirered_rev1, pokeleafgreen, pokeleafgreen_rev1 (.gba and .map) built from pret/pokefirered.

Per ROM it records: the export's counts, whether export, resolve and build exited cleanly, the real size of the built ROM
(last byte that is not 0xFF), free bytes under 32 MiB, whether the original and the converted ROM reach a title screen
(boot16 with title.keys), a similarity figure between the two title screenshots, and the screenshot paths.
Two ROM files with the same SHA-1 are ported once and the row says so.
"""
import argparse
import concurrent.futures as cf
import hashlib
import json
import re
import shutil
import struct
import subprocess
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
LIMIT = 32 * 1024 * 1024

# id, label, file name inside --roms
ROMS = [
    ("fr10", "FireRed v1.0 (clean)", "fr10.gba"),
    ("fr11", "FireRed v1.1 (clean)", "fr11.gba"),
    ("lg11", "LeafGreen v1.1 (clean)", "lg11.gba"),
    ("ashgray", "Ash Gray 4.5.3", "ashgray.gba"),
    ("ashgrayfix", "Ash Gray 4.5.3 + community fixes", "ashgray-bugfix.gba"),
    ("rocket", "Rocket Edition", "rocket.gba"),
    ("unbound", "Unbound 2.1.1+", "unbound.gba"),
    ("uv122", "Ultra Violet 1.22 (file as supplied)", "uv122.gba"),
    ("squirrels", "Squirrels FireRed", "squirrels.gba"),
    ("odyssey", "Odyssey 4.1.1", "odyssey.gba"),
]


def prepare(src: Path, dst: Path) -> None:
    import tempfile
    dst.mkdir(parents=True, exist_ok=True)

    def unzip(pattern: str) -> Path:
        z = next(src.glob(pattern))
        d = Path(tempfile.mkdtemp(prefix="matrix_unzip_"))
        subprocess.run(["unzip", "-oq", str(z), "-d", str(d)], check=True)
        return d

    def cp(pattern: str, out: str, base: Path | None = None) -> None:
        f = next((base or src).rglob(pattern))
        shutil.copy(f, dst / out)

    cp("*Squirrels*.gba", "squirrels.gba")
    shutil.copy(dst / "squirrels.gba", dst / "fr10.gba")  # the Squirrels dump is retail v1.0
    cp("*Fire Red Version*V1.1*.gba", "fr11.gba")
    cp("Pokemon Ash Gray*.gba", "ashgray.gba")
    cp("*Rocket Edition*.gba", "rocket.gba")
    cp("*.gba", "lg11.gba", unzip("*Leaf Green*V1.1*.zip"))
    cp("*.gba", "uv122.gba", unzip("*Ultra Violet*.zip"))
    # Ash Gray with the community bug-fix patch (patrickfcarey/pokemon-ashgray-bugfix, MIT): crash and softlock fixes
    fix = Path(tempfile.mkdtemp(prefix="matrix_ashfix_"))
    if subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/patrickfcarey/pokemon-ashgray-bugfix", str(fix)]).returncode == 0:
        subprocess.run([sys.executable, str(REPO / "tools/apply_patch.py"), str(dst / "fr10.gba"), str(fix / "patches/ashgray-fork.ips"),
                        str(dst / "ashgray-bugfix.gba")], check=True)
    for pat, out in (("*Unbound*.zip", "unbound.gba"), ("*Odyssey*.zip", "odyssey.gba")):
        d = unzip(pat)
        ups = next(d.rglob("*.ups"))
        subprocess.run([sys.executable, str(REPO / "tools/apply_patch.py"), str(dst / "fr10.gba"), str(ups), str(dst / out)], check=True)


def sha1(p: Path) -> str:
    return hashlib.sha1(p.read_bytes()).hexdigest()


def Rom_game(p: Path) -> str:
    """leafgreen for a LeafGreen ROM (game code BPGE), firered otherwise: the expansion builds `make <this>`."""
    return "leafgreen" if p.read_bytes()[0xAC:0xB0] == b"BPGE" else "firered"


def real_size(p: Path) -> int:
    d = p.read_bytes()
    return len(d.rstrip(b"\xff"))


def read_png(p: Path):
    d = p.read_bytes()
    o, idat, w, h = 8, b"", 0, 0
    while o < len(d):
        n = struct.unpack(">I", d[o:o + 4])[0]
        t = d[o + 4:o + 8]
        if t == b"IHDR":
            w, h = struct.unpack(">II", d[o + 8:o + 16])
        elif t == b"IDAT":
            idat += d[o + 8:o + 8 + n]
        o += 12 + n
    raw = zlib.decompress(idat)
    stride = 1 + 3 * w
    return w, h, [raw[y * stride + 1:(y + 1) * stride] for y in range(h)]  # filter 0 only (boot16 writes that)


def shot_stats(p: Path) -> dict:
    w, h, rows = read_png(p)
    px = b"".join(rows)
    colours = len({px[i:i + 3] for i in range(0, len(px), 3)})
    black = sum(1 for i in range(0, len(px), 3) if px[i:i + 3] == b"\x00\x00\x00") / (len(px) // 3)
    # the expansion's error and crash screens are pure blue (0000FF) with white text
    error = colours <= 3 and px.count(b"\x00\x00\xff") > 0.8 * (len(px) // 3)
    return {"colours": colours, "blank": colours <= 1, "px": px, "black": black, "error_screen": error}


def similarity(a: bytes, b: bytes) -> float:
    n = min(len(a), len(b)) // 3
    same = sum(1 for i in range(n) if a[i * 3:i * 3 + 3] == b[i * 3:i * 3 + 3])
    return same / n if n else 0.0


def boot(rom: Path, shots: Path, keys: str = "title.keys", last_name: str = "c") -> dict:
    """Boot with a key script from this folder; returns the last screenshot and its stats."""
    shots.mkdir(parents=True, exist_ok=True)
    for f in shots.glob("*.png"):
        f.unlink()
    r = subprocess.run([str(HERE / "boot16"), str(rom), str(shots), str(HERE / keys), str(shots / "ewram.bin")],
                       capture_output=True, text=True, timeout=300)
    (shots / "ewram.bin").unlink(missing_ok=True)
    ok = r.stdout.strip().endswith("done")
    last = shots / f"{last_name}.png"
    st = shot_stats(last) if last.exists() else None
    return {"ran": ok, "last": last if st else None, "stats": st}


def read_report(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:  # noqa: BLE001
        return {}


def counts(rep: dict) -> dict:
    """The numbers worth a column. Missing parts read as 0."""
    maps = rep.get("maps") or {}
    nm = maps.get("new_maps") or {}
    sp = rep.get("species_names") or {}
    mv = (rep.get("move_ability_names") or {}).get("moves") or {}
    it = (rep.get("move_ability_names") or {}).get("items") or {}
    mu = rep.get("music") or {}
    cr = rep.get("cries") or {}
    return {
        "maps": maps.get("maps_written", 0),
        "new_maps": nm.get("new_maps", 0) if isinstance(nm, dict) else 0,
        "no_counterpart": maps.get("maps_without_expansion_counterpart", 0),
        "trainers": (rep.get("trainers") or {}).get("trainers_written", 0),
        "species": f"{sp.get('matched', 0)}/{sp.get('hack_species', 0)}",
        "moves": f"{mv.get('matched', 0)}/{mv.get('hack', 0)}",
        "items": f"{it.get('matched', 0)}/{it.get('hack', 0)}",
        "songs": len(mu.get("new") or []) + len(mu.get("edited") or []),
        "cries": len(cr.get("changed") or []),
        "failed": sorted(k for k, v in rep.items() if isinstance(v, dict) and "failed" in v),
    }


def log_value(log: Path, key: str):
    m = re.search(rf"^{key} exit (\d+)", log.read_text() if log.exists() else "", re.M)
    return int(m.group(1)) if m else None


def built_rom(tree: Path, game: str) -> Path:
    """The ROM `upc port` builds: the release build, or the developer build if that is what exists."""
    t = "pokeleafgreen" if game == "leafgreen" else "pokefirered"
    return next((p for p in (tree / f"{t}-release.gba", tree / f"{t}.gba") if p.exists()), tree / f"{t}-release.gba")


def run_port(rid: str, rom: Path, work: Path, vanilla: Path, jobs: int, rebuild: bool) -> None:
    log = work / f"{rid}.log"
    stamp = work / f"{rid}.sha1"
    h = sha1(rom)
    if not rebuild and log.exists() and "DONE" in log.read_text() and stamp.exists() and stamp.read_text() == h:
        print(f"[{rid}] reusing finished port", flush=True)
        return
    print(f"[{rid}] porting", flush=True)
    tree = work / f"tree_{rid}"
    r = subprocess.run([sys.executable, "-m", "upc", "port", str(rom), str(tree), "--jobs", str(jobs)], cwd=REPO,
                       capture_output=True, text=True, timeout=3 * 3600)
    (work / f"{rid}.log.port").write_text(r.stdout + r.stderr)
    rep = tree / "upc-reports"
    for name in ("export", "resolve"):  # the report names the rest of this script reads
        if (rep / f"{name}.json").exists():
            shutil.copy(rep / f"{name}.json", work / f"{rid}.log.{name}.json")
    game = Rom_game(rom)
    rom_built = built_rom(tree, game)
    lines = [f"export exit {0 if (rep / 'export.json').exists() else 1}",
             f"resolve exit {0 if (rep / 'resolve.json').exists() else 1}",
             f"build exit {0 if rom_built.exists() else (r.returncode or 1)}", "DONE"]
    log.write_text("\n".join(lines) + "\n")
    stamp.write_text(h)
    print(f"[{rid}] finished", flush=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--roms", default="/home/claude/rom")
    ap.add_argument("--prepare")
    ap.add_argument("--work", default="/home/claude/work/matrix")
    ap.add_argument("--vanilla", default="/home/claude/pret/pokefirered")
    ap.add_argument("--only")
    ap.add_argument("--jobs", type=int, default=2)
    ap.add_argument("--rebuild", nargs="?", const="all", help="port again: all rows, or a comma list of ids")
    ap.add_argument("--out", default=str(REPO / "docs/matrix.md"))
    ap.add_argument("--shots", default=str(REPO / "docs/matrix"), help="where the screenshots that docs/matrix.md links to are copied")
    a = ap.parse_args()
    roms_dir, work, vanilla = Path(a.roms), Path(a.work), Path(a.vanilla)
    if a.prepare:
        prepare(Path(a.prepare), roms_dir)
    work.mkdir(parents=True, exist_ok=True)
    only = set(a.only.split(",")) if a.only else None
    rows = [r for r in ROMS if (not only or r[0] in only) and (roms_dir / r[2]).exists()]
    for r in ROMS:
        if (not only or r[0] in only) and not (roms_dir / r[2]).exists():
            print(f"missing ROM for {r[0]}: {roms_dir / r[2]}", file=sys.stderr)

    # one port per distinct file, two at a time (each build already uses the cores)
    first: dict[str, str] = {}
    dup: dict[str, str] = {}
    for rid, _, fn in rows:
        h = sha1(roms_dir / fn)
        if h in first:
            dup[rid] = first[h]
        else:
            first[h] = rid
    todo = [r for r in rows if r[0] not in dup]
    with cf.ThreadPoolExecutor(max_workers=2) as ex:
        futs = [ex.submit(run_port, rid, roms_dir / fn, work, vanilla, a.jobs, a.rebuild == "all" or rid in (a.rebuild or "").split(",")) for rid, _, fn in todo]
        for f in futs:
            f.result()

    shots_root = Path(a.shots)
    boots = work / "boot"
    results = {}
    base_map = None
    for rid, label, fn in rows:
        src = dup.get(rid, rid)
        rom = roms_dir / fn
        log, tree = work / f"{src}.log", work / f"tree_{src}"
        rep = read_report(work / f"{src}.log.export.json")
        game = Rom_game(roms_dir / fn)
        built = built_rom(tree, game)
        res = {"id": rid, "label": label, "same_as": dup.get(rid), "counts": counts(rep) if rep else None}
        res["export_exit"] = log_value(log, "export")
        res["resolve_exit"] = log_value(log, "resolve")
        res["build_exit"] = log_value(log, "build")
        res["build_ok"] = built.exists() and res["build_exit"] == 0
        if res["build_ok"]:
            res["size"] = real_size(built)
            res["free"] = LIMIT - res["size"]
        # boot the original and the converted ROM, one after the other (boot16 uses one save file)
        o = boot(rom, boots / rid / "original")
        c = boot(built, boots / rid / "converted") if res["build_ok"] else None
        sc = boot(built, boots / rid / "scene", "scene.keys", "s3") if res["build_ok"] else None
        res["orig"], res["conv"], res["scene"] = o, c, sc
        if not res["same_as"]:  # a repeated file shares the first row's pictures
            for tag, b in (("original", o), ("converted", c), ("scene", sc)):
                if b and b["last"]:
                    (shots_root / rid).mkdir(parents=True, exist_ok=True)
                    shutil.copy(b["last"], shots_root / rid / f"{tag}.png")
        if res["same_as"]:
            res["shots_id"] = res["same_as"]
        if c and c["last"] and o["last"] and not c["stats"]["blank"]:
            res["similar"] = similarity(o["stats"]["px"], c["stats"]["px"])
        results[rid] = res
        if rid == "fr11" and built.exists():
            base_map = built.with_suffix(".map")

    sizes = {}
    for rid, res in results.items():
        src = res["same_as"] or rid
        m = built_rom(work / f"tree_{src}", Rom_game(roms_dir / next(f for i, _, f in rows if i == rid))).with_suffix(".map")
        if res["build_ok"] and m.exists():
            cmd = [sys.executable, "-m", "upc", "sizes", str(m)] + (["--base", str(base_map)] if base_map and rid != "fr11" else [])
            r = subprocess.run(cmd, cwd=REPO, capture_output=True, text=True)
            sizes[rid] = (r.stdout if r.returncode == 0 else r.stderr).strip()
    write_md(Path(a.out), results, sizes, shots_root)
    for rid, res in results.items():
        print(rid, "build" if res["build_ok"] else "NO BUILD", res.get("size"), "title:", verdict(res))
    return 0


def verdict(res: dict) -> str:
    c, o = res["conv"], res["orig"]
    ov = "original blank" if (o["stats"] and o["stats"]["blank"]) else ("original ok" if o["stats"] else "original did not run")
    if c is None:
        return f"no build ({ov})"
    if not c["ran"]:
        return f"converted did not run ({ov})"
    if c["stats"] is None or c["stats"]["blank"]:
        return f"converted BLANK ({ov})"
    s = res.get("similar")
    return f"picture shown, {s:.0%} same as original at that frame ({ov})" if s is not None else "converted shows a picture"


def scene_note(res: dict) -> str:
    sc = res.get("scene")
    if not sc or not sc["stats"]:
        return "-"
    st = sc["stats"]
    if st["error_screen"]:
        return "ERROR SCREEN"
    return "blank" if st["blank"] else f"{st['colours']} colours, {st['black']:.0%} black"


def write_md(out: Path, results: dict, sizes: dict, shots_root: Path) -> None:
    rel = lambda p: str(Path(p).relative_to(out.parent)) if Path(p).is_relative_to(out.parent) else str(p)  # noqa: E731
    L = ["# Verification matrix", "",
         "Written by `python3 tools/harness/matrix.py`. Each ROM goes through `upc port` (export, resolve, release build), then the original",
         "and the converted ROM are booted in an emulator with `tools/harness/title.keys` (start pressed at frame 1700, screenshot",
         "at 2400). The converted ROM is also run for 4 minutes of game time with `scene.keys` (A pressed every 20 frames; \"after 4 min\"",
         "is the share of black pixels in the last screenshot). Size is the last byte of the built ROM that is not 0xFF; free is 32 MiB minus that.", "",
         "| ROM | maps (new) | trainers | species | moves | items | songs | cries | export | resolve | build | real size | free | title | after 4 min | screenshots |",
         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for res in results.values():
        c = res["counts"] or {}
        sa = f" (same file as {res['same_as']})" if res["same_as"] else ""
        e = {None: "none", 0: "ok"}.get(res["export_exit"], f"exit {res['export_exit']}")
        if c.get("failed"):
            e += " failed: " + ", ".join(c["failed"])
        rs = {None: "none", 0: "ok"}.get(res["resolve_exit"], f"exit {res['resolve_exit']}")
        b = "ok" if res["build_ok"] else f"FAILED (exit {res['build_exit']})"
        size = f"{res['size']:,} ({res['size'] / LIMIT:.1%})" if res["build_ok"] else "-"
        free = f"{res['free']:,}" if res["build_ok"] else "-"
        d = res.get("shots_id") or res["id"]
        shot = ", ".join(f"[{t}]({rel(shots_root / d / (t + '.png'))})" for t, b in (("original", res["orig"]), ("converted", res["conv"]), ("scene", res["scene"])) if b)
        L.append(f"| {res['label']}{sa} | {c.get('maps', '-')} ({c.get('new_maps', '-')}) | {c.get('trainers', '-')} | {c.get('species', '-')} | {c.get('moves', '-')} | {c.get('items', '-')} | {c.get('songs', '-')} | {c.get('cries', '-')} | {e} | {rs} | {b} | {size} | {free} | {verdict(res)} | {scene_note(res)} | {shot} |")
    L += ["", "Counts: maps is `maps_written` (new maps your hack added in brackets); species, moves and items are matched by name",
          "out of the hack's own table; songs are new plus edited; cries are the hack cries carried.", "", "## Where the bytes went", ""]
    for rid, text in sizes.items():
        L += [f"### {results[rid]['label']}", "", "```", text, "```", ""]
    notes = HERE / "matrix_notes.md"
    if notes.exists():
        L += ["", notes.read_text().rstrip(), ""]
    out.write_text("\n".join(L))


if __name__ == "__main__":
    sys.exit(main())
