"""What the abilities do that a hack's author made up and the engine has not got: written into the engine's battle code.

`export_new.add_abilities` gives such an ability a constant, a name and the hack's description. `apply` looks the name up in WHAT and adds the
effect next to the engine's own ability that works most like it. The effects are what the hack's description (and, for Portal Power, the public
source of the Complete FireRed Upgrade) says; an ability that is not in WHAT stays name and text only, and the report says so."""
from __future__ import annotations

import re
from pathlib import Path

# name in the hack, letters only -> what it does
WHAT = {
    "BULLRUSH": "rush",                 # first turn: power x 1.2, Speed x 1.5
    "FELINEPROWESS": "double_spatk",
    "SAGEPOWER": "special_lock",        # Sp. Atk x 1.5, only the first move picked
    "ORAORAORAORA": "second_punch",     # punches hit again for half
    "PARASITICWASTE": "poison_drains",  # moves that can poison give back half the damage
    "PRIMALARMOR": "half_weakness",     # super effective hits x 0.5
    "PHOENIXDOWN": "revive",            # once a battle: back up with half its HP
    "MOUNTAINEER": "no_rock",           # no damage from Rock moves and Stealth Rock
    "BONEZONE": "bones",                # bone moves ignore immunity and resistance
    "SELFSUFFICIENT": "heal_16",        # 1/16 HP each turn
    "STRIKER": "kicks",                 # kicks x 1.3
    "BLAZINGSOUL": "fire_first",        # Fire moves +1 priority at full HP
    "PORTALPOWER": "no_contact",        # moves without contact x 0.75
    "UNSTABLE": "moody",
    "COLDFRONT": "hail",
    "CACOPHONY": "no_sound",
    "ABYSSGRACE": "team_aim",           # accuracy x 1.1 for the whole team
}
KICKS = "JUMP_KICK ROLLING_KICK MEGA_KICK DOUBLE_KICK TRIPLE_KICK LOW_KICK LOW_SWEEP HIGH_JUMP_KICK BLAZE_KICK TROP_KICK THUNDEROUS_KICK TRIPLE_AXEL AXE_KICK STOMP".split()
BONES = "BONE_CLUB BONEMERANG BONE_RUSH SHADOW_BONE".split()


class _Files:
    def __init__(self, tree: Path):
        self.tree, self.text, self.missing = tree, {}, []

    def _read(self, name: str) -> str:
        f = self.tree / name
        return f.read_text() if f.exists() else ""

    def put(self, name: str, anchor: str, new: str, after: bool = False) -> bool:
        """`new` in front of (or behind) the one place that reads `anchor`."""
        t = self.text.setdefault(name, self._read(name))
        if t.count(anchor) != 1:
            self.missing.append(f"{name}: {anchor.strip().splitlines()[0]}")
            return False
        self.text[name] = t.replace(anchor, anchor + new if after else new + anchor)
        return True

    def swap(self, name: str, old: str, new: str) -> bool:
        t = self.text.setdefault(name, self._read(name))
        if t.count(old) != 1:
            self.missing.append(f"{name}: {old.strip().splitlines()[0]}")
            return False
        self.text[name] = t.replace(old, new)
        return True


UTIL, MAIN, TURN, MOVE, SCRIPT = "src/battle_util.c", "src/battle_main.c", "src/battle_end_turn.c", "src/battle_move_resolution.c", "src/battle_script_commands.c"
POWER = "    case ABILITY_IRON_FIST:\n        if (IsPunchingMove(move))\n"
ATTACK = "    case ABILITY_SLOW_START:\n        if (gBattleMons[battlerAtk].volatiles.slowStartTimer > 0 && IsBattleMovePhysical(move))\n"
DEFENCE = "    case ABILITY_FILTER:\n    case ABILITY_SOLID_ROCK:\n"
BLOCK = "    case ABILITY_SOUNDPROOF:\n        if (IsSoundMove(ctx->move))\n            battleScript = BattleScript_AbilityProtectedTarget;\n"
TIMES = "           modifier = uq4_12_multiply(modifier, UQ_4_12(%s));\n        break;\n"


def _list(name: str, moves: list[str], have: set[str]) -> str:
    cases = "".join(f"    case MOVE_{m}:\n" for m in moves if f"MOVE_{m}" in have)
    return f"static bool32 {name}(enum Move move)\n{{\n    switch (move)\n    {{\n{cases}        return TRUE;\n    default:\n        return FALSE;\n    }}\n}}\n\n"


def _one(f: _Files, a: str, what: str) -> None:
    each = "    case %s:\n" % a
    if what == "rush":
        f.put(UTIL, POWER, each + "        if (IsBattlersFirstTurn(battlerAtk))\n" + TIMES % "1.2")
        f.put(MAIN, "    // player's badge boost\n    if (!(gBattleTypeFlags & (BATTLE_TYPE_LINK", f"    if (ability == {a} && IsBattlersFirstTurn(battler))\n        speed = (speed * 150) / 100;\n\n")
    elif what == "kicks":
        f.put(UTIL, POWER, each + "        if (UpcIsKick(move))\n" + TIMES % "1.3")
    elif what in ("double_spatk", "special_lock"):
        f.put(UTIL, ATTACK, each + "        if (IsBattleMoveSpecial(move))\n            modifier = uq4_12_multiply_half_down(modifier, UQ_4_12(%s));\n        break;\n" % ("2.0" if what == "double_spatk" else "1.5"))
    elif what in ("half_weakness", "no_contact"):
        when = "ctx->typeEffectivenessModifier >= UQ_4_12(2.0)" if what == "half_weakness" else \
            "!IsMoveMakingContact(ctx->battlerAtk, ctx->battlerDef, ctx->abilities[ctx->battlerAtk], ctx->holdEffects[ctx->battlerAtk], ctx->move)"
        f.put(UTIL, DEFENCE, each + f"        if ({when})\n        {{\n            modifier = UQ_4_12({'0.5' if what == 'half_weakness' else '0.75'});\n            recordAbility = TRUE;\n        }}\n        break;\n")
    elif what in ("no_rock", "no_sound"):
        when = "ctx->moveType == TYPE_ROCK && !IsBattleMoveStatus(ctx->move)" if what == "no_rock" else "IsSoundMove(ctx->move)"
        f.put(UTIL, BLOCK, each + f"        if ({when})\n            battleScript = BattleScript_AbilityProtectedTarget;\n        break;\n")
        if what == "no_rock":
            old = "    case HAZARDS_STEALTH_ROCK:\n        if (IsBattlerAffectedByHazards(battler, holdEffect, FALSE) && ability != ABILITY_MAGIC_GUARD"
            f.swap("src/battle_switch_in.c", old, old + f" && ability != {a}")
    elif what == "bones":
        f.put(UTIL, "    // Iron Ball ignores type modifiers for flying-type mons if it is the only source of grounding\n",
              f"    if (ctx->abilities[ctx->battlerAtk] == {a} && UpcIsBone(ctx->move) && modifier < UQ_4_12(1.0))\n        modifier = UQ_4_12(1.0);\n\n")
        f.swap(UTIL, "    else if (ctx->moveType == TYPE_GROUND\n        && !IsBattlerGroundedInverseCheck(ctx->battlerDef,",
               f"    else if (ctx->moveType == TYPE_GROUND\n        && !(ctx->abilities[ctx->battlerAtk] == {a} && UpcIsBone(ctx->move))\n        && !IsBattlerGroundedInverseCheck(ctx->battlerDef,")
    elif what == "heal_16":
        f.put(UTIL, "            case ABILITY_HYDRATION:\n                if (IsBattlerWeatherAffected(", f"            case {a}:\n                if (!IsBattlerAtMaxHp(battler) && !gBattleMons[battler].volatiles.healBlockTimer)\n"
              "                {\n                    SetHealAmount(battler, GetNonDynamaxMaxHP(battler) / 16);\n                    BattleScriptCall(BattleScript_AbilityHpHeal);\n                    effect++;\n"
              "                }\n                break;\n")
        f.put(TURN, "        case ABILITY_SPEED_BOOST:\n            if (AbilityBattleEffects(ABILITYEFFECT_ENDTURN", f"        case {a}:\n")
    elif what == "team_aim":
        for rest in ("        calc = (calc * 110) / 100; // 1.1 victory", "        if (IsBattlerAlive(atkAlly))\n"):
            f.swap(UTIL, "    case ABILITY_VICTORY_STAR:\n" + rest, f"    case ABILITY_VICTORY_STAR:\n    case {a}:\n" + rest)
    elif what == "moody":
        f.put(UTIL, "            case ABILITY_MOODY:\n", f"            case {a}:\n")
        f.put(TURN, "        case ABILITY_MOODY:\n", f"        case {a}:\n")
    elif what == "hail":
        f.put(UTIL, "        case ABILITY_SNOW_WARNING:\n            if (shouldAbilityTrigger", f"        case {a}:\n            if (shouldAbilityTrigger && TryChangeWeatherWithAbility(battler, BATTLE_WEATHER_HAIL, gLastUsedAbility))\n"
              "                effect++;\n            break;\n")
    elif what == "fire_first":
        f.put(MAIN, "    else if (IsBattleMoveStatus(move) && IsAbilityAndRecord(battler, ability, ABILITY_PRANKSTER))\n",
              f"    else if (ability == {a} && IsBattlerAtMaxHp(battler) && GetMoveType(move) == TYPE_FIRE)\n    {{\n        priority++;\n    }}\n")
    elif what == "second_punch":
        f.swap(MOVE, "    if (cv->abilities[cv->battlerAtk] != ABILITY_PARENTAL_BOND\n     || gBattleStruct->numSpreadTargets > 1",
               f"    if ((cv->abilities[cv->battlerAtk] != ABILITY_PARENTAL_BOND && !(cv->abilities[cv->battlerAtk] == {a} && IsPunchingMove(cv->move)))\n     || gBattleStruct->numSpreadTargets > 1")
        f.put(UTIL, "    return B_PARENTAL_BOND_DMG >= GEN_7 ? UQ_4_12(0.25) : UQ_4_12(0.5);\n", f"    if (gBattleMons[battlerAtk].ability == {a})\n        return UQ_4_12(0.5);\n")
    elif what == "poison_drains":
        f.put(MOVE, "    switch (cv->moveEffect)\n    {\n    case EFFECT_STRENGTH_SAP:\n        if (gBattleStruct->passiveHpUpdate", f"""    if (cv->abilities[cv->battlerAtk] == {a}
     && (MoveHasAdditionalEffect(cv->move, MOVE_EFFECT_POISON) || MoveHasAdditionalEffect(cv->move, MOVE_EFFECT_TOXIC))
     && gBattleStruct->moveDamage[cv->battlerDef] > 0
     && IsBattlerTurnDamaged(cv->battlerDef, INCLUDING_SUBSTITUTES)
     && IsBattlerAlive(cv->battlerAtk)
     && !IsBattlerAtMaxHp(cv->battlerAtk)
     && !gBattleMons[cv->battlerAtk].volatiles.healBlockTimer)
    {{
        SetHealAmount(cv->battlerAtk, GetDrainedBigRootHp(cv->battlerAtk, max(1, gBattleStruct->moveDamage[cv->battlerDef] / 2)));
        gBattleCommunication[MULTISTRING_CHOOSER] = B_MSG_ABSORB;
        gEffectBattler = cv->battlerAtk;
        gBattleScripting.battler = cv->battlerDef;
        BattleScriptCall(BattleScript_EffectAbsorb);
        gBattleScripting.moveendState++;
        return MOVEEND_RESULT_RUN_SCRIPT;
    }}

""")
    elif what == "revive":
        f.swap("include/battle.h", "    u32 freezeTurns:2;\n    u32 padding:3;\n", "    u32 freezeTurns:2;\n    u32 upcRevived:1;\n    u32 padding:2;\n")
        f.put(SCRIPT, "            if (gBattleMons[battler].volatiles.neutralizingGas)\n            {\n                gBattleMons[battler].volatiles.neutralizingGas = FALSE;\n                if (!IsNeutralizingGasOnField())\n                {\n"
              "                    BattleScriptPush(gBattlescriptCurrInstr);\n", """            if (UpcCanRevive(battler))
            {
                BattleScriptPush(cmd->nextInstr);
                gBattlescriptCurrInstr = BattleScript_UpcRevive;
                return;
            }
""")
        f.put(SCRIPT, "static void Cmd_tryfaintmon(void)\n{\n", f"""// back up with half its HP, once a battle; BattleScript_UpcRevive shows it
bool32 UpcCanRevive(enum BattlerId battler)
{{
    if (IsBattlerAlive(battler) || GetBattlerAbility(battler) != {a} || GetBattlerPartyState(battler)->upcRevived)
        return FALSE;
    GetBattlerPartyState(battler)->upcRevived = TRUE;
    SetHealAmount(battler, max(1, GetNonDynamaxMaxHP(battler) / 2));
    gLastUsedAbility = {a};
    gBattlerAbility = gBattleScripting.battler = battler;
    RecordAbilityBattle(battler, {a});
    return TRUE;
}}

""")
        f.put(MOVE, "            gBattleStruct->eventState.moveEndBlock++;\n            break;\n        case FAINT_BLOCK_VICTORY_CATCH:\n", """            if (UpcCanRevive(cv->battlerDef))
            {
                gBattleStruct->eventState.moveEndBlock = 0;
                gBattleScripting.moveendState++;
                BattleScriptCall(BattleScript_UpcRevive);
                return MOVEEND_RESULT_RUN_SCRIPT;
            }

""")
        f.put("include/battle_scripts.h", "extern const u8 BattleScript_AbilityHpHeal[];\n", "extern const u8 BattleScript_UpcRevive[];\n")
        h = f.text.setdefault("include/battle_util.h", (f.tree / "include/battle_util.h").read_text())
        f.text["include/battle_util.h"] = h[:h.rindex("#endif")] + "bool32 UpcCanRevive(enum BattlerId battler);\n\n" + h[h.rindex("#endif"):]
        s = f.text.setdefault("data/battle_scripts_1.s", (f.tree / "data/battle_scripts_1.s").read_text())
        f.text["data/battle_scripts_1.s"] = s.rstrip("\n") + """

BattleScript_UpcRevive::
	pause B_WAIT_TIME_SHORT
	call BattleScript_AbilityPopUpScripting
	playanimation BS_SCRIPTING, B_ANIM_SIMPLE_HEAL
	waitanimation
	healthbarupdate BS_SCRIPTING
	datahpupdate BS_SCRIPTING, ASSURANCE_DOUBLE
	printstring STRINGID_UPCREVIVED
	waitmessage B_WAIT_TIME_LONG
	return
"""
        f.put("include/constants/battle_string_ids.h", "    STRINGID_COUNT", "    STRINGID_UPCREVIVED,\n")
        f.put("src/battle_message.c", "    [STRINGID_PKMNREGAINEDHEALTH] ", '    [STRINGID_UPCREVIVED] = COMPOUND_STRING("{B_SCR_NAME_WITH_PREFIX} got back up!"),\n')


def apply(tree: Path, new: dict[str, str]) -> dict:
    """new: {the hack's name: its constant}. -> {"working": {name: what}, "name_only": [names]}"""
    tree = Path(tree)
    f, done, left = _Files(tree), {}, []
    want = {n: (c, WHAT.get(re.sub(r"[^A-Z]", "", n.upper()))) for n, c in new.items()}
    for n, (c, what) in want.items():
        if what is None:
            left.append(n)
            continue
        before, f.missing = dict(f.text), []
        _one(f, c, what)
        if f.missing:                       # the engine reads differently there: rather nothing than half of it
            f.text = before
            left.append(f"{n} (no place in {'; '.join(f.missing)})")
        else:
            done[n] = what
    if not done:
        return {"working": {}, "name_only": left}
    have = set(re.findall(r"\bMOVE_\w+", (tree / "include/constants/moves.h").read_text()))
    head = ""
    if "kicks" in done.values():
        head += _list("UpcIsKick", KICKS, have)
    if "bones" in done.values():
        head += _list("UpcIsBone", BONES, have)
    if head:
        t = f.text[UTIL]
        k = t.index("\n", t.rindex("#include ")) + 1
        f.text[UTIL] = t[:k] + "\n" + head + t[k:]
    lock = [want[n][0] for n, w in done.items() if w == "special_lock"]
    if lock:                                # Gorilla Tactics is asked for by name wherever a move gets locked
        h = f.text.setdefault("include/battle_util.h", (tree / "include/battle_util.h").read_text())
        k = h.rindex("#endif")
        f.text["include/battle_util.h"] = h[:k] + "static inline bool32 UpcLocksMove(enum Ability ability)\n{\n    return ability == ABILITY_GORILLA_TACTICS" + "".join(f" || ability == {c}" for c in lock) + ";\n}\n\n" + h[k:]
        for p in sorted((tree / "src").glob("battle*.c")):
            name = f"src/{p.name}"
            t = f.text.get(name) or p.read_text()
            s = re.sub(r"((?:[\w\].>-]|->|\[[^\[\]]*\]|\[[^\[\]]*\[[^\[\]]*\][^\[\]]*)+(?:\(\w+(?:\[\w+\])?\))?) (==|!=) ABILITY_GORILLA_TACTICS\b", lambda m: f"{'!' if m[2] == '!=' else ''}UpcLocksMove({m[1]})", t)
            if s != t:
                f.text[name] = s
    for name, t in f.text.items():
        if (tree / name).read_text() != t:
            (tree / name).write_text(t)
    return {"working": done, "name_only": left}
