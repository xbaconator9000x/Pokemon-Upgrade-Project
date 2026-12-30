"""gen_layouts.py CHECKOUT OUT.json.gz [--from-firered DIR]: where things of FireRed 1.1 and LeafGreen 1.0 and 1.1 go to have FireRed 1.0's layout.

CHECKOUT is a pret/pokefirered with all four games built (agbcc, matching). Numbers only: runs of the ROM and where they go, where the ROM
keeps addresses, and where things begin (upc/layout.py says how they are used). With --from-firered the tables for the other way are
written too, into DIR: tests make a LeafGreen hack out of a FireRed one with them."""
import gzip
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from upc import layout                                                    # noqa: E402

GAMES = {"BPRE0": ("firered", "pokefirered"), "BPRE1": ("firered_rev1", "pokefirered_rev1"), "BPGE0": ("leafgreen", "pokeleafgreen"), "BPGE1": ("leafgreen_rev1", "pokeleafgreen_rev1")}
ROM, END = 0x08000000, 0x02000000
root = Path(sys.argv[1]).resolve()


def symbols(elf: Path) -> list[tuple[int, str]]:
    out = []
    for l in subprocess.run(["arm-none-eabi-nm", "-n", str(elf)], capture_output=True, text=True, check=True).stdout.splitlines():
        a, t, n = l.split(None, 2)
        if a.startswith("08") and not n.startswith(("$", ".")) and n != "gcc2_compiled.":
            out.append((int(a, 16) - ROM, re.sub(r"\.\d+$|_?(?:FireRed|LeafGreen|Fr|Lg)(?=_|$)", "", n)))
    return out


def relocations(version: str, stem: str) -> tuple[list[int], list[int]]:
    """Offsets of all the addresses and of all the calls, from a link that keeps the records."""
    out = root / f"{stem}.reloc.elf"
    objs = subprocess.run(f"make -n -W ld_script.ld {version} NODEP=1 -p 2>/dev/null | grep -m1 '^OBJS_REL :\\?= '", shell=True, cwd=root, capture_output=True, text=True).stdout
    script = re.search(r"-T \.\./\.\./(\S+)", subprocess.run(["make", "-n", "-B", version], cwd=root, capture_output=True, text=True).stdout)
    lib = "-L ../../tools/agbcc/lib -lgcc -lc"
    files = subprocess.run("find . -name '*.o'", shell=True, cwd=root / "build" / version, capture_output=True, text=True).stdout.split()
    r = subprocess.run(f"arm-none-eabi-ld -q -T ../../{script[1] if script else 'ld_script.ld'} -o {out} {' '.join(f[2:] for f in files)} {lib}", shell=True, cwd=root / "build" / version, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-800:])
    rom = root / f"{stem}.linked.gba"
    subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "--gap-fill", "0xFF", "--pad-to", "0x9000000", str(out), str(rom)], check=True)
    a, b = rom.read_bytes(), (root / f"{stem}.gba").read_bytes()
    if a[0xC0:] != b[0xC0:]:
        raise SystemExit(f"{stem}: the link with records is not the game")
    words, calls = [], []
    for l in subprocess.run(["arm-none-eabi-readelf", "-rW", str(out)], capture_output=True, text=True, check=True).stdout.splitlines():
        p = l.split()
        if len(p) > 3 and p[2].startswith("R_ARM") and p[0].startswith("08"):
            o = int(p[0], 16) - ROM
            if p[2] == "R_ARM_ABS32":
                words.append(o)
            elif p[2] in ("R_ARM_THM_CALL", "R_ARM_THM_PC22"):
                calls.append(o)
            elif p[2] not in ("R_ARM_V4BX", "R_ARM_NONE"):
                print("  other record", p[2], hex(o))
    out.unlink(); rom.unlink()
    return sorted(words), sorted(calls)


def pairs(a: list, b: list) -> list[tuple[int, int]]:
    """Index pairs of the symbols both games have, in order."""
    fa, fb = Path("/tmp/upc_a"), Path("/tmp/upc_b")
    fa.write_text("\n".join(n for _, n in a) + "\n"); fb.write_text("\n".join(n for _, n in b) + "\n")
    d = subprocess.run(["diff", "--minimal", str(fa), str(fb)], capture_output=True, text=True).stdout
    out, i, j = [], 0, 0
    for m in re.finditer(r"^(\d+)(?:,(\d+))?([acd])(\d+)(?:,(\d+))?$", d, re.M):
        a1, a2, b1, b2 = int(m[1]), int(m[2] or m[1]), int(m[4]), int(m[5] or m[4])
        stop, ni, nj = (a1, a1, b2) if m[3] == "a" else (a1 - 1, a2, b1) if m[3] == "d" else (a1 - 1, a2, b2)
        while i < stop:
            out.append((i, j)); i += 1; j += 1
        i, j = ni, nj
    while i < len(a):
        out.append((i, j)); i += 1; j += 1
    return out


def table(src: str, dst: str, sym: dict, rel: dict, rom: dict) -> dict:
    s, t = sym[src], sym[dst]
    used = lambda g: max(o for o in range(0xD00000 - 4, 0, -4) if rom[g][o:o + 4] != b"\xff" * 4) + 4
    tops = {g: (used(g), len(rom[g].rstrip(b"\xff")) + 3 & ~3) for g in (src, dst)}
    edges = lambda g, y: sorted({o for o, _ in y} | set(tops[g]))
    se, te = edges(src, s), edges(dst, t)
    nxt = lambda e, o: next((e[i] for i in [__import__("bisect").bisect_right(e, o)] if i < len(e)), None)
    at = {}
    for i, j in pairs(s, t):
        at.setdefault(s[i][0], t[j][0])
    at[0] = 0
    runs, apart = [], []
    limit = tops[src][0]                                                 # a hack may use the ROM from here on: nothing is moved past it
    for o in sorted(set(se) | {0}):
        e = nxt(se, o)
        if e is None or limit <= o < 0xD00000 or o >= tops[src][1]:
            continue
        to = at.get(o)
        room = nxt(te, to) - to if to is not None and nxt(te, to) else 0
        n = e - o
        if to is not None and to < 0xD00000 and to + n > limit:
            to = None
        if to is None or n > room:
            if to is not None and rom[src][o + room:e].strip(b"\0") == b"" and room:         # only its filler is longer
                n = room
            else:
                apart.append((o, n)); continue
        if runs and runs[-1][0] + runs[-1][2] == o and runs[-1][1] + runs[-1][2] == to:
            runs[-1][2] += n
        else:
            runs.append([o, to, n])
    joined = []
    for o, n in apart:
        if joined and joined[-1][0] + joined[-1][1] == o:
            joined[-1][1] += n
        else:
            joined.append([o, n])
    m = layout.Moves(runs, joined, 0x01000000)
    words, calls = rel[src]
    keep_w = [o for o in words if ROM <= (v := struct.unpack_from("<I", rom[src], o)[0]) < ROM + 0x1000000 and m(v & 0xFFFFFF) != v & 0xFFFFFF]
    keep_c = [o for o in calls if (d := layout.call_target(rom[src], o)) is not None and m(o) - o != m(d) - d]
    return {"runs": runs, "apart": joined, "end": limit, "words": layout.steps(keep_w), "calls": layout.steps(keep_c), "starts": layout.steps(sorted({o for o, _ in s}))}


if __name__ == "__main__":
    sym, rel, rom = {}, {}, {}
    for g, (v, stem) in GAMES.items():
        sym[g], rel[g], rom[g] = symbols(root / f"{stem}.elf"), relocations(v, stem), (root / f"{stem}.gba").read_bytes()
        print(g, len(sym[g]), "names", len(rel[g][0]), "addresses", len(rel[g][1]), "calls")
    jobs = [(g, "BPRE0", None) for g in GAMES if g != "BPRE0"]
    out = {}
    for src, dst, _ in jobs:
        out[src] = table(src, dst, sym, rel, rom)
        print(src, len(out[src]["runs"]), "runs", len(out[src]["apart"]), "apart", sum(n for _, n in out[src]["apart"]))
    Path(sys.argv[2]).write_bytes(gzip.compress(json.dumps(out, separators=(",", ":")).encode(), 9, mtime=0))
    if "--from-firered" in sys.argv:
        d = Path(sys.argv[sys.argv.index("--from-firered") + 1]); d.mkdir(parents=True, exist_ok=True)
        for dst in out:
            (d / f"{dst}.json").write_text(json.dumps(table("BPRE0", dst, sym, rel, rom)))
    print(Path(sys.argv[2]).stat().st_size, "bytes")
