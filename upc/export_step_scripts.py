"""Walking scripts: a variable picks a script that runs after every step the player takes (someone who follows, a chase, a hunt).

FireRed looks for a step event in TryStartStepCountScript. The public routine for this puts a jump there to a few instructions that
read the variable, look the script up in a table and hand it to ScriptContext_SetupScript. Ash Gray (variable 0x407E) and Ghost Grey
(0x500B) have one each. The scripts are exported with the maps' scripts and the port's function gets the same lookup."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .rom import Rom

STEP_FUNCTION = (0x6D698, 0x6D7A0)          # TryStartStepCountScript, FireRed 1.0
SETUP_SCRIPT, VAR_GET = 0x08069AE5, 0x0806E569
OWNER = "255.254"


def read_step_scripts(rom: Rom) -> dict:
    """{"var": variable, "scripts": {value: script offset}} or {}."""
    if rom.game_code != "BPRE" or rom.revision != 0:
        return {}
    from . import scripts
    d = rom.data
    word = lambda o: struct.unpack_from("<I", d, o)[0]
    for o in range(*STEP_FUNCTION, 4):
        f = word(o)
        if not f & 1 or f >> 24 not in (8, 9) or f < 0x08160000 or (f & 0x1FFFFFF) + 0x80 > len(d):
            continue
        f = (f & 0x1FFFFFF) - 1
        lits = [word(x) for x in range((f + 3) & ~3, f + 0x60, 4)]
        if SETUP_SCRIPT not in lits or VAR_GET not in lits:
            continue
        var = next((v for v in lits if 0x4000 <= v < 0x8000), None)
        table = next((v & 0x1FFFFFF for v in lits if v >> 24 in (8, 9) and not v & 1 and v >= 0x08160000 and (v & 0x1FFFFFF) + 256 < len(d)), None)
        if var is None or table is None:
            continue
        code = struct.unpack_from("<40H", d, f)
        first = 1 if 0x3801 in code else 0            # subs r0, #1
        most = next((h & 0xFF for h in code if h >> 8 == 0x28 and 1 < h & 0xFF < 0x80), 32 - 1 + first)      # cmp r0, #n
        defs, out = scripts.defs_for(rom), {}
        for v in range(max(first, 1), most + 1):
            at = table + 4 * (v - first)
            p = word(at)
            if at >= f > table or p >> 24 not in (8, 9) or (p & 0x1FFFFFF) >= len(d):
                continue
            try:
                cmds, _ = scripts.decode_script(rom, p & 0x1FFFFFF, defs)
            except Exception:                         # noqa: BLE001 - not a script
                continue
            if cmds and cmds[-1]["name"] in ("end", "return", "goto", "jumpstd", "gotostd", "gotonative"):
                out[v] = p & 0x1FFFFFF
        if out:
            return {"var": var, "scripts": out}
    return {}


def pseudo_map(steps: dict) -> dict:
    return {"group": 255, "num": 254, "scripts_offset": None, "events": {"objects": [], "coords": [], "warps": [],
            "bgs": [{"kind": 0, "x": i, "y": 0, "elevation": 0, "script_offset": s} for i, s in sorted(steps["scripts"].items())]}}


def install(tree: Path, plan, steps: dict) -> dict:
    p = Path(tree) / "src/field_control_avatar.c"
    if not steps or not p.exists() or OWNER not in plan.maps:
        return {}
    labels = plan.maps[OWNER]["root_label"]
    rows = {v: labels[("bg", k)] for k, v in enumerate(sorted(steps["scripts"])) if ("bg", k) in labels}
    c = p.read_text()
    m = re.search(r"^static bool8 TryStartStepCountScript\(u16 \w+\)\n\{", c, re.M)
    at = c.find("    if (SafariZoneTakeStep() == TRUE)\n        return TRUE;\n", m.end()) if m else -1
    if at < 0 or not rows:
        return {"failed": "TryStartStepCountScript not found"}
    if "sUpcStepScripts" in c:
        return {"scripts": len(rows)}
    at = c.index("return TRUE;\n", at) + len("return TRUE;\n")
    c = (c[:at] + "    if (UpcTryStepScript())\n        return TRUE;\n" + c[at:])
    decl = ("// UPC: the hack's walking scripts: a variable picks what runs after every step\n" + "".join(f"extern const u8 {x}[];\n" for x in sorted(set(rows.values())))
            + "static const u8 *const sUpcStepScripts[] =\n{\n" + "".join(f"    [{v}] = {x},\n" for v, x in rows.items()) + "};\n\n"
            f"static bool32 UpcTryStepScript(void)\n{{\n    u32 which = VarGet({steps['var']:#x});\n\n    if (which >= ARRAY_COUNT(sUpcStepScripts) || sUpcStepScripts[which] == NULL)\n"
            "        return FALSE;\n    ScriptContext_SetupScript(sUpcStepScripts[which]);\n    return TRUE;\n}\n\n")
    p.write_text(c[:m.start()] + decl + c[m.start():])
    return {"variable": hex(steps["var"]), "scripts": len(rows)}
