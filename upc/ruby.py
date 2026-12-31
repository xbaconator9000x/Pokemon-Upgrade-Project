"""Ruby and Sapphire games, into the expansion's Emerald.

Emerald is these games' third version: same land, engine and numbers for most things, another story and other people on many maps. So where an Emerald hack is
compared with Emerald, all of Ruby is written: every map with its people and scripts, the trainers, the wild Pokemon, the places to wake up. What the engine
shares between its games (the PC, the nurse, berry trees) stays the engine's unless the hack changed it. Pokemon, moves and items are compared with a clean Ruby, as
for the other games.

The names come from pret/pokeruby and data/ruby_names.json (tools/gen_ruby_tables.py)."""
from __future__ import annotations

import contextlib
import json
import re
from pathlib import Path

from . import emerald_base, firered as fr, scripts as scr, text as textmod
from .emerald_base import NAMES, Ref, name
from .emerald_maps import Maps
from .emerald_scripts import Scripts
from .rom import Rom

STEMS = {("AXVE", 0): "pokeruby", ("AXVE", 1): "pokeruby_rev1", ("AXVE", 2): "pokeruby_rev2",
         ("AXPE", 0): "pokesapphire", ("AXPE", 1): "pokesapphire_rev1", ("AXPE", 2): "pokesapphire_rev2"}
SPELLED = {"sStarterMon": "sStarterMons", "sIngameTrades": "gIngameTrades", "sMultichoiceLists": "gMultichoiceLists", "sSpeciesToNationalPokedexNum": "gSpeciesToNationalPokedexNum",
           "gMoveDescriptionPointers": "gMoveDescriptions", "gAbilityDescriptionPointers": "gAbilityDescriptions", "sRegionMap_MapSectionLayout": "sRegionMapLayout", "gTrainerMoneyTable": "gTrainerMoney"}
# files of scripts no map owns that tell the story: Ruby's there too
RUBYS = {"new_game.inc", "prof_birch.inc", "players_house.inc", "elite_four.inc", "hall_of_fame.inc", "set_gym_trainers.inc", "cave_of_origin.inc", "movement.inc"}
OUTSIDE = {"MAP_TYPE_TOWN", "MAP_TYPE_CITY", "MAP_TYPE_ROUTE", "MAP_TYPE_OCEAN_ROUTE"}


def is_ruby(rom) -> bool:
    return rom.game_code in ("AXVE", "AXPE")


def NAMES_ARE_RUBYS() -> bool:
    return "special_names" in NAMES


class Handing(dict):
    """Names of flags or variables. One that Ruby leaves unused and a hack asks for gets the name of one that only Emerald's story has."""

    def __init__(self, table: dict, free: list[str], first: int, last: int):
        super().__init__(table)
        self.free, self.first, self.last, self.given = list(free), first, last, {}

    def get(self, key, other=None):
        if key not in self and self.first < 0x4000 and str(key).isdigit() and 0x500 < int(key) < 0x800:   # that a trainer was beaten
            who = NAMES["trainers"].get(str(int(key) - 0x500), "?")
            return other if who[0] == "?" else f"(TRAINER_FLAGS_START + {who})"
        if key not in self and self.free and str(key).isdigit() and self.first <= int(key) <= self.last:
            self[key] = self.given[key] = self.free.pop(0)
        return super().get(key, other)


GIVEN = "upc-ruby-numbers.json"         # in the tree: what was handed out, for the save converter


@contextlib.contextmanager
def names(tree: Path | str | None = None):
    """emerald_base's tables hold Ruby's while this is open. `tree`: a finished port, whose own numbers count too."""
    was = dict(NAMES)
    NAMES.clear()
    NAMES.update(json.loads((Path(__file__).parent / "data" / "ruby_names.json").read_text()))
    free = NAMES.pop("free")
    for kind, first, last in (("flags", 0x20, 0x8FF), ("vars", 0x4010, 0x40FF)):
        NAMES[kind] = Handing(NAMES[kind], free[kind], first, last)
    f = Path(tree) / GIVEN if tree else None
    if f and f.is_file():
        for kind, rows in json.loads(f.read_text()).items():
            table = NAMES[kind]
            table.update(rows)
            table.given.update(rows)
            table.free = [n for n in table.free if n not in rows.values()]
    try:
        yield
    finally:
        NAMES.clear()
        NAMES.update(was)
        textmod.INSTEAD.clear()
        textmod.COLOURS.clear()


# the colours of a text: Ruby's place in the palette -> the engine's (ruby_pictures.windows puts Ruby's colours there)
COLOURS = {1: 2, 2: 4, 3: 6, 4: 8, 5: 5, 6: 9, 7: 7, 8: 3, 9: 10, 10: 10, 15: 1}


class RubyRef(Ref):
    full = True

    def __init__(self, hack: Rom, base: Rom, decomp: Path):
        super().__init__(hack, base, decomp, STEMS[(base.game_code, base.revision)])
        for wanted, spelled in SPELLED.items():
            if spelled in self.at:
                self.at.setdefault(wanted, self.at[spelled])
        textmod.COLOURS.update(COLOURS)
        red = base.game_code == "AXVE"
        for code, *two in (("VERSION", "Ruby", "Sapphire"), ("EVIL_TEAM", "Magma", "Aqua"), ("GOOD_TEAM", "Aqua", "Magma"), ("EVIL_LEADER", "Maxie", "Archie"), ("GOOD_LEADER", "Archie", "Maxie"),
                           ("EVIL_LEGENDARY", "Groudon", "Kyogre"), ("GOOD_LEGENDARY", "Kyogre", "Groudon")):
            at = self.symbol("gExpandedPlaceholder_" + two[0 if red else 1])
            textmod.INSTEAD[code] = textmod.to_source(hack.raw(at, 16))[0]


class RubyScripts(Scripts):
    def _shared(self, off: int) -> bool:
        """A script of the engine's own: it lies in no map's file."""
        here = [self.where_defined[n] for n in self.ref.names.get(off, []) if n in self.where_defined]
        return bool(here) and all("maps" not in f.parts and f.name not in RUBYS for f in here)

    def _same(self, kind: str, off: int) -> bool:
        return self._shared(off) and super()._same(kind, off)

    def from_the_game(self) -> None:
        super().from_the_game()
        if (at := self.ref.at.get("S_OpenRegiceChamber")) is not None:   # ruby_engine's script goes there
            self.label("script", self.ref.where(at), None)

    def body(self, off: int, owner: str | None) -> list[str]:
        out, records = super().body(off, owner), False
        for i, l in enumerate(out):                                      # Ruby wipes the screen where Emerald takes a window away
            records |= l == "\tspecial ShowLinkBattleRecords"
            if records and l.startswith("\terasebox"):
                out[i], records = "\tspecial RemoveRecordsWindow", False
        return out

    def choose(self) -> None:
        """Nothing to go back to: the original's script is another story here."""
        roots = [k for k in self.roots | set(self.replace.values()) if k in self.nodes]
        live = self._reach(roots)
        self.replace = {l: k for l, k in self.replace.items() if k in live}
        self.new = {k: l for k, l in self.new.items() if k in live}


class RubyMaps(Maps):
    hidden = 0x258                                                      # FLAG_HIDDEN_ITEMS_START

    def __init__(self, ref: Ref, tree: Path, scripts: Scripts):
        super().__init__(ref, tree, scripts)
        self.old = {}
        self.folders, self.ids = {}, {}
        there = {p.parent.name for p in (self.tree / "data/maps").glob("*/map.json")}
        for m in self.now["maps"]:
            k = (m["group"], m["num"])
            n = NAMES["map_names"].get(f"{k[0]}.{k[1]}")
            if n is None:
                if k in self.new:
                    self.folders[k], self.ids[k] = self.new[k], f"MAP_UPC_MAP{k[0]}_{k[1]}"
                continue
            self.new.pop(k, None)
            if n[0] == "?":                                              # Ruby has it, Emerald does not
                n = n[1:]
                self.folders[k] = n if n not in there else n + "_RS"
                self.ids[k] = NAMES["maps"][str(k[0] << 8 | k[1])].lstrip("?") + ("" if n not in there else "_RS")
            else:
                self.folders[k], self.ids[k] = n, json.loads((self.tree / "data/maps" / n / "map.json").read_text())["id"]
        self.added = [k for k, f in self.folders.items() if f not in there]
        self.kept_ids: set[str] = set()

    def const(self, g: int, n: int) -> str | None:
        return self.ids.get((g, n))

    def layout(self, lid: int, l: dict) -> str:
        if lid in self.wanted_layouts:
            return self.wanted_layouts[lid]
        raw = NAMES["layouts"].get(str(lid), f"?LAYOUT_UPC_{lid}")
        new_id = self.wanted_layouts[lid] = raw.lstrip("?")
        w, h, border, blocks = self._layout_data(self.hack, l)
        pri, sec = self.tileset(l["primary_tileset_offset"], False), self.tileset(l["secondary_tileset_offset"], True)
        e = self.by_id.get(new_id)
        if e is None:
            folder = NAMES["layout_names"].get(str(lid), f"UpcLayout_{lid}_Layout")
            d = "data/layouts/" + folder.removesuffix("_Layout") + "_RS"
            e = {"id": new_id, "name": folder.removesuffix("_Layout") + "_RS_Layout", "width": w, "height": h, "primary_tileset": pri or "gTileset_General", "secondary_tileset": sec or "gTileset_Petalburg",
                 "border_filepath": f"{d}/border.bin", "blockdata_filepath": f"{d}/map.bin", "layout_version": "emerald"}
            self.layouts["layouts"].append(e)
            self.by_id[new_id] = e
            self.rep["new_layouts"].append(new_id)
        else:
            self.rep["changed"].setdefault("layouts", []).append(new_id)
        e.update({"width": w, "height": h, "primary_tileset": pri or e.get("primary_tileset"), "secondary_tileset": sec or e.get("secondary_tileset")})
        self._files[e["border_filepath"]], self._files[e["blockdata_filepath"]] = border, blocks
        return new_id

    def write_tilesets(self, dry: bool) -> None:
        """All of them: Emerald drew many anew."""
        self.all_tilesets = True
        super().write_tilesets(dry)

    def one(self, m: dict, folder: str, j: dict | None) -> dict:
        head, lists = self.header(m), self._lists(m)
        old = j or {}
        out = {"id": self.ids[(m["group"], m["num"])], "name": folder}
        out.update({k: head[k] for k in ("layout", "music")})
        out["region"] = old.get("region", "REGION_HOENN")
        out.update({k: head[k] for k in ("region_map_section", "requires_flash", "weather", "map_type")})
        open_ = head["map_type"] in OUTSIDE                              # Ruby goes by the kind of map
        rules = {"allow_cycling": open_ or head["map_type"] == "MAP_TYPE_UNDERGROUND", "allow_escaping": head["map_type"] == "MAP_TYPE_UNDERGROUND",
                 "allow_running": open_ or head["map_type"] == "MAP_TYPE_UNDERGROUND"}
        out.update({k: old.get(k, v) for k, v in rules.items()})
        out["show_map_name"], out["battle_scene"] = bool(bytes.fromhex(m["tail"])[2]), head["battle_scene"]
        if old.get("shared_scripts_map"):                                # the inside of secret bases: the engine's own scripts look after them
            self.rep["changed"].setdefault("maps", []).append(folder)
            return {**old, **{k: v for k, v in out.items() if k in old}}
        for key, mine, fn in self.LISTS:
            make = getattr(self, fn)
            out[key] = [make(e, folder, i) for i, e in enumerate(lists[mine])]
        out["connections"] = out["connections"] or None
        self._local_ids(old.get("object_events") or [], out["object_events"])
        self.scripts.map_scripts(folder, m["scripts_offset"], None, always=True)
        self.rep["changed"].setdefault("maps", []).append(folder)
        order = ("id", "name", "layout", "music", "region", "region_map_section", "requires_flash", "weather", "map_type", "allow_cycling", "allow_escaping", "allow_running",
                 "show_map_name", "battle_scene", "connections", "object_events", "warp_events", "coord_events", "bg_events")
        return {k: out[k] for k in order}

    def _local_ids(self, was: list[dict], now: list[dict]) -> None:
        """The engine names some people of its maps: whoever has the same script, flag or looks here gets the name."""
        free = list(range(len(now)))
        for o in was:
            if not (lid := o.get("local_id")):
                continue
            i = next((i for i in free if now[i]["script"] == o["script"] != "0x0"), None)
            if i is None and o["flag"] != "0":
                i = next((i for i in free if now[i]["flag"] == o["flag"]), None)
            if i is None:
                i = next((i for i in free if now[i]["graphics_id"] == o["graphics_id"]), None)
            if i is not None:
                free.remove(i)
                now[i] = {"local_id": lid, **now[i]}
                self.kept_ids.add(lid)

    def export(self, dry: bool = False) -> dict:
        self._files = {}
        out: dict[Path, dict] = {}
        self.lost_ids: set[str] = set()
        for m in self.now["maps"]:
            k = (m["group"], m["num"])
            if k not in self.folders:
                continue
            f = self.tree / "data/maps" / self.folders[k] / "map.json"
            old = json.loads(f.read_text()) if f.exists() else None
            self.lost_ids |= {o["local_id"] for o in (old or {}).get("object_events") or [] if o.get("local_id")}
            out[f] = self.one(m, self.folders[k], old)
        for lid in range(1, len(NAMES["layouts"]) + 1):                  # layouts only a script puts in place
            if lid not in self.wanted_layouts and (l := fr.layout_by_id(self.hack, self.now, lid)) and not l["implausible"]:
                self.layout(lid, l)
        self.scripts.from_the_game()
        self.scripts.follow()
        self.scripts_ready, self._dry = out, dry
        return self.rep

    def battle_tower(self) -> None:
        """Ruby's Battle Tower runs on code of its own that the engine has not: behind the door is Emerald's, unless the hack built something else there."""
        same = all(any(m == n for n in self.was["maps"] if (n["group"], n["num"]) == (m["group"], m["num"])) for m in self.now["maps"]
                   if self.ids.get((m["group"], m["num"])) in ("MAP_BATTLE_TOWER_LOBBY", "MAP_BATTLE_TOWER_BATTLE_ROOM"))
        door = next(((f, j, i) for f, j in self.scripts_ready.items() for i, w in enumerate(j["warp_events"]) if w["dest_map"] == "MAP_BATTLE_TOWER_LOBBY"), None)
        inside = self.tree / "data/maps/BattleFrontier_BattleTowerLobby/map.json"
        if not same or not door or not inside.exists():
            return
        f, j, i = door
        for w in j["warp_events"]:
            if w["dest_map"] == "MAP_BATTLE_TOWER_LOBBY":
                w["dest_map"] = "MAP_BATTLE_FRONTIER_BATTLE_TOWER_LOBBY"
        lobby = json.loads(inside.read_text())
        for w in lobby["warp_events"]:
            if w["dest_map"].startswith("MAP_BATTLE_FRONTIER_OUTSIDE"):
                w["dest_map"], w["dest_warp_id"] = j["id"], str(i)
        self.scripts_ready[inside] = lobby
        self.rep["battle_tower"] = "Emerald's"

    def write(self) -> dict:
        self.new = {k: self.folders[k] for k in self.added}
        self.battle_tower()
        self.rep["new_maps"] = list(self.new.values())
        rep = super().write()
        gone = self.lost_ids - self.kept_ids
        if gone and not self._dry:                                       # people only Emerald has: the engine's code still says their names
            f = self.tree / "include/constants/event_objects.h"
            t = f.read_text()
            if "UPC: people of Emerald's" not in t:
                at = t.rindex("#endif")
                f.write_text(t[:at] + "// UPC: people of Emerald's maps that are not on these\n" + "".join(f"#define {n} 0xFD\n" for n in sorted(gone)) + "\n" + t[at:])
        rep["people_of_emerald_only"] = sorted(gone)
        return rep


# ---- what a comparison with Emerald's own source cannot give -----------------------------------------------------------------------------------
def the_rest(ref: Ref, maps: RubyMaps | None, tree: Path, dry: bool, step) -> None:
    if maps is not None:
        _the_rest(ref, maps, tree, dry, step)
    if not dry:
        (tree / GIVEN).write_text(json.dumps({k: NAMES[k].given for k in ("flags", "vars")}))


def _the_rest(ref: Ref, maps: RubyMaps, tree: Path, dry: bool, step) -> None:
    from . import ruby_pictures, ruby_title
    if ref.faithful:
        from . import battle_text
        def words():
            r = battle_text.apply(ref.hack.data, ref.base.data, "", tree, dry, battle_text.collect_ruby(ref, NAMES["songs"]))
            return {"kept": r["kept"], "difference_counts": {"battle messages": len(r["written"])}}
        step("battle_text", words)
    step("title_screen", lambda: ruby_title.apply(ref, tree, ref.base.game_code == "AXVE", dry))
    step("moving_tiles", lambda: ruby_pictures.moving_tiles(ref, tree, dry))
    step("doors", lambda: ruby_pictures.doors(ref, tree, dry))
    step("window_frames", lambda: ruby_pictures.windows(ref, tree, dry))
    step("introduction", lambda: ruby_pictures.birch(ref, tree, dry))
    step("rematches", lambda: rematches(ref, maps, tree, dry))
    step("people", lambda: ruby_pictures.objects(ref, tree, dry))
    step("trainer_pictures", lambda: ruby_pictures.trainers(ref, tree, dry))


def rematches(ref: Ref, maps: RubyMaps, tree: Path, dry: bool) -> dict:
    """Who wants to battle again, where, and with which teams (Ruby's Trainer's Eyes), in the engine's list."""
    f = tree / "src/battle_setup.c"
    t = f.read_text()
    m = re.search(r"(gRematchTable\[REMATCH_TABLE_ENTRIES\] =\n\{\n)(.*?)(^\};)", t, re.M | re.S)
    if not m:
        return {"failed": "the engine's list is not where it was", "difference_counts": {}}
    places = re.findall(r"\[(REMATCH_\w+)\] = REMATCH\((\w+)", m[2])
    a, n, r = ref.symbol("gTrainerEyeTrainers"), ref.size(ref.at["gTrainerEyeTrainers"]) // 16, ref.hack      # five trainers, the map, two bytes of nothing
    rows, free = {}, [p for p, _ in places]
    mine = []
    for i in range(n):
        ids = [name("trainers", v) if (v := r.u16(a + 16 * i + 2 * j)) else "TRAINER_NONE" for j in range(5)]
        where = maps.const(r.u16(a + 16 * i + 10), r.u16(a + 16 * i + 12))
        if ids[0] and where:
            mine.append(([x or "TRAINER_NONE" for x in ids], where))
    for ids, where in list(mine):                                     # whoever Emerald knows too keeps the place (its phone book goes by it)
        p = next((p for p, first in places if first == ids[0] and p in free), None)
        if p:
            rows[p] = (ids, where)
            free.remove(p)
            mine.remove((ids, where))
    common = [p for p in free if places.index(next(x for x in places if x[0] == p)) < next((i for i, x in enumerate(places) if x[0] == "REMATCH_WALLY_VR"), len(places))]
    left = []
    for ids, where in mine:
        if common:
            rows[common.pop(0)] = (ids, where)
        else:
            left.append(ids[0])
    body = "".join(f"    [{p}] = REMATCH({', '.join(rows[p][0])}, {rows[p][1]}),\n" if p in rows else f"    [{p}] = REMATCH(TRAINER_NONE, TRAINER_NONE, TRAINER_NONE, TRAINER_NONE, TRAINER_NONE, MAP_UNDEFINED),\n"
                   for p, _ in places)
    if not dry:
        f.write_text(t[:m.start(2)] + body + t[m.end(2):])
    return {"written": len(rows), "no_place": left, "difference_counts": {"rematches": len(rows)}}
