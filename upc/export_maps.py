"""Slice B exporter: map.json, layouts and layout block data for the expansion's FRLG maps.

Everything numeric comes from the ROM and is named through upc/data/frlg_maps.json (built by
tools/gen_map_tables.py from the two decomps). Script labels and LOCALID names are NOT in a ROM, so for
events that exist at the same position in the expansion's own FRLG map they are taken from there; others
get a generated label and are reported. Script bodies, text, tilesets and graphics are not exported yet.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import firered
from .export import TABLES as FRTABLES
from . import literals
from .rom import Rom

T = json.loads((Path(__file__).parent / "data" / "frlg_maps.json").read_text())
DIRS = {1: "down", 2: "up", 3: "left", 4: "right", 5: "dive", 6: "emerge"}
FACING = ["BG_EVENT_PLAYER_FACING_ANY", "BG_EVENT_PLAYER_FACING_NORTH", "BG_EVENT_PLAYER_FACING_SOUTH",
          "BG_EVENT_PLAYER_FACING_EAST", "BG_EVENT_PLAYER_FACING_WEST"]


TREE_VARS: tuple[dict[str, int], set[str]] | None = None  # the target tree's numbered vars, and every var it defines


BERRY_TREES_COUNT = 128  # include/constants/berry.h, same in FRLG and the expansion


def _tree_vars(text: str) -> tuple[dict[str, int], set[str]]:
    numbered = {n: int(v, 16) for n, v in re.findall(r"#define\s+(VAR_\w+)\s+(0x[0-9A-Fa-f]+)", text)}
    return numbered, set(re.findall(r"#define\s+(VAR_\w+)", text))


def _var_name(v: int, vanilla: str | None, numbered: dict[str, int], defined: set[str]) -> str:
    """The retail name where the tree defines it (it may do so as an expression, as for the temporary vars), unless the tree
    gives that name another number. Otherwise the tree's own name for the number."""
    if vanilla in defined and numbered.get(vanilla, v) == v:
        return vanilla
    return next((n for n, x in numbered.items() if x == v), hex(v))


ALIAS_PAGES: set[int] = set()   # set per ROM by the exporter: pages that are FireRed's own table


def _object_gfx(o: dict, rep: dict) -> str:
    """An object's graphics: FireRed's name, or the bare 16-bit id of a hack's paged sprite (its high byte is in the
    template's padding), which `export_new_objects` turns into a new sprite."""
    hi = o.get("graphics_hi", 0)
    if hi in ALIAS_PAGES:
        hi = 0
    if 0 < hi < 255:
        return str(o["graphics_id"] + 256 * hi)
    if hi == 255 and o["graphics_id"] < 16:         # page 255: the sprite is the one named by variable 0x4080 and on
        return f"OBJ_EVENT_GFX_UPC_VAR_{o['graphics_id']:X}"
    if o["graphics_id"] == 0 and "OBJ_EVENT_GFX_RED_NORMAL" not in VALID.get("gfx", ()):
        return "0"              # FireRed's sprite 0 is the player; the expansion's is Emerald's
    n = _name("gfx", o["graphics_id"], rep)
    # four sprites FireRed never uses are not in the expansion, and hacks draw their own people there: the number stays, for
    # export_new_objects to make a sprite of
    return str(o["graphics_id"]) if VALID.get("gfx") and n.startswith("OBJ_") and n not in VALID["gfx"] else n


def _name(kind: str, v: int, rep: dict, fallback=None) -> str:
    if kind == "vars" and TREE_VARS is not None:
        return _var_name(v, T[kind].get(str(v)), *TREE_VARS)
    n = T[kind].get(str(v))
    if n is None and kind == "music":
        from . import export_music
        n = export_music.NEW_SONGS.get(v)
    if n is None:
        rep.setdefault("unmapped_" + kind, set()).add(v)
        if kind == "music" and fallback is None:  # a bare number is not a song the build knows
            return "MUS_NONE"
        return fallback if fallback is not None else str(v)
    return n


from . import export_newmaps  # noqa: E402


def _mapsec_ids(tree: Path) -> set[str]:
    """The map sections the build defines. The expansion generates include/constants/region_map_sections.h from this JSON,
    so the JSON is the authority (the header on disk can be stale)."""
    f = tree / "src/data/region_map/region_map_sections.json"
    try:
        return {m["id"] for m in json.loads(f.read_text())["map_sections"]}
    except (OSError, ValueError, KeyError):
        return set()


# FireRed movement types under the expansion's name, or the nearest it has
_MOVEMENT_ALTS = {0x44: ("MOVEMENT_TYPE_JOG_IN_PLACE_DOWN",), 0x45: ("MOVEMENT_TYPE_JOG_IN_PLACE_UP",), 0x46: ("MOVEMENT_TYPE_JOG_IN_PLACE_LEFT",),
                  0x47: ("MOVEMENT_TYPE_JOG_IN_PLACE_RIGHT",), 0x4D: ("MOVEMENT_TYPE_FACE_DOWN",), 0x4E: ("MOVEMENT_TYPE_FACE_DOWN",),
                  0x4F: ("MOVEMENT_TYPE_FACE_DOWN",)}


def _checked(name: str, valid_key: str, rep: dict, fallback: str, alts=()) -> str:
    """A constant the target tree defines: the name itself, an alternative spelling (the expansion's MUS_RG_ songs), or the
    fallback, reported. No check when the tree's constants are unknown."""
    valid = VALID.get(valid_key)
    if not valid or name in valid or not name[:1].isalpha():
        return name
    for a in alts:
        if a in valid:
            return a
    rep.setdefault("renamed_" + valid_key, set()).add(name)
    return fallback


def _cname(ent, group: int | None = None, num: int | None = None) -> str:
    """The expansion's constant for a FireRed map entry (some FRLG maps are renamed, e.g. MAP_UNION_ROOM_FRLG). A map the
    expansion does not have (a hack's own) gets a placeholder constant that `_write_unmapped_maps` defines."""
    if ent:
        return ent.get("exp_const") or ent["const"]
    if group is None:
        return "MAP_UNDEFINED"
    from . import translate
    translate.UNMAPPED_MAP_REFS.add((group, num))
    return f"MAP_UPC_UNMAPPED_{group}_{num}"


_VALID_ITEMS: set[str] = set()


VALID: dict[str, set[str]] = {}  # constants the target tree defines, set by export_maps (empty = no check)


def _flag(v: int, rep: dict) -> str:
    if v == 0:
        return "0"
    from .export_scripts import trainer_flag
    if t := trainer_flag(v):
        return t
    n = _name("flags", v, rep, hex(v))
    valid = VALID.get("flags")
    if valid and n not in valid:  # an alias FireRed defines but the expansion does not
        for alt in T["flag_aliases"].get(str(v), []):
            if alt in valid:
                return alt
        rep.setdefault("unknown_flags", set()).add(n)
    return n


class _queues(dict):
    """Stock events by position. Several events can share a position, so each lookup consumes the next one."""

    def __init__(self, items, key):
        super().__init__()
        for it in items:
            self.setdefault(key(it), []).append(it)

    def take(self, key):
        q = self.get(key)
        return q.pop(0) if q else None


SIZES: dict[tuple[int, int], tuple[int, int]] = {}      # (group, number) -> width and height, set by export_maps


def _never_meets(m: dict, c: dict) -> bool:
    """A neighbour that starts past the end of this map's edge. Nobody can walk into it, and filling in the part that would show
    writes outside the map's memory."""
    here, there = SIZES.get((m["group"], m["num"])), SIZES.get((c["group"], c["map"]))
    if not here or not there or c["direction"] not in (1, 2, 3, 4):
        return False
    k = 0 if c["direction"] in (1, 2) else 1
    return c["offset"] >= here[k] + 8 or c["offset"] + there[k] <= -7


def map_json(m: dict, ent: dict, rom: Rom, rep: dict, plan=None) -> dict:
    exp = ent["exp"]
    mkey = f"{m['group']}.{m['num']}"
    roots = plan.maps[mkey]["root_label"] if plan else {}
    stock_obj = _queues(exp["objects"], lambda o: (o["x"], o["y"]))
    stock_coord = _queues(exp["coords"], lambda o: (o["x"], o["y"], o.get("var_value")))
    stock_bg = _queues(exp["bgs"], lambda o: (o["x"], o["y"]))
    tail = bytes.fromhex(m["tail"])
    out = {
        "id": ent.get("exp_const") or ent["const"], "name": exp["name"],
        "layout": T["layouts"].get(str(m["layout_id"]), {}).get("exp_id", "LAYOUT_UNKNOWN_%d" % m["layout_id"]),
        "music": (lambda n: _checked(n, "music", rep, "MUS_NONE", ("MUS_RG_" + n[4:],)))(_name("music", m["music"], rep)) if m["music"] != 0xFFFF else "MUS_NONE",
        "region": "REGION_KANTO",
        "region_map_section": _checked(_name("mapsec", m["region_section"], rep), "mapsec", rep, "MAPSEC_NONE"),
        "requires_flash": bool(m["cave"]),
        "weather": _name("weather", m["weather"], rep),
        "map_type": _name("map_type", m["map_type"], rep),
        "allow_cycling": bool(tail[0]),
        "allow_escaping": bool(tail[1] & 1),
        "allow_running": bool(tail[1] >> 1 & 1),
        "show_map_name": bool(tail[1] >> 2),
        "floor_number": tail[2] - 256 if tail[2] > 127 else tail[2],
        "battle_scene": _name("battle_scene", tail[3], rep),
    }
    if m.get("connections") is not None:
        out["connections"] = []
        for c in m["connections"]:
            if c["direction"] not in DIRS:  # not a real connection (a hack's table that runs on into other data)
                rep.setdefault("dropped_connections", []).append(f"{m.get('name', '?')} direction {c['direction']}")
                continue
            if _never_meets(m, c):
                rep.setdefault("dropped_connections", []).append(f"{m['group']}.{m['num']} direction {c['direction']}: the maps do not touch")
                continue
            tgt = T["maps"].get(f"{c['group']}.{c['map']}")
            out["connections"].append({"map": _cname(tgt, c["group"], c["map"]), "offset": c["offset"],
                                       "direction": DIRS.get(c["direction"], str(c["direction"]))})
    ev = m.get("events", {"objects": [], "warps": [], "coords": [], "bgs": []})
    objs = []
    for i, o in enumerate(ev["objects"]):
        if o["kind"] == 255:  # FRLG clone object: target local id at +8, map num at +12, map group at +14
            st = stock_obj.take((o["x"], o["y"]))
            tgt = T["maps"].get(f"{o['trainer_range_or_berry']}.{o['trainer_type']}")
            objs.append({"type": "clone", "graphics_id": _name("gfx", o["graphics_id"], rep), "x": o["x"], "y": o["y"],
                         "target_local_id": (st or {}).get("target_local_id") or str(o["elevation"]),
                         "target_map": _cname(tgt, o["trainer_range_or_berry"], o["trainer_type"])})
            continue
        st = stock_obj.take((o["x"], o["y"]))
        d = {}
        lname = plan.local_name(mkey, i) if plan else (st or {}).get("local_id")
        if lname:
            d["local_id"] = lname
        elif o["local_id"] != i + 1:
            rep.setdefault("object_local_id_not_sequential", []).append(f"{ent['const']}#{i}")
        if o["kind"] != 0:
            rep.setdefault("object_kind_unknown", []).append(f"{ent['const']}#{i}")
        d.update({
            "type": "object", "graphics_id": _object_gfx(o, rep),
            "x": o["x"], "y": o["y"], "elevation": o["elevation"],
            "movement_type": _checked(_name("movement", o["movement_type"], rep), "movement", rep, "MOVEMENT_TYPE_NONE", _MOVEMENT_ALTS.get(o["movement_type"], ())),
            "movement_range_x": o["movement_range"] & 0xF, "movement_range_y": o["movement_range"] >> 4,
            "trainer_type": _name("trainer_type", o["trainer_type"], rep),
            "trainer_sight_or_berry_tree_id": str(o["trainer_range_or_berry"]),
        })
        if str(d["graphics_id"]).startswith("OBJ_EVENT_GFX_BERRY_TREE") and o["trainer_range_or_berry"] >= BERRY_TREES_COUNT:
            # berryTrees[] has no bounds check: a larger id writes past the array and corrupts the save
            rep.setdefault("berry_tree_id_out_of_range", []).append(f"{ent['const']}#{i}: {o['trainer_range_or_berry']}")
            d["trainer_sight_or_berry_tree_id"] = "0"
        if o["script_offset"] is None:
            d["script"] = "0x0"
        elif ("obj", i) in roots:
            d["script"] = roots[("obj", i)]
        elif st and st.get("script"):
            d["script"] = st["script"]
        else:
            d["script"] = f"{exp['name']}_EventScript_{o['script_offset']:06X}"
            rep.setdefault("generated_script_labels", []).append(d["script"])
        d["flag"] = _flag(o["flag"], rep)
        objs.append(d)
    out["object_events"] = objs
    out["warp_events"] = []
    for w in ev["warps"]:
        tgt = T["maps"].get(f"{w['dest_group']}.{w['dest_map']}")
        dyn = w["dest_group"] == 0x7F and w["dest_map"] == 0x7F
        out["warp_events"].append({"x": w["x"], "y": w["y"], "elevation": w["elevation"],
                                   "dest_map": "MAP_DYNAMIC" if dyn else _cname(tgt, w["dest_group"], w["dest_map"]),
                                   "dest_warp_id": "WARP_ID_DYNAMIC" if dyn and w["warp_id"] == 0x7F else str(w["warp_id"])})
    out["coord_events"] = []
    for c in ev["coords"]:
        st = stock_coord.take((c["x"], c["y"], str(c["trigger_value"])))
        label = roots.get(("coord", len(out["coord_events"]))) or (st or {}).get("script") or (f"{exp['name']}_EventScript_{c['script_offset']:06X}" if c["script_offset"] else "0x0")
        if not st and ("coord", len(out["coord_events"])) not in roots:
            rep.setdefault("generated_script_labels", []).append(label)
        out["coord_events"].append({"type": "trigger", "x": c["x"], "y": c["y"], "elevation": c["elevation"],
                                    "var": _name("vars", c["trigger_var"], rep, hex(c["trigger_var"])),
                                    "var_value": str(c["trigger_value"]), "script": label})
    out["bg_events"] = []
    for bk, b in enumerate(ev["bgs"]):
        base = {"x": b["x"], "y": b["y"], "elevation": b["elevation"]}
        if b["kind"] in (5, 6, 7):          # FireRed takes all three for a hidden item
            raw = bytes.fromhex(b["data"])
            item, flag_idx, qu = int.from_bytes(raw[:2], "little"), raw[2], raw[3]
            iname = FRTABLES["items"].get(str(item), f"ITEM_{item}")
            if _VALID_ITEMS and iname not in _VALID_ITEMS:  # an item id a hack uses that the expansion has no constant for
                rep.setdefault("unknown_hidden_items", []).append(f"{ent['const']}: {iname}")
                iname = "ITEM_NONE"
            out["bg_events"].append({"type": "hidden_item", **base,
                                     "item": iname,
                                     "flag": _flag(1000 + flag_idx, rep), "quantity": qu & 0x7F, "underfoot": bool(qu >> 7)})
        elif b["kind"] <= 4:
            st = stock_bg.take((b["x"], b["y"]))
            label = roots.get(("bg", bk)) or (st or {}).get("script") or (f"{exp['name']}_EventScript_{b['script_offset']:06X}" if b["script_offset"] else "0x0")
            if not st and ("bg", bk) not in roots:
                rep.setdefault("generated_script_labels", []).append(label)
            out["bg_events"].append({"type": "sign", **base, "player_facing_dir": FACING[b["kind"]], "script": label})
        else:
            rep.setdefault("bg_kind_unsupported", []).append(f"{ent['const']}:{b['kind']}")
    return out


_UNMAPPED_BEGIN = "    // UPC unmapped maps begin"
_UNMAPPED_END = "    // UPC unmapped maps end"


def _write_unmapped_maps(tree: Path, refs: set) -> list[str]:
    """Scripts of a hack can warp to maps the expansion does not have. Each gets a placeholder constant that equals MAP_DYNAMIC
    (a warp there uses the dynamic warp data), so the tree compiles; the list says which warps need a real map."""
    p = Path(tree) / "include/constants/maps.h"
    if not p.exists():
        return []
    text = p.read_text()
    text = re.sub(re.escape(_UNMAPPED_BEGIN) + r".*?" + re.escape(_UNMAPPED_END) + r"\n", "", text, flags=re.S)
    names = [f"MAP_UPC_UNMAPPED_{g}_{n}" for g, n in sorted(refs)]
    if names:
        block = _UNMAPPED_BEGIN + "\n" + "".join(f"    {n} = (0x7F | (0x7F << 8)),\n" for n in names) + _UNMAPPED_END + "\n"
        m = re.search(r"^[ \t]*MAP_UNDEFINED\s*=.*\n", text, re.M)
        if not m:
            return []
        text = text[:m.end()] + block + text[m.end():]
    p.write_text(text)
    return names


def _export_scripts(rom: Rom, maps: dict, tree: Path, only: set[str] | None, rep: dict):
    """Slice 1: write per-map script files, the shared file and fix up the files that stay (see export_scripts)."""
    from . import export_scripts as xs
    from . import scripts as scr
    from . import translate
    from . import export_item_scripts as xi
    from . import export_newgame_script as xn
    from . import export_step_scripts as xw
    from . import export_engine_scripts as xe
    items = xi.read_item_scripts(rom)
    if items:
        maps = {**maps, "maps": maps["maps"] + [xi.pseudo_map(items)]}
    steps = xw.read_step_scripts(rom)
    if steps:
        maps = {**maps, "maps": maps["maps"] + [xw.pseudo_map(steps)]}
    first = xn.read(rom)
    if first:
        maps = {**maps, "maps": maps["maps"] + [xn.pseudo_map(first)]}
    engine = xe.read(rom)
    if engine:
        maps = {**maps, "maps": maps["maps"] + [xe.pseudo_map(engine)]}
    translate.specials.load_tree(tree)
    translate.specials.correct_from_rom(rom)
    translate.UNMAPPED_MAP_REFS.clear()
    from . import relink
    relink.begin(rom)
    from . import own_choices
    own_choices.begin()
    own, plain = {}, maps
    while True:                    # the hack's own routines start scripts too, and those can run more routines
        decoded = scr.decode_all(rom, maps)
        found = relink.script_roots(rom, decoded["scripts"])
        if found <= set(own.values()):
            break
        own = {k: v for k, v in enumerate(sorted(found | set(own.values())))}
        maps = {**plain, "maps": plain["maps"] + [relink.pseudo_map({k: v & 0x1FFFFFF for k, v in own.items()})]}
    plan = xs.Plan(rom, maps, decoded, T, tree, only)
    files, srep = plan.render()
    # only the maps whose script file is written are replaced: a map the hack's table lacks keeps its stock scripts
    names = {Path(rel).parent.name for rel in files if rel.startswith("data/maps/") and rel.endswith("/scripts.inc")}
    stock = xs.stock_blocks_of(tree, names)  # read before the files are replaced
    for rel, text in files.items():
        p = Path(tree) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    new_labels = {m for t in files.values() for m in xs.scan_labels_text(t)}
    if other := scr.replaced_commands(rom, decoded):
        srep["commands_of_its_own"] = other
    srep["reconcile"] = xs.reconcile(tree, stock, new_labels, names)
    xs.hook_includes(tree)
    xs.install_helpers(tree, rom)
    srep["choice_boxes"] = own_choices.install(tree)
    srep["relinked_code"] = relink.install(rom, tree, lambda i: plan.song_name(i) and plan._defined("song", plan.song_name(i), i),
                                          {v: plan.maps[relink.OWNER]["root_label"][("bg", k)] for k, v in own.items()} if own else {},
                                          {n[1] | 0x08000000: label for n, label in plan.node_label.items() if n[0] == "text"})
    srep["item_scripts"] = xi.install(rom, tree, plan, items)
    from . import script_code
    srep["wild_switches"] = script_code.hook_wild(tree)
    script_code.hook_cfru(tree)
    srep["shiny_counter"] = script_code.hook_shiny(tree)
    srep["glass_text"] = script_code.hook_glass(tree)
    srep["walking_scripts"] = xw.install(tree, plan, steps)
    srep["new_game_script"] = xn.install(tree, plan, first)
    srep["engine_scripts"] = xe.install(rom, tree, plan, engine)
    srep["ghost_battle_hook"] = xs.hook_ghost_battle(rom, tree)
    srep["wild_level_hook"] = xs.hook_wild_level(rom, tree)
    from . import export_rules, hack_save_ids
    srep["repel_prompt"] = export_rules.set_repel_prompt(rom, tree)
    srep["bad_egg_risk"] = hack_save_ids.bad_egg_report(tree)   # where they were stored in the original game
    srep["hack_save_ids"] = hack_save_ids.install(tree)  # the hack's own vars/flags get real storage
    from . import engine_vars
    srep["engine_vars"] = engine_vars.apply(tree, hack_save_ids.collect(tree)[0])   # the engine's Emerald variables out of FireRed's
    # a map group can hold more than 255 maps (a hack that adds hundreds): the generated count table must not be bytes
    mj = tree / "tools/mapjson/mapjson.cpp"
    if mj.exists() and "static const u8 MAP_GROUP_COUNT[]" in mj.read_text():
        mj.write_text(mj.read_text().replace("static const u8 MAP_GROUP_COUNT[]", "static const u16 MAP_GROUP_COUNT[]"))
    cand = plan.selftest_candidate()
    if cand:
        (Path(tree) / "upc_selftest.json").write_text(json.dumps(cand, indent=1) + "\n")
    srep["selftest"] = cand
    srep["decode_errors"] = len(decoded["errors"])
    srep["translation_stats"] = plan.res.stats
    srep["translation_issues"] = plan.res.issues
    srep["files_written"] = len(files)
    return plan, srep


def _clones_without_target(tree: Path) -> list[str]:
    """A person at the edge of a map can stand in for one of the next map's, by number. Where the hack took that person away the number is 0
    or past the end; the game reads whatever lies there, and the port crashed on it. Such a stand-in is left out (moved out of reach when
    others come after it, so that they keep their numbers)."""
    maps, gone = {}, []
    for f in sorted((Path(tree) / "data/maps").glob("*/map.json")):
        d = json.loads(f.read_text())
        maps[d["id"]] = (f, d)
    for f, d in maps.values():
        lst, changed = d.get("object_events") or [], False
        for i in range(len(lst) - 1, -1, -1):
            o = lst[i]
            k = str(o.get("target_local_id", ""))
            if o.get("type") != "clone" or not k.isdigit() or o["target_map"] not in maps:
                continue
            there = maps[o["target_map"]][1].get("object_events") or []
            if 0 < int(k) <= len(there) and there[int(k) - 1].get("type") != "clone":
                continue
            gone.append(f"{d['name']}: number {k} of {o['target_map']}")
            changed = True
            if i == len(lst) - 1:
                lst.pop()
            else:
                o["x"], o["y"] = -200, -200
        if changed:
            f.write_text(json.dumps(d, indent=2) + "\n")
    return gone


def _drop_missing_localids(tree: Path) -> list[str]:
    """LOCALID_* names are defined by the objects of a map. heal_locations.json names each Pokemon Center's nurse and a clone
    object names the object it copies. A hack that removed or renumbered such an object leaves a name nothing defines, so it is
    set to 0 and reported."""
    defined: set[str] = set()
    maps = list((tree / "data/maps").glob("*/map.json"))
    for mp in maps:
        defined.update(re.findall(r'"local_id":\s*"(\w+)"', mp.read_text()))
    for h in (tree / "include").rglob("*.h"):
        defined.update(re.findall(r"#define\s+(LOCALID_\w+)", h.read_text(errors="ignore")))
    targets = [tree / "src/data/heal_locations.json"] + maps
    pat = re.compile(r'("(?:respawn_npc|target_local_id)":\s*)"(LOCALID_\w+)"')
    gone: set[str] = set()
    for f in targets:
        if not f.exists():
            continue
        text = f.read_text()
        bad = {m[2] for m in pat.finditer(text) if m[2] not in defined}
        if bad:
            gone |= bad
            f.write_text(pat.sub(lambda m: m[0] if m[2] not in bad else f'{m[1]}"0"', text))
    return sorted(gone)


def export_maps(rom: Rom, maps: dict, tree: Path, only: set[str] | None = None, scripts: bool = True, tilesets: bool = False, remap_behaviors: bool = True, new_maps: bool = True) -> dict:
    """Write map.json, layouts.json entries and block data for the selected MAP_ constants (None = all)."""
    global ALIAS_PAGES
    from . import firered_gfx as _fg
    ALIAS_PAGES = _fg.alias_pages(rom)
    tree = Path(tree)
    rep: dict = {}
    if new_maps and only is None:  # a hack's own maps: give them names, a layout and a group so everything below treats them like any map
        from . import export_encounters, translate
        rep["new_maps"] = export_newmaps.register(maps, tree, T, [translate._MAP_NAMES, export_encounters.MAPS], rom=rom if tilesets else None, rom_revision=rom.revision, game_code=literals.version_key(rom)[:4])
    from .export import expansion_constants
    VALID["flags"] = expansion_constants(tree, "flags.h", "FLAG_")
    global TREE_VARS
    # vars.h first, so its names win by number; the FireRed names can live in another header
    headers = sorted((tree / "include/constants").glob("*.h"), key=lambda p: (p.name != "vars.h", p.name))
    TREE_VARS = _tree_vars("\n".join(p.read_text(errors="replace") for p in headers))
    VALID["music"] = expansion_constants(tree, "songs.h", "MUS_")
    VALID["gfx"] = expansion_constants(tree, "event_objects.h", "OBJ_EVENT_GFX_")
    VALID["movement"] = expansion_constants(tree, "event_object_movement.h", "MOVEMENT_TYPE_")
    from .export_region_map import add_sections
    if added := add_sections(rom, tree, {m.get("region_section") for m in maps["maps"]}):
        rep["sections_put_back"] = added
    VALID["mapsec"] = _mapsec_ids(tree) or expansion_constants(tree, "region_map_sections.h", "MAPSEC_")
    ts_names = export_newmaps.tileset_names(rom.revision, literals.version_key(rom)[:4])
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = json.loads(layouts_path.read_text())
    by_id = {l["id"]: l for l in layouts["layouts"]}
    lay_by_off = {l["offset"]: l for l in maps["layouts"]}
    SIZES.clear()
    SIZES.update({(x["group"], x["num"]): (l["width"], l["height"]) for x in maps["maps"] if (l := lay_by_off.get(x.get("layout_offset")))})
    done = skipped = 0
    written: list[str] = []
    tile_pairs: list = []
    plan = None
    script_rep: dict = {}
    _VALID_ITEMS.clear()
    ih = Path(tree) / "include/constants/items.h"
    if ih.exists():
        _VALID_ITEMS.update(re.findall(r"\b(ITEM_[A-Z0-9_]+)\b", ih.read_text()))
    from . import translate as _t0
    _t0.VALID_MAPS = {v.get("exp_const") or v["const"] for v in T["maps"].values() if v.get("exp")} | {"MAP_DYNAMIC", "MAP_NONE"}
    from . import text as _text
    cm = tree / "charmap.txt"
    _text.KNOWN_NAMES = set(re.findall(r"^(\w+)\s*=", cm.read_text(), re.M)) if cm.exists() else None
    if scripts:
        plan, script_rep = _export_scripts(rom, maps, tree, only, rep)
    layouts_done: set[int] = set()

    def write_layout(layout_id: int, lay: dict | None, who: str) -> None:
        # layout: block data and border from the ROM, tileset names from the expansion's own entry
        lid = T["layouts"].get(str(layout_id))
        if lid and lid["exp"] and lay and lay["blockdata_offset"] is not None:
            e = by_id.get(lid["exp_id"], lid["exp"])
            w, h = lay["width"], lay["height"]
            (tree / e["blockdata_filepath"]).parent.mkdir(parents=True, exist_ok=True)
            (tree / e["blockdata_filepath"]).write_bytes(rom.raw(lay["blockdata_offset"], 2 * w * h))
            if lay.get("border_width") and "border_width" in e:
                e["border_width"], e["border_height"] = lay["border_width"], lay["border_height"]
            if lay["border_offset"] is not None:
                (tree / e["border_filepath"]).write_bytes(rom.raw(lay["border_offset"], 2 * e.get("border_width", 2) * e.get("border_height", 2)))
            e["width"], e["height"] = w, h
            # the hack's layout decides which tileset a map uses, whatever the vanilla layout id said
            for rk, ek in (("primary_tileset_offset", "primary_tileset"), ("secondary_tileset_offset", "secondary_tileset")):
                off = lay[rk]
                if tilesets and off is not None and off not in ts_names and export_newmaps._is_tileset(rom, off):
                    # a tileset of the hack's own on one of FireRed's layouts: under the old name it would share files with FireRed's
                    from .export_tilesets import add_new_tileset
                    add_new_tileset(tree, f"Upc_{off:x}", ek == "secondary_tileset")
                    ts_names[off] = f"gTileset_Upc_{off:x}"
                    rep.setdefault("own_tileset_on_known_layout", []).append(f"{e['id']}: {ts_names[off]}")
                nm = ts_names.get(off)
                if nm and nm != e.get(ek):
                    rep.setdefault("tileset_follows_hack", set()).add(f"{e['id']}: {e.get(ek)} -> {nm}")
                    e[ek] = nm
            tile_pairs.append((lay, e))
            if lid["exp_id"] not in by_id:
                layouts["layouts"].append(e)
                by_id[lid["exp_id"]] = e
        else:
            rep.setdefault("layout_not_exported", []).append(who)
        layouts_done.add(layout_id)

    for m in maps["maps"]:
        ent = T["maps"].get(f"{m['group']}.{m['num']}")
        if not ent or ent["exp"] is None:
            skipped += 1
            continue
        if only is not None and ent["const"] not in only:
            continue
        mj = map_json(m, ent, rom, rep, plan)
        d = tree / "data/maps" / ent["exp"]["name"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "map.json").write_text(json.dumps(mj, indent=2) + "\n")
        written.append(ent["exp"]["name"])
        write_layout(m["layout_id"], lay_by_off.get(m["layout_offset"]), ent["const"])
        done += 1
    from . import export_scripts as _xs
    for n in sorted(_xs.SCRIPT_LAYOUTS - layouts_done):      # put in place by a script (a drained cave, a door blown open)
        lay = firered.layout_by_id(rom, maps, n)
        if lay is None:
            rep.setdefault("layout_not_exported", []).append(f"setmaplayoutindex {n}")
            continue
        if str(n) not in T["layouts"]:
            export_newmaps.add_layout(n, lay, f"setmaplayoutindex {n}", T, dict(ts_names), rep.setdefault("script_layouts", {"new_layouts": 0, "new_tilesets": [], "new_tileset_defs": []}), tree, rom if tilesets else None)
        write_layout(n, lay, f"setmaplayoutindex {n}")
    layouts_path.write_text(json.dumps(layouts, indent=2) + "\n")
    _xs._facility_objects(tree)
    if _xs._facility_salon(tree):
        _xs.install_helpers(tree, rom)   # the Salon scripts use two more helpers
    if _xs.FRONTIER:
        rep["battle_facilities"] = dict(_xs.FRONTIER)
    # after map.json: facility opponents take the picked trainer's look
    from . import translate as _tr
    unmapped = _write_unmapped_maps(tree, _tr.UNMAPPED_MAP_REFS)
    tile_rep = None
    if tilesets:
        from .export_tilesets import export_tilesets
        tile_rep = export_tilesets(rom, tile_pairs, tree, [l for l, _ in tile_pairs], remap_behaviors=remap_behaviors)
    _t0.VALID_MAPS = None
    _text.KNOWN_NAMES = None
    gone = _drop_missing_localids(tree)
    if gone:
        rep["dropped_localids"] = gone
    lost = _clones_without_target(tree)   # after the names: one that is gone has just become number 0
    if lost:
        rep["stand_ins_without_a_person"] = lost
    out = {k: (sorted(map(str, set(v))) if k.startswith("unmapped_") else v) for k, v in rep.items()}
    for k in list(out):
        if isinstance(out[k], list) and k not in ("unmapped",) and not k.startswith("unmapped_"):
            out[k] = {"count": len(out[k]), "sample": out[k][:8]}
    out.update({"scripts": script_rep})
    if tile_rep is not None:
        out["tilesets"] = tile_rep
    if unmapped:
        out["unmapped_map_refs"] = unmapped
    out.update({"written_maps": written, "maps_written": done, "maps_without_expansion_counterpart": skipped})
    return out
