"""Slice 1 of the exporter: script bodies, text and movement data per map.

A ROM has no script labels, so every script, text string, movement block and mart list gets a generated, stable
label. The scripts a map owns are written to data/maps/<Map>/scripts.inc, scripts shared by several maps to
data/scripts/upc_shared_frlg.inc, so the exported project builds without the expansion's own FRLG script files
for those maps.

Ownership: every node (script, text, movement, mart list) is reachable from the roots of one or more maps
(map script table, object, coord and bg events). Reachable from exactly one map = owned by it, otherwise shared.

Names: <Base>_EventScript_<Role> where Role is the event (Obj3, Coord_4_7, Sign_2_9, MapScript_OnTransition) or
the root's role plus S/T/M/P and a counter for what it reaches (Obj3_S1, Obj3_T2). The expansion's own label at
the same event position is used only as a naming hint (and only if no other file defines it); nothing depends
on it. Nothing is guessed: pointers the exporter cannot classify, commands and specials without a counterpart
and movement actions the expansion lacks are listed in the returned report.
"""

from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from . import firered
from . import species_names
from . import text as textmod
from . import idflow, translate
from .export import TABLES as FRTABLES
from .export import expansion_constants
from .rom import Rom

MOVE = json.loads((Path(__file__).parent / "data" / "movement_firered.json").read_text())
SPECIES_EGG = 412        # what FireRed calls an egg where it names a species
KIND_LABEL = {"script": "EventScript", "text": "Text", "movement": "Movement", "mart": "Mart", "braille": "Braille"}
KIND_LETTER = {"script": "S", "text": "T", "movement": "M", "mart": "P", "braille": "B"}
TYPE_SHORT = {1: "OnLoad", 2: "OnFrame", 3: "OnTransition", 4: "OnWarp", 5: "OnResume", 6: "OnDive", 7: "OnReturn"}
VAR_ARGS = {"var", "var1", "var2", "destination", "source", "output"}
FLAG_ARGS = {"flag", "worldmapflag"}
FLAG_COMMANDS = {"setflag", "clearflag", "checkflag", "setworldmapflag"}
SHARED = "shared"
SHARED_FILE = "data/scripts/upc_shared_frlg.inc"
COMPAT_FILE = "data/scripts/upc_stock_compat_frlg.inc"
# stock files that only exist to serve the maps' own scripts; blocks that the export replaces are removed from them
PRUNABLE = ("data/scripts/trainers_frlg.inc", "data/text/trainers_frlg.inc")
LABEL_RE = re.compile(r"^([A-Za-z_]\w*)::?\s*(?:@.*)?$")
TOKEN_RE = re.compile(r"[A-Za-z_]\w*")


def trainer_flag(v: int) -> str | None:
    """Flags 0x500 on say which trainers are beaten, by number, and the expansion numbers the trainers differently."""
    n = FRTABLES["trainers"].get(str(v - 0x500)) if 0x500 < v < 0x800 else None
    return f"TRAINER_FLAGS_START + {n}" if n else None


def camel_to_upper(s: str) -> str:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", s)
    return re.sub(r"[^A-Za-z0-9]+", "_", s).upper().strip("_")


def split_blocks(text: str) -> list[tuple[list[str], str]]:
    """Split assembler source into (labels, text) blocks, each starting at a label line. Lines before the first
    label form a block without labels."""
    blocks: list[tuple[list[str], str]] = []
    labels: list[str] = []
    cur: list[str] = []
    for line in text.splitlines():
        m = LABEL_RE.match(line)
        if m:
            if labels and all(LABEL_RE.match(x) for x in cur):  # consecutive labels share a block
                labels.append(m[1])
                cur.append(line)
                continue
            if cur:
                blocks.append((labels, "\n".join(cur)))
            labels, cur = [m[1]], [line]
        else:
            cur.append(line)
    if cur:
        blocks.append((labels, "\n".join(cur)))
    return blocks


def scan_labels_text(text: str) -> set[str]:
    return {m[1] for m in map(LABEL_RE.match, text.splitlines()) if m}


def scan_labels(path: Path) -> set[str]:
    return scan_labels_text(path.read_text(errors="ignore"))


def match_stock(exp: dict, ev: dict) -> dict:
    """Pair ROM events with the expansion's own FRLG events at the same position, in the same order the map
    exporter uses. Returns {("obj", i) | ("coord", k) | ("bg", k): stock event}."""
    from .export_maps import _queues
    obj = _queues(exp["objects"], lambda o: (o["x"], o["y"]))
    coord = _queues(exp["coords"], lambda o: (o["x"], o["y"], o.get("var_value")))
    bg = _queues(exp["bgs"], lambda o: (o["x"], o["y"]))
    out = {}
    for i, o in enumerate(ev["objects"]):
        st = obj.take((o["x"], o["y"]))
        if st:
            out[("obj", i)] = st
    for k, c in enumerate(ev["coords"]):
        st = coord.take((c["x"], c["y"], str(c["trigger_value"])))
        if st:
            out[("coord", k)] = st
    for k, b in enumerate(ev["bgs"]):
        if b["kind"] <= 4:
            st = bg.take((b["x"], b["y"]))
            if st:
                out[("bg", k)] = st
    return out


def num_berries(tree: Path) -> int | None:
    """The expansion's NUM_BERRIES: one more than the berries FOREACH_BERRY lists."""
    p = Path(tree) / "include/constants/berries.h"
    m = re.search(r"#define\s+FOREACH_BERRY\(\w+\)((?:.*\\\n)*.*)", p.read_text()) if p.exists() else None
    return len(re.findall(r"\b\w+\(\w+\)", m[1])) + 1 if m else None


def _bad_berry(operand: str, last: int | None) -> bool:
    try:
        v = int(operand, 0)
    except ValueError:  # a constant: the tree defines it
        return False
    return v == 0 or (last is not None and v > last)


def _bad_tree(operand: str) -> bool:
    """A tree id past berryTrees[BERRY_TREES_COUNT] writes outside the save array."""
    try:
        return int(operand, 0) >= 128
    except ValueError:
        return False


ENGINE_OWNER = "255.251"   # what the engine itself starts (export_engine_scripts)
NEW_GAME_OWNER = "255.252"   # what a new game runs first (export_newgame_script)
STEP_OWNER = "255.254"   # walking scripts (export_step_scripts)
ROUTINE_OWNER = "255.253"   # scripts one of the hack's own routines starts (relink)
ITEM_OWNER = "255.255"   # scripts run by items, not by a map (export_item_scripts)


# FireRed's movements the expansion has under another name or not at all. A dropped step leaves the character a tile short for
# the rest of the scene, so each becomes the same distance in about the same time. The speeds are named one step apart: FireRed's
# walk_slower (32 frames a tile) is the expansion's walk_slow, and its walk_slow (24) is the expansion's walk_slow_stairs.
MOVE_STAND_INS: dict[str, list[str]] = {"emote_smile": ["emote_heart"], "ride_water_current_lefft": ["ride_water_current_left"],
                                        "shake_head_or_walk_in_place": ["walk_in_place_down"]}
for _d in ("down", "up", "left", "right"):
    MOVE_STAND_INS |= {f"walk_slower_{_d}": [f"walk_slow_{_d}"], f"walk_slowest_{_d}": [f"walk_slow_{_d}"] + ["delay_16"] * 8,
                       f"face_{_d}_fast": [f"face_{_d}"], f"player_run_{_d}_slow": [f"walk_{_d}"], f"glide_{_d}": [f"walk_fast_{_d}"],
                       f"spin_{_d}": [f"walk_fast_{_d}"], f"jump_special_with_effect_{_d}": [f"jump_special_{_d}"]}
for _n in ("raise_hand_and_stop", "raise_hand_and_jump", "raise_hand_and_swim"):
    MOVE_STAND_INS[_n] = ["face_down"]

SCRIPT_LAYOUTS: set[int] = set()     # the layouts scripts put in place, for the map exporter
STEP_CALLBACKS = {0: "STEP_CB_DUMMY", 2: "STEP_CB_DUMMY", 3: "STEP_CB_DUMMY", 5: "STEP_CB_DUMMY", 6: "STEP_CB_DUMMY", 1: "STEP_CB_ASH", 4: "STEP_CB_ICEFALL_CAVE", 7: "STEP_CB_CRACKED_FLOOR"}    # FireRed's ice is 4, which is Sootopolis's in the expansion; 2, 3, 5 and 6 do nothing in FireRed

MOVE_TABLE_REF, FR_MOVES = 0x645B4, 0xAA         # FireRed 1.0: where its table of movement actions is named, and how many it has


def more_moves(rom, macros) -> dict[int, list[str]]:
    """Movements a hack added after FireRed's. Unbound has the sideways stairs patch: sixteen steps that walk backwards at four speeds,
    then the diagonal ones, eight to a speed; each faces one way and goes another (measured in the original: see docs/limits.md)."""
    d = rom.data
    if getattr(rom, "game_code", "") != "BPRE" or getattr(rom, "revision", 0) != 0:
        return {}
    at = struct.unpack_from("<I", d, MOVE_TABLE_REF)[0] - 0x08000000 + 4 * FR_MOVES
    if not 0 < at < len(d) - 0x100:
        return {}
    step = struct.unpack_from("<I", d, at)[0] - 0x08000000
    if not 0 < step < len(d) - 0x10:
        return {}
    code = struct.unpack_from("<I", d, step)[0] - 0x08000001
    if not 0 < code < len(d) - 0x10 or d[code:code + 8] != bytes.fromhex("30b5041c0d1c0122"):
        return {}
    face = ("down", "up", "left", "right")
    ways = ("southwest", "northwest", "southwest", "southeast", "southeast", "northeast", "northwest", "northeast")
    out: dict[int, list[str]] = {}

    def add(n: int, looks: str, step: str) -> None:
        steps = [f"face_{looks}", "lock_facing_direction", step, "unlock_facing_direction"]
        if set(steps) <= set(macros):
            out[n] = steps
    for speed, first in enumerate((0x08, 0x0C, 0x10, 0x1D)):         # the same steps forwards
        for i in range(4):
            step = MOVE["macro"][str(first + (i ^ 1))]
            other = step.replace("slow_", "slow_stairs_")
            add(0xAA + 4 * speed + i, face[i], other if step.startswith("walk_slow_") and other in macros else step)
    for speed, walk in enumerate(("walk_slow_diag", "walk_diag", "walk_diag", "walk_diag")):
        for i in range(8):
            add(0xC2 + 8 * speed + i, face[i % 4], f"{walk}_{ways[i]}")
    return out


class Plan:
    """Partition and name everything reachable from the maps' script roots."""

    def __init__(self, rom: Rom, maps: dict, decoded: dict, T: dict, tree: Path, selected: set[str] | None,
                 hints: bool = True) -> None:
        self.rom, self.T, self.tree = rom, T, Path(tree)
        self.scripts = decoded["scripts"]
        self.rom_maps = maps
        self.selected = selected  # MAP_ constants being exported (None = all)
        self.hints = hints
        self.rep: dict = {}
        self.maps: dict[str, dict] = {}
        self.adj: dict[tuple, list[tuple]] = {}
        self.node_label: dict[tuple, str] = {}
        self.node_owner: dict[tuple, str] = {}
        self.node_order: list[tuple] = []
        self.local_names: dict[str, dict[int, str]] = {}
        self.used_labels: set[str] = set()
        self.values = json.loads((Path(__file__).parent / "data" / "script_values.json").read_text())
        self.value_fn = self._value
        self.ctx_hint = type("Hint", (), {"item": False, "setvar": None, "id": None, "families": {}, "crossing": {}})()
        self.ctx_hint.families = idflow.families(rom, self.scripts, lambda c: translate.own_code_vars(rom, c), self.ctx_hint.crossing,
                                                  lambda c: translate.unread_code(rom, c))
        from .export import expansion_constants
        self.valid = {"vars": expansion_constants(self.tree, "vars.h", "VAR_") | expansion_constants(self.tree, "vars_frlg.h", "VAR_"),
                      "flags": expansion_constants(self.tree, "flags.h", "FLAG_") | expansion_constants(self.tree, "flags_frlg.h", "FLAG_"),
                      "songs": expansion_constants(self.tree, "songs.h", "MUS_") | expansion_constants(self.tree, "songs.h", "SE_"),
                      "items": expansion_constants(self.tree, "items.h", "ITEM_")}
        from .export_learnsets import _resolver
        self.item_names = _resolver(self.tree, "items.h", "ITEM_", "items")
        tms = self.tree / "include/constants/tms_hms.h"
        self.valid["tm_moves"] = set(re.findall(r"F\((\w+)\)", tms.read_text())) if tms.exists() else set()
        self.reserved = self._reserved_labels()
        self.reserved_local = self._reserved_locals()
        self.reserved_local_hdr = self._reserved_locals(headers_only=True)
        self.res = translate.Result()
        self.em_macros = json.loads((Path(__file__).parent / "data" / "script_cmds_expansion.json").read_text())["all_macros"]
        self.exp_move_macros, self.exp_move_consts = self._expansion_movement()
        for m in maps["maps"]:
            self._add_map(m)
        self._graph()
        self._own()
        self._name()

    # ---- environment of the target tree -------------------------------------------------------------------
    def _is_selected(self, info: dict) -> bool:
        ent = info["ent"]
        return bool(ent and ent["exp"]) and (self.selected is None or ent["const"] in self.selected)

    def selected_names(self) -> set[str]:
        return {v["exp"]["name"] for v in self.T["maps"].values()
                if v.get("exp") and (self.selected is None or v["const"] in self.selected)}

    def _reserved_labels(self) -> set[str]:
        """Labels defined by files that stay: a generated label must not collide with them."""
        out: set[str] = set()
        t = self.tree
        names = self.selected_names()
        skip = {t / "data/maps" / n / "scripts.inc" for n in names}
        files = list((t / "data").rglob("*.inc")) + list((t / "data").glob("*.s"))
        for f in files:
            rel = str(f.relative_to(t))
            if f in skip or rel in PRUNABLE or rel in (SHARED_FILE, COMPAT_FILE):
                continue
            out |= scan_labels(f)
        return out

    def _reserved_locals(self, headers_only: bool = False) -> set[str]:
        out: set[str] = set()
        t = self.tree
        names = self.selected_names()
        for f in (t / "include/constants").glob("*.h"):
            if f.name == "map_event_ids.h":
                continue
            out |= set(re.findall(r"\b(LOCALID_\w+)", f.read_text(errors="ignore")))
        if headers_only:
            return out
        for f in (t / "data/maps").glob("*/map.json"):
            if f.parent.name in names:
                continue
            out |= set(re.findall(r"\"(LOCALID_\w+)\"", f.read_text(errors="ignore")))
        return out

    def _expansion_movement(self) -> tuple[set[str], set[str]]:
        t = self.tree
        macros = set(re.findall(r"create_movement_action\s+(\w+)", (t / "asm/macros/movement.inc").read_text()))
        consts = set(re.findall(r"#define\s+(MOVEMENT_ACTION_\w+)", (t / "include/constants/event_object_movement.h").read_text()))
        return macros, consts

    # ---- maps and roots ------------------------------------------------------------------------------------
    def _add_map(self, m: dict) -> None:
        key = f"{m['group']}.{m['num']}"
        ent = self.T["maps"].get(key)
        exp = ent["exp"] if ent else None
        if exp:
            base = exp["name"][:-5] if exp["name"].endswith("_Frlg") else exp["name"]
        else:
            base = "Item" if key == ITEM_OWNER else "Step" if key == STEP_OWNER else "NewGame" if key == NEW_GAME_OWNER else "Engine" if key == ENGINE_OWNER else "Routine" if key == ROUTINE_OWNER else (ent or {}).get("dir") or key.replace(".", "_")
        info = {"key": key, "m": m, "ent": ent, "exp": exp, "base": base, "roots": [],
                "const": (ent or {}).get("const", key), "root_label": {}}
        self.maps[key] = info
        ev = m.get("events") or {"objects": [], "coords": [], "bgs": []}
        stock = match_stock(exp, ev) if exp and self.hints else {}
        info["stock"] = stock
        roots = info["roots"]
        for r_idx, (typ, tbl) in enumerate(self.map_script_entries(m)):
            short = TYPE_SHORT.get(typ, f"Type{typ}")
            if isinstance(tbl, list):
                for j, (_, _, s) in enumerate(tbl):
                    roots.append((f"MapScript_{short}{j}", ("script", s), None, ("mapscript", r_idx, j)))
            else:
                roots.append((f"MapScript_{short}", ("script", tbl), None, ("mapscript", r_idx, None)))
        for i, o in enumerate(ev["objects"]):
            if o["kind"] != 255 and o["script_offset"] is not None:
                hint = (stock.get(("obj", i)) or {}).get("script")
                roots.append((f"Obj{i + 1}", ("script", o["script_offset"]), hint, ("obj", i)))
        seen_role: set[str] = set()
        for k, c in enumerate(ev["coords"]):
            if c["script_offset"]:
                hint = (stock.get(("coord", k)) or {}).get("script")
                role = f"Coord_{c['x']}_{c['y']}"
                role = role if role not in seen_role else f"{role}_{k}"
                seen_role.add(role)
                roots.append((role, ("script", c["script_offset"]), hint, ("coord", k)))
        for k, b in enumerate(ev["bgs"]):
            if b["kind"] <= 4 and b["script_offset"]:
                hint = (stock.get(("bg", k)) or {}).get("script")
                role = f"Sign_{b['x']}_{b['y']}"
                role = role if role not in seen_role else f"{role}_{k}"
                seen_role.add(role)
                roots.append((role, ("script", b["script_offset"]), hint, ("bg", k)))

    def map_script_entries(self, m: dict) -> list[tuple[int, object]]:
        """[(type, script offset | [(var, value, script offset)])] from the map's script table."""
        rom, o = self.rom, m.get("scripts_offset")
        out: list[tuple[int, object]] = []
        if o is None:
            return out
        for _ in range(32):
            t = rom.u8(o)
            if t == 0:
                break
            p = rom.ptr_at(o + 1)
            if p is not None:
                if t in (2, 4):
                    ent = []
                    q = p
                    for _ in range(64):
                        if rom.u16(q) == 0:
                            break
                        s = rom.ptr_at(q + 4)
                        if s is not None:
                            ent.append((rom.u16(q), rom.u16(q + 2), s))
                        q += 8
                    out.append((t, ent))
                else:
                    out.append((t, p))
            o += 5
        return out

    # ---- graph, ownership, names ---------------------------------------------------------------------------
    def _graph(self) -> None:
        rom = self.rom
        for off, cmds in self.scripts.items():
            edges: list[tuple] = []
            for c in cmds:
                for argname, v, kind in translate.pointer_args(c, rom):
                    if kind == "unknown":
                        self.rep.setdefault("unclassified_pointer", []).append(f"{c['name']}.{argname}@0x{c['offset']:x}")
                        continue
                    edges.append((kind, rom.off(v)))
            self.adj[("script", off)] = edges

    def _own(self) -> None:
        owners: dict[tuple, set[str]] = {}
        for key, info in self.maps.items():
            stack = [r[1] for r in info["roots"]]
            seen: set[tuple] = set()
            while stack:
                n = stack.pop()
                if n in seen:
                    continue
                seen.add(n)
                stack.extend(self.adj.get(n, []))
            for n in seen:
                owners.setdefault(n, set()).add(key)
        self.owners = owners

    def _uniq(self, name: str) -> str:
        n, i = name, 2
        while n in self.used_labels or n in self.reserved:
            n = f"{name}_{i}"
            i += 1
        self.used_labels.add(n)
        return n

    def _name(self) -> None:
        for key in sorted(self.maps, key=lambda k: tuple(map(int, k.split(".")))):
            info = self.maps[key]
            for role, node, hint, tag in info["roots"]:
                self._name_tree(info, role, node, hint, tag)

    def _name_tree(self, info: dict, role: str, node: tuple, hint: str | None, tag: tuple) -> None:
        counters: dict[str, int] = {}
        queue = [(node, role, hint)]
        while queue:
            n, r, h = queue.pop(0)
            if n in self.node_label:
                continue
            own = self.owners.get(n, set())
            owner = next(iter(own)) if len(own) == 1 and not own & {ITEM_OWNER, STEP_OWNER, NEW_GAME_OWNER, ROUTINE_OWNER, ENGINE_OWNER} else SHARED
            self.node_owner[n] = owner
            self.node_order.append(n)
            if owner == SHARED:
                stem = f"Shared_{KIND_LABEL[n[0]]}_{info['base']}_{r}"
            else:
                stem = f"{info['base']}_{KIND_LABEL[n[0]]}_{r}"
            if h and self._hint_ok(h):
                label = h
                self.used_labels.add(h)
            else:
                label = self._uniq(stem)
            self.node_label[n] = label
            for e in self.adj.get(n, []):
                if e not in self.node_label:
                    counters[e[0]] = counters.get(e[0], 0) + 1
                    queue.append((e, f"{role}_{KIND_LETTER[e[0]]}{counters[e[0]]}", None))
        info["root_label"][tag] = self.node_label[node]

    def _hint_ok(self, h: str) -> bool:
        return h not in self.used_labels and h not in self.reserved and re.fullmatch(r"[A-Za-z_]\w*", h) is not None

    # ---- translation ---------------------------------------------------------------------------------------
    def _hack_move(self, v: int) -> str | None:
        """Expansion MOVE_ constant for a hack move id past FireRed's table, matched by the hack's name."""
        if not hasattr(self, "_hack_move_consts"):
            base = firered.anchor_move_names(self.rom)
            consts = {species_names.norm(c[5:]): c for c in expansion_constants(self.tree, "moves.h", "MOVE_")}
            self._hack_move_consts = {}
            for i in range(firered.NUM_MOVES, 1024):
                raw = self.rom.raw(base + i * firered.MOVE_NAME_LEN, firered.MOVE_NAME_LEN)
                nm = textmod.decode(raw.split(b"\xff")[0]).strip()
                if not nm or not re.fullmatch(r"[A-Za-z0-9 .'’\-é♀♂]+", nm):
                    break
                if species_names.norm(nm) in consts:
                    self._hack_move_consts[i] = consts[species_names.norm(nm)]
        return self._hack_move_consts.get(v)

    def _value(self, cmd: str, arg: str, v: int, args: dict | None = None) -> str | None:
        """Expansion constant for a typed numeric argument (item, song, ...), or None to keep the number."""
        if arg in VAR_ARGS and v >= 0x4000:
            n = self.T["vars"].get(str(v))
            return n if n in self.valid["vars"] else None
        if arg in FLAG_ARGS and cmd in FLAG_COMMANDS:
            if t := trainer_flag(v):
                return t
            n = self.T["flags"].get(str(v))
            if n is None:
                return None
            if n in self.valid["flags"]:
                return n
            return next((a for a in self.T["flag_aliases"].get(str(v), []) if a in self.valid["flags"]), None)
        if arg == "trainer" and cmd in ("settrainerflag", "cleartrainerflag", "checktrainerflag"):
            return FRTABLES["trainers"].get(str(v))
        if arg == "move" and cmd in ("checkpartymove", "buffermovename") and v >= firered.NUM_MOVES:
            return self._hack_move(v)   # a move the hack added past FireRed's table: matched by name
        if cmd == "setmaplayoutindex" and v < 0x4000:
            from .export_maps import T as maptab
            if firered.layout_by_id(self.rom, self.rom_maps, v) is None and str(v) not in maptab["layouts"]:
                self.rep.setdefault("unmapped_value", []).append(f"setmaplayoutindex {v}")
                return "LAYOUT_NONE"
            SCRIPT_LAYOUTS.add(v)
            return maptab["layouts"].get(str(v), {}).get("exp_id") or f"LAYOUT_UPC_{v}"
        if cmd == "setstepcallback":
            return STEP_CALLBACKS.get(v)
        fam = getattr(self.ctx_hint, "setvar", None)
        if fam == "species" and cmd == "setvar" and arg == "value":
            cmd, arg, fam = "playmoncry", "species", None
        if fam and cmd == "setvar" and arg == "value" and v < len(translate.SETVAR_FAMILIES[fam]):
            return translate.SETVAR_FAMILIES[fam][v]
        fam = getattr(self.ctx_hint, "id", None)     # what the number turns out to be, by where the variable goes (idflow)
        if fam and v < 0x4000 and (cmd, arg) in (("setvar", "value"), ("setorcopyvar", "source"), ("compare_var_to_value", "value")):
            if fam == "species" and v == SPECIES_EGG:
                return "SPECIES_EGG"
            if fam == "move" and v >= firered.NUM_MOVES:
                return self._hack_move(v)
            cmd, arg = {"item": ("additem", "itemId"), "species": ("playmoncry", "species"), "move": ("buffermovename", "move")}[fam]
        if cmd == "setorcopyvar" and arg == "source" and getattr(self.ctx_hint, "item", None) and v < 0x4000:
            cmd, arg = ("additem", "itemId") if self.ctx_hint.item == "item" else ("playbgm", "song")
        for cat, spec in self.values["decoded_args"].items():
            if spec.get(cmd) == arg:
                name = self.values["categories"][cat].get(str(v))
                if cat == "multichoice" and v < 0x100:
                    from . import own_choices
                    name = own_choices.constant(self.rom, v, name)
                if cat == "species":  # the hack's own numbering, matched by name
                    name = species_names.RENUMBERED.get(v, name)
                if cat == "item" and v < 0x4000 and not (name or "").startswith(("ITEM_TM", "ITEM_HM")):
                    # an item the hack added or put in place of another: FireRed's own table does not know it
                    name = self.item_names(v) or name
                if name is None and cat == "song":    # a song the hack added
                    name = self.song_name(v)
                if name is None and cat == "heal":   # a point the hack added, or a number no table has
                    from .export_heal import script_name
                    return script_name(self.rom, v)
                if name is None:
                    if v < 0x4000:  # 0x4000 and up are variables, which stay as numbers
                        self.rep.setdefault("unmapped_value", []).append(f"{cmd}.{arg}={v} ({cat})")
                    return None
                return self._defined(cat, name, v)
        return None

    def _defined(self, cat: str, name: str, v: int) -> str | None:
        """`name` if the tree defines it, else a close spelling or the numbered form, else None (reported)."""
        if cat == "song" and self.valid["songs"]:
            for c in (name, name.replace("MUS_", "MUS_RG_", 1), name.replace("MUS_RS_", "MUS_", 1), name.replace("SE_", "SE_RG_", 1)):
                if c in self.valid["songs"]:
                    return c
            self.rep.setdefault("unmapped_value", []).append(f"song {name} ({v})")
            return None
        if cat == "item" and (name.startswith(("ITEM_TM_", "ITEM_HM_"))) and self.valid["tm_moves"]:
            if name[8:] in self.valid["tm_moves"]:
                return name
            # the hack changed which moves are TMs: refer to the item by its number (TM01 is item 289, HM01 item 339)
            if 289 <= v <= 338:
                return f"ITEM_TM{v - 288:02d}"
            if 339 <= v <= 346:
                return f"ITEM_HM{v - 338:02d}"
        return name

    def song_name(self, sid: int) -> str | None:
        from . import export_music
        return self.values["categories"]["song"].get(str(sid)) or export_music.NEW_SONGS.get(sid)

    def label_for(self, v: int, kind: str) -> str:
        n = (kind, self.rom.off(v))
        lab = self.node_label.get(n)
        if lab is None:
            self.rep.setdefault("unnamed_pointer", []).append(f"{kind}@{v:08X}")
            return f"0x{v:08X}"
        return lab

    def render(self) -> tuple[dict[str, str], dict]:
        """Returns ({relative path: file text}, report)."""
        rom = self.rom
        by_owner: dict[str, list[tuple]] = {}
        for n in self.node_order:
            by_owner.setdefault(self.node_owner[n], []).append(n)
        files: dict[str, str] = {}
        for owner, nodes in by_owner.items():
            info = self.maps.get(owner)
            if owner != SHARED and not self._is_selected(info):
                continue
            ctx = self._ctx(info if owner != SHARED else None)
            lines: list[str] = []
            for n in nodes:
                kind, off = n
                label = self.node_label[n]
                if kind == "script":
                    cmds = self.scripts.get(off)
                    if cmds:
                        body = translate.translate_body(rom, cmds, self.em_macros, self.res, ctx)
                        body = self._guard_macros(label, body)
                    else:
                        self.rep.setdefault("undecodable_script", []).append(label)
                        body = ["\tend"]
                    lines += [f"{label}::"] + body + [""]
                elif kind == "text":
                    lines += self._render_text(label, off)
                elif kind == "braille":
                    lines += self._render_braille(label, off)
                elif kind == "movement":
                    lines += self._render_movement(label, off)
                elif kind == "mart":
                    lines += self._render_mart(label, off)
            if owner == SHARED:
                files[SHARED_FILE] = "@ Generated by upc: scripts, text and data shared by several maps.\n\n" + "\n".join(lines) + "\n"
            else:
                files[f"data/maps/{info['exp']['name']}/scripts.inc"] = \
                    "\n".join(self._map_scripts_table(info) + [""] + lines) + "\n"
        for info in self.maps.values():  # maps that own nothing still need their (possibly empty) table
            if self._is_selected(info):
                path = f"data/maps/{info['exp']['name']}/scripts.inc"
                files.setdefault(path, "\n".join(self._map_scripts_table(info)) + "\n")
        files.setdefault(SHARED_FILE, "@ Generated by upc: scripts, text and data shared by several maps.\n")
        if translate.CFRU_LISTS_USED:   # the hack's own list menus (CFRU), as text labels for dynmultipush
            extra = []
            for n in sorted(translate.CFRU_LISTS_USED):
                for i, ptr in enumerate(translate.CFRU_LISTS[n]):
                    extra += self._render_text(f"UpcList_{n}_{i}", ptr - 0x08000000)
            if set(translate.CFRU_LISTS) <= translate.CFRU_LISTS_USED:
                for n, labels in sorted(translate.CFRU_LISTS_MADE.items()):
                    for i, ptr in enumerate(labels):
                        extra += self._render_text(f"UpcList_{n}_{i}", ptr - 0x08000000) if ptr >> 24 in (8, 9) else []
            files[SHARED_FILE] += "\n" + "\n".join(extra) + "\n"
        rep = {k: ({"count": len(v), "sample": v[:8]} if isinstance(v, list) else v) for k, v in self.rep.items()}
        return files, rep

    def _guard_macros(self, label: str, body: list[str]) -> list[str]:
        """The expansion's macros reject operands the original engine ignored (setberrytree with berry 0, or past the last
        berry, fails the build). Comment such a line out and report it, rather than stop the whole build on it."""
        out = []
        last = num_berries(self.tree)
        for l in body:
            parts = l.replace(",", " ").split()
            if len(parts) >= 3 and parts[0] == "setberrytree" and (_bad_berry(parts[2], last) or _bad_tree(parts[1])):
                self.rep.setdefault("rejected_by_expansion", []).append(f"{label}: {l.strip()}")
                out.append("\t@ upc: the expansion rejects this operand: " + l.strip())
            else:
                out.append(l)
        return out

    def _ctx(self, info: dict | None) -> translate.Ctx:
        by_id: dict[int, int] = {}
        if info:
            for i, o in enumerate((info["m"].get("events") or {}).get("objects", [])):
                by_id.setdefault(o["local_id"], i)

        def localid(v: int) -> str:
            if v == 0xFF:
                return "LOCALID_PLAYER"
            if v == 0x7F:
                return "LOCALID_CAMERA"
            if info is None or v not in by_id:
                return str(v)
            return self.local_name(info["key"], by_id[v], create=True)

        ctx = translate.Ctx(label=self.label_for, localid=localid, value=self.value_fn, special_names=True)
        ctx.hint = self.ctx_hint
        return ctx

    def local_name(self, key: str, i: int, create: bool = False) -> str | None:
        names = self.local_names.setdefault(key, {})
        if i in names:
            return names[i]
        info = self.maps[key]
        n = (info["stock"].get(("obj", i)) or {}).get("local_id")
        # a stock name that another (unexported) map.json refers to must stay, so only headers can reject it
        if n and n not in self.reserved_local_hdr and n not in names.values():
            names[i] = n
            return n
        if not create:
            return None
        gen = f"LOCALID_{camel_to_upper(info['base'])}_{i + 1}"
        while gen in self.reserved_local or gen in names.values():
            gen += "_X"
        names[i] = gen
        return gen

    def selftest_candidate(self, const: str = "MAP_PALLET_TOWN") -> dict | None:
        """A sign or NPC script of the map that does nothing but show one message, for the emulator self-test.
        Returns {"script": label, "text_hex": bytes of the message as the ROM has them, "map": const}."""
        for info in self.maps.values():
            if info["const"] != const:
                continue
            for role, node, hint, tag in info["roots"]:
                cmds = self.scripts.get(node[1]) or []
                names = [c["name"] for c in cmds if c["name"] not in ("lock", "lockall", "faceplayer", "release", "releaseall", "end")]
                if names == ["loadword", "callstd"]:
                    lw = next(c for c in cmds if c["name"] == "loadword")
                    if self.rom.is_ptr(lw["args"]["value"]):
                        raw = self._slice_to(self.rom.off(lw["args"]["value"]), 0xFF)
                        if raw:
                            return {"map": const, "script": self.node_label[node], "text_hex": raw.hex()}
        return None

    # ---- map script table ----------------------------------------------------------------------------------
    def _map_scripts_table(self, info: dict) -> list[str]:
        name = info["exp"]["name"]
        out = [f"{name}_MapScripts::"]
        sub: list[str] = []
        used: set[str] = set()
        for r_idx, (typ, tbl) in enumerate(self.map_script_entries(info["m"])):
            tname = translate.MAP_SCRIPT_TYPES.get(typ)
            if tname is None:
                self.rep.setdefault("unknown_map_script_type", []).append(f"{info['const']}:{typ}")
                continue
            if isinstance(tbl, list):
                tl = f"{name}_MapScripts_{TYPE_SHORT[typ]}"
                if tl in used:   # a hack can list one table type twice (the game only reads the first): keep the label unique
                    tl += f"_{r_idx}"
                used.add(tl)
                out.append(f"\tmap_script {tname}, {tl}")
                sub.append(f"{tl}::")
                for j, (var, val, _) in enumerate(tbl):
                    sub.append(f"\tmap_script_2 {self._var(var)}, {val}, {info['root_label'][('mapscript', r_idx, j)]}")
                sub += ["\t.2byte 0", ""]
            else:
                out.append(f"\tmap_script {tname}, {info['root_label'][('mapscript', r_idx, None)]}")
        out.append("\t.byte 0")
        return out + [""] + sub

    def _var(self, v: int) -> str:
        return self.T["vars"].get(str(v)) or hex(v)

    # ---- data blocks ---------------------------------------------------------------------------------------
    def _slice_to(self, off: int, terminator: int) -> bytes | None:
        d = self.rom.data
        if off < 0 or off >= len(d):
            return None
        end = d.find(bytes([terminator]), off)
        if end < 0 or end - off > 4096:
            return None
        return d[off:end + 1]

    def _render_raw(self, label: str, off: int) -> list[str]:
        raw = self._slice_to(off, 0xFF)
        if raw is None:
            self.rep.setdefault("bad_data_pointer", []).append(label)
            return [f"{label}::", "\t.byte 0xFF", ""]
        out = [f"{label}::"]
        for i in range(0, len(raw), 12):
            out.append("\t.byte " + ", ".join(f"0x{b:02X}" for b in raw[i:i + 12]))
        return out + [""]

    def _render_braille(self, label: str, off: int) -> list[str]:
        """The expansion's braillemessage skips a 6 byte format header that FireRed's data does not have."""
        lines = self._render_raw(label, off)
        return lines[:1] + ["\tbrailleformat 3, 0, 25, 19, 6, 3"] + lines[1:]

    def _render_text(self, label: str, off: int) -> list[str]:
        raw = self._slice_to(off, 0xFF)
        if raw is None:
            self.rep.setdefault("bad_data_pointer", []).append(label)
            return [f"{label}::", '\t.string "$"', ""]
        src, problems = textmod.to_source(raw, self.song_name)
        if problems or '"' in src:
            self.rep.setdefault("text_kept_as_bytes", []).append(f"{label}: {'; '.join(problems) or 'double quote'}")
            return self._render_raw(label, off)
        parts = [p for p in re.split(r"(?<=\\n)|(?<=\\l)|(?<=\\p)", src) if p]
        out = [f"{label}::"]
        for i, p in enumerate(parts):
            out.append(f"\t.string \"{p}{'$' if i == len(parts) - 1 else ''}\"")
        if not parts:
            out.append('\t.string "$"')
        return out + [""]

    def _more_moves(self) -> dict[int, list[str]]:
        if not hasattr(self, "_moves"):
            self._moves = more_moves(self.rom, self.exp_move_macros)
        return self._moves

    def _render_movement(self, label: str, off: int) -> list[str]:
        raw = self._slice_to(off, 0xFE)
        out = [f"{label}::"]
        if raw is None:
            self.rep.setdefault("bad_data_pointer", []).append(label)
            return out + ["\tstep_end", ""]
        for i, b in enumerate(raw):
            name = MOVE["macro"].get(str(b))
            const = MOVE["const"].get(str(b))
            stand_in = MOVE_STAND_INS.get(name or "")
            if name and name.startswith("walk_slow_") and name.replace("slow_", "slow_stairs_") in self.exp_move_macros:
                out.append(f"\t{name.replace('slow_', 'slow_stairs_')}")     # the same step under the expansion's name for it
            elif stand_in and name not in self.exp_move_macros and set(stand_in) <= set(self.exp_move_macros):
                out += [f"\t{x}" for x in stand_in]
                if name.startswith("emote_"):
                    out.append("\tdelay_1")
            elif name and name in self.exp_move_macros:
                out.append(f"\t{name}")
                # The expansion drops the next command when an emote is followed straight away by another
                # (Ash's "!" then face left left him facing down). One frame of delay in between keeps it.
                if name.startswith("emote_") and i + 1 < len(raw) - 1 and "delay_1" in self.exp_move_macros:
                    out.append("\tdelay_1")
            elif const and const in self.exp_move_consts:
                out.append(f"\t.byte {const}")
            elif b >= FR_MOVES and b in self._more_moves():
                out += [f"\t{x}" for x in self._more_moves()[b]]
            else:
                self.rep.setdefault("unmapped_movement", []).append(f"{label}: {name or const or hex(b)}")
                out.append(f"\t@ UNMAPPED movement {name or const or hex(b)}")
        return out + [""]

    def _render_mart(self, label: str, off: int) -> list[str]:
        rom = self.rom
        out = ["\t.align 2", f"{label}::"]
        o = off
        for _ in range(64):
            if o + 2 > rom.size:
                break
            v = rom.u16(o)
            o += 2
            if v == 0:
                break
            out.append(f"\t.2byte {FRTABLES['items'].get(str(v), v)}")
        out.append("\tpokemartlistend")
        return out + [""]


# ---- reconciling with the files that stay -----------------------------------------------------------------------
def stock_blocks_of(tree: Path, names: set[str]) -> dict[str, str]:
    """label -> source block for every label the stock scripts.inc of the given maps define."""
    out: dict[str, str] = {}
    for n in names:
        p = Path(tree) / "data/maps" / n / "scripts.inc"
        if p.exists():
            for labels, body in split_blocks(p.read_text()):
                for l in labels:
                    out[l] = body
    old = Path(tree) / COMPAT_FILE   # a second export into the same tree must keep what the first one preserved
    if old.exists():
        for labels, body in split_blocks(old.read_text()):
            for l in labels:
                out.setdefault(l, body)
    return out


def reconcile(tree: Path, stock_blocks: dict[str, str], new_labels: set[str], exported_names: set[str]) -> dict:
    """After the exported scripts are written, make the rest of the tree consistent.

    stock_blocks maps every label the replaced stock script files defined to its source block.
    - blocks of the PRUNABLE files that the export replaces (label now defined by us) or that point at labels
      that no longer exist are removed;
    - any other file that still points at a stock label that no longer exists keeps working through a compat
      file that copies the stock blocks. They are listed in the report."""
    tree = Path(tree)
    gone = set(stock_blocks) - new_labels
    rep: dict = {"pruned_blocks": 0, "compat_blocks": [], "pruned_files": []}
    for rel in PRUNABLE:
        f = tree / rel
        if not f.exists():
            continue
        keep = []
        for labels, body in split_blocks(f.read_text()):
            if labels and (any(l in new_labels for l in labels) or (set(TOKEN_RE.findall(body)) & gone)):
                rep["pruned_blocks"] += 1
                if not any(l in new_labels for l in labels):  # pruned only for what it points at: a map we did not export may still use it
                    for l in labels:
                        stock_blocks = {**stock_blocks, l: body}
                        gone = gone | {l}
                continue
            keep.append(body)
        f.write_text("\n".join(keep) + "\n")
        rep["pruned_files"].append(rel)
    scan = list((tree / "data").rglob("*.inc")) + list((tree / "data").glob("*.s")) + list((tree / "src").rglob("*.c")) \
        + list((tree / "include").rglob("*.h")) + list((tree / "data/maps").rglob("map.json"))   # object events name scripts
    skip = {tree / SHARED_FILE, tree / COMPAT_FILE}
    need: set[str] = set()
    for f in scan:
        if f in skip or (f.parent.name in exported_names and f.name in ("scripts.inc", "map.json")):
            continue
        if f.name == "map_event_ids.h":
            continue
        need |= set(TOKEN_RE.findall(f.read_text(errors="ignore"))) & gone
    compat: dict[str, str] = {}
    stack = sorted(need)
    while stack:
        l = stack.pop()
        if l in compat or l not in stock_blocks:
            continue
        compat[l] = stock_blocks[l]
        stack.extend(sorted((set(TOKEN_RE.findall(stock_blocks[l])) & gone) - set(compat)))
    # a label some file in the tree defines after all (a hack's scripts can place a text next to another map's script than the
    # stock tree does) must not be defined a second time
    defined: set[str] = set()
    for f in list((tree / "data").rglob("*.inc")) + list((tree / "data").glob("*.s")):
        if f != tree / COMPAT_FILE:
            defined |= scan_labels(f)
    compat = {l: b for l, b in compat.items() if l not in defined}
    out = ["@ Generated by upc: stock FRLG blocks that files outside the exported maps still refer to"]
    done: set[str] = set()
    for l in sorted(compat):
        if compat[l] in done:
            continue
        done.add(compat[l])
        out.append(compat[l])
        rep["compat_blocks"].append(l)
    (tree / COMPAT_FILE).write_text("\n".join(out) + "\n")
    return rep


def hook_includes(tree: Path) -> None:
    """Add the generated shared and compat files to data/event_scripts.s (idempotent)."""
    f = Path(tree) / "data/event_scripts.s"
    s = f.read_text()
    add = "".join(f'\t.include "{rel}"\n' for rel in (SHARED_FILE, COMPAT_FILE) if rel not in s)
    if add:
        anchor = '\t.include "data/scripts/trainers_frlg.inc"\n'
        s = s.replace(anchor, anchor + add, 1) if anchor in s else s + "\n" + add
        f.write_text(s)


HELPER_HEAD = """// Written by upc: small helpers the translated scripts call in place of FireRed specials the expansion lacks.
#include "global.h"
#include "easy_chat.h"
#include "event_data.h"
#include "field_message_box.h"
#include "gba/m4a_internal.h"
#include "main.h"
#include "battle.h"
#include "battle_frontier.h"
#include "battle_setup.h"
#include "battle_tower.h"
#include "frontier_util.h"
#include "party_menu.h"
#include "random.h"
#include "script_pokemon_util.h"
#include "constants/battle_frontier.h"
#include "constants/script_menu.h"
#include "move.h"
#include "constants/frontier_util.h"
#include "constants/battle_frontier_trainers.h"
#include "constants/battle_frontier_mons.h"
#include "pokemon_storage_system.h"
#include "string_util.h"
#include "pokemon.h"
#include "item_menu.h"
#include "overworld.h"
#include "script.h"
#include "constants/items.h"
#include "follower_npc.h"
#include "event_object_movement.h"
#include "field_player_avatar.h"
#include "m4a.h"
#include "pokemon.h"
#include "rtc.h"
#include "string_util.h"
"""

HELPERS = {
    "UpcCheckPartyMove": """
// FireRed's checkpartymove for moves that are not field moves.
void UpcCheckPartyMove(void)
{
    u16 move = gSpecialVar_0x8004;
    u32 i, j;

    gSpecialVar_Result = PARTY_SIZE;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        u16 species = GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG);
        if (species == SPECIES_NONE)
            break;
        if (species == SPECIES_EGG)
            continue;
        for (j = 0; j < MAX_MON_MOVES; j++)
        {
            if (GetMonData(&gPlayerParty[i], MON_DATA_MOVE1 + j) == move)
            {
                gSpecialVar_Result = i;
                gSpecialVar_0x8004 = species;
                return;
            }
        }
    }
}
""",
    "UpcTrainerFromVar": """
// The next trainerbattle's trainer is in the variable VAR_0x8007 names (see ConfigureTrainerBattle), by the hack's own number:
// its scripts or its carried code put it there. The table gives the port's number.
u16 gUpcTrainerVar;
void UpcTrainerFromVar(void)
{
    static const u16 sTrainers[] = {/*TRAINERS*/};
    u32 id = VarGet(gSpecialVar_0x8007);

    gUpcTrainerVar = id < ARRAY_COUNT(sTrainers) ? sTrainers[id] : TRAINER_NONE;
}
""",
    "UpcHasCoins": """
u16 UpcHasCoins(void)
{
    return GetCoins() >= gSpecialVar_0x8007;
}
""",
    "UpcTradeInfo": """
// FireRed's in-game trades keep the trade's number in VAR_0x8004 and the party slot in VAR_0x8005: the expansion's the other way round.
u16 GetInGameTradeSpeciesInfo(void);
u16 UpcTradeInfo(void)
{
    u16 other = gSpecialVar_0x8005;
    u16 species;

    gSpecialVar_0x8005 = gSpecialVar_0x8004;
    species = GetInGameTradeSpeciesInfo();
    gSpecialVar_0x8005 = other;
    return species;
}
""",
    "UpcTradeSpecies": """
enum Species GetTradeSpecies(void);
u16 UpcTradeSpecies(void)
{
    u16 other = gSpecialVar_0x8004;
    u16 species;

    gSpecialVar_0x8004 = gSpecialVar_0x8005;
    species = GetTradeSpecies();
    gSpecialVar_0x8004 = other;
    return species;
}
""",
    "UpcTradeCreate": """
void CreateInGameTradePokemon(void);
// Left the expansion's way round: the trade scene that follows reads them too.
void UpcTradeCreate(void)
{
    u16 trade = gSpecialVar_0x8004;

    gSpecialVar_0x8004 = gSpecialVar_0x8005;
    gSpecialVar_0x8005 = trade;
    CreateInGameTradePokemon();
}
""",
    "UpcFanName": """
// FireRed counts the Trainer Fan Club's members from 0, the expansion by the flag each one has.
void Script_BufferFanClubTrainerName(void);
void UpcFanName(void)
{
    u16 member = gSpecialVar_0x8004;

    gSpecialVar_0x8004 = member + FANCLUB_MEMBER1;
    Script_BufferFanClubTrainerName();
    gSpecialVar_0x8004 = member;
}
""",
    "UpcIsFan": """
bool16 Script_IsFanClubMemberFanOfPlayer(void);
u16 UpcIsFan(void)
{
    u16 member = gSpecialVar_0x8004;
    bool32 fan;

    gSpecialVar_0x8004 = member + FANCLUB_MEMBER1;
    fan = Script_IsFanClubMemberFanOfPlayer();
    gSpecialVar_0x8004 = member;
    return fan;
}
""",
    "UpcNameBoxMon": """
// FireRed's special of its own for a Pokémon that went to a box: the expansion has one for both, told by VAR_0x8004.
void ChangePokemonNickname(void);
void UpcNameBoxMon(void)
{
    gSpecialVar_0x8004 = PC_MON_CHOSEN;
    ChangePokemonNickname();
}
""",
    "UpcPcScreenOn": """
// FireRed's PCs: 0 is a Pokémon Center's, 1 and 2 the one in the player's room.
void DoPCTurnOnEffect(void);
void UpcPcScreenOn(void)
{
    gSpecialVar_0x8004 = (gSpecialVar_0x8004 == 1 || gSpecialVar_0x8004 == 2) ? PC_LOCATION_PLAYER_HOUSE_FRLG : PC_LOCATION_OTHER;
    DoPCTurnOnEffect();
}
""",
    "UpcPcScreenOff": """
void DoPCTurnOffEffect(void);
void UpcPcScreenOff(void)
{
    gSpecialVar_0x8004 = (gSpecialVar_0x8004 == 1 || gSpecialVar_0x8004 == 2) ? PC_LOCATION_PLAYER_HOUSE_FRLG : PC_LOCATION_OTHER;
    DoPCTurnOffEffect();
}
""",
    "UpcListMenu": """
// FireRed's own lists stand behind the expansion's, whose numbers are Emerald's (see upc/own_lists.py).
void ShowScrollableMultichoice(void);
void UpcListMenu(void)
{
    u16 list = gSpecialVar_0x8004;

    gSpecialVar_0x8004 = list + SCROLL_MULTI_UPC_0;
    ShowScrollableMultichoice();
    gSpecialVar_0x8004 = list;
}
""",
    "UpcMoveTutor": """
// A move tutor: VAR_0x8005 is the tutor's number, by the hack's own table; the expansion's screen wants the move.
void UpcMoveTutor(void)
{
    static const u16 sTutors[] = {/*TUTORS*/};

    if (gSpecialVar_0x8005 < ARRAY_COUNT(sTutors))
        gSpecialVar_0x8005 = sTutors[gSpecialVar_0x8005];
    ChooseMonForMoveTutor();
}
""",
    "UpcMathAdd": """
// Variable VAR_0x8004 += VAR_0x8005 (each may name a variable). Returns TRUE if it was capped at 0xFFFF.
u16 UpcMathAdd(void)
{
    u32 sum = VarGet(gSpecialVar_0x8004) + VarGet(gSpecialVar_0x8005);

    VarSet(gSpecialVar_0x8004, sum > 0xFFFF ? 0xFFFF : sum);
    return sum > 0xFFFF;
}
""",
    "UpcChooseItem": """
// CFRU: pick an item from bag pocket VAR_0x8000 (FireRed order: items, key items, balls, TMs, Berry Pouch, TM Case);
// the choice goes to VAR_ITEM_ID (0 if cancelled).
void UpcChooseItem(void)
{
    // 0 to 3 open FireRed's bag at that pocket; 4 is FireRed's Berry Pouch and 5 its TM Case
    static const u8 sPockets[] = {POCKET_ITEMS, POCKET_KEY_ITEMS, POCKET_POKE_BALLS, POCKET_TM_HM, POCKET_BERRIES, POCKET_TM_HM};

    if (gSpecialVar_0x8000 < ARRAY_COUNT(sPockets))
    {
        GoToBagMenu(ITEMMENULOCATION_BERRY_TREE, sPockets[gSpecialVar_0x8000], CB2_ReturnToFieldContinueScript);
    }
    else
    {
        gSpecialVar_ItemId = ITEM_NONE;
        ScriptContext_Enable();
    }
}
""",
    "UpcPlayerTransition": """
// FireRed's DoPlayerAvatarTransition, for scripts that wrote the kind of movement into gPlayerAvatar themselves
void UpcPlayerTransition(void)
{
    SetPlayerAvatarTransitionFlags(0);
}
""",
    "UpcPlayerOnFoot": """
// FireRed's PlayerAvatarTransition_Normal: the player's sprite is looked up again
void UpcPlayerOnFoot(void)
{
    ObjectEventSetGraphicsId(&gObjectEvents[gPlayerAvatar.objectEventId], GetPlayerAvatarGraphicsIdByStateId(PLAYER_AVATAR_STATE_NORMAL));
}
""",
    "UpcSetSavedPos": """
// The saved player position becomes (VAR_0x8002, VAR_0x8003); camera scenes redraw the map from it.
void UpcSetSavedPos(void)
{
    gSaveBlock1Ptr->pos.x = gSpecialVar_0x8002;
    gSaveBlock1Ptr->pos.y = gSpecialVar_0x8003;
}
""",
    "UpcBufferBoxName": """
// The current PC box's name in STR_VAR_1.
void UpcBufferBoxName(void)
{
    StringCopy(gStringVar1, GetBoxNamePtr(StorageGetCurrentBox()));
}
""",
    "UpcGetGameStat": """
// VAR_RESULT = game stat VAR_0x8004 (0xFFFF if it does not fit).
void UpcGetGameStat(void)
{
    u32 v = GetGameStat(gSpecialVar_0x8004);

    gSpecialVar_Result = v > 0xFFFE ? 0xFFFF : v;
}
""",
    "UpcEnemyBestStat": """
// Variable 0x50CC = 0x10 | which of Attack, Defense, Speed, Sp. Atk, Sp. Def (1 to 5) is highest on the first enemy.
void UpcEnemyBestStat(void)
{
    static const u8 sStats[] = {MON_DATA_ATK, MON_DATA_DEF, MON_DATA_SPEED, MON_DATA_SPATK, MON_DATA_SPDEF};
    u32 i, best = 0, which = 1;

    for (i = 0; i < ARRAY_COUNT(sStats); i++)
    {
        u32 v = GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], sStats[i]);
        if (v > best)
        {
            best = v;
            which = i + 1;
        }
    }
    VarSet(0x50CC, 0x10 | which);
}
""",
    "UpcFacilitySetStyle": """
// Unbound Battle Tower: the style picked in the lobby menu (0 singles, 1 doubles, ...) in variable 0x50C3.
void UpcFacilitySetStyle(void)
{
    VarSet(0x50C3, gSpecialVar_Result);
}
""",
    "UpcFacilityPickTrainer": """
// Unbound Battle Tower, on the expansion's Battle Frontier: style in variable 0x50C3 (0 singles, 1 doubles),
// level in 0x50C2 (100 opens the level). Trainers and teams come from the expansion's Battle Tower data.
static u16 sUpcFacilityTrainer;

static void UpcFacilitySetup(void)
{
    VarSet(VAR_FRONTIER_FACILITY, FRONTIER_FACILITY_TOWER);
    switch (VarGet(0x50C3))   // the engine's styles: 0 single, 1 double, 2 multi, 3 link multi, and from 4 the same with teams drawn at random
    {
    case 1:
    case 5:
        VarSet(VAR_FRONTIER_BATTLE_MODE, FRONTIER_MODE_DOUBLES);
        break;
    case 2:
    case 3:
    case 6:
        VarSet(VAR_FRONTIER_BATTLE_MODE, FRONTIER_MODE_MULTIS);
        break;
    default:
        VarSet(VAR_FRONTIER_BATTLE_MODE, FRONTIER_MODE_SINGLES);
        break;
    }
    gSaveBlock2Ptr->frontier.lvlMode = VarGet(0x50C2) >= 100 ? FRONTIER_LVL_OPEN : FRONTIER_LVL_50;
    SetFacilityPtrsGetLevel();
}

// Pick the next opponent; its overworld look goes to VAR_OBJ_GFX_ID_0 (and is returned).
// With the hack's own trainers: VAR_0x8000 which opponent, VAR_0x8001 what kind, VAR_0x8002 which boss; its look by the hack's number.
u16 UpcFacilityPickTrainer(void)
{
    UpcFacilitySetup();
#ifdef UPC_OWN_FRONTIER
    return UpcFrontierPick(gSpecialVar_0x8000, gSpecialVar_0x8001, gSpecialVar_0x8002);
#endif
    sUpcFacilityTrainer = Random() % FRONTIER_TRAINERS_COUNT;
    SetBattleFacilityTrainerGfxId(sUpcFacilityTrainer, 0);
    return VarGet(VAR_OBJ_GFX_ID_0);
}

// The opponent's greeting, in gStringVar4.
void UpcFacilityIntroText(void)
{
    UpcFacilitySetup();
#ifdef UPC_OWN_FRONTIER
    UpcFrontierWords(gSpecialVar_0x8000, gSpecialVar_0x8001);
    return;
#endif
    CopyFrontierTrainerText(FRONTIER_BEFORE_TEXT, sUpcFacilityTrainer);
}

// The current win streak for this style and level.
u16 UpcFacilityStreak(void)
{
    UpcFacilitySetup();
    return gSaveBlock2Ptr->frontier.towerWinStreaks[VarGet(VAR_FRONTIER_BATTLE_MODE)][gSaveBlock2Ptr->frontier.lvlMode];
}

// Unbound levels the player's team to the challenge level (50, or 100 for open level) for each battle, up or down;
// the real levels come back after it.
static EWRAM_DATA struct Pokemon sUpcPartyBackup[PARTY_SIZE] = {0};
static EWRAM_DATA bool8 sUpcPartyScaled = FALSE;
static EWRAM_DATA bool8 sUpcPartyDrawn = FALSE;

static void UpcFacilityScaleParty(void)
{
#ifdef UPC_OWN_FRONTIER
    u32 i, level = UpcFrontierLevel();

    UpcFrontierRules(TRUE);
#else
    u32 i, level = VarGet(0x50C2) >= 100 ? MAX_LEVEL : FRONTIER_MAX_LEVEL_50;
#endif

    memcpy(sUpcPartyBackup, gPlayerParty, sizeof(sUpcPartyBackup));
    sUpcPartyScaled = TRUE;
#ifdef UPC_OWN_FRONTIER
    sUpcPartyDrawn = VarGet(0x50C3) >= 4 && VarGet(0x50C1) >= PARTY_SIZE;     // nobody chose from a drawn team: it is drawn now
    if (sUpcPartyDrawn)
    {
        UpcFrontierTeam(gPlayerParty, 0, PARTY_SIZE);
        return;
    }
#endif
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gPlayerParty[i];
        u32 species = GetMonData(mon, MON_DATA_SPECIES);
        u32 exp;

        if (species == SPECIES_NONE || GetMonData(mon, MON_DATA_IS_EGG))
            continue;
        exp = gExperienceTables[gSpeciesInfo[species].growthRate][level];
        SetMonData(mon, MON_DATA_EXP, &exp);
        CalculateMonStats(mon);
    }
}

static void UpcFacilityRestoreParty(void)
{
    u32 i;

    if (!sUpcPartyScaled)
        return;
    sUpcPartyScaled = FALSE;
#ifdef UPC_OWN_FRONTIER
    UpcFrontierRules(FALSE);
    if (sUpcPartyDrawn)
    {
        memcpy(gPlayerParty, sUpcPartyBackup, sizeof(sUpcPartyBackup));
        CalculatePlayerPartyCount();
        return;
    }
#endif
    for (i = 0; i < PARTY_SIZE; i++)   // keep what happened in battle that is not about the level
    {
        u16 hp = GetMonData(&gPlayerParty[i], MON_DATA_HP), maxHp = GetMonData(&gPlayerParty[i], MON_DATA_MAX_HP);
        u32 status = GetMonData(&gPlayerParty[i], MON_DATA_STATUS);

#ifndef UPC_OWN_FRONTIER              // (there one Pokemon can have changed sides for the battle)
        if (GetMonData(&sUpcPartyBackup[i], MON_DATA_SPECIES) != GetMonData(&gPlayerParty[i], MON_DATA_SPECIES))
            continue;
#endif
        gPlayerParty[i] = sUpcPartyBackup[i];
        hp = maxHp ? (u32)hp * GetMonData(&gPlayerParty[i], MON_DATA_MAX_HP) / maxHp : 0;
        SetMonData(&gPlayerParty[i], MON_DATA_HP, &hp);
        SetMonData(&gPlayerParty[i], MON_DATA_STATUS, &status);
    }
}

// Multi battles: a second opponent and a partner (with two Pokemon from its own set), all generated trainers.
static u16 UpcFacilityOtherTrainer(u16 a, u16 b)
{
    u16 id;

    do
        id = Random() % FRONTIER_TRAINERS_COUNT;
    while (id == a || id == b);
    return id;
}

// The Battle Salon: each trainer there offers a partner (one generated trainer and two of its Pokemon, the same for a
// given trainer until one is taken); the one taken is used for the multi battles.
static EWRAM_DATA u16 sUpcSalonPartner[8][3] = {0};
static EWRAM_DATA bool8 sUpcSalonPartnerTaken = FALSE;

static void UpcFacilityRandomPartner(u16 *out)
{
    u16 partner = UpcFacilityOtherTrainer(sUpcFacilityTrainer, sUpcFacilityTrainer);
    const u16 *set = gFacilityTrainers[partner].monSet;
    u32 count = 0, first;

    while (set[count] != 0xFFFF)
        count++;
    first = count ? Random() % count : 0;
    out[0] = partner;
    out[1] = count ? set[first] : 0;
    out[2] = count > 1 ? set[(first + 1 + Random() % (count - 1)) % count] : out[1];
}

// VAR_0x8004 = which Salon trainer. STR_VAR_1 = name, STR_VAR_2 and STR_VAR_3 = its two Pokemon.
void UpcFacilityOfferPartner(void)
{
    u16 *p = sUpcSalonPartner[gSpecialVar_0x8004 & 7];

    UpcFacilitySetup();
#ifdef UPC_OWN_FRONTIER
    sUpcSalonPartnerTaken = FALSE;
    StringCopy(gStringVar1, UpcFrontierName(UpcFrontierPartnerKey(gSpecialVar_0x8004 & 7)));
    StringCopy(gStringVar2, GetSpeciesName(UpcFrontierPartnerSpecies(gSpecialVar_0x8004 & 7, 0)));
    StringCopy(gStringVar3, GetSpeciesName(UpcFrontierPartnerSpecies(gSpecialVar_0x8004 & 7, 1)));
    return;
#endif
    sUpcSalonPartnerTaken = FALSE;
    if (p[0] == 0 && p[1] == 0)
        UpcFacilityRandomPartner(p);
    StringCopy_PlayerName(gStringVar1, gFacilityTrainers[p[0]].trainerName);
    StringCopy(gStringVar2, GetSpeciesName(gFacilityTrainerMons[p[1]].species));
    StringCopy(gStringVar3, GetSpeciesName(gFacilityTrainerMons[p[2]].species));
}

void UpcFacilityTakePartner(void)
{
    u16 *p = sUpcSalonPartner[gSpecialVar_0x8004 & 7];

#ifdef UPC_OWN_FRONTIER
    UpcFrontierPartner(gSpecialVar_0x8004 & 7);
    sUpcSalonPartnerTaken = TRUE;
    return;
#endif
    gSaveBlock2Ptr->frontier.trainerIds[17] = p[0];
    gSaveBlock2Ptr->frontier.trainerIds[18] = p[1];
    gSaveBlock2Ptr->frontier.trainerIds[19] = p[2];
    memset(sUpcSalonPartner, 0, sizeof(sUpcSalonPartner));
    sUpcSalonPartnerTaken = TRUE;
}

static void UpcFacilitySetupMulti(void)
{
    u16 partner[3];

    if (!sUpcSalonPartnerTaken)   // Random Multi Battle, or no one picked in the Salon
    {
        UpcFacilityRandomPartner(partner);
        gSaveBlock2Ptr->frontier.trainerIds[17] = partner[0];
        gSaveBlock2Ptr->frontier.trainerIds[18] = partner[1];
        gSaveBlock2Ptr->frontier.trainerIds[19] = partner[2];
    }
    do
        TRAINER_BATTLE_PARAM.opponentB = UpcFacilityOtherTrainer(sUpcFacilityTrainer, sUpcFacilityTrainer);
    while (TRAINER_BATTLE_PARAM.opponentB == gSaveBlock2Ptr->frontier.trainerIds[17]);
}

#ifdef UPC_OWN_FRONTIER
// The opponent's team made beforehand (special 0xE7), so that it can be talked about. VAR_0x8000: 0x399 an ordinary trainer, 0x398 a special
// one, 0x397 a boss. It waits in the
// opponent's party, and in the absent partner's while the engine fills that with a team of Emerald's.
static EWRAM_DATA bool8 sUpcTeamReady = FALSE;

void UpcFacilityMakeTeam(void)
{
    UpcFacilitySetup();
    if (gSpecialVar_0x8000 >= 0x397 && gSpecialVar_0x8000 <= 0x399)
        UpcFrontierWords(0, 0x399 - gSpecialVar_0x8000);         // (also notes what kind it is)
    UpcFrontierRules(TRUE);
    UpcFrontierTeam(gParties[B_TRAINER_OPPONENT_A], UpcFrontierKey(0), UpcFrontierSize());
    gPartiesCount[B_TRAINER_OPPONENT_A] = CalculatePartyCount(B_TRAINER_OPPONENT_A);
    sUpcTeamReady = TRUE;
}

// Ring Challenge (special 0xE9): the opponent sends one of the three
void UpcFacilityRingChoose(void)
{
    UpcRingChoose(gParties[B_TRAINER_OPPONENT_A]);
    gPartiesCount[B_TRAINER_OPPONENT_A] = CalculatePartyCount(B_TRAINER_OPPONENT_A);
    gUpcRing = TRUE;
}

// special 0x6D: partner VAR_0x8000 (0xFF for anyone) comes along; its look by the hack's number, its name in STR_VAR_2
u16 UpcFacilityPartner(void)
{
    UpcFacilitySetup();
    sUpcSalonPartnerTaken = TRUE;
    return UpcFrontierPartner(gSpecialVar_0x8000);
}

// special 0x72: one more effect for the Battle Circus; VAR_RESULT is TRUE when there are enough
void UpcFacilityCircus(void)
{
    gSpecialVar_Result = UpcCircusAdd(UpcFacilityStreak());
}
#else
void UpcFacilityMakeTeam(void) {}
void UpcFacilityRingChoose(void) {}
u16 UpcFacilityPartner(void) { return 0; }
void UpcFacilityCircus(void) { gSpecialVar_Result = TRUE; }
#endif

// Battle the picked trainer with the expansion's Battle Tower battle (scripts wait for it).
void UpcFacilityBattle(void)
{
    static const u8 sFacility[] = {FACILITY_BATTLE_TOWER};
    struct ScriptContext ctx = {0};
#ifdef UPC_OWN_FRONTIER
    bool32 multi, preset = sUpcTeamReady;

    if (preset)
        memcpy(gParties[B_TRAINER_PARTNER], gParties[B_TRAINER_OPPONENT_A], sizeof(struct Pokemon) * PARTY_SIZE);
#endif

    UpcFacilitySetup();
    UpcFacilityScaleParty();
    if (VarGet(VAR_FRONTIER_BATTLE_MODE) == FRONTIER_MODE_MULTIS)
        UpcFacilitySetupMulti();
    TRAINER_BATTLE_PARAM.opponentA = sUpcFacilityTrainer;
#ifdef UPC_OWN_FRONTIER
    multi = VarGet(VAR_FRONTIER_BATTLE_MODE) == FRONTIER_MODE_MULTIS;
    TRAINER_BATTLE_PARAM.opponentA = UpcFrontierKey(0);
    if (multi)
    {
        TRAINER_BATTLE_PARAM.opponentB = UpcFrontierKey(1);
        if (!sUpcSalonPartnerTaken && VarGet(0x50C3) >= 4)
            UpcFrontierPartner(0xFF);
        gSaveBlock2Ptr->frontier.trainerIds[17] = UpcFrontierPartnerKey(VarGet(UPC_VAR_MATE));
    }
#endif
    ctx.scriptPtr = sFacility;
    DoFacilityTrainerBattle(&ctx);
#ifdef UPC_OWN_FRONTIER
    // the engine has filled in Emerald's teams: here are the hack's
    if (preset)
        memcpy(gParties[B_TRAINER_OPPONENT_A], gParties[B_TRAINER_PARTNER], sizeof(struct Pokemon) * PARTY_SIZE);
    else
        UpcFrontierTeam(gParties[B_TRAINER_OPPONENT_A], TRAINER_BATTLE_PARAM.opponentA, UpcFrontierSize());
    sUpcTeamReady = FALSE;
    if (multi)
    {
        UpcFrontierTeam(gParties[B_TRAINER_OPPONENT_B], TRAINER_BATTLE_PARAM.opponentB, MULTI_PARTY_SIZE);
        UpcFrontierTeam(gParties[B_TRAINER_PARTNER], gPartnerTrainerId, MULTI_PARTY_SIZE);
    }
    for (u32 trainer = 0; trainer < MAX_BATTLE_TRAINERS; trainer++)
        gPartiesCount[trainer] = CalculatePartyCount(trainer);
    UpcCircusBefore();
#endif
    if (VarGet(0x50C4) == 0x12)   // Metronome Battle Rooms: every Pokemon knows only Metronome (restored after)
    {
        u32 i, k, side;
        u16 move = MOVE_METRONOME;
        u8 pp = GetMovePP(MOVE_METRONOME) * 2;

        for (side = 0; side < 2; side++)
        {
            for (i = 0; i < PARTY_SIZE; i++)
            {
                struct Pokemon *mon = side ? &gParties[B_TRAINER_OPPONENT_A][i] : &gPlayerParty[i];

                if (GetMonData(mon, MON_DATA_SPECIES) == SPECIES_NONE)
                    continue;
                for (k = 0; k < MAX_MON_MOVES; k++)
                {
                    SetMonData(mon, MON_DATA_MOVE1 + k, &move);
                    SetMonData(mon, MON_DATA_PP1 + k, &pp);
                }
            }
        }
    }
}

// After UpcFacilityBattle: TRUE if the player lost (the streak ends), FALSE if they won (the streak goes up).
u16 UpcFacilityLost(void)
{
    u16 *streak;

    UpcFacilitySetup();
    UpcFacilityRestoreParty();
    streak = &gSaveBlock2Ptr->frontier.towerWinStreaks[VarGet(VAR_FRONTIER_BATTLE_MODE)][gSaveBlock2Ptr->frontier.lvlMode];
    if (gBattleOutcome == B_OUTCOME_WON)
    {
        if (*streak < MAX_STREAK)
            (*streak)++;
        return FALSE;
    }
    *streak = 0;
    sUpcSalonPartnerTaken = FALSE;
    return TRUE;
}

void ChoosePartyForBattleFrontier(void);

// BP for a won round in VAR_0x8005: Unbound gives 2, and 4 once its round counter passes 5 (here: past the 5th
// round of seven battles in the current streak).
void UpcFacilityBpAmount(void)
{
    UpcFacilitySetup();
    gSpecialVar_0x8005 = gSaveBlock2Ptr->frontier.towerWinStreaks[VarGet(VAR_FRONTIER_BATTLE_MODE)][gSaveBlock2Ptr->frontier.lvlMode] / 7 <= 5 ? 2 : 4;
}

// Choose the Pokemon to enter with (3 for singles, 4 for doubles); VAR_RESULT is 0 if cancelled.
void UpcFacilityChooseParty(void)
{
    UpcFacilitySetup();
    gSpecialVar_0x8004 = FRONTIER_LVL_OPEN;   // Unbound levels every Pokemon to the challenge level: none is too high
    switch (VarGet(VAR_FRONTIER_BATTLE_MODE))
    {
    case FRONTIER_MODE_DOUBLES:
        gSpecialVar_0x8005 = FRONTIER_DOUBLES_PARTY_SIZE;
        break;
    case FRONTIER_MODE_MULTIS:
        gSpecialVar_0x8005 = FRONTIER_MULTI_PARTY_SIZE;
        break;
    default:
        gSpecialVar_0x8005 = FRONTIER_PARTY_SIZE;
        break;
    }
#ifdef UPC_OWN_FRONTIER
    gSpecialVar_0x8005 = UpcFrontierSize();
#endif
    ChoosePartyForBattleFrontier();
}

// A raid takes any three, legendary or not
void UpcRaidChooseParty(void)
{
    VarSet(VAR_FRONTIER_FACILITY, FACILITY_MULTI_OR_EREADER);
    gSpecialVar_0x8004 = FRONTIER_LVL_OPEN;
    gSpecialVar_0x8005 = MULTI_PARTY_SIZE;
    ChoosePartyForBattleFrontier();
}

// VAR_0x8000: 0 one more win (UpcFacilityLost has counted it), 1 the streak is over
void UpcFacilityStreakStep(void)
{
    UpcFacilitySetup();
    if (gSpecialVar_0x8000 == 1)
        gSaveBlock2Ptr->frontier.towerWinStreaks[VarGet(VAR_FRONTIER_BATTLE_MODE)][gSaveBlock2Ptr->frontier.lvlMode] = 0;
}

// Battle Points for the win just now, by the length of the streak
u16 UpcFacilityPoints(void)
{
    u32 streak = UpcFacilityStreak(), tier = VarGet(0x50C4);

    if (tier == 0x12)
        return 10; // Metronome battles are long
    if (streak == 20)
        return 20;
    if (streak == 50)
        return 50;
    if (streak <= 10)
        return tier == 0 ? 2 : 3;
    return streak < 20 ? 3 : streak <= 30 ? 4 : streak <= 40 ? 5 : streak < 50 ? 6 : 7;
}

// STR_VAR_1 to STR_VAR_3: the best streaks in singles, doubles and multi battles
void UpcFacilityRecords(void)
{
    static const u8 sModes[] = {FRONTIER_MODE_SINGLES, FRONTIER_MODE_DOUBLES, FRONTIER_MODE_MULTIS};
    u8 *out[] = {gStringVar1, gStringVar2, gStringVar3};
    u32 i, k, best;

    for (i = 0; i < ARRAY_COUNT(sModes); i++)
    {
        best = 0;
        for (k = 0; k < FRONTIER_LVL_MODE_COUNT; k++)
        {
            best = max(best, gSaveBlock2Ptr->frontier.towerRecordWinStreaks[sModes[i]][k]);
            best = max(best, gSaveBlock2Ptr->frontier.towerWinStreaks[sModes[i]][k]);
        }
        ConvertIntToDecimalStringN(out[i], best, STR_CONV_MODE_LEFT_ALIGN, 5);
    }
}

static void UpcFacilityMon(struct Pokemon *mon, u32 id)
{
#ifdef UPC_OWN_FRONTIER
    UpcFrontierRandomMon(mon);
    return;
#endif
    CreateFacilityMon(&gFacilityTrainerMons[id], VarGet(0x50C2) >= 100 ? MAX_LEVEL : FRONTIER_MAX_LEVEL_50, MAX_PER_STAT_IVS, READ_OTID_FROM_SAVE, 0, mon);
}

// A drafted team. VAR_0x8001: 0 six new Pokemon, 1 the lead stays, 2 the beaten team joins from the fourth place on
void UpcFacilityRandomTeam(void)
{
    u32 i, k, first = gSpecialVar_0x8001 == 1 ? 1 : 0;

    UpcFacilitySetup();
    if (gSpecialVar_0x8001 == 2)
    {
        for (i = 0; i < PARTY_SIZE / 2; i++)
            gPlayerParty[i + PARTY_SIZE / 2] = gParties[B_TRAINER_OPPONENT_A][i];
        CompactPartySlots();
        CalculatePlayerPartyCount();
        return;
    }
    for (i = first; i < PARTY_SIZE; i++)
    {
        do
        {
            UpcFacilityMon(&gPlayerParty[i], Random() % NUM_FRONTIER_MONS);
            for (k = 0; k < i && GetMonData(&gPlayerParty[k], MON_DATA_SPECIES) != GetMonData(&gPlayerParty[i], MON_DATA_SPECIES)
                 && GetMonData(&gPlayerParty[k], MON_DATA_HELD_ITEM) != GetMonData(&gPlayerParty[i], MON_DATA_HELD_ITEM); k++)
                ;
        } while (k < i);
    }
    CalculatePlayerPartyCount();
}

static void UpcFacilityGive(struct Pokemon *mon)
{
    gSpecialVar_Result = GiveScriptedMonToPlayer(mon, PARTY_SIZE);
}

// Species VAR_0x8000 as the Frontier's trainers use it, or a plain one with perfect values
void UpcFacilityGiveSpecies(void)
{
    struct Pokemon mon;
    u32 i, k, start = Random() % NUM_FRONTIER_MONS;

    UpcFacilitySetup();
#ifdef UPC_OWN_FRONTIER
    if (UpcFrontierSpecies(&mon, gSpecialVar_0x8000))
    {
        UpcFacilityGive(&mon);
        return;
    }
#endif
    for (k = 0; k < NUM_FRONTIER_MONS; k++)
    {
        i = (start + k) % NUM_FRONTIER_MONS;
        if (gFacilityTrainerMons[i].species == gSpecialVar_0x8000)
            break;
    }
    if (k < NUM_FRONTIER_MONS)
    {
        UpcFacilityMon(&mon, i);
    }
    else
    {
        CreateMonWithIVs(&mon, gSpecialVar_0x8000, FRONTIER_MAX_LEVEL_50, Random32(), OTID_STRUCT_PLAYER_ID, MAX_PER_STAT_IVS);
        GiveMonInitialMoveset(&mon);
    }
    UpcFacilityGive(&mon);
}

void UpcFacilityGiveRandom(void)
{
    struct Pokemon mon;

    UpcFacilitySetup();
    UpcFacilityMon(&mon, Random() % NUM_FRONTIER_MONS);
    UpcFacilityGive(&mon);
}

void UpcFacilityNoRecord(void)
{
    gSpecialVar_Result = FALSE;
}

// The Battle Mine picks singles or doubles anew for every battle
u16 UpcFacilityMineRules(void)
{
    VarSet(0x50C3, Random() % 2);
    return VarGet(0x50C4);
}

// Keep only the chosen Pokemon (once per choice).
void UpcFacilityReduceParty(void)
{
    if (gSelectedOrderFromParty[0] != 0)
    {
        ReducePlayerPartyToSelectedMons();
        memset(gSelectedOrderFromParty, 0, sizeof(gSelectedOrderFromParty));
    }
}
""",
    # the facility helpers above share one block of code (under UpcFacilityPickTrainer); these keys only register them
    "UpcFacilityIntroText": "",
    "UpcFacilityStreak": "",
    "UpcFacilityBattle": "",
    "UpcFacilityLost": "",
    "UpcFacilityChooseParty": "",
    "UpcRaidChooseParty": "",
    "UpcFacilityBpAmount": "",
    "UpcFacilityOfferPartner": "",
    "UpcFacilityTakePartner": "",
    "UpcFacilityReduceParty": "",
    **{f"UpcFacility{n}": "" for n in ("StreakStep", "Points", "Records", "RandomTeam", "GiveSpecies", "GiveRandom", "NoRecord", "MineRules", "MakeTeam", "RingChoose", "Partner", "Circus")},
    "UpcFacilityGiveSpread": """
// A Pokemon the hack describes in full (`loadword 0` points at it): CFRU's struct BattleTowerSpread, in the hack's numbers. Level VAR_0x8000.
void UpcFacilityGiveSpread(struct ScriptContext *ctx)
{
    static const u8 sIvs[] = {MON_DATA_HP_IV, MON_DATA_ATK_IV, MON_DATA_DEF_IV, MON_DATA_SPEED_IV, MON_DATA_SPATK_IV, MON_DATA_SPDEF_IV};
    static const u8 sEvs[] = {MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV};
    const u8 *from = (const u8 *)ctx->data[0];
    struct Pokemon mon;
    u32 i, ivs, nature;
    u16 item;

    gSpecialVar_Result = MON_CANT_GIVE;
    if (from == NULL)
        return;
    nature = from[2] % NUM_NATURES;
    ivs = T1_READ_32(from + 4);
    CreateMon(&mon, UpcSpecies(T1_READ_16(from)), gSpecialVar_0x8000, GetMonPersonality(UpcSpecies(T1_READ_16(from)), MON_GENDER_RANDOM, nature, RANDOM_UNOWN_LETTER), OTID_STRUCT_PLAYER_ID);
    for (i = 0; i < NUM_STATS; i++)
    {
        u8 iv = ivs >> (5 * i) & 31, ev = from[8 + i];

        SetMonData(&mon, sIvs[i], &iv);
        SetMonData(&mon, sEvs[i], &ev);
    }
    item = UpcItem(T1_READ_16(from + 14));
    SetMonData(&mon, MON_DATA_HELD_ITEM, &item);
    for (i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(&mon, UpcMove(T1_READ_16(from + 16 + 2 * i)), i);
    if (from[25] & 1)
    {
        u32 shiny = TRUE;
        SetMonData(&mon, MON_DATA_IS_SHINY, &shiny);
    }
    CalculateMonStats(&mon);
    gSpecialVar_Result = GiveScriptedMonToPlayer(&mon, PARTY_SIZE);
}
""",
    "UpcListMenuPush": """
// CFRU's list menu with the list VAR_0x8000 names as the script runs: its lines, for dynmultistack
/*LISTS*/
void UpcListMenuPush(void)
{
    u32 i, n = gSpecialVar_0x8000;

    if (n >= ARRAY_COUNT(sUpcLists))
        return;
    for (i = 0; i < sUpcLists[n].count; i++)
    {
        struct ListMenuItem item;
        u8 *name = Alloc(100);

        StringExpandPlaceholders(name, sUpcLists[n].names[i]);
        item.name = name;
        item.id = i;
        MultichoiceDynamic_PushElement(item);
    }
}
""",
    "UpcListMenuResult": """
// After a CFRU list menu: B gives 0xFFFF, as the hack's ListMenu did.
void UpcListMenuResult(void)
{
    if (gSpecialVar_Result == MULTI_B_PRESSED)
        gSpecialVar_Result = 0xFFFF;
}
""",
    "UpcAshCommon": """
// ---- Ash Gray's Pokemon editing specials. The hack loads a party Pokemon into a scratch buffer with special 6
// (VAR_0x8004 = slot), edits it with other specials and writes it back with a second special 6. The same here, on a copy.
static struct Pokemon sUpcAshMon;
static bool8 sUpcAshActive;
static u8 sUpcAshSlot;
static u32 sUpcAshTimerStart;
// FireRed's species and item numbers (what the scripts hold) to the expansion's
static const u16 sUpcFrSpecies[] = {/*SPECIES*/};
static const u16 sUpcFrItem[] = {/*ITEMS*/};

static u16 UpcToFr(const u16 *tbl, u16 n, u16 v)
{
    u16 i;

    for (i = 1; i < n; i++)
        if (tbl[i] == v)
            return i;
    return v;
}

static u16 UpcFromFr(const u16 *tbl, u16 n, u16 id)
{
    return (id < n && tbl[id] != 0) ? tbl[id] : id;
}

static void UpcAshAddByte(u16 field, u16 amount)
{
    u8 v = GetMonData(&sUpcAshMon, field);
    u16 n;

    if (amount <= 255) {
        n = v + amount;
        if (n > 255)
            n = 255;
    } else {
        amount -= 256;
        if (amount > 255)
            return;
        n = v > amount ? v - amount : 0;
    }
    v = n;
    SetMonData(&sUpcAshMon, field, &v);
}
""",
    "UpcAshMonSwap": """
// Special 6: with nothing loaded, load party Pokemon VAR_0x8004; otherwise write the edited one back.
u16 UpcAshMonSwap(void)
{
    u16 slot = gSpecialVar_0x8004;

    if (sUpcAshActive) {
        if (slot >= PARTY_SIZE)
            slot = sUpcAshSlot;
        gPlayerParty[slot] = sUpcAshMon;
        CalculateMonStats(&gPlayerParty[slot]);
        sUpcAshActive = FALSE;
        return 0;
    }
    if (slot >= PARTY_SIZE)
        return 1;
    sUpcAshSlot = slot;
    sUpcAshMon = gPlayerParty[slot];
    sUpcAshActive = TRUE;
    return 0;
}
""",
    "UpcAshGetEV": """
// EV 0-5 (HP, Atk, Def, Speed, Sp.Atk, Sp.Def) or contest stat 6-11 (Cool, Beauty, Cute, Smart, Tough, Sheen) VAR_0x8005
u16 UpcAshGetEV(void)
{
    static const u16 f[] = {MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV,
                            MON_DATA_COOL, MON_DATA_BEAUTY, MON_DATA_CUTE, MON_DATA_SMART, MON_DATA_TOUGH, MON_DATA_SHEEN};
    u16 i = gSpecialVar_0x8005;

    return i < ARRAY_COUNT(f) ? GetMonData(&sUpcAshMon, f[i]) : 0;
}
""",
    "UpcAshGetIV": """
u16 UpcAshGetIV(void)
{
    static const u16 f[] = {MON_DATA_HP_IV, MON_DATA_ATK_IV, MON_DATA_DEF_IV, MON_DATA_SPEED_IV, MON_DATA_SPATK_IV, MON_DATA_SPDEF_IV};
    u16 i = gSpecialVar_0x8005;

    return i < ARRAY_COUNT(f) ? GetMonData(&sUpcAshMon, f[i]) : 0;
}
""",
    "UpcAshGetFriendship": """
u16 UpcAshGetFriendship(void)
{
    return GetMonData(&sUpcAshMon, MON_DATA_FRIENDSHIP);
}
""",
    "UpcAshGetItem": """
u16 UpcAshGetItem(void)
{
    return UpcToFr(sUpcFrItem, ARRAY_COUNT(sUpcFrItem), GetMonData(&sUpcAshMon, MON_DATA_HELD_ITEM));
}
""",
    "UpcAshGetSpecies": """
u16 UpcAshGetSpecies(void)
{
    return UpcToFr(sUpcFrSpecies, ARRAY_COUNT(sUpcFrSpecies), GetMonData(&sUpcAshMon, MON_DATA_SPECIES));
}
""",
    "UpcAshAddEV": """
// EV or contest stat VAR_0x8005 (as UpcAshGetEV) += VAR_0x8006; 256 and up takes that much off instead.
void UpcAshAddEV(void)
{
    static const u16 f[] = {MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV,
                            MON_DATA_COOL, MON_DATA_BEAUTY, MON_DATA_CUTE, MON_DATA_SMART, MON_DATA_TOUGH, MON_DATA_SHEEN};
    u16 i = gSpecialVar_0x8005;

    if (i < ARRAY_COUNT(f))
        UpcAshAddByte(f[i], gSpecialVar_0x8006);
}
""",
    "UpcAshAddFriendship": """
void UpcAshAddFriendship(void)
{
    UpcAshAddByte(MON_DATA_FRIENDSHIP, gSpecialVar_0x8005);
}
""",
    "UpcAshSetBall": """
void UpcAshSetBall(void)
{
    u8 ball = gSpecialVar_0x8005;

    if (ball != 0 && ball <= 12)
        SetMonData(&sUpcAshMon, MON_DATA_POKEBALL, &ball);
}
""",
    "UpcAshSetItem": """
// Held item VAR_0x8005 (a FireRed item number); 0 takes it away.
void UpcAshSetItem(void)
{
    u16 id = gSpecialVar_0x8005;
    u16 item = UpcFromFr(sUpcFrItem, ARRAY_COUNT(sUpcFrItem), id);

    if (id == 0 || GetMonData(&sUpcAshMon, MON_DATA_HELD_ITEM) == 0) {
        if (id == 0)
            item = 0;
        SetMonData(&sUpcAshMon, MON_DATA_HELD_ITEM, &item);
    }
}
""",
    "UpcAshSetSpecies": """
void UpcAshSetSpecies(void)
{
    u16 id = gSpecialVar_0x8005;
    u16 species = UpcFromFr(sUpcFrSpecies, ARRAY_COUNT(sUpcFrSpecies), id);

    if (id < 412)
        SetMonData(&sUpcAshMon, MON_DATA_SPECIES, &species);
}
""",
    "UpcAshSetMove": """
// Move VAR_0x8006 goes in the first free slot (VAR_0x8005 if all four are full); move 0 removes the move in that slot.
void UpcAshSetMove(void)
{
    u16 slot = gSpecialVar_0x8005, move = gSpecialVar_0x8006;
    u16 i, m;
    u8 pp;

    if (slot > 3 || move > 354)
        return;
    if (move == 0) {
        for (i = slot; i < 3; i++) {
            m = GetMonData(&sUpcAshMon, MON_DATA_MOVE1 + i + 1);
            pp = GetMonData(&sUpcAshMon, MON_DATA_PP1 + i + 1);
            SetMonData(&sUpcAshMon, MON_DATA_MOVE1 + i, &m);
            SetMonData(&sUpcAshMon, MON_DATA_PP1 + i, &pp);
        }
        m = 0;
        pp = 0;
        SetMonData(&sUpcAshMon, MON_DATA_MOVE1 + 3, &m);
        SetMonData(&sUpcAshMon, MON_DATA_PP1 + 3, &pp);
        return;
    }
    for (i = 0; i < MAX_MON_MOVES; i++) {
        if (GetMonData(&sUpcAshMon, MON_DATA_MOVE1 + i) == MOVE_NONE) {
            slot = i;
            break;
        }
    }
    SetMonMoveSlot(&sUpcAshMon, move, slot);
}
""",
    "UpcAshGetHP": """
u16 UpcAshGetHP(void)
{
    return gSpecialVar_0x8004 < PARTY_SIZE ? GetMonData(&gPlayerParty[gSpecialVar_0x8004], MON_DATA_HP) : 0;
}
""",
    "UpcAshAddHP": """
// Party Pokemon VAR_0x8004 (15 = the whole party) gets VAR_0x8005 HP added (VAR_0x8006 = 1) or taken off, within 0 and its maximum.
void UpcAshAddHP(void)
{
    u16 slot = gSpecialVar_0x8004, amount = gSpecialVar_0x8005, add = gSpecialVar_0x8006 == 1;
    u16 first = slot == 15 ? 0 : slot, last = slot == 15 ? PARTY_SIZE - 1 : slot;
    u16 i, hp, max;

    if (slot != 15 && slot >= PARTY_SIZE)
        return;
    for (i = first; i <= last; i++) {
        if (GetMonData(&gPlayerParty[i], MON_DATA_SPECIES) == SPECIES_NONE)
            continue;
        hp = GetMonData(&gPlayerParty[i], MON_DATA_HP);
        max = GetMonData(&gPlayerParty[i], MON_DATA_MAX_HP);
        hp = add ? (hp + amount > max ? max : hp + amount) : (hp > amount ? hp - amount : 0);
        SetMonData(&gPlayerParty[i], MON_DATA_HP, &hp);
    }
}
""",
    "UpcAshGetStatus": """
// Ash Gray: the status condition byte of party Pokemon VAR_0x8004.
u16 UpcAshGetStatus(void)
{
    return gSpecialVar_0x8004 < PARTY_SIZE ? (GetMonData(&gPlayerParty[gSpecialVar_0x8004], MON_DATA_STATUS) & 0xFF) : 0;
}
""",
    "UpcAshSetStatus": """
// Ash Gray: party Pokemon VAR_0x8004 (15 = the whole party) gets the status condition VAR_0x8005 (0 cures it).
void UpcAshSetStatus(void)
{
    u16 slot = gSpecialVar_0x8004;
    u32 status = gSpecialVar_0x8005 & 0xFF;
    u16 first = slot == 15 ? 0 : slot, last = slot == 15 ? PARTY_SIZE - 1 : slot;
    u16 i;

    if (slot != 15 && slot >= PARTY_SIZE)
        return;
    for (i = first; i <= last; i++) {
        if (GetMonData(&gPlayerParty[i], MON_DATA_SPECIES) != SPECIES_NONE)
            SetMonData(&gPlayerParty[i], MON_DATA_STATUS, &status);
    }
}
""",
    "UpcAshTimerStart": """
// Ash Gray counts seconds with two chained hardware timers: special 70 starts them at 0, 79 restarts them from a stored count
// (always 0 in its scripts) and 74 reads the seconds. Here the frame counter does the same job.
void UpcAshTimerStart(void)
{
    sUpcAshTimerStart = gMain.vblankCounter1;
}
""",
    "UpcAshTimerRead": """
u16 UpcAshTimerRead(void)
{
    return (u32)(gMain.vblankCounter1 - sUpcAshTimerStart) * 100 / 5973;
}
""",
    "UpcMathSubtract": """
// Variable VAR_0x8004 -= VAR_0x8005 (each may name a variable), floored at 0. Returns TRUE if it went below 0.
u16 UpcMathSubtract(void)
{
    u16 a = VarGet(gSpecialVar_0x8004), b = VarGet(gSpecialVar_0x8005);

    VarSet(gSpecialVar_0x8004, a >= b ? a - b : 0);
    return a < b;
}
""",
    "UpcSetFollower": """
// CFRU follow-me: the object VAR_0x8000 (may name a variable) follows the player, with flags VAR_0x8001.
void UpcSetFollower(void)
{
    if (!FNPC_ENABLE_NPC_FOLLOWERS || PlayerHasFollowerNPC())
        return;
    SetFollowerNPCData(FNPC_DATA_BATTLE_PARTNER, 0);
    TurnNPCIntoFollower(VarGet(gSpecialVar_0x8000), VarGet(gSpecialVar_0x8001), FALSE, NULL);
}
""",
    "UpcDestroyFollower": """
void UpcDestroyFollower(void)
{
    if (FNPC_ENABLE_NPC_FOLLOWERS && PlayerHasFollowerNPC())
        DestroyFollowerNPC();
}
""",
    "UpcFaceFollower": """
// The player and the follower face each other.
void UpcFaceFollower(void)
{
    if (!FNPC_ENABLE_NPC_FOLLOWERS || !PlayerHasFollowerNPC())
        return;
    ObjectEventsTurnToEachOther(&gObjectEvents[gPlayerAvatar.objectEventId],
                                &gObjectEvents[GetFollowerNPCData(FNPC_DATA_OBJ_ID)]);
}
""",
    "UpcCheckFollower": """
void UpcCheckFollower(void)
{
    gSpecialVar_Result = FNPC_ENABLE_NPC_FOLLOWERS && PlayerHasFollowerNPC();
}
""",
    "UpcMathDivide": """
// VAR_0x8004 /= VAR_0x8005. Returns the remainder.
u16 UpcMathDivide(void)
{
    u16 a = gSpecialVar_0x8004, b = gSpecialVar_0x8005;

    if (b == 0)
        return 0;
    gSpecialVar_0x8004 = a / b;
    return a % b;
}
""",
    "UpcGetTimeOfDay": """
// 0 early morning (5 to 7), 1 day (8 to 16), 2 evening (17 to 19), 3 night. With VAR_0x8000 == 1, only 1 or 3.
u16 UpcGetTimeOfDay(void)
{
    u32 hour;

    RtcCalcLocalTime();
    hour = gLocalTime.hours;
    if (hour < 5 || hour > 19)
        return 3;
    if (gSpecialVar_0x8000 == 1)
        return 1;
    if (hour >= 17)
        return 2;
    return hour >= 8;
}
""",
    "UpcGetHour": """
// The hour of the day, 0 to 23.
u16 UpcGetHour(void)
{
    RtcCalcLocalTime();
    return gLocalTime.hours;
}
""",
    "UpcGetDayOfWeek": """
// The day of the week, 0 is Sunday.
u16 UpcGetDayOfWeek(void)
{
    RtcCalcLocalTime();
    return GetDayOfWeek();
}
""",
    "UpcStopSoundEffects": """
// Stop the two sound-effect players.
void UpcStopSoundEffects(void)
{
    m4aMPlayStop(&gMPlayInfo_SE1);
    m4aMPlayStop(&gMPlayInfo_SE2);
}
""",
    "UpcGetABHeld": """
// Which of A (1) and B (2) are held.
u16 UpcGetABHeld(void)
{
    return gMain.heldKeys & (A_BUTTON | B_BUTTON);
}
""",
    "UpcShowEasyChatMessage": """
// FireRed's ShowEasyChatMessage: show the saved profile (0), battle start (1), won (2) or lost (3) message.
void UpcShowEasyChatMessage(void)
{
    const u16 *words;
    u16 columns = 3, rows = 2;

    switch (gSpecialVar_0x8004)
    {
    case 0:
        words = gSaveBlock1Ptr->easyChatProfile;
        columns = 2;
        break;
    case 1:
        words = gSaveBlock1Ptr->easyChatBattleStart;
        break;
    case 2:
        words = gSaveBlock1Ptr->easyChatBattleWon;
        break;
    case 3:
        words = gSaveBlock1Ptr->easyChatBattleLost;
        break;
    default:
        return;
    }
    ConvertEasyChatWordsToString(gStringVar4, words, columns, rows);
    ShowFieldAutoScrollMessage(gStringVar4);
}
""",
}


def _fr_table(tree: Path, header: str, prefix: str, kind: str, count: int) -> str:
    """C initialiser: FireRed's number -> the expansion's constant (0 where it has none)."""
    from . import export_learnsets as el
    res = el._resolver(tree, header, prefix, kind)
    return ", ".join(res(i) or "0" for i in range(count))


RAIDS: dict = {}            # what raids.install found, for the report
FRONTIER: dict = {}         # and frontier.install


FACILITY_SCRIPT = """@ Written by upc: the records terminal of a battle facility, in place of the hack's own screen
UpcEventScript_FacilityRecords::
	special UpcFacilityRecords
	msgbox UpcText_FacilityRecords, MSGBOX_SIGN
	return

UpcText_FacilityRecords::
	.string "Best winning streaks\\p"
	.string "Single Battles: {STR_VAR_1}\\n"
	.string "Double Battles: {STR_VAR_2}\\p"
	.string "Multi Battles: {STR_VAR_3}$"
"""


def _include_script(tree: Path, name: str, text: str) -> None:
    (tree / "data/scripts" / name).write_text(text)
    ev = tree / "data/event_scripts.s"
    if name not in ev.read_text():
        ev.write_text(ev.read_text().rstrip("\n") + f'\n\t.include "data/scripts/{name}"\n')


def _define_specials(tree: Path, names: list[str]) -> None:
    sp = tree / "data/specials.inc"
    text = sp.read_text()
    for n in names:
        if not re.search(rf"\b{n}\b", text):
            text = text.rstrip("\n") + f"\n\tdef_special {n}\n"
    sp.write_text(text)


def install_helpers(tree: Path, rom=None) -> list[str]:
    """Add the small C helpers the translated scripts call (only the ones some script does)."""
    tree = Path(tree)
    text_all = "".join(f.read_text(errors="ignore")
                       for f in list((tree / "data/maps").rglob("scripts.inc")) + list((tree / "data/scripts").glob("*.inc")))
    from . import script_code as sc
    if "UpcEventScript_FacilityRecords" in text_all:
        _include_script(tree, "upc_facility.inc", FACILITY_SCRIPT)
        text_all += FACILITY_SCRIPT
    used = [n for n in HELPERS if n in text_all]
    more = [n for n in sc.HELPERS if n not in sc.NOT_SPECIALS and re.search(rf"\b{n}\b", text_all)] if rom is not None else []
    if rom is not None and "gUpcFrRam" in text_all and "UpcRefreshRam" not in more:
        more.insert(0, "UpcRefreshRam")
    if any(n.startswith("UpcFacility") and n != "UpcFacilitySetStyle" for n in used) and "UpcFacilityPickTrainer" not in used:
        used.insert(0, "UpcFacilityPickTrainer")   # holds the code the other facility helpers share
    if any(n.startswith("UpcAsh") and n != "UpcAshCommon" for n in used):
        used.insert(0, "UpcAshCommon")   # the scratch Pokemon and the number conversions the Ash Gray helpers share
    raid = []
    if rom is not None and "UpcRaid" in text_all:
        from . import raids
        rep = raids.install(tree, rom)
        if "skipped" not in rep:
            raid = sorted({*raids.SPECIALS.values(), "UpcRaidShowMon", "UpcRaidPartners", "UpcRaidTakePartner"})
            _define_specials(tree, raid)
        RAIDS.clear()
        RAIDS.update(rep)
    if not used and not more:
        return raid
    body = "".join(HELPERS[n] for n in used)
    head = HELPER_HEAD
    if "UpcFacilityGiveSpread" in used and "UpcHackNumbers" not in more:
        body = sc.fill(sc.HELPERS["UpcHackNumbers"], rom, tree) + body          # shared with the helpers further down
        done = {"UpcHackNumbers"}
    else:
        done = set()
    if "UpcFacilityPickTrainer" in used and rom is not None:
        from . import frontier
        FRONTIER.clear()
        FRONTIER.update(frontier.install(tree, rom))
        if "skipped" not in FRONTIER:
            head += '#include "upc_frontier.h"\n'
        base = sc.facility_vars(rom)
        body = re.sub(r"\b0x50C([1-4])\b", lambda m: f"{base + int(m[1]) - 1:#x}", body).replace("UPC_VAR_MATE", f"{base + 8:#x}")
    if more:
        body += sc.fill("".join(sc.HELPERS[n] for n in sc.order(more) if n not in done), rom, tree)
        head += "".join(f'#include "{h}"\n' for h in sc.INCLUDES if f'"{h}"' not in HELPER_HEAD)
        used += more
    if "UpcTrainerFromVar" in used:
        from .export import TABLES
        have = set(re.findall(r"#define (TRAINER_\w+)", (tree / "include/constants/opponents_frlg.h").read_text()))
        names = [TABLES["trainers"].get(str(i)) for i in range(max(map(int, TABLES["trainers"])) + 1)]
        body = body.replace("/*TRAINERS*/", ", ".join(c if c in have else "TRAINER_NONE" for c in names))
        if '"constants/opponents.h"' not in head:
            head += '#include "constants/opponents.h"\n'
    if "UpcHasCoins" in used and '"coins.h"' not in head:
        head += '#include "coins.h"\n'
    if "UpcNameBoxMon" in used and '"constants/party_menu.h"' not in head:
        head += '#include "constants/party_menu.h"\n'
    if any(n in used for n in ("UpcPcScreenOn", "UpcPcScreenOff", "UpcListMenu", "UpcFanName", "UpcIsFan")) and '"constants/field_specials.h"' not in head:
        head += '#include "constants/field_specials.h"\n'
    if "UpcListMenu" in used:
        from . import own_lists
        if not own_lists.install(rom, tree):
            raise ValueError("the expansion's src/field_specials.c is not as expected: no place for the game's own lists")
    if "UpcMoveTutor" in used:
        moves = set(re.findall(r"\bMOVE_\w+", (tree / "include/constants/moves.h").read_text()))
        body = body.replace("/*TUTORS*/", ", ".join(m if m in moves else "MOVE_NONE" for m in translate.tutor_moves(rom)))
        head += "".join(f'#include "{h}"\n' for h in ("constants/moves.h", "party_menu.h") if f'"{h}"' not in head)
    if "UpcListMenuPush" in used:
        body = body.replace("/*LISTS*/", _cfru_list_table())
        head += "".join(f'#include "{h}"\n' for h in ("list_menu.h", "malloc.h", "script_menu.h", "string_util.h") if f'"{h}"' not in head)
    if "UpcAshCommon" in used:
        body = body.replace("/*SPECIES*/", _fr_table(tree, "species.h", "SPECIES_", "species", 412)) \
                   .replace("/*ITEMS*/", _fr_table(tree, "items.h", "ITEM_", "items", 378))
    (tree / "src/upc_script_helpers.c").write_text(head + body)
    heap = tree / "include/malloc.h"
    if heap.exists():         # the helpers' and the relinked code's own variables: Emerald's heap size instead of the expansion's slightly larger one
        heap.write_text(re.sub(r"#define HEAP_SIZE 0x1C[05]00", "#define HEAP_SIZE " + ("0x1BF00" if FRONTIER and "skipped" not in FRONTIER else "0x1C000"), heap.read_text()))
    _define_specials(tree, [n for n in used if n != "UpcAshCommon"])
    if "UpcTrainerFromVar" in used:
        _hook_trainer_var(tree)
    if "UpcSetFollower" in used:
        _enable_npc_followers(tree)
    return used + raid


def _cfru_list_table() -> str:
    """Every list of the hack's as C. The words of some are put together as the game runs, in buffers the port has under other names."""
    from . import relink
    lists, words = {n: [f"UpcList_{n}_{i}" for i in range(len(v))] for n, v in translate.CFRU_LISTS.items()}, {}
    for n, labels in translate.CFRU_LISTS_MADE.items():
        names = []
        for i, v in enumerate(labels):
            if v >> 24 == 2:
                try:
                    names.append(relink.LINKER.ram_symbol(v)[0])
                except (AttributeError, relink.Refused):
                    break
            else:
                names.append(f"UpcList_{n}_{i}")
        else:
            lists[n] = names
    ext = sorted({x.split("+")[0] for v in lists.values() for x in v if not x.startswith("gStringVar")})
    out = [f"extern const u8 {x}[];" if x.startswith("UpcList_") else f"extern u8 {x}[];" for x in ext]
    out += [f"static const u8 *const sUpcList{n}[] = {{{', '.join(v)}}};" for n, v in sorted(lists.items())]
    out.append("static const struct { const u8 *const *names; u32 count; } sUpcLists[] = {"
               + ", ".join(f"[{n}] = {{sUpcList{n}, {len(v)}}}" for n, v in sorted(lists.items())) + "};")
    return "\n".join(out)


def _facility_objects(tree: Path) -> None:
    """In the Battle Tower rooms the opponent object has no fixed look (graphics 0): it shows the trainer
    UpcFacilityPickTrainer picked, through VAR_OBJ_GFX_ID_0."""
    import json
    if FRONTIER and "skipped" not in FRONTIER:
        return                      # the hack's own trainers: its scripts are right as they are
    pick_vars = set()
    for f in list((tree / "data/maps").rglob("scripts.inc")) + list((tree / "data/scripts").glob("upc_*.inc")):
        pick_vars |= set(re.findall(r"specialvar (\w+), UpcFacilityPickTrainer", f.read_text(errors="ignore")))
    for sc in (tree / "data/maps").rglob("scripts.inc"):
        if "special UpcFacility" not in sc.read_text(errors="ignore"):
            continue
        # the scripts set the opponent's look themselves for the Tycoon (an Unbound graphics number in the variable
        # the trainer picker fills): pick a generated trainer there instead, which also sets its look
        text = sc.read_text(errors="ignore")
        for var in pick_vars:
            text = re.sub(rf"\tsetvar {var}, (0x[0-9A-Fa-f]+|\d+)\n", "\tspecial UpcFacilityPickTrainer\n", text)
        sc.write_text(text)
        mj = sc.parent / "map.json"
        if not mj.exists():
            continue
        m = json.loads(mj.read_text())
        changed = False
        for o in m.get("object_events") or []:
            if o.get("graphics_id") == "0":
                o["graphics_id"], changed = "OBJ_EVENT_GFX_VAR_0", True
        if changed:
            mj.write_text(json.dumps(m, indent=2) + "\n")


SALON_TEXT = "Please find a partner from the"


def _facility_salon(tree: Path) -> bool:
    """Unbound's Battle Salon: the trainers there have empty scripts (the hack picks the partner in its own code). Give
    each one a script that offers itself as the multi battle partner (UpcFacilityOfferPartner / UpcFacilityTakePartner)
    and then sends the player on to the battle rooms, as the lobby does."""
    import json
    done = False
    shared = (tree / SHARED_FILE).read_text(errors="ignore") if (tree / SHARED_FILE).exists() else ""
    for sc in (tree / "data/maps").rglob("scripts.inc"):
        text = sc.read_text(errors="ignore")
        if "MAP_TRAINER_TOWER" not in text and "TrainerTower" not in sc.parent.name:
            continue
        labels = re.findall(r"msgbox (\w+), MSGBOX_AUTOCLOSE", text)
        if not any(re.search(rf"^{l}::\n\t\.string \"[^\"]*{SALON_TEXT}", shared + text, re.M) for l in labels):
            continue
        mj = sc.parent / "map.json"
        m = json.loads(mj.read_text())
        add = []
        for k, o in enumerate(m.get("object_events") or []):
            body = re.search(rf"^{re.escape(o.get('script', ''))}::\n((?:\t.*\n)*)", shared + "\n" + text, re.M)
            if k == 0 or not body or body[1].strip() != "end":
                continue
            lab = f"UpcSalon_{sc.parent.name}_{k}"
            o["script"] = lab
            add.append(f"""{lab}::
\tlock
\tfaceplayer
\tsetvar VAR_0x8004, {k}
\tspecial UpcFacilityOfferPartner
\tmsgbox UpcSalon_{sc.parent.name}_Offer, MSGBOX_YESNO
\tgoto_if_eq VAR_RESULT, NO, UpcSalon_{sc.parent.name}_No
\tspecial UpcFacilityTakePartner
\tmsgbox UpcSalon_{sc.parent.name}_Taken, MSGBOX_DEFAULT
\twarpsilent MAP_TRAINER_TOWER_ELEVATOR, 0, 0, 0
\twaitstate
\trelease
\tend
""")
        if not add:
            continue
        add.append(f"""UpcSalon_{sc.parent.name}_No::
\trelease
\tend

UpcSalon_{sc.parent.name}_Offer::
\t.string "I'm {{STR_VAR_1}}. I'm bringing\\n{{STR_VAR_2}} and {{STR_VAR_3}}.\\pShall we team up?$"

UpcSalon_{sc.parent.name}_Taken::
\t.string "Let's go!$"
""")
        sc.write_text(text.rstrip() + "\n\n" + "\n".join(add))
        mj.write_text(json.dumps(m, indent=2) + "\n")
        done = True
    return done


def _enable_npc_followers(tree: Path) -> None:
    """Turn on the expansion's NPC followers (CFRU's follow-me) and let the helper turn an object into one."""
    cfg = tree / "include/config/follower_npc.h"
    if cfg.exists():
        cfg.write_text(re.sub(r"(#define FNPC_ENABLE_NPC_FOLLOWERS\s+)FALSE", r"\1TRUE", cfg.read_text(), count=1))
    src = tree / "src/follower_npc.c"
    if src.exists():
        src.write_text(src.read_text().replace("static void TurnNPCIntoFollower(", "void TurnNPCIntoFollower("))
    hdr = tree / "include/follower_npc.h"
    if hdr.exists() and "TurnNPCIntoFollower" not in hdr.read_text():
        t = hdr.read_text()
        i = t.rfind("#endif")
        hdr.write_text(t[:i] + "void TurnNPCIntoFollower(u32 localId, u32 followerFlags, u32 setScript, const u8 *script);\n" + t[i:])


GHOST_HOOK = bytes.fromhex("fe210091" "0c210191" "00210291" "054b1988")   # Ash Gray's Marowak setup: reads VAR_0x8004


def hook_ghost_battle(rom, tree: Path) -> bool:
    """Ash Gray makes `special StartMarowakBattle` start the ghost battle against any species: when VAR_0x8004 is not 0 (and
    the level in VAR_0x8005 is at most 100) the ghost is that species at that level, with the IVs in VAR_0x8006/7."""
    if rom.data.find(GHOST_HOOK) < 0:
        return False
    bs = Path(tree) / "src/battle_setup.c"
    t = bs.read_text()
    old = ("        u32 personality = GetMonPersonality(SPECIES_MAROWAK, MON_FEMALE, NATURE_SERIOUS, RANDOM_UNOWN_LETTER);\n\n"
           "        CreateMonWithIVsPersonality(&gParties[B_TRAINER_OPPONENT_A][0], SPECIES_MAROWAK, 30, 31, personality);\n")
    new = ("        u32 species = SPECIES_MAROWAK, level = 30, ivs = 31;\n"
           "        if (gSpecialVar_0x8004 != 0 && gSpecialVar_0x8005 <= 100)\n"
           "        {\n            species = gSpecialVar_0x8004;\n            level = gSpecialVar_0x8005;\n"
           "            ivs = gSpecialVar_0x8006 | (gSpecialVar_0x8007 << 16);\n        }\n"
           "        u32 personality = GetMonPersonality(species, MON_FEMALE, NATURE_SERIOUS, RANDOM_UNOWN_LETTER);\n\n"
           "        CreateMonWithIVsPersonality(&gParties[B_TRAINER_OPPONENT_A][0], species, level, ivs, personality);\n")
    if old not in t:
        return False
    bs.write_text(t.replace(old, new, 1))
    return True


WILD_LEVEL_HOOK = re.compile(rb"\xc0\xb4\x01\xb4.\x48\x00\xf0..\x00\x88\x01\x05\x09\x0f", re.S)

WILD_LEVEL_FN = """// Ash Gray: the variable 0x4051 sets how wild levels follow the party. The high nibble of its low 12 bits is the mode
// (1 highest, 2 +n, 3 -n; 4 lowest, 5 +n, 6 -n; 7 average, 8 +n, 9 -n; 10 lowest to highest, 11 highest +/- n,
// 12 lowest +/- n, 13 average +/- n; 15 exactly n), the low byte is n. Mode 0 keeps the area's own levels.
static bool8 UpcWildLevel(u8 *min, u8 *max)
{
    u16 v = VarGet(0x4051);
    u32 mode = (v >> 8) & 0xF, n = v & 0xFF, i, lvl, lo = 255, hi = 0, sum = 0, avg;
    s32 a, b;

    if (mode == 0 || mode > 15 || mode == 14 || gPartiesCount[B_TRAINER_PLAYER] == 0)
        return FALSE;
    if (mode == 15)
    {
        *min = *max = n;
        return TRUE;
    }
    for (i = 0; i < gPartiesCount[B_TRAINER_PLAYER]; i++)
    {
        lvl = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_LEVEL);
        if (lvl > hi) hi = lvl;
        if (lvl < lo) lo = lvl;
        sum += lvl;
    }
    avg = sum / gPartiesCount[B_TRAINER_PLAYER];
    switch (mode)
    {
    case 1: a = b = hi; break;
    case 2: a = b = hi + n; break;
    case 3: a = b = (s32)hi - n; break;
    case 4: a = b = lo; break;
    case 5: a = b = lo + n; break;
    case 6: a = b = (s32)lo - n; break;
    case 7: a = b = avg; break;
    case 8: a = b = avg + n; break;
    case 9: a = b = (s32)avg - n; break;
    case 10: a = lo; b = hi; break;
    case 11: a = (s32)hi - n; b = hi + n; break;
    case 12: a = (s32)lo - n; b = lo + n; break;
    default: a = (s32)avg - n; b = avg + n; break;
    }
    *min = a < 1 ? 1 : a > 100 ? 100 : a;
    *max = b < 1 ? 1 : b > 100 ? 100 : b;
    return TRUE;
}

"""


def hook_wild_level(rom, tree: Path) -> bool:
    """Ash Gray's wild levels that follow the player's party (see WILD_LEVEL_FN)."""
    if not WILD_LEVEL_HOOK.search(rom.data):
        return False
    f = Path(tree) / "src/wild_encounter.c"
    t = f.read_text()
    if "UpcWildLevel" in t:
        return True
    anchor = "        range = max - min + 1;\n        rand = Random() % range;"
    head = "u8 ChooseWildMonLevel(const struct WildPokemon *wildPokemon, u8 wildMonIndex, enum WildPokemonArea area)"
    if anchor not in t or head not in t:
        return False
    t = t.replace(anchor, "        UpcWildLevel(&min, &max);\n" + anchor, 1)
    t = t.replace(head, WILD_LEVEL_FN + head, 1)
    f.write_text(t)
    return True


def _hook_trainer_var(tree: Path) -> None:
    """ConfigureTrainerBattle uses the id in the variable UpcTrainerFromVar recorded, once."""
    bs = tree / "src/battle_setup.c"
    t = bs.read_text()
    if "gUpcTrainerVar" in t:
        return
    anchor = "    TrainerBattleLoadArgs(battleParams->data);\n\n    BattleSetup_ConfigureTrainerBattle("
    hook = ("    TrainerBattleLoadArgs(battleParams->data);\n"
            "    if (gUpcTrainerVar)\n    {\n        TRAINER_BATTLE_PARAM.opponentA = gUpcTrainerVar;\n        gUpcTrainerVar = 0;\n    }\n\n"
            "    BattleSetup_ConfigureTrainerBattle(")
    if anchor in t:
        t = t.replace(anchor, hook, 1)
        t = t.replace("void ConfigureTrainerBattle(", "extern u16 gUpcTrainerVar;\nvoid ConfigureTrainerBattle(", 1)
        bs.write_text(t)
