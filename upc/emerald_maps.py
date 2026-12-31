"""Maps, layouts and tilesets an Emerald hack changed or added, into the expansion's own (it keeps Emerald's under Emerald's names)."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from . import firered as fr
from .emerald_base import Ref, name
from .emerald_scripts import Scripts, add_include
from .export_tilesets import add_new_tileset, decode_tiles, gba_pal_to_jasc, parse_tree, png_to_tiles, tiles_to_png

DIRS = {1: "down", 2: "up", 3: "left", 4: "right", 5: "dive", 6: "emerge"}
FACING = ["ANY", "NORTH", "SOUTH", "EAST", "WEST"]
GROUP = "gMapGroup_Upc"
HIDDEN = 0x1F4                                              # FLAG_HIDDEN_ITEMS_START
MAX_METATILES = 512


def _const(name_: str) -> str:
    import re
    return "MAP_" + re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name_).upper()


class Maps:
    hidden = HIDDEN

    def __init__(self, ref: Ref, tree: Path, scripts: Scripts):
        self.ref, self.hack, self.base, self.tree, self.scripts = ref, ref.hack, ref.base, Path(tree), scripts
        self.now, self.was = fr.read_maps(ref.hack), fr.read_maps(ref.base)
        self.old = {(m["group"], m["num"]): m for m in self.was["maps"]}
        self.rep: dict = {"changed": {}, "new_maps": [], "new_layouts": [], "tilesets": [], "issues": [], "difference_counts": {}}
        self.new: dict[tuple[int, int], str] = {}
        for m in self.now["maps"]:
            k = (m["group"], m["num"])
            if k not in self.old:
                if m.get("layout_offset") is None or fr.read_layout(self.hack, m["layout_offset"])["implausible"]:
                    self.rep["issues"].append(f"map {k[0]}.{k[1]} has no readable layout: left out")
                    continue
                self.new[k] = f"UpcMap{k[0]}_{k[1]}"
        scripts.map_name = self.const
        scripts.layout_name = self.layout_for_script
        self.layouts = json.loads((self.tree / "data/layouts/layouts.json").read_text())
        self.by_id = {l["id"]: l for l in self.layouts["layouts"] if l}
        self.tilesets: dict[int, str] = {}                  # where the hack has it -> its name
        self.wanted_layouts: dict[int, str] = {}

    def const(self, g: int, n: int) -> str | None:
        from .emerald_base import NAMES
        if (g, n) in self.new:
            return f"MAP_UPC_MAP{g}_{n}"
        d = NAMES["map_names"].get(f"{g}.{n}")
        return name("maps", g << 8 | n) if d and d[0] != "?" else None

    # ---- tilesets ----------------------------------------------------------------------------------------------------------------------------
    def tileset(self, off: int | None, secondary: bool) -> str | None:
        if off is None:
            return None
        if off not in self.tilesets:
            known = next((n for n in self.ref.names.get(off, []) if n.startswith("gTileset_")), None)
            if not known:                                       # the header itself moved
                known = next((n for n, at in self.ref.at.items() if n.startswith("gTileset_") and self.ref.where(at) == off), None)
            self.tilesets[off] = known or f"gTileset_Upc_{off:x}"
        return self.tilesets[off]

    def _header(self, rom, off: int) -> dict:
        tiles, pals, metas, attrs, call = (rom.ptr_at(off + 4 + 4 * i) for i in range(5))
        return {"compressed": rom.u8(off), "secondary": rom.u8(off + 1), "tiles": tiles, "palettes": pals, "metatiles": metas, "attributes": attrs, "callback": rom.u32(off + 20)}

    def _used(self) -> dict[int, int]:
        """How many metatiles the maps need of each tileset."""
        best: dict[int, int] = {}
        for l in self.now["layouts"]:
            if l["implausible"] or l["blockdata_offset"] is None:
                continue
            n = l["width"] * l["height"]
            raw = self.hack.raw(l["blockdata_offset"], 2 * n) + (self.hack.raw(l["border_offset"], 8) if l["border_offset"] is not None else b"")
            ids = {v & 0x3FF for v, in struct.iter_unpack("<H", raw[:len(raw) & ~1])}
            for off, hi in ((l["primary_tileset_offset"], max((i for i in ids if i < 512), default=-1) + 1), (l["secondary_tileset_offset"], max((i - 512 for i in ids if i >= 512), default=-1) + 1)):
                if off is not None:
                    best[off] = max(best.get(off, 0), hi)
        return best

    def write_tilesets(self, dry: bool) -> None:
        known, need, all_of = parse_tree(self.tree), self._used(), set()
        for off, n in sorted(self.tilesets.items()):
            h = self._header(self.hack, off)
            if None in (h["tiles"], h["palettes"], h["metatiles"], h["attributes"]):
                self.rep["issues"].append(f"tileset {n} at {off:06X} is not readable")
                continue
            was = self._header(self.base, self.ref.at[n]) if n in self.ref.at else None
            count = need.get(off, 0)
            if was:
                count = max(count, self.ref.size(was["metatiles"]) // 16)
            count = min(count, MAX_METATILES)
            try:
                tiles = decode_tiles(self.hack, h)[:32 * 512]
                old_tiles = decode_tiles(self.base, was)[:32 * 512] if was else None
            except ValueError as e:
                self.rep["issues"].append(f"tileset {n}: {e}")
                continue
            if was and not h["compressed"] and not was["compressed"]:   # nothing says where uncompressed tiles end but the next thing's name
                tiles, old_tiles = tiles[:self.ref.size(was["tiles"])], old_tiles[:self.ref.size(was["tiles"])]
            now = {"tiles": tiles, "palettes": self.hack.raw(h["palettes"], 512), "metatiles": self.hack.raw(h["metatiles"], 16 * count), "attributes": self.hack.raw(h["attributes"], 2 * count)}
            size = lambda k: self.ref.size(was[k])
            then = {"tiles": old_tiles, "palettes": self.base.raw(was["palettes"], 512), "metatiles": self.base.raw(was["metatiles"], min(16 * count, size("metatiles"))),
                    "attributes": self.base.raw(was["attributes"], min(2 * count, size("metatiles") // 8))} if was else {}
            diff = [k for k in now if now[k] != then.get(k) or getattr(self, "all_tilesets", False)]
            if not diff:
                continue
            if n not in known:
                if not dry:
                    add_new_tileset(self.tree, n[len("gTileset_"):], bool(h["secondary"]))
                    known = parse_tree(self.tree)
                if n not in known:
                    self.rep["tilesets"].append(n)
                    continue
            files = known[n]
            if len(files["palettes"]) < 16 and "palettes" in diff:
                self.rep["issues"].append(f"tileset {n}: colours of {16 - len(files['palettes'])} rows are the engine's")
            self.rep["tilesets"].append(f"{n}: {', '.join(diff)}")
            if dry:
                continue
            for rel in [files["tiles"], files["metatiles"], files["attributes"], *files["palettes"]]:
                (self.tree / rel).parent.mkdir(parents=True, exist_ok=True)
            if "tiles" in diff:
                (self.tree / files["tiles"]).write_bytes(tiles_to_png(tiles, now["palettes"][:32]))
                all_of.add(files["tiles"])
            if "palettes" in diff:
                for i, rel in enumerate(files["palettes"][:16]):
                    if "tiles" in diff or now["palettes"][32 * i:32 * i + 32] != then.get("palettes", b"")[32 * i:32 * i + 32]:
                        with open(self.tree / rel, "w", newline="") as f:
                            f.write(gba_pal_to_jasc(now["palettes"][32 * i:32 * i + 32]))
            if "metatiles" in diff or "attributes" in diff:
                (self.tree / files["metatiles"]).write_bytes(now["metatiles"])
                (self.tree / files["attributes"]).write_bytes(now["attributes"])
        f = self.tree / "src/data/tilesets/graphics.h"                      # the engine's source cuts some pictures after so many tiles: Emerald's number
        if all_of and f.exists():
            f.write_text(re.sub(r'("(data/tilesets/[^"]+/tiles\.png)", "[^"]+"), "-num_tiles \d+ -Wnum_tiles"', lambda m: m[1] if m[2] in all_of else m[0], f.read_text()))

    # ---- layouts -----------------------------------------------------------------------------------------------------------------------------
    def layout_for_script(self, lid: int) -> str | None:
        n = name("layouts", lid)
        l = fr.layout_by_id(self.hack, self.now, lid)
        if l is None:
            return n
        return self.layout(lid, l)

    def layout(self, lid: int, l: dict) -> str:
        """The name of a layout; what the hack changed about it is written."""
        if lid in self.wanted_layouts:
            return self.wanted_layouts[lid]
        n = name("layouts", lid)
        old = fr.layout_by_id(self.base, self.was, lid) if n else None
        ref_ = self._layout_data(self.base, old) if old else None
        now = self._layout_data(self.hack, l)
        new_id = n or f"LAYOUT_UPC_{lid}"
        self.wanted_layouts[lid] = new_id
        pri, sec = self.tileset(l["primary_tileset_offset"], False), self.tileset(l["secondary_tileset_offset"], True)
        e = self.by_id.get(new_id)
        if e is None:
            e = {"id": new_id, "name": f"UpcLayout_{lid}_Layout", "width": l["width"], "height": l["height"], "primary_tileset": pri or "gTileset_General",
                 "secondary_tileset": sec or "gTileset_Petalburg", "border_filepath": f"data/layouts/UpcLayout_{lid}/border.bin",
                 "blockdata_filepath": f"data/layouts/UpcLayout_{lid}/map.bin", "layout_version": "emerald"}
            self.layouts["layouts"].append(e)
            self.by_id[new_id] = e
            self.rep["new_layouts"].append(new_id)
            self._files[e["border_filepath"]], self._files[e["blockdata_filepath"]] = now[2], now[3]
            return new_id
        if ref_ != now or (self._tileset_names(self.base, old) if old else None) != (pri, sec):
            self.rep["changed"].setdefault("layouts", []).append(new_id)
            e["width"], e["height"] = now[0], now[1]
            if old and (old_names := self._tileset_names(self.base, old)) != (pri, sec):
                if old_names[0] != pri:
                    e["primary_tileset"] = pri
                if old_names[1] != sec:
                    e["secondary_tileset"] = sec
            if not ref_ or ref_[2] != now[2]:
                self._files[e["border_filepath"]] = now[2]
            if not ref_ or ref_[3] != now[3]:
                self._files[e["blockdata_filepath"]] = now[3]
        return new_id

    _files: dict[str, bytes]

    def _layout_data(self, rom, l: dict) -> tuple:
        return (l["width"], l["height"], rom.raw(l["border_offset"], 8) if l["border_offset"] is not None else bytes(8), rom.raw(l["blockdata_offset"], 2 * l["width"] * l["height"]))

    def _tileset_names(self, rom, l: dict) -> tuple:
        f = lambda o: next((n for n in self.ref.names.get(o, []) if n.startswith("gTileset_")), None) if o is not None else None
        return f(l["primary_tileset_offset"]), f(l["secondary_tileset_offset"])

    # ---- maps --------------------------------------------------------------------------------------------------------------------------------
    def header(self, m: dict) -> dict:
        t = bytes.fromhex(m["tail"])
        gives = lambda kind, v, other: name(kind, v) or self._miss(kind, v, other)
        return {"layout": self.layout(m["layout_id"], fr.read_layout(self.hack, m["layout_offset"])) if m["layout_offset"] is not None else None,
                "music": "MUS_NONE" if m["music"] == 0xFFFF else gives("songs", m["music"], "MUS_NONE"), "region_map_section": gives("mapsec", m["region_section"], "MAPSEC_NONE"),
                "requires_flash": bool(m["cave"]), "weather": gives("weather", m["weather"], "WEATHER_NONE"), "map_type": gives("map_type", m["map_type"], "MAP_TYPE_NONE"),
                "allow_cycling": bool(t[2] & 1), "allow_escaping": bool(t[2] >> 1 & 1), "allow_running": bool(t[2] >> 2 & 1), "show_map_name": bool(t[2] >> 3),
                "battle_scene": gives("battle_scene", t[3], "MAP_BATTLE_SCENE_NORMAL")}

    def _miss(self, kind: str, v: int, other: str) -> str:
        self.rep["issues"].append(f"{kind} {v} has no name: {other}")
        return other

    HEADER = {"layout": ("layout_id",), "music": ("music",), "region_map_section": ("region_section",), "requires_flash": ("cave",), "weather": ("weather",), "map_type": ("map_type",)}

    def object(self, o: dict, map_: str, i: int) -> dict:
        gfx = name("gfx", o["graphics_id"]) if not o["graphics_hi"] else None
        if gfx is None:
            gfx = self._miss("gfx", o["graphics_id"] | o["graphics_hi"] << 8, "OBJ_EVENT_GFX_BOY_1")
        return {"graphics_id": gfx, "x": o["x"], "y": o["y"], "elevation": o["elevation"], "movement_type": name("movement", o["movement_type"]) or self._miss("movement", o["movement_type"], "MOVEMENT_TYPE_NONE"),
                "movement_range_x": o["movement_range"] & 15, "movement_range_y": o["movement_range"] >> 4,
                "trainer_type": name("trainer_type", o["trainer_type"]) or "TRAINER_TYPE_NONE", "trainer_sight_or_berry_tree_id": str(o["trainer_range_or_berry"]),
                "script": self.scripts.label("script", o["script_offset"], map_) if o["script_offset"] is not None else "0x0",
                "flag": "0" if not o["flag"] else name("flags", o["flag"]) or hex(o["flag"])}

    def warp(self, w: dict, map_: str, i: int) -> dict:
        dyn = (w["dest_group"], w["dest_map"]) == (0x7F, 0x7F)
        return {"x": w["x"], "y": w["y"], "elevation": w["elevation"], "dest_map": "MAP_DYNAMIC" if dyn else self.const(w["dest_group"], w["dest_map"]) or self._miss("map", w["dest_group"] << 8 | w["dest_map"], "MAP_DYNAMIC"),
                "dest_warp_id": "WARP_ID_DYNAMIC" if dyn else str(w["warp_id"])}

    def coord(self, c: dict, map_: str, i: int) -> dict:
        at = {"x": c["x"], "y": c["y"], "elevation": c["elevation"]}
        if c["script_offset"] is None:
            return {"type": "weather", **at, "weather": name("coord_weather", c["trigger_var"]) or "0"}
        return {"type": "trigger", **at, "var": name("vars", c["trigger_var"]) or hex(c["trigger_var"]), "var_value": str(c["trigger_value"]), "script": self.scripts.label("script", c["script_offset"], map_)}

    def bg(self, b: dict, map_: str, i: int) -> dict:
        at, raw = {"x": b["x"], "y": b["y"], "elevation": b["elevation"]}, bytes.fromhex(b["data"])
        if b["kind"] == 7:
            item, flag = struct.unpack("<HH", raw)
            return {"type": "hidden_item", **at, "item": name("items", item) or self._miss("items", item, "ITEM_NONE"), "flag": name("flags", self.hidden + flag) or hex(self.hidden + flag)}
        if b["kind"] == 8:
            return {"type": "secret_base", **at, "secret_base_id": self.secret_base(int.from_bytes(raw, "little"))}
        if b["kind"] > 4:
            self.rep["issues"].append(f"{map_}: sign of kind {b['kind']}")
        return {"type": "sign", **at, "player_facing_dir": f"BG_EVENT_PLAYER_FACING_{FACING[b['kind']] if b['kind'] < 5 else 'ANY'}",
                "script": self.scripts.label("script", b["script_offset"], map_) if b["script_offset"] is not None else "0x0"}

    def secret_base(self, v: int) -> str:
        import re
        if not hasattr(self, "_bases"):
            self._bases = {int(n): c for c, n in re.findall(r"#define (SECRET_BASE_\w+)\s+(\d+)\s*$", (self.tree / "include/constants/secret_bases.h").read_text(), re.M)}
        return self._bases.get(v, str(v))

    def connection(self, c: dict, map_: str, i: int) -> dict:
        return {"map": self.const(c["group"], c["map"]) or self._miss("map", c["group"] << 8 | c["map"], "MAP_DYNAMIC"), "offset": c["offset"], "direction": DIRS.get(c["direction"], "down")}

    LISTS = (("object_events", "objects", "object"), ("warp_events", "warps", "warp"), ("coord_events", "coords", "coord"), ("bg_events", "bgs", "bg"), ("connections", "connections", "connection"))

    def _lists(self, m: dict) -> dict[str, list]:
        ev = m.get("events") or {}
        return {**{k: ev.get(k) or [] for k in ("objects", "warps", "coords", "bgs")}, "connections": [c for c in m.get("connections") or [] if c["direction"] in DIRS]}

    def _same_event(self, a: dict, b: dict) -> bool:
        """Two events with the same numbers; the script counts by its address."""
        return a == b

    def one(self, m: dict, folder: str, j: dict | None) -> dict | None:
        """The map.json of a map; None when nothing about it changed."""
        old = self.old.get((m["group"], m["num"]))
        lists, was = self._lists(m), self._lists(old) if old else {}
        out, changed = dict(j) if j else {}, []
        head, then = self.header(m), None
        tail, tail0 = m["tail"], old["tail"] if old else None
        for k, v in head.items():
            src = self.HEADER.get(k)
            differs = not old or (any(m[s] != old[s] for s in src) if src else self._tail(k, tail) != self._tail(k, tail0))
            if differs and v is not None and out.get(k) != v:
                out[k] = v
                changed.append(k)
        for key, mine, fn in self.LISTS:
            make = getattr(self, fn)
            now, before = lists[mine], was.get(mine, [])
            have = list(out.get(key) or [])
            if now == before and old:
                for i, e in enumerate(now):                         # what they lead to can have been changed in place
                    if e.get("script_offset") is not None and (lab := self.scripts.touch("script", e["script_offset"], folder)) and lab in self.scripts.new.values() \
                            and i < len(have) and have[i].get("script") != lab:
                        have[i] = {**have[i], "script": lab}        # one the expansion has in another way (its item balls)
                        out[key] = have
                        changed.append(f"{key}: a script")
                continue
            new = []
            for i, e in enumerate(now):
                want = make(e, folder, i) if not (i < len(before) and e == before[i]) else {}
                if i < len(before) and i < len(have):
                    if e == before[i]:
                        lab = self.scripts.touch("script", e["script_offset"], folder) if e.get("script_offset") is not None else None
                        new.append({**have[i], "script": lab} if lab in self.scripts.new.values() else have[i])
                        continue
                    stock = make(before[i], folder, i) if fn != "object" else {**want, **{a: b for a, b in self._plain(before[i]).items()}}
                    if have[i].get("type") == want.get("type"):
                        merged = {**have[i], **{a: b for a, b in want.items() if a not in stock or stock[a] != b}}
                        new.append(merged)
                        continue
                new.append(want)
            if new != have:
                out[key] = new or ([] if key != "connections" else None)
                changed.append(key)
        self.scripts.map_scripts(folder, m["scripts_offset"], old["scripts_offset"] if old else None)
        if changed:
            self.rep["changed"].setdefault("maps", []).append(f"{folder}: {', '.join(changed)}")
        return out if changed else None

    def _plain(self, o: dict) -> dict:
        """What an object of the original was, without asking for its script by the hack's bytes."""
        got = self.object({**o, "script_offset": None}, "", 0)
        got["script"] = next(iter(self.ref.names.get(o["script_offset"], ["?"])), "?") if o["script_offset"] is not None else "0x0"
        return got

    def _tail(self, k: str, t: str):
        b = bytes.fromhex(t)
        return {"allow_cycling": b[2] & 1, "allow_escaping": b[2] >> 1 & 1, "allow_running": b[2] >> 2 & 1, "show_map_name": b[2] >> 3, "battle_scene": b[3]}[k]

    def export(self, dry: bool = False) -> dict:
        from .emerald_base import NAMES
        self._files = {}
        out: dict[Path, dict] = {}
        for m in self.now["maps"]:
            k = (m["group"], m["num"])
            folder = NAMES["map_names"].get(f"{k[0]}.{k[1]}")
            if k in self.new:
                folder = self.new[k]
                j = {"id": self.const(*k), "name": folder, "region": "REGION_HOENN", "connections": None}
                got = self.one(m, folder, j)
                order = ("id", "name", "layout", "music", "region", "region_map_section", "requires_flash", "weather", "map_type", "allow_cycling", "allow_escaping", "allow_running", "show_map_name", "battle_scene")
                got = {**{a: got[a] for a in order}, "connections": got.get("connections"), **{a: got.get(a) or [] for a in ("object_events", "warp_events", "coord_events", "bg_events")}}
                self.rep["new_maps"].append(folder)
            elif k not in self.old or not folder or folder[0] == "?":
                continue
            else:
                got = self.one(m, folder, json.loads((self.tree / "data/maps" / folder / "map.json").read_text()))
            if got:
                out[self.tree / "data/maps" / folder / "map.json"] = got
        for lid in range(1, len(NAMES["layouts"]) + 1):               # layouts only a script puts in place
            if lid not in self.wanted_layouts and name("layouts", lid) and (l := fr.layout_by_id(self.hack, self.now, lid)):
                self.layout(lid, l)
        gone = [k for k in self.old if k not in {(m["group"], m["num"]) for m in self.now["maps"]}]
        if gone:
            self.rep["issues"].append(f"{len(gone)} maps of the original are not in the hack's list and stay as they were")
        self.scripts.from_the_game()
        self.scripts.follow()
        self.scripts_ready = out
        self._dry = dry
        return self.rep

    def write(self) -> dict:
        """After the scripts are written (they can ask for layouts)."""
        dry, rep = self._dry, self.rep
        self.write_tilesets(dry)
        if not dry:
            for f, j in self.scripts_ready.items():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps(j, indent=2, ensure_ascii=False) + "\n")
            for rel, raw in self._files.items():
                (self.tree / rel).parent.mkdir(parents=True, exist_ok=True)
                (self.tree / rel).write_bytes(raw)
            if rep["changed"].get("layouts") or rep["new_layouts"]:
                (self.tree / "data/layouts/layouts.json").write_text(json.dumps(self.layouts, indent=2, ensure_ascii=False) + "\n")
            if self.new:
                f = self.tree / "data/maps/map_groups.json"
                g = json.loads(f.read_text())
                if GROUP not in g["group_order"]:
                    g["group_order"].append(GROUP)
                g[GROUP] = list(dict.fromkeys(g.get(GROUP, []) + list(self.new.values())))
                f.write_text(json.dumps(g, indent=2, ensure_ascii=False) + "\n")
                for n in self.new.values():
                    s = self.tree / "data/maps" / n / "scripts.inc"
                    if not s.exists() or f"{n}_MapScripts" not in s.read_text():
                        s.write_text(f"{n}_MapScripts::\n\t.byte 0\n\n" + (s.read_text() if s.exists() else ""))
                    add_include(self.tree, f"data/maps/{n}/scripts.inc")
            from . import object_numbers
            from .emerald_base import NAMES
            where = {(m["group"], m["num"]): self._lists(m)["objects"] for m in self.now["maps"]}
            folders = getattr(self, "folders", None) or {k: self.new.get(k) or NAMES["map_names"].get(f"{k[0]}.{k[1]}") for k in where}
            rep["maps_with_numbers_of_their_own"] = object_numbers.apply(self.tree, {folders[k]: n for k, o in where.items() if folders.get(k) and folders[k][0] != "?" and (n := object_numbers.odd(o or []))})
        rep["difference_counts"] = {"maps": len(rep["changed"].get("maps", [])), "new_maps": len(rep["new_maps"]), "layouts": len(rep["changed"].get("layouts", [])),
                                    "new_layouts": len(rep["new_layouts"]), "tilesets": len(rep["tilesets"])}
        rep["issues"] = sorted(set(rep["issues"]))
        return rep
