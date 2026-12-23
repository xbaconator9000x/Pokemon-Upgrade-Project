"""Which FireRed functions the expansion still has with the same signature: python3 tools/gen_relink_api.py POKEFIRERED EXPANSION OUT.json
Reads the prototypes in both trees' headers. A function whose arguments carry numbers the two games count differently (species, items,
moves, songs, flags, maps, trainers) is listed apart: upc/relink.py needs a wrapper for it."""
import json
import re
import subprocess
import sys
from pathlib import Path

PROTO = re.compile(r"^(?!typedef|#|static|\s)((?:[\w]+[\s\*]+)+?)(\w+)\s*\(([^;{}]*)\)\s*(?:__attribute__\s*\(\(.*?\)\))?;", re.M)
NUMBERED = re.compile(r"species|item|move(?!ment)|song|flag|map|trainer|metatile|ability|graphicsid|field|evo|cry|bgm|music|se\b|nature|sfx", re.I)
SAME = {"bool8": "u8", "bool16": "u16", "bool32": "u32", "s32": "s32", "int": "s32", "TaskFunc": "TaskFunc"}


def norm(t: str) -> str:
    t = re.sub(r"\b(const|struct|enum|volatile|extern|UNUSED|NOINLINE)\b", " ", t)
    m = re.match(r"\s*(\w+)\s*((?:\*\s*)*)\s*(?:const)?\s*(\w*)\s*(\[.*\])?\s*$", t)
    if not m:
        return re.sub(r"\s+", "", t)
    base = SAME.get(m[1], m[1])
    return base + "*" * (m[2].count("*") + (1 if m[4] else 0))


def protos(tree: Path) -> dict[str, tuple[str, list[str], str]]:
    out = {}
    for f in sorted((tree / "include").rglob("*.h")) + sorted((tree / "gflib").rglob("*.h")):
        t = re.sub(r"/\*.*?\*/", " ", f.read_text(errors="ignore"), flags=re.S)
        t = re.sub(r"//.*", "", t)
        for m in PROTO.finditer(t):
            args = [] if m[3].strip() in ("", "void") else m[3].split(",")
            out.setdefault(m[2], (norm(m[1] + " x"), [norm(a) for a in args], m[3]))
    return out


if __name__ == "__main__":
    a, b = protos(Path(sys.argv[1])), protos(Path(sys.argv[2]))
    same, numbered, other = [], [], {}
    for n, (ret, args, raw) in a.items():
        if n not in b:
            continue
        if (ret, args) == b[n][:2]:
            (numbered if NUMBERED.search(raw) or NUMBERED.search(n) else same).append(n)
        else:
            other[n] = [ret + "(" + ",".join(args) + ")", b[n][0] + "(" + ",".join(b[n][1]) + ")"]
    # addresses of every function named above, statics the wrappers know included, and of all variables
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from upc import relink
    nm = subprocess.run(["arm-none-eabi-nm", str(Path(sys.argv[1]) / "pokefirered.elf")], capture_output=True, text=True).stdout
    syms = [ln.split() for ln in nm.splitlines() if len(ln.split()) == 3 and not ln.split()[2].startswith("$")]
    want = set(same) | set(numbered) | set(other) | set(relink.WRAPPERS)
    addr = {n: f"{int(x, 16):#x}" for x, k, n in syms if n in want and k in "tT" and x.startswith("08")}
    ram = sorted([int(x, 16), n] for x, k, n in syms if x[:2] in ("02", "03") and k in "bBdDaA" and re.fullmatch(r"[a-zA-Z_]\w+", n) and not n.startswith("__"))
    data = {n: f"{int(x, 16):#x}" for x, k, n in syms if x.startswith("08") and k in "rRdDtTaA" and relink.ROM_DATA.fullmatch(n)}
    starts = sorted({int(x, 16) & ~1 for x, k, n in syms if k in "tT" and x.startswith("08")})
    out = {"starts": [b - a for a, b in zip([0x08000000] + starts, starts)],     # where every function begins, as steps
           "data": data, "same": sorted(same), "addr": dict(sorted(addr.items())), "ram": {n: f"{a:#x}" for a, n in ram if n in relink.RAM}, "ram_sorted": ram}
    Path(sys.argv[3]).write_text(json.dumps(out, separators=(",", ":")).replace('],"', '],\n"').replace('},"', '},\n"') + "\n")
    print(len(a), "prototypes in FireRed:", len(same), "same,", len(numbered), "with numbers,", len(other), "changed")
