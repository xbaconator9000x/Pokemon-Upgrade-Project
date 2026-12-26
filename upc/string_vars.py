"""CFRU's seven more text variables.

FireRed's texts have three (`{STR_VAR_1}` to 3) and names for the villains of Ruby and Sapphire that it never uses. CFRU points those
names (codes FD 07 to FD 0D) at seven more variables, and `bufferstring 5` and on fill them: "{..} joined you to take on {..}!". The
expansion wrote "EMERALD" and "AQUA" there, and what was meant for them went into the first variable.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

PLACEHOLDERS = 0x91F4               # FireRed 1.0: where GetExpandedPlaceholder holds the address of its table
SCRATCH, SIZE = 0x02022BC4, 0x1A0   # the memory they are in, lent by the battle engine; the port's carried code has a copy of it
NAMES = ("VERSION", "AQUA", "MAGMA", "ARCHIE", "MAXIE", "KYOGRE", "GROUDON")


def read(d: bytes) -> list[int] | None:
    """Where variables 5 to 11 are in that memory, or None when the names still are FireRed's."""
    if len(d) < 0x1000000 // 2 or d[0xAC:0xB0] != b"BPRE":
        return None
    t = struct.unpack_from("<I", d, PLACEHOLDERS)[0] - 0x08000000
    if not 0 < t < len(d) - 56:
        return None
    out = []
    for i, f in enumerate(struct.unpack_from("<7I", d, t + 28)):
        o = (f & ~1) - 0x08000000
        if not 0x1000 < o < len(d) - 16:
            return None
        load, take, back = struct.unpack_from("<3H", d, o)
        if load >> 8 != 0x4B or take != 0x6818 | (5 + i) << 6 or back != 0x4770:
            return None
        table = struct.unpack_from("<I", d, ((o + 4) & ~3) + (load & 0xFF) * 4)[0] - 0x08000000
        v = struct.unpack_from("<I", d, table + 4 * (5 + i))[0] - SCRATCH
        if not 0 <= v < SIZE:
            return None
        out.append(v)
    return out


def install(tree: Path, rom, dry_run: bool = False) -> dict:
    at = read(rom.data)
    if at is None:
        return {"skipped": "three text variables, as in FireRed"}
    p = Path(tree) / "src/string_util.c"
    t = p.read_text()
    if "UpcTextVar" in t:
        return {"text_variables": 3 + len(at)}
    shared = any("EWRAM_DATA u32 gUpcFrScratch[" in f.read_text(errors="replace") for f in (Path(tree) / "src").glob("upc_*.c"))
    end = "    default:\n        errorf(\"Incorrect StringVar index: %d\", index);\n"
    fns = [re.search(rf"static const u8 \*ExpandPlaceholder_{n.capitalize()}\(void\)\n\{{\n    return [^;]+;\n\}}\n", t) for n in NAMES]
    if t.count(end) != 1 or not all(fns):
        return {"failed": ["src/string_util.c"]}
    for i, m in enumerate(fns):
        t = t.replace(m[0], re.sub(r"return [^;]+;", f"return UpcTextVar({i});", m[0]))
    t = t.replace(end, "    case 5 ... 11: // UPC\n        return UpcTextVar(index - 5);\n" + end)
    mem = "extern u8 gUpcFrScratch[]; // shared with the hack's own routines" if shared else f"EWRAM_DATA u8 gUpcFrScratch[{SIZE:#x}] = {{0}};"
    own = (f"// UPC: the hack's text variables after the third\n{mem}\n\nstatic u8 *UpcTextVar(u32 i)\n{{\n    static const u16 sAt[] = {{{', '.join(map(str, at))}}};\n\n"
           "    return gUpcFrScratch + sAt[i];\n}\n\n")
    k = t.index("static const u8 *ExpandPlaceholder_")
    t = t[:k] + own + t[k:]
    if not dry_run:
        p.write_text(t)
    return {"text_variables": 3 + len(at)}
