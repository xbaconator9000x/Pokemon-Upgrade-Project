"""What a hack's new game sets first. NewGameInitData runs one script (FireRed's sets 49 flags that hide people and things until the story wants them).
Unbound points it at a script of its own that sets some two hundred; Ash Gray wrote a text over FireRed's, and a console stops at its first byte, so that
game starts with none of them. Hacks that left it alone keep FireRed's, which the expansion has."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .rom import Rom

OWNER = "255.252"
FUNCTION, SCRIPT, RUN = (0x54A60, 0x54B70), 0x1A6481, 0x08069B48        # NewGameInitData; EventScript_ResetAllMapFlags; RunScriptImmediately
LABEL = "EventScript_ResetAllMapFlagsFrlg"


def read(rom: Rom) -> int | None:
    """Where the hack's script is; None: FireRed's own, 0: nothing that runs."""
    from . import scripts
    d = rom.data
    if rom.game_code != "BPRE" or rom.revision != 0 or len(d) < FUNCTION[1]:
        return None
    at = None
    for p in range(*FUNCTION, 2):               # ldr r0, =script; bl RunScriptImmediately
        a, b, c = struct.unpack_from("<3H", d, p)
        if a >> 8 == 0x48 and b & 0xF800 == 0xF000 and c & 0xF800 == 0xF800:
            n = (b & 0x7FF) << 12 | (c & 0x7FF) << 1
            if 0x08000000 + p + 6 + (n - (1 << 23) if n & 0x400000 else n) == RUN:
                at = struct.unpack_from("<I", d, (p + 4 & ~3) + 4 * (a & 0xFF))[0]
    if at is None or at >> 24 not in (8, 9) or (at := at - 0x08000000) >= len(d):
        return None
    if at == SCRIPT and d[at] == 0x29 and d[at:at + 147].count(b"\x29") >= 49 and d[at + 147] == 0x16:
        return None
    try:
        cmds, _ = scripts.decode_script(rom, at, scripts.defs_for(rom))
    except Exception:                           # noqa: BLE001 - not a script
        return 0
    return at if cmds and cmds[-1]["name"] in ("end", "return") or len(cmds) > 5 else 0


def pseudo_map(at: int) -> dict:
    return {"group": 255, "num": 252, "scripts_offset": None, "events": {"objects": [], "coords": [], "warps": [],
            "bgs": [{"kind": 0, "x": 0, "y": 0, "elevation": 0, "script_offset": at}]}}


def install(tree: Path, plan, at: int | None) -> dict:
    p = Path(tree) / "data/scripts/new_game.inc"
    if at is None or not p.exists():
        return {}
    label = plan.maps[OWNER]["root_label"].get(("bg", 0)) if at and OWNER in plan.maps else None
    if at and label is None:
        return {"failed": "the script has no name"}
    body = f"\tgoto {label} @ upc: the hack's own" if at else "\tend @ upc: the hack's script stops at its first byte"
    t, n = re.subn(rf"(^{LABEL}::\n).*?^\tend\n", lambda m: m[1] + body + "\n", p.read_text(), count=1, flags=re.M | re.S)
    if n:
        p.write_text(t)
    return {"script": label or "none"} if n else {"failed": f"{LABEL} not found"}
