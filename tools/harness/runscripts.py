"""Run a built port's scripts inside the game and report any that crash, freeze or never finish.

    python3 tools/harness/runscripts.py TREE_OR_ELF ROM.gba KEYS natives|scripts OUT.tsv [--like REGEX] [--every N] [--frames N] [--scripts-from DIR]

`natives` calls every C routine the exporter's scripts call (UpcNative_*, Upc*), one at a time, with three Pokemon in the
party. `battles` fights a wild battle with every
move and species the hack added (*_UPC_*). `scripts` goes to each of the hack's maps and runs the maps' own event scripts, pressing A and B through them. See runscripts.c for how."""
import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
MGBA = Path(os.environ.get("MGBA", "/tmp/mgbah"))
MARK = int(os.environ.get("SCRATCH", "0203FE30"), 16)


def le(v, n):
    return (int(v) & (1 << 8 * n) - 1).to_bytes(n, "little").hex()


def build() -> Path:
    exe = HERE / "runscripts"
    if not exe.exists() or exe.stat().st_mtime < (HERE / "runscripts.c").stat().st_mtime:
        exe.unlink(missing_ok=True)          # one that is running keeps its own copy
        subprocess.run(["gcc", "-O2", "-D_GNU_SOURCE", "-DENABLE_VFS", "-DENABLE_VFS_FD", "-DHAVE_LOCALE", "-DUSE_PNG", "-DUSE_ZLIB", "-DM_CORE_GBA", "-DHAVE_STRDUP", "-DHAVE_STRNDUP", "-DHAVE_STRLCPY", "-DENABLE_DEBUGGERS", "-DENABLE_DIRECTORIES",
                        "-o", exe, HERE / "runscripts.c", f"-I{MGBA}/include", f"-I{MGBA}/bld/include", *([MGBA / "bld/libmgba.a"] if (MGBA / "bld").is_dir() else [f"-I{MGBA}/build/include", f"-L{MGBA}/build", f"-Wl,-rpath,{MGBA}/build", "-lmgba"]), "-lz", "-lpng", "-lm", "-lpthread", "-lfreetype"], check=True)
    return exe


def symbols(elf) -> dict[str, tuple[int, str]]:
    out = {}
    for l in subprocess.run(["arm-none-eabi-nm", str(elf)], capture_output=True, text=True, check=True).stdout.splitlines():
        p = l.split()
        if len(p) == 3:
            out[re.sub(r"\.(lto_priv|constprop|isra|part)\.\d+", "", p[2])] = (int(p[0], 16), p[1])
    return out


def added(tree, kind) -> dict[str, int]:
    """The constants the exporter added, with their values."""
    names = re.findall(rf"^\s*({kind}_UPC_\w+)\s*[,=]", (tree / f"include/constants/{'moves' if kind == 'MOVE' else 'species'}.h").read_text(), re.M)
    if not names:
        return {}
    with tempfile.TemporaryDirectory() as t:
        c = Path(t) / "a.c"
        c.write_text('#include <stdio.h>\n#include "constants/moves.h"\n#include "constants/species.h"\nint main(void){' + "".join(f'printf("{n} %d\\n", (int){n});' for n in names) + "}")
        subprocess.run(["gcc", "-w", "-DFIRERED", "-I", tree / "include", "-o", Path(t) / "a", c], check=True)
        return {l.split()[0]: int(l.split()[1]) for l in subprocess.run([Path(t) / "a"], capture_output=True, text=True).stdout.splitlines()}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("tree", type=Path)
    a.add_argument("elf")
    a.add_argument("rom")
    a.add_argument("keys")
    a.add_argument("what", choices=["natives", "scripts", "battles"])
    a.add_argument("out", type=Path)
    a.add_argument("--like", default="")
    a.add_argument("--every", type=int, default=1)
    a.add_argument("--all", action="store_true", help="every map, for Ruby and Sapphire (their whole land is written)")
    a.add_argument("--frames", type=int, default=1200)
    o = a.parse_args()
    sym = symbols(o.elf)
    mark = "11" + "5a" + le(MARK, 4)
    mon = lambda s: "23" + le(sym["ScrCmd_createmon"][0] | 1, 4) + "00" + le(6, 1) + le(s, 2) + le(50, 2) + le(0, 4)
    names = "".join("11ff" + le(sym[v][0], 4) for v in ("gStringVar1", "gStringVar2", "gStringVar3") if v in sym)      # empty, not unterminated
    tests = [("SETUP", names + mon(25) + mon(6) + mon(143) + mark + "02", 200)]
    if o.what == "natives":
        text = "".join(p.read_text(errors="replace") for p in [*o.tree.glob("data/maps/*/scripts.inc"), *o.tree.glob("data/scripts/*.inc"), *o.tree.glob("data/*.inc")])
        names = sorted(set(re.findall(r"\b(?:callnative|special|def_special|specialvar \w+,)\s+(Upc\w+)", text)))
        for n in names:
            if n in sym and re.search(o.like, n):
                tests.append((n, "69" + "23" + le(sym[n][0] | 1, 4) + mark + "6b02", o.frames))
    elif o.what == "battles":
        def fight(foe, moves=()):
            flags = (15 << 17) if moves else 0
            return ("69" + "23" + le(sym["ScrCmd_createmon"][0] | 1, 4) + "0000" + le(143, 2) + le(50, 2) + le(flags, 4) + "".join(le(m, 2) for m in moves)
                    + "23" + le(sym["ScrCmd_createmon"][0] | 1, 4) + "0100" + le(foe, 2) + le(50, 2) + le(0, 4) + "b7" + mark + "6b02")
        mv = added(o.tree, "MOVE")
        for n, v in mv.items():
            tests.append((n, fight(242, (v,) * 4), "1700 A"))
        for n, v in added(o.tree, "SPECIES").items():
            tests.append((n, fight(v), "1500 A"))
    else:
        # the game's own maps: FireRed's, and any the expansion does not have
        cache = sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/data/maps"))
        stock = {d.name for d in cache[-1].iterdir()} if cache else set()
        names = [m for p in sorted(o.tree.glob("data/maps/*/scripts.inc")) if (not p.parent.name.endswith("_Frlg") if o.all else p.parent.name.endswith("_Frlg") or p.parent.name not in stock) for m in re.findall(r"^(\w+_EventScript_\w+)::?", p.read_text(errors="replace"), re.M)]
        names = [n for n in dict.fromkeys(names) if n in sym and not re.search(r"_S\d+$|MapScript_", n) and re.search(o.like, n)][::o.every]
        import json
        maps, at = {}, None
        groups = json.loads((o.tree / "data/maps/map_groups.json").read_text())
        for g, k in enumerate(groups["group_order"]):
            maps.update({m: (g, i) for i, m in enumerate(groups[k])})
        where = {m: p.parent.name for p in o.tree.glob("data/maps/*/scripts.inc") for m in re.findall(r"^(\w+_EventScript_\w+)::?", p.read_text(errors="replace"), re.M)}
        spots: dict[str, dict] = {}           # map -> script -> (x, y, local id): beside the person, or on the sign or the trigger
        for n in sorted(names, key=lambda n: where[n]):
            m = where[n]
            if m not in maps:
                continue
            j = json.loads((o.tree / "data/maps" / m / "map.json").read_text())
            if m not in spots:
                spots[m] = sp = {}
                for kind, dy in (("object_events", 1), ("coord_events", 0), ("bg_events", 1)):
                    for k, e in enumerate(j.get(kind) or []):
                        sp.setdefault(e.get("script"), (e["x"], e["y"] + dy, k + 1 if dy and kind == "object_events" else 0))
            w = (j.get("warp_events") or [None])[0]
            spot = spots[m].get(n) or ((w["x"], w["y"], 0) if w else (5, 5, 0))
            if (m, spot[:2]) != at:
                at = (m, spot[:2])
                tests.append((f"WARP:{m}@{spot[0]},{spot[1]}", "39" + bytes(maps[m]).hex() + "ff" + le(spot[0], 2) + le(spot[1], 2) + "2702", 0))
            tests.append((n, "69" + ("16" + le(0x800F, 2) + le(spot[2], 2) if spot[2] else "") + "04" + le(sym[n][0], 4) + mark + "6b02", o.frames))
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        (t / "syms").write_text("".join(f"{k} {sym[k][0]:x}\n" for k in ("sGlobalScriptContext", "sGlobalScriptContextStatus", "sLockFieldControls", "gMain", "CB2_Overworld")))
        (t / "tests").write_text("".join(f"{n} {h} {f}\n" for n, h, f in tests))
        shots = o.out.with_suffix(".shots")
        shots.mkdir(parents=True, exist_ok=True)
        with o.out.open("w") as f:
            subprocess.run([str(build()), o.rom, o.keys, str(t / "syms"), str(t / "tests"), str(shots)], stdout=f)
    rows = [l.split("\t") for l in o.out.read_text().splitlines()]
    # back at the title or the main menu: the script restarted the game, which only an ending should do
    front = {f"cb2={sym[k][0] | 1:08x}" for k in ("CB2_MainMenu", "MainCB2_Intro", "CB2_InitCopyrightScreenAfterBootup") if k in sym}
    front |= {f"cb2={v[0] | 1:08x}" for k, v in sym.items() if "TitleScreen" in k and k.startswith(("CB2", "MainCB2"))}
    for r in rows:
        if r[0] in ("SCREEN", "MAPSCREEN") and front & set(r):
            r[0] = "RESTART"
    o.out.write_text("".join("\t".join(r) + "\n" for r in rows))
    from collections import Counter
    print(len(rows), Counter(r[0] for r in rows))


if __name__ == "__main__":
    sys.exit(main())
