"""Compiles menu.c and page.c into upc/data/hard_menu.json: {screen: {code, words: {place in the code: [which address goes there, plus] (0: the code itself)}, starts: {name: place}}}"""
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
out = {}
with tempfile.TemporaryDirectory() as t:
    Path(f"{t}/one.ld").write_text("SECTIONS { .text 0x0C000000 : { *(.text*) *(.rodata*) . = ALIGN(4); } /DISCARD/ : { *(.comment) *(.ARM*) } }")
    rows = [line.split() for line in (HERE / "letters.txt").read_text().splitlines()]
    Path(f"{t}/letters.h").write_text("static const struct { char c; u8 w; u8 rows[11]; } letters[] = {\n" + "".join(
        "{'%s', %d, {%s}},\n" % (c, len(r[0]), ", ".join(str(int(x.replace("#", "1").replace(".", "0").ljust(8, "0"), 2)) for x in r)) for c, *r in rows) + "};\n")
    for screen, source, flags, most in (("firered", "menu.c", ["-DFR"], 13), ("emerald", "menu.c", [], 10), ("page", "page.c", [f"-I{t}"], 6)):
        o, b = f"{t}/m.elf", f"{t}/m.bin"
        subprocess.run(["arm-none-eabi-gcc", "-mthumb", "-mcpu=arm7tdmi", "-mthumb-interwork", "-Os", "-ffreestanding", "-fno-jump-tables", "-nostdlib", "-Wall", "-Wno-int-to-pointer-cast",
                        "-fno-toplevel-reorder", "-Wl,--no-warn-rwx-segments", *flags, f"-T{t}/one.ld", str(HERE / source), "-lgcc", "-o", o], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "-j", ".text", o, b], check=True)
        code = Path(b).read_bytes()
        assert len(code) % 4 == 0 and not re.search(r"\s\.(data|bss|rodata)\s+[1-9a-f]", subprocess.run(["arm-none-eabi-size", "-A", "-x", o], capture_output=True, text=True).stdout)
        words = {k: [n, v - 0x0B005A00 - 0x1D3A7 * n] for k in range(0, len(code), 4) for v in struct.unpack_from("<I", code, k) for n in range(1, 14) if 0 <= v - 0x0B005A00 - 0x1D3A7 * n < 0x500}
        words |= {k: [0, v - 0x0C000000] for k in range(0, len(code), 4) for v in struct.unpack_from("<I", code, k) if 0 <= v - 0x0C000000 < len(code)}               # its own data
        assert {n for n, _ in words.values()} - {0} == set(range(1, most + 1)), "an address is missing: the compiler made it out of another"
        starts = {m[2]: int(m[1], 16) - 0x0C000000 for m in re.finditer(r"^(\w+) \w (my_\w+)$", subprocess.run(["arm-none-eabi-nm", o], capture_output=True, text=True).stdout, re.M)}
        out[screen] = {"code": code.hex(), "words": words, "starts": starts}
        print(screen, len(code), words, starts)
(HERE.parents[1] / "upc/data/hard_menu.json").write_text(json.dumps(out) + "\n")
