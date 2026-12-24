"""Give the engine's own Emerald variables a place where a FireRed game does not already keep something.

The expansion holds both games. Its C code writes Emerald's variables by name (VAR_DAYS, VAR_BIRCH_STATE, VAR_SEEDOT_SIZE_RECORD, ...)
in a FireRed build too, and many of those numbers mean something else in FireRed: a new game's Seedot record landed in the trainer
card's fifth Pokemon icon, the daily Birch count in the Hall of Fame sticker, and the day count in the Magikarp record. The other way
round, a hack's script that reads FireRed's "box the Pokemon went to" (0x4037) got the abnormal weather's place instead.

Two repairs, both by name in vars.h, so scripts and saves that use numbers stay as they are:
- a variable that FireRed has too (TWINS) takes FireRed's number;
- every other Emerald variable the C code uses gets a place of its own in SaveBlock3.
"""
from __future__ import annotations

import re
from pathlib import Path

TWINS = ("REPEL_STEP_COUNT", "POISON_STEP_COUNTER", "ALTERING_CAVE_WILD_SET", "WONDER_NEWS_STEP_COUNTER", "ICE_STEP_COUNT", "STARTER_MON",
         "ENIGMA_BERRY_AVAILABLE", "PC_BOX_TO_SEND_MON", "FANCLUB_FAN_COUNTER", "FANCLUB_LOSE_FAN_TIMER", "NATIONAL_DEX", "CABLE_CLUB_STATE")
SAVED = (0x4020, 0x40FF)     # the part of SaveBlock1's variables both games share (below it: temporary ones and object pictures)
MARK = "// upc: the engine's own variables"
_DEF = re.compile(r"^#define[ \t]+(VAR_\w+)[ \t]+(0x[0-9A-Fa-f]+)\b", re.M)


def plan(tree: Path) -> tuple[list[str], list[str]]:
    """(names that take FireRed's number, names that need a place of their own)."""
    tree = Path(tree)
    em = {n: int(v, 16) for n, v in _DEF.findall((tree / "include/constants/vars.h").read_text())}
    fr = {n for n, _ in _DEF.findall((tree / "include/constants/vars_frlg.h").read_text())}
    twins = [f"VAR_{n}" for n in TWINS if f"VAR_{n}" in em and f"VAR_{n}_FRLG" in fr]
    used = set()
    for d in ("src", "include"):
        for f in (tree / d).rglob("*.[ch]"):
            if f.name not in ("vars.h", "vars_frlg.h", "debug.c"):
                used.update(re.findall(r"\bVAR_\w+", f.read_text(errors="replace")))
    own = [n for n, v in em.items() if SAVED[0] <= v <= SAVED[1] and n in used and n not in fr and n not in twins
           and not n.startswith("VAR_UNUSED")]
    return twins, own


def apply(tree: Path, taken=()) -> dict:
    """`taken` = the hack's own variable numbers. Run after hack_save_ids.install: this test has to come first in GetVarPointer."""
    tree = Path(tree)
    vh, gh, ev = tree / "include/constants/vars.h", tree / "include/global.h", tree / "src/event_data.c"
    t, g, e = vh.read_text(), gh.read_text(), ev.read_text()
    end, room, head = "#endif // GUARD_CONSTANTS_VARS_H", "}; /* max size 1624 bytes */", "u16 *GetVarPointer(u16 id)\n{\n"
    if MARK in t or end not in t or room not in g or head not in e:
        return {}
    twins, own = plan(tree)
    if not own:
        return {}
    base = next(b for b in range(0x7F00, 0x4100, -0x100) if not any(b <= v < b + len(own) for v in taken))
    lines = [f"{MARK} where FireRed keeps something else under the same number", "#if IS_FRLG"]
    lines += [f"#undef {n}\n#define {n} {n}_FRLG" for n in twins]
    lines += [f"#undef {n}\n#define {n} {base + i:#06x}" for i, n in enumerate(own)]
    lines += [f"#define UPC_ENGINE_VARS_START {base:#06x}", f"#define UPC_ENGINE_VARS_COUNT {len(own)}", "#endif", "", ""]
    vh.write_text(t.replace(end, "\n".join(lines) + end, 1))
    gh.write_text(g.replace(room, f"#if IS_FRLG\n    u16 upcEngineVars[{len(own)}]; // Emerald's variables the engine still writes (upc)\n#endif\n" + room, 1))
    ev.write_text(e.replace(head, head + "#if IS_FRLG\n    if (id >= UPC_ENGINE_VARS_START && id < UPC_ENGINE_VARS_START + UPC_ENGINE_VARS_COUNT)\n"
                                         "        return &gSaveBlock3Ptr->upcEngineVars[id - UPC_ENGINE_VARS_START];\n#endif\n", 1))
    return {"firered_number": twins, "own_place": own, "from": base}
