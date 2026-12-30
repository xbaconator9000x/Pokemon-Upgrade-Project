"""What `make firered RELEASE=1` (or `make emerald RELEASE=1`, for an Emerald hack's tree) does, as a list of small jobs, for places where there is no make (the app).

`steps(tree)` is a generator of rounds. The jobs of a round do not depend on each other, so a round can be spread over as many workers as there are; the next one is
only worked out when it is done, because the later rounds read files the earlier ones make. A job is a dict:

  kind     tool (argv: the program and its arguments), cat (inputs in a row), python (argv: a script of the tree), cc (C to object), asm (assembler to object),
           link (the objects to the ROM), names (the pictures a source still asks for once the preprocessor has been over it)
  inputs   the files it reads          outputs  the files it writes          reads: "tree" when it looks at more of the tree than its inputs
  headers  true when it also needs everything in include/ (two headers can have one name, and the list of inputs then has the wrong one)

The rules are the engine's: the ones for pictures, sounds and songs are read from its .mk files, the others are the Makefile's, without link time optimisation (that
needs the whole game in memory at once). `python3 -m upc build TREE` runs the same jobs on a computer; the ROM is the one make gives with USE_LTO_ON_RELEASE=0."""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ASSETS = "build/assets"
LEAFGREEN = ".upc-leafgreen"
EMERALD = ".upc-emerald"                                    # a file of this name marks the tree of an Emerald hack
SPLIT = ["-ffunction-sections", "-fdata-sections", "-fno-asynchronous-unwind-tables"]
CFLAGS = ["-mthumb", "-mthumb-interwork", "-O2", "-mabi=apcs-gnu", "-mtune=arm7tdmi", "-march=armv4t", "-std=gnu17", "-Wno-strict-aliasing", "-w"]
OWN_FLAGS = {"src/librfu_intr.c": ["-mthumb-interwork", "-O2", "-mabi=apcs-gnu", "-mtune=arm7tdmi", "-march=armv4t", "-fno-toplevel-reorder", "-w"],
             "src/agb_flash.c": CFLAGS + ["-fno-toplevel-reorder"] + SPLIT}


def party_file(tree: Path) -> Path:
    """The trainers of the game this tree is for."""
    return Path(tree) / ("src/data/trainers.party" if (Path(tree) / EMERALD).exists() else "src/data/trainers_frlg.party")


class Game:
    """What differs between the three builds of the engine."""

    def __init__(self, tree: Path):
        self.name = "emerald" if (Path(tree) / EMERALD).exists() else "leafgreen" if (Path(tree) / LEAFGREEN).exists() else "firered"
        self.maps = "emerald" if self.name == "emerald" else "firered"              # LeafGreen's maps are FireRed's
        up = self.name.upper()
        self.obj, self.rom = f"build/{self.name}-release", f"poke{self.name}-release"
        self.cpp = ["-iquote", "include", "-Wno-trigraphs", "-DMODERN=1", "-DTESTING=0", f"-D{up}", "-std=gnu17", "-DRELEASE"]
        self.asm = ["-mcpu=arm7tdmi", "-march=armv4t", "-meabi=5", "--defsym", "MODERN=1", "--defsym", f"{up}=1"]
        title, code = {"emerald": ("EMER", "BPEE"), "leafgreen": ("LEAF", "BPGE"), "firered": ("FIRE", "BPRE")}[self.name]
        self.header = [f"-tPOKEMON {title}", f"-c{code}", "-m01", "-r0", "--silent"]



# ---- the .mk files ----------------------------------------------------------------------------------------------------------------------
class Rules:
    """The rules that name their target, from the engine's rule files."""

    def __init__(self, tree: Path):
        self.var = {"GFX": "gbagfx", "DATA_ASM_SUBDIR": "data", "DATA_SRC_SUBDIR": "src/data", "MID_SUBDIR": "sound/songs/midi"}
        self.rule: dict[str, tuple[list[str], str, list[str]]] = {}
        for f in ("graphics_file_rules.mk", "spritesheet_rules.mk"):
            if (tree / f).exists():
                self._read((tree / f).read_text())

    def expand(self, s: str) -> str:
        def one(m):
            name, _, sub = m[1].partition(":")
            value = self.var.get(name, "")
            if sub:
                a, b = sub.split("=", 1)
                pre, suf = a.split("%", 1)
                b = self.expand(b)
                value = " ".join(b.replace("%", w[len(pre):len(w) - len(suf) or None]) for w in value.split() if w.startswith(pre) and w.endswith(suf))
            return value
        while (t := re.sub(r"\$\(((?:[^()$]|\$\([^()]*\))+)\)", one, s)) != s:
            s = t
        return s

    def _read(self, text: str) -> None:
        lines = text.replace("\\\n", " ").splitlines()
        for i, line in enumerate(lines):
            if m := re.match(r"(\w+)\s*:?=\s*(.*)$", line):
                self.var[m[1]] = self.expand(m[2]).strip()
            elif line[:1] not in ("\t", "#", " ", "") and ":" in line and i + 1 < len(lines) and lines[i + 1].startswith("\t"):
                head = re.sub(r"\$\((\w+):", r"$(\1\0", line)                                       # the : of $(name:%=...) is not the rule's
                parts = [self.expand(p.replace("\0", ":")).split() for p in head.split(":")]
                recipe = lines[i + 1].strip().lstrip("@")
                for target in parts[0]:
                    deps = parts[-1]
                    if len(parts) == 3:                                                             # target: %.a: %.b
                        pre, suf = parts[1][0].split("%", 1)
                        deps = [d.replace("%", target[len(pre):len(target) - len(suf) or None]) for d in deps]
                    if recipe.startswith("cat "):
                        self.rule[target] = (deps, "cat", [])
                    elif recipe.startswith("$(GFX)"):
                        self.rule[target] = (deps, "gbagfx", self.expand(recipe.split("$@", 1)[1]).split())

    def read_scan(self, text: str) -> None:
        """The pictures a source names together with their options, as scaninc writes them down for make."""
        for m in re.finditer(r"^(\S+): (\S+)\n\t@mkdir[^\n]*\n\t\$\((GFX|SMOL|SMOLTM)\) (?:-w )?\$< \$@ ?(.*)$", text, re.M):
            self.rule[m[1]] = ([m[2]], {"GFX": "gbagfx", "SMOL": "compresSmol", "SMOLTM": "compresSmolTilemap"}[m[3]], m[4].split())


def _tool(out: str, dep: str, *argv: str) -> dict:
    return {"kind": "tool", "argv": list(argv), "inputs": [dep], "outputs": [out]}


def _make(out: str, rules: Rules, tree: Path, songs: dict) -> tuple[list[str], dict] | None:
    """(what it is made from, the job) of a file nobody wrote by hand; None = there is no rule."""
    if out in rules.rule:
        deps, what, more = rules.rule[out]
        return (deps, {"kind": "cat", "inputs": deps, "outputs": [out]}) if what == "cat" else (deps, _tool(out, deps[0], what, *(["-w"] if what == "compresSmol" else []), deps[0], out, *more))
    stem, _, ext = out.rpartition(".")
    if ext in ("lz", "rl"):
        return [stem], _tool(out, stem, "gbagfx", stem, out)
    if ext == "smol":
        return [stem], _tool(out, stem, "compresSmol", "-w", stem, out)
    if ext == "fastSmol":
        return [stem], _tool(out, stem, "compresSmol", "-w", stem, out, "false", "false", "false")
    if ext == "smolTM":
        return [stem], _tool(out, stem, "compresSmolTilemap", stem, out)
    if ext in ("1bpp", "4bpp", "8bpp"):
        return [stem + ".png"], _tool(out, stem + ".png", "gbagfx", stem + ".png", out)
    if ext == "gbapal":
        src = stem + (".pal" if (tree / (stem + ".pal")).exists() else ".png")
        return [src], _tool(out, src, "gbagfx", src, out)
    if out.startswith("sound/") and ext == "bin":
        cry = ["-c", "-l", "1", "--no-pad"] if out.startswith("sound/direct_sound_samples/cries/") else []
        return [stem + ".wav"], _tool(out, stem + ".wav", "wav2agb", "-b", *cry, stem + ".wav", out)
    if out.startswith("sound/songs/midi/") and ext == "s":
        name = stem.rsplit("/", 1)[1]
        return ([stem + ".mid"], _tool(out, stem + ".mid", "mid2agb", stem + ".mid", out, *songs[name])) if name in songs else None
    return None


MANY = 100                                                  # sources with fewer pictures are not worth a look
NAMED = re.compile(r'"((?:graphics|data|sound|build)/[^"\n]+)"')


def _asked(made: str, names: set) -> bool:
    """INCGFX names the picture and the endings apart, INCBIN the finished file."""
    f = made.removeprefix(ASSETS + "/")
    return made in names or f in names or any(f[:m.end()] in names for m in re.finditer(r"\.[A-Za-z0-9]+", f))


# ---- the rounds --------------------------------------------------------------------------------------------------------------------------
def _songs(tree: Path) -> dict:
    out = {}
    for line in (tree / "sound/songs/midi/midi.cfg").read_text().splitlines():
        w = line.split()
        if w and w[0].endswith(":"):
            out[w[0][:-1].removesuffix(".mid")] = w[1:]                                     # one line of the engine's has no .mid
    return out


def _newer(tree: Path, job: dict) -> bool:
    """Everything it writes is there and younger than what it reads."""
    try:
        made = min(os.stat(tree / o).st_mtime_ns for o in job["outputs"])
        return all(os.stat(tree / i).st_mtime_ns <= made for i in job["inputs"])
    except (OSError, ValueError):
        return False


def _generated(tree: Path):
    game = Game(tree)
    maps = sorted(p.parent.name for p in (tree / "data/maps").glob("*/map.json"))
    jsons = [f"data/maps/{m}/map.json" for m in maps]
    layouts, const = "data/layouts/layouts.json", "include/constants"
    heal, enc, sections = "src/data/heal_locations", "src/data/wild_encounters", "src/data/region_map/region_map_sections"
    needed = "tools/mapjson/required_map_defines.json"
    def proc(a, b, c):
        return {"kind": "tool", "argv": ["jsonproc", a, b, c], "inputs": [a, b], "outputs": [c]}
    yield "maps and tables", [
        {"kind": "tool", "argv": ["mapjson", "groups", game.maps, "data/maps/map_groups.json", *jsons, "data/maps", const], "inputs": ["data/maps/map_groups.json", needed, *jsons],
         "outputs": ["data/maps/connections.inc", "data/maps/groups.inc", "data/maps/events.inc", "data/maps/headers.inc", const + "/map_groups.h", "src/data/map_group_count.h",
                     "src/data/heal_locations.json"], "reads": "tree"}]                      # it also takes places nobody can wake up in out of the list
    yield "maps and tables", [
        {"kind": "tool", "argv": ["mapjson", "layouts", game.maps, layouts, "data/layouts", const], "inputs": [layouts, needed],
         "outputs": ["data/layouts/layouts.inc", "data/layouts/layouts_table.inc", const + "/layouts.h"], "reads": "tree"},              # looks whether each layout's files are there
        {"kind": "tool", "argv": ["mapjson", "event_constants", "emerald", *jsons, const + "/map_event_ids.h"], "inputs": [needed, "src/data/heal_locations.json", *jsons], "outputs": [const + "/map_event_ids.h"]},
        proc(enc + ".json", enc + ".constants.json.txt", const + "/wild_encounter.h"),
        proc(sections + ".json", "src/data/region_map/region_map_sections.json.txt", "src/data/region_map/region_map_entries.h"),
        proc(sections + ".json", "src/data/region_map/region_map_sections.constants.json.txt", const + "/region_map_sections.h"),
        proc(heal + ".json", heal + ".json.txt", heal + ".h"),
        proc(heal + ".json", heal + ".constants.json.txt", const + "/heal_locations.h")]
    yield "maps and tables", [
        {"kind": "tool", "argv": ["mapjson", "map", "emerald", f"data/maps/{m}/map.json", layouts, f"data/maps/{m}"], "inputs": [f"data/maps/{m}/map.json", layouts, const + "/map_groups.h"],
           "outputs": [f"data/maps/{m}/{x}.inc" for x in ("header", "events", "connections")]} for m in maps]
    helpers, build = "tools/learnset_helpers", "tools/learnset_helpers/build"
    (tree / build).mkdir(parents=True, exist_ok=True)
    py = lambda *argv, inputs=(), outputs=(): {"kind": "python", "argv": list(argv), "inputs": list(inputs), "outputs": list(outputs)}
    texts = [p.relative_to(tree).as_posix() for p in (tree / "data").rglob("*.inc")]
    families = [p.relative_to(tree).as_posix() for p in (tree / "src/data/pokemon/species_info").glob("*_families.h")]
    yield "tables", [
        py("tools/wild_encounters/wild_encounters_to_header.py", inputs=[enc + ".json", "include/config/overworld.h", "include/config/dexnav.h"], outputs=[enc + ".h"]),
        py("tools/misc/make_scr_cmd_constants.py", inputs=["data/script_cmd_table.inc"], outputs=[const + "/script_commands.h"]),
        py(helpers + "/make_tutors.py", build + "/all_tutors.json", inputs=texts, outputs=[build + "/all_tutors.json"]),
        py(helpers + "/make_teaching_types.py", build + "/all_teaching_types.json", inputs=families, outputs=[build + "/all_teaching_types.json"])]
    learn, special = "src/data/pokemon/all_learnables.json", "src/data/pokemon/special_movesets.json"
    if not (tree / learn).exists():
        yield "tables", [py(helpers + "/make_learnables.py", helpers + "/porymoves_files", learn, outputs=[learn])]
    yield "tables", [
        py(helpers + "/make_teachables.py", build, inputs=[learn, special, const + "/tms_hms.h", "include/config/pokemon.h", "include/config/pokedex_plus_hgss.h"],
           outputs=["src/data/pokemon/teachable_learnsets.h"]),
        py(helpers + "/make_teachables.py", "--tutors", build, inputs=[special], outputs=["src/data/tutor_moves.h"])]
    parties = [p for p in ("src/data/trainers", "src/data/trainers_frlg", "src/data/battle_partners", "src/data/debug_trainers") if (tree / (p + ".party")).exists()]
    yield "trainers", [{"kind": "party", "headers": True, "source": p + ".party", "inputs": [p + ".party"], "outputs": [p + ".h"], "cpp": game.cpp} for p in parties]


def sources(tree: Path) -> list[str]:
    out = []
    for pattern in ("src/*.c", "src/*/*.c", "src/*/*/*.c", "src/*.s", "src/*/*.s", "asm/*.s", "data/*.s"):
        out += [p.relative_to(tree).as_posix() for p in tree.glob(pattern) if not p.name.endswith(".inc.c")]
    return sorted(out)


def _object(obj: str, s: str) -> str:
    return f"{obj}/{s[:-2]}.o"


def _scanned(tree: Path, obj: str, s: str) -> list[str]:
    text = (tree / f"{obj}/{s[:-2]}.d").read_text()
    m = re.search(r"^\S+\.o:(.*)$", text, re.M)
    return [d for d in (m[1].split() if m else [])]


def steps(tree: Path | str, force: bool = False):
    """Rounds as (what is being made, jobs). The jobs' files are relative to the tree."""
    tree = Path(tree)
    game = Game(tree)
    OBJ, CPP, AS = game.obj, game.cpp, game.asm
    def todo(jobs):
        return jobs if force else [j for j in jobs if not _newer(tree, j)]
    for title, jobs in _generated(tree):
        yield title, todo(jobs)
    srcs = sources(tree)
    yield "looking through the source", [
        {"kind": "tool", "argv": ["scaninc", "-M", f"{OBJ}/{s[:-2]}.d", "-g", ASSETS, "-I", "include", "-I", "tools/agbcc/include" if s.endswith(".c") else "", s],
         "inputs": [s], "outputs": [f"{OBJ}/{s[:-2]}.d"], "reads": "tree"} for s in srcs]
    rules, songs = Rules(tree), _songs(tree)
    needs = {}
    for s in srcs:
        rules.read_scan((tree / f"{OBJ}/{s[:-2]}.d").read_text())
        needs[s] = _scanned(tree, OBJ, s)
    # the scan doesn't look at #if, and most pictures belong to Pokemon and maps that are switched off: ask the preprocessor which ones stay
    many = [s for s in srcs if s.endswith(".c") and sum(d.startswith((ASSETS, "graphics/", "data/tilesets/")) for d in needs[s]) >= MANY]
    if many:
        yield "looking through the source", [{"kind": "names", "headers": True, "source": s, "inputs": [s, *(d for d in needs[s] if d.endswith((".h", ".inc", ".c")) and (tree / d).exists())],
                                              "outputs": [f"{OBJ}/{s[:-2]}.names"], "cpp": CPP} for s in many]
        for s in many:
            names = set((tree / f"{OBJ}/{s[:-2]}.names").read_text().split("\n"))
            if "*" not in names:
                needs[s] = [d for d in needs[s] if not d.startswith((ASSETS, "graphics/", "data/tilesets/")) or _asked(d, names)]
    mids = [f"sound/songs/midi/{n}.s" for n in sorted(songs) if (tree / f"sound/songs/midi/{n}.mid").exists()]
    # every made file goes one round after what it is made from
    level: dict[str, int] = {}
    jobs: dict[str, dict] = {}
    def can(f: str) -> bool:
        if (tree / f).exists():
            return True
        made = _make(f, rules, tree, songs)
        return made is not None and all(can(d) for d in made[0])
    def place(f: str) -> int:
        if f in level:
            return level[f]
        level[f] = 0
        made = _make(f, rules, tree, songs)
        if made is None or not all(can(d) for d in made[0]):                                        # written by hand (or by the port), whatever its name
            return 0
        level[f] = 1 + max(place(d) for d in made[0])
        jobs[f] = made[1]
        return level[f]
    for f in {d for ds in needs.values() for d in ds} | set(mids):
        place(f)
    for n in range(1, max(level.values(), default=0) + 1):
        yield "pictures and sounds", todo([jobs[f] for f, l in sorted(level.items()) if l == n and f in jobs])
    work = []
    for s in srcs:
        aside = re.findall(r'^\s*#include "\.\./([^"]+)"', (tree / s).read_text(errors="replace"), re.M)                                # scaninc looks in include/ only
        deps = list(dict.fromkeys(d for d in [*needs[s], *aside] if (tree / d).exists()))
        if s.endswith(".c"):
            work.append({"kind": "cc", "source": s, "inputs": [s, "charmap.txt", *deps], "outputs": [_object(OBJ, s)], "cpp": CPP, "flags": OWN_FLAGS.get(s, CFLAGS + SPLIT), "as": AS})
        elif s.startswith("asm/"):
            work.append({"kind": "asm", "source": s, "inputs": [s, *deps], "outputs": [_object(OBJ, s)], "as": AS, "plain": True})
        else:
            work.append({"kind": "asm", "source": s, "inputs": [s, "charmap.txt", *deps], "outputs": [_object(OBJ, s)], "cpp": CPP + ["-I", "include"], "as": AS,
                         "first": ["-s"] if s.startswith("data/") else []})
    for s in mids:
        work.append({"kind": "asm", "source": s, "inputs": [s, "sound/MPlayDef.s"], "outputs": [f"{OBJ}/{s[:-2]}.o"], "as": AS + ["-I", "sound"], "plain": True})
    size = lambda j: sum((tree / i).stat().st_size for i in j["inputs"] if (tree / i).exists())
    for j in work:
        if not j.get("plain"):
            j["headers"] = True
    yield "compiling", sorted(todo(work), key=size, reverse=True)
    objects = [_object(OBJ, s) for s in srcs if s.endswith(".c")] + [_object(OBJ, s) for s in srcs if s.startswith("src/") and s.endswith(".s")] + \
              [_object(OBJ, s) for s in srcs if s.startswith("asm/")] + [_object(OBJ, s) for s in srcs if s.startswith("data/")] + [f"{OBJ}/{s[:-2]}.o" for s in mids]
    yield "putting the ROM together", [{"kind": "link", "objects": [o[len(OBJ) + 1:] for o in objects], "inputs": ["ld_script_modern.ld", *objects],
                                        "outputs": [f"{game.rom}.elf", f"{game.rom}.gba", f"{game.rom}.map"], "folder": OBJ, "fix": game.header}]


# ---- on a computer -----------------------------------------------------------------------------------------------------------------------
def run_job(tree: Path, job: dict) -> None:
    """One job with the programs of this computer (the tree's own tools must be built: make -f make_tools.mk)."""
    t = lambda name: str(tree / "tools" / ("compresSmol" if name.startswith("compresSmol") else name) / name)
    def sh(argv, data=None):
        r = subprocess.run(argv, cwd=tree, input=data, capture_output=True)
        if r.returncode:
            raise RuntimeError(f"{' '.join(map(str, argv))[:300]}: {r.stderr.decode(errors='replace')[-1500:]}")
        return r.stdout
    for o in job["outputs"]:
        (tree / o).parent.mkdir(parents=True, exist_ok=True)
    k, out = job["kind"], job["outputs"][0]
    if k == "tool":
        sh([t(job["argv"][0]), *job["argv"][1:]])
    elif k == "cat":
        (tree / out).write_bytes(b"".join((tree / i).read_bytes() for i in job["inputs"]))
    elif k == "python":
        sh([sys.executable, *job["argv"]])
    elif k == "party":
        text = sh(["arm-none-eabi-cpp", *job["cpp"], "-traditional-cpp", "-"], (tree / job["source"]).read_bytes())
        sh([t("trainerproc"), "-o", out, "-i", job["source"], "-"], text)
    elif k == "cc":
        text = sh([t("preproc"), "-i", "-g", ASSETS, job["source"], "charmap.txt"], sh(["arm-none-eabi-cpp", *job["cpp"], job["source"]]))
        cc1 = subprocess.run(["arm-none-eabi-gcc", "-print-prog-name=cc1"], capture_output=True, text=True).stdout.strip()
        text = sh([cc1, "-quiet", *job["flags"], "-o", "-", "-"], text)
        sh(["arm-none-eabi-as", *job["as"], "-o", out, "-"], text + b".text\n\t.align\t2, 0\n")
    elif k == "names":
        r = subprocess.run(["arm-none-eabi-cpp", *job["cpp"], job["source"]], cwd=tree, capture_output=True, text=True, errors="replace")
        (tree / out).write_text("*" if r.returncode else "\n".join(sorted(set(NAMED.findall(r.stdout)))))
    elif k == "asm" and job.get("plain"):
        sh(["arm-none-eabi-as", *job["as"], "-o", out, job["source"]])
    elif k == "asm":
        text = sh([t("preproc"), *job["first"], job["source"], "charmap.txt"])
        text = sh([t("preproc"), "-ie", job["source"], "charmap.txt"], sh(["arm-none-eabi-cpp", *job["cpp"], "-"], text))
        sh(["arm-none-eabi-as", *job["as"], "-o", out], text)
    elif k == "link":
        elf, gba, mp = job["outputs"]
        lib = []
        for name in ("libgcc.a", "libnosys.a", "libc.a"):
            p = subprocess.run(["arm-none-eabi-gcc", "-mthumb", f"-print-file-name={name}"], capture_output=True, text=True).stdout.strip()
            lib += ["-L", str(Path(p).parent)]
        sh(["make", "-C", "libagbsyscall", "MODERN=1"])
        print(subprocess.run(["arm-none-eabi-ld", "-Map", f"../../{mp}", "--print-memory-usage", "--gc-sections", "-T", "../../ld_script_modern.ld", "-o", f"../../{elf}", *job["objects"], *lib,
                              "-lc", "-lnosys", "-lgcc", "-L../../libagbsyscall", "-lagbsyscall"], cwd=tree / job["folder"], check=True, capture_output=True, text=True).stdout)
        sh([t("gbafix"), elf, *job["fix"]])
        sh(["arm-none-eabi-objcopy", "-O", "binary", elf, gba])
        sh([t("gbafix"), gba, "-p", "--silent"])


def build(tree: Path | str, jobs: int | None = None, say=print) -> int:
    import time
    from concurrent.futures import ThreadPoolExecutor
    tree = Path(tree)
    subprocess.run(["make", "-f", "make_tools.mk"], cwd=tree, check=True, capture_output=True)
    with ThreadPoolExecutor(jobs or os.cpu_count()) as pool:
        for title, work in steps(tree):
            began, bad = time.time(), []
            for job, f in [(j, pool.submit(run_job, tree, j)) for j in work]:
                if f.exception():
                    bad.append(f"{job['outputs'][0]}: {f.exception()}")
            say(f"{title}: {len(work)} files, {time.time() - began:.0f} s")
            if bad:
                say("\n".join(bad[:20]))
                return 1
    return 0
