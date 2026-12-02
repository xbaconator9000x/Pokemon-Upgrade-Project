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
    syms = sorted({(int(m[1], 16) - ROM_BASE, m[2]) for m in re.finditer(r"^\s+(0x08[0-9a-f]{6})\s+([A-Za-z_]\w*)\s*$", text, re.M)})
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
