"""Translate decoded FireRed scripts into Emerald-expansion (FRLG mode) macro text.

Rules are small because the two engines share almost every script command. The tables
below come from comparing the decomps (docs/SCRIPT_COMMANDS.md) and from diffing
pokefirered's map scripts against the expansion's own *_Frlg ports. Anything not
covered is reported as an issue, never guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import re
from . import native, relink, script_code
from .rom import Rom
import json as _json
from pathlib import Path as _Path

_TRAINER_NAMES = _json.loads((_Path(__file__).parent / "data" / "frlg_tables.json").read_text())["trainers"]
_MAP_NAMES = {k: v.get("exp_const") or v["const"] for k, v in _json.loads((_Path(__file__).parent / "data" / "frlg_maps.json").read_text())["maps"].items()}


UNMAPPED_MAP_REFS: set[tuple[int, int]] = set()
# CFRU hacks hook FireRed's ListMenu special to show their own lists (VAR_0x8000 picks one of up to 32): list -> text
# pointers, read from the ROM; the lists a script uses get labels UpcList_<list>_<i> in the shared script file
CFRU_LISTS: dict[int, list[int]] = {}
CFRU_LISTS_USED: set[int] = set()
CFRU_LISTS_MADE: dict[int, list[int]] = {}


def _cfru_lists(rom) -> dict[int, list[int]] | None:
    """The hack's ListMenu lists, if FireRed's ListMenu carries CFRU's hook. The second hook (at 0x080CB94C, `ldr r0;
    bx r0`) starts with a `bl` to the routine that counts a list: `ldr r3, =gSpecialVar_0x8000 ... ldr r3, =table`,
    where the table has 8-byte entries {const u8 **labels; u8 count}."""
    import struct
    data = getattr(rom, "data", b"")
    if CFRU_LISTS or len(data) < 0xCB954 or data[0xCB94C:0xCB950] != bytes.fromhex("00480047"):
        return CFRU_LISTS or None
    hook = (struct.unpack_from("<I", data, 0xCB950)[0] & ~1) - 0x08000000
    if not 0 <= hook < len(data) - 8:
        return None
    hi, lo = struct.unpack_from("<HH", data, hook)
    if hi >> 11 != 0b11110 or lo >> 11 != 0b11111:
        return None
    off = ((hi & 0x7FF) << 12 | (lo & 0x7FF) << 1)
    if off & 0x400000:
        off -= 0x800000
    count_fn = hook + 4 + off
    lits = []
    for k in range(0, 16, 2):
        h = struct.unpack_from("<H", data, count_fn + k)[0]
        if h >> 11 == 0b01001:
            lit = ((count_fn + k + 4) & ~3) + (h & 0xFF) * 4
            lits.append(struct.unpack_from("<I", data, lit)[0])
    if len(lits) < 2 or lits[0] != 0x020370B8:
        return None
    table = lits[1] - 0x08000000
    for n in range(32):
        ptr, count = struct.unpack_from("<IB", data, table + 8 * n)
        if not rom.is_ptr(ptr) or not 0 < count <= 64:
            continue
        labels = [struct.unpack_from("<I", data, ptr - 0x08000000 + 4 * i)[0] for i in range(count)]
        if all(rom.is_ptr(x) for x in labels):
            CFRU_LISTS[n] = labels
        elif all(rom.is_ptr(x) or 0x02000000 <= x < 0x02040000 for x in labels):
            CFRU_LISTS_MADE[n] = labels          # with words the game puts together
    return CFRU_LISTS or None
VALID_MAPS: set[str] | None = None  # the map constants the target tree defines; None = trust the FireRed names


FIELD_MOVES = {"FIELD_MOVE_" + n for n in (
    "CUT FLASH ROCK_SMASH STRENGTH SURF FLY DIVE WATERFALL TELEPORT DIG SECRET_POWER MILK_DRINK SOFT_BOILED SWEET_SCENT "
    "ROCK_CLIMB DEFOG").split()}

# FireRed read the x and y of these two and ignored them (it only redraws or removes the box that showcoinsbox placed)
UNUSED_IN_FIRERED = {"hidecoinsbox", "updatecoinsbox"}
WAITS_ITSELF = {"CreatePCMenu", "HallOfFamePCBeginFade"}
IGNORED_SPECIALS = {"NullFieldSpecial", "SetHelpContextForMap", "Script_SetHelpContext", "BackupHelpContext", "RestoreHelpContext", "SetUsedPkmnCenterQuestLogEvent"}


def _map_ref(group: int, num: int) -> str:
    """The expansion renumbers its FRLG map groups, so refer to maps by constant, not by FireRed's group and number."""
    if group == 0x7F and num == 0x7F:
        return "MAP_DYNAMIC"
    name = _MAP_NAMES.get(f"{group}.{num}")
    if name and (VALID_MAPS is None or name in VALID_MAPS):
        return name
    # a map the expansion does not have (a hack's own): a named placeholder that compiles and is listed for the exporter's report
    ref = f"MAP_UPC_UNMAPPED_{group}_{num}"
    UNMAPPED_MAP_REFS.add((group, num))
    return ref
from .scripts import TRAINER_BATTLE_TYPES, load_defs

# FireRed command -> expansion macro of the same job (same opcode, compatible layout).
RENAMES = {
    "setmonmodernfatefulencounter": "setmodernfatefulencounter",
    "checkmonmodernfatefulencounter": "checkmodernfatefulencounter",
    "comparestat": "comparehiddenvar",
}

# Arguments that exist in FireRed but not in the expansion. Dropping a non-zero value
# changes behaviour, so that is reported.
DROP_ARGS = {
    "addmoney": ["disable"], "removemoney": ["disable"], "checkmoney": ["disable"],
    "showmoneybox": ["disable"],
    "hidecoinsbox": ["x", "y"], "updatecoinsbox": ["x", "y"],
}

# Script variables a trainer id may name (0x8000 and up are the scratch variables, 0x800D is VAR_RESULT).
TRAINER_VARS = set(range(0x8000, 0x8010))
FACILITY_TRAINERS = {919, 920, 921}   # Unbound: Tower Tycoon, multi partner, generated trainer


def _has_facility(rom) -> bool:
    """The ROM has Unbound's Battle Tower trainer picker in its special table."""
    if not hasattr(rom, "_upc_facility"):
        rom._upc_facility = any(native.special_helper(rom, i) == "UpcFacilityPickTrainer" for i in range(60, 120))
    return rom._upc_facility

# Commands whose last byte means "ignore": FireRed's own scrcmd.c skips the whole command when it is non-zero.
IGNORE_BYTE_COMMANDS = {"addmoney", "removemoney", "checkmoney", "showmoneybox"}

# Commands with no safe automatic translation.
UNSUPPORTED = {
    "checkpartymove": "FireRed checks a move id in the party; the expansion's opcode 0x7c is checkfieldmove (field move id + unlock flag). Needs a rewrite.",
}

WARP_COMMANDS = {"warp", "warpsilent", "warpdoor", "warphole", "warpteleport", "warpspinenter",
                 "setwarp", "setdynamicwarp", "setescapewarp", "setdivewarp", "setholewarp"}


class Specials:
    """FireRed special index -> name -> expansion name (FRLG ports are often renamed with Frlg)."""

    def __init__(self) -> None:
        import json
        from importlib import resources

        rd = lambda n: json.loads(resources.files("upc.data").joinpath(n).read_text())
        self.fr = rd("specials_firered.json")
        self.renames = rd("script_values.json").get("special_renames", {})
        em = rd("specials_expansion.json")
        self.em = set(em)
        self.em_norm = {}
        for n in em:
            self.em_norm.setdefault(n.replace("Frlg", "").replace("FRLG", ""), n)

    def load_tree(self, tree) -> None:
        """Use the specials the target tree really defines (feature packs add some)."""
        import re
        names = re.findall(r"^\s*def_special\s+(\w+)", (_Path(tree) / "data/specials.inc").read_text(), re.M)
        self.em = set(names)
        self.em_norm = {}
        for n in names:
            self.em_norm.setdefault(n.replace("Frlg", "").replace("FRLG", ""), n)

    def correct_from_rom(self, rom) -> int:
        """Name the specials from this ROM's own table, not FireRed 1.0's. Hacks move routines around: a slot the
        FireRed list calls NullFieldSpecial but the ROM points at real code is named by its helper signature, or
        UnnamedSpecial (an issue, not a silent no-op). Returns the number of names changed."""
        from collections import Counter
        data = getattr(rom, "data", b"")
        table = native._u32(data, native.SPECIAL_TABLE_LITERAL)
        if table >> 24 not in (8, 9):
            return 0
        base = table & 0x1FFFFFF
        addrs = [native._u32(data, base + 4 * i) for i in range(len(self.fr))]
        nulls = [i for i, n in enumerate(self.fr) if n == "NullFieldSpecial"]
        if not nulls:
            return 0
        null_addr = Counter(addrs[i] for i in nulls).most_common(1)[0][0]
        new, changed = list(self.fr), 0
        for i, n in enumerate(self.fr):
            if addrs[i] == null_addr:
                if n != "NullFieldSpecial":
                    new[i], changed = "NullFieldSpecial", changed + 1
            elif n == "NullFieldSpecial":
                new[i] = "NullFieldSpecial" if native.special_helper(rom, i) else "UnnamedSpecial"
                changed += 1
        self.fr = new
        return changed

    def fr_name(self, idx: int) -> str | None:
        return self.fr[idx] if 0 <= idx < len(self.fr) else None

    def to_expansion(self, name: str) -> str | None:
        if name == "NullFieldSpecial":
            return "NullFieldSpecial" if name in self.em else None
        if name in self.renames and self.renames[name] in self.em:
            return self.renames[name]
        if name in self.em:
            return name
        return self.em_norm.get(name)


specials = Specials()

# FireRed std script index -> name (parsed from both decomps' gStdScripts tables). The expansion inserted three
# entries before PUT_ITEM_AWAY, so a raw `callstd 8` would call the wrong script; names are emitted instead.
STD_NAMES = ["STD_OBTAIN_ITEM", "STD_FIND_ITEM", "MSGBOX_NPC", "MSGBOX_SIGN", "MSGBOX_DEFAULT", "MSGBOX_YESNO",
             "MSGBOX_AUTOCLOSE", "STD_OBTAIN_DECORATION", "STD_PUT_ITEM_AWAY", "STD_RECEIVED_ITEM"]
MSGBOX_STD = {2, 3, 4, 5, 6}
# map script table entry types (identical constants in both engines)
MAP_SCRIPT_TYPES = {1: "MAP_SCRIPT_ON_LOAD", 2: "MAP_SCRIPT_ON_FRAME_TABLE", 3: "MAP_SCRIPT_ON_TRANSITION",
                    4: "MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE", 5: "MAP_SCRIPT_ON_RESUME", 6: "MAP_SCRIPT_ON_DIVE_WARP",
                    7: "MAP_SCRIPT_ON_RETURN_TO_FIELD"}
COMPARE_NAMES = ["LESS_THAN", "EQUAL", "GREATER_THAN", "LESS_THAN_OR_EQUAL", "GREATER_THAN_OR_EQUAL", "NOT_EQUAL"]
TEXT_COLORS = {0: "NPC_TEXT_COLOR_MALE", 1: "NPC_TEXT_COLOR_FEMALE", 2: "NPC_TEXT_COLOR_MON", 3: "NPC_TEXT_COLOR_NEUTRAL",
               255: "NPC_TEXT_COLOR_DEFAULT"}
FLAG_CHECKS = {"checkflag", "checktrainerflag"}  # leave their result as TRUE/FALSE for the next conditional
COND_COMMANDS = {"call_if", "goto_if", "vcall_if", "vgoto_if", "callstd_if", "gotostd_if"}
# commands whose `localId` argument names an object of the current map
LOCALID_COMMANDS = {"applymovement", "addobject", "removeobject", "copyobjectxytoperm", "waitmovement",
                    "setobjectmovementtype", "turnobject", "setobjectxy", "setobjectxyperm"}
# trainerbattle pointer fields by type: text or script
_TB_KINDS = {0: ["text", "text"], 1: ["text", "text", "script"], 2: ["text", "text", "script"], 3: ["text"],
             4: ["text", "text", "text"], 5: ["text", "text"], 6: ["text", "text", "text", "script"],
             7: ["text", "text", "text"], 8: ["text", "text", "text", "script"], 9: ["text", "text"],
             10: ["text", "text"], 11: ["text"] * 6, 12: ["text"], 13: ["text", "text"], 14: ["text"] * 3, 15: ["text"], 16: ["text"] * 6}
_PTR_KIND = {"destination": "script", "text": "text", "movements": "movement", "products": "mart", "msg": "braille"}


def pointer_args(cmd: dict, rom: Rom) -> list[tuple[str, int, str]]:
    """(argument name, pointer value, kind) for every ROM pointer a decoded command carries.
    kind is script, text, braille, movement, mart or unknown."""
    name, a = cmd["name"], cmd["args"]
    out = []
    if name == "trainerbattle":
        for i, k in enumerate(_TB_KINDS[a["type"]]):
            f = f"pointer{i + 1}"
            if rom.is_ptr(a.get(f, 0)):
                out.append((f, a[f], k))
        return out
    for k, v in a.items():
        if not rom.is_ptr(v) or k in ("map_group", "map_num"):
            continue
        if name == "loadword" and k == "value":
            kind = "text"
        elif name == "braillemessage" and k == "text":
            kind = "braille"
        else:
            kind = _PTR_KIND.get(k, "unknown")
        out.append((k, v, kind))
    return out


class Ctx:
    """Resolves what a plain translation cannot know: labels for pointers, object local ids of the owning map,
    names for typed constants and the target tree's specials. All hooks are optional."""

    def __init__(self, label=None, localid=None, value=None, special_names=None):
        self.label, self.localid, self.value, self.special_names = label, localid, value, special_names
        self.cond_mode = "cmp"  # how a following call_if/goto_if reads its condition: after a flag check or a compare

# trainerbattle type -> (expansion macro, ordered FireRed fields, extra named args)
_TB = {
    0: ("trainerbattle_single", ["pointer1", "pointer2"], {}),
    1: ("trainerbattle_single", ["pointer1", "pointer2", "pointer3"], {"music": "FALSE"}),
    2: ("trainerbattle_single", ["pointer1", "pointer2", "pointer3"], {}),
    3: ("trainerbattle_no_intro", ["pointer1"], {}),
    4: ("trainerbattle_double", ["pointer1", "pointer2", "pointer3"], {}),
    5: ("trainerbattle_rematch", ["pointer1", "pointer2"], {}),
    6: ("trainerbattle_double", ["pointer1", "pointer2", "pointer3", "pointer4"], {}),
    7: ("trainerbattle_rematch_double", ["pointer1", "pointer2", "pointer3"], {}),
    8: ("trainerbattle_double", ["pointer1", "pointer2", "pointer3", "pointer4"], {"music": "FALSE"}),
    9: ("trainerbattle_earlyrival", ["pointer1", "pointer2"], {}),
    10: ("trainerbattle_no_intro", ["pointer1"], {}),
    12: ("trainerbattle_no_intro", ["pointer1"], {}),
}
# CFRU's own types with the expansion's full command: intro, defeat, cannot battle; double, goes on with the script after it (and so asks
# for no flag and turns to nobody), rematch. 7 is FireRed's double rematch: the expansion's macro for it forgets that it is a double
_TB_FULL = {7: (1, 2, 3, 1, 0, 1), 13: (1, 2, 0, 0, 0, 0), 14: (1, 2, 3, 1, 0, 0), 15: (0, 1, 0, 0, 1, 0), 11: (1, 3, 5, 1, 0, 0), 16: (1, 3, 5, 1, 0, 1)}


@dataclass
class Result:
    lines: list[str] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)

    def count(self, k: str) -> None:
        self.stats[k] = self.stats.get(k, 0) + 1


def _at_your_side(rom: Rom, a: dict, second_text: str | None) -> str:
    """What CFRU's battle types 10 and 12 set up before the battle, as its scripts do it for an ordinary battle (see partners.py)."""
    from . import export_cfru, partners
    flags, var = export_cfru.read_battle_flags(rom.data), partners.second_variable(rom)
    if var is None or "TAG_BATTLE" not in flags or "TWO_OPPONENTS" not in flags:
        return ""
    put = lambda v: "copyvar" if v >= 0x4000 else "setvar"
    out = f"\tsetflag {flags['TAG_BATTLE']:#x}\n\t{put(a['partner'])} {var + 1:#x}, {a['partner']}\n\tsetvar {var + 2:#x}, {a['back_pic']}\n"
    if "trainer_b" in a:
        out += f"\tsetflag {flags['TWO_OPPONENTS']:#x}\n\t{put(a['trainer_b'])} {var:#x}, {a['trainer_b']}\n"
        if second_text:
            out += f"\tloadword 0, {second_text}\n\tcallnative UpcSecondTrainerText\n"
    return out


def _fmt(rom: Rom, v: int) -> str:
    if rom.is_ptr(v):
        return f"L_{v:08X}"
    return str(v) if v < 10 else f"0x{v:X}"


def translate_command(rom: Rom, cmd: dict, em_macros: dict[str, list[str]], res: Result, ctx: Ctx | None = None) -> str | None:
    name, a, off = cmd["name"], cmd["args"], cmd["offset"]
    kinds = {k: kd for k, _, kd in pointer_args(cmd, rom)} if ctx and ctx.label else {}

    def fmt(k: str, v: int) -> str:
        if k in kinds:
            return ctx.label(v, kinds[k])
        if ctx and ctx.localid and k == "localId" and name in LOCALID_COMMANDS:
            return ctx.localid(v)
        if ctx and ctx.label and k == "condition" and name in COND_COMMANDS:
            if ctx.cond_mode == "flag" and v in (0, 1):
                return "TRUE" if v else "FALSE"
            if ctx.cond_mode == "cmp" and v < len(COMPARE_NAMES):
                return COMPARE_NAMES[v]
        if ctx and ctx.label and name == "textcolor" and k == "color" and v in TEXT_COLORS:
            return TEXT_COLORS[v]
        if ctx and ctx.value:
            r = ctx.value(name, k, v, a)
            if r is not None:
                return r
        return _fmt(rom, v)

    def issue(kind: str, msg: str) -> None:
        res.issues.append({"offset": off, "command": name, "kind": kind, "message": msg})

    if name in ("pokemartdecoration", "pokemartdecoration2") and getattr(rom, "game_code", "").startswith("BPR"):
        # FireRed has no decorations: its command opens an ordinary shop, and the list holds items. The expansion's reads
        # decoration numbers, and crashed.
        res.count("shop")
        return f"\tpokemart {fmt(*next(iter(a.items())))}"
    if name == "checkpartymove":
        mv = fmt(*next(iter(a.items()))) if a else ""
        if mv.startswith("MOVE_"):
            res.count("checkpartymove")
            fm = "FIELD_MOVE_" + mv[5:]
            if fm in FIELD_MOVES:   # an HM or other field move: the expansion's own opcode does this
                return f"\tcheckfieldmove {fm}"
            # any other move: a small special the export installs (UPC_NEEDS_CHECKPARTYMOVE), same result as FireRed's command
            return f"\tsetvar VAR_0x8004, {mv}\n\tspecial UpcCheckPartyMove"
    if name in UNSUPPORTED:
        issue("unsupported", UNSUPPORTED[name])
        res.count("unsupported")
        return f"\t@ UNSUPPORTED {name} " + ", ".join(fmt(k, v) for k, v in a.items())

    if name == "trainerbattle":
        t = a["type"]
        mac, fields, extra = _TB.get(t, (None, [], {}))
        if a["local_id"] and t != 9 and a["local_id"] > 255:
            res.count("trainerbattle_flag_id")   # no object event has an id this large: the hack uses the field for its own purpose
        elif a["local_id"] and t != 9:
            issue("lossy", f"local_id {a['local_id']} has no direct meaning in the expansion's trainerbattle")
        # The expansion's FRLG trainer ids differ from FireRed's (it drops the 88 RS dummy trainers and more), so
        # emit the constant name; numbers would point at the wrong trainer.
        tname = _TRAINER_NAMES.get(str(a["trainer"]))
        pre = ""
        if tname is None and a["trainer"] in TRAINER_VARS:
            # the hack takes the trainer from a variable; the expansion's command wants a constant, so a small special
            # (installed by the export, with a one-line hook in battle_setup.c) swaps it in just before the battle
            pre = f"\tsetvar VAR_0x8007, {a['trainer']}\n\tspecial UpcTrainerFromVar\n"
            tname = "TRAINER_NONE"
            res.count("trainer_from_var")
        if tname is None and a["trainer"] in FACILITY_TRAINERS and rom is not None and _has_facility(rom):
            # Unbound's generated Battle Tower trainers: the expansion's Battle Frontier builds the trainer and team
            # (picked by UpcFacilityPickTrainer); VAR_RESULT is 1 if the player lost, as after trainerbattle_earlyrival
            res.count("facility_battle")
            # 919 (Tower Tycoon) too: the expansion's Frontier Brain data is Emerald's and shows wrong names and
            # pictures in FRLG mode, so the Tycoon is a generated trainer picked when the scene starts
            return "\tspecial UpcFacilityBattle\n\twaitstate\n\tspecialvar VAR_RESULT, UpcFacilityLost"
        if tname is None:
            issue("unmapped", f"trainer id {a['trainer']} has no known constant")
        if t in _TB_FULL:
            res.count("trainerbattle")
            if t > 9:
                res.count(f"cfru_battle_{t}")
            intro, lose, cannot, double, on, again = _TB_FULL[t]
            tx = lambda i: fmt(f"pointer{i}", a[f"pointer{i}"]) if i and rom.is_ptr(a.get(f"pointer{i}", 0)) else "NULL"
            yes = lambda v: "TRUE" if v else "FALSE"
            who = lambda k: ctx.localid(a[k]) if ctx and ctx.localid and a.get(k) else str(a.get(k, 0))
            second = ["LOCALID_NONE", "TRAINER_NONE", "NULL", "NULL"]
            if "trainer_b" in a:
                b = _TRAINER_NAMES.get(str(a["trainer_b"]))
                if b is None:
                    issue("unmapped", f"trainer id {a['trainer_b']} has no known constant")
                second = [who("object_b"), b or str(a["trainer_b"]), tx(2), tx(4)]
            return pre + "\ttrainerbattle " + ", ".join(
                [who("object_a") if "object_a" in a else "LOCALID_NONE", tname or str(a["trainer"]), tx(intro), tx(lose), "NULL", *second, "NULL", "NULL", tx(cannot),
                 yes(double), "TRUE", "FALSE", yes(again), yes(on), yes(not on), "FALSE", yes(on), "0x80" if t > 9 else "0"])
        if t in (10, 12):
            pre = _at_your_side(rom, a, fmt("pointer2", a["pointer2"]) if t == 10 and rom.is_ptr(a["pointer2"]) else None) + pre
            res.count(f"cfru_battle_{t}")
        args = [tname or str(a["trainer"])]
        if t == 9:
            args.append(_fmt(rom, a["local_id"]))
        args += [fmt(f, a[f]) for f in fields]
        for k, v in extra.items():
            # trainerbattle_single/double take (.., event_script, music); pad event_script
            if k == "music" and len(args) == (4 if mac == "trainerbattle_single" else 5) - 1:
                args.append("NULL")
            args.append(v)
        res.count("trainerbattle")
        return pre + f"\t{mac} " + ", ".join(args)

    target = RENAMES.get(name, name)
    params = em_macros.get(target)
    if params is None and name.endswith("at") and name[:-2] in em_macros:
        target = name[:-2]  # applymovementat etc. are the base macro with a map argument
        params = em_macros[target]
    if params is None:
        issue("missing", f"no expansion macro named {target!r}")
        res.count("missing")
        return f"\t@ MISSING {name}"

    if name in IGNORE_BYTE_COMMANDS and a.get("disable"):
        # FireRed reads this byte as "ignore": when it is non-zero the command does nothing at all.
        res.count("noop")
        return f"\t@ UPC: {name} skipped, its ignore byte is {a['disable']} so FireRed does nothing"

    drop = set(DROP_ARGS.get(name, []))
    items = [(k, v) for k, v in a.items() if k not in drop]
    for k, v in a.items():
        if k in drop and v and name not in UNUSED_IN_FIRERED:
            issue("lossy", f"argument {k}={v} is dropped by the expansion")
            res.count("lossy")

    out_args: list[str] = []
    trailer = ""
    if name in WARP_COMMANDS and {"map_group", "map_num", "warp_id", "x", "y"} <= {k for k, _ in items}:
        d = dict(items)
        mapv = _map_ref(d["map_group"], d["map_num"])
        wid, x, y = d["warp_id"], d["x"], d["y"]
        dummy_xy = x == 0xFFFF and y == 0xFFFF
        if dummy_xy and wid == 0xFF:
            out_args = [mapv]
        elif dummy_xy:
            out_args = [mapv, str(wid)]
        elif wid == 0xFF:
            out_args = [mapv, str(x), str(y)]
        else:
            out_args = [mapv, str(wid), str(x), str(y)]
    else:
        i = 0
        while i < len(items):
            k, v = items[i]
            if k == "map_group" and i + 1 < len(items) and items[i + 1][0] == "map_num":
                out_args.append(_map_ref(v, items[i + 1][1]))
                i += 2
                continue
            if k == "special_id":
                nm = specials.fr_name(v)
                em_name = specials.to_expansion(nm) if nm else None
                if nm is None and name in ("special", "specialvar"):
                    # an id past the end of FireRed's special table is not a real call: data read as a command
                    res.count("special_out_of_range")
                    return f"\tnop @ special id {v} does not exist (data read as a command)"
                if nm == "GetPlayerXY" and name == "special" and em_name is None:
                    res.count("special_as_command")
                    return "\tgetplayerxy VAR_0x8004, VAR_0x8005"
                if nm == "NullFieldSpecial" and native.special_helper(rom, v) == "UPC_DYN_MULTI" and name == "special":
                    res.count("dyn_multichoice_option")
                    return "\t@upc-dynmulti"   # joined with its setvar/loadword by _dynamic_multichoice
                if (nm in ("NullFieldSpecial", "UnnamedSpecial") or v in script_code.CFRU_SPECIALS) and (helper := native.special_helper(rom, v)):
                    # a slot FireRed leaves empty, filled by the hack: installed by export_scripts.install_helpers
                    res.count("special_hack_helper")
                    if helper == "UpcRaidIntro":
                        return "\tcall UpcEventScript_RaidIntro"   # data/scripts/upc_raids.inc, asks and waits by itself
                    if helper in ("UpcSecondTrainerText", "UpcFacilityGiveSpread"):
                        return "\tcallnative " + helper                    # they read the `loadword 0` before them
                    if helper == "UpcFacilityRecords":
                        return "\tcall UpcEventScript_FacilityRecords"
                    out_args.append(helper)
                    i += 1
                    continue
                if nm == "ListMenu" and name == "special" and _cfru_lists(rom):
                    res.count("cfru_list_menu")
                    return "\t@upc-cfrulist"   # the list is picked by the setvar VAR_0x8000 before it
                if nm in FIRERED_ARGUMENTS and getattr(rom, "is_firered_family", False):
                    res.count("special_hack_helper")
                    out_args.append(FIRERED_ARGUMENTS[nm])
                    i += 1
                    continue
                if nm == "ChooseBattleTowerPlayerParty" and name == "special":
                    res.count("special_hack_helper")
                    return "\tspecial UpcFacilityChooseParty"   # the expansion's Battle Frontier party select
                if nm == "SetBattleTowerParty" and name == "special":
                    res.count("special_hack_helper")
                    return "\tspecial UpcEmptyParty"
                if nm == "ShowEasyChatMessage" and name == "special":
                    res.count("easy_chat_message_helper")
                    return "\tspecial UpcShowEasyChatMessage"   # installed by export_scripts.install_helpers
                if em_name is None and nm and name == "special" and (nm.startswith("HelpSystem_") or nm in IGNORED_SPECIALS):
                    res.count("special_ignored")   # the expansion has no help system or quest log: nothing to call, nothing lost
                    return f"\tnop @ {nm}: FRLG help system / quest log, not in the expansion"
                if em_name is None and name in ("special", "specialvar") and (own := relink.special(rom, v)):
                    res.count("special_relinked")
                    out_args.append(relink.with_numbers(own, ctx.hint.crossing.get(off, ())) if ctx and hasattr(ctx, "hint") else own)
                    i += 1
                    continue
                if em_name is None:
                    issue("special", f"FireRed special #{v} ({nm}) has no expansion counterpart")
                    res.count("special_unmapped")
                    em_name = f"UNMAPPED_{nm or v}"
                    if ctx and ctx.special_names is not None:
                        # a symbol that does not exist would fail the link; keep the build safe and the gap visible
                        # (and there is no placeholder special to call)
                        if name == "specialvar":
                            return f"\tsetvar {out_args[0]}, 0 @ UNMAPPED special {nm or v} #{v}"
                        return f"\tnop @ UNMAPPED special {nm or v} #{v}"
                else:
                    res.count("special_mapped")
                out_args.append(em_name)
            elif k == "function" and name in ("callstd", "gotostd", "callstd_if", "gotostd_if") and v >= len(STD_NAMES):
                # past the end of the std table. The game's own handler checks the table end and does nothing for such an
                # index (the script just carries on), and the hacks leave that handler and the table alone, so the
                # command does nothing there either. Written as a nop so the expansion behaves the same.
                res.count("std_inert")
                return f"\tnop @ std script {v} is past the end of the std table (does nothing in the game)"
            elif k == "function" and name in ("callstd", "gotostd", "callstd_if", "gotostd_if"):
                out_args.append(STD_NAMES[v])
            else:
                out_args.append(fmt(k, v))
            i += 1
    if len(out_args) > len(params):
        issue("arity", f"{len(out_args)} args but the expansion macro takes {len(params)}")
        res.count("arity")
    if out_args == ["LAYOUT_NONE"]:
        res.count("no_such_layout")
        return f"\tnop @ layout {a.get('index')} does not exist (data read as a command)"
    res.count("renamed" if target != name else "direct")
    return (f"\t{target} " + ", ".join(out_args) if out_args else f"\t{target}") + trailer


# Constant families that a plain `setvar` hides. FireRed numbers them from 0, the expansion offsets them (in-game
# trades start after the Emerald ones, fan club members after other field specials), so the value is written as the
# name. Only recognised by what consumes the variable right after, otherwise the number is left alone.
SETVAR_FAMILIES = {
    "trade": ["INGAME_TRADE_MR_MIME", "INGAME_TRADE_JYNX", "INGAME_TRADE_NIDORAN", "INGAME_TRADE_FARFETCHD",
              "INGAME_TRADE_NIDORINOA", "INGAME_TRADE_LICKITUNG", "INGAME_TRADE_ELECTRODE", "INGAME_TRADE_TANGELA",
              "INGAME_TRADE_SEEL"],
}
# Specials the expansion has under the same or another name, but that find what they work on in other variables, or count it
# another way, than FireRed's: each goes through a helper of the same meaning as FireRed's (export_scripts.HELPERS).
FIRERED_ARGUMENTS = {"ChooseMonForMoveTutor": "UpcMoveTutor", "GetInGameTradeSpeciesInfo": "UpcTradeInfo",
                     "GetTradeSpecies": "UpcTradeSpecies", "CreateInGameTradePokemon": "UpcTradeCreate",
                     "AnimatePcTurnOn": "UpcPcScreenOn", "AnimatePcTurnOff": "UpcPcScreenOff",
                     "ChangeBoxPokemonNickname": "UpcNameBoxMon",
                     "Script_BufferFanClubTrainerName": "UpcFanName", "Script_IsFanClubMemberFanOfPlayer": "UpcIsFan",
                     "ListMenu": "UpcListMenu"}

# FireRed counts its tutor moves from 0 (MOVETUTOR_*); the expansion's FRLG scripts pass the move itself (see UpcMoveTutor).
TUTORS = ["MOVE_" + n for n in ("MEGA_PUNCH", "SWORDS_DANCE", "MEGA_KICK", "BODY_SLAM", "DOUBLE_EDGE", "COUNTER",
                                    "SEISMIC_TOSS", "MIMIC", "METRONOME", "SOFT_BOILED", "DREAM_EATER", "THUNDER_WAVE",
                                    "EXPLOSION", "ROCK_SLIDE", "SUBSTITUTE", "FRENZY_PLANT", "BLAST_BURN", "HYDRO_CANNON")]


def tutor_moves(rom: Rom) -> list[str]:
    """The move behind each of the hack's tutor numbers: it may have changed FireRed's, or have more of them."""
    from .export import TABLES
    from .firered_data import read_tutors, special_tutors
    try:
        moves = [TABLES["moves"].get(str(m)) for m in read_tutors(rom)[0] + special_tutors(rom)]
    except Exception:  # noqa: BLE001 - a table of a shape not known here: FireRed's names
        moves = []
    return [m or "MOVE_NONE" for m in moves] + TUTORS[len(moves):]


def _calls_special(rom: Rom, ptr: int, special: str, depth: int = 3) -> bool:
    """Does the script at `ptr` run the named FireRed special within its first few commands?"""
    from .scripts import decode_command, defs_for
    if not rom.is_ptr(ptr):
        return False
    o = rom.off(ptr)
    for _ in range(depth):
        try:
            cmd, o = decode_command(rom, o, defs_for(rom))
        except Exception:
            return False
        if cmd["name"] in ("special", "specialvar") and specials.fr_name(cmd["args"].get("special_id", -1)) == special:
            return True
        if cmd["name"] in ("end", "return", "goto"):
            return False
    return False


# field effects that look for a person or thing on a map: argument 0 is its number, 1 and 2 the map's number and group
EFFECTS_ON_OBJECT = {"FLDEFF_EXCLAMATION_MARK_ICON", "FLDEFF_QUESTION_MARK_ICON", "FLDEFF_HEART_ICON", "FLDEFF_X_ICON", "FLDEFF_SMILEY_FACE_ICON",
                     "FLDEFF_DOUBLE_EXCL_MARK_ICON", "FLDEFF_DESTROY_DEOXYS_ROCK"}


def effect_map(cmds: list[dict], i: int) -> str | None:
    """`setfieldeffectargument 1, 56` ahead of such an effect: the expansion's map groups have other numbers."""
    c = cmds[i]
    if c["name"] != "setfieldeffectargument" or c["args"]["argNum"] not in (1, 2):
        return None
    first = i - c["args"]["argNum"]
    run = cmds[first:first + 4] if first >= 0 else []
    if [x["name"] for x in run] != ["setfieldeffectargument"] * 3 + ["dofieldeffect"] or [x["args"]["argNum"] for x in run[:3]] != [0, 1, 2]:
        return None
    if _FIELD_EFFECTS.get(str(run[3]["args"]["animation"])) not in EFFECTS_ON_OBJECT:
        return None
    name = _MAP_NAMES.get(f"{run[2]['args']['value']}.{run[1]['args']['value']}")
    if not name or VALID_MAPS is not None and name not in VALID_MAPS:
        return None
    return f"\tsetfieldeffectargument {c['args']['argNum']}, {'MAP_NUM' if c['args']['argNum'] == 1 else 'MAP_GROUP'}({name})"


_FIELD_EFFECTS = _json.loads((_Path(__file__).parent / "data" / "script_values.json").read_text())["categories"]["fldeff"]


def _setvar_family(cmds: list[dict], i: int, rom: Rom | None = None) -> str | None:
    c = cmds[i]
    if c["name"] != "setvar" or i + 1 >= len(cmds):
        return None
    var, nxt = c["args"].get("destination"), cmds[i + 1]
    if var == 0x8000 and nxt["name"] == "callnative" and nxt["args"].get("func", 0) not in NATIVE_RESULTS \
            and native_equivalent(rom, nxt["args"].get("func", 0)) == "caught":
        return "species"  # the number is one of the hack's species
    if var == 0x8008 and nxt["name"] == "call" and c["args"]["value"] < len(SETVAR_FAMILIES["trade"]) and rom is not None \
            and _calls_special(rom, nxt["args"]["destination"], "GetInGameTradeSpeciesInfo"):
        return "trade"  # call EventScript_GetInGameTradeSpeciesInfo
    return None


NATIVE_RESULTS: dict[int, int] = {}  # address of a hack routine -> the number it should leave in VAR_RESULT
GSPECIALVAR_RESULT = 0x020370D0  # FireRed and LeafGreen 1.0 and 1.1


def native_constant_result(rom, addr: int) -> int | None:
    """If the hack routine at `addr` is just `gSpecialVar_Result = K; return`, K (a tiny Thumb routine). Else None."""
    import struct
    o = (addr & 0x1FFFFFF) - 1
    data = getattr(rom, "data", b"")
    if not (addr >> 24 in (8, 9)) or o < 0 or o + 8 > len(data):
        return None
    h = struct.unpack("<4H", data[o:o + 8])
    if not (h[0] >> 11 == 4 and h[1] >> 11 == 9 and h[2] & 0xFFC0 == 0x8000 and h[3] == 0x4770):
        return None
    rx, ry = (h[0] >> 8) & 7, (h[1] >> 8) & 7
    lit = ((o + 2 + 4) & ~3) + (h[1] & 0xFF) * 4
    if (h[2] & 7) != rx or (h[2] >> 3) & 7 != ry or lit + 4 > len(data) or struct.unpack("<I", data[lit:lit + 4])[0] != GSPECIALVAR_RESULT:
        return None
    return h[0] & 0xFF


# Hack routines (as built into CFRU based hacks such as Unbound) that only ask a question the expansion can answer
# itself. Each is matched instruction for instruction: a number is a Thumb halfword, (register, value) is a literal
# load and ("bl", halfword) is a call to a veneer starting with that instruction.
_CALL_R3, _CALL_R7 = ("bl", 0x4718), ("bl", 0x4738)
NATIVE_EQUIVALENTS: dict[str, tuple] = {
    # VAR_RESULT = is the species in VAR_0x8000 caught
    "caught": ((3, 0x020370B8), 0xB510, 0x8818, (3, 0x08043299), _CALL_R3, (3, 0x08088E75), 0x2101, _CALL_R3,
               (3, 0x020370D0), 0x8018, 0xBD10),
    # VAR_RESULT = does a party Pokemon have Pokerus
    "pokerus": ((3, 0x08043A71), 0xB510, (0, 0x02024284), 0x213F, _CALL_R3, 0x1E43, 0x4198, (3, 0x020370D0), 0x8018, 0xBD10),
    # VAR_RESULT = 1 with two or more usable (not egg, not fainted) party Pokemon, else 0
    "doubles": (0xB5F8, 0x2500, 0x002C, 0x2664, 0x436E, (3, 0x02024284), 0x18F6, 0x2200, 0x210B, 0x0030, (7, 0x0803FBE9),
                _CALL_R7, 0x2800, 0xD00F, 0x2200, 0x212D, 0x0030, _CALL_R7, 0x1E02, 0xD108, 0x2139, 0x0030, _CALL_R7, 0x2800,
                0xD002, 0x3401, 0x0624, 0x0E24, 0x3501, 0x2D06, 0xD1E0, (3, 0x020370D0), 0x2201, 0x2C01, 0xD800, 0x2200,
                0x801A, 0xBDF8),
}
_NATIVE_SCRIPTS = {
    "caught": ["\tgetcaughtmon VAR_0x8000"],
    "pokerus": ["\tspecialvar VAR_RESULT, IsPokerusInParty"],
    # the expansion's special leaves 0 for "two usable", the opposite sense, so turn it round (GNU as local labels)
    "doubles": ["\tspecial HasEnoughMonsForDoubleBattle", "\tgoto_if_eq VAR_RESULT, 0, 71f", "\tsetvar VAR_RESULT, 0",
                "\tgoto 72f", "71:", "\tsetvar VAR_RESULT, 1", "72:"],
}


def native_equivalent(rom, addr: int) -> str | None:
    """The NATIVE_EQUIVALENTS name of the hack routine at `addr`, or None."""
    data = getattr(rom, "data", b"")
    if addr >> 24 not in (8, 9) or not addr & 1:
        return None
    o = (addr & 0x1FFFFFF) - 1
    return next((name for name, sig in NATIVE_EQUIVALENTS.items() if native.matches_signature(data, o, sig)), None)


def _picked_trainer(rom, cmds: list[dict], i: int) -> int | None:
    """If the routine at command `i` picks the trainer for the battle right after it, that trainer's number."""
    if i + 1 >= len(cmds) or cmds[i + 1]["name"] != "trainerbattle" or cmds[i]["args"].get("func", 0) in NATIVE_RESULTS:
        return None
    var = cmds[i + 1]["args"].get("trainer", 0)
    if var not in (0x8000, 0x800D):
        return None
    prev = cmds[i - 1] if i else None
    known = prev["args"]["value"] if prev and prev["name"] == "setvar" and prev["args"].get("destination") == 0x8000 else None
    got = native.pick_result(rom, cmds[i]["args"].get("func", 0), known)
    if got is None or var not in got or str(got[var]) not in _TRAINER_NAMES:
        return None
    return got[var]


_DYN_PUSH = re.compile(r"\tsetvar VAR_0x8006, (\w+)\n\tloadword 0, (\w+)\n\t@upc-dynmulti\n")
_DYN_SHOW = re.compile(r"((?:\tdynmultipush \w+, \w+\n)+)\t(multichoice|multichoicedefault) (\w+), (\w+), \w+, (\w+)(?:, (\w+))?\n")


def _dynamic_multichoice(out: list[str], res) -> list[str]:
    """CFRU's dynamic multichoice: `setvar VAR_0x8006, i; loadword 0, text; special` per option, then a multichoice
    that shows them. Written as the expansion's dynmultipush options and dynmultistack."""
    for k in range(len(out) - 1):
        if out[k] == "\tspecial UpcFacilityIntroText" and out[k + 1].startswith("\tcallstd "):
            out[k + 1] = "\tmsgbox gStringVar4, " + out[k + 1].split(None, 1)[1]   # the text the helper wrote
    for k in range(len(out) - 2):       # the public engine asks which Pokemon a partner brings; one of the port's brings its own two
        if out[k].endswith("UnnamedSpecial #107") and out[k + 1] == "\tspecial UpcFacilityChooseParty" and out[k + 2] == "\twaitstate":
            out[k:k + 3] = ["\tnop @ the partner brings Pokemon of their own choice", "\tsetvar VAR_RESULT, 1", "\tnop"]
    for k, line in enumerate(out):
        if line != "\t@upc-cfrulist":
            continue
        sets = {m[1]: m[2] for l in out[:k] if (m := re.match(r"\tsetvar VAR_0x800([01]), (\w+)$", l))}
        n = int(sets.get("0", "-1"), 0) if re.fullmatch(r"0x[0-9A-Fa-f]+|\d+", sets.get("0", "")) else -1
        labels = CFRU_LISTS.get(n)
        if k + 1 < len(out) and out[k + 1] == "\twaitstate":
            out[k + 1] = "\tnop @ the list has been waited for"      # nothing would end a second wait
        rows = sets.get("1", "6")
        if not labels:              # chosen as the script runs, or with words the game puts together: a routine reads the number then
            CFRU_LISTS_USED.update(CFRU_LISTS)
            out[k] = f"\tspecial UpcListMenuPush\n\tdynmultistack 0, 0, FALSE, {rows}, FALSE, 0, DYN_MULTICHOICE_CB_NONE\n\tspecial UpcListMenuResult"
            res.count("cfru_list_as_it_runs")
            continue
        CFRU_LISTS_USED.add(n)
        push = [f"\tdynmultipush UpcList_{n}_{i}, {i}" for i in range(len(labels))]
        out[k] = "\n".join(push + [f"\tdynmultistack 0, 0, FALSE, {rows}, FALSE, 0, DYN_MULTICHOICE_CB_NONE",
                                   "\tspecial UpcListMenuResult"])
    if any("\n" in l for l in out):
        out = "\n".join(out).split("\n")
    text = "\n".join(out) + "\n"
    if "@upc-dynmulti" not in text:
        return out
    text = _DYN_PUSH.sub(lambda m: f"\tdynmultipush {m[2]}, {m[1]}\n", text)

    def show(m):
        pushes, cmd, left, top = m[1], m[2], m[3], m[4]
        default, ignore_b = (m[5], m[6]) if cmd == "multichoicedefault" else ("0", m[5])
        res.count("dyn_multichoice")
        return f"{pushes}\tdynmultistack {left}, {top}, {ignore_b}, {pushes.count('dynmultipush')}, FALSE, {default}, DYN_MULTICHOICE_CB_NONE\n"
    text = _DYN_SHOW.sub(show, text)
    if "@upc-dynmulti" in text:
        res.count("dyn_multichoice_unmatched")
        text = text.replace("\t@upc-dynmulti", "\tnop @ CFRU dynamic multichoice option not followed by a multichoice")
    return text[:-1].split("\n")


REWRITTEN_COMMANDS = {"lock_faceplayer": ["\tlock", "\tfaceplayer"], "lock_player": ["\tlockall"], "close_braille": ["\tclosebraillemessage"],
                      "fade_keep": ["\tfadescreenswapbuffers {mode}"], "hide_map_name": ["\tcallnative HideMapNamePopUpWindow"],
                      "has_coins": ["\tsetvar VAR_0x8007, {coins}", "\tspecialvar VAR_RESULT, UpcHasCoins"]}
MANY_COINS, MAX_COINS = 999_999_999, 9999


def _coins(amount: int) -> int:
    """An amount of a hack with room for a billion Coins, where the port's Coin Case ends at 9999. A script asks for nearly the most there
    can be to see whether more fit: that stays as far from the end."""
    return amount if amount <= MAX_COINS else max(0, MAX_COINS - (MANY_COINS - amount))


def translate_body(rom: Rom, cmds: list[dict], em_macros: dict[str, list[str]], res: Result, ctx: Ctx | None = None) -> list[str]:
    """Translate a decoded run of commands (no label line). With a Ctx, `loadword 0, text` followed by a
    msgbox-family `callstd` is written as the expansion's `msgbox` macro."""
    out: list[str] = []
    i = 0
    braille_open = False
    if ctx:
        ctx.cond_mode = "cmp"
    while i < len(cmds):
        c = cmds[i]
        if ctx and ctx.label and c["name"] == "loadword" and c["args"]["destIndex"] == 0 and i + 1 < len(cmds) \
                and cmds[i + 1]["name"] == "callstd" and cmds[i + 1]["args"]["function"] in MSGBOX_STD \
                and rom.is_ptr(c["args"]["value"]):
            out.append(f"\tmsgbox {ctx.label(c['args']['value'], 'text')}, {STD_NAMES[cmds[i + 1]['args']['function']]}")
            res.count("msgbox")
            i += 2
            continue
        if (lines := script_code.ram_command(c, res)) is not None:
            out.extend(lines)
            i += 1
            continue
        if c["name"] == "callnative" and not relink.entry(c["args"].get("func", 0)) and (t := _picked_trainer(rom, cmds, i)) is not None:
            # a trainer picker followed by a battle with the variable it filled, which does not come along: battle that trainer directly
            res.count("trainer_picker")
            battle = dict(cmds[i + 1], args=dict(cmds[i + 1]["args"], trainer=t))
            cmds = cmds[:i + 1] + [battle] + cmds[i + 2:]
            i += 1
            continue
        if c["name"] == "callnative":
            addr = c["args"].get("func", 0)
            if addr not in NATIVE_RESULTS:
                lines = None
                if native.is_charselect(rom, addr):
                    # the hack's character pictures are not carried: confirm the default and carry on
                    lines = ["\tsetvar VAR_RESULT, 1 @ UPC: character select, default confirmed"]
                    before = cmds[i - 1] if i else {"name": "", "args": {}}
                    if before["name"] == "setvar" and list(before["args"].values()) == [0x8001, 0]:
                        # the first page asks for a boy or a girl (VAR_0x8004)
                        res.count("charselect_gender")
                        lines = ["\tdynmultipush gText_Boy, 0", "\tdynmultipush gText_Girl, 1",
                                 "\tdynmultistack 0, 0, TRUE, 2, FALSE, 0, DYN_MULTICHOICE_CB_NONE", "\tcopyvar VAR_0x8004, VAR_RESULT"] + lines
                elif (ids := native.gift_items(rom, addr)) and ctx and ctx.value:
                    names = [ctx.value("additem", "itemId", v, None) for v in ids]
                    if all(n and n.startswith("ITEM_") for n in names):
                        lines = native.gift_script(names)
                if lines:
                    res.count("callnative_equivalent")
                    out.extend(lines)
                    i += 2 if i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate" else 1
                    continue
            same = None if addr in NATIVE_RESULTS else native_equivalent(rom, addr)
            if same == "caught" and not (out and out[-1].startswith("\tsetvar VAR_0x8000, SPECIES_")):
                same = None  # a species number with no match: asking about the raw number would check the wrong Pokemon
            if same is None and native_constant_result(rom, addr) is None and addr not in NATIVE_RESULTS \
                    and native.callnative_kind(rom, addr) is None and any("VAR_RESULT" in str(x["args"]) or x["name"] in ("compare_var_to_value", "copyvar") for x in cmds[i + 1:i + 3]):
                res.count(f"native 0x{addr:08X} branch")
            if addr in NATIVE_RESULTS:  # the answer chosen by hand with --native-results
                res.count("callnative_set_by_hand")
                out.append(f"\tsetvar VAR_RESULT, {NATIVE_RESULTS[addr]} @ UPC: native 0x{addr:08X}, result set by hand")
                i += 2 if i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate" else 1
                continue
            if same:  # the expansion can answer this itself
                res.count("callnative_equivalent")
                out.extend(_NATIVE_SCRIPTS[same])
                i += 1
                continue
        if c["name"] == "callnative" and (k := native_constant_result(rom, c["args"].get("func", 0))) is not None:
            # the routine only sets the script result to a fixed number: do the same in a script
            res.count("callnative_translated")
            out.append(f"\tsetvar VAR_RESULT, {k}")
            i += 1
            continue
        if c["name"] == "callnative" and out and out[-1].startswith("\tloadword 0, ") \
                and native.callnative_kind(rom, c["args"].get("func", 0)) == "speaker":
            res.count("speaker_name")
            out[-1] = "\tsetspeaker " + out[-1].split(", ", 1)[1]
            i += 1
            continue
        if c["name"] == "callnative" and native.callnative_kind(rom, c["args"].get("func", 0)) == "default_music":
            res.count("callnative_equivalent")
            out.append("\tsavebgm MUS_DUMMY")   # no saved song: the map's own music plays
            i += 1
            continue
        if c["name"] == "callnative" and (kind := native.callnative_kind(rom, c["args"].get("func", 0))) in native.CALLNATIVE_HELPERS:
            res.count("callnative_helper")
            out.append(f"\tspecial {native.CALLNATIVE_HELPERS[kind]}")
            if kind in script_code.NATIVE_HELPERS and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
                if kind in script_code.KEEPS_WAITSTATE:
                    out.append("\twaitstate")
                i += 1
            i += 1
            continue
        if c["name"] == "callnative" and (name := native.firered_routine(rom, c["args"].get("func", 0))):
            res.count("callnative_firereds_own")
            helper = name.startswith("Upc")
            out.append(f"\tspecial {name}" if helper else f"\tcallnative {name}")
            i += 1
            continue
        if c["name"] == "callnative" and (own := relink.entry(c["args"].get("func", 0))):
            res.count("callnative_relinked")   # the routine itself comes along (upc/relink.py)
            cross = relink.with_numbers(own, ctx.hint.crossing.get(c["offset"], ())) if ctx and hasattr(ctx, "hint") else own
            out.append(f"\tcallnative {cross}")
            i += 1
            if cross != own and relink.resumes(cross):       # a screen: what it leaves is there once the wait is over
                if i < len(cmds) and cmds[i]["name"] == "waitstate":
                    out.append("\twaitstate")
                    i += 1
                out.append(f"\tcallnative {relink.after(cross)}")
            continue
        if c["name"] == "gotonative":
            # waits until the routine says yes; without the routine there is nothing to wait for
            own = relink.entry(c["args"].get("func", 0))
            res.count("gotonative_relinked" if own else "gotonative_unported")
            out.append(f"\tgotonative {own}" if own else f"\tnop @ UPC: gotonative 0x{c['args'].get('func', 0):08X} is the hack's own code, not carried")
            i += 1
            continue
        if c["name"] == "callnative":
            # a call into the hack's own machine code, which a port does not carry: the address would point at nothing
            # in the new ROM. Do nothing, and drop the `waitstate` after it, since the code that ended the wait is gone.
            res.count("callnative_unported")
            res.count(f"native 0x{c['args'].get('func', 0):08X} calls")
            out.append(f"\tnop @ UPC: callnative 0x{c['args'].get('func', 0):08X} is the hack's own code, not carried")
            if i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
                out += _screen_done(cmds, i + 2)
                i += 1
            i += 1
            continue
        if c["name"] in REWRITTEN_COMMANDS:            # a hack's own meaning for the opcode (see scripts.REWRITTEN)
            res.count(f"own_command_{c['name']}")
            if c["name"] != "close_braille" or braille_open:      # waitbuttonpress has already closed it otherwise
                out += [x.format(**c["args"], coins=_coins(c["args"].get("amount", 0))) for x in REWRITTEN_COMMANDS[c["name"]]]
            braille_open = braille_open and c["name"] != "close_braille"
            i += 1
            continue
        if ctx and hasattr(ctx, "hint"):
            ctx.hint.setvar = _setvar_family(cmds, i, rom)
            ctx.hint.id = ctx.hint.families.get(c["offset"]) if hasattr(ctx.hint, "families") else None
            # giveitem idiom: setorcopyvar 0x8000, <item> ... callstd STD_OBTAIN_ITEM / STD_FIND_ITEM
            ctx.hint.item = None
            if c["name"] == "setorcopyvar" and any(x["name"] == "callstd" and x["args"]["function"] in (0, 1, 8, 9)
                                                  for x in cmds[i + 1:i + 6]):
                ctx.hint.item = {0x8000: "item", 0x8002: "song"}.get(c["args"].get("destination"))
        if ctx and c["name"].startswith("compare"):
            ctx.cond_mode = "cmp"
        elif ctx and c["name"] in FLAG_CHECKS:
            ctx.cond_mode = "flag"
        line = effect_map(cmds, i) or translate_command(rom, c, em_macros, res, ctx)
        if line:
            out.append(line)
        if line and "__" in line and (own := line.split()[-1]) in relink.CROSSING and relink.resumes(own):
            if i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
                out.append("\twaitstate")
                i += 1
            out.append(f"\tcallnative {relink.after(own)}")
        if c["name"] == "setvar" and c["args"].get("destination") == 0x8003 and c["args"].get("value") and script_code.has_shiny_counter(rom) \
                and any(x["name"] in ("setwildbattle", "trainerbattle", "givepokemon", "givemon", "giveegg") for x in cmds[i + 1:i + 9]):
            res.count("shiny_counter")
            out.append("\tspecial UpcShinyCount")
        if line and "\tnop @ UNMAPPED special" in line and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
            out += _screen_done(cmds, i + 2)       # nothing would ever end the wait
            i += 1
        if line == "\tspecial UpcFacilityChooseParty" and "\tcall UpcEventScript_RaidIntro" in out:
            out[-1] = "\tspecial UpcRaidChooseParty"          # no Battle Tower rules in a den
        if line in ("\tcall UpcEventScript_RaidIntro", "\tcall UpcEventScript_FacilityRecords") and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
            i += 1
        # these two FireRed specials were followed by `waitstate`; the expansion's replacements wait by themselves
        if c["name"] == "special" and "special_id" in c["args"] and specials.fr_name(c["args"]["special_id"]) in WAITS_ITSELF \
                and i + 1 < len(cmds) and cmds[i + 1]["name"] == "waitstate":
            i += 1
        # The expansion's braillemsgbox closes the braille window after the button press; FireRed's did not need to.
        if c["name"] == "braillemessage":
            braille_open = True
        elif c["name"] == "waitbuttonpress" and braille_open:
            out.append("\tclosebraillemessage")
            braille_open = False
        i += 1
    return _dynamic_multichoice(out, res)


def own_code_vars(rom: Rom, c: dict) -> set[int]:
    """Script variables the hack's own routine this command runs may read or write; none for a routine that gets a replacement."""
    if c["name"] == "callnative":
        addr = c["args"].get("func", 0)
        if addr in NATIVE_RESULTS or native.is_charselect(rom, addr) or native_equivalent(rom, addr) or native.callnative_kind(rom, addr) \
                or native_constant_result(rom, addr) is not None:
            return set()
        return relink.touched(addr)
    if c["name"] in ("special", "specialvar") and "special_id" in c["args"]:
        v = c["args"]["special_id"]
        nm = specials.fr_name(v)
        if nm is None or specials.to_expansion(nm) or native.special_helper(rom, v) or (addr := relink.special_address(rom, v)) is None:
            return set()
        return relink.touched(addr)
    return set()


def unread_code(rom: Rom, c: dict) -> bool:
    """Does this command run a routine of the hack's own that the port does not carry? What it leaves in the variables is not known."""
    if c["name"] == "callnative":
        addr = c["args"].get("func", 0)
        return not (addr in NATIVE_RESULTS or native.is_charselect(rom, addr) or native_equivalent(rom, addr) or native.callnative_kind(rom, addr)
                    or native_constant_result(rom, addr) is not None or relink.entry(addr))
    if c["name"] in ("special", "specialvar") and "special_id" in c["args"]:
        v = c["args"]["special_id"]
        if native.special_helper(rom, v) in ("UpcRaidReward", "UpcRaidIntro"):
            return True                                                                     # leaves its own item in VAR_0x8000
        addr = relink.special_address(rom, v)
        nm = specials.fr_name(v)
        return addr is not None and not (nm and specials.to_expansion(nm)) and not native.special_helper(rom, v) and not relink.special(rom, v)
    return False


def _screen_done(cmds: list[dict], i: int) -> list[str]:
    """A screen of the hack's own that is not carried (a puzzle, a raid) and a script that asks right after it whether it went well
    (VAR_RESULT is 1): it did, so the story does not stop there."""
    c = cmds[i] if i < len(cmds) else {"name": "", "args": {}}
    if c["name"] == "compare_var_to_value" and list(c["args"].values()) == [0x800D, 1]:
        return ["\tsetvar VAR_RESULT, 1 @ UPC: the screen before this is not carried; it counts as done"]
    return []


def translate_script(rom: Rom, cmds: list[dict], em_macros: dict[str, list[str]], res: Result) -> list[str]:
    if not cmds:
        return []
    return [f"L_{cmds[0]['offset'] + 0x08000000:08X}::"] + translate_body(rom, cmds, em_macros, res)


def translate_all(rom: Rom, decoded: dict) -> Result:
    import json
    from importlib import resources

    em = json.loads(resources.files("upc.data").joinpath("script_cmds_expansion.json").read_text())
    em_macros: dict[str, list[str]] = em["all_macros"]
    res = Result()
    for off in sorted(decoded["scripts"]):
        cmds = decoded["scripts"][off]
        res.lines.extend(translate_script(rom, cmds, em_macros, res))
        res.lines.append("")
    return res
