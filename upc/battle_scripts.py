"""What a hack's own move effect does, read from its battle script.

A hack adds effects past FireRed's 214, or puts its own script in an existing slot. The scripts are written with FireRed's commands, so
following one tells what the move does: damage, a status with a chance, stats raised or lowered, a known special command. The result
has the form of an entry of data/move_effects.json, so `upc.export_effects` writes it like any vanilla effect."""
from __future__ import annotations

import json
import struct
from pathlib import Path

from .rom import Rom

DATA = json.loads((Path(__file__).parent / "data/battle_scripts.json").read_text())
CMDS = {int(k): v for k, v in DATA["commands"].items()}
LABELS = {int(k, 16): v for k, v in DATA["labels"].items()}
EFFECT_AT: dict[int, int] = {}
for _i, _p in enumerate(DATA["effects"]):
    EFFECT_AT.setdefault(_p, _i)
MOVE_EFFECT_BYTE, STAT_CHANGER, CURRENT_MOVE = 0x02023E85, 0x02023FDE, 0x02023D4A
STATS = {1: "attack", 2: "defense", 3: "speed", 4: "spAtk", 5: "spDef", 6: "accuracy", 7: "evasion"}
STATUS = {1: "SLEEP", 2: "POISON", 3: "BURN", 4: "FREEZE_OR_FROSTBITE", 5: "PARALYSIS", 6: "TOXIC", 7: "CONFUSION", 8: "FLINCH", 9: "TRI_ATTACK", 11: "PAYDAY",
          31: "STEAL_ITEM", 32: "PREVENT_ESCAPE", 33: "NIGHTMARE", 54: "KNOCK_OFF"}
RECOIL = {14: 25, 38: 33}
# commands that are an effect by themselves
COMMAND = {"healpartystatus": "EFFECT_HEAL_BELL", "setsafeguard": "EFFECT_SAFEGUARD", "trysetroots": "EFFECT_INGRAIN", "setreflect": "EFFECT_REFLECT", "setlightscreen": "EFFECT_LIGHT_SCREEN",
           "setmist": "EFFECT_MIST", "setfocusenergy": "EFFECT_FOCUS_ENERGY", "tryhealhalfhealth": "EFFECT_RESTORE_HP", "setseeded": "EFFECT_LEECH_SEED",
           "trysetspikes": "EFFECT_SPIKES", "normalisebuffs": "EFFECT_HAZE", "settaunt": "EFFECT_TAUNT", "settorment": "EFFECT_TORMENT", "setyawn": "EFFECT_YAWN",
           "trywish": "EFFECT_WISH", "setcharge": "EFFECT_CHARGE", "forcerandomswitch": "EFFECT_ROAR", "tryinfatuating": "EFFECT_ATTRACT", "trysetperishsong": "EFFECT_PERISH_SONG",
           "setdestinybond": "EFFECT_DESTINY_BOND", "trysetencore": "EFFECT_ENCORE", "disablelastusedattack": "EFFECT_DISABLE", "setsubstitute": "EFFECT_SUBSTITUTE",
           "setprotectlike": "EFFECT_PROTECT"}


def table(rom: Rom) -> int | None:
    if getattr(rom, "game_code", "") != "BPRE" or rom.revision != 0:
        return None
    t = struct.unpack_from("<I", rom.data, DATA["literal"])[0]
    return t & 0x1FFFFFF if t >> 24 in (8, 9) and (t & 0x1FFFFFF) + 4 * 256 < rom.size else None


def pointer(rom: Rom, effect: int) -> int | None:
    t = table(rom)
    if t is None:
        return None
    p = struct.unpack_from("<I", rom.data, t + 4 * effect)[0]
    return p if p >> 24 in (8, 9) and (p & 0x1FFFFFF) < rom.size else None


def own_engine(rom: Rom) -> bool:
    """A battle engine of its own (CFRU): every script was rewritten, with commands FireRed does not have; the effect numbers stay."""
    if not hasattr(rom, "_own_engine"):
        rom._own_engine = table(rom) is not None and sum(pointer(rom, i) != p for i, p in enumerate(DATA["effects"])) > 150
    return rom._own_engine


def replaced(rom: Rom, effect: int) -> bool:
    return effect >= len(DATA["effects"]) or table(rom) is not None and pointer(rom, effect) != DATA["effects"][effect]


def follow(d: bytes, p: int, move: int) -> dict:
    """Run the script in the head: no condition is met except the ones on which move it is."""
    got = {"damage": False, "effects": [], "stats": [], "commands": [], "label": None, "conditions": 0, "unread": None}
    byte: dict[int, int] = {}
    seen = set()

    def stat(certain: bool, target: int | None = None):
        v = byte.get(STAT_CHANGER)
        if v and v & 15 in STATS:
            got["stats"].append((STATS[v & 15], max(1, v >> 4 & 7) * (-1 if v & 0x80 else 1), bool(target)))
    for _ in range(120):
        if p in EFFECT_AT and seen:
            got["label"] = EFFECT_AT[p]
            if got["label"] == 0:
                got["damage"], got["label"] = True, None
            return got
        name = LABELS.get(p)
        if name in ("BattleScript_EffectHit", "BattleScript_HitFromAtkCanceler"):
            got["damage"] = True
        if name in ("BattleScript_EffectStatUp", "BattleScript_EffectStatDown"):
            stat(True, name.endswith("Up"))
        if name or p in seen:
            return got
        seen.add(p)
        o = p & 0x1FFFFFF
        if o + 16 > len(d) or d[o] not in CMDS:
            got["unread"] = d[o] if o < len(d) else -1
            return got
        name, sizes = CMDS[d[o]]
        a, o = [], o + 1
        for s in sizes:
            a.append(int.from_bytes(d[o:o + s], "little"))
            o += s
        p = 0x08000000 + o
        if name == "goto":
            p = a[0]
        elif name in ("end", "return", "end2", "end3"):
            return got
        elif name == "jumpifhalfword" and a[1] == CURRENT_MOVE:
            if a[0] == 0 and a[2] == move or a[0] == 1 and a[2] != move:
                p = a[3]
        elif name.startswith("jumpif"):
            got["conditions"] += name in ("jumpifstatus", "jumpifstatus2", "jumpifstatus3condition") and not got["commands"] and not got["damage"]
        elif name == "setbyte":
            byte[a[0]] = a[1]
        elif name in ("damagecalc",):
            got["damage"] = True
        elif name in ("seteffectwithchance", "seteffectprimary", "seteffectsecondary"):
            if v := byte.get(MOVE_EFFECT_BYTE):
                got["effects"].append((v & 0x3F, bool(v & 0x40), name == "seteffectwithchance" and not v & 0x80))      # bit 7: certain
        elif name == "statbuffchange":
            stat(True, a[0] & 0x40)
        elif name in COMMAND:
            got["commands"].append(name)
    return got


def spec(rom: Rom, effect: int, move: int, power: int) -> dict | None:
    """The hack's own effect as an entry of move_effects.json, or None when the script does not tell."""
    p = pointer(rom, effect)
    if p is None or own_engine(rom):
        return None
    g = follow(rom.data, p, move)
    if g["label"] is not None and g["label"] != effect:
        return {"like": g["label"]}
    # `setbyte MOVE_EFFECT_BYTE, x; goto BattleScript_EffectHit`: the common tail applies x
    pend = _pending(rom.data, p, move)
    if g["damage"] and not g["effects"] and pend:
        g["effects"].append((pend & 0x3F, bool(pend & 0x40), not pend & 0x80))
    add, fields, arg = [], {}, None
    out = {"effect": "EFFECT_HIT" if g["damage"] or power else None, "additional": add, "fields": fields, "own": True}
    ups = {}
    for s, n, user in g["stats"]:
        ups.setdefault((user, n > 0), {})[s] = str(abs(n))
    for v, user, chance in g["effects"]:
        c = {"chance": "$CHANCE"} if chance else {}
        who = {"self": "TRUE"} if user else {}
        if v in STATUS:
            if not out["effect"] and v <= 6:
                out["effect"], arg = "EFFECT_NON_VOLATILE_STATUS", {"nonVolatileStatus": "MOVE_EFFECT_" + STATUS[v].replace("FREEZE_OR_FROSTBITE", "FREEZE")}
            elif not out["effect"] and v == 7:
                out["effect"] = "EFFECT_CONFUSE"
            elif out["effect"] == "EFFECT_HIT":
                add.append({"moveEffect": "MOVE_EFFECT_" + STATUS[v], **who, **c})
        elif v in RECOIL:
            out["effect"], arg = "EFFECT_RECOIL", {"recoilPercentage": str(RECOIL[v])}
        elif 15 <= v <= 28 or 39 <= v <= 52:
            k = v - 15 if v <= 28 else v - 39
            ups.setdefault((user, k < 7), {})[STATS[k % 7 + 1]] = "1" if v <= 28 else "2"
            if chance and out["effect"] == "EFFECT_HIT":
                add.append({**ups.pop((user, k < 7)), "moveEffect": "MOVE_EFFECT_STAT_" + ("PLUS" if k < 7 else "MINUS"), **who, **c})
    if not out["effect"] and g["commands"]:
        out["effect"] = COMMAND[g["commands"][0]]
    if not out["effect"] and ups:
        out["effect"] = "EFFECT_STAT_CHANGE"
    kind = "STAT_CHANGE_EFFECT_" if out["effect"] == "EFFECT_STAT_CHANGE" else "MOVE_EFFECT_STAT_"
    for (user, plus), stats in ups.items():
        if out["effect"] in ("EFFECT_HIT", "EFFECT_STAT_CHANGE", "EFFECT_RECOIL"):
            add.append({**stats, "moveEffect": kind + ("PLUS" if plus else "MINUS"), **({"self": "TRUE"} if user and kind[0] == "M" else {})})
    if arg:
        out["argument"] = arg
    if g["conditions"] or g["unread"] is not None:
        out["partly"] = "a condition" if g["conditions"] else f"command {g['unread']:#x}"
    return out if out["effect"] else None


def _pending(d: bytes, p: int, move: int) -> int:
    """The move effect set last before the script joins FireRed's own."""
    v, seen = 0, set()
    for _ in range(60):
        o = p & 0x1FFFFFF
        if p in LABELS or p in seen or p in EFFECT_AT and seen or o + 16 > len(d) or d[o] not in CMDS:
            return v
        seen.add(p)
        name, sizes = CMDS[d[o]]
        a, o = [], o + 1
        for s in sizes:
            a.append(int.from_bytes(d[o:o + s], "little"))
            o += s
        p = 0x08000000 + o
        if name == "setbyte" and a[0] == MOVE_EFFECT_BYTE:
            v = a[1]
        elif name == "goto":
            p = a[0]
        elif name == "jumpifhalfword" and a[1] == CURRENT_MOVE and a[0] == 0 and a[2] == move:
            p = a[3]
        elif name.startswith("end"):
            return v
    return v


PLAIN = {"EFFECT_HIT", "EFFECT_STAT_CHANGE", "EFFECT_NON_VOLATILE_STATUS", "EFFECT_CONFUSE"}


def choose(rom: Rom, move: dict, vanilla: dict | None, vanilla_of) -> tuple[dict | None, str | None]:
    """The form for one move: FireRed's for the effect number, unless the hack put its own script there and that script says otherwise.
    Returns (spec, what the script holds that was not carried)."""
    e = move["effect"]
    if not replaced(rom, e):
        return vanilla, None
    power = move.get("power", 0)
    own = spec(rom, e, move["id"], power)
    if own and "like" in own:
        return vanilla_of(own["like"]) or vanilla, None
    if own is None:
        return vanilla, None if vanilla else "its script"
    note = own.pop("partly", None)
    own.pop("own")
    if vanilla is None:
        return own, note
    hits = lambda s: not (s["effect"] in PLAIN and s["effect"] != "EFFECT_HIT")
    if (power > 0) != hits(vanilla) and vanilla["effect"] in PLAIN:       # an attack in a slot that raised a stat
        return own, note
    if vanilla["effect"] not in PLAIN or own["effect"] == "EFFECT_HIT" and not own["additional"] or own["effect"] not in PLAIN and own["effect"] != "EFFECT_RECOIL" and power > 0:
        return vanilla, None                                                       # the script says no more than the slot does
    flat = lambda s: (s["effect"], sorted(sorted((k, v) for k, v in a.items() if k != "self") for a in s.get("additional", [])), s.get("argument"))
    return (vanilla, None) if flat(own) == flat(vanilla) else (own, note)
