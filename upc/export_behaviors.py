"""Tile behaviours a hack added or changed: sideways stairs, two way ledges, rock climb walls, lava, ladders and message tiles.

The metatile exporter renumbers FireRed's behaviour ids to the expansion's. That is only right for ids FireRed defines. This
module answers, for the ids it does not, what the hack's own code does with them:

  * FireRed's `MetatileBehavior_Is*` checks are run over all 256 ids, in a small Thumb interpreter, so an id some check accepts
    (long grass 3, a two way ledge 0x7D) is found whatever the hack calls it;
  * the sideways stairs patch, CFRU's omnidirectional ledge, rock climb wall and lava are recognised by their code;
  * CFRU's table of scripts run by talking to a tile is read for messages and ladders.

An id nothing gives a meaning becomes MB_NORMAL, as it is on the original engine. Copied through, it would turn into whatever the
expansion uses that number for: Ash Gray has 0xED on 21 maps, a stair warp in the expansion."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from . import text as _text
from .rom import Rom

CHECKS = json.loads((Path(__file__).parent / "data" / "frlg_behavior_checks.json").read_text())
NAMED = set(CHECKS["named"])
# accepted by a check in the unmodified ROM or by the common "restore the dummied grass checks" patches
LIVE_UNNAMED = {0x03, 0x07, 0x24}
JUMPS = {"EAST": "MetatileBehavior_IsJumpEast", "WEST": "MetatileBehavior_IsJumpWest",
         "NORTH": "MetatileBehavior_IsJumpNorth", "SOUTH": "MetatileBehavior_IsJumpSouth"}
VANILLA_JUMPS = {0x38, 0x39, 0x3A, 0x3B}
GET_LEDGE = 0x680F8            # FireRed 1.0 GetLedgeJumpDirection
STAIR_CODE = re.compile(rb"\xb0\x28.\xd0\xb1\x28.\xd0\xb2\x28.\xd0\xb3\x28.\xd0\xb4\x28.\xd0\xb5\x28.\xd0", re.S)
TILE_SCRIPTS = struct.pack("<II", 0x081A7606, 0x081A760F)   # CFRU's table at MB_BOOKSHELF, MB_POKEMART_SHELF
GET_BEHAVIOR = 0x08058F79      # MapGridGetMetatileBehaviorAt
# stood on tile -> (walking west goes, walking east goes); read from the patch, the same in Unbound and Odyssey
STAIRS = {0xB0: ("DIR_NORTHWEST", "DIR_SOUTHEAST"), 0xB1: ("DIR_NORTHWEST", None), 0xB2: (None, "DIR_SOUTHEAST"),
          0xB3: ("DIR_SOUTHWEST", "DIR_NORTHEAST"), 0xB4: (None, "DIR_NORTHEAST"), 0xB5: ("DIR_SOUTHWEST", None)}


def run_check(rom: bytes, pc: int, value: int, steps: int = 400, known: dict | None = None, stores: list | None = None) -> int | None:
    """Run a small Thumb function with r0 = value; its r0 on return, or None for code outside the subset. `known`: {address of a
    function: what it returns, given its r0}, run in place of the game's. `stores` collects (address, value) of what it writes."""
    r = [0] * 16
    r[0], r[14] = value, 0xDEAD
    z = c = n = False
    stack: list[int] = []
    for _ in range(steps):
        if known and (pc + 0x08000001) in known:
            r[0] = known[pc + 0x08000001](r[0])
            if r[14] == 0xDEAD:
                return r[0]
            pc = (r[14] & ~1) - 0x08000000
            continue
        if not 0 <= pc < len(rom) - 4:
            return None
        w = rom[pc] | rom[pc + 1] << 8
        nxt = pc + 2
        top5, lo3, mid3 = w & 0xF800, w & 7, w >> 3 & 7
        if top5 == 0x2000:
            r[w >> 8 & 7] = w & 255
        elif top5 == 0x2800 or (w & 0xFFC0) == 0x4280:
            a, b = (r[w >> 8 & 7], w & 255) if top5 == 0x2800 else (r[lo3], r[mid3])
            z, c, n = a == b, a >= b, bool((a - b) >> 31 & 1)
        elif top5 in (0x3000, 0x3800):
            r[w >> 8 & 7] = (r[w >> 8 & 7] + (w & 255 if top5 == 0x3000 else -(w & 255))) & 0xFFFFFFFF
        elif top5 == 0x0000:
            r[lo3] = r[mid3] << (w >> 6 & 31) & 0xFFFFFFFF
        elif top5 == 0x0800:
            r[lo3] = r[mid3] >> ((w >> 6 & 31) or 32)
        elif (w & 0xFC00) == 0x1C00:
            r[lo3] = (r[mid3] + (w >> 6 & 7) * (-1 if w & 0x200 else 1)) & 0xFFFFFFFF
        elif (w & 0xFC00) == 0x1800:
            r[lo3] = (r[mid3] + r[w >> 6 & 7] * (-1 if w & 0x200 else 1)) & 0xFFFFFFFF
        elif (w & 0xFF00) == 0x4600:
            r[w >> 4 & 8 | lo3] = r[w >> 3 & 15]
        elif (w & 0xFFC0) == 0x4000:
            r[lo3] &= r[mid3]
            z = not r[lo3]
        elif (w & 0xF000) == 0xD000 and (w >> 8 & 15) < 14:
            k = w >> 8 & 15
            if [z, not z, c, not c, n, not n, False, True, c and not z, not c or z, not n, n, not z and not n, z or n][k]:
                nxt = pc + 4 + 2 * ((w & 255) - (256 if w & 128 else 0))
        elif top5 == 0xE000:
            nxt = pc + 4 + 2 * ((w & 0x7FF) - (0x800 if w & 0x400 else 0))
        elif (w & 0xFE00) == 0xB400:
            if w & 0x100:
                stack.append(r[14])
            stack += [r[i] for i in range(7, -1, -1) if w >> i & 1]
        elif (w & 0xFE00) == 0xBC00:
            for i in range(8):
                if w >> i & 1:
                    if not stack:
                        return None
                    r[i] = stack.pop()
            if w & 0x100:
                t = stack.pop() if stack else 0xDEAD
                if t == 0xDEAD:
                    return r[0]
                nxt = (t & ~1) - 0x08000000
        elif (w & 0xFF87) == 0x4700:
            t = r[w >> 3 & 15]
            if t == 0xDEAD:
                return r[0]
            nxt = (t & ~1) - 0x08000000
        elif top5 == 0x4800:
            lit = (pc + 4 & ~3) + (w & 255) * 4
            if lit + 4 > len(rom):
                return None
            r[w >> 8 & 7] = struct.unpack_from("<I", rom, lit)[0]
        elif top5 == 0xF000:
            w2 = rom[pc + 2] | rom[pc + 3] << 8
            t = ((w & 0x7FF) << 11 | w2 & 0x7FF) << 1
            r[14] = 0x08000000 + pc + 5
            nxt = pc + 4 + t - (1 << 23 if t & 1 << 22 else 0)
        elif top5 in (0x8000, 0x6000) and stores is not None:
            stores.append((r[mid3] + (w >> 6 & 31) * (2 if top5 == 0x8000 else 4), r[lo3] & (0xFFFF if top5 == 0x8000 else 0xFFFFFFFF)))
        elif top5 == 0x7800:
            a = r[mid3] + (w >> 6 & 31) - 0x08000000
            if not 0 <= a < len(rom):
                return None
            r[lo3] = rom[a]
        else:
            return None
        pc = nxt
    return None


def accepted(rom: bytes, name: str) -> set[int]:
    """The ids a FireRed 1.0 behaviour check says yes to in this ROM (empty when its code cannot be run)."""
    pc = CHECKS["predicates"].get(name)
    return set() if pc is None else {v for v in range(256) if run_check(rom, pc, v)}


def _hook_target(data: bytes, lo: int, hi: int) -> list[int]:
    """Targets of `ldr rN,[pc]; bx rN` jumps inside [lo, hi)."""
    out = []
    for o in range(lo, hi, 2):
        w, w2 = struct.unpack_from("<HH", data, o)
        if (w & 0xF800) == 0x4800 and w2 == 0x4700 | (w >> 8 & 7) << 3:
            v = struct.unpack_from("<I", data, (o + 4 & ~3) + (w & 255) * 4)[0]
            if v & 1 and v >> 24 in (8, 9):
                out.append((v & ~1) - 0x08000000)
    return out


def _tested_with_behavior(data: bytes, value: int) -> bool:
    """Whether new code reads a tile's behaviour and compares it with `value`."""
    lit, cmp_ = struct.pack("<I", GET_BEHAVIOR), bytes([value])
    o = data.find(lit, 0x760000)
    while o >= 0:
        lo = max(0x760000, o - 0x400)
        for k in range(lo & ~1, o, 2):
            if data[k] == value and data[k + 1] & 0xF8 == 0x28:
                return True
        o = data.find(lit, o + 4)
    return False


def tile_scripts(data: bytes) -> dict[int, int]:
    """CFRU's talk-to-a-tile table: {behaviour: script offset} for the ids past FireRed's own."""
    at = data.find(TILE_SCRIPTS, 0x760000)
    while at >= 0:
        table = at - 4 * 0x81
        ref = data.find(struct.pack("<I", 0x08000000 + table), 0x760000)
        while ref >= 0:
            if ref % 4 == 0:
                limits = [data[k] for k in range(ref - 0x200, ref, 2) if data[k + 1] & 0xF8 == 0x28 and 0xA3 <= data[k] < 0xD0]
                if limits:
                    out = {}
                    for b in range(0xA4, max(limits) + 1):
                        v = struct.unpack_from("<I", data, table + 4 * b)[0]
                        if v >> 24 in (8, 9) and v - 0x08000000 < len(data):
                            out[b] = v - 0x08000000
                    return out
            ref = data.find(struct.pack("<I", 0x08000000 + table), ref + 1)
        at = data.find(TILE_SCRIPTS, at + 1)
    return {}


def analyse(rom: Rom, used: set[int]) -> dict:
    """What the ids `used` on the hack's maps mean. {"map": {id: constant name}, "scripts": {id: ...}, "unknown": [...]}"""
    data = rom.data
    rev0 = rom.game_code == "BPRE" and rom.revision == 0
    names: dict[int, str] = {}
    msgs: dict[int, tuple[str, int]] = {}
    unknown: list[int] = []
    live = set(LIVE_UNNAMED)
    if rev0:
        jumps = {d: accepted(data, f) for d, f in JUMPS.items()}
        for f in CHECKS["predicates"]:
            hit = accepted(data, f)
            if len(hit) < 200:   # a check that says yes to nearly everything is a "not X"
                live |= hit
        for b in set().union(*jumps.values()) - VANILLA_JUMPS:
            dirs = {d for d, ids in jumps.items() if b in ids}
            if dirs == {"EAST", "WEST"}:
                names[b] = "MB_UPC_JUMP_EAST_WEST"
            elif dirs == {"NORTH", "SOUTH"}:
                names[b] = "MB_UPC_JUMP_NORTH_SOUTH"
            elif len(dirs) == 4:
                names[b] = "MB_UPC_JUMP_ANY"
            elif len(dirs) == 1:
                names[b] = "MB_JUMP_" + dirs.pop()
        if any(b"\x7f\x28" in data[t:t + 0x60] for t in _hook_target(data, GET_LEDGE, GET_LEDGE + 0x50)):
            names.setdefault(0x7F, "MB_UPC_JUMP_ANY")
    if STAIR_CODE.search(data, 0x760000):
        names.update({b: f"MB_UPC_STAIRS_{b:02X}" for b in STAIRS})
    scripts = tile_scripts(data)
    if scripts:                                                  # CFRU: the ids its config gives these walls
        if 0xA5 not in scripts and _tested_with_behavior(data, 0xA5):
            names[0xA5] = "MB_ROCK_CLIMB"
        if 0xA6 not in scripts and _tested_with_behavior(data, 0xA6):
            names[0xA6] = "MB_UPC_LAVA"
        for b, o in scripts.items():
            kind = _tile_script(rom, o)
            if kind:
                names[b] = "MB_UPC_LADDER" if kind[0] == "ladder" else f"MB_UPC_TILE_{b:02X}"
                if kind[0] == "message":
                    msgs[b] = kind[1:]
    out: dict[int, str] = {}
    for b in sorted({u & 0xFF for u in used}):
        if b in names:
            out[b] = names[b]
        elif b not in NAMED and b not in live:
            out[b] = "MB_NORMAL"
            if b in scripts or _tested_with_behavior(data, b):
                unknown.append(b)
    return {"map": out, "messages": {b: m for b, m in msgs.items() if b in out}, "unknown": unknown}


def _tile_script(rom: Rom, off: int) -> tuple | None:
    """("message", std, text offset) for a script that only shows a message, ("ladder",) for CFRU's climbable ladder, else None."""
    from . import scripts as scr
    try:
        cmds, _ = scr.decode_script(rom, off, scr.defs_for(rom))
    except (scr.ScriptError, struct.error):
        return None
    kinds = [c["name"] for c in cmds]
    if kinds[:3] == ["loadword", "callstd", "end"]:
        return ("message", list(cmds[1]["args"].values())[0], rom.off(cmds[0]["args"]["value"]))
    if kinds[:5] == ["special", "compare_var_to_value", "goto_if", "compare_var_to_value", "goto_if"] and "applymovement" in kinds \
            and kinds.count("callnative") >= 2 and 0x01AA in cmds[0]["args"].values():
        return ("ladder",)
    return None


def _sub(path: Path, old: str, new: str) -> bool:
    t = path.read_text()
    if old not in t:
        return False
    path.write_text(t.replace(old, new, 1))
    return True


def install(tree: Path, found: dict) -> tuple[dict[int, int], dict]:
    """Add the new behaviours to the tree. Returns ({FireRed id: expansion id}, report)."""
    tree = Path(tree)
    hdr = tree / "include/constants/metatile_behaviors.h"
    if not hdr.exists():
        return {}, {}
    names = found["map"]
    new = sorted({n for n in names.values() if n.startswith("MB_UPC_")})
    t = hdr.read_text()
    order = re.findall(r"^\s+(\w+),", t[t.index("enum"):], re.M)
    room = 254 - len(order)
    dropped = new[max(room, 0):]
    new = [n for n in new[:max(room, 0)] if n not in order]
    if new:
        t = t.replace("    NUM_METATILE_BEHAVIORS\n", "".join(f"    {n}, // UPC: added by the hack\n" for n in new) + "    NUM_METATILE_BEHAVIORS\n", 1)
        hdr.write_text(t)
        order += new
    ids = {n: i for i, n in enumerate(order)}
    table = {b: ids.get(n, 0) for b, n in names.items()}
    rep: dict = {"behaviours": {f"0x{b:02X}": n for b, n in names.items()}, "failed": []}
    if dropped:
        rep["no_room"] = dropped
    have = {n for n in order if n.startswith("MB_UPC_")}
    mb, ev, fc = (tree / "src" / f for f in ("metatile_behavior.c", "event_object_movement.c", "field_control_avatar.c"))

    def patch(label: str, ok: bool) -> None:
        if not ok:
            rep["failed"].append(label)

    if new:
        rows = "".join(f"    [{n}] = TILE_FLAG_UNUSED{' | TILE_FLAG_SURFABLE' if n == 'MB_UPC_LAVA' else ''},\n" for n in new)
        patch("tile flags", _sub(mb, "sTileBitAttributes[NUM_METATILE_BEHAVIORS] =\n{\n", "sTileBitAttributes[NUM_METATILE_BEHAVIORS] =\n{\n" + rows))
    if "MB_UPC_LAVA" in new:
        patch("lava", _sub(mb, "    if (metatileBehavior == MB_POND_WATER\n     || metatileBehavior == MB_OCEAN_WATER\n     || metatileBehavior == MB_INTERIOR_DEEP_WATER",
                           "    if (metatileBehavior == MB_UPC_LAVA\n     || metatileBehavior == MB_POND_WATER\n     || metatileBehavior == MB_OCEAN_WATER\n     || metatileBehavior == MB_INTERIOR_DEEP_WATER"))
    for name, dirs in (("MB_UPC_JUMP_EAST_WEST", ("EAST", "WEST")), ("MB_UPC_JUMP_NORTH_SOUTH", ("NORTH", "SOUTH"))):
        if name in new:
            for d in dirs:
                patch(f"{name} {d}", _sub(mb, f"    if (metatileBehavior == MB_JUMP_{d})", f"    if (metatileBehavior == MB_JUMP_{d} || metatileBehavior == {name})"))
    if "MB_UPC_JUMP_ANY" in new:
        patch("ledge from every side", _sub(ev, "    if (ledgeBehaviorFuncs[index](behavior) == TRUE)", "    if (ledgeBehaviorFuncs[index](behavior) == TRUE || behavior == MB_UPC_JUMP_ANY)"))
    if any(n.startswith("MB_UPC_STAIRS_") for n in new):
        patch("sideways stairs", _stairs(ev, have))
    if "MB_ROCK_CLIMB" in names.values():
        p = tree / "include/config/overworld.h"
        n, k = re.subn(r"(#define OW_ROCK_CLIMB_FIELD_MOVE\s+)FALSE", r"\1TRUE", p.read_text(), count=1)
        p.write_text(n)
        patch("rock climb", bool(k) or "OW_ROCK_CLIMB_FIELD_MOVE        TRUE" in n)
    if "MB_UPC_LADDER" in have or found.get("scripts_src"):
        patch("tile scripts", _tile_script_code(tree, fc, found.get("scripts_src") or {}, have))
    if not rep["failed"]:
        del rep["failed"]
    if found["unknown"]:
        rep["behaviour_not_carried"] = [f"0x{b:02X}" for b in found["unknown"]]
    return table, rep


def furniture(tree: Path, dry_run: bool = False) -> int:
    """Shelves and bins say FireRed's words: the expansion has those scripts, but its field code runs Emerald's."""
    f = Path(tree) / "src/field_control_avatar.c"
    if not f.exists():
        return 0
    t, n = f.read_text(), 0
    for theirs, ours in (("EventScript_BookShelf", "EventScript_Bookshelf"), ("EventScript_ShopShelf", "EventScript_PokeMartShelf"),
                         ("EventScript_EmptyTrashCan", "EventScript_TrashBin")):
        t, k = re.subn(rf"return {theirs};", f"return IS_FRLG ? {ours} : {theirs};", t)
        n += k
    if n and "extern const u8 EventScript_Bookshelf[];" not in t:
        i = t.index("\n\n", t.rindex("#include")) + 1
        t = t[:i] + "\nextern const u8 EventScript_Bookshelf[];\nextern const u8 EventScript_PokeMartShelf[];\n" + t[i:]
    if n and not dry_run:
        f.write_text(t)
    return n


def _stairs(ev: Path, have: set[str]) -> bool:
    cases = ""
    for b, (west, east) in STAIRS.items():
        n = f"MB_UPC_STAIRS_{b:02X}"
        if n in have:
            cases += f"    case {n}:\n        return dir == DIR_WEST ? {west or 'DIR_NONE'} : {east or 'DIR_NONE'};\n"
    helper = ("// UPC: the hack's sideways stairs. The tile the player stands on turns a step west or east into a diagonal one.\n"
              "static enum Direction UpcStairsDirection(struct ObjectEvent *objectEvent, u8 behavior, enum Direction dir)\n{\n"
              "    if (!objectEvent->isPlayer || (dir != DIR_WEST && dir != DIR_EAST))\n        return DIR_NONE;\n"
              "    switch (behavior)\n    {\n" + cases + "    }\n    return DIR_NONE;\n}\n\n")
    sig = "enum Collision GetCollisionAtCoords(struct ObjectEvent *objectEvent, s16 x, s16 y, enum Direction dir)\n{"
    t = ev.read_text()
    i = t.find(sig)
    mark = "    //sideways stairs checks\n"
    j = t.find(mark, i)
    if i < 0 or j < 0:
        return False
    use = ("    {\n        enum Direction stairs = UpcStairsDirection(objectEvent, currentBehavior, dir);\n"
           "        if (stairs != DIR_NONE)\n        {\n"
           "            x = objectEvent->currentCoords.x;\n            y = objectEvent->currentCoords.y;\n"
           "            MoveCoords(stairs, &x, &y);\n"
           "            collision = GetVanillaCollision(objectEvent, x, y, dir);\n"
           "            if (collision == COLLISION_NONE)\n                objectEvent->directionOverwrite = stairs;\n"
           "            return collision;\n        }\n    }\n\n")
    ev.write_text(t[:i] + helper + t[i:j] + use + t[j:])
    return True


LADDER = """
@ UPC: CFRU's climbable ladder. The player walks on while the next tile is still a ladder, then one step off it.
UPC_EventScript_Ladder::
	lockall
	callnative UpcLadderStep
	compare VAR_RESULT, 0
	goto_if_eq UPC_EventScript_LadderSide
UPC_EventScript_LadderLoop:
	compare VAR_FACING, DIR_NORTH
	call_if_eq UPC_EventScript_LadderUp
	compare VAR_FACING, DIR_SOUTH
	call_if_eq UPC_EventScript_LadderDown
	callnative UpcLadderStep
	compare VAR_RESULT, 2
	goto_if_eq UPC_EventScript_LadderLoop
	compare VAR_FACING, DIR_NORTH
	call_if_eq UPC_EventScript_LadderUp
	compare VAR_FACING, DIR_SOUTH
	call_if_eq UPC_EventScript_LadderDown
	releaseall
	end

UPC_EventScript_LadderUp:
	applymovement LOCALID_PLAYER, UPC_Movement_LadderUp
	waitmovement 0
	return

UPC_EventScript_LadderDown:
	applymovement LOCALID_PLAYER, UPC_Movement_LadderDown
	waitmovement 0
	return

UPC_EventScript_LadderSide:
	releaseall
	end

UPC_Movement_LadderUp:
	walk_slow_up
	step_end

UPC_Movement_LadderDown:
	walk_slow_down
	step_end
"""
LADDER_C = """
// UPC: VAR_RESULT = 0 facing the ladder from the side, 2 while the next tile is a ladder, 1 at its end
void UpcLadderStep(void)
{
    s16 x, y;

    gSpecialVar_Facing = GetPlayerFacingDirection();
    if (gSpecialVar_Facing != DIR_NORTH && gSpecialVar_Facing != DIR_SOUTH)
    {
        gSpecialVar_Result = 0;
        return;
    }
    GetXYCoordsOneStepInFrontOfPlayer(&x, &y);
    gSpecialVar_Result = MapGridGetMetatileBehaviorAt(x, y) == MB_UPC_LADDER ? 2 : 1;
}
"""


def _tile_script_code(tree: Path, fc: Path, msgs: dict[int, str], have: set[str]) -> bool:
    cases, externs, inc = "", "", "@ generated by upc.export_behaviors: scripts run by talking to one of the hack's tiles\n"
    if "MB_UPC_LADDER" in have:
        cases += "    case MB_UPC_LADDER:\n        return UPC_EventScript_Ladder;\n"
        externs += "extern const u8 UPC_EventScript_Ladder[];\n"
        inc += LADDER
    for b, body in sorted(msgs.items()):
        n = f"MB_UPC_TILE_{b:02X}"
        if n in have:
            cases += f"    case {n}:\n        return UPC_EventScript_Tile{b:02X};\n"
            externs += f"extern const u8 UPC_EventScript_Tile{b:02X}[];\n"
            inc += body
    if not cases:
        return True
    t = fc.read_text()
    sig = "static const u8 *GetInteractedMetatileScript(struct MapPosition *position, u8 metatileBehavior, enum Direction direction)\n{\n    s8 elevation;\n"
    ev = tree / "data/event_scripts.s"
    if sig not in t:
        return False
    if "UPC_EventScript_Ladder" in t or "UPC_EventScript_Tile" in t:
        return True
    code = externs + (LADDER_C if "MB_UPC_LADDER" in have else "") + "\n"
    t = t.replace(sig, code + sig + "\n    switch (metatileBehavior) // UPC: the hack's own tiles\n    {\n" + cases + "    }\n", 1)
    for h in ("constants/metatile_behaviors.h",):
        if f'#include "{h}"' not in t:
            t = t.replace('#include "global.h"\n', f'#include "global.h"\n#include "{h}"\n', 1)
    fc.write_text(t)
    (tree / "data/scripts/upc_tiles.inc").write_text(inc)
    e = ev.read_text()
    if "upc_tiles.inc" not in e:
        ev.write_text(e.rstrip("\n") + '\n\n\t.include "data/scripts/upc_tiles.inc"\n')
    return True


STD = {2: "MSGBOX_NPC", 3: "MSGBOX_SIGN", 4: "MSGBOX_DEFAULT"}


def used_behaviours(rom: Rom, tiles: list[tuple[dict, dict]]) -> set[int]:
    """The behaviour ids (9 bits) of every metatile the exported layouts place."""
    from .export_tilesets import PRIMARY_METATILES, read_tileset
    attrs: dict[int, int | None] = {}
    out: set[int] = set()
    for lay, _ in tiles:
        w, h, o = lay["width"], lay["height"], lay.get("blockdata_offset")
        if o is None or w * h > 0x8000 or o + 2 * w * h > rom.size:
            continue
        ids = {v & 0x3FF for v in struct.unpack_from(f"<{w * h}H", rom.data, o)}
        for i in ids:
            sec = i >= PRIMARY_METATILES
            off = lay.get("secondary_tileset_offset" if sec else "primary_tileset_offset")
            if off is None:
                continue
            if off not in attrs:
                t = read_tileset(rom, off)
                attrs[off] = t["attributes"] if t else None
            a = attrs[off]
            if a is not None:
                p = a + 4 * (i - PRIMARY_METATILES if sec else i)
                if p + 4 <= rom.size:
                    out.add(rom.u32(p) & 0x1FF)
    return out


def apply(rom: Rom, tree: Path, tiles: list[tuple[dict, dict]], base_map: dict) -> tuple[dict, dict]:
    """(full 9-bit id table for remap_attributes, report)"""
    used = used_behaviours(rom, tiles)
    found = analyse(rom, used)
    src = {}
    for b, (std, off) in found["messages"].items():
        body = _text.to_source(rom.data[off:rom.data.find(b"\xff", off) + 1])[0]
        src[b] = (f"\nUPC_EventScript_Tile{b:02X}::\n\tmsgbox UPC_Text_Tile{b:02X}, {STD.get(std, 'MSGBOX_SIGN')}\n\tend\n\n"
                  f"UPC_Text_Tile{b:02X}:\n\t.string \"{body}$\"\n")
    found["scripts_src"] = src
    table, rep = install(tree, found)
    full = dict(base_map)
    for v in range(512):
        lo = v & 0xFF
        if lo in table:
            full[str(v)] = table[lo]
        elif lo not in NAMED and lo not in LIVE_UNNAMED and lo not in used:
            full[str(v)] = 0
        elif v > 0xFF:
            full[str(v)] = base_map.get(str(lo), lo)     # the engine reads the id as a byte
    return full, rep
