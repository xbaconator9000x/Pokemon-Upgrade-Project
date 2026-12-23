"""inplace.py BASE HACK MAP Name [Name..]: the instructions a hack changed in place in each routine, vanilla -> hack (at most 14 a routine)."""
import re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import codediff

def load(base, hack, mp):
    b, h, t = Path(base).read_bytes(), Path(hack).read_bytes(), Path(mp).read_text()
    s = sorted({(int(a, 16) - 0x08000000, n) for a, n in re.findall(r"^\s+0x([0-9a-f]{8})\s+([A-Za-z_]\w+)\s*$", t, re.M) if a.startswith("08")})
    ends = {n: (o, s[i + 1][0] if i + 1 < len(s) else o + 0x100) for i, (o, n) in enumerate(s)}
    return b, h, ends

def changes(b, h, ends, name, cap=14):
    if name not in ends: return ["not in map"]
    lo, hi = ends[name]
    lb, lh = codediff.disassemble(b, lo, hi), codediff.disassemble(h, lo, hi)
    f = lambda L: {int(str(x).split(":")[0].strip(), 16): " ".join(str(x).split(":", 1)[1].split()) for x in L if ":" in str(x) and re.match(r"\s*[0-9a-f]+:", str(x))}
    db, dh = f(lb), f(lh)
    out = []
    for a in sorted(set(db) | set(dh)):
        o = a - 0x08000000 if a >= 0x08000000 else a
        if b[o:o + 2] != h[o:o + 2] or (db.get(a) != dh.get(a) and b[o:o + 4] != h[o:o + 4]):
            out.append(f"+{o - lo:#x} {re.sub(r'^([0-9a-f]{4} ?)+', '', db.get(a, '-'))} -> {re.sub(r'^([0-9a-f]{4} ?)+', '', dh.get(a, '-'))}")
    return out[:cap] + ([f"... {len(out)} in all"] if len(out) > cap else [])

if __name__ == "__main__":
    b, h, ends = load(*sys.argv[1:4])
    for n in sys.argv[4:]:
        print(n, "|", " ; ".join(changes(b, h, ends, n)))
