#!/usr/bin/env python3
"""Write app/web/base/rules/VERSION.json.gz: what the app needs to put the play rules into a game made with that version of pokeemerald-expansion, without
building it (upc/engine_print.py): python3 tools/gen_engine_print.py VERSION TREE [pokeemerald.gba pokeemerald.elf] OUT

TREE is a built checkout of that version with its settings as they came. In the file: the print of the build, the list of the engine's headers the rules
are compiled against (the app fetches them from the engine's own repository), and the few headers that a build makes.

`modern CLEAN.elf MODERN.elf OUT` does it for one of pret's builds with today's compiler, next to the original's."""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from upc import graft  # noqa: E402
from upc.engine_print import Print  # noqa: E402
from upc.graft_names import DATA_CALLS, Names, symbols  # noqa: E402

# what the shapes ask for
ALWAYS = {"include/pokemon.h", "include/item.h", "include/sprite.h", "include/main.h", "include/global.h", "charmap.txt", "include/constants/species.h", "include/constants/abilities.h", "include/constants/items.h",
          "include/constants/moves.h", *graft.CONFIG.values()}
if sys.argv[1] == "modern":                            # one of pret's, by both compilers, linked with -q: CLEAN.elf MODERN.elf OUT
    from upc.source_game import Clean
    a, c, out = map(Path, sys.argv[2:])
    out.write_bytes(Clean.read(c, c.with_suffix(".gba")).print_of(Clean.read(a, a.with_suffix(".gba"))))
    print(out.name, out.stat().st_size, "bytes")
    sys.exit()
if sys.argv[1] == "headers":                           # REPO (a clone with the tags) FOLDER (with the prints): which headers each release has that a print was made for the last of
    import json
    repo, folder = Path(sys.argv[2]), Path(sys.argv[3])
    git = lambda *a: subprocess.run(["git", *a], cwd=repo, capture_output=True, text=True, check=True).stdout  # noqa: E731
    found = {}
    with tempfile.TemporaryDirectory() as d:
        tree = Path(d) / "tree"
        git("worktree", "add", "-q", "-f", "--detach", str(tree), "HEAD")
        for tag in sorted(git("tag", "-l", "expansion/1.*").split(), key=lambda t: [int(x) for x in t.split("/")[1].split(".")]):
            v = tuple(map(int, tag.split("/")[1].split(".")))
            f = folder / ("%d.%d.gz" % v[:2])
            if not f.is_file():
                continue
            more = Print.load(f.read_bytes()).more
            subprocess.run(["git", "checkout", "-q", "-f", "--detach", tag], cwd=tree, check=True)
            subprocess.run(["git", "clean", "-fdxq"], cwd=tree, check=True)
            for n, t in more["made"].items():
                (tree / n).write_text(t)
            read = set()

            def only_reading(cmd, cwd, what, **k):
                if cmd[0].endswith("-cpp"):
                    p = subprocess.run([cmd[0], "-M", *cmd[1:]], cwd=cwd, capture_output=True, text=True)
                    if p.returncode:
                        raise SystemExit(f"{tag}: {p.stderr[-800:]}")
                    read.update(p.stdout.replace("\\\n", " ").split())
                return b""
            graft._run = only_reading
            graft.compile_rules(tree, Path(d) / "w", '#include "constants/items.h"\n#include "constants/item.h"\n', "", [1], v)
            inside = {str(x.resolve().relative_to(tree.resolve())) for x in (tree / r for r in read) if x.is_file() and x.resolve().is_relative_to(tree.resolve())}
            always = {x for x in more["files"] if not x.startswith("include/") or x in ALWAYS}
            now = ({x for x in inside | always if (tree / x).is_file()}) - set(more["made"])
            commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True, check=True).stdout.strip()
            found["%d.%d.%d" % v] = [commit, sorted(set(more["files"]) - now), sorted(now - set(more["files"]))]
            print(tag, len(now), "headers,", len(found["%d.%d.%d" % v][1]), "fewer,", len(found["%d.%d.%d" % v][2]), "more")
        git("worktree", "remove", "--force", str(tree))
    (folder / "headers.json").write_text(json.dumps(found, separators=(",", ":")) + "\n")
    sys.exit()
v, tree, *built, out = sys.argv[1:]
tree = Path(tree).resolve()
rom, elf = (Path(x) for x in built) if built else (tree / "pokeemerald.gba", tree / "pokeemerald.elf")
number = tuple(map(int, v.split(".")))
table, data = symbols(elf), rom.read_bytes()

# the clean game gets the rules itself: that asks for every name and reads every header there is to ask for
asked, read = set(DATA_CALLS), set()


class Table(dict):
    def __getitem__(self, n):
        asked.add(n)
        return super().__getitem__(n)

    def get(self, n, d=None):
        asked.add(n)
        return super().get(n, d)


class Listening(Names):
    def at(self, name):
        asked.add(name)
        return super().at(name)


run = graft._run


def listening(cmd, cwd, what, **k):
    if cmd[0].endswith("-cpp"):
        for line in run([cmd[0], "-M", *cmd[1:]], cwd, what, **k).decode().replace("\\\n", " ").split():
            read.add(line)
        read.update(re.findall(r'#include "([^"]+)"', ""))
    return run(cmd, cwd, what, **k)


graft._run, graft.Names, graft.symbols = listening, Listening, lambda _: Table(table)
if (tree / "pokeemerald.gba").resolve() != rom.resolve() and not (tree / "pokeemerald.gba").exists():
    (tree / "pokeemerald.gba").symlink_to(rom.resolve())
graft.built = lambda v_, r, head, *a: (tree, graft.configure(tree, r, head))
with tempfile.TemporaryDirectory() as t:
    work = Path(t) / "w"
    game = bytearray(data)
    graft.graft(bytes(game), work=work, say=lambda s: None)
    inside = {str(Path(f).resolve().relative_to(tree)) for f in ((tree / x if not x.startswith("/") else Path(x)) for x in read) if f.is_file() and f.resolve().is_relative_to(tree)}
inside |= ALWAYS
inside = {f for f in inside if (tree / f).is_file()}
theirs = set(subprocess.run(["git", "ls-files"], cwd=tree, capture_output=True, text=True, check=True).stdout.split("\n"))
made = {f: (tree / f).read_text() for f in sorted(inside - theirs)}

asked |= {n for t in (graft.HOOKS, graft.BEFORE) for n in t} | {graft.then(n, number) for n in graft.HOOKS} | set(graft.COMMAND_NAMES.values()) | set(graft.SPECIALS) | set(graft.INSTEAD.values())
slim = {}
for i, (n, (a, s, t)) in enumerate(table.items()):
    if n in asked:
        slim[n] = (a, s, t)
    elif t == "FUNC" and s >= 4 and a >> 24 in (8, 9) or t == "OBJECT" and (a >> 24 == 2 or s <= 0x4000 and a >> 24 in (8, 9)):
        slim[f"~{i}"] = (a, s, t)
commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tree, capture_output=True, text=True, check=True).stdout.strip()
p = Print.take(data, slim, DATA_CALLS, {"version": v, "commit": commit, "files": sorted(inside & theirs), "made": made})
for a in [a for n, (a, s, t) in slim.items() if n.startswith("~") and t == "OBJECT" and a >> 24 != 2 and a not in p.tables]:
    del slim[next(n for n, x in slim.items() if x[0] == a and n.startswith("~"))]
Path(out).parent.mkdir(parents=True, exist_ok=True)
Path(out).write_bytes(p.dump())
print(v, len(p.dump()), "bytes;", len(asked), "names asked for;", len(inside & theirs), "headers,", len(made), "made:", sum(map(len, made.values())), "characters")
