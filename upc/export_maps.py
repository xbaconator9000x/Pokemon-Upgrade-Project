"""Slice B exporter: map.json, layouts and layout block data for the expansion's FRLG maps.

Everything numeric comes from the ROM and is named through upc/data/frlg_maps.json (built by
tools/gen_map_tables.py from the two decomps). Script labels and LOCALID names are NOT in a ROM, so for
events that exist at the same position in the expansion's own FRLG map they are taken from there; others
get a generated label and are reported. Script bodies, text, tilesets and graphics are not exported yet.
"""

from __future__ import annotations

import json
from pathlib import Path

from .export import TABLES as FRTABLES
from .rom import Rom

T = json.loads((Path(__file__).parent / "data" / "frlg_maps.json").read_text())
DIRS = {1: "down", 2: "up", 3: "left", 4: "right", 5: "dive", 6: "emerge"}
FACING = ["BG_EVENT_PLAYER_FACING_ANY", "BG_EVENT_PLAYER_FACING_NORTH", "BG_EVENT_PLAYER_FACING_SOUTH",
          "BG_EVENT_PLAYER_FACING_EAST", "BG_EVENT_PLAYER_FACING_WEST"]


def _name(kind: str, v: int, rep: dict, fallback=None) -> str:
    n = T[kind].get(str(v))
    if n is None:
        rep.setdefault("unmapped_" + kind, set()).add(v)
        return fallback if fallback is not None else str(v)
    return n


def _cname(ent) -> str:
    """The expansion's constant for a FireRed map entry (some FRLG maps are renamed, e.g. MAP_UNION_ROOM_FRLG)."""
    return (ent.get("exp_const") or ent["const"]) if ent else "MAP_UNKNOWN"


VALID: dict[str, set[str]] = {}  # constants the target tree defines, set by export_maps (empty = no check)


def _flag(v: int, rep: dict) -> str:
    if v == 0:
        return "0"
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
        "music": _name("music", m["music"], rep) if m["music"] != 0xFFFF else "MUS_NONE",
        "region": "REGION_KANTO",
        "region_map_section": _name("mapsec", m["region_section"], rep),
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
            tgt = T["maps"].get(f"{c['group']}.{c['map']}")
            out["connections"].append({"map": _cname(tgt), "offset": c["offset"],
                                       "direction": DIRS.get(c["direction"], str(c["direction"]))})
    ev = m.get("events", {"objects": [], "warps": [], "coords": [], "bgs": []})
    objs = []
    for i, o in enumerate(ev["objects"]):
        if o["kind"] == 255:  # FRLG clone object: target local id at +8, map num at +12, map group at +14
            st = stock_obj.take((o["x"], o["y"]))
            tgt = T["maps"].get(f"{o['trainer_range_or_berry']}.{o['trainer_type']}")
            objs.append({"type": "clone", "graphics_id": _name("gfx", o["graphics_id"], rep), "x": o["x"], "y": o["y"],
                         "target_local_id": (st or {}).get("target_local_id") or str(o["elevation"]),
                         "target_map": _cname(tgt)})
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
            "type": "object", "graphics_id": "0" if o["graphics_id"] == 0 else _name("gfx", o["graphics_id"], rep),
            "x": o["x"], "y": o["y"], "elevation": o["elevation"],
            "movement_type": _name("movement", o["movement_type"], rep),
            "movement_range_x": o["movement_range"] & 0xF, "movement_range_y": o["movement_range"] >> 4,
            "trainer_type": _name("trainer_type", o["trainer_type"], rep),
            "trainer_sight_or_berry_tree_id": str(o["trainer_range_or_berry"]),
        })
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
                                   "dest_map": "MAP_DYNAMIC" if dyn else _cname(tgt),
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
        if b["kind"] == 7:
            raw = bytes.fromhex(b["data"])
            item, flag_idx, qu = int.from_bytes(raw[:2], "little"), raw[2], raw[3]
            out["bg_events"].append({"type": "hidden_item", **base,
                                     "item": FRTABLES["items"].get(str(item), f"ITEM_{item}"),
                                     "flag": _flag(1000 + flag_idx, rep), "quantity": qu & 0x7F, "underfoot": bool(qu >> 7)})
        elif b["kind"] <= 4:
            st = stock_bg.take((b["x"], b["y"]))
            label = roots.get(("bg", bk)) or (st or {}).get("script") or f"{exp['name']}_EventScript_{b['script_offset']:06X}"
            if not st and ("bg", bk) not in roots:
                rep.setdefault("generated_script_labels", []).append(label)
            out["bg_events"].append({"type": "sign", **base, "player_facing_dir": FACING[b["kind"]], "script": label})
        else:
            rep.setdefault("bg_kind_unsupported", []).append(f"{ent['const']}:{b['kind']}")
    return out


def _export_scripts(rom: Rom, maps: dict, tree: Path, only: set[str] | None, rep: dict):
    """Slice 1: write per-map script files, the shared file and fix up the files that stay (see export_scripts)."""
    from . import export_scripts as xs
    from . import scripts as scr
    from . import translate
    decoded = scr.decode_all(rom, maps)
    translate.specials.load_tree(tree)
    plan = xs.Plan(rom, maps, decoded, T, tree, only)
    names = plan.selected_names()
    stock = xs.stock_blocks_of(tree, names)  # read before the files are replaced
    files, srep = plan.render()
    for rel, text in files.items():
        p = Path(tree) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
    new_labels = {m for t in files.values() for m in xs.scan_labels_text(t)}
    srep["reconcile"] = xs.reconcile(tree, stock, new_labels, names)
    xs.hook_includes(tree)
    cand = plan.selftest_candidate()
    if cand:
        (Path(tree) / "upc_selftest.json").write_text(json.dumps(cand, indent=1) + "\n")
    srep["selftest"] = cand
    srep["decode_errors"] = len(decoded["errors"])
    srep["translation_stats"] = plan.res.stats
    srep["translation_issues"] = plan.res.issues
    srep["files_written"] = len(files)
    return plan, srep


def export_maps(rom: Rom, maps: dict, tree: Path, only: set[str] | None = None, scripts: bool = True, tilesets: bool = False, remap_behaviors: bool = True) -> dict:
    """Write map.json, layouts.json entries and block data for the selected MAP_ constants (None = all)."""
    tree = Path(tree)
    rep: dict = {}
    from .export import expansion_constants
    VALID["flags"] = expansion_constants(tree, "flags.h", "FLAG_")
    layouts_path = tree / "data/layouts/layouts.json"
    layouts = json.loads(layouts_path.read_text())
    by_id = {l["id"]: l for l in layouts["layouts"]}
    lay_by_off = {l["offset"]: l for l in maps["layouts"]}
    done = skipped = 0
    written: list[str] = []
    tile_pairs: list = []
    plan = None
    script_rep: dict = {}
    if scripts:
        plan, script_rep = _export_scripts(rom, maps, tree, only, rep)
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
        # layout: block data and border from the ROM, tileset names from the expansion's own entry
        lid = T["layouts"].get(str(m["layout_id"]))
        written.append(ent["exp"]["name"])
        lay = lay_by_off.get(m["layout_offset"])
        if lid and lid["exp"] and lay and lay["blockdata_offset"] is not None:
            e = by_id.get(lid["exp_id"], lid["exp"])
            w, h = lay["width"], lay["height"]
            (tree / e["blockdata_filepath"]).parent.mkdir(parents=True, exist_ok=True)
            (tree / e["blockdata_filepath"]).write_bytes(rom.raw(lay["blockdata_offset"], 2 * w * h))
            if lay["border_offset"] is not None:
                (tree / e["border_filepath"]).write_bytes(rom.raw(lay["border_offset"], 2 * e.get("border_width", 2) * e.get("border_height", 2)))
            e["width"], e["height"] = w, h
            tile_pairs.append((lay, e))
            if lid["exp_id"] not in by_id:
                layouts["layouts"].append(e)
        else:
            rep.setdefault("layout_not_exported", []).append(ent["const"])
        done += 1
    layouts_path.write_text(json.dumps(layouts, indent=2) + "\n")
    tile_rep = None
    if tilesets:
        from .export_tilesets import export_tilesets
        tile_rep = export_tilesets(rom, tile_pairs, tree, [l for l, _ in tile_pairs], remap_behaviors=remap_behaviors)
    out = {k: (sorted(map(str, set(v))) if k.startswith("unmapped_") else v) for k, v in rep.items()}
    for k in list(out):
        if isinstance(out[k], list) and k not in ("unmapped",) and not k.startswith("unmapped_"):
            out[k] = {"count": len(out[k]), "sample": out[k][:8]}
    out.update({"scripts": script_rep})
    if tile_rep is not None:
        out["tilesets"] = tile_rep
    out.update({"written_maps": written, "maps_written": done, "maps_without_expansion_counterpart": skipped})
    return out
