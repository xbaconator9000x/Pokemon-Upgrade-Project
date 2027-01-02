"""Play rules: a randomiser, a Nuzlocke, difficulty and challenges, chosen in the game itself (the option play_rules).

The screen, the randomiser and the rules are Pokemon Heart and Soul's (PokemonHnS-Development/pokehns-expansion), which has them from TheXaman's
tx_randomizer_and_challenges. Its README allows their use with credit. The adapted sources are in data/play_rules; this puts them into a tree, writes what
differs from game to game (level caps from its gym leaders, who is given away, what its scripts ask for) and hangs the rules into the engine.

Every hook is an edit of a line the engine has. One that is not found is reported, never guessed."""
from __future__ import annotations

import re
import shutil
from pathlib import Path

from .build_plan import EMERALD, party_file

DATA = Path(__file__).parent / "data/play_rules"
MAIN, SAVE = "gParties[B_TRAINER_PLAYER]", "gSaveBlock3Ptr->challengeSettings"
# Heart and Soul's caps, for a game whose gym leaders are not found
CAPS = [[11, 16, 21, 25, 31, 36, 38, 45, 56], [8, 15, 20, 23, 29, 33, 37, 42, 54]]


class Edits:
    def __init__(self, tree: Path, dry: bool):
        self.tree, self.dry, self.done, self.failed = tree, dry, 0, []

    def file(self, rel: str, *subs: tuple, include: bool = True) -> None:
        """subs: (what it is for, old text, new text[, how often it is there; 0: any number]). An old text that starts with "re:" is a pattern."""
        f = self.tree / rel
        if not f.exists():
            self.failed.append(f"{rel} is not there")
            return
        t = f.read_text()
        for what, old, new, *n in subs:
            want = n[0] if n else 1
            if old.startswith("re:"):
                t2, k = re.subn(old[3:], new, t, flags=re.M | re.S)
            else:
                k, t2 = t.count(old), t.replace(old, new)
            if k == 0 or (want and k != want):
                self.failed.append(f"{what} ({rel}: {k} places instead of {want or 'some'})")
                continue
            t, self.done = t2, self.done + 1
        if include and rel.endswith(".c") and '#include "upc_play_rules.h"' not in t:
            t = re.sub(r'(#include "global\.h"[^\n]*\n)', r'\1#include "upc_play_rules.h"\n', t, count=1)
        if not self.dry:
            f.write_text(t)


def _scripts(tree: Path) -> list[str]:
    """The scripts of this game that something on a map or another script leads to, each map's and each file's in one text. A converted game still has the
    engine's own scripts beside the hack's: what nobody can reach would only mislead."""
    kanto = not (tree / EMERALD).exists()
    maps = [f for f in sorted((tree / "data/maps").glob("*/map.json")) if ("REGION_KANTO" in f.read_text() or f.parent.name.endswith("_Frlg")) == kanto]
    files = [f.parent / "scripts.inc" for f in maps] + [f for f in sorted((tree / "data/scripts").glob("*.inc")) if f.name != "debug.inc"]
    texts = [_blocks(f.read_text(errors="ignore")) if f.exists() else {} for f in files]
    where = {label: i for i, blocks in enumerate(texts) for label in blocks}
    order = [list(blocks) for blocks in texts]
    place = {label: k for labels in order for k, label in enumerate(labels)}
    todo = [x for f in maps for x in re.findall(r'"script": "(\w+)"', f.read_text())] + [x for x in where if x.endswith("_MapScripts")]
    seen: set[str] = set()
    while todo:
        x = todo.pop()
        if x in seen or x not in where:
            continue
        seen.add(x)
        i = where[x]
        body = texts[i][x]
        todo += [y for y in set(re.findall(r"\b[A-Za-z_]\w{4,}", body)) if y in where and y not in seen]
        if not ENDS.search(body.rstrip()) and place[x] + 1 < len(order[i]):
            todo.append(order[i][place[x] + 1])
    return [t for t in ("".join(f"{x}::\n{body}" for x, body in blocks.items() if x in seen) for blocks in texts) if t]


ENDS = re.compile(r"^\s*(?:end|return|goto \w+|step_end|\.byte 0)\s*(?:@[^\n]*)?\Z", re.M)


# --- what differs from game to game -------------------------------------------------------------------------------------------------------------------------

def teams(text: str) -> dict[str, tuple[str, list[int], str]]:
    """trainers.party: constant -> (class, levels, name). The Hard teams have the same names further down; the first one counts."""
    out: dict = {}
    for m in re.finditer(r"^=== (TRAINER_\w+) ===\n(.*?)(?=^=== |\Z)", text, re.M | re.S):
        levels = [int(x) for x in re.findall(r"^Level: (\d+)", m[2], re.M)]
        if levels and m[1] not in out and "Difficulty: Hard" not in m[2]:
            c, n = (re.search(rf"^{k}: (.+)$", m[2], re.M) for k in ("Class", "Name"))
            out[m[1]] = (c[1].strip() if c else "", levels, n[1].strip() if n else "")
    return out


def _blocks(text: str) -> dict[str, str]:
    parts = re.split(r"^(\w+)::?[^\n]*\n", text, flags=re.M)
    return dict(zip(parts[1::2], parts[2::2]))


def _one_team(found: list[list[int]]) -> list[int]:
    """A leader may have a team for each difficulty, and a much higher one for a rematch: the best of those near the lowest."""
    first = min(max(x) for x in found)
    return max((x for x in found if max(x) <= first + 5), key=max)


def by_class(party: dict) -> list[list[int]]:
    """The gym leaders by what they are called, for a game whose scripts pick the trainer while it runs (Unbound's difficulties)."""
    named: dict[str, list] = {}
    for c, levels, name in party.values():
        if name and re.fullmatch(r"(Gym )?Leader( Frlg)?", c):
            named.setdefault(name, []).append(levels)
    # the engine's own leaders stay behind as names with a team of level 5
    return sorted((t for t in (_one_team(x) for x in named.values()) if max(t) > 5), key=max)[:8]


def leaders(scripts: list[str], party: dict) -> dict[int, list[int]]:
    """badge number -> levels of the leader who gives it: whoever is fought in the script that leads to its setflag."""
    out: dict[int, list] = {}
    for t in scripts:
        if "setflag FLAG_BADGE" not in t:
            continue
        blocks = _blocks(t)
        order = list(blocks)
        for label, body in blocks.items():
            for b in {int(x) for x in re.findall(r"setflag FLAG_BADGE0(\d)_GET", body)}:
                # back from the badge to the battle: who goes to this label, or runs into it
                seen, todo, found = {label}, [label], []
                while todo and not found:
                    at = todo.pop(0)
                    found = [x for x in re.findall(r"\bTRAINER_\w+", "\n".join(x for x in blocks[at].splitlines() if "trainerbattle" in x)) if x in party]
                    before = order[order.index(at) - 1] if order.index(at) else None
                    for other, text in blocks.items():
                        falls = other == before and not ENDS.search(text.rstrip())
                        if other not in seen and (re.search(rf"\b{at}\b", text) or falls):
                            seen.add(other)
                            todo.append(other)
                who = found or [x for x in re.findall(r"\bTRAINER_\w+", t) if x in party and party[x][0] == "Leader"]
                if who:
                    out.setdefault(b, []).append(max((party[x][1] for x in who), key=max))
    return {b: _one_team(x) for b, x in out.items()}


def level_caps(tree: Path, scripts: list[str]) -> tuple[list[list[int]], str]:
    party = teams(party_file(tree).read_text())
    found = leaders(scripts, party)
    if len(found) < 6:
        named = by_class(party)
        if len(named) < 6:                                                  # Ghost Grey: some only by what they are called, some only by their badge
            named = sorted([*found.values(), *(t for t in named if t not in found.values())], key=max)[:8]
        if len(named) >= 6:
            found = dict(enumerate(named))
    if len(found) < 6:
        return CAPS, f"level caps: only {len(found)} gym leaders found, so Heart and Soul's own ({', '.join(map(str, CAPS[0]))})"
    # the order they are fought in is that of their levels: the number of badges counts, not which ones
    in_order = sorted(found.values(), key=max)
    champion = [lv for c, lv, _ in party.values() if "champion" in c.lower()]
    top = max(max(lv) for lv in in_order)
    last = min((lv for lv in champion if max(lv) >= top), key=max, default=[top + 8])
    high, low = [max(lv) for lv in in_order], [min(lv) for lv in in_order]
    high += [max(last)] * (9 - len(high))
    low += [min(last)] * (9 - len(low))
    for i in range(1, 9):
        low[i] = max(low[i], low[i - 1])
    return [high[:9], low[:9]], f"level caps from {len(found)} gym leaders and the champion: {', '.join(map(str, high[:9]))}"


def given(scripts: list[str], starters: str) -> list[str]:
    """Species scripts give away. First those that wait for a choice: they are kept apart from each other."""
    choice, rest = [], []
    m = re.search(r"sStarterMon\[[^\]]*\]\s*=\s*\{(.*?)\}", starters, re.S)
    if m:
        for word in re.findall(r"\w+", m[1]):         # GRASS_STARTER is (IS_FRLG ? SPECIES_BULBASAUR : SPECIES_TREECKO)
            d = re.search(rf"^#define {word}\b([^\n]*)", starters, re.M)
            choice += re.findall(r"SPECIES_\w+", d[1] if d else word)[-1:]
    for t in scripts:
        if re.search(r"^\s*givemon\s+(?!SPECIES_)", t, re.M):              # from a variable, which a converted script may write by name here and by number there
            choice += re.findall(r"^\s*setvar\s+\w+\s*,\s*(SPECIES_\w+)", t, re.M)
        rest += re.findall(r"^\s*givemon\s+(SPECIES_\w+)", t, re.M)
    return [x for x in dict.fromkeys([*choice, *rest]) if x not in ("SPECIES_NONE", "SPECIES_EGG")][:200]


def asked_for(scripts: list[str]) -> list[str]:
    return sorted({x for t in scripts for x in re.findall(r"^\s*(?:checkitem|removeitem|checkpcitem|removepcitem)\s+(ITEM_\w+)", t, re.M)} - {"ITEM_NONE"})


def _table(kind: str, name: str, values: list[str]) -> str:
    return f"static const u16 {name}[] =\n{{\n" + "".join(f"    {v},\n" for v in values or [f"{kind}_NONE"]) + "};\n"


# --- the hooks ----------------------------------------------------------------------------------------------------------------------------------------------

def _pokemon(e: Edits) -> None:
    loop = "    for (i = 0; i < PARTY_SIZE; i++)\n"
    e.file("src/pokemon.c",
           ("shiny chance", "GET_SHINY_VALUE(value, personality) >= SHINY_ODDS", "GET_SHINY_VALUE(value, personality) >= UpcRules_ShinyOdds()"),
           ("shiny chance", "GET_SHINY_VALUE(value, personality) < SHINY_ODDS", "GET_SHINY_VALUE(value, personality) < UpcRules_ShinyOdds()", 2),
           ("player IVs", "re:(\nvoid SetBoxMonIVs\\(struct BoxPokemon \\*mon, u8 fixedIV\\)\n\\{.*?        return;\n    \\}\n)", r"\1    if (UpcRules_SetPlayerIVs(mon))" "\n        return;\n"),
           ("stats all alike", r"re:        u8 baseStat = ((?:UpcTierBase\(species, i, )?GetSpeciesBaseStat\(species, i\)\)?);", r"        u32 baseStat = GetBaseStatEqualizerValue() ?: \1;"),
           ("stats all alike", r"re:2 \* ((?:UpcTierBase\(species, STAT_HP, )?GetSpeciesBaseHP\(species\)\)?) \+ iv\[STAT_HP\]", r"2 * (GetBaseStatEqualizerValue() ?: \1) + iv[STAT_HP]"),
           ("random moves", "            if (moves[j] == learnset[i].move)\n", "            if (moves[j] == move)\n"),
           ("random moves", "        if (learnset[i].level == 0)\n            continue;\n\n        for (j = 0; j < addedMoves; j++)\n",
            "        if (learnset[i].level == 0)\n            continue;\n\n        enum Move move = RandomizeMove(learnset[i].move, species);\n"
            "        if (addedMoves == 0 && RandomizerFeatureEnabled(RANDOMIZE_LEARNSET) && gPartiesCount[B_TRAINER_PLAYER] == 0)\n"
            "            move = UpcRandomAttack(move, species); // the first one of all has to be able to win\n\n        for (j = 0; j < addedMoves; j++)\n"),
           ("random moves", "                moves[addedMoves] = learnset[i].move;", "                moves[addedMoves] = move;"),
           ("random moves", "                moves[MAX_MON_MOVES - 1] = learnset[i].move;", "                moves[MAX_MON_MOVES - 1] = move;"),
           ("random moves", "re:( == )learnset\\[i\\]\\.move\\)(\n            \\{\n                alreadyKnown = TRUE;\n                break;\n            \\}\n        \\}\n        if \\(!alreadyKnown\\)\n            move = )learnset\\[i\\]\\.move;",
            r"\1RandomizeMove(learnset[i].move, species))\2RandomizeMove(learnset[i].move, species);"),
           ("random moves", "        gMoveToLearn = learnset[sLearningMoveTableID].move;", "        gMoveToLearn = RandomizeMove(learnset[sLearningMoveTableID].move, species);", 0),
           ("party limit", "re:(\nu8 GiveCapturedMonToPlayer\\(struct Pokemon \\*mon\\)\n\\{.*?)i < PARTY_SIZE(.*?)    if \\(i >= PARTY_SIZE\\)",
            r"\1i < GetMaxPartySize()\2    if (i >= GetMaxPartySize() || (i != 0 && !DoesSpeciesPassOneTypeChallenge(GetMonData(mon, MON_DATA_SPECIES))))"),
           ("party limit", "re:(\nu32 GiveScriptedMonToPlayer\\(.*?        for \\(i = 0; i < )PARTY_SIZE(.*?        if \\(i >= )PARTY_SIZE\\)",
            r"\1GetMaxPartySize()\2GetMaxPartySize() || (i != 0 && !DoesSpeciesPassOneTypeChallenge(GetMonData(mon, MON_DATA_SPECIES))))"),
           ("player IVs", "re:(\nu32 GiveScriptedMonToPlayer\\([^\n]*\n\\{\n    u32 sentToPc;\n    u32 i = 0;\n)", r"\1    if (UpcRules_SetPlayerIVs(&mon->box))" "\n        CalculateMonStats(mon);\n"),
           ("party limit", "re:(\nbool8 IsPlayerPartyAndPokemonStorageFull\\(void\\)\n\\{\n    s32 i;\n\n    for \\(i = 0; i < )PARTY_SIZE", r"\1GetMaxPartySize()"),
           ("random abilities", "re:(\nenum Ability GetAbilityBySpecies\\(.*?)(\n    return gLastUsedAbility;\n\\})", r"\1" "\n    gLastUsedAbility = RandomizeAbility(species, abilityNum, gLastUsedAbility);" r"\2"),
           ("random types", "    return gSpeciesInfo[SanitizeSpeciesId(species)].types[slot];", "    species = SanitizeSpeciesId(species);\n    if (RandomizerFeatureEnabled(RANDOMIZE_MON_TYPES) && species != SPECIES_NONE)\n"
            "        return RandomizeMonType(species, slot);\n    return UpcRules_SpeciesType(species, slot, gSpeciesInfo[species].types[slot]);"),
           ("level cap", r"re:if \((B_RARE_CANDY_CAP(?: && B_EXP_CAP_TYPE == EXP_CAP_HARD)?)\)", r"if ((\1) || UpcRules_LevelCap())"),
           ("evolutions", "re:(\nenum Species GetEvolutionTargetSpecies\\([^\n]*\n\\{.*?)    const struct Evolution \\*evolutions = GetSpeciesEvolutions\\(species\\);\n",
            r"\1    const struct Evolution *evolutions = GetSpeciesEvolutions(RandomizeEvoMethod(species));" "\n\n    if (UpcRules_EvoLimitReached(species))\n        return SPECIES_NONE;\n"),
           ("evolutions", "re:(        return SPECIES_NONE;\n    \\}\n\n    return )targetSpecies;(\n\\}\n\nbool8 IsMonPastEvolutionLevel)", r"\1RandomizeEvolution(targetSpecies, species);\2"),
           ("player EVs", "    u32 currentEVCap = GetCurrentEVCap();\n\n    heldItem", "    u32 currentEVCap = GetCurrentEVCap();\n\n    if (UpcRules_NoEVs())\n        return;\n\n    heldItem"),
           ("random TMs", "re:(\n\\w+ CanLearnTeachableMove\\([^\n]*\n\\{\n    const u16 \\*teachableLearnset = GetSpeciesTeachableLearnset\\()species\\)", r"\1RandomizeTeachable(species))"),
           ("HMs", "re:(\nbool32 CannotForgetMove\\(enum Move move\\)\n\\{\n)", r"\1    if (UpcRules_HmHelp(move))" "\n        return FALSE;\n"))
    del loop


def _battle(e: Edits) -> None:
    e.file("src/battle_main.c",
           ("start of a battle", "re:(\nvoid CB2_InitBattle\\(void\\)\n\\{\n)", r"\1    UpcRules_BattleStart();" "\n"),
           ("end of a battle", "        RecordedBattle_SetPlaybackFinished();\n        if (gTestRunnerEnabled)\n            TestRunner_Battle_AfterLastTurn();\n\n        // Set Battle",
            "        UpcRules_BattleEnd();\n        RecordedBattle_SetPlaybackFinished();\n        if (gTestRunnerEnabled)\n            TestRunner_Battle_AfterLastTurn();\n\n        // Set Battle"))
    e.file("src/battle_setup.c",
           ("random trainers", r"re:        GenerateMonFromTrainerMon\(&party\[i\], (&trainer->party\[monIndex\]|&own), trainerGen\);\n    \}\n",
            "        struct TrainerMon other;\n        GenerateMonFromTrainerMon(&party[i], UpcRules_TrainerMon(" r"\1" ", &other, trainer, i, monsCount), trainerGen);\n    }\n    UpcRules_TrainerParty(party, monsCount);\n"),
           ("mirror", "re:(\nstatic void DoTrainerBattle\\(void\\)\n\\{.*?)(    CreateBattleStartTask)", r"\1    UpcRules_MirrorParty();" "\n" r"\2"))
    e.file("src/battle_util.c",
           ("random type chart", "re:(\nuq4_12_t GetTypeModifier\\([^\n]*\n\\{\n)", r"\1    atkType = RandomizeType(atkType);" "\n"),
           ("less escapes", "        else if (gBattleMons[battler].speed < gBattleMons[runningFromBattler].speed)\n",
            f"        else if ({SAVE}.tx_Challenges_LessEscapes)\n        {{\n            speedVar = (gBattleMons[battler].speed * 128) / (gBattleMons[runningFromBattler].speed) + (gBattleStruct->runTries * 30);\n"
            "            if (speedVar > (Random() & 0x1FF))\n                effect = TRUE;\n        }\n        else if (gBattleMons[battler].speed < gBattleMons[runningFromBattler].speed)\n"))
    e.file("src/battle_script_commands.c",
           ("level cap", "if (B_EXP_CAP_TYPE == EXP_CAP_HARD && gBattleStruct->battlerExpReward != 0)", "if ((B_EXP_CAP_TYPE == EXP_CAP_HARD || UpcRules_LevelCap()) && gBattleStruct->battlerExpReward != 0)"),
           ("Exp. multiplier", "re:(\nvoid ApplyExperienceMultipliers\\([^\n]*\n\\{(?:(?!\n\\}).)*)(\n\\})", r"\1" "\n\n    *expAmount = UpcRules_ApplyExpMultiplier(*expAmount);" r"\2"),
           ("party limit", "CalculatePlayerPartyCount() == PARTY_SIZE", "CalculatePlayerPartyCount() >= GetMaxPartySize()", 3),
           ("nicknames", "re:(static void Cmd_trygivecaughtmonnick\\(void\\)\n\\{\n    CMD_ARGS\\(\\);\n\n    switch \\(gBattleCommunication\\[MULTIUSE_STATE\\]\\)\n    \\{\n    case 0:\n)",
            r"\1        if (IsNuzlockeNicknamingActive())" "\n        {\n            gBattleCommunication[MULTIUSE_STATE] = 2;\n            BeginFastPaletteFade(3);\n            break;\n        }\n"))
    f = e.tree / "src/battle_script_commands.c"
    if not e.dry and "BS_UpcTryGiveDroppedItems" not in (t := f.read_text()):
        f.write_text(t.rstrip("\n") + DROP)
    e.file("data/battle_scripts_1.s", ("dropped items", "BattleScript_PayDayMoneyAndPickUpItems::\n\tgivepaydaymoney\n", "BattleScript_PayDayMoneyAndPickUpItems::\n\tgivepaydaymoney\n\tcallnative BS_UpcTryGiveDroppedItems\n"),
           ("dropped items", "\nBattleScript_RivalBattleLost::\n", "\nBattleScript_UpcItemDropped::\n\tprintstring STRINGID_UPCDROPPEDITEM\n\twaitmessage B_WAIT_TIME_LONG\n\treturn\n\nBattleScript_RivalBattleLost::\n"))
    e.file("include/battle_scripts.h", ("dropped items", "extern const u8 BattleScript_RivalBattleLost", "extern const u8 BattleScript_UpcItemDropped[];\nextern const u8 BattleScript_RivalBattleLost")) \
        if "BattleScript_RivalBattleLost" in (e.tree / "include/battle_scripts.h").read_text() else \
        e.file("include/battle_scripts.h", ("dropped items", "re:(#define GUARD_BATTLE_SCRIPTS_H\n)", r"\1" "\nextern const u8 BattleScript_UpcItemDropped[];\n"))
    e.file("include/constants/battle_string_ids.h", ("dropped items", "    STRINGID_COUNT", "    STRINGID_UPCDROPPEDITEM,\n    STRINGID_COUNT"))
    e.file("src/battle_message.c", ("dropped items", "re:(\n    \\[STRINGID_PLAYERPICKEDUPMONEY\\])", '\n    [STRINGID_UPCDROPPEDITEM] = COMPOUND_STRING("The wild {B_OPPONENT_MON1_NAME} dropped\\\\n{B_LAST_ITEM}!\\\\p"),' r"\1"), include=False)
    e.file("src/battle_ai_items.c", ("trainer items", "    if (IsAiVsAiBattle())\n        return FALSE;\n", f"    if ({SAVE}.tx_Challenges_NoItemTrainer)\n        return FALSE;\n\n    if (IsAiVsAiBattle())\n        return FALSE;\n"))


DROP = """

extern const u8 BattleScript_UpcItemDropped[];

// From Heart and Soul: a wild Pokemon leaves the item it held
void BS_UpcTryGiveDroppedItems(void)
{
    NATIVE_ARGS();
    enum BattlerId battler;

    if (gSaveBlock3Ptr->challengeSettings.tx_Features_WildMonDropItems && !(gBattleTypeFlags & (BATTLE_TYPE_TRAINER | BATTLE_TYPE_FIRST_BATTLE | BATTLE_TYPE_LINK)))
    {
        for (battler = B_BATTLER_1; battler < gBattlersCount; battler += 2)
        {
            gLastUsedItem = gBattleMons[battler].item;
            gBattleMons[battler].item = ITEM_NONE;
            if (gLastUsedItem != ITEM_NONE && AddBagItem(gLastUsedItem, 1))
            {
                BattleScriptCall(BattleScript_UpcItemDropped); // and back here for the other one
                return;
            }
        }
    }

    gBattlescriptCurrInstr = cmd->nextInstr;
}
"""


def _items(e: Edits) -> None:
    e.file("src/item.c",
           ("prices", "re:(\nu32 GetItemPrice\\([^\n]*\n\\{\n    return )(gItemsInfo\\[SanitizeItemId\\(itemId\\)\\]\\.price);", r"\1\2 * UpcRules_PriceMultiplier();"),
           ("prices", "re:(\nu32 GetItemSellPrice\\([^\n]*\n\\{\n    return )GetItemPrice\\(itemId\\)", r"\1gItemsInfo[SanitizeItemId(itemId)].price"),
           ("TMs", "    return gItemsInfo[SanitizeItemId(itemId)].importance;", f"    if ({SAVE}.tx_Mode_InfiniteTMs && gItemsInfo[SanitizeItemId(itemId)].pocket == POCKET_TM_HM)\n        return TRUE;\n    return gItemsInfo[SanitizeItemId(itemId)].importance;"))
    e.file("include/item_use.h", ("who may be caught", "    BALL_THROW_UNABLE_DISABLED_FLAG,\n", "    BALL_THROW_UNABLE_DISABLED_FLAG,\n    BALL_THROW_UNABLE_ONE_TYPE,\n    BALL_THROW_UNABLE_ZONE,\n    BALL_THROW_UNABLE_SPECIES,\n"))
    e.file("src/item_use.c",
           ("Escape Rope and Dig", "re:(\nbool8 CanUseDigOrEscapeRopeOnCurMap\\(void\\)\n\\{\n)", rf"\1    if ({SAVE}.tx_Difficulty_EscapeRopeDig)" "\n        return FALSE;\n\n"),
           ("who may be caught", "        return BALL_THROW_UNABLE_DISABLED_FLAG;\n\n    return BALL_THROW_ABLE;",
            "        return BALL_THROW_UNABLE_DISABLED_FLAG;\n    else if (UpcRules_BallState() != UPC_BALL_OK)\n        return BALL_THROW_UNABLE_ONE_TYPE + UpcRules_BallState() - UPC_BALL_ONE_TYPE;\n\n    return BALL_THROW_ABLE;"),
           ("who may be caught", "re:(\nstatic const u8 sText_CantThrowPokeBall_TwoMons)", '\nstatic const u8 sText_CantThrowPokeBall_OneType[] = _("That POKéMON doesn\'t fit the type\\\\nyou chose for this game!\\\\p");\n'
            'static const u8 sText_CantThrowPokeBall_Zone[] = _("You already had your encounter for\\\\nthis area!\\\\p");\nstatic const u8 sText_CantThrowPokeBall_Species[] = _("You already have a POKéMON of\\\\nthat family!\\\\p");' r"\1"),
           ("who may be caught", "re:(\n        case BALL_THROW_UNABLE_DISABLED_FLAG:\n            failStr)", "\n        case BALL_THROW_UNABLE_ONE_TYPE:\n            failStr = sText_CantThrowPokeBall_OneType;\n            cannotUse = TRUE;\n            break;\n"
            "        case BALL_THROW_UNABLE_ZONE:\n            failStr = sText_CantThrowPokeBall_Zone;\n            cannotUse = TRUE;\n            break;\n        case BALL_THROW_UNABLE_SPECIES:\n            failStr = sText_CantThrowPokeBall_Species;\n            cannotUse = TRUE;\n            break;" r"\1"),
           ("no Revives", "    case EFFECT_ITEM_REVIVE:\n        if (hp != 0)", "    case EFFECT_ITEM_REVIVE:\n        if (hp != 0 || IsNuzlockeActive())"))
    e.file("src/item_menu.c",
           ("player items", "re:(\nstatic void ItemMenu_UseInBattle\\(u8 taskId\\)\n\\{\n)", '\nstatic const u8 sText_NoItemsInBattle[] = _("Battle items are not allowed\\\\nunder the rules you chose!");\n' r"\1"
            f"    if ({SAVE}.tx_Challenges_NoItemPlayer && GetItemPocket(gSpecialVar_ItemId) != POCKET_POKE_BALLS)\n    {{\n        RemoveContextWindow();\n        DisplayItemMessage(taskId, FONT_NORMAL, sText_NoItemsInBattle, HandleErrorMessage);\n        return;\n    }}\n\n"))
    e.file("src/party_menu.c",
           ("level cap", "if (!(B_RARE_CANDY_CAP && sInitialLevel >= GetCurrentLevelCap()))", "if (!((B_RARE_CANDY_CAP || UpcRules_LevelCap()) && sInitialLevel >= GetCurrentLevelCap()))"),
           ("player EVs, no Revives", "re:(\nvoid ItemUseCB_Medicine\\(.*?    if \\()(NotUsingHPEVItemOnShedinja\\(mon, item\\) == FALSE)\\)",
            r"\1(UpcRules_NoEVs() && GetItemEffectType(item) >= ITEM_EFFECT_ATK_EV && GetItemEffectType(item) <= ITEM_EFFECT_DEF_EV)"
            "\n     || (IsNuzlockeActive() && GetMonData(mon, MON_DATA_HP) == 0)\n     || " r"\2)"))


def _world(e: Edits) -> None:
    e.file("src/wild_encounter.c",
           ("random wild Pokemon", r"re:    CreateWildMon\((wildMonInfo->wildPokemon\[wildMonIndex\]\.species|upcSpecies), level\);", r"    CreateWildMon(RandomizeWildEncounter(\1, area, wildMonIndex), level);"),
           ("random wild Pokemon", "    UpdateChainFishingStreak();\n    CreateWildMon(wildMonSpecies, level);", "    wildMonSpecies = RandomizeWildEncounter(wildMonSpecies, WILD_AREA_FISHING, wildMonIndex);\n    UpdateChainFishingStreak();\n    CreateWildMon(wildMonSpecies, level);"))
    e.file("src/script_pokemon_util.c",
           ("random Pokemon on the map", "re:(\nvoid CreateScriptedWildMon\\([^\n]*\n\\{\n    u8 heldItem\\[2\\];\n)", r"\1" "\n    species = RandomizeFixedEncounterMon(species);\n"),
           ("random Pokemon on the map", "re:(\nvoid CreateScriptedDoubleWildMon\\([^\n]*\n\\{\n)", r"\1    species1 = RandomizeFixedEncounterMon(species1);" "\n    species2 = RandomizeFixedEncounterMon(species2);\n"),
           ("random presents", "re:(\nu32 ScriptGiveMon\\([^\n]*\n\\{\n    struct Pokemon mon;\n    u8 heldItem\\[2\\];\n)", r"\1" "\n    species = RandomizeStarterAndGiftMon(species);\n"),
           ("random presents", "    u32 flags                 = ScriptReadWord(ctx);\n", "    u32 flags                 = ScriptReadWord(ctx);\n    if (side == B_SIDE_PLAYER)\n        monTemplate.species = RandomizeStarterAndGiftMon(monTemplate.species);\n"
            "    else\n        monTemplate.species = RandomizeFixedEncounterMon(monTemplate.species);\n"),
           ("the dead stay dead", "            if (GetBoxMonData(boxMon, MON_DATA_SANITY_HAS_SPECIES))\n                HealBoxPokemon(boxMon);", "            if (GetBoxMonData(boxMon, MON_DATA_SANITY_HAS_SPECIES) && !IsBoxMonNuzlockeDead(boxMon))\n                HealBoxPokemon(boxMon);"))
    e.file("src/starter_choose.c", ("random starters", "GetStarterPokemon(gTasks[taskId].tStarterSelection)", "RandomizeStarterAndGiftMon(GetStarterPokemon(gTasks[taskId].tStarterSelection))", 0),
           ("random starters", "enum Species species = GetStarterPokemon(selection);", "enum Species species = RandomizeStarterAndGiftMon(GetStarterPokemon(selection));"))
    raw = "    u32 raw = ScriptReadHalfword(ctx);\n"
    e.file("src/scrcmd.c",
           ("random presents", "re:(\nbool8 ScrCmd_showmonpic\\([^\n]*\n\\{\n)    enum Species species = VarGet\\(ScriptReadHalfword\\(ctx\\)\\);", r"\1" + raw + "    enum Species species = UpcScriptSpecies(raw, VarGet(raw));"),
           ("random presents", "re:(\nbool8 ScrCmd_bufferspeciesname\\([^\n]*\n\\{\n    u8 stringVarIndex = ScriptReadByte\\(ctx\\);\n)    enum Species species = VarGet\\(ScriptReadHalfword\\(ctx\\)\\) & OBJ_EVENT_MON_SPECIES_MASK;",
            r"\1" + raw + "    enum Species species = UpcScriptSpecies(raw, VarGet(raw) & OBJ_EVENT_MON_SPECIES_MASK);"),
           ("party limit", "    gSpecialVar_Result = CalculatePlayerPartyCount();\n", "    gSpecialVar_Result = UpcRules_ScriptPartyCount();\n"),
           ("HMs", "re:(\nbool8 ScrCmd_checkfieldmove\\((?:(?!\n\\}).)*)(\n    return FALSE;\n\\})", r"\1"
            "\n    if (gSpecialVar_Result == PARTY_SIZE && UpcRules_HmHelp(move))\n    {\n        for (u32 i = 0; i < gPartiesCount[B_TRAINER_PLAYER]; i++)\n        {\n"
            "            if (!GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_IS_EGG))\n            {\n                gSpecialVar_Result = i;\n"
            "                gSpecialVar_0x8004 = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES);\n                break;\n            }\n        }\n    }\n" r"\2"))
    e.file("src/field_player_avatar.c", ("HMs", "    if (!TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))\n    {\n        for (i = 0; i < PARTY_SIZE; i++)",
            "    if (!TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))\n    {\n        if (UpcRules_HmHelp(MOVE_SURF))\n            return TRUE;\n        for (i = 0; i < PARTY_SIZE; i++)"))
    e.file("data/specials.inc", ("healing", "\tdef_special HealPlayerParty\n", "\tdef_special HealPlayerParty, UpcScriptHealParty\n"), ("party limit", "\tdef_special CalculatePlayerPartyCount\n", "\tdef_special CalculatePlayerPartyCount, UpcRules_ScriptPartyCount\n"))
    e.file("data/scripts/obtain_item.inc",
           ("random items", "re:(\nStd_ObtainItem::\n)", r"\1" "\tcallnative UpcRandomizeGivenItem\n"),
           ("random items", "re:(\nStd_FindItem::\n\tlock\n\tfaceplayer\n\twaitse\n)", r"\1" "\tcallnative UpcRandomizeFoundItem\n"),
           ("random items", "re:(\n\tgoto_if_eq VAR_0x8005, 0, EventScript_TryPickUpHiddenCoins\n)", r"\1" "\tcallnative UpcRandomizeHiddenItem\n"))
    for rel, label in (("data/scripts/pkmn_center_nurse.inc", "Common_EventScript_PkmnCenterNurse"), ("data/scripts/pkmn_center_nurse_frlg.inc", "EventScript_PkmnCenterNurse_Frlg")):
        first = "\tlock\n\tfaceplayer\n" if "Frlg" not in label else ""
        e.file(rel, ("healing", f"{label}::\n{first}", f"{label}::\n{first}\tcallnative UpcNurseMayHeal\n\tgoto_if_eq VAR_RESULT, FALSE, {label}_Upc\n"))
        f, say = e.tree / rel, "msgbox" if "Frlg" in label else "message"     # Emerald's callers wait for the button themselves
        if not e.dry and f"{label}_Upc::" not in f.read_text():
            f.write_text(f.read_text().rstrip("\n") + f'\n\n{label}_Upc::\n\t{say} {label}_UpcText\n\treturn\n\n{label}_UpcText:\n\t.string "I\'m sorry. Under the rules you chose,\\n"\n\t.string "we can\'t heal your POKéMON.$"\n')
    e.file("src/overworld.c", ("the end of a hard Nuzlocke", "        StopMapMusic();\n        ResetSafariZoneFlag_();\n        DoWhiteOut();",
            "        StopMapMusic();\n        if (UpcRules_WhiteOutEndsGame())\n        {\n            ClearSaveData();\n            DoSoftReset();\n        }\n        ResetSafariZoneFlag_();\n        DoWhiteOut();"))
    e.file("src/egg_hatch.c",
           ("random Eggs", "re:(\nstatic void AddHatchedMonToParty\\(.*?    species = GetMonData\\(mon, MON_DATA_SPECIES\\);\n)", r"\1    if (RandomizeEggMon(species) != species)" "\n    {\n        species = RandomizeEggMon(species);\n        SetMonData(mon, MON_DATA_SPECIES, &species);\n"
            "        SetMonData(mon, MON_DATA_EXP, &gExperienceTables[gSpeciesInfo[species].growthRate][EGG_HATCH_LEVEL]);\n        GiveMonInitialMoveset(mon);\n    }\n    UpcRules_EggHatched();\n"),
           ("nicknames", "        // Handle the nickname prompt input\n        switch (Menu_ProcessInputNoWrapClearOnChoose())", "        // Handle the nickname prompt input\n        switch (IsNuzlockeNicknamingActive() ? 0 : Menu_ProcessInputNoWrapClearOnChoose())"))
    e.file("src/daycare.c", ("Eggs in a Nuzlocke", "        else\n        {\n            gSpecialVar_0x8004 = i;\n            return TRUE;", "        else if (UpcRules_EggMayHatch())\n        {\n            gSpecialVar_0x8004 = i;\n            return TRUE;"))
    e.file("src/naming_screen.c", ("nicknames", "re:(\nstatic bool8 KeyboardKeyHandler_OK\\(u8 input\\)\n\\{\n    TryStartButtonFlash\\(BUTTON_OK, TRUE, FALSE\\);\n)",
            r"\1    if (IsNuzlockeNicknamingActive() && GetTextEntryPosition() == 0 && (sNamingScreen->templateNum == NAMING_SCREEN_CAUGHT_MON || sNamingScreen->templateNum == NAMING_SCREEN_NICKNAME))" "\n        return FALSE;\n"))
    e.file("src/evolution_scene.c", ("party limit", "gPartiesCount[B_TRAINER_PLAYER] < PARTY_SIZE", "gPartiesCount[B_TRAINER_PLAYER] < GetMaxPartySize()", 0),
           ("evolutions", "            SetMonData(mon, MON_DATA_SPECIES, (void *)(&gTasks[taskId].tPostEvoSpecies));\n            SetMonData(mon, MON_DATA_EVOLUTION_TRACKER, &zero);\n            CalculateMonStats(mon);\n            EvolutionRenameMon(mon, gTasks[taskId].tPreEvoSpecies",
            "            if (gSpeciesInfo[gTasks[taskId].tPreEvoSpecies].growthRate != gSpeciesInfo[gTasks[taskId].tPostEvoSpecies].growthRate)\n            {\n                // a random evolution may grow at another pace: it keeps its level\n"
            "                u32 exp = gExperienceTables[gSpeciesInfo[gTasks[taskId].tPostEvoSpecies].growthRate][GetMonData(mon, MON_DATA_LEVEL)];\n                SetMonData(mon, MON_DATA_EXP, &exp);\n            }\n"
            "            SetMonData(mon, MON_DATA_SPECIES, (void *)(&gTasks[taskId].tPostEvoSpecies));\n            SetMonData(mon, MON_DATA_EVOLUTION_TRACKER, &zero);\n            CalculateMonStats(mon);\n            EvolutionRenameMon(mon, gTasks[taskId].tPreEvoSpecies", 0))
    e.file("src/caps.c", ("level cap", "re:(\nu32 GetCurrentLevelCap\\(void\\)\n\\{\n)", r"\1    if (UpcRules_LevelCap())" "\n        return UpcRules_LevelCap();\n\n"))


def _types(e: Edits) -> None:
    """The hack's own Pokedex and summary read the types off the table"""
    at = r"re:gSpeciesInfo\[((?:[^\[\]\n]|\[[^\]\n]*\])+)\]\.types\[(\w+)\]"
    for f in sorted((e.tree / "src").glob("*.c")):
        if f.name not in ("pokemon.c", "upc_randomizer.c") and re.search(at[3:], f.read_text(errors="surrogateescape")):
            e.file(f"src/{f.name}", ("random types", at, r"GetSpeciesType(\1, \2)", 0), include=False)
    e.file("src/pokemon.c", ("random types", "    if (gSpeciesInfo[species].types[0] == type\n     || gSpeciesInfo[species].types[1] == type)", "    if (GetSpeciesType(species, 0) == type\n     || GetSpeciesType(species, 1) == type)"))


def _mode(e: Edits) -> None:
    """Heart and Soul's MODE: rules of battle the player picks. Its Pokemon's moves by generation, other abilities for legendaries and mints in a shop belong to that game."""
    e.file("src/pokemon.c",
           ("Sitrus Berry", "                        // Only restore HP if not at max health\n", "                        dataUnsigned = UpcRules_SitrusHeal(item, maxHP, dataUnsigned);\n\n                        // Only restore HP if not at max health\n"))
    e.file("include/move.h", ("Fairy moves", "re:(static inline enum Type GetMoveType\\(enum Move moveId\\)\n\\{\n    return )(gMovesInfo\\[SanitizeMoveId\\(moveId\\)\\]\\.type);",
                              r"enum Type UpcRules_MoveType(u16 move, enum Type type); // src/upc_play_rules.c" "\n\n" r"\1UpcRules_MoveType(moveId, \2);"), include=False)
    e.file("src/battle_util.c",
           ("physical and special", "re:(\nenum DamageCategory GetBattleMoveCategory\\((?:(?!\n\\}).)*?    if \\()B_PHYSICAL_SPECIAL_SPLIT < GEN_4\\)", r"\1UpcRules_SplitByType(B_PHYSICAL_SPECIAL_SPLIT < GEN_4))"),
           ("Sturdy", "GetConfig(B_STURDY) >= GEN_5", "UpcRules_Sturdy(GetConfig(B_STURDY) >= GEN_5)", 0))
    for f in ("src/battle_ai_util.c", "src/battle_ai_switch.c"):
        e.file(f, ("Sturdy", "GetConfig(B_STURDY) >= GEN_5", "UpcRules_Sturdy(GetConfig(B_STURDY) >= GEN_5)", 0))
    e.file("src/battle_set_effect.c", ("recharging", "B_SKIP_RECHARGE == GEN_1 && !IsBattlerAlive", "UpcRules_NoRecharge(B_SKIP_RECHARGE == GEN_1) && !IsBattlerAlive"))
    e.file("src/ow_abilities.c", ("Synchronize", "    if (!(sSynchronizeModes[origin](species)))\n        return NATURE_RANDOM;\n",
                                  "    if (UpcRules_SynchronizeMode() != 0)\n    {\n        if (origin != WILDMON_ORIGIN || (UpcRules_SynchronizeMode() == 1 && Random() % 2))\n            return NATURE_RANDOM;\n    }\n"
                                  "    else if (!(sSynchronizeModes[origin](species)))\n    {\n        return NATURE_RANDOM;\n    }\n"))
    e.file("src/battle_hold_effects.c", ("Sitrus Berry", "re:(\nstatic enum ItemEffect ItemHealHp\\(.*?            healAmount = GetItemHoldEffectParam\\(itemId\\);\n)", r"\1        healAmount = UpcRules_SitrusHeal(itemId, GetNonDynamaxMaxHP(battler), healAmount);" "\n"))
    e.file("src/battle_script_commands.c", ("Sitrus Berry", "        if (hp + healAmount > maxHP)\n            healAmount = maxHP - hp;\n", "        healAmount = UpcRules_SitrusHeal(gLastUsedItem, maxHP, healAmount);\n        if (hp + healAmount > maxHP)\n            healAmount = maxHP - hp;\n"))
    e.file("src/battle_ai_switch.c", ("Sitrus Berry", "            itemHeal = GetItemHoldEffectParam(aiItem);\n", "            itemHeal = UpcRules_SitrusHeal(aiItem, maxHP, GetItemHoldEffectParam(aiItem));\n"),
           ("Sitrus Berry", "re:(    case HOLD_EFFECT_RESTORE_PCT_HP:\n.*?                itemHeal = 1;\n)", r"\1            itemHeal = UpcRules_SitrusHeal(aiItem, maxHP, itemHeal);" "\n"))


def _credits(e: Edits) -> None:
    """Their names in the game's own credits: a line on the engine's page in FireRed's, and in Emerald's, which has no such page, one for both"""
    f = e.tree / "src/credits_frlg.c"
    if (e.tree / EMERALD).exists():
        e.file("src/data/credits.h", ("credits", "    PAGE_COUNT\n", "    PAGE_UPC,\n    PAGE_COUNT\n"),
               ("credits", "re:(\nstatic const struct CreditsEntry sCreditsEntry_EmptyString )", "".join(
                   f'\nstatic const struct CreditsEntry sCreditsEntry_Upc{i} = {{ 0, {"TRUE" if head else "FALSE"}, COMPOUND_STRING("{text}")}};' for i, (head, text) in enumerate(PAGE)) + r"\1"),
               ("credits", "re:(    \\[PAGE_EXECUTIVE_PRODUCERS_2\\] =\n?\\s*\\{.*?\\},?\n)(?=\\};)", r"\1    [PAGE_UPC] = {" + ", ".join(f"&sCreditsEntry_Upc{i}" for i in range(5)) + "},\n"), include=False)
    elif f.exists() and "by RHH and pret" in f.read_text():
        e.file("src/credits_frlg.c", ("credits", r'COMPOUND_STRING("\nPokémon Upgrade Project\n\n\n\n\n"), COMPOUND_STRING("\n\npokeemerald-expansion\nby RHH and pret\n\n\n")',
               r'COMPOUND_STRING("Pokémon Upgrade Project\n\n\n\n\n\n"), COMPOUND_STRING("\npokeemerald-expansion\nby RHH and pret\nplay rules by Heart & Soul,\nafter TheXaman\n\n")'), include=False)


PAGE = [(True, "Engine: pokeemerald-expansion"), (False, "RHH, pret"), (False, ""), (True, "Play rules"), (False, "Pokémon Heart & Soul, TheXaman")]


def _poison(e: Edits) -> None:
    e.file("src/field_control_avatar.c", ("poison", "#if OW_POISON_DAMAGE < GEN_5", "#if TRUE // UPC: the play rules can turn it on", 3),
           ("poison", "    if (gMapHeader.mapType != MAP_TYPE_SECRET_BASE)\n    {\n        ptr = GetVarPointer(VAR_POISON_STEP_COUNTER);", "    if (gMapHeader.mapType != MAP_TYPE_SECRET_BASE && UpcRules_PoisonGen() < GEN_5)\n    {\n        ptr = GetVarPointer(VAR_POISON_STEP_COUNTER);"))
    e.file("src/field_poison.c", ("poison", "OW_POISON_DAMAGE", "UpcRules_PoisonGen()", 0),
           ("poison", "ShowFieldMessage(gText_PkmnFainted_FldPsn);", "ShowFieldMessage(UpcRules_PoisonGen() < GEN_4 ? sText_UpcFainted : sText_UpcSurvived);"),
           ("the dead of a Nuzlocke", "            gSpecialVar_Result = FLDPSN_NO_WHITEOUT;\n", "            gSpecialVar_Result = FLDPSN_NO_WHITEOUT;\n            if (IsNuzlockeActive())\n                NuzlockeDeleteFaintedPartyPokemon();\n"),
           ("the dead of a Nuzlocke", "                gSpecialVar_Result = FLDPSN_WHITEOUT;\n", "            {\n                gSpecialVar_Result = FLDPSN_WHITEOUT;\n                if (IsNuzlockeActive())\n                    NuzlockeDeleteFaintedPartyPokemon();\n            }\n"),
           ("poison", "re:(\nstatic void FaintFromFieldPoison\\()", '\nstatic const u8 sText_UpcFainted[] = _("{STR_VAR_1} fainted…\\\\p\\\\n");\nstatic const u8 sText_UpcSurvived[] = _("{STR_VAR_1} survived the poisoning.\\\\nThe poison faded away!\\\\p");\n' r"\1"))


def _boxes(e: Edits) -> None:
    into_party = "sIsMonBeingMoved && sCursorArea == CURSOR_AREA_IN_PARTY"
    e.file("src/pokemon_storage_system.c",
           ("boxes", "    MSG_LAST_POKE,\n", "    MSG_UPC_DEAD,\n    MSG_UPC_TYPE,\n    MSG_LAST_POKE,\n"),
           ("boxes", "re:(\n    \\[MSG_LAST_POKE\\])", '\n    [MSG_UPC_DEAD]               = {COMPOUND_STRING("It can\'t battle again!"), MSG_VAR_NONE},\n    [MSG_UPC_TYPE]               = {COMPOUND_STRING("Its type isn\'t allowed!"), MSG_VAR_NONE},' r"\1"),
           ("boxes", "re:(\nstatic void Task_OnSelectedMon\\(u8 taskId\\)\n\\{\n)", BOXES + r"\1"),
           ("boxes", "        case MENU_PLACE:\n            PlaySE(SE_SELECT);", f"        case MENU_PLACE:\n            if ({into_party} && UpcWhyNotIntoParty(&sStorage->movingMon.box, TRUE))\n            {{\n                sStorage->state = 8;\n                break;\n            }}\n            PlaySE(SE_SELECT);"),
           ("boxes", "        case MENU_SHIFT:\n            if (!CanShiftMon())\n            {\n                sStorage->state = 3;\n            }\n",
            f"        case MENU_SHIFT:\n            if (!CanShiftMon())\n            {{\n                sStorage->state = 3;\n            }}\n            else if ({into_party} && UpcWhyNotIntoParty(&sStorage->movingMon.box, FALSE))\n            {{\n                sStorage->state = 8;\n            }}\n"),
           ("boxes", "    case 7:\n        PlaySE(SE_FAILURE);\n        PrintMessage(MSG_CANT_RELEASE_FUSED_MON);", f"    case 8:\n        PlaySE(SE_FAILURE);\n        PrintMessage(UpcWhyNotIntoParty(&sStorage->movingMon.box, TRUE));\n        sStorage->state = 6;\n        break;\n    case 7:\n        PlaySE(SE_FAILURE);\n        PrintMessage(MSG_CANT_RELEASE_FUSED_MON);"),
           ("boxes", "        if (CalculatePlayerPartyCount() == PARTY_SIZE)\n        {\n            PrintMessage(MSG_PARTY_FULL);\n            sStorage->state = 1;\n        }\n",
            "        if (UpcWhyNotIntoParty(sIsMonBeingMoved ? &sStorage->movingMon.box : GetBoxedMonPtr(StorageGetCurrentBox(), sCursorPosition), TRUE))\n        {\n"
            "            PrintMessage(UpcWhyNotIntoParty(sIsMonBeingMoved ? &sStorage->movingMon.box : GetBoxedMonPtr(StorageGetCurrentBox(), sCursorPosition), TRUE));\n            sStorage->state = 1;\n        }\n"),
           ("boxes", "CountPartyMons() == PARTY_SIZE", "CountPartyMons() >= GetMaxPartySize()"),
           ("the dead stay dead", "    if (OW_PC_HEAL <= GEN_7)\n        HealPokemon(&sStorage->movingMon);", "    if (OW_PC_HEAL <= GEN_7 && !IsBoxMonNuzlockeDead(&sStorage->movingMon.box))\n        HealPokemon(&sStorage->movingMon);"))


BOXES = """
// The play rules: 0, or the message that says why somebody can't join the party
static u32 UpcWhyNotIntoParty(struct BoxPokemon *boxMon, bool32 needsRoom)
{
    if (needsRoom && CalculatePlayerPartyCount() >= GetMaxPartySize())
        return MSG_PARTY_FULL;
    if (IsBoxMonNuzlockeDead(boxMon))
        return MSG_UPC_DEAD;
    if (GetBoxMonData(boxMon, MON_DATA_SPECIES) != SPECIES_NONE && !DoesSpeciesPassOneTypeChallenge(GetBoxMonData(boxMon, MON_DATA_SPECIES)))
        return MSG_UPC_TYPE;
    return 0;
}
"""


def _ways_in(e: Edits) -> None:
    e.file("src/new_game.c", ("keeping the choice", "re:(\nvoid NewGameInitData\\(void\\)\n\\{(?:(?!\n\\}).)*)(\n\\})", r"\1" "\n    UpcPlayRules_Store(); // UPC: after the save was cleared" r"\2"))
    n = 0
    for f in sorted((e.tree / "src").glob("*.c")):
        if f.name in ("quickstart.c", "upc_play_rules_menu.c", "upc_play_rules.c", "upc_randomizer.c"):
            continue
        t = f.read_text(errors="surrogateescape")
        if "SetMainCallback2(CB2_NewGame);" in t:
            n += 1
            e.file(f"src/{f.name}", ("the screen before a new game", "SetMainCallback2(CB2_NewGame);", "SetMainCallback2(CB2_UpcPlayRulesNewGame);", 0))
        if f.name not in ("main_menu.c", "option_menu.c", "upc_own_main_menu.c") and "SetMainCallback2(CB2_InitOptionMenu);" in t:
            e.file(f"src/{f.name}", ("the way in from the options", "SetMainCallback2(CB2_InitOptionMenu);", "{ UpcPlayRules_AllowInOptions(); SetMainCallback2(CB2_InitOptionMenu); }", 0))
    if not n:
        e.failed.append("the screen before a new game (nothing goes to CB2_NewGame)")
    e.file("src/option_menu.c", ("the way in from the options", "JOY_NEW(B_BUTTON)", "(UpcPlayRules_OpenPressed() || JOY_NEW(B_BUTTON))", 0), ("the way in from the options", "SetMainCallback2(gMain.savedCallback)", "UpcPlayRules_LeaveOptions()", 0))
    t = (e.tree / "src/option_menu.c").read_text()
    hint = 'static const u8 sText_UpcRules[] = _("{SELECT_BUTTON}RULES");\n\n'
    if "static void OptionMenu_PickSwitchCancel(void)\n{" in t:             # FireRed's: the line at the top says what the buttons do
        e.file("src/option_menu.c", ("the hint in the options", "re:(static void OptionMenu_PickSwitchCancel\\(void\\)\n\\{(?:(?!\n\\}).)*?)(    PutWindowTilemap\\(2\\);)",
                hint + r"\1    if (UpcPlayRules_InOptions())" "\n    {\n        if (x >= 8 + GetStringWidth(FONT_SMALL, sText_UpcRules, 0))"
                "\n            AddTextPrinterParameterized3(2, FONT_SMALL, 4, 0, sOptionMenuPickSwitchCancelTextColor, 0, sText_UpcRules);\n        else // no room there: in the title's box\n        {"
                "\n            AddTextPrinterParameterized(0, FONT_NORMAL, sText_UpcRules, 200 - GetStringWidth(FONT_NORMAL, sText_UpcRules, 0), 1, TEXT_SKIP_DRAW, NULL);\n            CopyWindowToVram(0, COPYWIN_GFX);\n        }\n    }\n" r"\2"))
    elif "static void DrawHeaderText(void)\n{" in t:
        e.file("src/option_menu.c", ("the hint in the options", "re:(static void DrawHeaderText\\(void\\)\n\\{(?:(?!\n\\}).)*?)(    CopyWindowToVram\\(WIN_HEADER, COPYWIN_FULL\\);)",
                hint + r"\1    if (UpcPlayRules_InOptions())" "\n        AddTextPrinterParameterized(WIN_HEADER, FONT_NORMAL, sText_UpcRules, GetStringRightAlignXOffset(FONT_NORMAL, sText_UpcRules, 200), 1, TEXT_SKIP_DRAW, NULL);\n" r"\2"))
    elif "WIN_VALUES };" in t and "        PutWindowTilemap(WIN_VALUES);\n" in t and ".baseBlock = 0xC1 }," in t:        # Unbound's (own_unbound_options): in the band at the top
        e.file("src/option_menu.c", ("the hint in the options", "WIN_VALUES };", "WIN_VALUES, WIN_RULES };"),
               ("the hint in the options", ".baseBlock = 0xC1 },\n", ".baseBlock = 0xC1 },\n    [WIN_RULES]   = { .bg = 2, .tilemapLeft = 22, .tilemapTop = 1, .width = 7, .height = 2, .paletteNum = 15, .baseBlock = 0x175 },\n"),
               ("the hint in the options", "        PutWindowTilemap(WIN_VALUES);\n", "        PutWindowTilemap(WIN_VALUES);\n        if (UpcPlayRules_InOptions())\n        {\n            FillWindowPixelBuffer(WIN_RULES, PIXEL_FILL(0));\n"
                "            AddTextPrinterParameterized3(WIN_RULES, FONT_SMALL, 0, 0, sColourName, TEXT_SKIP_DRAW, COMPOUND_STRING(\"{SELECT_BUTTON}RULES\"));\n            PutWindowTilemap(WIN_RULES);\n            CopyWindowToVram(WIN_RULES, COPYWIN_GFX);\n        }\n"))
    else:
        e.failed.append("the hint in the options (SELECT works there all the same)")


def apply(tree: Path, dry_run: bool = False) -> dict:
    """{"applied": [...], "failed": [...]}"""
    tree = Path(tree)
    if (tree / "src/upc_play_rules.c").exists():
        return {"applied": ["the play rules are in already"], "failed": []}
    e = Edits(tree, dry_run)
    scripts = _scripts(tree)
    caps, said = level_caps(tree, scripts)
    gifts, keep = given(scripts, (tree / "src/starter_choose.c").read_text() if (tree / EMERALD).exists() else ""), asked_for(scripts)
    e.file("include/global.h", ("the settings", "struct SaveBlock3\n{", (DATA / "challenge_settings.h.txt").read_text() + "struct SaveBlock3\n{"),
           ("the settings", "}; /* max size 1624 bytes */", "    struct ChallengeSettings challengeSettings;\n}; /* max size 1624 bytes */"), include=False)
    e.file("include/pokemon.h", ("who fell", "    u8 unused_13:1;\n", "    u8 nuzlockeDead:1;       // UPC: fell in a Nuzlocke\n"), include=False)
    for step in (_pokemon, _battle, _items, _world, _types, _mode, _poison, _boxes, _ways_in, _credits):
        step(e)
    if not dry_run:
        for f in sorted(DATA.glob("*.[ch]")):
            shutil.copy(f, tree / ("src" if f.suffix == ".c" else "include" if f.name == "upc_play_rules.h" else "src/data") / f.name)
        (tree / "src/data/upc_level_caps.h").write_text("// Made by upc.play_rules: how high a Pokemon can get with 0 to 8 badges. The highest of the next gym leader, and the lowest\nstatic const u8 sLevelCaps[2][9] =\n{\n"
                                                        + "".join("    {" + ", ".join(map(str, c)) + "},\n" for c in caps) + "};\n")
        (tree / "src/data/upc_randomizer_game.h").write_text("// Made by upc.play_rules from the scripts of this game\n\n// Starters first, then whoever else is given away\n" + _table("SPECIES", "sGiftMons", gifts)
                                                             + "\n// Items a script looks for: they are never exchanged\n" + _table("ITEM", "sItemsAskedFor", keep))
    return {"applied": [f"the play rules, hung in at {e.done} places", said, f"{len(gifts)} species are given away, {len(keep)} items are asked for by scripts"], "failed": e.failed}
