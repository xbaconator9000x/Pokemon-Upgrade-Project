import re
from pathlib import Path


def defines(path):
    raw, own = {}, set()
    # expressions may use constants from sibling headers (flags.h uses MAX_TRAINERS_COUNT from opponents.h)
    for f in [p for p in sorted(Path(path).parent.glob("*.h")) if p != Path(path)] + [Path(path)]:
        for l in f.read_text(errors="ignore").splitlines():
            m = re.match(r"#define\s+(\w+)\s+(.+?)\s*(//.*)?$", l)
            if m and "(" not in m[1]:
                raw[m[1]] = m[2].strip()
                if f == Path(path):
                    own.add(m[1])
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
            # general integer expressions over other constants, e.g. (TRAINER_FLAGS_END + 1) or (A + B - 1)
            sub = re.sub(r"(?<![0-9A-Za-z_])[A-Za-z_]\w*", lambda t: str(ev(t[0], depth + 1)), e)
            if "None" in sub or not re.fullmatch(r"[0-9a-fA-FxX\s+\-*()<>|&]+", sub): return None
            try: v = int(eval(sub, {"__builtins__": {}}))
            except Exception: return None
        if v is not None: vals[n] = v
        return v
    for n in raw: ev(n)
    return {n: v for n, v in vals.items() if n in own}


