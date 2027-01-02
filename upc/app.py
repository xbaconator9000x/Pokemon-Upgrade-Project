"""The converter inside the app: what the page's Python side calls (app/web/engine.js). Nothing here needs git, make or a compiler on the machine."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

GAMES = {(b"BPRE", 0): "BPRE0", (b"BPRE", 1): "BPRE1", (b"BPGE", 0): "BPGE0", (b"BPGE", 1): "BPGE1", (b"BPEE", 0): "BPEE0",
         **{(c.encode(), r): f"{c}{r}" for c in ("AXVE", "AXPE") for r in range(3)}}


def game_of(rom: bytes) -> str | None:
    """Which of the indexes in base/ belongs to this ROM."""
    return GAMES.get((bytes(rom[0xAC:0xB0]), rom[0xBC])) if len(rom) > 0xC0 else None


def lay_out_base(folder: Path | str, index: bytes, rom: bytes, listed: dict, sources: dict | None = None) -> dict:
    """The base game's folder as the converter knows it from a built checkout: names and addresses from the index, the pictures cut out of the player's ROM,
    the source files as fetched ({path: text}; those already in the folder can be left out)."""
    import hashlib
    d, data = Path(folder), json.loads(gzip.decompress(index))
    if hashlib.sha1(rom).hexdigest() != data["sha1"]:
        raise ValueError("this is not an untouched copy of the original game")
    for name, text in {**listed["made"], **(sources or {})}.items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_text(text)
    for name, (at, size) in data["pictures"].items():
        (d / name).parent.mkdir(parents=True, exist_ok=True)
        (d / name).write_bytes(rom[at:at + size])
    s = data["stem"]
    (d / f"{s}.gba").write_bytes(rom)
    (d / f"{s}.map").write_text(data["map"])
    (d / f"{s}.sym").write_text(data["sym"])
    return {"base": str(d / f"{s}.gba"), "map": str(d / f"{s}.map"), "decomp": str(d)}


# ---- outside programs, answered by the compiled ones in the page -------------------------------------------------------------------------------------
PROGRAMS = ("arm-none-eabi-objdump", "arm-none-eabi-nm", "arm-none-eabi-gcc")      # and, for the play rules, as, ld, objcopy, cpp and preproc


def install(tool, tool_in=None) -> None:
    """`tool(name, argv, stdin)` -> (exit code, output, errors) runs one of the page's programs on this Python's files. `tool_in(name, argv, folder, file it
    reads, file it writes what it says to, file it makes)` does so somewhere else, for the play rules (upc/graft.py)."""
    import shutil
    import subprocess

    def run(cmd, *, input=None, capture_output=False, text=False, check=False, **_):
        name = str(cmd[0]).rsplit("/", 1)[-1]
        if tool_in and str(_.get("cwd") or "").startswith("/engine"):
            return build(name, [str(x) for x in cmd[1:]], str(_["cwd"]), input, text, check)
        if "-print-libgcc-file-name" in cmd:
            return subprocess.CompletedProcess(cmd, 0, "/sys/lib/libgcc.a\n", "")
        if name not in PROGRAMS:
            raise FileNotFoundError(name)
        argv, wanted = [str(x) for x in cmd[1:]], None
        if name.endswith("gcc"):
            name, argv = "cc1", ["-quiet", "-isystem", "/sys/include", *[a for a in argv if a not in ("-S", "-o", "-")]]
            argv += ["-o", "/tmp/upc-cc1.out"]
            wanted = Path("/tmp/upc-cc1.out")
        else:
            name = name.removeprefix("arm-none-eabi-")
        code, out, err = tool(name, argv, input)
        if wanted and not code:
            out = wanted.read_text()
        r = subprocess.CompletedProcess(cmd, code, out if text else out.encode(), err if text else err.encode())
        if check and code:
            raise subprocess.CalledProcessError(code, cmd, r.stdout, r.stderr)
        return r

    def build(name, argv, cwd, given, text, check):
        """What gcc's driver does with the steps of graft.py"""
        here, tmp, said, out = cwd.strip("/"), "tmp/upc-step", b"", ""
        bare = lambda p: p.lstrip("/") if p.startswith("/") else f"{here}/{p}"  # noqa: E731
        made = argv[argv.index("-o") + 1] if "-o" in argv else ""
        libc = ["-isystem", "/sys/include"]
        if name == "arm-none-eabi-cpp":
            steps = [("cc1", ["-E", "-quiet", "-mcpu=arm7tdmi", "-mfloat-abi=soft", "-marm", "-march=armv4t", *libc, *argv, "-o", f"/{tmp}.i"], "", "", f"{tmp}.i")]
            out = f"{tmp}.i"
        elif name == "preproc":                        # this one wants the switch first, an older engine's last
            if argv[-1] == "-i":
                argv = ["-i", *argv[:-1]]
            Path(f"/{tmp}.in").write_bytes(given)
            steps = [("preproc", argv, f"{tmp}.in", f"{tmp}.out", "")]
            out = f"{tmp}.out"
        elif name == "arm-none-eabi-gcc":
            i = argv.index("-o")
            rest = [a for a in argv[:i] + argv[i + 2:] if a != "-c"]
            if "-x" in rest:
                k = rest.index("-x")
                rest[k:k + 2] = ["-fpreprocessed"]
            steps = [("cc1", ["-quiet", "-mfloat-abi=soft", *libc, *rest, "-o", f"/{tmp}.s"], "", "", f"{tmp}.s"),
                     ("as", ["-march=armv4t", "-mthumb-interwork", "-mfloat-abi=soft", "-meabi=gnu", "-o", made, f"/{tmp}.s"], "", "", bare(made))]
        else:
            steps = [(name.removeprefix("arm-none-eabi-"), argv, "", "", bare(made) if made else bare(argv[-1]) if name.endswith("objcopy") else "")]
        for s_name, s_argv, stdin, stdout, output in steps:
            code, heard, err = tool_in(s_name, s_argv, here, stdin, stdout, output)
            if code:
                break
        if out and not code:
            said = Path("/" + out).read_bytes()
        else:
            said = heard.encode()
        r = subprocess.CompletedProcess([name, *argv], code, said.decode() if text else said, err if text else err.encode())
        if check and code:
            raise subprocess.CalledProcessError(code, name, r.stdout, r.stderr)
        return r

    subprocess.run = run
    which, usage = shutil.which, shutil.disk_usage
    shutil.which = lambda name, *a, **k: name if name in PROGRAMS else which(name, *a, **k)
    shutil.disk_usage = lambda p: type(usage("/"))(1 << 40, 0, 1 << 40)


def rom_file(tree: str) -> str:
    """The finished ROM's name in the tree."""
    from .build_plan import Game
    return Game(Path(tree)).rom + ".gba"


# ---- what host.js calls ----------------------------------------------------------------------------------------------------------------------------------
STEPS, LINES = 66, 900                                       # about how many steps an export has and how many lines a resolve writes
SHARE = [("maps and tables", 0, .03), ("tables", .03, .04), ("trainers", .04, .05), ("looking through the source", .05, .08)]
PICTURES = [(.08, .2), (.2, .5), (.5, .51)]


def convert(options: dict, step) -> int:
    """The conversion. options: {"choices": as options.py lists them, "switches": {name: value} of the engine}; step(done, total) follows it."""
    import os

    from . import port
    where = lay_out_base("/orig", Path("/index.gz").read_bytes(), Path("/base.gba").read_bytes(), json.loads(Path("/list.json").read_text()), json.loads(Path("/sources.json").read_text()))
    os.unlink("/sources.json")
    seen = {"step": 0, "resolve": 0, "last": 0.0}

    def follow(command: str, text: str) -> None:
        if command == "step":
            seen["step"] += 1
        elif command == "resolve":
            seen["resolve"] += text.count("\n")
        done = .05 + .55 * min(1, seen["step"] / STEPS) + .4 * min(1, seen["resolve"] / LINES)
        if done - seen["last"] > .004:
            seen["last"] = done
            step(done, 1)

    port.ON_OUTPUT = follow
    try:
        return port.run_easy("/hack.gba", "/work/game", where["base"], where["map"], where["decomp"], None, no_build=True, expansion="/engine.zip", modernise=True,
                             choices=options.get("choices"), switches=options.get("switches"))
    finally:
        port.ON_OUTPUT = None


def rules(print_file: str = "/print.gz", files: str = "/engine.json", hack: str = "/hack.gba", out: str = "/out.gba") -> str:
    """The play rules for a game that was made with the engine: writes the game with them in it and returns what there is to tell, as JSON. `files` has the
    headers of that version, as fetched: {path: text}"""
    from . import graft
    from .engine_print import Print
    tree, p = Path("/engine"), Print.load(Path(print_file).read_bytes())
    for name, t in {**json.loads(Path(files).read_text()), **p.more["made"]}.items():
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text(t)
    try:
        rom, told = graft.graft(Path(hack).read_bytes(), work=tree / "upc-work", known=(tree, p))
    except graft.GraftError as e:
        return json.dumps({"error": str(e)})
    Path(out).write_bytes(rom)
    return json.dumps({"off": [graft.ROWS.get(x) or x.split("_", 2)[2].replace("_", " ").lower() for x in told["off"]], "version": told["version"], "hooked": len(told["hooks"]), "missing": told["missing"]})


def rounds(tree: str):
    """A function that gives the next round of the build as (title, the jobs as JSON, share done before it, share done after it), None at the end.
    The engine's own Python scripts are run right here."""
    import contextlib
    import io
    import os
    import runpy
    import sys

    from .build_plan import steps
    made, count = steps(tree), {"pictures": 0}

    def script(job: dict) -> None:
        old, args = os.getcwd(), sys.argv
        os.chdir(tree)
        sys.argv = list(job["argv"])
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(job["argv"][0], run_name="__main__")
        except SystemExit as e:
            if e.code:
                raise RuntimeError(f"{job['argv'][0]}: {e.code}") from e
        finally:
            os.chdir(old)
            sys.argv = args

    def following():
        for title, jobs in made:
            for j in jobs:
                if j["kind"] == "python":
                    script(j)
            rest = [j for j in jobs if j["kind"] != "python"]
            if title == "pictures and sounds":
                a, b = PICTURES[min(count["pictures"], 2)]
                count["pictures"] += 1
            elif title == "compiling":
                a, b = .51, .98
            elif title.startswith("putting"):
                a, b = .98, 1
            else:
                a, b = next((x, y) for t, x, y in SHARE if t == title)
            if rest:
                return title, json.dumps(rest), a, b
        return None
    return following


def summary(tree: str) -> str:
    """What the page tells about the finished port, as JSON."""
    from . import port
    f = Path(tree) / "upc-reports/export.json"
    report = json.loads(f.read_text()) if f.is_file() else {}
    g = f.with_name("resolve.json")
    return json.dumps({"gaps": port.gaps(report, json.loads(g.read_text()) if g.is_file() else {}), "carried": port.carried_lines(report), "left": port.not_carried_lines(report, True), "size": port.real_size(Path(tree) / rom_file(tree)),
            "failed": port.export_summary(report)[0]})


def save_map(tree: str) -> str | None:
    """The numbers the save converter needs for this port, as JSON."""
    from . import layout, ruby, savemap
    from .rom import Rom
    maps, rom = [p for p in Path("/orig").glob("*.map")], Rom.load("/hack.gba")
    if maps and ruby.is_ruby(rom):
        with ruby.names(tree):
            return json.dumps(savemap.build(rom, Path(tree), Path("/orig"), "RUBY", "EMERALD"))
    if maps and layout.key_of(rom):                                       # LeafGreen and FireRed 1.1, as the conversion saw them
        game, _, listed, _ = layout.prepare(rom, str(maps[0].with_suffix(".gba")), str(maps[0]), Path("/tmp/layout"))
        maps, rom = [Path(listed)], Rom.load(game)
    if maps and maps[0].stem == "pokeemerald":
        return json.dumps(savemap.build(rom, Path(tree), Path("/orig"), "EMERALD"))
    return json.dumps(savemap.build(rom, Path(tree), Path("/orig"), map_file=maps[0])) if maps else None


def convert_save(old: str, numbers: str, new: str) -> str:
    import contextlib
    import io

    from . import savecv
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        savecv.main([old, new, "--map", numbers])
    return said.getvalue()


def same_as_engine(tree: str, engine: str = "/engine.zip") -> str:
    """The files of the converted tree that are still the engine's own, as a JSON list: they needn't be kept a second time."""
    import zipfile
    import zlib
    z = zipfile.ZipFile(engine)
    top, out = z.namelist()[0].split("/")[0] + "/", []
    for i in z.infolist():
        f = Path(tree) / i.filename[len(top):]
        if not i.is_dir() and f.is_file() and f.stat().st_size == i.file_size and zlib.crc32(f.read_bytes()) == i.CRC:
            out.append(i.filename[len(top):])
    return json.dumps(out)


def lay_out_source(tree: str, same: str, engine: str = "/engine.zip") -> None:
    """The engine's own files back to those the converter wrote, for building a game again."""
    import zipfile

    from .envsetup import UNUSED
    z, root = zipfile.ZipFile(engine), Path(tree)
    top = z.namelist()[0].split("/")[0] + "/"
    for n in json.loads(same):
        f = root / n
        if not f.exists() and (not n.startswith(UNUSED) or n.startswith("test/") and n.endswith(".h")):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(z.read(top + n))


def unpack_source(tree: str, source: str = "/source.zip") -> None:
    """A source somebody worked on elsewhere: the zip of "Save the source", or of a repo or folder made from it."""
    import zipfile

    from .envsetup import UNUSED
    z, root = zipfile.ZipFile(source), Path(tree)
    names = [n for n in z.namelist() if not n.endswith("/")]
    makefile = min((n for n in names if n == "Makefile" or n.endswith("/Makefile")), key=len, default=None)
    top = makefile and makefile.removesuffix("Makefile")
    if top is None or top + "include/expansion.h" not in names and top + "include/constants/expansion.h" not in names:
        raise ValueError("no source in this zip")
    for n in names:
        name = n[len(top):]
        if n.startswith(top) and not name.startswith((".git/", "build/")) and ".." not in name.split("/") and (not name.startswith(UNUSED) or name.startswith("test/") and name.endswith(".h")):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(z.read(n))


def save_source(tree: str, same: str, name: str, out: str, engine: str = "/engine.zip", github: bool = False) -> int:
    """The source of a finished upgrade as a zip, with readable names and notes. `tree` has the files the converter wrote, `same` lists the engine's own."""
    import zipfile

    from . import source_names
    z = zipfile.ZipFile(engine)
    top, root = z.namelist()[0].split("/")[0] + "/", Path(tree)
    own = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    from .envsetup import UNUSED
    # what the app didn't unpack (the engine's tests and manuals) is part of the source all the same
    left = (set(json.loads(same)) | {n[len(top):] for n in z.namelist() if n.startswith(tuple(top + u for u in UNUSED)) and not n.endswith("/")}) - own
    get = lambda f: (root / f).read_bytes() if f in own else z.read(top + f)
    n = source_names.Names([f for f in own | left if source_names.wanted(f)], lambda f: get(f).decode(), name).run()
    if github:
        files = [x[len(top):] for x in z.namelist() if not x.endswith("/")]
        return source_names.zip_github(out, n, get, left, files, top.rstrip("/").rsplit("-", 1)[1], source_names.target(own), name)
    return source_names.zip_source(out, n, get, engine, left, source_names.folder_name(name))
