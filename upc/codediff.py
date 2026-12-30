"""Which parts of the game a hack changed, by the decomp's own module names.

The matching pokefirered build (agbcc) reproduces the retail ROM byte for byte, and its linker map says which source file
(`src/title_screen.c`, `src/main_menu.c`, ...) every byte of the ROM came from. A hack built on that ROM changes bytes in place,
so comparing the two ROMs range by range says "title_screen.o: code changed, 41 of 60 functions", which is the hack's title
screen. Functions are found from the map's symbols; a hack that moves code (repoints it into free space) shows as changed
at the old place and as new bytes in free space.
"""

from __future__ import annotations

import re
from collections import defaultdict

ROM_BASE = 0x08000000
SECTION = re.compile(r"^ (\.[\w.]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(\S+\.o)\s*$", re.M)


def parse_map(text: str) -> list[dict]:
    """Input sections of the link: [{section, addr, size, obj}], with addresses as ROM file offsets (only the ROM part)."""
    out = []
    lines = text.splitlines()
    for i, ln in enumerate(lines):
        m = re.match(r"^ (\.[\w.]+)\s*$", ln)  # a long section name sits on its own line, the numbers on the next
        if m and i + 1 < len(lines):
            m2 = re.match(r"^\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(\S+\.o)\s*$", lines[i + 1])
            if m2:
                out.append({"section": m[1], "addr": int(m2[1], 16), "size": int(m2[2], 16), "obj": m2[3]})
                continue
        m = re.match(r"^ (\.[\w.]+)\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+(\S+\.o)\s*$", ln)
        if m:
            out.append({"section": m[1], "addr": int(m[2], 16), "size": int(m[3], 16), "obj": m[4]})
    return [e for e in out if ROM_BASE <= e["addr"] < ROM_BASE + 0x2000000 and e["size"] > 0 and e["section"] in (".text", ".rodata") or
            (ROM_BASE <= e["addr"] < ROM_BASE + 0x2000000 and e["size"] > 0 and e["section"].startswith((".text", ".rodata")))]


def parse_symbols(text: str) -> list[tuple[int, str]]:
    syms = sorted({(int(m[1], 16) - ROM_BASE, m[2]) for m in re.finditer(r"^\s+(0x0[89][0-9a-f]{6})\s+([A-Za-z_]\w*)\s*$", text, re.M)})
    return syms


def module(obj: str) -> str:
    return re.sub(r"^.*?/(src|asm|data|sound|libs)/", r"\1/", obj).removesuffix(".o")


def diff(base: bytes, hack: bytes, map_text: str) -> dict:
    """{module: {code_bytes, code_changed, data_bytes, data_changed, functions: [names of changed functions]}}"""
    secs = parse_map(map_text)
    syms = parse_symbols(map_text)
    starts = [a for a, _ in syms]
    import bisect
    res: dict[str, dict] = defaultdict(lambda: {"code_bytes": 0, "code_changed": 0, "data_bytes": 0, "data_changed": 0, "functions": []})
    for s in secs:
        o = s["addr"] - ROM_BASE
        if o + s["size"] > len(base) or o + s["size"] > len(hack):
            continue
        a, b = base[o:o + s["size"]], hack[o:o + s["size"]]
        code = s["section"].startswith(".text")
        r = res[module(s["obj"])]
        r["code_bytes" if code else "data_bytes"] += s["size"]
        if a == b:
            continue
        n = sum(1 for x, y in zip(a, b) if x != y)
        r["code_changed" if code else "data_changed"] += n
        if code:
            i = bisect.bisect_left(starts, o)
            seen = set()
            while i < len(syms) and syms[i][0] < o + s["size"]:
                lo = syms[i][0]
                hi = syms[i + 1][0] if i + 1 < len(syms) else lo + 2
                hi = min(hi, o + s["size"])
                if base[lo:hi] != hack[lo:hi] and syms[i][1] not in seen:
                    seen.add(syms[i][1])
                    r["functions"].append(syms[i][1])
                i += 1
    return {m: v for m, v in sorted(res.items()) if v["code_changed"] or v["data_changed"]}


def disassemble(rom: bytes, lo: int, hi: int) -> list[str]:
    """Thumb disassembly of rom[lo:hi] (file offsets) with arm-none-eabi-objdump, one instruction per line, addresses in ROM space."""
    import subprocess
    import tempfile
    with tempfile.NamedTemporaryFile(suffix=".bin") as f:
        f.write(rom[lo:hi])
        f.flush()
        out = subprocess.run(["arm-none-eabi-objdump", "-D", "-b", "binary", "-m", "arm", "-M", "force-thumb",
                              f"--adjust-vma={ROM_BASE + lo:#x}", f.name], capture_output=True, text=True).stdout
    return [re.sub(r"\s+", " ", ln.strip()) for ln in out.splitlines() if re.match(r"^\s*[0-9a-f]+:", ln)]


def function_ranges(map_text: str, names: set[str], size: int) -> dict[str, tuple[int, int]]:
    syms = parse_symbols(map_text)
    out = {}
    for i, (a, n) in enumerate(syms):
        if n in names:
            out[n] = (a, min(syms[i + 1][0] if i + 1 < len(syms) else a + 2, size))
    return out


# ---- following the hack's changes: repointed data and in-place hooks ----------------------------------------------------

def symbol_at(syms: list[tuple[int, str]], off: int) -> str:
    """`Name` or `Name+0x10` for the global symbol at or before a ROM file offset."""
    import bisect
    i = bisect.bisect_right([a for a, _ in syms], off) - 1
    if i < 0:
        return f"0x{off:06X}"
    a, n = syms[i]
    return n if a == off else f"{n}+{off - a:#x}"


def is_free(base: bytes, off: int) -> bool:
    """True when the base ROM has nothing at this offset (erased 0xFF, or past the end): the hack's own new content."""
    return off >= len(base) or base[off:off + 16] in (b"", b"\xff" * 16)


def label(base: bytes, syms: list[tuple[int, str]], off: int) -> str:
    return f"new content at 0x{off:06X}" if is_free(base, off) else symbol_at(syms, off)


def _ldr_pc_target(h: int, at: int) -> tuple[int, int] | None:
    """Thumb `ldr rd, [pc, #imm]` at file offset `at`: (rd, literal file offset)."""
    if h & 0xF800 != 0x4800:
        return None
    return (h >> 8) & 7, ((at + 4) & ~3) + (h & 0xFF) * 4


def find_hooks(base: bytes, hack: bytes, syms: list[tuple[int, str]], lo: int, hi: int) -> list[dict]:
    """In-place hooks in rom[lo:hi]: `ldr rN, [pc, #x]; bx rN` where the hack differs from the base, and where the literal
    is a ROM address. Returns [{at, in_function, target, target_symbol}]. The target is the hack's new code."""
    out = []
    for p in range(lo, min(hi, len(hack)) - 4, 2):
        if base[p:p + 4] == hack[p:p + 4]:
            continue
        h1, h2 = int.from_bytes(hack[p:p + 2], "little"), int.from_bytes(hack[p + 2:p + 4], "little")
        ld = _ldr_pc_target(h1, p)
        if not ld or h2 != 0x4700 | (ld[0] << 3):
            continue
        lit = ld[1]
        if lit + 4 > len(hack):
            continue
        v = int.from_bytes(hack[lit:lit + 4], "little")
        if not (ROM_BASE <= v < ROM_BASE + len(hack)):
            continue
        out.append({"at": p, "in_function": symbol_at(syms, p), "target": (v & ~1) - ROM_BASE,
                    "target_symbol": label(base, syms, (v & ~1) - ROM_BASE)})
    return out


def literal_changes(base: bytes, hack: bytes, syms: list[tuple[int, str]], lo: int, hi: int) -> list[dict]:
    """Pointer words in rom[lo:hi] that point somewhere else in the hack. `old` says what the base pointed at (a decomp
    symbol, so 'the title screen background'), `new` where the hack points: free space or another symbol."""
    out = []
    for p in range(lo & ~3, min(hi, len(hack)) - 3, 4):
        a, b = int.from_bytes(base[p:p + 4], "little"), int.from_bytes(hack[p:p + 4], "little")
        if a == b or not (ROM_BASE <= a < ROM_BASE + len(base)) or not (ROM_BASE <= b < ROM_BASE + len(hack)):
            continue
        o, n = (a & ~1) - ROM_BASE, (b & ~1) - ROM_BASE
        used = not is_free(base, n)
        out.append({"at": p, "in_function": symbol_at(syms, p), "old": symbol_at(syms, o), "new": symbol_at(syms, n) if used else f"free space 0x{n:06X}",
                    "new_offset": n, "new_is_free_space": not used})
    return out


def calls(rom: bytes, syms: list[tuple[int, str]], start: int, limit: int = 400, base: bytes = b"") -> dict:
    """Walk the new code at `start` until it returns; names every `bl` target the base map knows. Returns {size, calls}."""
    lines = disassemble(rom, start, min(len(rom), start + limit * 2))
    names: list[str] = []
    n = 0
    for ln in lines:
        n += 1
        m = re.search(r"\bbl\s+0x([0-9a-f]+)", ln)
        if m:
            t = int(m[1], 16) - ROM_BASE
            nm = label(base, syms, t) if base else symbol_at(syms, t)
            if nm not in names:
                names.append(nm)
        if re.search(r"\b(bx lr|pop \{[^}]*\bpc\}|bx r\d)\b", ln) and n > 2:
            break
    return {"instructions": n, "calls": names}


def follow(base: bytes, hack: bytes, map_text: str, names: set[str] | None = None) -> dict:
    """For every function the hack changed: its repointed data words, and its in-place hooks with what the new code calls."""
    syms = parse_symbols(map_text)
    res = diff(base, hack, map_text)
    fns = {f for v in res.values() for f in v["functions"]} if names is None else names
    mod_of = {f: m for m, v in res.items() for f in v["functions"]}
    out = {}
    for n, (lo, hi) in function_ranges(map_text, fns, len(base)).items():
        lits = literal_changes(base, hack, syms, lo, hi)
        hooks = find_hooks(base, hack, syms, lo, hi)
        for h in hooks:
            h.update(calls(hack, syms, h["target"], base=base))
        if lits or hooks:
            out[n] = {"module": mod_of.get(n), "repointed": lits, "hooks": hooks}
    return out
