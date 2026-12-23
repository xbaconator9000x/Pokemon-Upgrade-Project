"""FireRed's battle script commands (argument sizes) and the script of each move effect -> upc/data/battle_scripts.json.

    python3 tools/gen_battle_script_data.py POKEFIRERED_BUILT vanilla-firered-1.0.gba OUT.json"""
import json
import re
import struct
import subprocess
import sys
from pathlib import Path

fr, rom, out = Path(sys.argv[1]), Path(sys.argv[2]).read_bytes(), Path(sys.argv[3])
size = {"byte": 1, "2byte": 2, "4byte": 4}
cmds = {}
for m in re.finditer(r"^\s*\.macro (\w+)(.*?)\n(.*?)\.endm", (fr / "asm/macros/battle_script.inc").read_text(), re.S | re.M):
    f = re.match(r"\s*\.byte (0x[0-9a-fA-F]+|\d+)\s*\n?(.*)", m[3], re.S)
    if f and int(f[1], 0) not in cmds:
        cmds[int(f[1], 0)] = [m[1], [size[x] for x in re.findall(r"^\s*\.(byte|2byte|4byte) ", f[2], re.M)]]
sym = {p[2]: int(p[0], 16) for line in subprocess.run(["arm-none-eabi-nm", str(fr / "pokefirered.elf")], capture_output=True, text=True, check=True).stdout.splitlines()
       if len(p := line.split()) == 3}
table = sym["gBattleScriptsForMoveEffects"]
names = ["BattleScript_EffectHit", "BattleScript_HitFromAtkCanceler", "BattleScript_EffectStatUp", "BattleScript_EffectStatDown", "BattleScript_MoveEnd", "BattleScript_ButItFailed"]
out.write_text(json.dumps({"literal": rom.find(struct.pack("<I", table)), "effects": list(struct.unpack_from("<214I", rom, table - 0x08000000)),
                           "labels": {hex(sym[n]): n for n in names if n in sym}, "commands": cmds}, separators=(",", ":")) + "\n")
print(len(cmds), "commands")
