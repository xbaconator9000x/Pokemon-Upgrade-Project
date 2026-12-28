"""Compiles menu.c into upc/data/hard_menu.json: {screen: {code, words: {place in the code: [which address goes there, plus]}, starts: {name: place}}}"""
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).parent
out = {}
with tempfile.TemporaryDirectory() as t:
    for screen, flags in (("firered", ["-DFR"]), ("emerald", [])):
        o, b = f"{t}/m.elf", f"{t}/m.bin"
        subprocess.run(["arm-none-eabi-gcc", "-mthumb", "-mcpu=arm7tdmi", "-mthumb-interwork", "-Os", "-ffreestanding", "-fno-jump-tables", "-nostdlib", "-Wall", "-Wno-int-to-pointer-cast",
                        "-fno-toplevel-reorder", "-Wl,-Ttext=0,--no-warn-rwx-segments,-e,0", *flags, str(HERE / "menu.c"), "-lgcc", "-o", o], check=True)
        subprocess.run(["arm-none-eabi-objcopy", "-O", "binary", "-j", ".text", o, b], check=True)
        code = Path(b).read_bytes()
        assert len(code) % 4 == 0 and not re.search(r"\s\.(data|bss|rodata)\s+[1-9a-f]", subprocess.run(["arm-none-eabi-size", "-A", "-x", o], capture_output=True, text=True).stdout)
        words = {k: [n, v - 0x0B005A00 - 0x1D3A7 * n] for k in range(0, len(code), 4) for v in struct.unpack_from("<I", code, k) for n in range(1, 14) if 0 <= v - 0x0B005A00 - 0x1D3A7 * n < 64}
        assert {n for n, _ in words.values()} == set(range(1, 14 if screen == "firered" else 11)), "an address is missing: the compiler made it out of another"
        starts = {m[2]: int(m[1], 16) for m in re.finditer(r"^(\w+) \w (my_\w+)$", subprocess.run(["arm-none-eabi-nm", o], capture_output=True, text=True).stdout, re.M)}
        out[screen] = {"code": code.hex(), "words": words, "starts": starts}
        print(screen, len(code), words, starts)
(HERE.parents[1] / "upc/data/hard_menu.json").write_text(json.dumps(out) + "\n")
