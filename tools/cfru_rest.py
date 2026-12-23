"""The code changes in a CFRU hack that no published CFRU patch accounts for: python3 tools/cfru_rest.py CFRU HACK BASE MAP [DPE]"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import audit, codediff  # noqa: E402


def patch_points(cfru: Path) -> set[int]:
    pts = set()
    for name in ("hooks", "bytereplacement", "functionrewrites", "routinepointers", "repoints", "repointall"):
        p = cfru / name
        for ln in p.read_text(errors="ignore").splitlines() if p.exists() else []:
            m = re.match(r"^(?:\w+\s+)?(?:0x)?([0-9A-Fa-f]{5,8})\b(.*)", ln)
            if m and not ln.startswith("#"):
                a = int(m[1], 16) & 0x1FFFFFF
                n = max(8, len(re.findall(r"\b(?:0x)?[0-9A-Fa-f]{1,2}\b", m[2]))) if name == "bytereplacement" else 10
                pts.update(range(a - 1, a + n))
    return pts


if __name__ == "__main__":
    pts = set().union(*(patch_points(Path(p)) for p in [sys.argv[1]] + sys.argv[5:]))
    hack, base, mt = Path(sys.argv[2]).read_bytes(), Path(sys.argv[3]).read_bytes(), Path(sys.argv[4]).read_text()
    rows = [r for r in audit.audit(base, hack, mt)["rows"] if r["status"] == "review"]
    rng = codediff.function_ranges(mt, {r["function"] for r in rows}, 0x3D0000)
    n = 0
    for r in rows:
        lo, hi = rng[r["function"]]
        left = [a for a in range(lo, hi, 2) if hack[a:a + 2] != base[a:a + 2] and a not in pts and a + 1 not in pts]
        if left:
            n += 1
            runs = []
            for a in left:
                if runs and a - runs[-1][1] <= 6:
                    runs[-1][1] = a
                else:
                    runs.append([a, a])
            print(r["function"], r["class"], " ".join(f"{a:X}+{b - a + 2}" for a, b in runs[:8]), "..." if len(runs) > 8 else "")
    print(n, "of", len(rows), "routines")
