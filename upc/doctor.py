"""`upc doctor ROM [TREE]`: what in this ROM can be carried into the expansion and what cannot.

The report has four parts: the ROM's identity, which tables could be found (and where), values in those tables that have
no counterpart in the expansion (unmapped constants), and signs of binary hacks (non-vanilla hash, expanded ROM, tables
moved past the original 16 MB, script commands or specials the translator does not know). With a TREE the exporters are
also run as a dry run and the number of fields that would change is listed. Exit status is 1 when something would be lost.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import emerald, firered, firered_data as fd, scripts, translate
from .export import TABLES
from .export_effects import EFFECTS
from .rom import Rom, RomError

ORIGINAL_SIZE = 0x1000000
KNOWN_NOT_EXPORTED = [
    "Pokedex, type icons and other interface graphics (upc resolve carries them, given the vanilla build and its map), overworld sprite animations and the Pokedex picture offsets (species pictures, palettes, icons, footprints, trainer front pictures, item icons and overworld sprite sheets are carried)",
    "sound effects and sound driver changes (added songs are carried by --music; edited songs and cries need --base too)",
    "species picture animations (the front and back picture sizes and offsets are carried)",
    "the expansion's other move flags and fields (category, contest data, animations, Z-moves; the type based physical and special split is the expansion's own B_PHYSICAL_SPECIAL_SPLIT setting)",
    "item hold effects, field and battle use, pockets (only price, name and description are carried)",
    "all machine code except what --rules reads (type chart, type names, shiny odds, enemy elevation): engine changes, new battle mechanics, inserted routines; docs/gaps.md ranks what real hacks change",
    "experience tables, Pokedex order tables, item effects (healing amounts), and the screens the expansion draws with its own art (summary screen, bag, shop)",
    "region map section positions and sizes, region map graphics (the layout grids are carried by --region-map, section names by --text)",
]


def _table(rep: dict, name: str, fn):
    try:
        v = fn()
    except RomError as e:
        rep["tables"][name] = {"found": False, "error": str(e)}
        return None
    except Exception as e:  # a damaged table must not stop the rest of the report
        rep["tables"][name] = {"found": False, "error": f"{type(e).__name__}: {e}"}
        return None
    rep["tables"][name] = {"found": True}
    return v


def _unmapped(kind: str, ids, bucket: dict, where: str) -> None:
    for i in ids:
        if i and str(i) not in TABLES[kind]:
            bucket.setdefault(kind, {}).setdefault(where, set()).add(i)


def _extensions(rom: Rom, trainers: list | None) -> list[str]:
    """Tables a hack made longer than the retail ones. The readers have fixed retail sizes, so say what is left behind."""
    from . import export_music, firered_gfx as fg
    out = []
    try:
        n = fg.species_pic_entries(rom)
        if n > fg.ICON_TABLE_ENTRIES:
            out.append(f"the species picture table has {n} entries, retail has {fg.ICON_TABLE_ENTRIES}: stats, learnsets and "
                       "evolutions of added species are carried where the expansion has a species of that name, their pictures "
                       "and text are not")
    except RomError:
        pass  # the species graphics table check reports it
    if trainers:
        end, extra = trainers[0]["offset"] + len(trainers) * firered.TRAINER_STRUCT, 0
        while end + firered.TRAINER_STRUCT <= rom.size and rom.u8(end) < 4 and 0 < rom.u32(end + 32) <= 6 \
                and rom.u32(end + 24) <= 1 and rom.ptr_at(end + 36) is not None:
            end, extra = end + firered.TRAINER_STRUCT, extra + 1
        if extra:
            out.append(f"{extra} trainers follow the {firered.NUM_TRAINERS} retail ones: they are not carried")
    _, songs = export_music.find_song_table(rom.data)
    if songs > export_music.VANILLA_IDS:
        out.append(f"the song table has {songs} entries, retail has {export_music.VANILLA_IDS}: the added songs need "
                   "export --music")
    return out


def run(rom: Rom, tree: Path | None = None) -> dict:
    rep: dict = {"rom": {"file": rom.name, "game_code": rom.game_code, "revision": rom.revision, "size": rom.size,
                         "sha1": rom.sha1, "identified": rom.known_name},
                 "tables": {}, "unmapped": {}, "hack_signs": [], "problems": []}
    if rom.is_rse_family:
        rep["info"] = []
        emerald.report(rom, rep)
        if tree is not None:
            rep["info"].append("the tree was ignored: there is no dry run for this game yet")
        return rep
    if not rom.is_firered_family:
        rep["problems"].append(f"{rom.game_code} is not a FireRed/LeafGreen or Ruby/Sapphire/Emerald ROM, nothing can be exported")
        rep["not_exported"] = []
        rep["verdict"] = "cannot export this ROM"
        return rep
    rep["info"] = []
    if not rom.known_name:
        rep["info"].append("hash is not a known clean retail dump (a hack, a decomp build or an unlisted dump): "
                           "code and graphics changes cannot be seen from data, only table values and scripts are checked")
    if rom.size > ORIGINAL_SIZE:
        rep["hack_signs"].append(f"ROM is {rom.size // 1024 // 1024} MB, the original is 16 MB (expanded ROM)")

    species = _table(rep, "species", lambda: firered.read_species(rom))
    moves = _table(rep, "moves", lambda: firered.read_moves(rom))
    items = _table(rep, "items", lambda: firered.read_items(rom))
    trainers = _table(rep, "trainers", lambda: firered.read_trainers(rom))
    maps = _table(rep, "maps", lambda: firered.read_maps(rom))
    lu = _table(rep, "level_up_learnsets", lambda: fd.read_level_up(rom))
    tm = _table(rep, "tmhm_learnsets", lambda: fd.read_tmhm_learnsets(rom))
    tut = _table(rep, "tutor_learnsets", lambda: fd.read_tutors(rom))
    from . import firered_gfx as fg
    _table(rep, "species_graphics", lambda: fg.read_species_graphics(rom))
    _table(rep, "trainer_graphics", lambda: fg.read_trainer_graphics(rom))
    try:
        pic_count = fg.trainer_pic_count(rom)
    except Exception:  # noqa: BLE001 - the table check above already reports it
        pic_count = 148
    _table(rep, "item_icons", lambda: fg.read_item_icons(rom))
    _table(rep, "object_graphics", lambda: fg.read_object_graphics(rom))
    _table(rep, "pic_coordinates", lambda: fg.read_pic_coords(rom))
    egg = _table(rep, "egg_moves", lambda: fd.read_egg_moves(rom))
    evo = _table(rep, "evolutions", lambda: fd.read_evolutions(rom))
    mdesc = _table(rep, "move_descriptions", lambda: fd.read_move_descriptions(rom))
    _table(rep, "item_descriptions", lambda: fd.read_item_descriptions(rom))
    _table(rep, "dex_entries", lambda: fd.read_dex_entries(rom))
    classes = _table(rep, "trainer_classes", lambda: fd.read_trainer_classes(rom))
    from . import export_encounters as ee
    wild = _table(rep, "wild_encounters", lambda: ee.read_wild(rom))

    for note in _extensions(rom, trainers):
        rep["hack_signs"].append(note)

    u: dict = {}
    for s in species or []:
        _unmapped("species", [s["id"]] if s["id"] and not s["name"].startswith("?") and s["id"] < 252 else [], u, "species table")
        _unmapped("items", [s["held_item1"], s["held_item2"]], u, "species held items")
        for k in ("ability1", "ability2"):
            if s[k] and str(s[k]) not in json.loads((Path(__file__).parent / "data" / "species_tables.json").read_text())["abilities"]:
                u.setdefault("abilities", {}).setdefault("species abilities", set()).add(s[k])
    for mv in moves or []:
        if mv["id"] and str(mv["id"]) in TABLES["moves"] and mv["effect"] and str(mv["effect"]) not in EFFECTS["effects"]:
            u.setdefault("move_effect", {}).setdefault("moves", set()).add(f"{mv['effect']} (move {mv['id']})")
    for t in trainers or []:
        if str(t["id"]) not in TABLES["trainers"] or not t["name"] or not t["party"] or t["trainer_class"] < 57:
            continue  # unnamed slots and the Emerald-era trainers left in the table (classes below 57) are never exported
        _unmapped("trainer_class", [t["trainer_class"]], u, "trainers")
        if t["pic"] >= pic_count:  # pictures inside the ROM's own table are registered by the export
            _unmapped("trainer_pic", [t["pic"]], u, "trainers")
        _unmapped("trainer_music", [t["gender_music"] & 0x7F], u, "trainers")
        _unmapped("items", t["items"], u, "trainer bag items")
        for m in t["party"]:
            _unmapped("species", [m["species"]], u, "trainer parties")
            _unmapped("items", [m.get("held_item", 0)], u, "trainer held items")
            _unmapped("moves", m.get("moves", []), u, "trainer moves")
    for sp, lst in (lu or {}).items():
        _unmapped("moves", [m for _, m in lst], u, "level-up learnsets")
    for sp, lst in (tm or {}).items():
        _unmapped("moves", lst, u, "TM/HM learnsets")
    for sp, e in (egg or {}).items():
        _unmapped("moves", e, u, "egg moves")
    for sp, lst in (evo or {}).items():
        for e in lst:
            _unmapped("species", [e["species"]], u, "evolution targets")
            if e["method"] not in fd.FR_EVO_METHODS:
                u.setdefault("evolution_methods", {}).setdefault("evolutions", set()).add(e["method"])
            elif e["method"] in (6, 7):
                _unmapped("items", [e["param"]], u, "evolution items")
    added_wild = set()
    for w in wild or []:
        if f"{w['group']}.{w['num']}" not in __import__("upc.export_encounters", fromlist=["MAPS"]).MAPS:
            added_wild.add(f"{w['group']}.{w['num']}")
        for k in ("land_mons", "water_mons", "rock_smash_mons", "fishing_mons"):
            if k in w:
                _unmapped("species", [m["species"] for m in w[k]["mons"]], u, "wild encounters")
    from .export_maps import T as MT
    added = set()
    for m in (maps or {}).get("maps", []):
        if f"{m['group']}.{m['num']}" not in MT["maps"]:
            added.add(f"{m['group']}.{m['num']}")
        if str(m["music"]) not in MT["music"] and m["music"] != 0xFFFF and m["music"] < 347:
            u.setdefault("music", {}).setdefault("map headers", set()).add(m["music"])
        if str(m["weather"]) not in MT["weather"]:
            u.setdefault("weather", {}).setdefault("map headers", set()).add(m["weather"])
        if str(m["map_type"]) not in MT["map_type"]:
            u.setdefault("map_type", {}).setdefault("map headers", set()).add(m["map_type"])
    if classes is not None:
        for cid, c in classes.items():
            if str(cid) not in TABLES["trainer_class"]:
                u.setdefault("trainer_class", {}).setdefault("class names", set()).add(cid)
    rep["unmapped"] = {k: {w: sorted(map(str, v))[:20] for w, v in d.items()} for k, d in u.items()}
    if added_wild:
        rep.setdefault("info", []).append(f"{len(added_wild)} wild encounter headers belong to those added maps and are carried with them")
    if added:
        rep.setdefault("info", []).append(f"{len(added)} maps are not in the FireRed map list (added by the hack); the new-maps export (--maps all) carries them")

    # scripts: commands and specials the translator does not know are the usual mark of a script-engine hack
    if maps:
        res = scripts.decode_all(rom, maps)
        rep["scripts"] = {"decoded": len(res["scripts"]), "errors": len(res["errors"])}
        if res["errors"]:
            rep["hack_signs"].append(f"{len(res['errors'])} scripts do not decode with vanilla commands (new script commands?)")
            rep["scripts"]["error_samples"] = [f"0x{e['offset']:x}: {e['error']}" for e in res["errors"][:5]]
        tr = translate.translate_all(rom, res)
        kinds: dict[str, int] = {}
        for i in tr.issues:
            kinds[i["kind"]] = kinds.get(i["kind"], 0) + 1
        rep["scripts"]["translation_issues"] = kinds
        rep["scripts"]["translation_issue_samples"] = [i["message"] for i in tr.issues[:5]]
    for name, info in rep["tables"].items():
        if not info["found"]:
            rep["problems"].append(f"{name}: {info['error']} (table repointed, moved or edited at its start)")

    if tree is not None:
        rep["dry_run"] = _dry_run(rom, Path(tree))
    rep["not_exported"] = KNOWN_NOT_EXPORTED
    lost = bool(rep["problems"] or rep["unmapped"] or rep["hack_signs"])
    rep["verdict"] = "some content would be lost" if lost else "everything the exporter reads was found and mapped"
    return rep


def _dry_run(rom: Rom, tree: Path) -> dict:
    from . import export_effects as ee_, export_graphics as eg_, export_encounters as ee, export_learnsets as el, export_region_map as er, export_species as es, export_text as et
    out = {}
    for name, fn in (("species", es.export_species), ("moves", es.export_moves), ("items", es.export_items),
                     ("level_up", el.export_level_up), ("egg_moves", el.export_egg_moves),
                     ("teachables", el.export_teachables), ("evolutions", el.export_evolutions),
                     ("encounters", ee.export_encounters), ("species_text", et.export_species_text),
                     ("moves_text", et.export_moves_text), ("items_text", et.export_items_text),
                     ("abilities_text", et.export_abilities_text), ("classes", et.export_classes), ("mapsec_names", et.export_mapsec_names), ("region_map", er.export_region_map),
                     ("tmhm_moves", el.export_tmhm_moves), ("move_effects", ee_.export_move_effects), ("graphics", eg_.export_graphics), ("trainer_graphics", eg_.export_trainer_graphics),
                     ("item_graphics", eg_.export_item_graphics), ("object_graphics", eg_.export_object_graphics), ("pic_coords", eg_.export_pic_coords)):
        try:
            r = fn(rom, tree, dry_run=True)
            out[name] = r["difference_counts"]
            if name == "region_map" and (r["conflicts"] or r["unmapped"]):  # {} alone would read as "all the same"
                out[name] = {**out[name], "not_compared": len(r["conflicts"]) + len(r["unmapped"])}
        except Exception as e:
            out[name] = f"failed: {type(e).__name__}: {e}"
    return out


def render(rep: dict) -> str:
    L = []
    r = rep["rom"]
    L.append(f"ROM      {r['file']} ({r['size']} bytes) code={r['game_code']} rev={r['revision']}")
    L.append(f"identity {r['identified'] or 'not a known clean retail dump'}")
    for i in rep.get("info", []):
        L.append(f"INFO     {i}")
    if rep["tables"]:
        ok = [n for n, i in rep["tables"].items() if i["found"]]
        L.append(f"tables   found {len(ok)} of {len(rep['tables'])}: " + ", ".join(ok))
    for n, t in rep["tables"].items():
        if "offset" in t:  # the Ruby/Sapphire/Emerald reader says where each table is and how long
            sample = f" ({', '.join(t['sample'])})" if t.get("sample") else ""
            L.append(f"TABLE    {n}: 0x{t['offset']:x}, {t['entries']} entries{sample}")
    for p in rep["problems"]:
        L.append(f"PROBLEM  {p}")
    for kind, d in rep["unmapped"].items():
        for where, vals in d.items():
            L.append(f"UNMAPPED {kind} in {where}: {', '.join(vals)}")
    for h in rep["hack_signs"]:
        L.append(f"HACK?    {h}")
    if "scripts" in rep:
        s = rep["scripts"]
        L.append(f"scripts  {s['decoded']} decoded, {s['errors']} errors, translation issues {s['translation_issues']}")
    if "dry_run" in rep:
        L.append("dry run  fields that would change in the tree (an expansion built from vanilla data differs from vanilla FireRed in places):")
        for k, v in rep["dry_run"].items():
            L.append(f"         {k}: {v}")
    if rep.get("not_exported"):
        L.append("not carried by the exporter (always): " + "; ".join(rep["not_exported"]))
    L.append(f"verdict  {rep['verdict']}")
    return "\n".join(L)
