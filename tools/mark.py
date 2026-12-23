"""Record a decoded verdict in a review register: python3 tools/mark.py HACK 'Name1,Name2' VERDICT AREA 'note'.
HACK is the register name under upc/reviews (jj_qol, jj_v12, rocket, odyssey, unbound). The basis is stored as "decoded: <note>"."""
import json, sys
from pathlib import Path

def mark(hack, names, verdict, area, note):
    p = Path(__file__).resolve().parent.parent / "upc" / "reviews" / f"{hack}.json"
    r = json.loads(p.read_text())
    for n in names:
        e = r.setdefault(n, {})
        e.update(verdict=verdict, area=area, note=note, basis="decoded: " + note)
    p.write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")

if __name__ == "__main__":
    h, names, v, a, n = sys.argv[1:6]
    mark(h, names.split(","), v, a, n)
