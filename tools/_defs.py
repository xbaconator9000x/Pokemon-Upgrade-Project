import re
from pathlib import Path


def defines(path):
    raw = {}
    for l in Path(path).read_text().splitlines():
        m = re.match(r"#define\s+(\w+)\s+(.+?)\s*(//.*)?$", l)
        if m and "(" not in m[1]:
            raw[m[1]] = m[2].strip()
    vals = {}
    def ev(n, depth=0):
        if n in vals: return vals[n]
        e = raw.get(n)
        if e is None or depth > 20: return None
        e = e.strip("() ")
        if re.fullmatch(r"-?\d+|0x[0-9a-fA-F]+", e): v = int(e, 0)
        elif re.fullmatch(r"\w+", e): v = ev(e, depth + 1)
        elif re.fullmatch(r"1\s*<<\s*\d+", e): v = 1 << int(e.split("<<")[1])
        else:
            m = re.fullmatch(r"(\w+)\s*([+-])\s*(0x[0-9a-fA-F]+|\d+)", e)
            if not m: return None
            b = ev(m[1], depth + 1)
            v = None if b is None else (b + int(m[3], 0) if m[2] == "+" else b - int(m[3], 0))
        if v is not None: vals[n] = v
        return v
    for n in raw: ev(n)
    return vals


