"""Rebuild upc/data/rs_battle_text.json: gen_ruby_battle_text.py POKEFIRERED POKERUBY (both built).
Which of Ruby's battle messages says what FireRed's does: the table by number, the loose strings by what they say."""
import difflib
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import battle_text as bt  # noqa: E402

NOT = re.compile(r"BattleTowerBan|SpaceIs|ApostropheS|MoveInterface|HighlightRed|YesNoChoice|gText_Win|gText_Loss|gText_Draw|PlayerThrow")

fr_, rs_ = Path(sys.argv[1]), Path(sys.argv[2])
fr, rs = (fr_ / "pokefirered.gba").read_bytes(), (rs_ / "pokeruby.gba").read_bytes()
d = json.loads(bt.DATA.read_text())


def symbols(elf):
    rows = [x.split() for x in subprocess.run(["arm-none-eabi-nm", elf], capture_output=True, text=True, check=True).stdout.splitlines()]
    return {r[2]: int(r[0], 16) - 0x08000000 for r in rows if len(r) == 3 and r[0].startswith("08")}


S, F = symbols(rs_ / "pokeruby.elf"), symbols(fr_ / "pokefirered.elf")
norm = lambda s: re.sub(r"[^a-z0-9¥?!]+", " ", re.sub(r"\{[^}]*\}", " # ", re.sub(r"\\[nlp]", " ", s or "")).lower()).strip()
table = {}
for n, (i, _) in d["table"].items():
    if i >= (S["gBattleStringsTable"] and 351):
        continue
    a = bt.decode(bt._bytes(fr, struct.unpack_from("<I", fr, F["gBattleStringsTable"] + 4 * i)[0] - 0x08000000), d["sounds"])
    b = bt.decode(bt._bytes(rs, struct.unpack_from("<I", rs, S["gBattleStringsTable"] + 4 * i)[0] - 0x08000000), d["sounds"], bt.RUBYS)
    if a is not None and b is not None and difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() > 0.5:
        table[n] = i
    else:
        print("not the same:", n, a, "|", b)
loose = {n: w for n, o in S.items() if re.match(r"BattleText_|gOtherText_|gUnknown_084|gText_", n) and (w := bt.decode(bt._bytes(rs, o) or b"\xff", d["sounds"], bt.RUBYS))}
texts, left = {}, []
for n, (rel, _) in d["texts"].items():
    if NOT.search(n):
        continue
    w = bt.decode(bt._bytes(fr, F["gBattleStringsTable"] + rel), d["sounds"])
    blanks = sorted(re.findall(r"\{B_\w+\}", w or ""))
    best = max(((difflib.SequenceMatcher(None, norm(w), norm(x)).ratio() + (0.2 if sorted(re.findall(r"\{B_\w+\}", x)) == blanks else 0), m) for m, x in loose.items()), default=(0, ""))
    if w and best[0] > 1.0 and norm(w):
        texts[n] = best[1]
    else:
        left.append((n, w))
texts |= {"gText_WhatWillPkmnDo": "BattleText_OtherMenu", "gText_BattleMenu": "BattleText_MenuOptions"}
print(len(table), "messages,", len(texts), "loose strings; left:", *left[:60], sep="\n  ")
(bt.DATA.parent / "rs_battle_text.json").write_text(json.dumps({"table": table, "texts": texts}, indent=0))
