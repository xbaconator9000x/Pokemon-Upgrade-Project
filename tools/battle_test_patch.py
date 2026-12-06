#!/usr/bin/env python3
"""Test only: make a converted tree start a wild battle when SELECT is pressed in the overworld, in a chosen Battle Mode.

    python3 tools/battle_test_patch.py <tree> modern|classic
    make firered -C <tree>

It gives the player a level 12 Charmander and starts a level 8 wild Pidgey. Drive it with tools/emu_script.c and
tools/emu_battle.keys (new game, save, Continue, then SELECT and A presses). Never part of a real conversion.
"""
import re
import sys
from pathlib import Path

tree, mode = Path(sys.argv[1]), sys.argv[2]
assert mode in ("modern", "classic", "plain")  # plain: no Battle Mode pack needed (a conversion without it)
p = tree / "src/field_control_avatar.c"
s = p.read_text()
# idempotent: take out an earlier application first
s = s.replace("extern const u8 UpcTest_Battle[];\n", "")
s = re.sub(r"    if \(input->pressedSelectButton\)\n    \{\n        UpcSetBattleMode\(\d\);\n        ScriptContext_SetupScript\(UpcTest_Battle\);\n        return TRUE;\n    \}\n", "", s)
if mode != "plain" and '#include "upc_battle_mode.h"' not in s:
    s = s.replace('#include "global.h"', '#include "global.h"\n#include "upc_battle_mode.h"', 1)
s = s.replace("int ProcessPlayerFieldInput(struct FieldInput *input)\n{", f"""extern const u8 UpcTest_Battle[];
int ProcessPlayerFieldInput(struct FieldInput *input)
{{
    if (input->pressedSelectButton)
    {{
{"" if mode == "plain" else f"        UpcSetBattleMode({1 if mode == 'modern' else 0});" + chr(10)}        ScriptContext_SetupScript(UpcTest_Battle);
        return TRUE;
    }}""", 1)
p.write_text(s)
e = tree / "data/event_scripts.s"
t = e.read_text()
if "UpcTest_Battle::" not in t:
    e.write_text(t + "\nUpcTest_Battle::\n\tgivemon SPECIES_CHARMANDER, 12\n\tsetwildbattle SPECIES_PIDGEY, 8\n\tdowildbattle\n\tend\n")
print(f"{tree}: SELECT starts a battle in {mode} mode")
