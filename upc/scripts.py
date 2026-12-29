"""Event script decoder driven by command definitions generated from the decomp.

The definitions in upc/data/script_cmds_*.json are produced by tools/gen_script_defs.py
from the decomp's own macro and dispatch tables, so nothing here is hand-copied.
"""

from __future__ import annotations

import json
import struct
from functools import lru_cache
from importlib import resources

from .rom import Rom

# FireRed constants (include/constants/battle_setup.h)
TRAINER_BATTLE_TYPES = {
    0: "TRAINER_BATTLE_SINGLE", 1: "TRAINER_BATTLE_CONTINUE_SCRIPT_NO_MUSIC",
    2: "TRAINER_BATTLE_CONTINUE_SCRIPT", 3: "TRAINER_BATTLE_SINGLE_NO_INTRO_TEXT",
    4: "TRAINER_BATTLE_DOUBLE", 5: "TRAINER_BATTLE_REMATCH",
    6: "TRAINER_BATTLE_CONTINUE_SCRIPT_DOUBLE", 7: "TRAINER_BATTLE_REMATCH_DOUBLE",
    8: "TRAINER_BATTLE_CONTINUE_SCRIPT_DOUBLE_NO_MUSIC", 9: "TRAINER_BATTLE_EARLY_RIVAL",
}

# The battle types CFRU adds, and the ones it gives a new meaning: what follows the type byte. The rest of the engine calls the first
# trainer "trainer" and the texts "pointer1" and on, in the order the command has them. FireRed takes any type it does not know for an
# ordinary battle.
CFRU_BATTLES = {
    10: ("trainer:2 trainer_b:2 partner:2 back_pic:2 local_id:2", 2),               # two opponents, and a partner at the player's side
    11: ("trainer:2 trainer_b:2 object_a:1 object_b:1 local_id:2", 6),              # two opponents standing on the map
    12: ("trainer:2 partner:2 back_pic:2 local_id:2", 1),                           # a partner against one opponent
    13: ("trainer:2 local_id:2", 2), 14: ("trainer:2 local_id:2", 3), 15: ("trainer:2 local_id:2", 1),    # 0, 4 and 3, with teams that grow
    16: ("trainer:2 trainer_b:2 object_a:1 object_b:1 local_id:2", 6),              # 11 again, as a rematch
}


def cfru_battles(rom: Rom) -> bool:
    """Is the hook on BattleSetup_ConfigureTrainerBattle CFRU's?"""
    from . import trainer_builds
    return getattr(rom, "game_code", "") == "BPRE" and trainer_builds.hooked(rom.data)


# Commands that end a straight-line run, and commands that jump to a script pointer.
TERMINATORS = {"end", "return", "goto", "gotostd", "endram", "returnram"}
SCRIPT_JUMPS = {"goto": "destination", "call": "destination",
                "goto_if": "destination", "call_if": "destination"}
# map-script table entry types whose pointer is a table (not a script)
MAP_SCRIPT_TABLE_TYPES = {2, 4}


@lru_cache(maxsize=None)
def load_defs(name: str = "firered") -> dict[int, dict]:
    raw = json.loads(resources.files("upc.data").joinpath(f"script_cmds_{name}.json").read_text())
    return {c["opcode"]: c for c in raw["commands"]}


# Commands a hack rewrote to mean something else, known by the first halfwords of the new routine: (what it is called here, the
# bytes it reads). The names with an underscore are written by translate.py.
SCRIPT_TABLE_REF, SCRIPT_TABLE_SIZE = 0x69A9C, 0xD5          # FireRed 1.0: where the script engine holds its command table's address
REWRITTEN = {
    # Unbound: lock, and the one spoken to turns to the player
    (0xB5F7, 0x2124, 0x4D1B, 0x782A, 0x000B, 0x4353, 0x4C1A, 0x5D1B): ("lock_faceplayer", []),
    # Unbound: only the player stops
    (0xB510, 0x0004, 0x2150, 0x4B05, 0x4805, 0xF004, 0xFEF5, 0x0020): ("lock_player", []),
    # Unbound: takes the braille window away
    (0xB510, 0x4C06, 0x2101, 0x7820, 0x4B05, 0xF000, 0xF969, 0x7820): ("close_braille", []),
    # Unbound: FireRed's `showcontestpainting` is a fade that lets the screen change in the dark
    (0xB5F8, 0x6883, 0x1C5A, 0x6082, 0x781D, 0x0004, 0x4F0D, 0x4E0E): ("fade_keep", [{"kind": "arg", "width": 1, "name": "mode"}]),
    # Unbound, Radical Red: takes the map's name away
    (0xB510, 0x4B08, 0xF000, 0xF963, 0x2800, 0xD008, 0x2200, 0x4B06): ("hide_map_name", []),
    (0xB510, 0x4B08, 0xF000, 0xF9E5, 0x2800, 0xD008, 0x2200, 0x4B06): ("hide_map_name", []),
    # Unbound: up to 999,999,999 Coins, and `checkcoins` asks whether there are that many
    (0x4B07, 0xB510, 0xF000, 0xF875, 0x4B06, 0x681A, 0x4B06, 0x4290): ("has_coins", [{"kind": "arg", "width": 4, "name": "amount"}]),
    # Unbound: fades out to a screen of its own
    (0xB510, 0x2100, 0x2001, 0x4B05, 0xF000, 0xF80E, 0x4804, 0x2100): ("own_screen", []),
}


def defs_for(rom: Rom) -> dict[int, dict]:
    """FireRed's commands as this ROM's own command table has them."""
    defs = load_defs("firered")
    if getattr(rom, "_script_defs", None) is not None:
        return rom._script_defs
    out = defs
    d = rom.data
    if len(d) > SCRIPT_TABLE_REF + 4 and rom.game_code == "BPRE" and rom.revision == 0:
        at = struct.unpack_from("<I", d, SCRIPT_TABLE_REF)[0]
        if at >> 24 in (8, 9) and (at & 0x1FFFFFF) + 4 * SCRIPT_TABLE_SIZE <= len(d):
            for op, ptr in enumerate(struct.unpack_from(f"<{SCRIPT_TABLE_SIZE}I", d, at & 0x1FFFFFF)):
                o = (ptr & 0x1FFFFFF) - 1
                if ptr >> 24 not in (8, 9) or not 0 <= o <= len(d) - 16:
                    continue
                new = REWRITTEN.get(struct.unpack_from("<8H", d, o))
                if new:
                    out = dict(out)
                    out[op] = {"opcode": op, "name": new[0], "macro": new[0], "params": [], "fields": new[1]}
                    if new[0] == "own_screen":           # takes nothing from the script: the same as a `callnative` of the routine
                        out[op] = {**defs[0x23], "opcode": op, "fields": [], "fixed": {"func": ptr}}
    try:
        rom._script_defs = out
    except AttributeError:
        pass
    return out


# commands CFRU and the games on it run through code of their own that takes and does the same (looked at one by one)
SAME_MEANING = {0x46, 0x67, 0x68, 0x78, 0xB2, 0xB3, 0xB4, 0xB5, 0xB6, 0xC2, 0xD3, 0xD4}


def replaced_commands(rom: Rom, decoded: dict) -> dict[str, int]:
    """{command: uses} for the script commands whose routine the hack moved out of FireRed's script engine and nothing here knows: they are
    carried by FireRed's meaning, which may not be theirs."""
    d, out = rom.data, {}
    if len(d) <= SCRIPT_TABLE_REF + 4 or rom.game_code != "BPRE" or rom.revision != 0:
        return out
    at, defs = struct.unpack_from("<I", d, SCRIPT_TABLE_REF)[0], defs_for(rom)
    if at >> 24 not in (8, 9) or (at & 0x1FFFFFF) + 4 * SCRIPT_TABLE_SIZE > len(d):
        return out
    names = {c["name"] for c in load_defs("firered").values()}
    uses: dict[int, int] = {}
    for cmds in decoded["scripts"].values():
        for c in cmds:
            if "opcode" in c:
                uses[c["opcode"]] = uses.get(c["opcode"], 0) + 1
    for op, ptr in enumerate(struct.unpack_from(f"<{SCRIPT_TABLE_SIZE}I", d, at & 0x1FFFFFF)):
        if uses.get(op) and not 0x08069E00 <= ptr < 0x0806D000 and op not in SAME_MEANING and defs[op]["name"] in names and not defs[op].get("fixed"):
            out[f"0x{op:02x} {defs[op]['name']}"] = uses[op]
    return out


class ScriptError(Exception):
    pass


def decode_command(rom: Rom, o: int, defs: dict[int, dict]) -> tuple[dict, int]:
    """Decode one command at file offset o. Returns (command, next_offset)."""
    op = rom.u8(o)
    c = defs.get(op)
    if c is None or c["fields"] is None or c["name"] in ("nop1",) and op != 1:
        raise ScriptError(f"unknown opcode 0x{op:02x} at 0x{o:x}")
    p = o + 1
    if c["name"] == "trainerbattle" and c.get("cases") and rom.u8(p) > 9:        # the expansion's has flags there, and one layout
        t = rom.u8(p)
        head, texts = CFRU_BATTLES[t] if t in CFRU_BATTLES and cfru_battles(rom) else CFRU_BATTLES[13]
        p, got = p + 1, {"type": t}
        for f in head.split() + [f"pointer{i + 1}:4" for i in range(texts)]:
            k, w = f.split(":")
            if p + int(w) > rom.size:
                raise ScriptError(f"script runs off the ROM at 0x{o:x}")
            got[k], p = {"1": rom.u8, "2": rom.u16, "4": rom.u32}[w](p), p + int(w)
        if not (t in CFRU_BATTLES and cfru_battles(rom)):
            got["type"] = 0
        return {"offset": o, "opcode": op, "name": c["name"], "args": got}, p
    args: dict[str, int] = dict(c.get("fixed") or {})
    pos = 0

    def read(w: int) -> int:
        nonlocal p
        if p + w > rom.size:
            raise ScriptError(f"script runs off the ROM at 0x{o:x}")
        v = {1: rom.u8, 2: rom.u16, 4: rom.u32}[w](p)
        p += w
        return v

    for f in c["fields"]:
        if f["kind"] == "nested":
            args["map_group"], args["map_num"] = read(1), read(1)
        else:
            v = read(f["width"])
            if f["kind"] == "arg":
                args[f["name"]] = v
            elif f["kind"] == "expr" and "SPECIAL_" in f["expr"]:
                args["special_id"] = v
    if c.get("cases"):
        key = args.get(c["case_arg"])
        # trainerbattle's cases are named by type; callnative's single case is keyed 0 and carries a second word
        const = TRAINER_BATTLE_TYPES.get(key) if c["name"] == "trainerbattle" else (str(key) if key is not None else "0")
        case = c["cases"].get(const) if const else None
        if case is None:
            raise ScriptError(f"unknown {c['name']} variant {key} at 0x{o:x}")
        for f in case:
            v = read(f["width"])
            if f["kind"] == "arg":
                args[f["name"]] = v
    cmd = {"offset": o, "opcode": op, "name": c["name"], "args": args}
    return cmd, p


def _is_script_ptr(rom: Rom, v: int) -> bool:
    return rom.is_ptr(v)


def _wild_pointer(rom: Rom, o: int, defs: dict[int, dict]) -> bool:
    """Is what decodes at `o` a command on an address no GBA has?"""
    try:
        c, _ = decode_command(rom, o, defs)
    except (ScriptError, struct.error):
        return True
    return any(c["args"][k] >> 24 not in (2, 3, 8, 9) for k in ("source", "ptr") if k in c["args"] and c["args"][k] > 0xFFFF) \
        or c["name"] == "setptrbyte" and c["args"]["destination"] >> 24 not in (2, 3)


def decode_script(rom: Rom, start: int, defs: dict[int, dict], limit: int = 4000) -> tuple[list[dict], set[int]]:
    """Decode a run of commands from `start` until a terminator.

    Returns (commands, jump_targets) where jump_targets are file offsets of further scripts.
    """
    if start < 0xC0:
        raise ScriptError(f"0x{start:x} is the cartridge's header")
    cmds: list[dict] = []
    targets: set[int] = set()
    o = start
    for _ in range(limit):
        if cmds and rom.u8(o) >= SCRIPT_TABLE_SIZE and rom.u8(o) not in defs:
            # past the end of the command table: FireRed's script engine stops there, so what comes before it still runs
            cmds.append({"offset": o, "opcode": 2, "name": "end", "args": {}})
            break
        cmd, nxt = decode_command(rom, o, defs)
        cmds.append(cmd)
        name, a = cmd["name"], cmd["args"]
        if name in SCRIPT_JUMPS and _is_script_ptr(rom, a.get("destination", 0)):
            targets.add(rom.off(a["destination"]))
        if name == "trainerbattle":
            t = a.get("type")
            last = "pointer4" if t in (6, 8) else "pointer3" if t in (1, 2) else None
            if last and rom.is_ptr(a.get(last, 0)):
                targets.add(rom.off(a[last]))
        if name in TERMINATORS:
            break
        if name == "hidemoneybox" and _wild_pointer(rom, nxt, defs):
            nxt += 2          # script tools of the time wrote a position after it that FireRed does not read, and so ran as commands
        o = nxt
    else:
        raise ScriptError(f"script at 0x{start:x} did not terminate")
    return cmds, targets


def map_script_roots(rom: Rom, scripts_off: int | None) -> list[int]:
    """Script entry points from a map's script table (type 0 terminates)."""
    roots: list[int] = []
    if scripts_off is None:
        return roots
    o = scripts_off
    for _ in range(32):
        t = rom.u8(o)
        if t == 0:
            break
        p = rom.ptr_at(o + 1)
        if p is not None:
            if t in MAP_SCRIPT_TABLE_TYPES:
                q = p
                for _ in range(64):
                    if rom.u16(q) == 0:
                        break
                    s = rom.ptr_at(q + 4)
                    if s is not None:
                        roots.append(s)
                    q += 8
            else:
                roots.append(p)
        o += 5
    return roots


def collect_roots(rom: Rom, maps: dict) -> dict[int, list[str]]:
    """All script entry offsets referenced by map data, with where they came from."""
    roots: dict[int, list[str]] = {}

    def add(off, why):
        if off is not None:
            roots.setdefault(off, []).append(why)

    for m in maps["maps"]:
        tag = f"{m['group']}.{m['num']}"
        for r in map_script_roots(rom, m.get("scripts_offset")):
            add(r, f"map_script {tag}")
        ev = m.get("events", {})
        for e in ev.get("objects", []):
            add(e["script_offset"], f"object {tag}")
        for e in ev.get("coords", []):
            add(e["script_offset"], f"coord {tag}")
        for e in ev.get("bgs", []):
            add(e["script_offset"], f"bg {tag}")
    return roots


def decode_all(rom: Rom, maps: dict, defs: dict[int, dict] | None = None) -> dict:
    """Decode every script reachable from map data. Never raises; failures are reported."""
    defs = defs or defs_for(rom)
    roots = collect_roots(rom, maps)
    scripts: dict[int, list[dict]] = {}
    errors: list[dict] = []
    queue = list(roots)
    while queue:
        s = queue.pop()
        if s in scripts:
            continue
        try:
            cmds, targets = decode_script(rom, s, defs)
        except (ScriptError, struct.error) as e:
            errors.append({"offset": s, "error": str(e), "from": roots.get(s, ["jump"])[:2]})
            scripts[s] = []
            continue
        scripts[s] = cmds
        end = cmds[-1]["offset"] + 1
        rom.ledger.claim(s, max(end - s, 1), "script", "")
        queue.extend(t for t in targets if t not in scripts)
    return {"roots": {hex(k): v for k, v in roots.items()}, "scripts": scripts, "errors": errors}

