#!/usr/bin/env python3
"""Test only: make a converted tree start a wild battle straight after boot (no intro to play through).

    python3 tools/force_battle_patch.py <tree> [--undo]
    make firered -C <tree>
    tools/harness/boot16 <tree>/pokefirered.gba SHOTDIR tools/harness/battle.keys EWRAM

A level 12 Charmander fights a level 8 Pidgey. Never part of a real conversion; --undo takes it out again.
"""
import re
import sys
from pathlib import Path

tree = Path(sys.argv[1])
p = tree / "src/intro.c"
s = p.read_text()
s = re.sub(r"        \{   // UPC TEST ONLY: force a wild battle at boot\n.*?\n        \}\n", "", s, flags=re.S)
if "--undo" not in sys.argv:
    block = """        {   // UPC TEST ONLY: force a wild battle at boot
            ZeroPlayerPartyMons();
            ZeroEnemyPartyMons();
            CreateMon(&gPlayerParty[0], SPECIES_CHARMANDER, 12, 0x1234, OTID_STRUCT_PLAYER_ID);
            gPlayerPartyCount = 1;
            CreateMon(&gEnemyParty[0], SPECIES_PIDGEY, 8, 0x4321, OTID_STRUCT_RANDOM_NO_SHINY);
            gBattleTypeFlags = 0;
            gMain.savedCallback = CB2_InitCopyrightScreenAfterBootup;
            SetMainCallback2(CB2_InitBattle);
        }
"""
    assert "        InitHeap(gHeap, HEAP_SIZE);\n    }\n}\n" in s, "intro.c does not look like the expansion's"
    s = s.replace("        InitHeap(gHeap, HEAP_SIZE);\n    }\n}\n", "        InitHeap(gHeap, HEAP_SIZE);\n" + block + "    }\n}\n", 1)
    for inc in ('#include "battle.h"', '#include "battle_main.h"', '#include "pokemon.h"', '#include "constants/species.h"'):
        if inc not in s:
            s = s.replace('#include "global.h"', '#include "global.h"\n' + inc, 1)
p.write_text(s)
print("force battle", "removed" if "--undo" in sys.argv else "added", "in", p)
