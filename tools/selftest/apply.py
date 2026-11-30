#!/usr/bin/env python3
"""Add the exported-script self-test to a built expansion tree (CI only).

usage: apply.py TREE
Reads TREE/upc_selftest.json (written by `upc export`), copies upc_selftest.c into TREE/src, writes the label header
and calls UpcSelfTestTick() from the main loop's callback dispatcher."""
import json
import re
import shutil
import sys
from pathlib import Path

tree = Path(sys.argv[1])
here = Path(__file__).resolve().parent
cfg = json.loads((tree / "upc_selftest.json").read_text())
shutil.copy(here / "upc_selftest.c", tree / "src/upc_selftest.c")
(tree / "include/upc_selftest_label.h").write_text(f"#define UPC_SELFTEST_SCRIPT {cfg['script']}\n")
main = tree / "src/main.c"
s = main.read_text()
if "UpcSelfTestTick" not in s:
    s, n = re.subn(r"(static void CallCallbacks\(void\)\n\{\n)", r"\1    UpcSelfTestTick();\n", s, count=1)
    assert n == 1, "CallCallbacks not found in src/main.c"
    s = s.replace("static void CallCallbacks(void);", "static void CallCallbacks(void);\nvoid UpcSelfTestTick(void);", 1)
    main.write_text(s)
print("self-test script:", cfg["script"], "expected text bytes:", cfg["text_hex"][:40])
