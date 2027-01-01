"""Everything `upc port` does around the conversion itself: check the build tools, keep a cache, make the expansion tree,
get a vanilla pokefirered build, run long commands with progress lines.

Nothing here knows about ROM data. Every failure raises SetupError with a message a stranger can act on."""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

EXPANSION_URL = "https://github.com/rh-hideout/pokeemerald-expansion.git"
POKEFIRERED_URL = "https://github.com/pret/pokefirered.git"
POKEEMERALD_URL = "https://github.com/pret/pokeemerald.git"
AGBCC_URL = "https://github.com/pret/agbcc.git"

# (game code, revision) -> the pokefirered make target. Its files are pokefirered[_rev1].gba/.map or pokeleafgreen[_rev1].
VANILLA_TARGETS = {(b"BPRE", 0): "firered", (b"BPRE", 1): "firered_rev1", (b"BPGE", 0): "leafgreen", (b"BPGE", 1): "leafgreen_rev1"}

INSTALL_LINES = {
    "Debian/Ubuntu": "sudo apt-get install build-essential git binutils-arm-none-eabi gcc-arm-none-eabi libnewlib-arm-none-eabi libpng-dev",
    "macOS": "brew install git make libpng arm-none-eabi-gcc arm-none-eabi-binutils   (not tested by me; use gmake in place of make)",
    "Windows": "use WSL with Ubuntu (wsl --install in PowerShell), then the Debian/Ubuntu line above inside it",
}


class SetupError(Exception):
    """A step that cannot go on, with the message to show."""


@dataclass
class Check:
    name: str
    ok: bool
    detail: str
    needed_for: str = ""


# ---------------------------------------------------------------------------------------------------------------- tools

def _version(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        return (out.stdout or out.stderr).splitlines()[0].strip() if (out.stdout or out.stderr) else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _has_png_header() -> bool:
    cc = shutil.which("cc") or shutil.which("gcc")
    if not cc:
        return False
    try:
        r = subprocess.run([cc, "-E", "-x", "c", "-"], input="#include <png.h>\n", capture_output=True, text=True, timeout=20)
        return r.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def check_env() -> list[Check]:
    """What the build needs and whether it is here. Order is the order they are printed."""
    out: list[Check] = []
    v = sys.version_info
    out.append(Check("python 3.10 or newer", v >= (3, 10), f"{v.major}.{v.minor}.{v.micro}", "everything"))
    git = shutil.which("git")
    out.append(Check("git", bool(git), _version(["git", "--version"]) if git else "not found", "getting the expansion and pokefirered"))
    make = shutil.which("make") or shutil.which("gmake")
    out.append(Check("make", bool(make), _version([make, "--version"]) if make else "not found", "building"))
    arm = shutil.which("arm-none-eabi-gcc")
    out.append(Check("arm-none-eabi-gcc", bool(arm), _version([arm, "--version"]) if arm else "not found", "building the game"))
    for tool in ("arm-none-eabi-as", "arm-none-eabi-ld", "arm-none-eabi-objcopy"):
        p = shutil.which(tool)
        out.append(Check(tool, bool(p), "found" if p else "not found (binutils-arm-none-eabi)", "building the game"))
    cc = shutil.which("gcc") or shutil.which("cc")
    out.append(Check("host C compiler (gcc or cc)", bool(cc), _version([cc, "--version"]) if cc else "not found", "the build's helper tools"))
    cxx = shutil.which("g++") or shutil.which("c++")
    out.append(Check("host C++ compiler (g++ or c++)", bool(cxx), _version([cxx, "--version"]) if cxx else "not found", "the build's helper tools"))
    png = _has_png_header()
    out.append(Check("libpng headers", png, "found" if png else "png.h not found", "the build's graphics tools"))
    return out


def missing(checks: list[Check] | None = None) -> list[Check]:
    return [c for c in (checks if checks is not None else check_env()) if not c.ok]


def install_help() -> str:
    lines = ["Install the missing tools:"]
    for k, v in INSTALL_LINES.items():
        lines.append(f"  {k}: {v}")
    return "\n".join(lines)


def cmd_check_env() -> int:
    checks = check_env()
    for c in checks:
        print(f"{'ok     ' if c.ok else 'MISSING'} {c.name}: {c.detail}")
    bad = missing(checks)
    plat = f"{platform.system()} {platform.release()}"
    if not bad:
        print(f"\nEverything the build needs is here ({plat}).")
        return 0
    print(f"\n{len(bad)} missing on {plat}: {', '.join(c.name for c in bad)}")
    print(install_help())
    print("Python itself needs 3.10 or newer; git needs GitHub access the first time (the cache means once).")
    return 1


# ---------------------------------------------------------------------------------------------------------------- places

def cache_dir() -> Path:
    """Where downloaded and built things live. UPC_CACHE overrides it."""
    env = os.environ.get("UPC_CACHE")
    if env:
        p = Path(env)
    elif platform.system() == "Darwin":
        p = Path.home() / "Library" / "Caches" / "upc"
    elif platform.system() == "Windows":
        p = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "upc" / "Cache"
    else:
        p = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "upc"
    try:
        p.mkdir(parents=True, exist_ok=True)
    except OSError as e:
        raise SetupError(f"cannot create the cache folder {p}: {e}. Set UPC_CACHE to a folder you can write to.") from e
    return p


def packs_dir() -> Path:
    """The two feature packs: next to the repo when run from a checkout, or installed as the upc_packs package."""
    here = Path(__file__).resolve().parent
    for cand in (here.parent / "packs", here.parent / "upc_packs"):
        if (cand / "quest_log" / "expansion" / "BASE_COMMIT").is_file():
            return cand
    raise SetupError("the packs folder (packs/quest_log, packs/help_system) is missing from this install. Reinstall from a full clone of the repo.")


def base_commit() -> str:
    return (packs_dir() / "quest_log" / "expansion" / "BASE_COMMIT").read_text().strip()


# ---------------------------------------------------------------------------------------------------------------- commands

_NET = re.compile(r"Could not resolve host|Failed to connect|Connection (timed out|refused|reset)|unable to access|"
                  r"Network is unreachable|TLS|SSL|proxy|403|early EOF|RPC failed|Temporary failure in name resolution", re.I)


def run_logged(cmd: list[str], cwd: Path | None, log: Path, label: str, say=print, beat: float = 30.0, env: dict | None = None) -> int:
    """Run a command with its output going to `log`, printing a progress line every `beat` seconds. Returns the exit code."""
    log.parent.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    full_env = {**os.environ, **(env or {})}
    with log.open("w") as f:
        try:
            p = subprocess.Popen(cmd, cwd=cwd, stdout=f, stderr=subprocess.STDOUT, env=full_env)
        except OSError as e:
            raise SetupError(f"cannot run {cmd[0]}: {e}") from e
        last = t0
        while True:
            try:
                return p.wait(timeout=2)
            except subprocess.TimeoutExpired:
                pass
            if time.time() - last >= beat:
                last = time.time()
                try:
                    n = sum(1 for _ in log.open("rb"))
                except OSError:
                    n = 0
                say(f"      {label}: still going, {int((last - t0) // 60)} min {int((last - t0) % 60)} s, {n} lines of output so far")


def git(args: list[str], cwd: Path | None, log: Path, what: str) -> None:
    """Run git; a network failure becomes the message that says so."""
    code = run_logged(["git", *args], cwd, log, what, beat=60)
    if code:
        tail = log.read_text(errors="replace")[-1500:]
        if _NET.search(tail):
            raise SetupError(f"{what} failed: cannot reach GitHub. This step needs the internet the first time (the result is cached after that). "
                             f"If you are offline, use --expansion/--decomp with folders you already have. Details: {log}")
        raise SetupError(f"{what} failed (git exit {code}). See {log}")


# ---------------------------------------------------------------------------------------------------------------- expansion

def apply_patch(patch: str, dest: Path) -> None:
    """What `git apply` does with the packs' patches (changed lines of text files only): every piece must fit, else nothing is written."""
    done: dict[Path, list[str]] = {}
    for part in re.split(r"^(?=--- )", patch, flags=re.M)[1:]:
        lines = part.splitlines(keepends=True)
        f = dest / lines[1][4:].strip().removeprefix("b/")
        text, shift = f.read_text().splitlines(keepends=True), 0
        for hunk in re.split(r"^(?=@@ -)", "".join(lines[2:]), flags=re.M)[1:]:
            at = int(re.match(r"@@ -(\d+)", hunk)[1]) - 1
            body = [ln for ln in hunk.splitlines(keepends=True)[1:] if ln[0] in " +-"]
            old, new = [ln[1:] for ln in body if ln[0] != "+"], [ln[1:] for ln in body if ln[0] != "-"]
            places = [i for i in range(len(text) - len(old) + 1) if text[i:i + len(old)] == old]
            if not places:
                raise SetupError(f"{f.relative_to(dest)}, line {at + 1} is not what the pack expects. The expansion may not be the pinned version.")
            i = min(places, key=lambda x: abs(x - at - shift))
            text[i:i + len(old)] = new
            shift += len(new) - len(old)
        done[f] = text
    for f, text in done.items():
        f.write_text("".join(text))


def _apply_packs(dest: Path, log: Path) -> None:
    P = packs_dir()
    for pack in ("quest_log", "help_system"):
        e = P / pack / "expansion"
        try:
            apply_patch((e / "hooks.patch").read_text(), dest)
        except SetupError as x:
            raise SetupError(f"the {pack} pack did not apply to the expansion: {x}") from x
        shutil.copytree(e / "new", dest, dirs_exist_ok=True)
    for line in (P / "help_system" / "expansion" / "delete.txt").read_text().splitlines():
        if line.strip():
            (dest / line.strip()).unlink(missing_ok=True)
    (dest / ".histignore").touch()


def expansion_cache(say=print) -> Path:
    """The pinned pokeemerald-expansion commit, fetched once and kept in the cache."""
    sha = base_commit()
    d = cache_dir() / f"pokeemerald-expansion-{sha[:10]}"
    if (d / ".upc-complete").is_file():
        return d
    say(f"      fetching pokeemerald-expansion at {sha[:10]} (about 1 minute, once)")
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    log = d.parent / f"{d.name}.log"
    git(["init", "-q"], d, log, "git init")
    git(["remote", "add", "origin", EXPANSION_URL], d, log, "git remote")
    git(["fetch", "-q", "--depth", "1", "origin", sha], d, log, "fetching the expansion")
    git(["checkout", "-q", "FETCH_HEAD"], d, log, "checking out the expansion")
    (d / ".upc-complete").write_text(sha)
    return d


UNUSED = ("docs/", "test/", "migration_scripts/", ".github/", "tools/mgba")       # what neither the converter nor the build reads
PRISTINE = ".upc-pristine"


def _unzip(source: Path, dest: Path) -> None:
    """The zip GitHub makes of the pinned commit (its files are in one folder named after it)."""
    import zipfile
    with zipfile.ZipFile(source) as z:
        top = z.namelist()[0].split("/")[0] + "/"
        if base_commit() not in top and z.comment.decode(errors="replace") != base_commit():
            raise SetupError(f"this is not the version of the engine the converter is made for ({base_commit()[:10]})")
        for n in z.namelist():
            name = n[len(top):]
            if name and not n.endswith("/") and (not name.startswith(UNUSED) or name.startswith("test/") and name.endswith(".h")):
                (dest / name).parent.mkdir(parents=True, exist_ok=True)
                (dest / name).write_bytes(z.read(n))
    keep = dest / PRISTINE / "graphics/interface/menu_info.png"                        # the type signs are drawn anew from the engine's own
    keep.parent.mkdir(parents=True, exist_ok=True)
    keep.write_bytes((dest / "graphics/interface/menu_info.png").read_bytes())


def make_tree(dest: Path, plain: bool = False, source: Path | None = None, say=print) -> None:
    """A clean expansion at `dest` with both packs applied (plain: without). `source` is a local expansion checkout to use
    instead of the cache (offline use); it must be the pinned commit or the packs will not apply."""
    if source and source.is_file():
        _unzip(source, dest)
        if not plain:
            _apply_packs(dest, dest)
        steady_build(dest)
        return
    cache = source or expansion_cache(say)
    log = cache_dir() / "tree.log"
    if dest.exists() and any(dest.iterdir()):
        raise SetupError(f"{dest} is not empty")
    git(["clone", "-q", str(cache), str(dest)], None, log, "copying the expansion")
    if not plain:
        _apply_packs(dest, log)
    steady_build(dest)


def steady_build(tree: Path) -> None:
    """The engine's makefile runs `mapjson groups` several times at once, and each rewrites heal_locations.json while the others (and jsonproc) read
    it: now and then a build failed on half a file, or went on with an empty one. So its files come into being whole, by another name first."""
    f = tree / "tools/mapjson/mapjson.cpp"
    old = "    ofstream out_file(filepath, std::ofstream::binary);\n"
    t = f.read_text() if f.is_file() else ""
    if t.count(old) != 1 or t.count("    out_file << text;\n\n    out_file.close();\n") != 1:
        return
    t = t.replace(old, "    string part = filepath + \".\" + std::to_string(std::random_device{}()) + \".part\";\n    ofstream out_file(part, std::ofstream::binary);\n")
    t = t.replace("    out_file << text;\n\n    out_file.close();\n", """    out_file << text;

    out_file.close();
    if (std::rename(part.c_str(), filepath.c_str()) != 0) {     // where one may not go over another
        std::remove(filepath.c_str());
        if (std::rename(part.c_str(), filepath.c_str()) != 0)
            FATAL_ERROR("Cannot write file %s.\\n", filepath.c_str());
    }
""")
    f.write_text("#include <cstdio>\n#include <random>\n" + t)


# ---------------------------------------------------------------------------------------------------------------- pokefirered

EMERALD_SHA1 = "f3ae088181bf583e55daf962a92bb46f4f1d07b7"


def vanilla_names(game: bytes, rev: int) -> tuple[str, str]:
    """(make target, file stem) of the pokefirered build for this game and revision."""
    target = VANILLA_TARGETS.get((game, rev))
    if not target:
        raise SetupError(f"no vanilla build is known for {game.decode()} revision {rev}")
    stem = ("pokeleafgreen" if game == b"BPGE" else "pokefirered") + (f"_rev{rev}" if rev else "")
    return target, stem


def ensure_pokeemerald(say=print) -> Path:
    """The vanilla pokeemerald source (no build): the save converter reads Emerald's save structs from its headers."""
    root = cache_dir() / "pokeemerald"
    if not (root / "include" / "global.h").is_file():
        say("      cloning pret/pokeemerald (once, for the save layout)")
        shutil.rmtree(root, ignore_errors=True)
        git(["clone", "-q", "--depth", "1", POKEEMERALD_URL, str(root)], None, cache_dir() / "logs" / "pokeemerald-clone.log", "cloning pret/pokeemerald")
    return root


def _agbcc(root: Path, say=print) -> None:
    """The compiler the original games were made with, put into a pret checkout."""
    logs = cache_dir() / "logs"
    if not (root / "tools" / "agbcc" / "bin" / "agbcc").is_file():
        say("      building agbcc, the compiler this source needs to match retail (a minute or two, once)")
        agb = cache_dir() / "agbcc"
        if not (agb / "build.sh").is_file():
            shutil.rmtree(agb, ignore_errors=True)
            git(["clone", "-q", "--depth", "1", AGBCC_URL, str(agb)], None, logs / "agbcc-clone.log", "cloning pret/agbcc")
        for step in (["sh", "build.sh"], ["sh", "install.sh", str(root)]):
            if run_logged(step, agb, logs / f"agbcc-{step[1]}.log", f"agbcc {step[1]}", say):
                raise SetupError(f"agbcc {step[1]} failed. See {logs / ('agbcc-' + step[1] + '.log')}. It needs gcc and make.")


def ensure_emerald(say=print, jobs: int | None = None) -> tuple[Path, Path]:
    """(clean Emerald, linker map) built from pret/pokeemerald with agbcc, kept in the cache; checked against the retail checksum."""
    root = cache_dir() / "pokeemerald"
    rom, mp = root / "pokeemerald.gba", root / "pokeemerald.map"
    if (root / ".upc-built").is_file() and rom.is_file() and mp.is_file():
        return rom, mp
    ensure_pokeemerald(say)
    _agbcc(root, say)
    say("      building the clean Emerald ROM with agbcc (a few minutes, once)")
    log = cache_dir() / "logs" / "pokeemerald.log"
    if run_logged(["make", f"-j{jobs or os.cpu_count() or 2}"], root, log, "pokeemerald", say):
        raise SetupError(f"building pokeemerald failed: {_error_lines(log)}. See {log}")
    import hashlib
    if hashlib.sha1(rom.read_bytes()).hexdigest() != EMERALD_SHA1:
        raise SetupError("the pokeemerald that was built does not match retail Emerald. It cannot serve as a base.")
    (root / ".upc-built").write_text("ok")
    return rom, mp


def ensure_emerald_modern(say=print, jobs: int | None = None) -> tuple[Path, Path]:
    """(elf, ROM) of pret/pokeemerald built with today's GCC, as many hacks are; kept in the cache. Linked with -q: the ELF says where addresses stand."""
    root = cache_dir() / "pokeemerald-modern"
    rom, elf = root / "pokeemerald_modern.gba", root / "pokeemerald_modern.elf"
    if (root / ".upc-built").is_file() and rom.is_file() and elf.is_file():
        return elf, rom
    ensure_pokeemerald(say)
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(cache_dir() / "pokeemerald", root, symlinks=True)
    (root / ".upc-built").unlink(missing_ok=True)
    say("      building the clean Emerald with a newer compiler (a few minutes, once)")
    log = cache_dir() / "logs" / "pokeemerald-modern.log"
    if run_logged(["make", "modern", f"-j{jobs or os.cpu_count() or 2}", "LDFLAGS=-q -Map ../../pokeemerald_modern.map"], root, log, "pokeemerald", say):
        raise SetupError(f"building pokeemerald failed: {_error_lines(log)}. See {log}")
    (root / ".upc-built").write_text("ok")
    return elf, rom


POKERUBY_URL = "https://github.com/pret/pokeruby.git"


def ensure_ruby(stem: str, say=print, jobs: int | None = None) -> tuple[Path, Path]:
    """(clean Ruby or Sapphire, linker map) of one revision, built from pret/pokeruby and kept in the cache; the source's own checksums say it is right."""
    root = cache_dir() / "pokeruby"
    rom, mp, log = root / f"{stem}.gba", root / f"{stem}.map", cache_dir() / "logs" / f"{stem}.log"
    if (root / f".upc-built-{stem}").is_file() and rom.is_file() and mp.is_file():
        return rom, mp
    if not (root / "include" / "global.h").is_file():
        say("      cloning pret/pokeruby (once)")
        shutil.rmtree(root, ignore_errors=True)
        git(["clone", "-q", "--depth", "1", POKERUBY_URL, str(root)], None, cache_dir() / "logs" / "pokeruby-clone.log", "cloning pret/pokeruby")
    _agbcc(root, say)
    say(f"      building the clean {'Sapphire' if 'sapphire' in stem else 'Ruby'} ROM with agbcc (a few minutes, once)")
    j = f"-j{jobs or os.cpu_count() or 2}"
    if run_logged(["make", "tools", j], root, log, "pokeruby's tools", say) or run_logged(["make", stem.removeprefix("poke"), j], root, log, stem, say):
        raise SetupError(f"building pokeruby failed: {_error_lines(log)}. See {log}")
    import hashlib
    if (root / f"{stem.removeprefix('poke')}.sha1").read_text().split()[0] != hashlib.sha1(rom.read_bytes()).hexdigest():
        raise SetupError(f"the {stem} that was built does not match retail. It cannot serve as a base.")
    (root / f".upc-built-{stem}").write_text("ok")
    return rom, mp


def ensure_generated(tree: Path, say=print) -> None:
    """The headers a build generates (map_groups.h and friends), made without building the ROM, so the structs can be read."""
    tree = Path(tree)
    if (tree / "include/constants/map_groups.h").is_file():
        return
    logs = cache_dir() / "logs"
    j = f"-j{os.cpu_count() or 2}"
    say("      making the map headers the save layout needs (a minute or two)")
    for step in (["make", "tools", j], ["make", "generated", j]):
        if run_logged(step, tree, logs / f"generated-{step[1]}.log", f"make {step[1]}", say):
            raise SetupError(f"make {step[1]} failed. See {logs / ('generated-' + step[1] + '.log')}")


def ensure_vanilla(game: bytes, rev: int, say=print, jobs: int | None = None) -> tuple[Path, Path]:
    """(vanilla ROM, linker map) built from pret/pokefirered with agbcc, kept in the cache. The build must match the
    checksum the repo ships, so the base is the real retail ROM."""
    target, stem = vanilla_names(game, rev)
    root = cache_dir() / "pokefirered"
    done = root / f".upc-built-{target}"
    rom, mp = root / f"{stem}.gba", root / f"{stem}.map"
    if done.is_file() and rom.is_file() and mp.is_file():
        return rom, mp
    logs = cache_dir() / "logs"
    if not (root / "Makefile").is_file():
        say("      cloning pret/pokefirered (once)")
        shutil.rmtree(root, ignore_errors=True)
        git(["clone", "-q", "--depth", "1", POKEFIRERED_URL, str(root)], None, logs / "pokefirered-clone.log", "cloning pret/pokefirered")
    _agbcc(root, say)
    say(f"      building the vanilla {target} ROM with agbcc (a few minutes, once)")
    j = str(jobs or os.cpu_count() or 2)
    log = logs / f"pokefirered-{target}.log"
    if run_logged(["make", target, f"-j{j}"], root, log, f"pokefirered {target}", say):
        raise SetupError(f"building pokefirered {target} failed: {_error_lines(log)}. See {log}")
    if not rom.is_file() or not mp.is_file():
        raise SetupError(f"pokefirered built but {rom.name} or {mp.name} is missing in {root}")
    sums = root / f"{target}.sha1"
    if sums.is_file():
        import hashlib
        want = sums.read_text().split()[0].lower()
        if hashlib.sha1(rom.read_bytes()).hexdigest() != want:
            raise SetupError(f"the vanilla {rom.name} does not match retail ({sums.name}). It cannot serve as a base.")
    done.write_text("ok")
    return rom, mp


def _error_lines(log: Path, n: int = 4) -> str:
    try:
        lines = [ln for ln in log.read_text(errors="replace").splitlines() if re.search(r"error|Error|not found|No such", ln)]
    except OSError:
        return "no log"
    return " | ".join(ln.strip() for ln in lines[:n]) or "see the log"
