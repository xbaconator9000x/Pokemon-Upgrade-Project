from __future__ import annotations

import argparse
import json
import os
import re
import struct
import sys
from pathlib import Path

from . import firered, scripts, translate
from .freespace import find_free_space, pointer_index
from .rom import Rom, RomError


def _hard_tables(rom) -> bool:
    from . import export_hard
    return bool(export_hard.find_hard_tables(rom.data))


def cmd_inspect(a: argparse.Namespace) -> int:
    rom = Rom.load(a.rom)
    print(f"file      : {rom.name} ({rom.size} bytes)")
    print(f"header    : {rom.title!r} code={rom.game_code} maker={rom.maker} rev={rom.revision}")
    print(f"sha1      : {rom.sha1}")
    print(f"identified: {rom.known_name or 'unknown (hack or unlisted dump)'}")
    return 0


def cmd_extract(a: argparse.Namespace) -> int:
    rom = Rom.load(a.rom)
    if not rom.is_firered_family:
        print(f"error: {rom.game_code} is not a FireRed/LeafGreen ROM (only FRLG is supported so far)", file=sys.stderr)
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []

    def dump(name: str, fn):
        try:
            data = fn(rom)
        except RomError as e:
            problems.append(f"{name}: {e}")
            return None
        (out / f"{name}.json").write_text(json.dumps(data, indent=1))
        return data

    species = dump("species", firered.read_species)
    moves = dump("moves", firered.read_moves)
    items = dump("items", firered.read_items)
    trainers = dump("trainers", firered.read_trainers)
    maps = dump("maps", firered.read_maps)

    script_result = None
    if maps:
        script_result = scripts.decode_all(rom, maps)
        (out / "scripts.json").write_text(json.dumps(
            {"roots": script_result["roots"],
             "scripts": {hex(k): v for k, v in sorted(script_result["scripts"].items())},
             "errors": script_result["errors"]}))
        for e in script_result["errors"]:
            problems.append(f"script at 0x{e['offset']:x}: {e['error']}")

    if script_result is not None:
        tr = translate.translate_all(rom, script_result)
        (out / "scripts_expansion.inc").write_text("\n".join(tr.lines))
        (out / "translation_issues.json").write_text(json.dumps({"stats": tr.stats, "issues": tr.issues}, indent=1))
        translation_stats = tr.stats
    else:
        translation_stats = {}

    free = find_free_space(rom)
    ptrs = pointer_index(rom)
    (out / "free_space.json").write_text(json.dumps([{"offset": o, "length": n} for o, n in free]))
    with open(out / "pointers.csv", "w") as f:
        f.write("source,target\n")
        f.writelines(f"{s},{t}\n" for s, t in ptrs)

    led = rom.ledger
    summary = {
        "rom": {"name": rom.name, "sha1": rom.sha1, "identified": rom.known_name,
                "game_code": rom.game_code, "revision": rom.revision, "size": rom.size},
        "counts": {
            "species": len(species or []), "moves": len(moves or []), "items": len(items or []),
            "trainers": len(trainers or []),
            "maps": len((maps or {}).get("maps", [])), "map_groups": (maps or {}).get("groups", 0),
            "layouts": len((maps or {}).get("layouts", [])),
            "scripts": len((script_result or {}).get("scripts", {})),
            "script_commands": sum(len(v) for v in (script_result or {}).get("scripts", {}).values()),
            "pointers": len(ptrs), "free_space_runs": len(free),
        },
        "translation": translation_stats,
        "free_space_bytes": sum(n for _, n in free),
        "understood_bytes": led.covered_bytes(),
        "understood_percent": round(100 * led.covered_bytes() / rom.size, 2),
        "understood_by_kind": led.by_kind(),
        "problems": problems,
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    print(json.dumps(summary["counts"], indent=1))
    print(f"understood {summary['understood_percent']}% of ROM; free space {summary['free_space_bytes']} bytes")
    for p in problems:
        print("problem:", p, file=sys.stderr)
    return 1 if problems else 0


def cmd_export(a: argparse.Namespace) -> int:
    from . import export_text
    export_text.OWN_SPELLING = getattr(a, "look", "auto") != "expansion"
    try:
        return _export(a)
    finally:
        export_text.OWN_SPELLING = False


def _export(a: argparse.Namespace) -> int:
    from . import export
    if getattr(a, "native_results", None):
        from . import translate
        translate.NATIVE_RESULTS.update({int(k, 16): int(v) for k, v in json.loads(Path(a.native_results).read_text()).items()})
    rom = Rom.load(a.rom)
    if rom.is_rse_family:
        from . import emerald
        return emerald.cmd_export(a, rom)
    if not rom.is_firered_family:
        print(f"error: {rom.game_code} is not a FireRed/LeafGreen or Ruby/Sapphire/Emerald ROM", file=sys.stderr)
        return 2
    tree = Path(a.tree)
    if not (tree / "include/constants/opponents_frlg.h").exists():
        print(f"error: {tree} does not look like a pokeemerald-expansion checkout", file=sys.stderr)
        return 2
    if a.all:
        a.maps = a.maps or "all"
        a.tilesets = True
    if a.data or a.all:
        for k in ("species", "moves", "items", "effects", "graphics", "learnsets", "evolutions", "text", "encounters", "music", "region_map", "rules"):
            setattr(a, k, True)
    report: dict = {}
    from .export_rules import MovedTable
    if rom.code_moved:
        print("warning: this game was built from source. Its data is exported; rules written in its code are not read.", file=sys.stderr)

    def step(name: str, fn) -> None:
        """One exporter. A table that a hack rebuilt must not stop the rest of the export."""
        from . import port
        if port.ON_OUTPUT:
            port.ON_OUTPUT("step", name)
        try:
            report[name] = fn()
        except MovedTable as e:
            report[name] = {"skipped": str(e), "difference_counts": {}}
        except Exception as e:  # noqa: BLE001 - reported, and the exit status says so
            report[name] = {"failed": f"{type(e).__name__}: {e}", "difference_counts": {}}
            print(f"error: {name}: {type(e).__name__}: {e}", file=sys.stderr)
            if os.environ.get("UPC_TRACE"):
                import traceback; traceback.print_exc()

    dry = a.data_dry_run
    from . import export_new, species_names
    from . import unroll
    step("species_written_out", lambda: unroll.apply(tree, dry))
    step("species_names", lambda: species_names.apply(rom, tree))
    step("move_ability_names", lambda: species_names.apply_moves(rom, tree))  # first: every exporter reads the id -> constant table it updates
    step("new_entries", lambda: export_new.add(rom, tree, dry))
    step("trainers", lambda: export.export_trainers(firered.read_trainers(rom), tree))
    if not a.graphics and (tree / "src/data/graphics/trainers.h").exists():
        from . import export_graphics as _eg
        step("trainer_graphics", lambda: _eg.export_trainer_graphics(rom, tree, dry, new_only=True))   # the trainers name them
    if a.music:
        from . import export_music
        base = Path(a.base).read_bytes() if a.base else None
        from . import relink
        relink.BASE = base
        step("music", lambda: export_music.export_music(rom.data, tree, base=base, dry_run=dry))
    if a.maps:
        from . import export_maps
        only = None if a.maps == "all" else set(a.maps.split(","))
        step("maps", lambda: export_maps.export_maps(rom, firered.read_maps(rom), tree, only, scripts=not a.no_scripts, tilesets=a.tilesets, remap_behaviors=not a.raw_behaviors))
        from . import export_heal
        step("heal_locations", lambda: export_heal.export_heal_locations(rom, tree, dry))
    modern = None
    if getattr(a, "modernise", False):
        # carry only what the hack changed from vanilla FireRed; the rest keeps the expansion's modern data
        if not a.base:
            print("error: --modernise needs --base vanilla.gba", file=sys.stderr)
            return 2
        from .rom import Rom as _Rom
        from . import export_learnsets as _el
        modern = _Rom(Path(a.base).read_bytes())
        _el.BASE = modern
    data = [k for k in ("species", "moves", "items") if getattr(a, k)]
    if data:
        from . import export_species
        for k in data:
            step(k, lambda k=k: getattr(export_species, "export_" + k)(rom, tree, dry_run=dry, base=modern))
    if (a.maps or a.all) and not a.no_scripts and not dry and "failed" not in report.get("maps", {}):
        from . import sanitize
        step("sanitize", lambda: sanitize.sanitize(tree, only=set((report.get("maps") or {}).get("written_maps") or []) or None))
        from . import long_texts, naming_kinds
        step("naming_kinds", lambda: naming_kinds.apply(rom.data, tree))
        step("long_texts", lambda: long_texts.apply(tree, dry))

    def run(module, names):
        for key, fn in names:
            step(key, lambda fn=fn: getattr(module, fn)(rom, tree, dry_run=dry))
    if a.graphics:
        from . import export_graphics
        run(export_graphics, [("graphics", "export_graphics"), ("trainer_graphics", "export_trainer_graphics"),
                              ("item_graphics", "export_item_graphics"), ("trainer_back_pictures", "export_trainer_back_pictures"), ("outfit_backs", "export_outfit_backs"), ("pic_coords", "export_pic_coords"),
                              ("object_graphics", "export_object_graphics")])
        from . import export_newobjects
        from .rom import Rom as _R
        step("new_object_graphics", lambda: export_newobjects.export_new_objects(rom, tree, dry_run=dry, base=_R(Path(a.base).read_bytes()) if a.base else None))
    if a.effects:
        from . import export_effects
        run(export_effects, [("move_effects", "export_move_effects")])
        from . import new_moves
        step("new_move_effects", lambda: new_moves.apply(rom, tree, dry))
    if a.learnsets or a.evolutions:
        from . import export_learnsets as el
        if a.learnsets:
            run(el, [(k, "export_" + k) for k in ("level_up", "egg_moves", "tmhm_moves", "tm_prices", "teachables")])
        if a.evolutions:
            run(el, [("evolutions", "export_evolutions")])
    if a.encounters:
        from . import export_encounters as ee
        run(ee, [("encounters", "export_encounters")])
    if a.rules:
        from . import export_rules as rules
        run(rules, [("type_chart", "export_type_chart"), ("type_names", "export_type_names"), ("shiny_odds", "export_shiny_odds"),
                         ("enemy_elevation", "export_enemy_elevation"), ("battle_music", "export_battle_music"), ("eye_music", "export_eye_music"),
                    ("avatar_override", "export_avatar_override"), ("scripted_moveset", "export_scripted_moveset"), ("bag_capacity", "export_bag_capacity"), ("map_music", "export_map_music"), ("seconds_counter", "export_seconds_counter"), ("field_rules", "export_field_rules")])
    if a.maps:
        from . import export_cfru
        from . import export_rematch
        step("rematches", lambda: export_rematch.export_rematches(rom, tree, dry))
        step("cfru_battle_flags", lambda: export_cfru.export_battle_flags(rom, tree, dry))
        from . import partners
        step("two_trainer_battles", lambda: {"skipped": "dry run"} if dry else partners.install(tree, rom))
        from . import string_vars
        step("text_variables", lambda: string_vars.install(tree, rom, dry))
        from . import trainer_builds
        step("trainer_levels", lambda: {"skipped": "dry run"} if dry else trainer_builds.install(tree, rom))
    if a.region_map:
        from . import export_region_map as er
        run(er, [("region_map", "export_region_map")])
    if a.text:
        from . import export_text as et
        run(et, [(k, "export_" + k) for k in ("species_text", "moves_text", "items_text", "abilities_text", "classes", "mapsec_names")])
    if a.species and not getattr(a, "keep_all_species", False) and not dry:  # before the size estimate: it frees most of the room
        from . import prune_species
        step("species_pruned", lambda: prune_species.apply(
            rom, tree, include_gens=prune_species.parse_gens(getattr(a, "include_gens", "") or ""),
            include_forms=[x for x in (getattr(a, "include_forms", "") or "").split(",") if x],
            include_species=[x for x in (getattr(a, "include_species", "") or "").split(",") if x]))
    if getattr(a, "hard_roster", None) and not dry:
        from . import export_hard
        step("hard_mode", lambda: export_hard.apply(tree, Path(a.hard_roster), getattr(a, "hard_set", "Modern")))
    elif not dry and _hard_tables(rom):
        from . import export_hard
        step("hard_mode", lambda: export_hard.apply_from_rom(rom, tree))
    elif getattr(a, "hard_generate", False) and not dry:
        from . import hard_generate
        step("hard_mode", lambda: hard_generate.apply(tree, getattr(a, "hard_generate", "full") != "own"))
    from . import romsize
    if not dry and (getattr(a, "prune_hoenn", False) or romsize.estimate(tree) > romsize.LIMIT - 512 * 1024):      # by itself when it is this tight
        from . import prune_maps
        step("hoenn_pruned", lambda: prune_maps.apply(tree))
    if a.music:  # last: cries are only carried when they fit beside everything else, so what can go goes first
        if not dry:
            step("form_cries", lambda: export_music.drop_form_cries(tree))
            from . import prune_tables
            step("prune_tables", lambda: prune_tables.apply(tree))
            if getattr(a, "prune_sound", False) or romsize.estimate(tree) > romsize.LIMIT - 1024 * 1024:
                from . import prune_sound
                step("prune_sound", lambda: prune_sound.apply(tree))
        if not getattr(a, "no_cries", False):
            step("cries", lambda: export_music.export_cries(rom.data, tree, base, dry_run=dry))
        total = romsize.estimate(tree)
        report["rom_size"] = {"estimated": total, "limit": romsize.LIMIT}
        if total > romsize.BUDGET:
            print(f"warning: {romsize.overflow_warning(total)}", file=sys.stderr)
    sc = (report.get("maps") or {}).get("scripts")
    if sc and "translation_issues" in sc:
        issues = sc.pop("translation_issues")
        st = sc.get("translation_stats") or {}
        native = {}
        for k in [k for k in st if isinstance(k, str) and k.startswith("native 0x")]:
            addr, what = k.split()[1:3]
            native.setdefault(addr, {})[what] = st.pop(k)
        if native and a.report:
            ranked = sorted(native.items(), key=lambda kv: (-kv[1].get("branch", 0), -kv[1].get("calls", 0)))
            Path(a.report).with_name("native_calls_export.json").write_text(json.dumps(
                [{"address": k, "calls": v.get("calls", 0), "feeds_a_branch": v.get("branch", 0)} for k, v in ranked], indent=1))
            sc["native_routines"] = len(native)
        sc["translation_issue_count"] = len(issues)
        lost = [i for i in issues if i.get("kind") != "lossy"]             # lossy: the command is there, only a detail the engine has no use for is not
        sc["commands_left_out"] = {"count": len(lost), "names": sorted({(m[1] if (m := re.search(r"\((\w+)\)", str(i.get("message")))) else str(i.get("command"))) for i in lost})}
        if a.report:
            Path(a.report).with_name("translation_issues_export.json").write_text(json.dumps(issues, indent=1))
    text = json.dumps(report, indent=1, default=lambda o: sorted(o, key=str) if isinstance(o, (set, frozenset)) else str(o))
    if a.report:
        Path(a.report).write_text(text)
    print(text)
    code, failed, unmatched = export_status(report)
    if unmatched:
        print(f"warning: trainer values with no match in the expansion ({', '.join(unmatched)}); the tree still builds, see the report", file=sys.stderr)
    return code


def export_status(report: dict) -> tuple[int, list[str], list[str]]:
    """(exit status, failed steps, trainer value kinds that could not be matched). The status is 1 only when a step failed
    (an exception, so part of the tree was not written). Unmatched values are reported but are not a failure: a hack always has some."""
    failed = sorted(k for k, v in report.items() if isinstance(v, dict) and "failed" in v)
    unmatched = sorted(k for k in (report.get("trainers") or {}) if k.startswith(("unknown_", "unmapped_")))
    return (1 if failed else 0), failed, unmatched


def cmd_resolve(a: argparse.Namespace) -> int:
    """Write what the hack changed (title screen graphics so far) into the converted tree, using the decomp's names to find it."""
    from . import resolve
    base = Path(a.base).read_bytes()
    hack = Path(a.rom).read_bytes()
    if hack[0xAC:0xB0] in (b"BPEE", b"AXVE", b"AXPE"):
        from . import emerald
        return emerald.resolve(a)
    wrong = resolve.base_mismatch(hack, base)
    if wrong:
        print(f"error: {wrong}", file=sys.stderr)
        return 2
    rep = resolve.resolve_title_screen(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run, Path(a.decomp) if a.decomp else Path(a.map).parent)
    for w in rep["written"]:
        print(f"title screen: {w['symbol']} from {w['from_offset']} -> {w['file']}")
    from . import resolve_interface
    decomp = Path(a.decomp) if a.decomp else Path(a.map).parent
    ires = resolve_interface.resolve_interface(hack, base, Path(a.map).read_text(), Path(a.tree), decomp, a.dry_run)
    for w in ires["written"]:
        print(f"interface: {w['symbol']} from {w['from_offset']} -> {w['file']} (found by {w['by']})"
              + (f", size {w['size'][0]} -> {w['size'][1]} bytes: check it" if "size" in w else ""))
    for s in ires["skipped"]:
        print(f"interface: left alone: {s}")
    print(f"interface: {ires['assets']} assets located ({len(ires['not_located'])} not), {ires['changed']} changed by the hack, "
          f"{len(ires['written'])} files {'would change' if a.dry_run else 'written'}, {len(ires['unchanged'])} already match, {len(ires['skipped'])} left alone")
    walls = resolve_interface.resolve_wallpapers(hack, base, Path(a.tree), decomp, a.dry_run)
    print(f"interface: {walls['written']} of 16 PC box wallpapers" + (f", not {', '.join(walls['left'])}" if walls.get("left") else "")
          + (f" ({walls['note']})" if walls.get("note") else ""))
    from . import resolve_boot
    for d in resolve_boot.apply(hack, base, Path(a.map).read_text(), Path(a.tree), decomp, a.dry_run):
        print(f"start up: {d}")
    if a.report:
        import json
        Path(a.report).write_text(json.dumps({"interface": ires, "wallpapers": walls, "title_screen": rep}, indent=1))
    from . import resolve_newgame, hack_fixes
    found = resolve_newgame.analyse(hack, base, Path(a.map).read_text())
    res = resolve_newgame.apply(Path(a.tree), found, a.dry_run)
    for d in res["applied"]:
        print(f"new game: {d}")
    from . import difficulty_menu
    dres = difficulty_menu.apply(Path(a.tree), getattr(a, "difficulty", "menu"), a.dry_run)
    for d in dres["applied"]:
        print(f"difficulty: {d}")
    for d in dres["failed"]:
        print(f"difficulty: failed: {d}")
    from .rom import Rom
    from . import export_rules   # after the Battle Mode menu exists: the prices follow its flag
    prices = export_rules.export_modern_tm_prices(Rom(hack), Path(a.tree), a.dry_run)
    if prices.get("tm_prices"):
        print(f"new game: {prices['tm_prices']} TM prices follow the Battle Mode (Modern uses the hack's table)")
    elif prices.get("skipped") and prices["skipped"] != "already applied":
        print(f"new game: failed: TM prices: {prices['skipped']}")
    if "rival_name" in found:
        print(f"new game: rival named {found['rival_name']} (from the rival's trainer entries; the hack leaves the name empty at the start)")
    if "start_warp" in found:
        w = found["start_warp"]
        print(f"new game: the hack starts on map group {w['group']} number {w['num']} at ({w['x']}, {w['y']})")
    for d in res["failed"]:
        print(f"new game: could not apply {d} (the expansion source did not match what the resolver expects)")
    for c in resolve.resolve_engine_defaults(Path(a.tree), a.dry_run, keep=tuple(getattr(a, "keep", None) or ()) + (("EXPANSION_INTRO",) if getattr(a, "keep_intro", False) else ()), hack=hack):
        print(f"engine default: {c}")
    from . import battle_text, resolve_strings
    look = getattr(a, "look", None) or "auto"
    if look != "expansion":
        bt = battle_text.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run)
        print(f"text: {len(bt['written'])} battle messages in the game's own words" + (f", {len(bt['kept'])} keep the expansion's ({', '.join(bt['kept'])})" if bt["kept"] else ""))
        if said := battle_text.menu(hack, base, Path(a.tree), a.dry_run):
            print(f"text: {said}")
        nw = resolve_strings.native_wording(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run)
        nw += resolve_strings.same_place(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run)
        print(f"text: {len(nw)} interface texts in the game's own words")
    sres = resolve_strings.apply(Path(a.tree), resolve_strings.changed_strings(hack, base, Path(a.map).read_text()), a.dry_run)
    print(f"text: {len(sres['written'])} strings the hack rewrote {'would be' if a.dry_run else 'are'} carried over, "
          f"{len(sres['kept'])} kept (the expansion words them differently), {len(sres['missing'])} have no matching string in the expansion "
          f"({len(sres['ambiguous'])} of those match several unrelated places and are left alone)")
    if look != "expansion":
        said = resolve_strings.apply_scripts(Path(a.tree), resolve_strings.script_texts(hack, base, Path(a.map).read_text()), a.dry_run)
        print(f"text: {len(said)} texts of the shared scripts (shelves, signs, aides, the Safari Zone) in the hack's own words")
        map_ = Path(a.map).read_text()
        rewrote = resolve_strings.script_texts(hack, base, map_) + resolve_strings.changed_strings(hack, base, map_)
        spelt, short = resolve_strings.spelling(rewrote), resolve_strings.labels(hack, base, map_, rewrote)
        if n_ := resolve_strings.respell(Path(a.tree), spelt, resolve_strings.all_texts(hack, base, map_, rewrote), a.dry_run, short):
            print(f"text: {n_} texts only the expansion has are spelt as the hack spells ({', '.join([*short.values(), *spelt.values()][:6])} and the like)")
    from . import export_behaviors
    if n_ := export_behaviors.furniture(Path(a.tree), a.dry_run):
        print(f"tiles: {n_} kinds of furniture say FireRed's words, not Emerald's")
    from . import bag_skin, reflow, party_skin
    for q_ in party_skin.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    bres = bag_skin.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run)
    if bres.get("skipped"):
        print(f"bag: FireRed look not applied ({bres['skipped']})")
    else:
        print(f"bag: FireRed layout and the hack's bag art, {len(bres['applied'])} changes" + (f", {len(bres['failed'])} did not match: {', '.join(bres['failed'])}" if bres["failed"] else ""))
    wide = not bres.get("skipped") and not bres["failed"]
    rres = reflow.reflow_item_descriptions(Path(a.tree), a.dry_run, maxw=25 * 8 - 3 if wide else reflow.BAG_DESCRIPTION_WIDTH)
    if rres["reflowed"]:
        print(f"bag: {rres['reflowed']} item descriptions re-broken to fit the description box" + (f", {len(rres['too_long'])} still need more than 3 lines" if rres["too_long"] else ""))
    for g_ in resolve.resolve_default_options(Path(a.tree), hack, base, Path(a.map).read_text(), a.dry_run):
        print(g_)
    for g_ in resolve.resolve_intro_gender(Path(a.tree), a.dry_run):
        print(f"new game: {g_}")
    for q_ in resolve.resolve_shiny_odds(Path(a.tree), hack, base, Path(a.map).read_text(), getattr(a, 'shiny_odds', 16) or 16, a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_npc_text_colour(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    from . import battle_look, speech, surf_blob
    for q_ in battle_look.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run) + surf_blob.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run) + speech.apply(hack, base, Path(a.map).read_text(), Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    from . import own_menus
    for q_ in own_menus.type_signs(hack, base, Path(a.map), Path(a.tree), a.dry_run) + own_menus.bar_colours(hack, base, Path(a.map), Path(a.tree), a.dry_run):
        print(f"menus: {q_}")
    from . import move_panel
    try:
        if q_ := move_panel.apply(hack, Path(a.tree), a.dry_run):
            print(q_)
    except (ValueError, OSError) as e:
        print(f"battle: {e}")
    from . import own_credits
    if said := own_credits.apply(own_menus.Original(hack, base, Path(a.map)), Path(a.tree), a.dry_run):
        print(said)
    own_screens = own_menus.wanted(look)
    if look != "expansion":
        for q_ in own_menus.apply(hack, base, Path(a.map), Path(a.tree), a.dry_run, own_screens):
            print(f"menus: {q_}")
    if not own_screens:
        print("menus: the expansion's summary screen, Pokedex and map name sign (as chosen with --look)")
    for q_ in resolve.resolve_tile_alloc(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    for q_ in [*resolve.resolve_start_help(Path(a.tree), a.dry_run), *resolve.resolve_battle_buttons(Path(a.tree), a.dry_run)]:
        print(f"engine: {q_}")
    from . import level_cap, own_character
    try:
        if q_ := level_cap.apply(hack, base, Path(a.tree), a.dry_run):
            print(f"engine: {q_}")
    except (ValueError, OSError) as e:
        print(f"engine: {e}")
    dressed = own_menus.Original(hack, base, Path(a.map))
    from . import own_fame_checker, own_teachy_tv
    try:
        if dressed.usable() and (q_ := own_fame_checker.install(dressed, Rom(hack), Path(a.tree), a.dry_run)):
            print(f"items: {q_}")
    except (ValueError, OSError, KeyError) as e:
        print(f"items: {e}")
    try:
        if dressed.usable() and (q_ := own_teachy_tv.install(dressed, Path(a.tree), a.dry_run)):
            print(f"items: {q_}")
    except (ValueError, OSError, KeyError) as e:
        print(f"items: {e}")
    try:
        if dressed.usable() and (q_ := own_character.apply(dressed, Path(a.tree), a.dry_run)):
            print(f"new game: {q_}")
    except (ValueError, OSError) as e:
        print(f"new game: choosing your character left out: {e}")
    if dressed.usable():
        from . import own_items
        try:
            for said in own_items.apply(dressed, Rom(hack), Path(a.tree), a.dry_run):
                print(f"game data: {said}")
        except (ValueError, OSError, struct.error) as e:
            print(f"game data: trades and starting items left as FireRed's: {e}")
    if look != "expansion":
        from . import own_dns
        try:
            for said in (own_dns.apply(hack, Path(a.tree), a.dry_run), own_dns.weather(Path(a.tree), a.dry_run)):
                if said:
                    print(f"engine: {said}")
        except (ValueError, OSError) as e:
            print(f"engine: the hack's day and night colours left out: {e}")
        from . import own_bag_menu, own_opening, own_start_menu, party_entries, party_grid
        hers = own_menus.Original(hack, base, Path(a.map))
        if hers.usable():
            for q_ in own_opening.apply(hers, Path(a.tree), a.dry_run):
                print(f"start up: {q_}")
            if own_screens:
                for step in (own_start_menu.apply, party_entries.apply, party_grid.apply, own_bag_menu.apply, own_bag_menu.team_message):
                    try:
                        if q_ := step(hers, Path(a.tree), a.dry_run):
                            print(f"menus: {q_}")
                    except (ValueError, OSError) as e:
                        print(f"menus: left as the expansion's: {e}")
    for q_ in resolve.resolve_snow(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_ash_obedience(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    if "ASH_BOX_SKIP" in (getattr(a, "keep", None) or ()):  # opt-in: the port keeps the hack's variables out of the boxes
        for q_ in resolve.resolve_ash_boxes(Path(a.tree), hack, a.dry_run):
            print(f"engine: {q_}")
    for q_ in resolve.resolve_ash_light_ball(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_no_heal_point(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_whiteout_vars(Path(a.tree), hack, base, Path(a.map).read_text(), a.dry_run):
        print(f"engine: {q_}")
    from . import obedience
    for q_ in obedience.apply(Path(a.tree), hack, a.dry_run, tuple(getattr(a, "keep", None) or ())):
        print(f"engine: {q_}")
    if (getattr(a, "look", None) or "auto") != "expansion":
        from . import battle_places
        for q_ in battle_places.apply(Path(a.tree), hack, Path(a.map).read_text(), a.dry_run):
            print(f"engine: {q_}")
    from . import trainer_battles
    for q_ in trainer_battles.apply(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    from . import cfru_exp
    for q_ in cfru_exp.apply(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_whiteout_words(Path(a.tree), hack, a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_chosen_modern(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_faceplayer(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    for q_ in resolve.resolve_quest_log(Path(a.tree), a.dry_run):
        print(f"engine: {q_}")
    for h_ in hack_fixes.apply_engine_fixes(Path(a.tree), a.dry_run):
        print(f"engine fault fixed: {h_}")
    for h_ in hack_fixes.apply_layout_fixes(Path(a.tree), a.dry_run):
        print(f"map fix: {h_}")
    if not a.dry_run and b"BPRE" == hack[0xAC:0xB0]:      # last: the screens, the DexNav and the level cap above keep things under numbers the maps never name
        from . import hack_save_ids
        n_vars, n_flags = hack_save_ids.install(Path(a.tree))
        print(f"save: a place for {n_vars} of the hack's own variables and {8 * n_flags} flags")
    print(f"title screen: {len(rep['written'])} files {'would change' if a.dry_run else 'written'}, {len(rep['unchanged'])} already match, {len(rep['skipped'])} skipped"
          + (f", {len(rep['unverified'])} not checked (the hack's title code is different; its title is not carried)" if rep.get("unverified") else ""))
    return 0


def cmd_audit(a: argparse.Namespace) -> int:
    """Every changed routine against the vanilla build, and whether the port carries it."""
    from . import audit, resolve
    base = Path(a.base).read_bytes()
    hack = Path(a.rom).read_bytes()
    wrong = resolve.base_mismatch(hack, base)
    if wrong:
        print(f"error: {wrong}", file=sys.stderr)
        return 2
    rep = audit.audit(base, hack, Path(a.map).read_text(), audit.load_reviews(getattr(a, 'reviews', None)))
    print(audit.render(rep))
    if a.markdown:
        Path(a.markdown).write_text(audit.markdown(rep))
    if a.report:
        Path(a.report).write_text(json.dumps(rep, indent=1))
    return 0


def cmd_codediff(a: argparse.Namespace) -> int:
    """Which decomp modules (title screen, main menu, ...) a hack ROM changed against the matching vanilla ROM."""
    from . import codediff
    from . import resolve
    base = Path(a.base).read_bytes()
    hack = Path(a.rom).read_bytes()
    wrong = resolve.base_mismatch(hack, base)
    if wrong:
        print(f"error: {wrong}", file=sys.stderr)
        return 2
    map_text = Path(a.map).read_text()
    res = codediff.diff(base, hack, map_text)
    if a.follow:
        fol = codediff.follow(base, hack, map_text)
        for n, v in fol.items():
            print(f"{n}  ({v['module']})")
            for r in v["repointed"]:
                print(f"   data   {r['old']}  ->  {r['new']}")
            for h in v["hooks"]:
                print(f"   hook   {h['in_function']}  ->  {h['target_symbol']}  ({h['instructions']} instructions; calls {', '.join(h['calls'][:4]) or 'nothing'})")
        print(f"{len(fol)} functions repoint data or jump to new code")
        if a.report:
            Path(a.report).write_text(json.dumps(fol, indent=1))
        return 0
    if a.classify:
        from . import classify
        cls = classify.classify(base, hack, map_text)
        cl = classify.clusters(base, hack, map_text)
        dp = classify.dispatches(base, hack, map_text)
        sm = classify.summary(cls)
        print(f"{len(cls)} changed functions: " + ", ".join(f"{v} {k}" for k, v in sorted(sm["functions"].items(), key=lambda kv: classify.ORDER.index(kv[0]))))
        print(f"{len(cl)} blocks of new code (one per added feature):")
        for g in cl:
            print(f"  0x{g['start']:06X}-0x{g['end']:06X}  {len(g['hooks']):2d} hooks  {', '.join(g['areas'])}")
        if dp["getter"]:
            print(f"Battle Mode as code: {len(dp['functions'])} hooks ask {dp['getter_symbol']} and run the original or a replacement")
            for f in dp["functions"]:
                print(f"  {f['function']:34s} in {f['module']:28s} modern code at 0x{f['modern']:06X}" if f["modern"] else f"  {f['function']} (legs not decoded)")
        if a.markdown:
            Path(a.markdown).write_text(classify.markdown(cls, cl, dp))
        if a.report:
            Path(a.report).write_text(json.dumps({"functions": cls, "blocks": cl, "dispatch": dp}, indent=1))
        return 0
    if a.disasm:
        fr = codediff.function_ranges(map_text, {f for v in res.values() for f in v["functions"]} if a.disasm == "all" else {a.disasm}, len(base))
        for n, (lo, hi) in sorted(fr.items(), key=lambda kv: kv[1]):
            old, new = codediff.disassemble(base, lo, hi), codediff.disassemble(hack, lo, hi)
            print(f"== {n} ({ROM_BASE_STR}{lo:06X}): {sum(1 for x, y in zip(old, new) if x != y)} of {len(old)} instructions differ")
            for x, y in zip(old, new):
                if x != y:
                    print(f"   - {x}\n   + {y}")
        return 0
    rows = sorted(res.items(), key=lambda kv: -(kv[1]["code_changed"] + kv[1]["data_changed"]))
    print(f"{len(res)} modules differ from the base ROM; {sum(v['code_changed'] for v in res.values())} code bytes changed")
    for m, v in rows:
        fns = ", ".join(v["functions"][:5]) + (" ..." if len(v["functions"]) > 5 else "")
        print(f"{m:38s} code {v['code_changed']:6d}  data {v['data_changed']:7d}  {fns}")
    if a.report:
        Path(a.report).write_text(json.dumps(res, indent=1))
    return 0


ROM_BASE_STR = "0x08"


def cmd_battle_mode(a: argparse.Namespace) -> int:
    """Apply Battle Mode to a tree without a hack ROM (resolve does this itself when the hack has the screen)."""
    from . import battle_mode, resolve_newgame
    tree = Path(a.tree)
    if a.screen:
        res = resolve_newgame.apply(tree, {"skips_oak_intro": True, "battle_mode_screen": True}, a.dry_run)
        print("\n".join([f"applied: {d}" for d in res["applied"]] + [f"failed: {d}" for d in res["failed"]]))
        return 1 if res["failed"] else 0
    rep = battle_mode.apply(tree, a.dry_run)
    code = rep.get("code", {})
    print(f"tables: {', '.join(rep['tables'])}")
    print(f"code: {code.get('blocks', 0)} #if blocks and {code.get('expressions', 0)} expressions converted in {code.get('files', 0)} files; "
          f"{len(code.get('left_if', []))} #if and {len(code.get('left_expr', []))} other uses stay Modern")
    for d in rep["failed"]:
        print(f"failed: {d}")
    return 1 if rep["failed"] else 0


def cmd_sizes(a: argparse.Namespace) -> int:
    from . import sizes
    built = sizes.read_map(Path(a.map))
    print(sizes.report(built, sizes.read_map(Path(a.base)) if a.base else None))
    return 0


def cmd_doctor(a: argparse.Namespace) -> int:
    from . import doctor
    rom = Rom.load(a.rom)
    rep = doctor.run(rom, Path(a.tree) if a.tree else None)
    if a.json:
        Path(a.json).write_text(json.dumps(rep, indent=1, default=list))
    print(doctor.render(rep))
    return 1 if (rep["problems"] or rep["unmapped"] or rep["hack_signs"]) else 0


def cmd_settings(a: argparse.Namespace) -> int:
    from . import settings
    cur = settings.load(a.settings)
    if a.show or not any([a.option, a.set, a.modernise is not None, a.keep, a.keep_intro is not None, a.look, a.shiny_odds is not None]):
        print(f"settings file: {Path(a.settings) if a.settings else settings.default_path()}")
        for k, v in cur.items():
            print(f"  {k}: {v}")
        return 0
    if a.modernise is not None:
        cur["modernise"] = a.modernise == "on"
    if a.option:
        from . import options
        try:
            cur["options"] = {**cur["options"], **options.check(_pairs(a.option))}
        except options.OptionError as e:
            print(f"error: {e}", file=sys.stderr)
            return 2
    if a.set:
        cur["set"] = {**cur["set"], **_pairs(a.set)}
    if a.keep:
        cur["keep"] = sorted(set(cur["keep"]) | set(a.keep))
    if a.look:
        cur["look"] = a.look
    if a.keep_intro is not None:
        cur["keep_intro"] = a.keep_intro == "on"
    if a.shiny_odds is not None:
        cur["shiny_odds"] = a.shiny_odds
    print(f"saved to {settings.save(cur, a.settings)}")
    return 0


def cmd_upgrade(a: argparse.Namespace) -> int:
    """Re-run the whole upgrade for a ROM with the saved settings; the finished ROM lands next to the original."""
    from . import graft, port, settings
    s = settings.load(a.settings)
    rom = Path(a.rom)
    if rom.is_file() and graft.takes(rom.read_bytes()):      # it has the engine already, or one of its own
        return cmd_rules(argparse.Namespace(rom=a.rom, out=str(rom.with_name(rom.stem + " upgraded.gba")), engine=None, jobs=0))
    out = Path(a.out_dir) if a.out_dir else rom.with_name(rom.stem + "-upgrade-tree")
    ns = argparse.Namespace(**{k: getattr(a, k, None) for k in ("base", "map", "decomp", "reports")})
    ns.modernise = False; ns.keep = []; ns.keep_intro = False; ns.look = "auto"; ns.shiny_odds = 16
    ns.keep_cries = ns.keep_all_species = ns.dev = False
    settings.apply_to_port_args(ns, s)
    rc = port.run_easy(str(rom), str(out), ns.base, ns.map, ns.decomp, ns.reports, no_build=False, dev=ns.dev,
                       keep_cries=ns.keep_cries, keep_all_species=ns.keep_all_species, modernise=ns.modernise,
                       keep_intro=ns.keep_intro, look=ns.look, keep=tuple(ns.keep), shiny_odds=ns.shiny_odds, choices=s["options"], switches=s["set"])
    if rc == 0:
        for name in ("pokefirered-release.gba", "pokeleafgreen-release.gba", "pokeemerald-release.gba", "pokefirered.gba", "pokeleafgreen.gba", "pokeemerald.gba"):
            built = out / name
            if built.is_file():
                dest = rom.with_name(rom.stem + " upgraded.gba")
                dest.write_bytes(built.read_bytes())
                print(f"upgraded ROM: {dest}")
                sc = out / "save-converter"
                if sc.is_dir():
                    import shutil
                    shutil.copytree(sc, rom.with_name(rom.stem + " save converter"), dirs_exist_ok=True)
                    print(f"save converter: {rom.with_name(rom.stem + ' save converter')}")
                break
    return rc


def _pairs(given: list[str] | None) -> dict:
    for x in given or ():
        if "=" not in x:
            raise SystemExit(f"error: {x!r} needs the form NAME=VALUE")
    return dict(x.split("=", 1) for x in given or ())


def cmd_options(a: argparse.Namespace) -> int:
    from . import options
    print(json.dumps(options.SECTIONS, ensure_ascii=False, separators=(",", ":")) if a.json else options.listing())
    return 0


def cmd_port(a: argparse.Namespace) -> int:
    from . import port, settings
    saved = settings.load(getattr(a, "settings", None))
    settings.apply_to_port_args(a, saved)
    return port.run_easy(a.rom, a.out_dir, a.base, a.map, a.decomp, a.reports, no_build=a.no_build, dev=a.dev,
                         look=a.look, keep_cries=a.keep_cries, keep_all_species=a.keep_all_species, include_gens=a.include_gens, include_forms=a.include_forms, include_species=a.include_species, expansion=a.expansion, jobs=a.jobs, hard_roster=a.hard_roster or '', difficulty=a.difficulty, hard_generate=a.hard_generate, native_results=a.native_results or '', modernise=a.modernise, keep_intro=getattr(a, "keep_intro", False), keep=tuple(getattr(a, "keep", None) or ()), shiny_odds=getattr(a, "shiny_odds", 16),
                         choices={**saved["options"], **_pairs(a.option)}, switches={**saved["set"], **_pairs(a.set)})


def cmd_port_tree(a: argparse.Namespace) -> int:
    from . import port
    return port.run(a.rom, a.tree, a.base, a.map, a.decomp, a.reports)


def cmd_rules(a) -> int:
    """The play rules for a game that was compiled from pokeemerald-expansion."""
    from . import envsetup, graft
    try:
        rom, rep = graft.graft(Path(a.rom).read_bytes(), Path(a.engine) if a.engine else None, a.jobs or 0)
    except (graft.GraftError, envsetup.SetupError, OSError) as e:
        print(f"error: {a.rom}: {e}", file=sys.stderr)
        return 2
    Path(a.out).write_bytes(rom)
    print(f"{a.out}: a new game asks for the rules, and SELECT on the options screen opens them later. Old saves go on working.")
    if rep["missing"]:
        print("routines of the engine the author changed too much to use: " + ", ".join(rep["missing"]))
    print("rules that are greyed out in this game: " + ", ".join(graft.ROWS.get(x, x) for x in rep["off"]))
    return 0


def cmd_hardmode(a) -> int:
    from . import hardrom
    try:
        out, rep = hardrom.make(Path(a.rom).read_bytes(), not a.same_teams, not a.always_hard)
    except hardrom.NotRead as e:
        print(f"error: {e}")
        return 2
    Path(a.out).write_bytes(out)
    print(f"{rep['title']}: {rep['trainers']} trainers made harder, {rep['bigger']} with a bigger team, {rep['added']} Pokemon added")
    how = {"page": "on a page of its own when you open the options: Hard Mode, Off or On", "difficulty": "the game's own difficulty setting: its Hard now has teams"}.get(rep.get("line"), "on the options screen: Hard Mode, Off or On")
    print(how + (" (and a new game asks)" if rep["asks"] else ", where Battle Style was" if rep["line"] == "style" else "") + (", where Button Mode was" if rep["line"] == "button" else "") if rep["option"] else f"always Hard{': ' + rep['no_option'] if rep['no_option'] else ''}")
    for k, n in rep["skipped"].items():
        print(f"left as they were: {n} ({k})")
    return 0


def cmd_check_env(a: argparse.Namespace) -> int:
    from . import envsetup
    return envsetup.cmd_check_env()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="upc", description="Pokemon Upgrade Project")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("port", help="do the whole job: make the expansion tree, get a vanilla base, export, resolve, build")
    p.add_argument("--keep", action="append", metavar="SWITCH", help="leave an expansion switch at its modern value instead of the retail one (repeatable), e.g. --keep P_SUMMARY_SCREEN_NATURE_COLORS")
    p.add_argument("--shiny-odds", type=int, default=16, metavar="N", help="shiny chance N/65536 (default 16 = 1 in 4096 like Gen 6+; 8 = 1 in 8192 like Gen 3). Left alone if the hack changed its own odds")
    p.add_argument("--look", choices=["auto", "own", "words", "expansion"], default="auto", help="whose menus and wording the port has: own (the default, also called auto) keeps the game's battle messages, texts, letters and its own summary screen, Pokedex and map name sign; words keeps the texts but has the new engine's screens; expansion has the new engine's for both")
    p.add_argument("--keep-intro", action="store_true", help="keep the expansion's own opening splash screen (off by default so a port boots like the original game)")
    p.add_argument("--option", action="append", metavar="NAME=VALUE", help="one of the choices `upc options` lists, e.g. --option day_night=played (repeatable)")
    p.add_argument("--set", action="append", metavar="SWITCH=VALUE", help="any switch of the engine's include/config, set last, e.g. --set B_HP_PERCENTAGE_DISPLAY=TRUE (repeatable)")
    p.add_argument("rom", help="the FireRed or LeafGreen game or hack (.gba)")
    p.add_argument("out_dir", help="a new or empty folder for the result (an existing expansion tree made earlier also works)")
    p.add_argument("--no-build", action="store_true", help="stop after the export and resolve; do not build")
    p.add_argument("--modernise", action="store_true", help="carry only the species, move, item, learnset and evolution data the hack changed from vanilla FireRed; everything else keeps the expansion's modern values")
    p.add_argument("--dev", action="store_true", help="build the developer build (stops on a blue error screen when a script misbehaves) instead of the release build")
    p.add_argument("--keep-cries", action="store_true", help="keep the expansion's own cries instead of carrying the hack's")
    p.add_argument("--keep-all-species", action="store_true", help="keep every species the expansion has (otherwise families the hack has no member of are switched off to save space)")
    p.add_argument("--native-results", help="JSON of hack routine address to the number it should leave in VAR_RESULT, e.g. {\"0x09EC7B69\": 0}; see native_calls_export.json")
    p.add_argument("--hard-generate", nargs="?", const="full", default="", choices=["full", "own"], help="make Hard trainers from rules when the hack has no Hard roster: full may add Pokemon to a team, own keeps every line-up")
    p.add_argument("--hard-roster", default="", help="CSV of Hard mode teams: adds Hard trainers and a Difficulty screen")
    p.add_argument("--difficulty", default="menu", choices=["menu", "normal", "hard"], help="with Hard trainers: ask at new game (default), or fix the difficulty")
    p.add_argument("--include-gens", default="", help="with species pruning: keep these generations whole, e.g. 4,5 or 4-9 or all")
    p.add_argument("--include-forms", default="", help="keep every family that has these forms: regional,mega,gmax,tera")
    p.add_argument("--include-species", default="", help="keep the family of these species, comma separated, e.g. Persian,Lucario")
    p.add_argument("--base", help="the vanilla ROM the hack is built on (default: built from pret/pokefirered and cached)")
    p.add_argument("--map", help="the linker map of that vanilla build (needed with --base)")
    p.add_argument("--decomp", help="a built pokefirered checkout to use instead of the cached one")
    p.add_argument("--expansion", help="a local pokeemerald-expansion checkout at the pinned commit, for working offline")
    p.add_argument("--reports", help="folder for reports and logs (default: <out_dir>/upc-reports)")
    p.add_argument("--jobs", type=int, help="make -j value (default: your CPU count)")
    p.set_defaults(fn=cmd_port)
    p.add_argument("--settings", help="settings file (default ~/.config/upc/settings.json); command line options win")
    p = sub.add_parser("options", help="list what can be chosen for an upgrade: day and night, followers, battle rules and so on")
    p.add_argument("--json", action="store_true", help="as the app reads it")
    p.set_defaults(fn=cmd_options)
    p = sub.add_parser("settings", help="show or change the saved upgrade defaults")
    p.add_argument("--settings", help="settings file to use")
    p.add_argument("--show", action="store_true")
    p.add_argument("--option", action="append", metavar="NAME=VALUE", help="remember one of the choices `upc options` lists")
    p.add_argument("--set", action="append", metavar="SWITCH=VALUE", help="remember a switch of the engine")
    p.add_argument("--modernise", choices=["on", "off"])
    p.add_argument("--keep", action="append", metavar="SWITCH")
    p.add_argument("--keep-intro", dest="keep_intro", choices=["on", "off"])
    p.add_argument("--look", choices=["auto", "own", "words", "expansion"], help="whose menus and wording the port has: own (the default, also called auto) keeps the game's battle messages, texts, letters and its own summary screen, Pokedex and map name sign; words keeps the texts but has the new engine's screens; expansion has the new engine's for both")
    p.add_argument("--shiny-odds", dest="shiny_odds", type=int)
    p.set_defaults(fn=cmd_settings)
    p = sub.add_parser("gui", help="a small local web page for upgrading a ROM")
    p.add_argument("--port", type=int, default=8765)
    p.set_defaults(fn=lambda a: __import__("upc.gui", fromlist=["serve"]).serve(a.port))
    p = sub.add_parser("upgrade", help="upgrade a ROM with your saved settings; the new ROM lands beside the original")
    p.add_argument("rom")
    p.add_argument("out_dir", nargs="?", help="work folder (default: next to the ROM)")
    p.add_argument("--settings")
    p.add_argument("--base"); p.add_argument("--map"); p.add_argument("--decomp"); p.add_argument("--reports")
    p.set_defaults(fn=cmd_upgrade)
    p = sub.add_parser("port-tree", help="the step by step version of port: export and resolve into an expansion tree you made yourself, no build")
    p.add_argument("rom")
    p.add_argument("tree", help="a pokeemerald-expansion checkout with both packs applied")
    p.add_argument("--base")
    p.add_argument("--map")
    p.add_argument("--decomp")
    p.add_argument("--reports")
    p.set_defaults(fn=cmd_port_tree)
    p = sub.add_parser("build", help="build a finished tree without make's link time optimisation (the way the app does it)")
    p.add_argument("tree")
    p.add_argument("--jobs", type=int)
    p.set_defaults(fn=lambda a: __import__("upc.build_plan", fromlist=["build"]).build(a.tree, a.jobs))
    p = sub.add_parser("source", help="a copy of a converted tree to work in: maps, scripts, flags and pictures with readable names, and notes on what each script does")
    p.add_argument("tree")
    p.add_argument("out", help="a .zip, or a new folder")
    p.add_argument("--name", default="", help="what to call the game in the guide (default: the tree's name)")
    p.add_argument("--github", action="store_true", help="OUT is a small zip for a private GitHub repo that builds the game itself (docs/source.md)")
    p.set_defaults(fn=lambda a: __import__("upc.source_names", fromlist=["save"]).save(a.tree, a.out, a.name, a.github))
    p = sub.add_parser("rules", help="Heart and Soul's play rules (randomiser, Nuzlocke, difficulty) for a game that was compiled from pokeemerald-expansion 1.7 to 1.18")
    p.add_argument("rom")
    p.add_argument("out")
    p.add_argument("--engine", help="a clean checkout of that version of pokeemerald-expansion (default: fetched once and kept)")
    p.add_argument("--jobs", type=int)
    p.set_defaults(fn=cmd_rules)
    p = sub.add_parser("hardmode", help="a copy of a finished ROM with harder trainers, without converting anything")
    p.add_argument("rom")
    p.add_argument("out")
    p.add_argument("--same-teams", action="store_true", help="nobody gets a Pokemon the game didn't give them")
    p.add_argument("--always-hard", action="store_true", help="no Hard Mode line on the options screen, just Hard")
    p.set_defaults(fn=cmd_hardmode)
    p = sub.add_parser("check-env", help="report which build tools are missing and how to install them")
    p.set_defaults(fn=cmd_check_env)
    p = sub.add_parser("inspect", help="identify a ROM")
    p.add_argument("rom")
    p.set_defaults(fn=cmd_inspect)
    p = sub.add_parser("extract", help="extract a FireRed ROM into JSON")
    p.add_argument("rom")
    p.add_argument("out")
    p.set_defaults(fn=cmd_extract)
    p = sub.add_parser("export", help="write ROM-derived content into a pokeemerald-expansion tree (FRLG mode)")
    p.add_argument("rom")
    p.add_argument("tree")
    p.add_argument("--report", help="write the export report as JSON here")
    p.add_argument("--maps", help="comma separated MAP_ constants to export, or 'all' (default: none)")
    p.add_argument("--no-scripts", action="store_true", help="export map.json and layouts only (for scratch trees without the expansion's asm and script files)")
    p.add_argument("--tilesets", action="store_true", help="also export the tilesets of the selected maps (graphics, palettes, metatiles, attributes)")
    p.add_argument("--raw-behaviors", action="store_true", help="keep FireRed metatile behavior ids instead of renumbering them for the expansion (for tools)")
    p.add_argument("--species", action="store_true", help="write the ROM's species stats into the expansion's species data (overrides its values)")
    p.add_argument("--moves", action="store_true", help="write the ROM's move power, type, accuracy, pp and priority")
    p.add_argument("--items", action="store_true", help="write the ROM's item prices")
    p.add_argument("--graphics", action="store_true", help="write species pictures, palettes, icons and footprints, trainer pictures, item icons and overworld sprites into graphics/")
    p.add_argument("--effects", action="store_true", help="write move effects, secondary effect chances and King's Rock into the expansion's moves_info.h")
    p.add_argument("--data", action="store_true", help="every data exporter: --species --moves --items --effects --graphics --learnsets --evolutions --text")
    p.add_argument("--all", action="store_true", help="everything: all maps with scripts and tilesets, trainers, and every --data exporter")
    p.add_argument("--learnsets", action="store_true", help="write level-up learnsets, egg moves and TM/HM/tutor compatibility")
    p.add_argument("--modernise", action="store_true", help="with --base: carry only the species, move, item, learnset and evolution data the hack changed from vanilla FireRed; the rest keeps the expansion's modern values (Fairy types, newer stats and learnsets)")
    p.add_argument("--encounters", action="store_true", help="write wild encounters (land, water, rock smash, fishing) into wild_encounters.json")
    p.add_argument("--music", action="store_true", help="carry over songs the hack added or edited (exact bytes) into data/upc_music.s and the song table")
    p.add_argument("--base", help="the vanilla ROM the hack is built on; lets --music find songs edited in place")
    p.add_argument("--keep-all-species", action="store_true", help="with --species: keep every species the expansion has (by default the families the hack has no member of are switched off, which frees about 10 KB per species)")
    p.add_argument("--include-gens", default="", help="with species pruning: keep these generations whole, e.g. 4,5 or 4-9 or all")
    p.add_argument("--include-forms", default="", help="keep every family that has these forms: regional,mega,gmax,tera")
    p.add_argument("--native-results", help="JSON of hack routine address to the number it should leave in VAR_RESULT, e.g. {\"0x09EC7B69\": 0}; see native_calls_export.json")
    p.add_argument("--hard-generate", nargs="?", const="full", default="", choices=["full", "own"], help="make Hard trainers from rules when the hack has no Hard roster: full may add Pokemon to a team, own keeps every line-up")
    p.add_argument("--hard-roster", help="CSV of Hard mode teams (one row per party member); adds a Difficulty: Hard version of each trainer")
    p.add_argument("--hard-set", default="Modern", choices=["Modern", "Classic"], help="which rule set of the roster to use")
    p.add_argument("--include-species", default="", help="keep the family of these species, comma separated, e.g. Persian,Lucario")
    p.add_argument("--prune-hoenn", action="store_true", help="shrink the Hoenn maps the hack never enters to stubs (frees little; the species switch frees far more)")
    p.add_argument("--prune-sound", action="store_true", help="remove the expansion's songs, voicegroups and samples that nothing uses once the hack's music is in (frees little unless the hack replaces much music)")
    p.add_argument("--no-cries", action="store_true", help="keep the expansion's cries (cries that would take the ROM past 32 MB are left out without this)")
    p.add_argument("--region-map", action="store_true", help="write the Town Map layout (which map section is in each square)")
    p.add_argument("--rules", action="store_true", help="write the type chart, type names and shiny odds")
    p.add_argument("--look", choices=["auto", "own", "words", "expansion"], default="auto", help="with --text: expansion leaves names and texts that only differ in capitals or spacing as the expansion has them; the others write the ROM's to the letter")
    p.add_argument("--text", action="store_true", help="write species, move and item names and descriptions, dex text, height, weight, body colour, held items")
    p.add_argument("--evolutions", action="store_true", help="write the ROM's evolution methods")
    p.add_argument("--data-dry-run", action="store_true", help="with --species/--moves/--items: write nothing, only report where the tree differs from the ROM")
    p.add_argument("--save-converter", action="store_true", help="Emerald hacks: also write <tree>/save-converter, a script that moves the hack's saves into the port (clones pret/pokeemerald once for the save layout)")
    p.add_argument("--decomp", help="Emerald hacks: a pokeemerald source folder to read the save layout from (default: a cached clone)")
    p.set_defaults(fn=cmd_export)
    p = sub.add_parser("audit", help="list every routine the hack changed and whether the port carries it (nothing dropped silently)")
    p.add_argument("rom", help="the hack ROM")
    p.add_argument("--base", required=True, help="the vanilla ROM the hack is built on")
    p.add_argument("--map", required=True, help="that build's pokefirered.map")
    p.add_argument("--markdown", help="write the result as a Markdown report")
    p.add_argument("--report", help="write the result as JSON")
    p.add_argument("--reviews", help="a reviews JSON (upc/reviews/unbound.json) marking routines already read against the expansion")
    p.set_defaults(fn=cmd_audit)
    p = sub.add_parser("savecv", help="convert an old save to a ported game's save (needs the save-converter/map.json that port wrote)")
    p.add_argument("save", help="the old .sav")
    p.add_argument("out", nargs="?", help="the converted .sav to write")
    p.add_argument("--map", required=True, help="the port's save-converter/map.json")
    p.set_defaults(fn=lambda a: __import__("upc.savecv", fromlist=["main"]).main([a.save] + ([a.out] if a.out else []) + ["--map", a.map]))
    p = sub.add_parser("codediff", help="which decomp modules a hack ROM changed against the matching vanilla ROM and its linker map")
    p.add_argument("rom", help="the hack ROM")
    p.add_argument("--base", required=True, help="the vanilla ROM the hack is built on (the decomp's matching build)")
    p.add_argument("--map", required=True, help="that build's pokefirered.map")
    p.add_argument("--disasm", help="print the Thumb instructions that differ for this function, or 'all'")
    p.add_argument("--follow", action="store_true", help="per changed function: which data it now points at, and which hooks jump into new code")
    p.add_argument("--report", help="write the per module result as JSON")
    p.add_argument("--classify", action="store_true", help="sort every changed function (data, constant, retarget, hook, logic), group the hooks by block of new code, and decode the hack's mode dispatch hooks")
    p.add_argument("--markdown", help="with --classify: write the result as a Markdown report")
    p.set_defaults(fn=cmd_codediff)
    p = sub.add_parser("resolve", help="write a hack's changes to known parts of the game (title screen, interface graphics, new game) into the converted tree")
    p.add_argument("--keep", action="append", metavar="SWITCH", help="leave an expansion switch at its modern value instead of the retail one (repeatable), e.g. --keep P_SUMMARY_SCREEN_NATURE_COLORS")
    p.add_argument("--shiny-odds", type=int, default=16, metavar="N", help="shiny chance N/65536 (default 16 = 1 in 4096 like Gen 6+; 8 = 1 in 8192 like Gen 3). Left alone if the hack changed its own odds")
    p.add_argument("--look", choices=["auto", "own", "words", "expansion"], default="auto", help="whose menus and wording the port has: own (the default, also called auto) keeps the game's battle messages, texts, letters and its own summary screen, Pokedex and map name sign; words keeps the texts but has the new engine's screens; expansion has the new engine's for both")
    p.add_argument("--keep-intro", action="store_true", help="keep the expansion's own opening splash screen (off by default so a port boots like the original game)")
    p.add_argument("--difficulty", default="menu", choices=["menu", "normal", "hard"], help="with Hard trainers: ask at new game (default), or fix the difficulty")
    p.add_argument("rom", help="the hack ROM")
    p.add_argument("tree", help="the converted pokeemerald-expansion tree")
    p.add_argument("--base", required=True, help="the vanilla ROM the hack is built on")
    p.add_argument("--map", required=True, help="that build's pokefirered.map")
    p.add_argument("--decomp", help="the pokefirered checkout the map came from (default: the map's folder); finds assets that have no symbol")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--report", help="write the title screen and interface graphics results as JSON here")
    p.set_defaults(fn=cmd_resolve)
    p = sub.add_parser("battle-mode", help="compile both rule sets into a converted tree and choose between them at run time")
    p.add_argument("tree", help="the converted pokeemerald-expansion tree")
    p.add_argument("--screen", action="store_true", help="also start new games with the CLASSIC / MODERN screen, skipping the Oak intro")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(fn=cmd_battle_mode)
    p = sub.add_parser("doctor", help="report what in a ROM cannot be mapped or exported (unmapped constants, hack signs)")
    p.add_argument("rom")
    p.add_argument("tree", nargs="?", help="optional expansion checkout: also dry-run every exporter against it")
    p.add_argument("--json", help="write the full report as JSON here")
    p.set_defaults(fn=cmd_doctor)
    p = sub.add_parser("sizes", help="where the bytes in a built ROM went, by source folder, from its linker map")
    p.add_argument("map", help="pokefirered.map of the converted build")
    p.add_argument("--base", help="the map of an unmodified expansion build, to show what the export added")
    p.set_defaults(fn=cmd_sizes)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())


def console_main() -> None:
    """The `upc` command that pip installs."""
    raise SystemExit(main())
