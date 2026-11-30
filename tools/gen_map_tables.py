#!/usr/bin/env python3
"""Generate upc/data/frlg_maps.json: numeric id -> constant name tables for FireRed map data, and the
vanilla symbolic event data of the expansion's own FRLG maps (script labels, local ids) keyed by position.

usage: gen_map_tables.py <pokefirered checkout> <pokeemerald-expansion checkout>

Name tables come from pokefirered's constants. FireRed-to-expansion renames (for example OBJ_EVENT_GFX_X to
OBJ_EVENT_GFX_X_FRLG, MUS_X to MUS_RG_X) are learned by pairing the two decomps' map.json files event by
event, and are checked to be a function.
"""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _defs import defines  # noqa

fr, ex = Path(sys.argv[1]), Path(sys.argv[2])
C = fr / "include/constants"


PREFER = set()  # constant names the pokefirered maps actually use; chosen over aliases of the same value


def table(path, prefix, skip=()):
    out = {}
    for n, v in defines(path).items():
        if n.startswith(prefix) and not n.endswith(("_COUNT", "_START", "_END", "_NONE_")) and n not in skip:
            if v not in out or (n in PREFER and out[v] not in PREFER):
                out[v] = n
    return out


_groups = json.loads((fr / "data/maps/map_groups.json").read_text())
for _g in _groups["group_order"]:
    for _n in _groups[_g]:
        _m = json.loads((fr / f"data/maps/{_n}/map.json").read_text())
        PREFER.update(x for x in (_m.get("music"), _m.get("weather"), _m.get("map_type"), _m.get("battle_scene")) if x)
        for _o in _m.get("object_events", []):
            PREFER.update(x for x in (_o.get("graphics_id"), _o.get("movement_type"), _o.get("trainer_type")) if x)


gfx = table(C / "event_objects.h", "OBJ_EVENT_GFX_")
move = table(C / "event_object_movement.h", "MOVEMENT_TYPE_")
music = table(C / "songs.h", "MUS_")
weather = table(C / "weather.h", "WEATHER_")
mtype = table(C / "map_types.h", "MAP_TYPE_")
bscene = table(C / "map_types.h", "MAP_BATTLE_SCENE_")
ttype = table(C / "trainer_types.h", "TRAINER_TYPE_")
flags = table(C / "flags.h", "FLAG_")
vrs = table(C / "vars.h", "VAR_")
items = table(C / "items.h", "ITEM_", ("ITEM_TO_BERRY",))
rms = json.loads((fr / "src/data/region_map/region_map_sections.json").read_text())
mapsec = {i: s["id"] for i, s in enumerate(rms["map_sections"])}

groups = json.loads((fr / "data/maps/map_groups.json").read_text())
fr_maps = {}
for g, gname in enumerate(groups["group_order"]):
    for n, name in enumerate(groups[gname]):
        mj = json.loads((fr / f"data/maps/{name}/map.json").read_text())
        fr_maps[(g, n)] = mj
by_id = {m["id"]: k for k, m in fr_maps.items()}
fr_layouts = json.loads((fr / "data/layouts/layouts.json").read_text())["layouts"]
ex_layouts = {l["id"]: l for l in json.loads((ex / "data/layouts/layouts.json").read_text())["layouts"]}

learn = {k: {} for k in ("flag", "var", "gfx", "movement", "music", "mapsec", "weather", "map_type", "battle_scene", "trainer_type")}
bad = []
counts = {}
counts_l = {}


def pair(kind, a, b):
    if a is None or b is None:
        return
    c = counts.setdefault((kind, a), {})
    c[b] = c.get(b, 0) + 1
    learn[kind][a] = max(c, key=lambda k: (c[k], k.endswith("_FRLG")))


maps = {}
for (g, n), m in fr_maps.items():
    ent = {"const": m["id"], "dir": m["name"], "exp": None}
    em_path = ex / f"data/maps/{m['name']}_Frlg/map.json"
    if em_path.exists():
        em = json.loads(em_path.read_text())
        ent["exp_const"] = em["id"]
        if True:
            for k_fr, k_ex, kind in (("music", "music", "music"), ("region_map_section", "region_map_section", "mapsec"),
                                     ("weather", "weather", "weather"), ("map_type", "map_type", "map_type"),
                                     ("battle_scene", "battle_scene", "battle_scene")):
                pair(kind, m.get(k_fr), em.get(k_ex))
            objs = {}
            for o in em.get("object_events", []):
                objs.setdefault((o["x"], o["y"]), o)
            for o in m.get("object_events", []):
                e = objs.get((o["x"], o["y"]))
                if e:
                    pair("gfx", o.get("graphics_id"), e.get("graphics_id"))
                    pair("movement", o.get("movement_type"), e.get("movement_type"))
                    pair("trainer_type", o.get("trainer_type"), e.get("trainer_type"))
                    if o.get("flag") not in (None, "0"):
                        pair("flag", o["flag"], e.get("flag"))
            ebg = {(o["x"], o["y"]): o for o in em.get("bg_events", []) if o["type"] == "hidden_item"}
            for o in m.get("bg_events", []):
                if o["type"] == "hidden_item" and (o["x"], o["y"]) in ebg:
                    pair("flag", o["flag"], ebg[(o["x"], o["y"])]["flag"])
            ecs = {(o["x"], o["y"], o.get("var_value")): o for o in em.get("coord_events", []) if o["type"] == "trigger"}
            for o in m.get("coord_events", []):
                e = ecs.get((o["x"], o["y"], o.get("var_value")))
                if e and o.get("type") == "trigger":
                    pair("var", o["var"], e["var"])
            fl = m["layout"]
            counts_l.setdefault(fl, {})
            counts_l[fl][em["layout"]] = counts_l[fl].get(em["layout"], 0) + 1
            ent["exp"] = {
                "name": em["name"],
                "objects": [{"x": o["x"], "y": o["y"], "local_id": o.get("local_id"), "script": o.get("script"),
                             "target_local_id": o.get("target_local_id"), "target_map": o.get("target_map")} for o in em.get("object_events", [])],
                "coords": [{"x": o["x"], "y": o["y"], "var_value": o.get("var_value"), "script": o["script"]} for o in em.get("coord_events", []) if o["type"] == "trigger"],
                "bgs": [{"x": o["x"], "y": o["y"], "script": o["script"]} for o in em.get("bg_events", []) if o["type"] == "sign"],
                "layout": em["layout"],
            }
    maps[f"{g}.{n}"] = ent

# flags and vars: prefer the spelling the expansion's own maps use
def prefer(tab, key_fn_names):
    for nm in key_fn_names:
        v = defines_all.get(nm)
        if v is not None:
            tab[v] = nm
defines_all = {}
for f in ("flags.h", "vars.h", "items.h"):
    defines_all.update(defines(C / f))
used_f, used_v, used_i = set(), set(), set()
for p in (ex / "data/maps").glob("*_Frlg/map.json"):
    m = json.loads(p.read_text())
    for o in m.get("object_events", []):
        used_f.add(o.get("flag"))
    for o in m.get("coord_events", []):
        used_v.add(o.get("var"))
    for o in m.get("bg_events", []):
        if o["type"] == "hidden_item":
            used_f.add(o["flag"]); used_i.add(o["item"])
prefer(flags, [x for x in used_f if x and x != "0"])
prefer(vrs, [x for x in used_v if x])

def exp_lid(fid):
    c = counts_l.get(fid)
    return max(c, key=lambda k: c[k]) if c else fid


def aliases(path, prefix):
    by = {}
    for n, v in defines(path).items():
        if n.startswith(prefix):
            by.setdefault(v, []).append(n)
    return {str(v): ns for v, ns in by.items() if len(ns) > 1}


out = {
    "flag_aliases": aliases(C / "flags.h", "FLAG_"),
    "var_aliases": aliases(C / "vars.h", "VAR_"),
    "maps": maps,
    "layouts": {str(i + 1): {"id": l["id"], "exp_id": exp_lid(l["id"]), "exp": ex_layouts.get(exp_lid(l["id"]))}
                for i, l in enumerate(fr_layouts) if "id" in l},
    "gfx": {str(k): learn["gfx"].get(v, v) for k, v in gfx.items()},
    "movement": {str(k): learn["movement"].get(v, v) for k, v in move.items()},
    "music": {str(k): learn["music"].get(v, v) for k, v in music.items()},
    "mapsec": {str(k): learn["mapsec"].get(v, v) for k, v in mapsec.items()},
    "weather": {str(k): learn["weather"].get(v, v) for k, v in weather.items()},
    "map_type": {str(k): learn["map_type"].get(v, v) for k, v in mtype.items()},
    "battle_scene": {str(k): learn["battle_scene"].get(v, v) for k, v in bscene.items()},
    "trainer_type": {str(k): learn["trainer_type"].get(v, v) for k, v in ttype.items()},
    "flags": {str(k): learn["flag"].get(v, v) for k, v in flags.items()},
    "vars": {str(k): learn["var"].get(v, v) for k, v in vrs.items()},
}
Path("upc/data/frlg_maps.json").write_text(json.dumps(out, sort_keys=True, separators=(",", ":")))
print({k: len(v) for k, v in out.items()}, "ambiguous:", [(k, v) for k, v in counts.items() if len(v) > 1][:5], "layout sample:", out["layouts"]["2"]["id"])
print("mapsec 88:", out["mapsec"].get("88"), "music 300:", out["music"].get("300"), "gfx 23:", out["gfx"].get("23"))
