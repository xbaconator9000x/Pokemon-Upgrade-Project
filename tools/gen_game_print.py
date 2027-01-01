#!/usr/bin/env python3
"""The print (upc/engine_print.py) of a game that has an engine of its own, for upc/graft_emerald.py: python3 tools/gen_game_print.py GAME.gba CLEAN OUT

CLEAN is a built checkout of pret/pokeemerald. The names of everything come from there, where the two line up without doubt, and from
upc/data/graft/games/NAME.json, which a person wrote. Says which of the names the rules need are in neither."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from upc import graft, graft_emerald  # noqa: E402
from upc.engine_print import Print  # noqa: E402
from upc.graft_names import DATA_CALLS, ROM, Names, symbols  # noqa: E402

game, tree, out = Path(sys.argv[1]), Path(sys.argv[2]).resolve(), Path(sys.argv[3])
rom, own = game.read_bytes(), graft_emerald.profile(game.read_bytes())
clean = symbols(tree / "pokeemerald.elf")
names = Names((tree / "pokeemerald.gba").read_bytes(), rom, clean)
said = {n: int(x, 16) for n, x in own["names"].items()}
where = {}
for n, (a, size, t) in clean.items():
    code = t == "FUNC"
    c = names.line.points.get(a | 1 if code else a)
    (v, k), *rest = c.most_common(2) if c else [(0, 0)]
    if k >= 2 and k >= 3 * (rest[0][1] if rest else 0) and (v & 1 if code else True) and (v >> 24 in (8, 9)) == (a >> 24 in (8, 9)):
        where[n] = v & ~1 if code else v
    elif code and names.line.score.get(a - ROM, 0) > 0.95 and size >= 12:
        where[n] = names.line.to[a - ROM] + ROM
for n in [n for n, a in where.items() if a in said.values()]:
    del where[n]
where |= said
taken = {}
for n, a in list(where.items()):                       # two names for one place: one of them is wrong, unless a person said it
    if a in taken and n not in said:
        del where[n]
    else:
        taken[a] = n
starts = sorted({a - ROM for n, a in where.items() if a >> 24 in (8, 9) and (n in said or clean[n][2] == "FUNC") and a < ROM + names.end} | {o for o, k in names.starts.items() if k >= 1 and o < names.end})
size = {a: min(b - a, 0x2000) for a, b in zip(starts, starts[1:])}
table = {}
for n, a in where.items():
    t = clean[n][2] if n in clean else "FUNC"
    table[n] = (a, size.get(a - ROM, 4) if t == "FUNC" else clean[n][1], t)
for i, o in enumerate(starts):
    if ROM + o not in taken and size.get(o, 0) >= 8 and not o & 1:
        table[f"~{i}"] = (ROM + o, size[o], "FUNC")

work = Path(tempfile.mkdtemp())
headers = work / "tree"
subprocess.run(["git", "clone", "-q", str(tree), str(headers)], check=True)
(headers / "tools/preproc/preproc").symlink_to(tree / "tools/preproc/preproc")
theirs = set(subprocess.run(["git", "ls-files"], cwd=tree, capture_output=True, text=True, check=True).stdout.split("\n"))
for x in [x for d in ("include", "src") for x in (tree / d).rglob("*.h")]:       # those that a build writes
    if str(x.relative_to(tree)) not in theirs:
        (headers / x.relative_to(tree)).parent.mkdir(parents=True, exist_ok=True)
        (headers / x.relative_to(tree)).write_bytes(x.read_bytes())
made = {}
for f, changes in own["headers"].items():
    t = (headers / f).read_text()
    for a, b in changes:
        t, n = re.subn(a, b, t)
        assert n, (f, a)
    (headers / f).write_text(t)
    made[f] = t
read, run = set(), graft._run


def listening(cmd, cwd, what, **k):
    if cmd[0].endswith("-cpp"):
        read.update(run([cmd[0], "-M", *cmd[1:]], cwd, what, **k).decode().replace("\\\n", " ").split())
    return run(cmd, cwd, what, **k)


more = {"version": "1.0.0", "game": own["key"], "title": own["title"], "repo": own["base"], "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True, check=True).stdout.strip(), "files": [], "made": made}
p = Print.take(rom, table, DATA_CALLS, more)
graft._run = listening
done, told = graft.graft(rom, work=work / "w", known=(headers, p))
inside = {str(x.resolve().relative_to(headers)) for x in (headers / r for r in read) if x.is_file() and x.resolve().is_relative_to(headers)}
made |= {f: (headers / f).read_text() for f in inside if f not in theirs}
more["files"] = sorted((inside | {"include/pokemon.h", "charmap.txt", "include/constants/species.h", "include/constants/abilities.h", "include/constants/items.h"}) - set(made))
asked = set(said) | set(DATA_CALLS) | {n for n in told["asked"] if n in table}
p = Print.take(rom, {(n if n in asked else f"~{i}"): x for i, (n, x) in enumerate(table.items()) if n in asked or x[2] == "FUNC"}, DATA_CALLS, more)
out.write_bytes(p.dump())
print(out.name, out.stat().st_size, "bytes;", len(table), "places,", len(asked), "named,", len(more["files"]), "headers; off:", told["off"], "missing:", told["missing"])
if len(sys.argv) > 4:
    Path(sys.argv[4]).write_bytes(done)
