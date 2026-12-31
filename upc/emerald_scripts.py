"""The scripts, texts, movements and shop lists an Emerald hack changed, into the expansion's own script files.

The expansion is an Emerald engine and keeps Emerald's scripts under Emerald's labels. So a script that is still what the original has stays the
expansion's; one the hack changed in place replaces the block of that label; one the hack wrote elsewhere gets a label of its own and goes at the end of
the map's file (or into data/scripts/upc_scripts.inc when more than one map uses it). What a routine of the game points at is looked at too, not only
what the maps name."""
from __future__ import annotations

import re
import struct
from collections import Counter
from pathlib import Path

from . import idflow, scripts as scr, text as textmod, translate
from .emerald_base import NAMES, Ref, name
from .rom import Rom

SHARED = "data/scripts/upc_scripts.inc"
STD = ["STD_OBTAIN_ITEM", "STD_FIND_ITEM", "MSGBOX_NPC", "MSGBOX_SIGN", "MSGBOX_DEFAULT", "MSGBOX_YESNO", "MSGBOX_AUTOCLOSE", "STD_OBTAIN_DECORATION",
       "STD_REGISTER_MATCH_CALL", "MSGBOX_GETPOINTS", "MSGBOX_POKENAV"]
KIND_OF = {"itemId": "items", "species": "species", "move": "moves", "song": "songs", "save_song": "songs", "decoration": "decor", "movementType": "movement",
           "multichoiceId": "multi", "heallocation": "heal", "stat": "stat", "stepCbId": "step", "graphicsId": "gfx", "animation": "fldeff",
           "trainer": "trainers", "trainerId": "trainers", "flag": "flags"}
BY_COMMAND = {("givemon", "item"): "items", ("setwildbattle", "item"): "items", ("bufferitemname", "item"): "items", ("bufferitemnameplural", "item"): "items",
              ("setweather", "type"): "weather", ("bufferstdstring", "index"): "stdstring", ("setmaplayoutindex", "index"): "layouts"}
VARS = {"var", "var1", "var2", "destination", "source", "output", "out"}
POINTER = {"text": "text", "movements": "movement", "products": "mart", "destination": "script", "event_script": "script"}
TERMINATOR = {"text": 0xFF, "braille": 0xFF, "movement": 0xFE}
NOT_WHOLE = {"addmoney", "removemoney", "checkmoney", "showmoneybox"}                # their last byte tells the game to skip the command
LABEL = re.compile(r"^(\w+):{1,2}", re.M)
TAIL = re.compile(r"\s*(?:\.align|\.include|\.set|\.if|\.else|\.endif|\.global|#|@)|\s*$")


def defs() -> dict[int, dict]:
    out = dict(scr.load_defs("emerald"))
    for op, c in out.items():                       # commands that are left over from FireRed, with a macro of a newer meaning
        if c["name"] == "nop1" and op != 1:
            out[op] = {**c, "fields": None}
    return out


class Scripts:
    def __init__(self, ref: Ref, tree: Path):
        self.ref, self.hack, self.base, self.tree = ref, ref.hack, ref.base, Path(tree)
        self.defs = defs()
        self.macros = translate_macros(self.tree)
        self.where_defined: dict[str, Path] = {}
        files = [*sorted((self.tree / "data").rglob("*.inc")), *sorted((self.tree / "data").glob("*.s"))]
        kanto = {self.tree / x for part in re.findall(r"^\.if IS_FRLG\b.*?^\.endif", (self.tree / "data/event_scripts.s").read_text(), re.M | re.S) for x in re.findall(r'\.include "([^"]+)"', part)}
        for f in files:
            if f in kanto or f.name in ("events.inc", "header.inc", "connections.inc"):
                continue
            for l in LABEL.findall(f.read_text(errors="replace")):
                self.where_defined.setdefault(l, f)
        self.specials = set(re.findall(r"^\s*def_special\s+(\w+)", (self.tree / "data/specials.inc").read_text(), re.M))
        self.used = set(self.where_defined)
        self.nodes: dict[tuple[str, int], str] = {}             # (kind, where in the hack) -> its label
        self.owner: dict[tuple[str, int], str | None] = {}      # -> the map whose file it goes to
        self.replace: dict[str, tuple[str, int]] = {}           # a label of the tree -> what it holds now
        self.new: dict[tuple[str, int], str] = {}
        self.code: dict[int, tuple[list[dict], bytes]] = {}
        self.queue: list[tuple[str, int]] = []
        self.roots: set[tuple[str, int]] = set()                # what something outside the scripts names
        self.following = False
        self.map_name = lambda g, n: None                       # set by the maps exporter
        self.layout_name = lambda i: name("layouts", i)
        self.rep: dict = {"changed": [], "new": 0, "issues": [], "own_code": Counter(), "left_out": Counter(), "difference_counts": {}}
        self.pokes = False                    # a script moves the player by writing into memory (see memory)
        self.shiny = False                    # a script turns shiny Pokemon on (see shiny_switch)

    # ---- which node a pointer is ------------------------------------------------------------------------------------------------------------
    def label(self, kind: str, off: int, owner: str | None, hint: str = "") -> str:
        """The label for what the hack has at `off`; it is written later when it is not what the original has there."""
        key = (kind, off)
        if not self.following:
            self.roots.add(key)
        if key in self.nodes:
            if self.owner[key] != owner:
                self.owner[key] = None
            return self.nodes[key]
        known = [n for n in self.ref.names.get(off, []) if self._in_scripts(off)]
        there = [n for n in known if n in self.where_defined]
        if there and self._same(kind, off):
            self.nodes[key], self.owner[key] = there[0], owner
            if kind in ("script", "table"):
                self.queue.append(key)                          # what it leads to may have been changed
            return there[0]
        if there:
            for n in there:
                self.replace[n] = key
            lab = there[0]
        else:
            lab = known[0] if known and known[0] not in self.used else self._fresh(kind, off, owner, hint)
            self.new[key] = lab
        self.nodes[key], self.owner[key] = lab, owner
        self.queue.append(key)
        return lab

    def touch(self, kind: str, off: int, owner: str | None) -> str | None:
        """For what is named by something that is still the original's: None when it is the original's too. The expansion can have done away with
        the label (its item balls share one script)."""
        known = self.ref.names.get(off, []) if self._in_scripts(off) else []
        if known and not any(n in self.where_defined for n in known) and self._same(kind, off):
            return None
        return self.label(kind, off, owner)

    def _in_scripts(self, off: int) -> bool:
        return self.ref.scripts[0] <= off < self.ref.scripts[1]

    def _fresh(self, kind: str, off: int, owner: str | None, hint: str) -> str:
        what = {"script": "EventScript", "text": "Text", "movement": "Movement", "mart": "Mart", "table": "OnFrame", "braille": "Braille"}.get(kind, "Data")
        lab = f"{owner or 'Upc'}_{what}_{hint or f'{off:06X}'}"
        while lab in self.used:
            lab += "_"
        self.used.add(lab)
        return lab

    def _bytes(self, rom: Rom, kind: str, off: int) -> bytes | None:
        d = rom.data
        if not 0xC0 <= off < len(d) - 2:
            return None
        if kind in TERMINATOR:
            end = d.find(bytes([TERMINATOR[kind]]), off + (6 if kind == "braille" else 0), off + 8192)
            return d[off:end + 1] if end >= 0 else None
        if kind == "mart":
            for i in range(200):
                if d[off + 2 * i:off + 2 * i + 2] == b"\0\0":
                    return d[off:off + 2 * i + 2]
            return None
        if kind == "table":
            for i in range(64):
                if d[off + 8 * i:off + 8 * i + 2] == b"\0\0":
                    return d[off:off + 8 * i + 2]
            return None
        try:
            return self._decode(rom, off)[1]
        except (scr.ScriptError, struct.error, IndexError):
            return None

    def _same(self, kind: str, off: int) -> bool:
        a = self._bytes(self.base, kind, off)
        return a is not None and self.hack.data[off:off + len(a)] == a

    def _decode(self, rom: Rom, off: int) -> tuple[list[dict], bytes]:
        if rom is self.hack and off in self.code:
            return self.code[off]
        if off < 0xC0:
            raise scr.ScriptError("the cartridge's header")
        o, cmds = off, []
        for _ in range(4000):
            if cmds and rom.u8(o) > 0xE2:                       # no such command: the game stops there (a warp came before it)
                cmds.append({"offset": o, "opcode": 2, "name": "end", "args": {}})
                break
            if rom.u8(o) == 0x5C and rom.u8(o + 1) > 8:         # the battles of the facilities: two texts
                c = {"offset": o, "opcode": 0x5C, "name": "trainerbattle", "args": {"type": rom.u8(o + 1), "trainer": rom.u16(o + 2), "local_id": rom.u16(o + 4), "pointer1": rom.u32(o + 6), "pointer2": rom.u32(o + 10)}}
                cmds.append(c)
                o += 14
                continue
            c, o = scr.decode_command(rom, o, self.defs)
            cmds.append(c)
            if c["name"] in scr.TERMINATORS:
                break
        else:
            raise scr.ScriptError("does not end")
        got = cmds, rom.data[off:o]
        if rom is self.hack:
            self.code[off] = got
        return got

    # ---- following ---------------------------------------------------------------------------------------------------------------------------
    def pointers(self, c: dict) -> list[tuple[str, int, str]]:
        a, out = c["args"], []
        if c["name"] == "trainerbattle":
            kinds = translate._TB_KINDS.get(a["type"], []) if a["type"] < 9 else ["text", "text"]
            return [(f"pointer{i + 1}", v, k) for i, k in enumerate(kinds) if self.hack.is_ptr(v := a.get(f"pointer{i + 1}", 0))]
        for k, v in a.items():
            if not self.hack.is_ptr(v) or k in ("map_group", "map_num"):
                continue
            kind = "braille" if c["name"] == "braillemessage" else "decor" if c["name"].startswith("pokemartdecoration") else \
                "text" if c["name"] == "loadword" and k == "value" else POINTER.get(k)
            if kind:
                out.append((k, v, kind))
        return out

    def follow(self) -> None:
        self.following = True
        self._follow()
        self.following = False

    def _follow(self) -> None:
        while self.queue:
            kind, off = self.queue.pop()
            owner = self.owner[(kind, off)]
            lab = self.nodes[(kind, off)]
            ask = self.label if (kind, off) in self.new or lab in self.replace else self.touch
            if kind == "script":
                try:
                    cmds = self._decode(self.hack, off)[0]
                except (scr.ScriptError, struct.error, IndexError) as e:
                    self.rep["issues"].append(f"script at {off:06X}: {e}")
                    continue
                for c in cmds:
                    for _, v, k in self.pointers(c):
                        ask("mart" if k == "decor" else k, self.hack.off(v), owner)
            elif kind == "table":
                for _, _, p in self.entries(off):
                    if p is not None:
                        ask("script", p, owner)

    def own_code(self, off: int) -> bool:
        """Does this script run a routine of the hack's own?"""
        for c in self._decode(self.hack, off)[0]:
            if c["name"] in ("callnative", "gotonative"):
                o = (c["args"]["func"] & ~1) - 0x08000000
                if o >= 0 and not self.ref.names.get(o):
                    return True
            elif c["name"] in ("special", "specialvar") and (c["args"]["special_id"] >= len(NAMES["specials"]) or not self._same_special(c["args"]["special_id"])):
                return True
        return False

    def _next(self, key: tuple[str, int]) -> list[tuple[str, int]]:
        kind, off = key
        if kind == "script" and off in self.code:
            return [("mart" if k == "decor" else k, self.hack.off(v)) for c in self.code[off][0] for _, v, k in self.pointers(c)]
        if kind == "table":
            return [("script", p) for _, _, p in self.entries(off) if p is not None]
        if kind == "map_scripts":
            return [("table" if t in scr.MAP_SCRIPT_TABLE_TYPES else "script", p) for t, p in self._map_tables[self.nodes[key]] if p is not None]
        return []

    def _reach(self, start, stop=()) -> set[tuple[str, int]]:
        seen, todo = set(start), list(start)
        while todo:
            for n in self._next(todo.pop()):
                if n in self.nodes and n not in seen and n not in stop:
                    seen.add(n)
                    todo.append(n)
        return seen

    def choose(self) -> None:
        """A script of the original that the hack made the way into code of its own (a menu that a hundred routines answer) would come out as one that
        does nothing: the original's stays then. What only it leads to is not written either."""
        kept = set()
        for lab, key in self.replace.items():
            if key[0] != "script" or lab not in self.where_defined:
                continue
            mine = [n for n in self._reach([key]) if n[0] == "script" and (n in self.new or self.nodes[n] in self.replace)]
            own = sum(n[1] in self.code and self.own_code(n[1]) for n in mine)
            if 5 * own >= len(mine) and own:
                kept.add(key)
                self.rep.setdefault("kept", []).append(f"{lab}: the hack's runs {own} routines of its own")
        self.replace = {l: k for l, k in self.replace.items() if k not in kept}
        roots = [k for k in self.roots | set(self.replace.values()) if k in self.nodes and k not in kept]
        # a replaced label counts when something still leads to it; the game's own labels and the maps' are such ends by themselves
        live = self._reach([k for k in roots if k in self.roots or k[0] == "map_scripts"], kept)
        self.replace = {l: k for l, k in self.replace.items() if k in live}
        self.new = {k: l for k, l in self.new.items() if k in live}

    def entries(self, off: int) -> list[tuple[int, int, int | None]]:
        out, r = [], self.hack
        for i in range(64):
            if r.u16(off + 8 * i) == 0:
                break
            out.append((r.u16(off + 8 * i), r.u16(off + 8 * i + 2), r.ptr_at(off + 8 * i + 4)))
        return out

    def map_scripts(self, map_: str, off: int | None, was: int | None, always: bool = False) -> None:
        """A map's table of scripts that run by themselves. `always`: what the tree has is another game's, even where this one has none."""
        def read(rom, o):
            out = []
            while o is not None and len(out) < 32 and rom.u8(o):
                out.append((rom.u8(o), rom.ptr_at(o + 1)))
                o += 5
            return out
        now, then = read(self.hack, off), read(self.base, was)
        ask = self.touch if now == then else self.label
        for i, (t, p) in enumerate(now):
            if p is not None:
                ask("table" if t in scr.MAP_SCRIPT_TABLE_TYPES else "script", p, map_)
        if always or now != then:
            lab = f"{map_}_MapScripts"
            self.replace[lab] = ("map_scripts", off if off is not None else -1)
            self.roots.add(self.replace[lab])
            self.nodes[("map_scripts", off if off is not None else -1)], self.owner[("map_scripts", off if off is not None else -1)] = lab, map_
            self._map_tables = {**getattr(self, "_map_tables", {}), lab: now}

    def from_the_game(self) -> None:
        """The labels the game's own routines and tables name, wherever the hack has them now."""
        lo, hi = self.ref.scripts
        for off in [o for o in self.ref.starts if lo <= o < hi]:
            for n in self.ref.names[off]:
                kind = "text" if "Text" in n else "movement" if "Movement" in n else "script" if re.search(r"EventScript|Script$|^Std_|_Script", n) else None
                if n not in self.where_defined or kind is None or n.endswith("_MapScripts"):
                    continue
                slots = [s for s in self.ref.slots(off) if not lo <= s < hi and not self._map_slot(s)]
                if not slots:
                    continue
                v = self.ref.where(off)
                if v == off:
                    self.label(kind, off, None)
                elif self._bytes(self.hack, kind, v):
                    if self._bytes(self.hack, kind, v) == self._bytes(self.base, kind, off):
                        self.nodes.setdefault((kind, v), n)
                        self.owner.setdefault((kind, v), None)
                        self.queue.append((kind, v))
                        continue
                    key = (kind, v)
                    self.roots.add(key)
                    self.replace[n] = key
                    if key not in self.nodes:
                        self.nodes[key], self.owner[key] = n, None
                        self.queue.append(key)

    def _map_slot(self, s: int) -> bool:
        lo = getattr(self, "_map_part", None)
        if lo is None:
            m = re.search(r"^ \.rodata\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+\S*data/map_events\.o", self.ref.map_text, re.M)
            n = re.search(r"^ \.rodata\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+\S*data/maps\.o", self.ref.map_text, re.M)
            lo = self._map_part = [(int(x[1], 16) - 0x08000000, int(x[1], 16) - 0x08000000 + int(x[2], 16)) for x in (m, n) if x]
        return any(a <= s < b for a, b in lo)

    # ---- writing -----------------------------------------------------------------------------------------------------------------------------
    def value(self, cmd: str, arg: str, v: int, fam: str | None = None) -> str:
        if arg in VARS and v >= 0x4000:
            return name("vars", v) or (f"0x{v:X}")
        if fam and v < 0x4000:
            return name({"item": "items", "species": "species", "move": "moves"}[fam], v) or str(v)
        if cmd == "setmaplayoutindex":
            return (name("vars", v) or hex(v)) if v >= 0x4000 else self.layout_name(v) or str(v)
        kind = BY_COMMAND.get((cmd, arg)) or KIND_OF.get(arg)
        if kind:
            if v >= 0x4000 and kind not in ("flags",):
                return name("vars", v) or f"0x{v:X}"
            if kind == "graphicsId" or kind == "gfx" and v > 255:
                return str(v)
            n = name(kind, v)
            if kind == "multi":
                from . import own_choices
                n = own_choices.emerald_constant(v, n)
            if n:
                return n
            if kind == "songs" and v == 0xFFFF:
                return "MUS_NONE"
            if kind == "items" and self.hack.u16(self.ref.symbol("gItems") + 44 * v + 14) in (0, v) and "?" in textmod.decode(self.hack.raw(self.ref.symbol("gItems") + 44 * v, 14)):
                return "ITEM_NONE"                  # one of the gaps in the list; its number is something else in the engine
            if kind not in ("flags",) and v:
                self.rep["issues"].append(f"{cmd}: {kind} {v} has no name")
            return f"0x{v:X}" if kind == "flags" else str(v)
        if arg in ("quantity", "count", "localId", "x", "y", "partyIndex", "slot", "index", "input", "value", "species2") and v >= 0x4000 and name("vars", v):
            return name("vars", v)
        return str(v) if v < 10 else f"0x{v:X}"

    def body(self, off: int, owner: str | None) -> list[str]:
        cmds = self._decode(self.hack, off)[0]
        fam, out, flag, skip = self.families, [], False, False
        for i, c in enumerate(cmds):
            if skip:
                skip = False
                continue
            n, a = c["name"], c["args"]
            if ram := {k: v for k, v in a.items() if isinstance(v, int) and 0x02000000 <= v < 0x04000000 and n != "callnative"}:
                out.append(self.memory(n, a, ram))
                continue
            ptr = {k: self.label("mart" if kd == "decor" else kd, self.hack.off(v), owner) for k, v, kd in self.pointers(c)}
            if n == "loadword" and a["destIndex"] == 0 and "value" in ptr and i + 1 < len(cmds) and cmds[i + 1]["name"] == "callstd" \
                    and cmds[i + 1]["args"]["function"] in (2, 3, 4, 5, 6, 9, 10):
                out.append(f"\tmsgbox {ptr['value']}, {STD[cmds[i + 1]['args']['function']]}")
                skip = True
                continue
            if n == "trainerbattle":
                out.append(self.battle(c, ptr))
                continue
            if n in NOT_WHOLE and a.get("disable"):
                out.append(f"\tnop @ {n}: switched off in the script")
                continue
            if n in ("callnative", "gotonative"):
                f = a["func"]
                if n == "callnative" and shiny_switch(self.hack, f):
                    self.shiny = True
                    out.append("\tcallnative UpcSwitchShiny")
                    continue
                known = [x for x in self.ref.names.get((f & ~1) - 0x08000000, []) if self._has_routine(x)] if f >> 24 == 8 else []
                if known and self._same_code((f & ~1) - 0x08000000):
                    out.append(f"\t{n} {known[0]}")
                else:
                    self.rep["own_code"][f"{n} {f:#010x}"] += 1
                    out.append(f"\tnop @ UPC: {n} {f:#010x} is the hack's own routine, not carried")
                    skip = n == "callnative" and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate"
                continue
            if n in ("special", "specialvar"):
                k = a["special_id"]
                s = NAMES["specials"][k] if k < len(NAMES["specials"]) else None
                ok = s in self.specials and self._same_special(k)
                plain = not s and 4 * k < self.ref.size(self.ref.at["gSpecials"]) and self._same_special(k)       # the original's, and the engine hasn't got it
                if plain:
                    was = (self.ref.names.get((self.base.u32(self.ref.at["gSpecials"] + 4 * k) & ~1) - 0x08000000) or ["?"])[0]
                    self.rep["left_out"][f"special {k} ({was})"] += 1
                elif not ok:
                    self.rep["own_code"][f"special {k} ({s or 'not one of the original'})"] += 1
                if not ok and s not in self.specials:
                    why = f"special {k} ({was}) is a routine the engine doesn't have" if plain else f"special {k} is the hack's own routine, not carried"
                    out.append(f"\tnop @ UPC: {why}" if n == "special" else f"\tsetvar {self.value(n, 'output', a['output'])}, 0 @ UPC: {why}")
                    skip = n == "special" and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate"
                else:
                    out.append(f"\tspecial {s}" if n == "special" else f"\tspecialvar {self.value(n, 'output', a['output'])}, {s}")
                continue
            if n == "checkpartymove":
                out.append(f"\tsetvar VAR_0x8004, {self.value(n, 'move', a['move'])}\n\tspecial UpcCheckPartyMove")
                continue
            if n in ("callstd", "gotostd", "callstd_if", "gotostd_if"):
                f = a["function"]
                if f >= len(STD):
                    out.append(f"\tnop @ standard script {f} does not exist: the game goes on")
                    continue
                args = ([self.cond(a["condition"], flag)] if "condition" in a else []) + [STD[f]]
                out.append(f"\t{n} {', '.join(args)}")
                continue
            if n.startswith("compare"):
                flag = False
            elif n in ("checkflag", "checktrainerflag"):
                flag = True
            if n not in self.macros and (short := self.defs.get(c["opcode"], {}).get("macro")) in self.macros:
                n = short                                          # applymovementat is applymovement with a map behind it
            if n == "copylocal" or n not in self.macros and n not in ("nop", "nop1"):
                out.append(f"\tnop @ UPC: {n} is not in the expansion")
                self.rep["issues"].append(f"{n} has no counterpart")
                continue
            args, at = [], list(a.items())
            if n in translate.WARP_COMMANDS | {"warpmossdeepgym", "warpwhitefade"} and "warp_id" in a:
                x, y, w = a["x"], a["y"], a["warp_id"]
                args = [self.map(a["map_group"], a["map_num"])]
                num = lambda v: self.value(n, "x", v)
                if (x, y) == (0xFFFF, 0xFFFF):
                    args += [] if w == 0xFF else [str(w)]
                else:
                    args += ([] if w == 0xFF else [str(w)]) + [num(x), num(y)]
            else:
                j = 0
                while j < len(at):
                    k, v = at[j]
                    if k == "map_group":
                        args.append(self.map(v, a["map_num"]))
                        j += 2
                        continue
                    j += 1
                    if k == "disable" or n in ("hidecoinsbox", "updatecoinsbox"):
                        continue
                    args.append(ptr.get(k) or (self.cond(v, flag) if k == "condition" else self.value(n, k, v, fam.get(c["offset"]) if k in ("value", "source") else None)))
            if n == "message" and not self.hack.is_ptr(a["text"]):
                args = ["NULL"]
            out.append(f"\t{n} {', '.join(args)}".rstrip())
        return out

    def memory(self, n: str, a: dict, ram: dict[str, int]) -> str:
        """A command that names a place in memory: the engine keeps its things somewhere else."""
        if not hasattr(self, "_ram"):
            self._ram = {int(x, 16): y for x, y in re.findall(r"^ +0x0*([23][0-9a-f]{6}) +(\w+)$", self.ref.map_text, re.M)}
            self._save1 = next((x for x, y in self._ram.items() if y == "gSaveBlock1"), None)
        said = {}
        for k, v in ram.items():
            if (there := self._ram.get(v, "")).startswith("gStringVar"):
                said[k] = there
            elif n == "setptr" and self._save1 and 0 <= v - self._save1 < 4:         # where the player stands: how hacks move the camera
                self.pokes = True
                return f"\tcallnative UpcSetPlayerPosByte\n\t.byte {v - self._save1}, {a['value']}"
        if len(said) < len(ram):
            self.rep["issues"].append(f"{n} with memory at {', '.join(hex(v) for k, v in ram.items() if k not in said)} left out")
            return f"\tnop @ UPC: {n} {', '.join(hex(v) for v in a.values())} uses the original's memory"
        return f"\t{n} {', '.join(said.get(k) or str(v) for k, v in a.items())}"

    def cond(self, v: int, flag: bool) -> str:
        return ("TRUE" if v else "FALSE") if flag and v < 2 else translate.COMPARE_NAMES[v] if v < 6 else str(v)

    def map(self, g: int, n: int) -> str:
        return "MAP_DYNAMIC" if (g, n) == (0x7F, 0x7F) else self.map_name(g, n) or "MAP_UNDEFINED"

    def _has_routine(self, n: str) -> bool:
        if not hasattr(self, "_routines"):
            self._routines = set()
            for f in (self.tree / "src").glob("*.c"):
                self._routines |= set(re.findall(r"^(?!static)[\w \*]*?\b(\w+)\([^;{]*\)\s*\{?\s*$", f.read_text(errors="replace"), re.M))
        return n in self._routines

    def _same_code(self, off: int) -> bool:
        """The routine as it was. Addresses it reads may lead elsewhere: a table that moved."""
        n = self.ref.size(off)
        a, b = self.base.raw(off, n), self.hack.raw(off, n)
        i = -off % 4
        return a[:i] == b[:i] and all(a[k:k + 4] == b[k:k + 4] or len(b) >= k + 4 and a[k + 3] == b[k + 3] == 8 for k in range(i, n, 4))

    def _same_special(self, k: int) -> bool:
        a, b = self.ref.at["gSpecials"] + 4 * k, self.ref.symbol("gSpecials") + 4 * k
        v = self.hack.u32(b)
        return self.base.u32(a) == v and self._same_code((v & ~1) - 0x08000000)

    def battle(self, c: dict, ptr: dict) -> str:
        a, t = c["args"], c["args"]["type"]
        if t > 9:                                   # the game treats a kind it doesn't know as an ordinary battle
            t = 0
        mac, fields, extra = translate._TB.get(t, (None, [], {}))
        who = self.value("trainerbattle", "trainer", a["trainer"])
        if mac is None:
            self.rep["issues"].append(f"trainerbattle type {t} not carried")
            return f"\tnop @ UPC: trainerbattle type {t}"
        args = [who] + [ptr.get(f, "NULL") for f in fields]
        if t == 9:                                  # Battle Pyramid
            self.rep["issues"].append("a Battle Pyramid battle in a changed script")
            return f"\tnop @ UPC: trainerbattle type {t}"
        if "music" in extra:
            args.append(extra["music"])
        return f"\t{mac} {', '.join(args)}"

    def render(self, kind: str, off: int, lab: str, owner: str | None) -> list[str]:
        if kind == "script":
            return self.body(off, owner)
        if kind == "map_scripts":
            out = []
            for t, p in self._map_tables[lab]:
                if p is not None and t in translate.MAP_SCRIPT_TYPES:
                    out.append(f"\tmap_script {translate.MAP_SCRIPT_TYPES[t]}, {self.label('table' if t in scr.MAP_SCRIPT_TABLE_TYPES else 'script', p, owner)}")
            return out + ["\t.byte 0"]
        if kind == "table":
            return [f"\tmap_script_2 {self.value('', 'var', v)}, {self.value('', 'value', w)}, {self.label('script', p, owner) if p is not None else 'NULL'}" for v, w, p in self.entries(off)] + ["\t.2byte 0"]
        raw = self._bytes(self.hack, kind, off)
        if raw is None:
            self.rep["issues"].append(f"{kind} at {off:06X} has no end")
            return {"text": ['\t.string "$"'], "movement": ["\tstep_end"]}.get(kind, ["\t.byte 0xFF"])
        if kind == "mart":
            ids = [v for v, in struct.iter_unpack("<H", raw[:-2])]
            decor = off in self.decor_lists
            out = [f"\t.2byte {n}" for v in ids if (n := name("decor" if decor else "items", v))]
            return out + ["\t.2byte DECOR_NONE" if decor else "\tpokemartlistend"]
        if kind == "movement":
            out = []
            for i, b in enumerate(raw):
                n = NAMES["steps"].get(str(b))
                if b == 0xFE:
                    out.append("\tstep_end")
                elif n:
                    out.append(f"\t{n}")
                    if n.startswith("emote_") and i + 2 < len(raw):
                        out.append("\tdelay_1")                 # the expansion drops the step after an emote (as in translate)
                else:
                    self.rep["issues"].append(f"movement step {b} is the hack's own")
            return out
        if kind == "text":
            src, bad = textmod.to_source(raw, lambda i: name("songs", i))
            if not bad and '"' not in src:
                parts = [p for p in re.split(r"(?<=\\n)|(?<=\\l)|(?<=\\p)", src) if p] or [""]
                return [f'\t.string "{p}{"$" if i == len(parts) - 1 else ""}"' for i, p in enumerate(parts)]
        return ["\t.byte " + ", ".join(f"0x{b:02X}" for b in raw[i:i + 12]) for i in range(0, len(raw), 12)]

    def write(self, dry_run: bool = False) -> dict:
        self.follow()
        self.choose()
        was = translate.specials.fr
        translate.specials.fr = NAMES["specials"]
        try:
            code = {o: c for (k, o) in self.nodes if k == "script" and o in self.code and ((k, o) in self.new or self.nodes[(k, o)] in self.replace) for c in [self.code[o][0]]}
            self.families = idflow.families(self.hack, code)
        finally:
            translate.specials.fr = was
        self.decor_lists = {self.hack.off(v) for c, _ in self.code.values() for x in c for _, v, k in self.pointers(x) if k == "decor"}
        files: dict[Path, str] = {}
        read = lambda f: files.setdefault(f, f.read_text() if f.exists() else "")
        for lab, (kind, off) in sorted(self.replace.items()):
            owner = lab.removesuffix("_MapScripts") if kind == "map_scripts" else self.owner.get((kind, off))      # maps can share a table
            try:
                lines = self.render(kind, off, lab, owner)
            except (scr.ScriptError, struct.error, IndexError) as e:
                self.rep["issues"].append(f"{lab}: left as the original's: {e}")
                continue
            f = self.where_defined.get(lab) or self.tree / "data/maps" / (owner or "") / "scripts.inc"
            files[f] = put_block(read(f), lab, lines)
            self.rep["changed"].append(lab)
        shared, needs_move = [], False
        for (kind, off), lab in sorted(self.new.items(), key=lambda x: x[0][1]):
            owner = self.owner[(kind, off)]
            try:
                lines = self.render(kind, off, lab, owner)
            except (scr.ScriptError, struct.error, IndexError) as e:
                self.rep["issues"].append(f"{lab}: {e}")
                lines = ["\tend"]
            block = ("\t.align 2\n" if kind == "mart" else "") + f"{lab}::\n" + "\n".join(lines) + "\n"
            if owner:
                f = self.tree / "data/maps" / owner / "scripts.inc"
                files[f] = read(f).rstrip("\n") + "\n\n" + block
            else:
                shared.append(block)
            self.rep["new"] += 1
        self.rep["difference_counts"] = {"scripts and texts changed": len(self.rep["changed"]), "scripts and texts added": self.rep["new"]}
        if not dry_run:
            if shared:
                files[self.tree / SHARED] = "@ Scripts and texts of the hack that more than one place uses (upc)\n" + "\n".join(shared)
                add_include(self.tree, SHARED)
            for f, t in files.items():
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(t)
            if any("UpcCheckPartyMove" in t for t in files.values()):
                party_move(self.tree)
            if self.shiny:
                write_shiny_switch(self.tree)
            if self.pokes:
                (self.tree / "src/upc_memory.c").write_text('''#include "global.h"
#include "script.h"

// One byte of where the player stands. The hack's scripts wrote it straight into Ruby's memory to look somewhere else (upc)
void UpcSetPlayerPosByte(struct ScriptContext *ctx)
{
    u32 at = ScriptReadByte(ctx);

    ((u8 *)&gSaveBlock1Ptr->pos)[at] = ScriptReadByte(ctx);
}
''')
        self.rep["own_code"] = dict(self.rep["own_code"].most_common(60))
        self.rep["left_out"] = dict(self.rep["left_out"])
        self.rep["issues"] = sorted(set(self.rep["issues"]))
        return self.rep


def put_block(text: str, lab: str, lines: list[str]) -> str:
    """The block of a label (up to the next one) with other contents; what belongs to the next label stays."""
    m = re.search(rf"^{re.escape(lab)}:{{1,2}}[^\n]*\n", text, re.M)
    new = "\n".join(lines) + "\n"
    if not m:
        return text.rstrip("\n") + f"\n\n{lab}::\n{new}" if text else f"{lab}::\n{new}"
    after = LABEL.search(text, m.end())
    old = text[m.end():after.start() if after else len(text)]
    keep, rows = [], old.split("\n")
    while rows and TAIL.match(rows[-1]):
        keep.insert(0, rows.pop())
    return text[:m.end()] + new + "\n".join(keep if keep else [""]) + (text[after.start():] if after else "")


def shiny_switch(rom: Rom, f: int) -> bool:
    """A small routine that goes round: it turns a word in memory over, and SetBoxMonData, when that word is 1, gives a Pokemon its
    trainer's number as its own, which makes it shiny."""
    o = (f & ~1) - 0x08000000
    if not 0 <= o < rom.size - 20 or rom.raw(o, 14) != bytes.fromhex("07b50348016801225140016007bd"):
        return False
    word = rom.raw(o + 16, 4)
    i = rom.data.find(bytes.fromhex("79603960"))                               # str r1,[r7,#4]; str r1,[r7]
    return i >= 0 and word in rom.raw(i, 12)


def write_shiny_switch(tree: Path) -> None:
    (tree / "src/upc_shiny.c").write_text('''#include "global.h"
#include "upc_shiny.h"

EWRAM_DATA bool8 gUpcShiny = FALSE;

// A script switches it on before a battle and off after it: the Pokemon made in between are shiny (upc)
void UpcSwitchShiny(void)
{
    gUpcShiny ^= TRUE;
}
''')
    (tree / "include/upc_shiny.h").write_text("#ifndef GUARD_UPC_SHINY_H\n#define GUARD_UPC_SHINY_H\n\nextern bool8 gUpcShiny;\nvoid UpcSwitchShiny(void);\n\n#endif // GUARD_UPC_SHINY_H\n")
    f = tree / "src/pokemon.c"
    t = f.read_text()
    if "upc_shiny.h" not in t:
        head = "bool32 ComputePlayerShinyOdds(u32 personality, u32 value)\n{\n"
        assert head in t
        t = t.replace(head, head + "    if (gUpcShiny)\n        return TRUE;\n\n", 1).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_shiny.h"\n', 1)
        f.write_text(t)


def add_include(tree: Path, rel: str) -> None:
    f = tree / "data/event_scripts.s"
    t, line = f.read_text(), f'\t.include "{rel}"\n'
    if line not in t:
        f.write_text(t.rstrip("\n") + "\n" + line)


def translate_macros(tree: Path) -> set[str]:
    return set(re.findall(r"^\s*\.macro\s+(\w+)", (tree / "asm/macros/event.inc").read_text(), re.M))


def party_move(tree: Path) -> None:
    """Emerald's `checkpartymove` asks for any move; the expansion's command of that number only for the ones used outside battle."""
    (tree / "src/upc_emerald.c").write_text("""#include "global.h"
#include "event_data.h"
#include "pokemon.h"
#include "constants/moves.h"
#include "constants/species.h"

// checkpartymove as Emerald has it: the first of the party that knows the move in VAR_0x8004 (upc)
void UpcCheckPartyMove(void)
{
    u16 move = gSpecialVar_0x8004;
    u32 i, j;

    gSpecialVar_Result = PARTY_SIZE;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        u16 species = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG);
        if (species == SPECIES_NONE)
            break;
        if (species == SPECIES_EGG)
            continue;
        for (j = 0; j < MAX_MON_MOVES; j++)
        {
            if (GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_MOVE1 + j) == move)
            {
                gSpecialVar_Result = i;
                gSpecialVar_0x8004 = species;
                return;
            }
        }
    }
}
""")
    s = tree / "data/specials.inc"
    t = s.read_text()
    if "UpcCheckPartyMove" not in t:
        last = [m for m in re.finditer(r"^\s*def_special \w+[^\n]*\n", t, re.M)][-1]
        s.write_text(t[:last.end()] + "\tdef_special UpcCheckPartyMove\n" + t[last.end():])
