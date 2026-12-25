"""Entries a hack added to a Pokemon's menu on the team screen: Nickname, and Move Relearn once a flag is set (Radical Red).

Radical Red gives FireRed's two places for mail to them: the table of entries names the words and the routine of each, and the routine that fills the menu
holds the flag."""
from __future__ import annotations

import re
from pathlib import Path

TABLE_AT, FILL_AT = 0x122D18, 0x1229FC
RELEARN = 0x080E4635            # TeachMoveRelearnerMove
FLAG_GET = 0x0806E6D1
CODE = r"""
// UPC: the hack's own entries
static void CB2_UpcNicknameDone(void)
{
    SetMonData(&gParties[B_TRAINER_PLAYER][gPartyMenu.slotId], MON_DATA_NICKNAME, gStringVar2);
    gFieldCallback2 = NULL;
    gFieldCallback = FieldCB_ReturnToFieldNoScriptCheckMusic;
    SetMainCallback2(CB2_ReturnToField); // (as the hack does)
}

static void CB2_UpcNickname(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gPartyMenu.slotId];

    GetMonData(mon, MON_DATA_NICKNAME, gStringVar3);
    GetMonData(mon, MON_DATA_NICKNAME, gStringVar2);
    DoNamingScreen(NAMING_SCREEN_NICKNAME, gStringVar2, GetMonData(mon, MON_DATA_SPECIES), GetMonGender(mon), GetMonData(mon, MON_DATA_PERSONALITY), CB2_UpcNicknameDone);
}

static void CursorCb_UpcNickname(u8 taskId)
{
    PlaySE(SE_SELECT);
    sPartyMenuInternal->exitCallback = CB2_UpcNickname;
    Task_ClosePartyMenu(taskId);
}

static void CB2_UpcRelearn(void)
{
    gSpecialVar_0x8004 = gPartyMenu.slotId;
    gInitialSummaryScreenCallback = NULL;
    gMoveRelearnerState = MOVE_RELEARNER_LEVEL_UP_MOVES;
    gRelearnMode = RELEARN_MODE_SCRIPT;
    gFieldCallback2 = NULL;
    gFieldCallback = FieldCB_ReturnToFieldNoScript;
    SetMainCallback2(CB2_InitLearnMove);
}

static void CursorCb_UpcRelearn(u8 taskId)
{
    PlaySE(SE_SELECT);
    sPartyMenuInternal->exitCallback = CB2_UpcRelearn;
    Task_ClosePartyMenu(taskId);
}

"""


def find(o) -> dict | None:
    """{"nickname": words or None, "relearn": (words, flag) or None}"""
    from .own_start_menu import _hook, _word, _words
    t = _word(o.hack, TABLE_AT) - 0x08000000
    if not 0 < t < len(o.hack) - 0x100 or t == _word(o.base, TABLE_AT) - 0x08000000 and o.hack[t:t + 0x60] == o.base[t:t + 0x60]:
        return None
    out: dict = {"nickname": None, "relearn": None}
    for i in (6, 7):
        words, fn = _words(o, _word(o.hack, t + 8 * i) - 0x08000000), _word(o.hack, t + 8 * i + 4) - 0x08000001
        if words is None or not 0 < fn < len(o.hack) - 0x80:
            continue
        lits = {_word(o.hack, p) for p in range(fn + 1 & ~3, fn + 0x80, 4)}
        if "name" in words.lower():
            out["nickname"] = words
        elif RELEARN in lits and (code := _hook(o, FILL_AT)) is not None:
            pool = [_word(o.hack, p) for p in range(code & ~3, code + 0x400, 4)]
            flag = next((pool[i - 1] for i, v in enumerate(pool) if v == FLAG_GET and i and 0x200 < pool[i - 1] < 0x4000), None)
            # the number stands before or after the routine's address in the literals
            flag = flag or next((pool[i + 1] for i, v in enumerate(pool[:-1]) if v == FLAG_GET and 0x200 < pool[i + 1] < 0x4000), None)
            if flag:
                out["relearn"] = (words, flag)
    return out if out["nickname"] or out["relearn"] else None


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    from .export_rules import flag_const
    from .resolve_strings import _esc
    f, d = Path(tree) / "src/party_menu.c", Path(tree) / "src/data/party_menu.h"
    if not f.exists() or not d.exists() or "CursorCb_UpcNickname" in (t := f.read_text()) or (g := find(o)) is None:
        return None
    h = d.read_text()

    def once(t: str, old: str, new: str) -> str:
        if t.count(old) != 1:
            raise ValueError(f"team menu: {old[:50]!r} is there {t.count(old)} times")
        return t.replace(old, new)
    t = once(t, "    MENU_FIELD_MOVES\n};", "    MENU_UPC_NICKNAME,\n    MENU_UPC_RELEARN,\n    MENU_FIELD_MOVES\n};")
    t = once(t, "    u8 actions[8];", "    u8 actions[10];")
    rows = ("    if (!InBattlePike() && gPartyMenu.menuType == PARTY_MENU_TYPE_FIELD && !GetMonData(&mons[slotId], MON_DATA_IS_EGG)) // UPC: the hack's own entries, as far as there is room\n    {\n")
    if g["nickname"]:
        rows += "        if (sPartyMenuInternal->numActions < 8)\n            AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_UPC_NICKNAME);\n"
    if g["relearn"]:
        rows += (f"        if (sPartyMenuInternal->numActions < 8 && FlagGet({flag_const(Path(tree), g['relearn'][1])}) && HasMoveToRelearn(&mons[slotId].box, MOVE_RELEARNER_LEVEL_UP_MOVES))\n"
                 "            AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_UPC_RELEARN);\n")
    end = "    AppendToList(sPartyMenuInternal->actions, &sPartyMenuInternal->numActions, MENU_CANCEL1);\n}\n"
    t = once(t, end, rows + "    }\n" + end)
    t = once(t, "static void CB2_ShowPokemonSummaryScreen(void)\n{", CODE.lstrip("\n") + "static void CB2_ShowPokemonSummaryScreen(void)\n{")
    if (Path(tree) / "include/upc_own_relearner.h").exists():       # the game's own screen for it
        t = once(t, "    SetMainCallback2(CB2_InitLearnMove);\n", "    SetMainCallback2(CB2_UpcOwnRelearner);\n")
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_own_relearner.h"\n', 1)
    # the table of entries stands in the header, before these
    k = t.index('#include "data/party_menu.h"')
    t = t[:k] + "static void CursorCb_UpcNickname(u8);\nstatic void CursorCb_UpcRelearn(u8);\n" + t[k:]
    for inc in ("field_screen_effect.h", "move_relearner.h", "naming_screen.h", "pokemon_summary_screen.h", "learn_move.h", "constants/move_relearner.h"):
        if f'#include "{inc}"' not in t and (Path(tree) / "include" / inc).exists():
            t = t.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
    row = re.search(r"^    \[MENU_SUMMARY\] .*\n", h, re.M)
    if not row:
        raise ValueError("team menu: no table of entries")
    new = "".join(f'    [{k}] = {{COMPOUND_STRING("{_esc(w or "-")}"), {fn}}},\n' for k, w, fn in (
        ("MENU_UPC_NICKNAME", g["nickname"], "CursorCb_UpcNickname"), ("MENU_UPC_RELEARN", g["relearn"] and g["relearn"][0], "CursorCb_UpcRelearn")))
    h = h[:row.end()] + new + h[row.end():]
    if not dry_run:
        f.write_text(t)
        d.write_text(h)
    return "the team menu's own entries: " + ", ".join(x for x in (g["nickname"], g["relearn"] and g["relearn"][0]) if x)
