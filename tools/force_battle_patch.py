#!/usr/bin/env python3
"""Test only: make a converted tree start a wild battle straight after boot (no intro to play through).

    python3 tools/force_battle_patch.py <tree> [--undo] [--trainer TRAINER_X --difficulty 0|1|2] [--player SPECIES_X:LEVEL:MOVE_A,MOVE_B:HP]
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
def opt(name):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else None


if "--undo" not in sys.argv:
    trainer, diff = opt("--trainer"), opt("--difficulty")
    extra = ""
    if trainer:  # a trainer battle against one of the tree's trainers, at a chosen difficulty (0 easy, 1 normal, 2 hard)
        bs = (tree / "include/battle_setup.h").read_text()
        opp = "TRAINER_BATTLE_PARAM.opponentA" if "TRAINER_BATTLE_PARAM" in bs else "gTrainerBattleOpponent_A"
        extra = ("            VarSet(B_VAR_DIFFICULTY, %s);\n            %s = %s;\n"
                 "            gBattleTypeFlags = BATTLE_TYPE_TRAINER;\n"
                 "            CreateNPCTrainerPartyFromTrainer(gEnemyParty, GetTrainerStructFromId(%s));\n" % (diff or "1", opp, trainer, trainer))
    block = """        {   // UPC TEST ONLY: force a wild battle at boot
            ZeroPlayerPartyMons();
            ZeroEnemyPartyMons();
            CreateMon(&gPlayerParty[0], SPECIES_CHARMANDER, 12, 0x1234, OTID_STRUCT_PLAYER_ID);
            GiveMonInitialMoveset(&gPlayerParty[0]);
            gPlayerPartyCount = 1;
            CreateMon(&gEnemyParty[0], SPECIES_PIDGEY, 8, 0x4321, OTID_STRUCT_RANDOM_NO_SHINY);
            CalculateMonStats(&gPlayerParty[0]); // CreateMon leaves the stats (and the HP) at 0
            CalculateMonStats(&gEnemyParty[0]);
            gBattleTypeFlags = 0;
@EXTRA@            gMain.savedCallback = CB2_InitCopyrightScreenAfterBootup;
            SetMainCallback2(CB2_InitBattle);
        }
"""
    player = opt("--player")
    if player:  # SPECIES:LEVEL:MOVE,MOVE... in place of the level 12 Charmander
        species, level, moves, hp = (player.split(":") + ["", "", ""])[:4]
        setup = "CreateMon(&gPlayerParty[0], %s, %s, 0x1234, OTID_STRUCT_PLAYER_ID);\n" % (species, level or "50")
        setup += "            GiveMonInitialMoveset(&gPlayerParty[0]);\n"
        if moves:
            for i, mv in enumerate((moves.split(",") + ["MOVE_NONE"] * 3)[:4]):
                setup += "            SetMonMoveSlot(&gPlayerParty[0], %s, %d);\n" % (mv, i)
        setup += "            CalculateMonStats(&gPlayerParty[0]);\n"
        if hp:  # start hurt, to see the AI go for a finishing move
            setup += "            { u16 hp = %d; SetMonData(&gPlayerParty[0], MON_DATA_HP, &hp); }\n" % int(hp)
        setup += "            FlagSet(FLAG_BADGE08_GET); // or a high level test Pokemon disobeys\n"
        block = block.replace("CreateMon(&gPlayerParty[0], SPECIES_CHARMANDER, 12, 0x1234, OTID_STRUCT_PLAYER_ID);\n"
                              "            GiveMonInitialMoveset(&gPlayerParty[0]);\n", setup)
    block = block.replace("@EXTRA@", extra)
    assert "        InitHeap(gHeap, HEAP_SIZE);\n    }\n}\n" in s, "intro.c does not look like the expansion's"
    s = s.replace("        InitHeap(gHeap, HEAP_SIZE);\n    }\n}\n", "        InitHeap(gHeap, HEAP_SIZE);\n" + block + "    }\n}\n", 1)
    for inc in ('#include "battle.h"', '#include "battle_main.h"', '#include "pokemon.h"', '#include "constants/species.h"', '#include "constants/opponents.h"',
                '#include "event_data.h"', '#include "constants/flags.h"', '#include "config/battle.h"', '#include "battle_setup.h"', '#include "data.h"'):
        if inc not in s:
            s = s.replace('#include "global.h"', '#include "global.h"\n' + inc, 1)
p.write_text(s)
print("force battle", "removed" if "--undo" in sys.argv else "added", "in", p)
