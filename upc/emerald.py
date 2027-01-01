"""Minimal Ruby, Sapphire and Emerald (AXVE, AXPE, BPEE) reader: find the main tables and say what was found.

It reuses the name based anchors of upc/firered.py, since the species (11 byte), move and ability (13 byte) names, items
(44 bytes), base stats, move data, trainer and map header layouts are the ones FireRed has. Only the table lengths differ.
Below it, the export of an Emerald hack into the expansion (its own game: what the hack changed against the clean ROM).
"""

from __future__ import annotations

from . import firered as fr, species_names, text
from .rom import Rom, RomError

ABILITY_NAME_LEN = 13
NUM_SPECIES = 412
NUM_MOVES = 355
NUM_ABILITIES = 78
NUM_ITEMS = {"BPEE": 377, "AXVE": 349, "AXPE": 349}
NUM_TRAINERS = {"BPEE": 855, "AXVE": 694, "AXPE": 694}
NUM_MAPS = {"BPEE": 518, "AXVE": 394, "AXPE": 394}
NUM_MAP_GROUPS = 34


def _fits(rom: Rom, o: int, size: int, what: str) -> int:
    if o + size > rom.size:
        raise RomError(f"{what}: the table runs past the end of the ROM")
    return o


def _check_data(rom: Rom, o: int, stride: int, first: list[bytes], what: str) -> int:
    """The data anchors accept a single matching entry, which in a rebuilt hack can be chance. Two of the first three
    entries must sit at the retail stride."""
    if sum(rom.raw(o + (k + 1) * stride, len(s)) == s for k, s in enumerate(first)) < 2:
        raise RomError(f"{what}: only a chance match, the first entries are not at the retail spacing (changed layout?)")
    return o


def _names(rom: Rom, o: int, size: int, retail: int, what: str) -> dict:
    """A names table; `entries` runs past the retail count when a title case hack made it longer."""
    _fits(rom, o, retail * size, what)
    names = species_names._read_names(rom, o, size, retail - 12, retail)
    return {"offset": o, "entries": max(retail, max(names, default=0) + 1), "retail": retail,
            "sample": [text.decode(rom.raw(o + k * size, size)) for k in (1, 2, 3)]}


def species_name_table(rom: Rom) -> dict:
    return _names(rom, fr.anchor_species_names(rom), fr.SPECIES_NAME_LEN, NUM_SPECIES, "species names")


def move_name_table(rom: Rom) -> dict:
    return _names(rom, fr.anchor_move_names(rom), fr.MOVE_NAME_LEN, NUM_MOVES, "move names")


def ability_name_table(rom: Rom) -> dict:
    o = fr.anchor_names(rom, ["stench", "drizzle", "speed boost"], ABILITY_NAME_LEN, "ability names")
    return _names(rom, o, ABILITY_NAME_LEN, NUM_ABILITIES, "ability names")


def base_stats_table(rom: Rom) -> dict:
    o = _check_data(rom, fr.anchor_base_stats(rom), fr.BASESTATS_STRUCT,
                    [bytes([45, 49, 49, 45, 65, 65, 12, 3]), bytes([60, 62, 63, 60, 80, 80, 12, 3]),
                     bytes([80, 82, 83, 80, 100, 100, 12, 3])], "base stats")
    _fits(rom, o, NUM_SPECIES * fr.BASESTATS_STRUCT, "base stats")
    return {"offset": o, "entries": NUM_SPECIES, "retail": NUM_SPECIES}


def move_data_table(rom: Rom) -> dict:
    o = _check_data(rom, fr.anchor_moves(rom), fr.MOVE_STRUCT,
                    [bytes([0, 40, 0, 100, 35]), bytes([43, 50, 1, 100, 25]), bytes([0, 15, 0, 85, 10])], "move data")
    _fits(rom, o, NUM_MOVES * fr.MOVE_STRUCT, "move data")
    return {"offset": o, "entries": NUM_MOVES, "retail": NUM_MOVES}


def item_table(rom: Rom) -> dict:
    o, retail = fr.anchor_items(rom), NUM_ITEMS[rom.game_code]
    _fits(rom, o, retail * fr.ITEM_STRUCT, "items")
    n = retail
    while o + (n + 1) * fr.ITEM_STRUCT <= rom.size and rom.u16(o + n * fr.ITEM_STRUCT + 14) == n:
        n += 1
    return {"offset": o, "entries": n, "retail": retail,
            "sample": [text.decode(rom.raw(o + k * fr.ITEM_STRUCT, 14)) for k in (1, 2, 3)]}


def trainer_table(rom: Rom) -> dict:
    o = fr.anchor_trainers(rom)
    n = 1
    while o + (n + 1) * fr.TRAINER_STRUCT <= rom.size:
        e = o + n * fr.TRAINER_STRUCT
        if not (rom.u8(e) < 4 and 0 < rom.u32(e + 32) <= 6 and rom.u32(e + 24) <= 1 and rom.ptr_at(e + 36) is not None):
            break
        n += 1
    return {"offset": o, "entries": n, "retail": NUM_TRAINERS[rom.game_code],
            "sample": [text.decode(rom.raw(o + k * fr.TRAINER_STRUCT + 4, 12)) for k in (1, 2, 3)]}


def map_table(rom: Rom) -> dict:
    m = fr.read_maps(rom)
    return {"offset": m["group_table_offset"], "entries": len(m["maps"]), "retail": NUM_MAPS[rom.game_code],
            "groups": m["groups"]}


TABLES = {
    "species_names": species_name_table,
    "base_stats": base_stats_table,
    "move_names": move_name_table,
    "move_data": move_data_table,
    "ability_names": ability_name_table,
    "items": item_table,
    "trainers": trainer_table,
    "maps": map_table,
}


def report(rom: Rom, rep: dict) -> dict:
    """Fill a doctor report for a Ruby, Sapphire or Emerald ROM."""
    can = "`upc port` can take it"
    rep["info"] = [can, "scripts, learnsets, evolutions, graphics and encounters are not checked here"]
    if rom.size > 0x1000000:
        rep["hack_signs"].append(f"ROM is {rom.size // 1024 // 1024} MB, the original is 16 MB (expanded ROM)")
    if not rom.known_name:
        rep["info"].append("hash is not a known clean retail dump (a hack, a decomp build or an unlisted dump)")
    for name, fn in TABLES.items():
        try:
            t = fn(rom)
        except Exception as e:  # one damaged table must not stop the rest of the report
            msg = str(e) if isinstance(e, RomError) else f"{type(e).__name__}: {e}"
            rep["tables"][name] = {"found": False, "error": msg}
            rep["problems"].append(f"{name}: {msg}")
            continue
        rep["tables"][name] = {"found": True, **t}
        if t["entries"] > t["retail"]:
            rep["hack_signs"].append(f"{name}: {t['entries']} entries, retail has {t['retail']}")
        elif t["entries"] < t["retail"]:
            rep["hack_signs"].append(f"{name}: only {t['entries']} entries read, retail has {t['retail']}")
    maps = rep["tables"]["maps"]
    if maps["found"] and maps["groups"] != NUM_MAP_GROUPS:
        rep["hack_signs"].append(f"{maps['groups']} map groups, retail has {NUM_MAP_GROUPS}")
    rep["not_exported"] = []
    found = sum(t["found"] for t in rep["tables"].values())
    if found < len(TABLES):
        rep["verdict"] = f"partly readable: {found} of {len(TABLES)} tables found"
    elif rep["hack_signs"]:
        rep["verdict"] = "all tables found, with signs of changes; " + can
    elif rom.known_name:
        rep["verdict"] = "clean retail ROM, all tables found; " + can
    else:
        rep["verdict"] = "all tables found; " + can
    return rep


# ---- export (Emerald mode of the expansion) ----------------------------------------------------------------------------

def write_save_converter(rom: Rom, tree, decomp: str | None = None) -> bool:
    """<tree>/save-converter: moves a save of the Emerald hack into the expansion. Reads Emerald's save structs from the vanilla
    pokeemerald source (`decomp`, or a cached clone) and the expansion's from `tree`."""
    import contextlib
    import json
    import shutil
    from pathlib import Path
    from . import envsetup, savecv, savemap
    try:
        tree = Path(tree)
        from . import ruby
        rs = ruby.is_ruby(rom)
        base = Path(decomp) if decomp else envsetup.ensure_ruby(ruby.STEMS[(rom.game_code, rom.revision)], lambda m: print(m))[0].parent if rs else envsetup.ensure_pokeemerald(lambda m: print(m))
        envsetup.ensure_generated(tree, lambda m: print(m))
        sc = tree / "save-converter"
        sc.mkdir(exist_ok=True)
        with ruby.names(tree) if rs else contextlib.nullcontext():
            shape = savemap.build(rom, tree, base, "RUBY" if rs else "EMERALD", "EMERALD")
        (sc / "map.json").write_text(json.dumps(shape))
        shutil.copy(savecv.__file__, sc / "convert_save.py")
        (sc / "README.txt").write_text(savemap.README)
        print(f"save converter: {sc} (python3 convert_save.py OLD.sav NEW.sav)")
        return True
    except Exception as e:  # noqa: BLE001 - never stops an export
        print(f"save converter skipped: {e}")
        return False


def cmd_export(a, rom: Rom) -> int:
    """Export an Emerald hack into a plain pokeemerald-expansion tree (no FRLG packs; see tools/harness/mk_tree.sh --emerald).

    Delta mode: the expansion already is an Emerald engine, so only what the hack changed against a vanilla Emerald ROM
    (`--base`) is written, and the vanilla ROM itself writes nothing. Without `--base` every value is written, as for
    FireRed. Species, moves, items and abilities are matched by name first, the way the FireRed path does it.
    """
    import json
    import os
    import sys
    from pathlib import Path
    from . import export_new, export_species
    tree = Path(a.tree)
    from . import ruby
    rs = ruby.is_ruby(rom)
    if rom.game_code != "BPEE" and not rs:
        print(f"error: {rom.game_code} is no Emerald, Ruby or Sapphire", file=sys.stderr)
        return 2
    if not (tree / "include/constants/species.h").exists():
        print(f"error: {tree} does not look like a pokeemerald-expansion checkout", file=sys.stderr)
        return 2
    base = Rom.load(a.base) if a.base else None
    if base is not None and base.game_code != rom.game_code:
        print("error: --base must be the clean ROM of the same game", file=sys.stderr)
        return 2
    if rs and not ruby.NAMES_ARE_RUBYS():
        with ruby.names():
            return cmd_export(a, rom)
    if a.all or a.data:
        for k in ("species", "moves", "items"):
            setattr(a, k, True)
    report: dict = {}

    def step(name, fn):
        try:
            report[name] = fn()
        except Exception as e:  # noqa: BLE001 - reported, and the exit status says so
            report[name] = {"failed": f"{type(e).__name__}: {e}", "difference_counts": {}}
            print(f"error: {name}: {type(e).__name__}: {e}", file=sys.stderr)
            if os.environ.get("UPC_TRACE"):
                import traceback
                traceback.print_exc()

    dry = a.data_dry_run
    from .export import TABLES
    from .emerald_base import NAMES, Ref, name
    known = dict(TABLES)
    was = {k: NAMES[k] for k in ("species", "moves", "items")}
    TABLES["items"] = {k: v for k, v in NAMES["items"].items() if v[0] != "?"}      # FireRed's numbers are not Emerald's
    from . import unroll
    decomp = Path(a.decomp) if getattr(a, "decomp", None) else None
    try:
        step("species_written_out", lambda: unroll.apply(tree, dry))
        step("species_names", lambda: species_names.apply(rom, tree))
        step("move_ability_names", lambda: species_names.apply_moves(rom, tree))
        step("new_entries", lambda: export_new.add(rom, tree, dry))
        for k in was:                                   # scripts, maps and trades call the hack's Pokemon, moves and items what its lists do
            NAMES[k] = {**was[k], **{i: n for i, n in TABLES[k].items() if n and n[0] != "?"}}
        for k in ("species", "moves", "items"):
            if getattr(a, k):
                step(k, lambda k=k: getattr(export_species, "export_" + k)(rom, tree, dry_run=dry, base=base if getattr(a, "modernise", False) else None))
        order = {int(k): v for k, v in NAMES["trainers"].items() if v[0] != "?"} if rs else None
        step("trainers", lambda: export_trainers(rom, tree, dry_run=dry, base=None if rs else base, order=order))     # like FireRed, always
        stem = ruby.STEMS.get((base.game_code, base.revision)) if rs and base else "pokeemerald"
        if base is not None and decomp and (decomp / f"{stem}.map").is_file() and (a.all or a.maps):
            everything(a, rom, base, decomp, tree, dry, step, (ruby.RubyRef, ruby.RubyMaps, ruby.RubyScripts) if rs else None)
            finish(a, rom, base, tree, dry, step)
        elif a.all or a.maps:
            report["maps"] = {"skipped": "maps, scripts, texts, pictures and music need --base (a clean Emerald) and --decomp (pret/pokeemerald, built)", "difference_counts": {}}
    finally:
        TABLES.update(known)
        NAMES.update(was)
    if getattr(a, "save_converter", False) or getattr(a, "decomp", None):
        write_save_converter(rom, tree, getattr(a, "decomp", None))
    text_ = json.dumps(report, indent=1, default=lambda o: sorted(o, key=str) if isinstance(o, (set, frozenset)) else str(o))
    if a.report:
        Path(a.report).write_text(text_)
    print(text_)
    failed = sorted(k for k, v in report.items() if isinstance(v, dict) and "failed" in v)
    return 1 if failed else 0


def everything(a, rom: Rom, base: Rom, decomp, tree, dry: bool, step, kinds=None) -> None:
    """What needs the names of the original's source: everything but the numbers of species, moves, items and trainers."""
    from pathlib import Path
    from . import emerald_data as data, emerald_graphics as pictures, export_learnsets as learn, export_music
    from .emerald_base import NAMES, Ref, name
    from .emerald_maps import Maps
    from .emerald_scripts import Scripts
    Ref_, Maps_, Scripts_ = kinds or (Ref, Maps, Scripts)
    ref = Ref_(rom, base, decomp)
    from . import export_text
    ref.faithful = export_text.OWN_SPELLING                 # names and texts are the ROM's to the letter, not only the ones the hack changed
    if ref.full:
        from . import ruby_engine
        step("engine", lambda: ruby_engine.apply(ref, Path(tree), base.game_code == "AXVE", dry))
    species, move, item = learn._maps(rom, tree)
    rom.emerald_tutors, base.emerald_tutors = (data.tutors(ref, "hack"), data.tutors(ref, "base")) if "gTutorMoves" in ref.at else (([], {s: [] for s in range(NUM_SPECIES)}),) * 2
    songs, n = ref.symbol("gSongTable"), (retail := ref.size(ref.at["gSongTable"]) // 8 if ref.full else 610)
    while songs != ref.at["gSongTable"] and n < 2000 and rom.ptr_at(songs + 8 * n) is not None and rom.u16(songs + 8 * n + 4) < 4 and rom.u16(songs + 8 * n + 6) < 8:
        n += 1
    step("music", lambda: export_music.export_music(rom.data, tree, base=base.data, dry_run=dry, vanilla=retail, names=NAMES["songs"], tables=((songs, n), (ref.at["gSongTable"], retail))))
    from . import own_choices
    own_choices.emerald(ref, name)
    scripts, held = Scripts_(ref, tree), {}
    def maps():
        held["maps"] = Maps_(ref, tree, scripts)
        held["maps"].export(dry)
        held["scripts"] = scripts.write(dry)
        return held["maps"].write()
    step("maps", maps)
    step("scripts", lambda: held["scripts"])
    if not dry:
        step("choice_boxes", lambda: own_choices.install(tree))
    where = held["maps"].const if "maps" in held else lambda g, n: None
    learn.BASE, before = base if getattr(a, "modernise", False) else None, learn.BASE
    try:
        for k in ("level_up", "egg_moves", "tmhm_moves", "teachables", "evolutions"):
            step(k, lambda k=k: getattr(learn, "export_" + k)(rom, tree, dry_run=dry))
    finally:
        learn.BASE = before
    step("encounters", lambda: data.encounters(ref, tree, species, where, dry))
    step("species_text", lambda: data.species_text(ref, tree, species, dry))
    step("moves_text", lambda: data.moves_text(ref, tree, move, dry))
    step("items_text", lambda: data.items_text(ref, tree, item, dry))
    step("abilities_text", lambda: data.abilities_text(ref, tree, dry))
    step("classes", lambda: data.classes(ref, tree, dry))
    step("region_map", lambda: data.region_map(ref, tree, dry))
    step("heal_locations", lambda: data.heal_locations(ref, tree, where, dry))
    step("new_game", lambda: data.beginning(ref, tree, where, species, dry))
    step("trades", lambda: data.trades(ref, tree, species, item, dry))
    if not ref.same("gTypeEffectiveness"):
        from . import export_rules
        step("type_chart", lambda: export_rules.export_type_chart(rom, tree, dry_run=dry))
    step("graphics", lambda: pictures.pokemon(ref, tree, species, dry))
    step("pictures", lambda: pictures.interface(ref, tree, dry))
    from . import resolve_strings
    def strings():
        r = resolve_strings.apply(tree, resolve_strings.changed_strings(rom.data, base.data, ref.every_name), dry)
        return {**{k: v[:40] if isinstance(v, list) else v for k, v in r.items()}, "difference_counts": {"interface texts": len(r["written"])}}
    step("strings", strings)
    if ref.full:
        from . import ruby
        ruby.the_rest(ref, held.get("maps"), tree, dry, step)
    if not dry:
        from . import hack_save_ids
        def own_numbers():
            n, m = hack_save_ids.install(Path(tree))
            return {"variables": n, "flag_bytes": m, "difference_counts": {}}
        step("own_numbers", own_numbers)
    step("left_behind", lambda: {"tables": data.left_behind(ref), "difference_counts": {}})


def finish(a, rom: Rom, base: Rom, tree, dry: bool, step) -> None:
    """What comes last, as for FireRed: families nobody has, the harder trainers, and the cries where they fit."""
    from . import export_music, prune_species, romsize
    if dry:
        return
    if not getattr(a, "keep_all_species", False):
        listed = lambda k: tuple(x.strip() for x in (getattr(a, k, "") or "").split(",") if x.strip())
        step("species_pruned", lambda: prune_species.apply(rom, tree, include_gens=prune_species.parse_gens(getattr(a, "include_gens", "") or ""), include_forms=listed("include_forms"), include_species=listed("include_species")))
    if getattr(a, "hard_generate", False):
        from . import hard_generate
        step("hard_mode", lambda: hard_generate.apply(tree, getattr(a, "hard_generate", "full") != "own"))
    if not getattr(a, "no_cries", False):
        step("cries", lambda: export_music.export_cries(rom.data, tree, base.data, dry_run=dry))


def audit(base: bytes, hack: bytes, map_text: str, report: dict, changed: list[int] | None = None) -> str:
    """Which of the original's routines the hack changed: none of its code comes along, so this is what to look at by hand."""
    from . import codediff
    if changed is None:
        diff = codediff.diff(base, hack, map_text)
    else:                                              # a game compiled from source: told when it was lined up (emerald_source)
        diff, wanted = {}, set(changed)
        named = dict(codediff.parse_symbols(map_text))
        for part in codediff.parse_map(map_text):
            lo = part["addr"] - codediff.ROM_BASE
            for o in sorted(x for x in wanted if lo <= x < lo + part["size"]):
                diff.setdefault(codediff.module(part["obj"]), {"functions": []})["functions"].append(named.get(o, f"the one at 0x{o + codediff.ROM_BASE:X}"))
    rows = sorted(((k, v) for k, v in diff.items() if v["functions"]), key=lambda x: -len(x[1]["functions"]))
    total = sum(len(v["functions"]) for _, v in rows)
    out = ["# Code of the hack's own", "", f"{total} routines of the original were changed. Their code is not carried: the expansion does these things its own way.", ""]
    out += [f"- `{k}`: {', '.join(v['functions'][:40])}" + (f" and {len(v['functions']) - 40} more" if len(v["functions"]) > 40 else "") for k, v in rows]
    s = report.get("scripts") or {}
    if s.get("kept"):
        out += ["", "## Scripts that stay the original's", "", *[f"- {k}" for k in s["kept"]]]
    if s.get("own_code"):
        out += ["", "## Routines of its own that its scripts call", "", *[f"- {k}: {n}" for k, n in s["own_code"].items()]]
    if s.get("left_out"):
        out += ["", "## Routines of the original that the expansion doesn't have", "", *[f"- {k}: {n}" for k, n in s["left_out"].items()]]
    return "\n".join(out) + "\n"


def resolve(a) -> int:
    """`upc resolve` for an Emerald tree: the export has written what the hack changed; this sets the engine's switches the way the original plays."""
    import re
    from pathlib import Path
    from . import difficulty_menu, resolve as fr_resolve
    tree, dry = Path(a.tree), a.dry_run
    res = difficulty_menu.apply(tree, getattr(a, "difficulty", "menu"), dry)
    for d in res["applied"]:
        print(f"difficulty: {d}")
    for d in res["failed"]:
        print(f"difficulty: failed: {d}")
    keep = tuple(getattr(a, "keep", None) or ()) + (("EXPANSION_INTRO",) if getattr(a, "keep_intro", False) else ())
    for c in fr_resolve.resolve_engine_defaults(tree, dry, keep=keep, hack=b""):       # Emerald tells the time but looks the same all day
        print(f"engine default: {c}")
    g = tree / "include/config/general.h"
    if not dry and not getattr(a, "keep_intro", False):         # "Start-up: the game's own"
        g.write_text(re.sub(r"(#define EXPANSION_INTRO\s+)TRUE", r"\1FALSE", g.read_text()))
    f, odds = tree / "include/constants/pokemon.h", getattr(a, "shiny_odds", 16) or 16
    new = re.sub(r"^(#define SHINY_ODDS\s+)\d+", lambda m: f"{m[1]}{odds}", f.read_text(), count=1, flags=re.M)
    if not dry:
        f.write_text(new)
    print(f"engine: shiny odds {odds} of 65536")
    if (getattr(a, "look", None) or "auto") != "expansion":      # the naming screen stays on capitals after the first letter
        t = g.read_text()
        if not dry:
            g.write_text(re.sub(r"(#define AUTO_LOWERCASE_KEYBOARD\s+)GEN_LATEST", r"\1GEN_3", t))
    if (m := re.search(r"0x0*8([0-9a-f]{6})\s+IsMonDisobedient\s*$", Path(a.map).read_text(), re.M)):
        from . import obedience
        for q in obedience.apply(tree, Path(a.rom).read_bytes(), dry, keep, int(m[1], 16)):
            print(f"engine: {q}")
    return 0


def _label(kind: str, v: int) -> str | None:
    """How trainers.party writes a class or a picture: TRAINER_CLASS_TEAM_AQUA is Team Aqua."""
    from .emerald_base import name
    n = name(kind, v)
    return n and n.split("_", 2)[2].replace("_", " ").title()


MUSIC = ["Male", "Female", "Girl", "Suspicious", "Intense", "Cool", "Aqua", "Magma", "Swimmer", "Twins", "Elite Four", "Hiker", "Interviewer", "Rich"]


def export_trainers(rom: Rom, tree, dry_run: bool = False, base: Rom | None = None, order: dict[int, str] | None = None) -> dict:
    """Trainer names, items, double battle flag, AI flags and parties into src/data/trainers.party. Delta mode as for species:
    a trainer that equals the vanilla ROM's is not touched."""
    import re
    from pathlib import Path
    from . import export
    tree = Path(tree)
    n = trainer_table(rom)["entries"]
    hack = fr.read_trainers(rom, n)
    ref = {t["id"]: t for t in fr.read_trainers(base, n)} if base else {}
    skip = ("offset", "party_offset")
    order = order or {int(m[2]): m[1] for m in re.finditer(r"#define (TRAINER_\w+)\s+(\d+)\s*$",
                                                   (tree / "include/constants/opponents.h").read_text(), re.M)}
    path = tree / "src/data/trainers.party"
    text_ = path.read_text()
    valid = {"species": export.expansion_constants(tree, "species.h", "SPECIES_"),
             "moves": export.expansion_constants(tree, "moves.h", "MOVE_"),
             "items": export.expansion_constants(tree, "items.h", "ITEM_")}
    rep: dict = {}
    changed, absent = [], []
    for t in hack:
        b = ref.get(t["id"])
        const = order.get(t["id"])
        if not const or t["id"] == 0 or (b and all(b[k] == t[k] for k in t if k not in skip)):
            continue
        m = re.search(r"^=== " + const + r" ===\n.*?(?=^=== |\Z)", text_, re.M | re.S)
        if not m:
            absent.append(const)
            continue
        new = export.trainer_block(t, const, valid, rep).split("\n\n", 1)
        head_new = {l.split(":")[0]: l for l in new[0].split("\n")[1:] if ":" in l}
        old = m[0].split("\n\n", 1)
        diff = lambda *ks: not b or any(b[k] != t[k] for k in ks)  # noqa: E731 - a field the hack changed
        fields = {"Name": diff("name"), "Items": diff("items"), "Double Battle": diff("double_battle"), "AI": diff("ai_flags")}
        keep = [l for l in old[0].split("\n")[1:] if not (l.split(":")[0] in fields and fields[l.split(":")[0]])]
        head = ([head_new["Name"]] if fields["Name"] else []) + keep
        head += [head_new[k] for k in ("Items", "Double Battle", "AI") if fields[k] and k in head_new]
        g = t["gender_music"]
        for field, key, say in (("Class", "trainer_class", _label("class", t["trainer_class"])), ("Pic", "pic", _label("pic", t["pic"])), ("Gender", "gender_music", "Female" if g & 0x80 else "Male"),
                                ("Music", "gender_music", MUSIC[g & 0x7F] if g & 0x7F < len(MUSIC) else None)):
            if say and diff(key):
                head = [l for l in head if l.split(":")[0] != field] + [f"{field}: {say}"]
        party = new[1].rstrip("\n") if len(new) > 1 else ""
        if b and b["party"] == t["party"]:
            party = old[1].rstrip("\n") if len(old) > 1 else ""
        block = f"=== {const} ===\n" + "\n".join(head) + "\n\n" + party + "\n"
        if block.rstrip("\n") != m[0].rstrip("\n"):
            changed.append(const)
            if not dry_run:
                text_ = text_.replace(m[0], block + ("\n" if m[0].endswith("\n\n") else ""), 1)
    if not dry_run and changed:
        path.write_text(text_)
    return {"changed": changed[:200], "changed_count": len(changed), "not_in_tree": absent[:50],
            "difference_counts": {"trainers": len(changed)}, **{k: sorted(map(str, v)) for k, v in rep.items()}}
