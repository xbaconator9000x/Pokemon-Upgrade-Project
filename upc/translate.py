"""Translate decoded FireRed scripts into Emerald-expansion (FRLG mode) macro text.

Rules are small because the two engines share almost every script command. The tables
below come from comparing the decomps (docs/SCRIPT_COMMANDS.md) and from diffing
pokefirered's map scripts against the expansion's own *_Frlg ports. Anything not
covered is reported as an issue, never guessed.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .rom import Rom
import json as _json
from pathlib import Path as _Path

_TRAINER_NAMES = _json.loads((_Path(__file__).parent / "data" / "frlg_tables.json").read_text())["trainers"]
_MAP_NAMES = {k: v["const"] for k, v in _json.loads((_Path(__file__).parent / "data" / "frlg_maps.json").read_text())["maps"].items()}


def _map_ref(group: int, num: int) -> str:
    """The expansion renumbers its FRLG map groups, so refer to maps by constant, not by FireRed's group and number."""
    if group == 0x7F and num == 0x7F:
        return "MAP_DYNAMIC"
    return _MAP_NAMES.get(f"{group}.{num}") or f"0x{(group << 8) | num:04X}"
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
        em = rd("specials_expansion.json")
        self.em = set(em)
        self.em_norm = {}
        for n in em:
            self.em_norm.setdefault(n.replace("Frlg", "").replace("FRLG", ""), n)

    def fr_name(self, idx: int) -> str | None:
        return self.fr[idx] if 0 <= idx < len(self.fr) else None

    def to_expansion(self, name: str) -> str | None:
        if name == "NullFieldSpecial":
            return "NullFieldSpecial" if name in self.em else None
        if name in self.em:
            return name
        return self.em_norm.get(name)


specials = Specials()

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
}


@dataclass
class Result:
    lines: list[str] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)
    stats: dict[str, int] = field(default_factory=dict)

    def count(self, k: str) -> None:
        self.stats[k] = self.stats.get(k, 0) + 1


def _fmt(rom: Rom, v: int) -> str:
    if rom.is_ptr(v):
        return f"L_{v:08X}"
    return str(v) if v < 10 else f"0x{v:X}"


def translate_command(rom: Rom, cmd: dict, em_macros: dict[str, list[str]], res: Result) -> str | None:
    name, a, off = cmd["name"], cmd["args"], cmd["offset"]

    def issue(kind: str, msg: str) -> None:
        res.issues.append({"offset": off, "command": name, "kind": kind, "message": msg})

    if name in UNSUPPORTED:
        issue("unsupported", UNSUPPORTED[name])
        res.count("unsupported")
        return f"\t@ UNSUPPORTED {name} " + ", ".join(_fmt(rom, v) for v in a.values())

    if name == "trainerbattle":
        t = a["type"]
        mac, fields, extra = _TB[t]
        if a["local_id"] and t != 9:
            issue("lossy", f"local_id {a['local_id']} has no direct meaning in the expansion's trainerbattle")
        # The expansion's FRLG trainer ids differ from FireRed's (it drops the 88 RS dummy trainers and more), so
        # emit the constant name; numbers would point at the wrong trainer.
        tname = _TRAINER_NAMES.get(str(a["trainer"]))
        if tname is None:
            issue("unmapped", f"trainer id {a['trainer']} has no known constant")
        args = [tname or str(a["trainer"])]
        if t == 9:
            args.append(_fmt(rom, a["local_id"]))
        args += [_fmt(rom, a[f]) for f in fields]
        for k, v in extra.items():
            # trainerbattle_single/double take (.., event_script, music); pad event_script
            if k == "music" and len(args) == (4 if mac == "trainerbattle_single" else 5) - 1:
                args.append("NULL")
            args.append(v)
        res.count("trainerbattle")
        return f"\t{mac} " + ", ".join(args)

    target = RENAMES.get(name, name)
    params = em_macros.get(target)
    if params is None and name.endswith("at") and name[:-2] in em_macros:
        target = name[:-2]  # applymovementat etc. are the base macro with a map argument
        params = em_macros[target]
    if params is None:
        issue("missing", f"no expansion macro named {target!r}")
        res.count("missing")
        return f"\t@ MISSING {name}"

    drop = set(DROP_ARGS.get(name, []))
    items = [(k, v) for k, v in a.items() if k not in drop]
    for k, v in a.items():
        if k in drop and v:
            issue("lossy", f"argument {k}={v} is dropped by the expansion")
            res.count("lossy")

    out_args: list[str] = []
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
                if em_name is None:
                    issue("special", f"FireRed special #{v} ({nm}) has no expansion counterpart")
                    res.count("special_unmapped")
                    em_name = f"UNMAPPED_{nm or v}"
                else:
                    res.count("special_mapped")
                out_args.append(em_name)
            else:
                out_args.append(_fmt(rom, v))
            i += 1
    if len(out_args) > len(params):
        issue("arity", f"{len(out_args)} args but the expansion macro takes {len(params)}")
        res.count("arity")
    res.count("renamed" if target != name else "direct")
    return f"\t{target} " + ", ".join(out_args) if out_args else f"\t{target}"


def translate_script(rom: Rom, cmds: list[dict], em_macros: dict[str, list[str]], res: Result) -> list[str]:
    if not cmds:
        return []
    out = [f"L_{rom.u32(0) * 0 + cmds[0]['offset'] + 0x08000000:08X}::"]
    for c in cmds:
        line = translate_command(rom, c, em_macros, res)
        if line:
            out.append(line)
    return out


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
