"""Moves a hack's author made up whose effect the script reader (battle_scripts.py) can't see, because the hack's own code does the work: the
engine's effect that does what the hack's description says. Run after export_effects.

A move only gets here when the hack has it under this name and the engine has not. What is still missing is in docs/names-and-new-entries.md."""
from __future__ import annotations

import re
from pathlib import Path

from .new_abilities import UTIL, _Files

TEAM = {"target": "TARGET_USER_AND_ALLY", "ignoresSubstitute": "TRUE"}
STATUS = {"effect": "EFFECT_DOUBLE_POWER_ON_ARG_STATUS", "argument": "{ .status = STATUS1_ANY }"}
FIX = {
    # Radical Red, Unbound
    "SONIC_SLASH": {"effect": "EFFECT_ELECTRO_BALL"},                        # stronger the faster the user is
    "AQUA_FANG": {"bitingMove": "TRUE"}, "LEECH_FANG": {"bitingMove": "TRUE"},
    "DRACO_BARRAGE": {},                                                     # see dragon()
    # Odyssey
    "AD_NIHILO": {"extra": "MOVE_EFFECT_CLEAR_SMOG"},
    "STAR_DROP": {"effect": "EFFECT_LEVEL_DAMAGE"},
    "CHAIN_KILLER": STATUS, "HARVEST_PARTY": STATUS, "LEADING_BLOW": STATUS,  # the last one hits twice in the hack: the same damage
    "TITAN_KILLER": {"effect": "EFFECT_POWER_BASED_ON_TARGET_HP", "power": "120"},
    "ROYAL_ORDER": {"effect": "EFFECT_PUNISHMENT"},
    "WEIRD_POTION": {"effect": "EFFECT_HIT_ENEMY_HEAL_ALLY"},
    "KUMOGAKURE": {"effect": "EFFECT_STAT_CHANGE_HALF_HP"},
    **{m: TEAM for m in ("CHIME_BOOST", "BRIGHT_SONG", "PHALANX_GUARD", "NOBLE_ORDER", "VEIL_ORDER", "TIME_CIRCLE")},
}

# what a move does besides its effect: (whose stats, {stat: stages}, something else)
MORE = {
    "SUMMER_TANGO": ("PARTNER", {"ATK": 1, "SPATK": 1}, None), "SPRING_TANGO": ("PARTNER", {"DEF": 1, "SPDEF": 1}, None),
    "BRIGHT_SONG": ("PARTNER", {"SPEED": 1}, None), "LIFE_BALLAD": ("BOTH", {"SPEED": 1}, None),
    "LIFE_CONTROL": ("USER", {"SPEED": 1}, None), "WAKING_CHAKRA": ("USER", {"SPEED": 1}, None),
    "SHOGUN_DECOY": ("USER", {}, "FOLLOW"), "WARDING_MIST": ("USER", {}, "CURE"),
}
AFTER = {  # effect scripts that end with it: the line before their `goto BattleScript_MoveEnd`
    "BattleScript_EffectStatChange::": "trymovestatchanges", "BattleScript_RestoreHp:": "waitmessage B_WAIT_TIME_LONG",
    "BattleScript_PrintReflectLightScreenSafeguardString::": "waitmessage B_WAIT_TIME_LONG", "BattleScript_PartyHealEnd::": "waitstate",
    "BattleScript_EffectIngrain::": "waitmessage B_WAIT_TIME_LONG",
}
SCRIPTS, COMMANDS = "data/battle_scripts_1.s", "src/battle_script_commands.c"
MORE_SCRIPT = """
BattleScript_UpcMore::
	callnative BS_UpcMore
	trystatchanges BS_ATTACKER, STAT_CHANGE_SILENT_FAILURE
	return

BattleScript_UpcMoreFollow::
	printstring STRINGID_PKMNCENTERATTENTION
	waitmessage B_WAIT_TIME_LONG
	return

BattleScript_UpcMoreCure::
	healpartystatus
	waitstate
	printfromtable gPartyStatusHealStringIds
	waitmessage B_WAIT_TIME_LONG
	updatestatusicon BS_ATTACKER_WITH_PARTNER
	waitstate
	return
"""
MORE_C = """
// What some of the hack's own moves do besides their effect (upc/new_moves.py)
void BS_UpcMore(void)
{
    NATIVE_ARGS();
    static const struct { enum Move move; u8 user:1; u8 partner:1; s8 stats[NUM_BATTLE_STATS]; } sMore[] =
    {
%s    };
    enum BattlerId partner = GetPartnerBattler(gBattlerAttacker);

    gBattlescriptCurrInstr = cmd->nextInstr;
    for (u32 i = 0; i < ARRAY_COUNT(sMore); i++)
    {
        if (sMore[i].move != gCurrentMove)
            continue;
        for (enum Stat stat = STAT_ATK; stat < NUM_BATTLE_STATS; stat++)
        {
            if (sMore[i].stats[stat] == 0)
                continue;
            if (sMore[i].user)
                SetStatChange(gBattlerAttacker, stat, sMore[i].stats[stat]);
            if (sMore[i].partner && IsBattlerAlive(partner))
                SetStatChange(partner, stat, sMore[i].stats[stat]);
        }
    }
%s}
"""
SPECIAL = {
    "FOLLOW": """    if (gCurrentMove == %s && IsDoubleBattle())
    {
        gSideTimers[GetBattlerSide(gBattlerAttacker)].followmeTimer = 1;
        gSideTimers[GetBattlerSide(gBattlerAttacker)].followmeTarget = gBattlerAttacker;
        gSideTimers[GetBattlerSide(gBattlerAttacker)].followmePowder = FALSE;
        gBattlescriptCurrInstr = BattleScript_UpcMoreFollow;
    }
""",
    "CURE": """    if (gCurrentMove == %s)
        gBattlescriptCurrInstr = BattleScript_UpcMoreCure;
"""}


def more(tree: Path, names: dict[str, str]) -> bool:
    s, c = (tree / SCRIPTS).read_text(), (tree / COMMANDS).read_text()
    for label, last in AFTER.items():
        at = s.find("\n" + label)
        end = s.find("\tgoto BattleScript_MoveEnd\n", at)
        if at < 0 or end < 0 or not s[:end].rstrip().endswith(last) or "::" in s[at + len(label) + 1:end]:
            return False
        s = s[:end] + "\tcall BattleScript_UpcMore\n" + s[end:]
    rows = "".join(f"        {{ {move}, {int(MORE[n][0] != 'PARTNER')}, {int(MORE[n][0] != 'USER')}, {{ " + ", ".join(f"[STAT_{k}] = {v}" for k, v in MORE[n][1].items())
                   + " } },\n" for n, move in names.items() if MORE[n][1]) or "        { MOVE_NONE },\n"
    (tree / SCRIPTS).write_text(s.rstrip("\n") + "\n" + MORE_SCRIPT)
    (tree / COMMANDS).write_text(c.rstrip("\n") + "\n\nextern const u8 BattleScript_UpcMoreFollow[], BattleScript_UpcMoreCure[];\n"
                                 + MORE_C % (rows, "".join(SPECIAL[MORE[n][2]] % move for n, move in names.items() if MORE[n][2])))
    return True


def _set(body: str, field: str, value: str) -> str:
    new, n = re.subn(rf"^( +\.{field}\s*= )[^\n]*?,[ \t]*$", rf"\g<1>{value},", body, count=1, flags=re.M)
    return new if n else re.sub(r"^( +\.effect = [^\n]*\n)", rf"\g<1>        .{field} = {value},\n", body, count=1, flags=re.M)


def dragon(tree: Path, move: str) -> bool:
    """Hits Fairy types for normal damage, and with whichever of Attack and Sp. Atk is higher."""
    f = _Files(tree)
    f.put(UTIL, "    // Iron Ball ignores type modifiers for flying-type mons if it is the only source of grounding\n", f"    if (ctx->move == {move} && modifier == UQ_4_12(0.0) && IS_BATTLER_OF_TYPE(ctx->battlerDef, TYPE_FAIRY))\n        modifier = UQ_4_12(1.0);\n\n")
    f.put(UTIL, "    gBattleStruct->dynamicMoveCategory = DAMAGE_CATEGORY_NONE;\n\n    switch (GetMoveEffect(move))\n",
          f"    gBattleStruct->dynamicMoveCategory = DAMAGE_CATEGORY_NONE;\n    if (move == {move})\n    {{\n        gBattleStruct->dynamicMoveCategory = GetCategoryBasedOnStats(battlerAtk);\n        return;\n    }}\n\n")
    if f.missing:
        return False
    # put() leaves the anchor in place, and its first line is in the new text already
    t = f.text[UTIL].replace("        return;\n    }\n\n    gBattleStruct->dynamicMoveCategory = DAMAGE_CATEGORY_NONE;\n\n", "        return;\n    }\n\n", 1)
    (tree / UTIL).write_text(t)
    return True


def apply(rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    f = tree / "src/data/moves_info.h"
    text, done = f.read_text(), []
    if dry_run:
        return {}
    for name, fix in FIX.items():
        c = f"MOVE_UPC_{name}"
        m = re.search(rf"^    \[{c}\] =\n    \{{\n.*?^    \}},\n", text, re.S | re.M)
        if not m:
            continue
        body = m[0]
        for k, v in fix.items():
            if k == "extra":
                if "additionalEffects" not in body:
                    body = body.replace("        .battleAnimScript", f"        .additionalEffects = ADDITIONAL_EFFECTS({{\n            .moveEffect = {v},\n        }}),\n        .battleAnimScript", 1)
            else:
                body = _set(body, k, v)
        text = text[:m.start()] + body + text[m.end():]
        if name != "DRACO_BARRAGE" or dragon(tree, c):
            done.append(name)
    have = {n: f"MOVE_UPC_{n}" for n in MORE if f"[MOVE_UPC_{n}] =" in text}
    if have and more(tree, have):
        done += [n for n in have if n not in done]
    if done:
        f.write_text(text)
    return {"moves": done}
