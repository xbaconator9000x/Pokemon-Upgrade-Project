"""`upc port ROM TREE`: export everything, resolve the hand-resolved changes when it can, then say how to build.

It only chains `upc export --all` and `upc resolve`. All inputs are checked before anything is written to the tree.
The long output of both steps goes to log files and a short summary goes to the terminal.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shlex
import shutil
import sys
import time
from pathlib import Path

from . import resolve
from .build_plan import EMERALD, LEAFGREEN
from .rom import Rom, RomError

TREE_MARKER = "include/constants/opponents_frlg.h"
MIN_FREE = 2_000_000_000   # bytes: the tree (0.3 GB), its build (0.6 GB) and the cache (0.6 GB)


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


def _load(path: str, what: str, emerald: bool = False) -> Rom:
    p = Path(path)
    if not p.is_file():
        raise PortError(f"{what} not found: {path}")
    try:
        rom = Rom.load(p)
    except (RomError, OSError) as e:
        raise PortError(f"cannot read {what} {path}: {e}") from e
    if not rom.is_firered_family and not (emerald and rom.is_rse_family):
        raise PortError(f"{what} {path} has game code {rom.game_code!r}. Only FireRed (BPRE) and LeafGreen (BPGE) work.")
    return rom


def plan(rom_path: str, tree: str, base: str | None = None, map_file: str | None = None, decomp: str | None = None) -> dict:
    """Check the inputs and work out the defaults. `resolve` in the result says whether the second step can run."""
    rom = _load(rom_path, "ROM")
    t = Path(tree)
    if not t.is_dir():
        raise PortError(f"expansion folder not found: {tree}. See docs/COMMAND_LINE.md for how to get it.")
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


ON_OUTPUT = None        # the app sets it to follow the work: (command, what it just wrote)


class _Kept(io.StringIO):
    def __init__(self, command: str):
        super().__init__()
        self.command = command

    def write(self, s: str) -> int:
        if ON_OUTPUT:
            ON_OUTPUT(self.command, s)
        return super().write(s)


def _run(argv: list[str], log: Path) -> tuple[int, str]:
    """Run another upc command, keeping its standard output in `log`."""
    from . import cli
    out = _Kept(argv[0])
    try:
        with contextlib.redirect_stdout(out):
            code = cli.main(argv)
    except Exception as e:  # noqa: BLE001 - turned into a readable message
        code = 1
        print(f"error: {argv[0]} stopped: {type(e).__name__}: {e}", file=sys.stderr)
    log.write_text(out.getvalue())
    return code, out.getvalue()


def find_key(report, key: str):
    """The value under this key, however deep in the report's dictionaries."""
    if isinstance(report, dict):
        if key in report:
            return report[key]
        for v in report.values():
            if (r := find_key(v, key)) is not None:
                return r
    return None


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
    report = json.loads((out / "export.json").read_text())
    failed, unmapped = export_summary(report)
    for f in failed:
        print(f"      FAILED {f}")
        status = 1
    if unmapped:
        print(f"      some trainer values have no match in the expansion: {', '.join(sorted(unmapped))}")
    if own := find_key(report, "commands_of_its_own"):
        print(f"      script commands this hack has code of its own for, carried as FireRed's: {', '.join(f'{k} ({n} uses)' for k, n in own.items())}")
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
        if code or "could not apply" in text or "difficulty: failed" in text:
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


# ---------------------------------------------------------------------------------------------------------------- the whole job

LABELS = [  # (report key, what it is), in the order they are shown
    ("maps", "maps written"), ("trainers", "trainers written"), ("species", "species data changes"),
    ("moves", "move changes"), ("items", "items with the game’s own prices and data"), ("move_effects", "move effect changes"),
    ("level_up", "level-up move lists changed"), ("egg_moves", "egg move lists changed"), ("tmhm_moves", "TM and HM list changes"), ("tm_prices", "TM prices changed"),
    ("teachables", "TM, HM and tutor compatibility changes"), ("evolutions", "evolution changes"), ("encounters", "wild encounter tables changed"),
    ("species_text", "species text changes"), ("moves_text", "move text changes"), ("items_text", "item text changes"),
    ("abilities_text", "ability text changes"), ("classes", "trainer class changes"), ("mapsec_names", "map section name changes"),
    ("graphics", "species pictures changed"), ("trainer_graphics", "trainer pictures changed"), ("item_graphics", "item icons changed"),
    ("trainer_back_pictures", "trainer back pictures changed"), ("object_graphics", "overworld sprites changed"),
    ("type_chart", "type chart entries changed"), ("type_names", "type names changed"),
    ("pictures", "pictures of the menus, people and trainers changed"), ("strings", "texts of the menus and battles changed"), ("region_map", "places on the region map changed"),
    ("heal_locations", "places to wake up changed"), ("new_game", "changes to how a new game starts"), ("trades", "trades changed"),
]


def _count(key: str, v: dict) -> int:
    if key == "maps":
        return int(v.get("maps_written") or (v.get("difference_counts") or {}).get("maps") or 0)
    if key == "trainers":
        return int(v.get("trainers_written") or v.get("changed_count") or 0)
    if key == "type_chart":
        return len(v.get("changed") or [])
    if key == "type_names":
        return len(v.get("changed") or [])
    dc = v.get("difference_counts")
    if isinstance(dc, dict):
        return sum(x for x in dc.values() if isinstance(x, int))
    d = v.get("differences")
    return sum(len(x) if hasattr(x, "__len__") else 1 for x in d.values()) if isinstance(d, dict) else 0


def carried_lines(report: dict) -> list[str]:
    out = []
    for key, label in LABELS:
        v = report.get(key)
        if isinstance(v, dict) and "failed" not in v:
            n = _count(key, v)
            if n:
                out.append(f"{n} {label}")
    m = report.get("maps") or {}
    nm = (m.get("new_maps") or {}).get("new_maps") if isinstance(m.get("new_maps"), dict) else 0
    if nm:
        out.append(f"{nm} new maps your hack added")
    dc = m.get("difference_counts") or {}                   # an Emerald port
    out += [f"{dc[k]} {w}" for k, w in (("new_maps", "new maps your hack added"), ("layouts", "map layouts changed"), ("new_layouts", "new map layouts"), ("tilesets", "tilesets changed")) if dc.get(k)]
    dc = (report.get("scripts") or {}).get("difference_counts") or {}
    out += [f"{n} {w}" for w, n in dc.items() if n]
    mu = report.get("music") or {}
    if mu.get("new") or mu.get("edited"):
        out.append(f"music: {len(mu.get('new') or [])} songs added, {len(mu.get('edited') or [])} edited")
    cr = report.get("cries") or {}
    if cr.get("changed"):
        out.append(f"{len(cr['changed'])} cries")
    so = report.get("shiny_odds") or {}
    if so.get("difference_counts"):
        out.append(f"shiny odds changed ({so.get('odds')})")
    sp = report.get("species_pruned") or {}
    if sp.get("disabled"):
        out.append(f"(switched off {sp['species_disabled']} species the hack has no family for, to make room)")
    if own := _new_species(report):
        out.append(f"{len(own)} Pokémon and forms of your hack's own: {_some(list(dict.fromkeys(own.values())))}")
    return out


def _some(names: list[str], most: int = 8) -> str:
    return ", ".join(names[:most]) + (f" and {len(names) - most} more" if len(names) > most else "")


def _new_species(report: dict) -> dict[str, str]:
    """{number in the hack: name} of the Pokemon and forms that were added to the engine."""
    new = (report.get("new_entries") or {}).get("species") or {}
    return {k.split()[0]: k.split(" ", 1)[1].title() for k in new if " " in k} if isinstance(new, dict) else {}


def not_carried_lines(report: dict, resolved: bool, built_ok: bool | None = None) -> list[str]:
    out = []
    def n(*path) -> int:
        v: object = report
        for p in path:
            v = v.get(p) if isinstance(v, dict) else None
        return len(v) if isinstance(v, (list, dict)) else int(v or 0)
    sc = (report.get("maps") or {}).get("scripts") or {}
    lost = sc.get("commands_left_out") or {}
    if lost.get("count"):
        out.append(f"{lost['count']} script command{'s' if lost['count'] > 1 else ''} the new engine has nothing for: {_some(lost['names'])}")
    missing = [x for x in (report.get("species_names") or {}).get("unmatched") or [] if x.split()[0] not in _new_species(report) and "bad egg" not in x.lower()]
    if missing:
        out.append(f"{len(missing)} of your hack's Pokémon with no match in the new engine: {_some([x.split(' ', 1)[1].split(' (')[0].title() for x in missing])}")
    kept = (report.get("scripts") or {}).get("kept") or []
    if kept:
        out.append(f"{len(kept)} scripts that work through code of the hack's own: the original's stay ({', '.join(k.split(':')[0] for k in kept[:4])}{' ...' if len(kept) > 4 else ''})")
    own = sum(((report.get("scripts") or {}).get("own_code") or {}).values())
    if own:
        out.append(f"{own} calls of the hack's own routines in its scripts")
    left = (report.get("left_behind") or {}).get("tables") or []
    if left:
        out.append("changed, but not carried yet: " + ", ".join(x.split(" (")[0] for x in left))
    um = sum(n(k, "unmapped") for k in ("level_up", "egg_moves", "teachables", "encounters", "evolutions"))
    if um:
        out.append(f"{um} moves, species or encounters that could not be matched (see the export report)")
    if n("move_effects", "unmapped_effects"):
        moves = [m.removeprefix("MOVE_").replace("_", " ").title() for v in report["move_effects"]["unmapped_effects"].values() for m in v]
        out.append(f"{len(moves)} move{'s' if len(moves) != 1 else ''} the hack changed that work{'' if len(moves) != 1 else 's'} the new engine's way: {_some(moves)}")
    bad = n("trainers", "bad_party_entries")
    if bad:
        out.append(f"{bad} broken Pokémon in trainers' teams left out, with no species or a level over 100")
    cr = report.get("cries") or {}
    if cr.get("left_out"):
        out.append("your hack's cries (they would not fit in 32 MB, so the expansion's stay)")
    if not resolved:
        out.append("title screen, interface graphics, new game changes and rewritten engine text (the resolve step did not finish: see resolve.log in the reports folder)")
    out.append("custom code: new battle mechanics, engine features, inserted routines. See docs/limits.md and docs/gaps.md")
    return out


_GAP = re.compile("unma|left_out|unknown|missing|bad_|skipped|error|fail|not_located|own_code|as_bytes|issue|^kept$", re.I)
_USUAL = re.compile("no avatar override|no scripted moveset|as in FireRed|no such battles|no custom battle music|own team builder|no counterpart in the expansion$", re.I)


def gaps(*reports: dict) -> list[dict]:
    """What the reports say had no match, was skipped or went wrong, for the report a tester sends: {what, count, which}."""
    out = []

    def look(where: str, v: dict) -> None:
        for k, x in v.items():
            if _GAP.search(str(k)) and x:
                things = x if isinstance(x, list) else x["sample"] if isinstance(x, dict) and isinstance(x.get("sample"), list) else [f"{a}: {b}" for a, b in x.items()] if isinstance(x, dict) else [x]
                things = [t if isinstance(t, str) else json.dumps(t, ensure_ascii=False) for t in things]
                things = [t for t in things if not _USUAL.search(t) and t not in ("count: 0", "names: []")]
                if things:
                    count = x["count"] if isinstance(x, dict) and isinstance(x.get("count"), int) else x if isinstance(x, int) and not isinstance(x, bool) else len(things)
                    which = "" if isinstance(x, int) else ", ".join(things)
                    out.append({"what": f"{where} {k}".strip().replace("_", " "), "count": count, "which": which if len(which) <= 360 else which[:360].rsplit(", ", 1)[0] + " ..."})
            elif isinstance(x, dict) and len(x) < 200:
                look(f"{where} {k}".strip(), x)
    for r in reports:
        look("", r)
    return out


MAKE = {b"BPRE": "firered", b"BPGE": "leafgreen", b"BPEE": "emerald", b"AXVE": "emerald", b"AXPE": "emerald"}
HAS_ENGINE = ("{} was made with {} and has the engine already, so there is nothing to convert. "
              "`upc rules GAME.gba NEW.gba` puts Heart and Soul's play rules into it.")


def compiled_anew(hack: bytes, base: bytes) -> bool:
    """Does the ROM have the original's code where the original has it? One that was compiled again does not, whatever its header says."""
    spots = range(0x1000, 0x1C0000, 0x400)
    return sum(hack[o:o + 32] == base[o:o + 32] for o in spots) < 0.5 * len(spots)


def real_size(path: Path) -> int:
    """The last byte that is not 0xFF: what the game really uses of the 32 MB."""
    d = path.read_bytes().rstrip(b"\xff")
    return len(d)


def _fail(msg: str, code: int) -> int:
    print(f"error: {msg}", file=sys.stderr)
    return code


def write_save_converter(rom: str, tree: Path, map_file: str | None, decomp: str | None = None) -> bool:
    """Write <tree>/save-converter (the script and numbering tables). Needs a built tree (the map constants are generated by the
    build) and the vanilla pokefirered source next to the linker map."""
    from . import savecv, savemap
    try:
        mf = Path(map_file) if map_file else None
        source = Path(decomp) if decomp else mf.parent if mf else None
        if not (mf and (source / "include").is_dir()):
            print("      save converter skipped: needs the vanilla pokefirered source (--decomp) to read the old save layout")
            return False
        sc = Path(tree) / "save-converter"
        sc.mkdir(exist_ok=True)
        m = savemap.build(_load(rom, "ROM"), Path(tree), source, map_file=mf)
        (sc / "map.json").write_text(json.dumps(m))
        shutil.copy(savecv.__file__, sc / "convert_save.py")
        (sc / "README.txt").write_text(savemap.README)
        print(f"      save converter: {sc} (python3 convert_save.py OLD.sav NEW.sav)")
        return True
    except Exception as e:  # never stops a port
        print(f"      save converter skipped: {e}")
        return False


def run_easy(rom: str, out_dir: str, base: str | None = None, map_file: str | None = None, decomp: str | None = None,
             reports: str | None = None, no_build: bool = False, dev: bool = False, keep_cries: bool = False,
             keep_all_species: bool = False, look: str = 'auto', include_gens: str = '', include_forms: str = '', include_species: str = '', expansion: str | None = None, jobs: int | None = None, hard_roster: str = '', difficulty: str = 'menu', hard_generate: bool | str = False, native_results: str = '', modernise: bool = False, keep_intro: bool = False, keep: tuple = (), shiny_odds: int = 16,
             choices: dict | None = None, switches: dict | None = None) -> int:
    """`upc port ROM OUT_DIR`: detect, make the tree, get the vanilla base, export, resolve, build, summarise."""
    from . import envsetup as es
    from . import options as _options
    if choices:                                              # what options.py lists; an argument of its own wins over nothing here, the caller mixes them
        try:
            given = _options.port_arguments(choices)
        except _options.OptionError as e:
            return _fail(str(e), 2)
        rest = {k: v for k, v in _options.check(choices).items() if _options.OPTIONS[k].get("choices") and any("set" in c for c in _options.OPTIONS[k]["choices"])}
        args = dict(keep_cries=keep_cries, keep_all_species=keep_all_species, look=look, include_gens=include_gens, include_forms=include_forms, include_species=include_species,
                    hard_generate=hard_generate, modernise=modernise, keep_intro=keep_intro, shiny_odds=shiny_odds)
        args.update(given)
        if given or len(rest) != len(choices):
            return run_easy(rom, out_dir, base, map_file, decomp, reports, no_build=no_build, dev=dev, expansion=expansion, jobs=jobs, hard_roster=hard_roster,
                            difficulty=difficulty, native_results=native_results, keep=keep, choices=rest, switches=switches, **args)
    t0 = time.time()
    steps = 5 if no_build else 6
    # 1. the ROM
    print(f"[1/{steps}] checking the ROM")
    p = Path(rom)
    if not p.is_file():
        return _fail(f"ROM not found: {rom}", 2)
    ext = p.suffix.lower()
    if ext == ".zip":
        return _fail(f"{rom} is a zip. Unzip it first and give me the .gba inside.", 2)
    if ext in (".bps", ".ips", ".ups"):
        return _fail(f"{rom} is a patch, not a ROM. Apply it to the clean ROM it was made for first, then give me the .gba.", 2)
    try:
        r = Rom.load(p)
    except (RomError, OSError) as e:
        return _fail(f"cannot read {rom} as a GBA ROM: {e}", 2)
    # a game compiled from source may have a game code of its own; what it was compiled from stands in its header
    own_code = {"Emerald": "BPEE", "FireRed": "BPRE", "LeafGreen": "BPGE"}.get(r.source_built or "") if r.game_code not in ("BPRE", "BPGE", "BPEE", "AXVE", "AXPE") else None
    code, revision = own_code or r.game_code, r.revision if not own_code or r.revision == 1 and own_code != "BPEE" else 0
    emerald = code in ("BPEE", "AXVE", "AXPE")   # Emerald's side of the engine, which Ruby and Sapphire games move into too
    from . import ruby
    rs = ruby.is_ruby(r)
    if rs and (r.game_code, r.revision) not in ruby.STEMS:
        return _fail(f"{rom}: there is no {'Ruby' if r.game_code == 'AXVE' else 'Sapphire'} of revision {r.revision}. Revisions 0, 1 and 2 are supported.", 2)
    from . import graft
    made_with = graft.takes(r.data)
    if made_with:
        if graft.version(r.data):
            return _fail(HAS_ENGINE.format(rom, made_with), 2)
        return _fail(f"{rom} has {made_with}, and moving it to another would throw away what its author built. `upc rules GAME.gba NEW.gba` puts Heart and Soul's play rules into it and leaves the rest alone.", 2)
    told = None                                  # about a game compiled from source
    if code not in ("BPRE", "BPGE") and not emerald:
        return _fail(f"{rom} has game code {r.game_code!r}, which is not FireRed (BPRE), LeafGreen (BPGE), Ruby (AXVE), Sapphire (AXPE) or Emerald (BPEE). That is the only thing the tool supports.", 2)
    game = code.encode()
    try:
        target_v, stem = (ruby.STEMS[(r.game_code, r.revision)],) * 2 if rs else ("emerald", "pokeemerald") if emerald else es.vanilla_names(game, revision)
    except es.SetupError as e:
        return _fail(f"{e}. Revisions 0 and 1 of FireRed and LeafGreen are supported.", 2)
    name = {"BPRE": "FireRed", "BPGE": "LeafGreen", "BPEE": "Emerald", "AXVE": "Ruby", "AXPE": "Sapphire"}[game.decode()]
    print(f"      {name} revision {revision} ({target_v})")

    out = Path(out_dir)
    existing = (out / TREE_MARKER).is_file()
    if out.exists() and not out.is_dir():
        return _fail(f"{out_dir} exists and is not a folder", 2)
    if out.is_dir() and not existing and any(out.iterdir()):
        return _fail(f"{out_dir} is not empty and is not an expansion tree. Give me a new or empty folder.", 2)
    if base:
        try:
            b = _load(base, "base ROM", emerald)
        except PortError as e:
            return _fail(str(e), 2)
        wrong = None if own_code else resolve.base_mismatch(r.data, b.data)
        if wrong:
            return _fail(wrong, 2)

    # tools: the build needs them, and so does making a vanilla base
    need_vanilla = not (base and map_file) and not decomp
    if (not no_build) or need_vanilla:
        bad = es.missing()
        if bad:
            print(f"error: missing build tools: {', '.join(c.name for c in bad)}", file=sys.stderr)
            print(es.install_help(), file=sys.stderr)
            print("Run `upc check-env` to see them all. Use --no-build to export without building.", file=sys.stderr)
            return 3

    probe = out
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free
    if not existing and free < MIN_FREE:
        return _fail(f"only {free / 1e9:.1f} GB free where {out_dir} would go. The tree, the build and the cache need about 2 GB. Free some space or choose another folder.", 3)

    rep = Path(reports) if reports else out / "upc-reports"
    # 2. the tree
    try:
        if existing:
            print(f"[2/{steps}] using the expansion already in {out_dir}")
        else:
            print(f"[2/{steps}] making the expansion tree in {out_dir}")
            fresh = not out.exists()
            try:
                es.make_tree(out, plain=emerald, source=Path(expansion) if expansion else None, say=print)
            except es.SetupError:
                if fresh or not any(out.iterdir()):   # never leave a half made tree that the next run would refuse
                    shutil.rmtree(out, ignore_errors=True)
                raise
        rep.mkdir(parents=True, exist_ok=True)
        if emerald != (out / EMERALD).exists():
            if existing:
                return _fail(f"{out_dir} holds the port of a {'FireRed or LeafGreen' if emerald else 'Emerald'} game. Choose another folder.", 2)
            (out / EMERALD).write_text("This is the port of an Emerald game (upc).\n")
        if game == b"BPGE":
            (out / LEAFGREEN).write_text("This is the port of a LeafGreen game (upc).\n")
        # 3. the vanilla base
        print(f"[3/{steps}] vanilla {name} base (for songs, cries and the resolve step)")
        if emerald:
            if not (base and map_file):
                vrom, vmap = es.ensure_ruby(stem, say=print, jobs=jobs) if rs else es.ensure_emerald(say=print, jobs=jobs)
                base, map_file = base or str(vrom), map_file or str(vmap)
            decomp = decomp or str(Path(map_file).parent)
        elif decomp:
            pl = plan(rom, str(out), base, map_file, decomp)
            base, map_file = pl["base"], pl["map"]
        elif not (base and map_file):
            vrom, vmap = es.ensure_vanilla(game, revision, say=print, jobs=jobs)
            base = base or str(vrom)
            map_file = map_file or str(vmap)
            decomp = decomp or str(vrom.parent)
        if compiled_anew(r.data, Path(base).read_bytes()):
            from . import source_game
            print(f"      it was compiled from {name}'s source: finding everything in it")
            try:
                rom, told = source_game.prepare(r, Path(base), rep / "source", say=print)
            except source_game.NotFromSource as e:
                return _fail(f"{rom} was compiled from {name}'s source code, and it can't be upgraded yet: {e}.", 2)
            r = Rom.load(Path(rom))
            print(f"      brought into the original's layout ({told['routines']:.0%} of the original's routines, {told['things']} things found, {told['behind'] / 1e6:.1f} MB of code and changed data behind it)")
        print(f"      using {base}")
    except es.SetupError as e:
        return _fail(str(e), 3)
    except PortError as e:
        return _fail(str(e), 2)

    from . import layout
    if layout.key_of(r):
        plain = Path(rom).read_bytes() == Path(base).read_bytes()
        decomp = decomp or str(Path(map_file).parent)
        try:
            rom, base, map_file, moved = layout.prepare(r, base, map_file, rep / "layout")
        except ValueError as e:
            return _fail(f"{rom} could not be brought into FireRed 1.0's layout: {e}", 2)
        print(f"      moved into FireRed 1.0's layout ({moved['addresses'] + moved['calls']} addresses, {moved['own']} of the hack's own)")
        if plain:
            rom = base

    # 4. export
    status = 0
    print(f"[4/{steps}] exporting your game into the tree (about a minute)")
    (rep / "export.json").unlink(missing_ok=True)
    argv = ["export", rom, str(out), "--all", "--report", str(rep / "export.json"), "--base", base]
    if emerald:
        argv += ["--decomp", decomp]
    if keep_cries:
        argv.append("--no-cries")
    if keep_all_species:
        argv.append("--keep-all-species")
    if modernise:
        argv.append("--modernise")
    for flag, val in (("--include-gens", include_gens), ("--include-forms", include_forms), ("--include-species", include_species)):
        if val:
            argv += [flag, val]
    if native_results:
        argv += ["--native-results", native_results]
    if look != "auto":
        argv += ["--look", look]
    if hard_roster:
        argv += ["--hard-roster", hard_roster]
    elif hard_generate:
        argv.append("--hard-generate=" + ("own" if hard_generate == "own" else "full"))
    code, _ = _run(argv, rep / "export.log")
    if not (rep / "export.json").is_file():
        return _fail(f"the export did not finish. The tree may be partly written. See {rep / 'export.log'}", code or 1)
    report = json.loads((rep / "export.json").read_text())
    failed, unmapped = export_summary(report)
    for f in failed:
        print(f"      FAILED {f}")
        status = 1
    if unmapped:
        print(f"      some trainer values have no match in the expansion: {', '.join(sorted(unmapped))}")
    rs = report.get("rom_size") or {}
    if rs.get("estimated") and rs["estimated"] > rs.get("limit", 1 << 25) - 65536:
        print("      warning: the export is close to or over the 32 MB limit; the build may fail. Try --keep-all-species off (the default) or --keep-cries.")

    # resolve
    print("      resolve: title screen, interface graphics, new game changes and engine text")
    rargv = ["resolve", rom, str(out), "--base", base, "--map", map_file, "--report", str(rep / "resolve.json")]
    rargv += ["--shiny-odds", str(shiny_odds)]
    if look != "auto":
        rargv += ["--look", look]
    if keep_intro:
        rargv.append("--keep-intro")
    for k_ in keep:
        rargv += ["--keep", k_]
    if decomp:
        rargv += ["--decomp", decomp]
    rargv += ["--difficulty", difficulty]  # only acts when the export wrote Hard trainers (from a roster, rules or the hack's own tables)
    code, text = _run(rargv, rep / "resolve.log")
    resolved = code == 0
    for line in text.splitlines():
        if line.startswith(("new game:", "title", "interface:")) and " from " not in line and "left alone" not in line:
            print(f"      {line}")
    if code or "could not apply" in text or "difficulty: failed" in text:
        print(f"      resolve had problems, see {rep / 'resolve.log'}")
        status = 1

    # what the player chose, over everything the converter decided by itself
    if choices or switches:
        try:
            for line in _options.apply(out, choices or {}, switches):
                print(f"      option: {line}")
        except _options.OptionError as e:
            return _fail(str(e), 2)

    if emerald:
        try:
            from . import emerald as _em
            (rep / "audit.md").write_text(_em.audit(Path(base).read_bytes(), Path(rom).read_bytes(), Path(map_file).read_text(), report, told and told["changed"]))
            print(f"      code audit: see {rep / 'audit.md'}")
        except Exception as e:  # noqa: BLE001 - never stops a port
            print(f"      code audit skipped: {e}")

    # code audit: which routines the hack changed that nothing carries
    try:
        if emerald:
            raise StopIteration
        from . import audit as _audit
        arep = _audit.audit(Path(base).read_bytes(), Path(rom).read_bytes(), Path(map_file).read_text())
        said = _audit.markdown(arep)
        if told:
            from . import emerald as _em
            said += "\n" + _em.audit(b"", b"", Path(map_file).read_text(), {}, told["changed"])
        (rep / "audit.md").write_text(said)
        sm = _audit.summary(arep)
        print(f"      code audit: {sm['carried']} routines carried as data, {sm['handled']} handled, {sm['review']} left to the new engine's own version (see {rep / 'audit.md'})")
    except StopIteration:
        pass
    except Exception as e:  # never stops a port
        print(f"      code audit skipped: {e}")

    # raw pictures the converter wrote, which git's list of ignored files would hide from `upc source`
    from . import source_names as _sn
    _sn.note_hidden(out, rep / "source-files.txt")

    # 5. build
    built: Path | None = None
    if not no_build:
        mk = MAKE[game]
        j = jobs or os.cpu_count() or 2
        print(f"[5/{steps}] building {name} with {j} jobs ({'developer' if dev else 'release'} build; the first one takes 10 to 40 minutes)")
        cmd = ["make", mk, f"-j{j}"] + ([] if dev else ["RELEASE=1"])
        try:
            bcode = es.run_logged(cmd, out, rep / "build.log", "build", print, beat=60)
        except es.SetupError as e:
            return _fail(str(e), 3)
        suffix = "" if dev else "-release"
        cand = out / f"poke{mk}{suffix}.gba"
        if bcode or not cand.is_file():
            errs = es._error_lines(rep / "build.log", 6)
            print(f"error: the build failed (make exit {bcode}): {errs}", file=sys.stderr)
            print(f"The whole output is in {rep / 'build.log'}. Send me that file and rep/export.json if you want help.", file=sys.stderr)
            status = 1
        else:
            built = cand

    # save converter: needs the built tree (the build generates the map constants)
    if built or (out / "include/constants/map_groups.h").is_file():
        if emerald:
            from . import emerald as _em
            _em.write_save_converter(r, out, decomp)
        else:
            write_save_converter(rom, out, map_file, decomp)
    else:
        print("      save converter: not written (build the tree first, then run: python3 -m upc savecv --help)")

    # summary
    print(f"[{steps}/{steps}] summary")
    clean = bool(base) and Path(base).is_file() and Path(rom).read_bytes() == Path(base).read_bytes()
    if clean:
        print("  This ROM is the unmodified retail game. It carries no songs or cries and renames nothing; what is written is the")
        print("  original game's data over the expansion's newer values.")
    print("  Carried across:")
    for ln in carried_lines(report) or ["nothing differed from the expansion"]:
        print(f"    {ln}")
    print("  Not carried:")
    for ln in not_carried_lines(report, resolved):
        print(f"    {ln}")
    if built:
        used = real_size(built)
        limit = 32 * 1024 * 1024
        print(f"  Built: {built}")
        print(f"    uses {used / 1048576:.1f} MB of 32 MB ({used * 100 // limit}%), {(limit - used) / 1048576:.1f} MB free")
        print("    Boot it in mGBA or on hardware to try it. None of this is a promise it plays through.")
    elif no_build:
        mk = MAKE[game]
        print(f"  Not built (--no-build). To build: cd {shlex.quote(str(out))} && make {mk} -j4 RELEASE=1")
    print(f"  Reports and logs: {rep}")
    print(f"  Took {int((time.time() - t0) // 60)} min {int((time.time() - t0) % 60)} s" + ("" if not status else ". There were problems, listed above."))
    return status
