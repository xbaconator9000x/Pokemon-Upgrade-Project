"""`upc port ROM TREE`: export everything, resolve the hand-resolved changes when it can, then say how to build.

It only chains `upc export --all` and `upc resolve`. All inputs are checked before anything is written to the tree.
The long output of both steps goes to log files and a short summary goes to the terminal.
"""

from __future__ import annotations

import contextlib
import io
import json
import shlex
import sys
from pathlib import Path

from . import resolve
from .rom import Rom, RomError

TREE_MARKER = "include/constants/opponents_frlg.h"


class PortError(Exception):
    """Something the user gave us is wrong. Raised before the tree is touched."""


def map_name(rom: Rom) -> str:
    """The linker map a matching pret/pokefirered build of this game and revision produces."""
    stem = "pokeleafgreen" if rom.game_code == "BPGE" else "pokefirered"
    return stem + (f"_rev{rom.revision}" if rom.revision else "") + ".map"


def build_target(rom: Rom) -> str:
    """The expansion's make target for this game: a LeafGreen ROM must build `make leafgreen` or the result is a FireRed game
    (its title, version text and version exclusive data are FireRed's)."""
    return "leafgreen" if rom.game_code == "BPGE" else "firered"


def _load(path: str, what: str) -> Rom:
    p = Path(path)
    if not p.is_file():
        raise PortError(f"{what} not found: {path}")
    try:
        rom = Rom.load(p)
    except (RomError, OSError) as e:
        raise PortError(f"cannot read {what} {path}: {e}") from e
    if not rom.is_firered_family:
        raise PortError(f"{what} {path} has game code {rom.game_code!r}. Only FireRed (BPRE) and LeafGreen (BPGE) work.")
    return rom


def plan(rom_path: str, tree: str, base: str | None = None, map_file: str | None = None, decomp: str | None = None) -> dict:
    """Check the inputs and work out the defaults. `resolve` in the result says whether the second step can run."""
    rom = _load(rom_path, "ROM")
    t = Path(tree)
    if not t.is_dir():
        raise PortError(f"expansion folder not found: {tree}. See the quick start in README.md for how to get it.")
    if not (t / TREE_MARKER).is_file():
        raise PortError(f"{tree} does not look like a pokeemerald-expansion checkout with FireRed mode ({TREE_MARKER} is missing)")
    if decomp:
        d = Path(decomp)
        if not d.is_dir():
            raise PortError(f"--decomp folder not found: {decomp}")
        name = map_name(rom)
        if not map_file:
            if not (d / name).is_file():
                raise PortError(f"{d / name} not found. Build that version of pokefirered first, or point at its linker map with --map.")
            map_file = str(d / name)
        built = (d / name).with_suffix(".gba")
        if not base and built.is_file():
            base = str(built)
        if not base:
            raise PortError(f"--decomp has no {built.name}: give the vanilla ROM with --base")
    if map_file:
        if not Path(map_file).is_file():
            raise PortError(f"linker map not found: {map_file}")
        if not base:
            raise PortError("--map needs --base: the vanilla ROM that the map was built with")
    if base:
        b = _load(base, "base ROM")
        wrong = resolve.base_mismatch(rom.data, b.data)
        if wrong:
            raise PortError(wrong)
    return {"rom": rom_path, "tree": tree, "base": base, "map": map_file, "decomp": decomp, "resolve": bool(base and map_file)}


def _run(argv: list[str], log: Path) -> tuple[int, str]:
    """Run another upc command, keeping its standard output in `log`."""
    from . import cli
    out = io.StringIO()
    try:
        with contextlib.redirect_stdout(out):
            code = cli.main(argv)
    except Exception as e:  # noqa: BLE001 - turned into a readable message
        code = 1
        print(f"error: {argv[0]} stopped: {type(e).__name__}: {e}", file=sys.stderr)
    log.write_text(out.getvalue())
    return code, out.getvalue()


def export_summary(report: dict) -> tuple[list[str], list[str]]:
    """(steps that failed, kinds of trainer values that could not be mapped)."""
    failed = [f"{k}: {v['failed']}" for k, v in report.items() if isinstance(v, dict) and "failed" in v]
    unmapped = [k for k in report.get("trainers", {}) if k.startswith(("unknown_", "unmapped_"))]
    return failed, unmapped


def run(rom: str, tree: str, base: str | None = None, map_file: str | None = None, decomp: str | None = None,
        reports: str | None = None) -> int:
    try:
        p = plan(rom, tree, base, map_file, decomp)
        out = Path(reports) if reports else Path("upc-reports") / Path(rom).stem
        try:
            out.mkdir(parents=True, exist_ok=True)
        except OSError as e:
            raise PortError(f"cannot create the report folder {out}: {e}") from e
    except PortError as e:
        print(f"error: {e}", file=sys.stderr)
        print("Nothing was written to the expansion.", file=sys.stderr)
        return 2
    steps = 3
    print(f"[1/{steps}] export: everything into {tree} (this can take a while)")
    argv = ["export", rom, tree, "--all", "--report", str(out / "export.json")]
    if p["base"]:
        argv += ["--base", p["base"]]
    else:
        print("      no --base, so songs and cries the hack edited in place cannot be detected (added songs still carry)")
    (out / "export.json").unlink(missing_ok=True)  # never summarise an earlier run
    code, _ = _run(argv, out / "export.log")
    status = 0
    if not (out / "export.json").is_file():
        print(f"error: export did not finish, so resolve was not run. The tree may be partly written. See {out / 'export.log'}", file=sys.stderr)
        return code or 1
    failed, unmapped = export_summary(json.loads((out / "export.json").read_text()))
    for f in failed:
        print(f"      FAILED {f}")
        status = 1
    if unmapped:
        print(f"      some trainer values have no match in the expansion: {', '.join(sorted(unmapped))}")
    print(f"      {'finished with failed steps' if failed else 'done'}, full report in {out / 'export.json'}")

    if p["resolve"]:
        print(f"[2/{steps}] resolve: title screen, interface graphics, new game changes and text")
        argv = ["resolve", rom, tree, "--base", p["base"], "--map", p["map"], "--report", str(out / "resolve.json")]
        if p["decomp"]:
            argv += ["--decomp", p["decomp"]]
        code, text = _run(argv, out / "resolve.log")
        for line in text.splitlines():
            if not (line.startswith("interface: ") and (" from " in line or "left alone: " in line)):
                print(f"      {line}")
        if code or "could not apply" in text:
            print(f"      resolve had problems, see {out / 'resolve.log'}")
            status = 1
    else:
        print(f"[2/{steps}] resolve: SKIPPED, so title screen, interface graphics, new game changes and rewritten engine text are not carried.")
        print("      To include them add --decomp /path/to/pokefirered (a built checkout), or --base vanilla.gba --map pokefirered.map")

    print(f"[3/{steps}] build it yourself:")
    target = build_target(Rom.load(rom))
    print(f"      cd {shlex.quote(tree)} && make {target} -j4")
    print(f"      the ROM comes out as poke{target}.gba in that folder")
    print(f"      for a copy to play, add RELEASE=1 (make {target} RELEASE=1 -j4; the ROM is poke{target}-release.gba). The default build is a developer build that")
    print("      stops on a blue error screen when a script does something the old engine quietly ignored; Start continues it, RELEASE=1 skips it")
    if status:
        print("Finished with problems (listed above). The build may be missing that content.")
    return status
