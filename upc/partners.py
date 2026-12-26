"""CFRU battles with a second opponent or a partner.

The hack's scripts set a flag (TWO_OPPONENTS, TAG_BATTLE), put the other trainer's number in a variable, and start an ordinary trainer
battle. The expansion has both kinds of battle but starts them with its own commands, so here its trainer battle looks at the flags.

The variables differ by hack; the order does not: second opponent, partner, partner's back picture. The first is the one the
scripts fill right after the TWO_OPPONENTS flag; a hack with CFRU's published flag numbers has its published variables (0x5010 on).
"""
from __future__ import annotations

import re
from pathlib import Path

CODE = """// Written by upc.partners: the hack's battles against two trainers and at a partner's side
#include "global.h"
#include "battle.h"
#include "battle_partner.h"
#include "battle_setup.h"
#include "event_data.h"
#include "script.h"
#include "constants/battle_partner.h"
#include "constants/opponents.h"
#include "constants/trainers.h"
#include "upc_partners.h"

static const u16 sSeconds[][2] = {{SECONDS}};      // the hack's number, the port's trainer
static const u16 sPartners[][2] = {{PARTNERS}};    // the hack's number, the port's partner
static EWRAM_DATA const u8 *sSecondDefeatText = NULL;

static u32 Find(const u16 (*list)[2], u32 n, u32 id)
{
    u32 i;

    for (i = 0; i < n; i++)
        if (list[i][0] == id)
            return list[i][1];
    return 0;
}

// `loadword 0, text` comes before it: what the second trainer says when beaten
void UpcSecondTrainerText(struct ScriptContext *ctx)
{
    sSecondDefeatText = (const u8 *)ctx->data[0];
}

u32 UpcTagPartner(void)
{
    u32 partner = FlagGet({TAG}) ? Find(sPartners, ARRAY_COUNT(sPartners), VarGet({PVAR})) : 0;

    if (partner != 0)
    {
        gPartnerTrainerId = TRAINER_PARTNER(partner);
        FillPartnerParty(gPartnerTrainerId);
    }
    return partner;
}

u32 UpcBattleSides(u32 flags)
{
    u32 second = FlagGet({TWO}) ? Find(sSeconds, ARRAY_COUNT(sSeconds), VarGet({SVAR})) : 0;

    if (second != 0)
    {
        TRAINER_BATTLE_PARAM.opponentB = second;
        TRAINER_BATTLE_PARAM.defeatTextB = (u8 *)sSecondDefeatText;
        flags |= BATTLE_TYPE_DOUBLE | BATTLE_TYPE_TWO_OPPONENTS;
    }
    sSecondDefeatText = NULL;
    if (UpcTagPartner() != 0)
    {
        if (second == 0)
            TRAINER_BATTLE_PARAM.opponentB = 0xFFFF;
        flags |= BATTLE_TYPE_DOUBLE | BATTLE_TYPE_MULTI | BATTLE_TYPE_INGAME_PARTNER;
    }
    return flags;
}
"""
HEADER = """#ifndef GUARD_UPC_PARTNERS_H
#define GUARD_UPC_PARTNERS_H

u32 UpcBattleSides(u32 flags);
u32 UpcTagPartner(void);

#endif // GUARD_UPC_PARTNERS_H
"""


TEAM = """// Written by upc.partners: next to a partner the player fights with three Pokemon, the ones chosen beforehand or the first three that can.
// The others wait outside and everyone is back in place after the battle.
#include "global.h"
#include "battle.h"
#include "load_save.h"
#include "party_menu.h"
#include "pokemon.h"
#include "upc_partner_team.h"

// Where the three belong, from 1. The whole team waits in the save block's party, which the start of a battle moves but keeps; the heap
// is wiped there.
static EWRAM_DATA u8 sPlaces[MULTI_PARTY_SIZE] = {0};

void UpcPartnerTeamIn(void)
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    struct Pokemon three[MULTI_PARTY_SIZE];
    u8 places[MULTI_PARTY_SIZE] = {0};
    u32 i, n = 0, count = CalculatePlayerPartyCount();

    for (i = 0; i < MULTI_PARTY_SIZE && gSelectedOrderFromParty[i] != 0; i++)
        places[n++] = gSelectedOrderFromParty[i];
    memset(gSelectedOrderFromParty, 0, sizeof(gSelectedOrderFromParty));
    for (i = 0; i < n; i++)
        if (places[i] > count)      // the script has already reduced the party to them
            return;
    if (n == 0 && count <= MULTI_PARTY_SIZE)
        return;
    if (n == 0)
    {
        for (i = 0; i < count && n < MULTI_PARTY_SIZE; i++)
            if (GetMonData(&party[i], MON_DATA_SPECIES_OR_EGG) != SPECIES_EGG && GetMonData(&party[i], MON_DATA_HP) != 0)
                places[n++] = i + 1;
    }
    if (n == 0 || sPlaces[0] != 0)
        return;
    SavePlayerParty();
    memset(three, 0, sizeof(three));
    memcpy(sPlaces, places, sizeof(places));
    for (i = 0; i < n; i++)
        three[i] = party[places[i] - 1];
    ZeroPlayerPartyMons();
    memcpy(party, three, sizeof(three));
    CalculatePlayerPartyCount();
}

void UpcPartnerTeamOut(void)
{
    struct Pokemon *party = gParties[B_TRAINER_PLAYER];
    struct Pokemon three[MULTI_PARTY_SIZE];
    u32 i;

    if (sPlaces[0] == 0)
        return;
    memcpy(three, party, sizeof(three));
    LoadPlayerParty();
    for (i = 0; i < MULTI_PARTY_SIZE; i++)
        if (sPlaces[i] != 0)
            party[sPlaces[i] - 1] = three[i];
    memset(sPlaces, 0, sizeof(sPlaces));
    CalculatePlayerPartyCount();
}
"""


SECOND = """
// UPC: two trainers who stand on the map and fight together: the second one speaks after the first
void UpcSecondTrainerSpeaks(void)
{
    SetMapVarsToTrainerB();
    gApproachingTrainers[1].objectEventId = gSelectedObjectEvent;
    gNoOfApproachingTrainers = 2;
    gApproachingTrainerId = 1;
}

void UpcSecondTrainerSpoke(void)
{
    gApproachingTrainerId = 0;
    SetMapVarsToTrainerA();
}

"""
SNIPPET = """
UpcEventSnippet_SecondTrainer::
	special UpcSecondTrainerSpeaks
	faceplayer
	special ShowTrainerIntroSpeech
	waitmessage
	waitbuttonpress
	special UpcSecondTrainerSpoke
	return
"""


def second_variable(rom) -> int | None:
    """The variable that holds the second opponent: the one scripts fill right after they set the TWO_OPPONENTS flag."""
    from collections import Counter

    from . import export_cfru, firered, scripts
    if hasattr(rom, "_second_variable"):
        return rom._second_variable
    two, var = export_cfru.read_battle_flags(rom.data).get("TWO_OPPONENTS"), None
    if two == 0x909:                    # CFRU's published config, where the variables are published too
        var = 0x5010
    elif two:
        rom._second_variable = None     # decoding asks for nothing here, but should it ever
        seen: Counter = Counter()
        for cmds in scripts.decode_all(rom, firered.read_maps(rom))["scripts"].values():
            for a, b in zip(cmds, cmds[1:]):
                if a["name"] == "setflag" and two in a["args"].values() and b["name"] == "setvar":
                    seen[b["args"]["destination"]] += 1
        var = next((v for v, _ in seen.most_common(1) if v >= 0x5000), None)
    rom._second_variable = var
    return var


def two_on_the_map(tree: Path, text: str) -> list[str] | None:
    """CFRU's battle type 11: both trainers are named by one command. The expansion's command has room for the second trainer, but its
    talk before the battle leaves the second one out."""
    tree = Path(tree)
    if not re.search(r"\ttrainerbattle [^,\n]+, \w+, \w+, \w+, \w+, [^,\n]+, TRAINER_(?!NONE)\w+, (?!NULL)", text):
        return None
    p, sc, sp = tree / "src/battle_setup.c", tree / "data/scripts/trainer_battle.inc", tree / "data/specials.inc"
    t = p.read_text()
    if "UpcSecondTrainerSpeaks" in t:
        return []
    talk = "    PUSH_IF_ELSE(EventSnippet_DoRematchTrainerBattle, EventSnippet_DoTrainerBattle, battleParams->params.isRematch)\n"
    seen = "        PUSH_IF_SET(EventSnippet_ShowTrainerIntroMsg, battleParams->params.introTextB)\n    }\n"
    at = "#define PUSH(script) ScriptStackPush(scrStack, script);\n"
    if any(t.count(x) != 1 for x in (talk, seen, at)):
        return ["src/battle_setup.c"]
    push = "PUSH(UpcEventSnippet_SecondTrainer)"
    t = t.replace(talk, f"    if (battleParams->params.opponentB != 0 && battleParams->params.introTextB != NULL) // UPC\n    {{\n        {push}\n    }}\n" + talk)
    t = t.replace(seen, seen + f"    else if (battleParams->params.opponentB != 0 && battleParams->params.introTextB != NULL) // UPC\n    {{\n        {push}\n    }}\n")
    p.write_text(t.replace(at, "extern const u8 UpcEventSnippet_SecondTrainer[];\n" + SECOND + at))
    sc.write_text(sc.read_text().rstrip("\n") + "\n" + SNIPPET)
    sp.write_text(sp.read_text().rstrip("\n") + "\n\tdef_special UpcSecondTrainerSpeaks\n\tdef_special UpcSecondTrainerSpoke\n")
    return []


def team(tree: Path) -> list[str]:
    """Install the three-Pokemon rule: into the party when a partner's party is made, out of it when the battle is over."""
    tree = Path(tree)
    (tree / "src/upc_partner_team.c").write_text(TEAM)
    (tree / "include/upc_partner_team.h").write_text("#ifndef GUARD_UPC_PARTNER_TEAM_H\n#define GUARD_UPC_PARTNER_TEAM_H\n\nvoid UpcPartnerTeamIn(void);\n"
                                                     "void UpcPartnerTeamOut(void);\n\n#endif // GUARD_UPC_PARTNER_TEAM_H\n")
    p = tree / "src/battle_main.c"
    t = p.read_text()
    if "UpcPartnerTeamOut" not in t:
        a = "static void ReturnFromBattleToOverworld(void)\n{\n"
        if a not in t:
            return ["src/battle_main.c"]
        t = t.replace(a, a + "    UpcPartnerTeamOut();\n", 1).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_partner_team.h"\n', 1)
        p.write_text(t)
    for name in ("src/upc_partners.c", "src/upc_raids.c"):
        p = tree / name
        if p.exists() and "UpcPartnerTeamIn" not in (t := p.read_text()):
            call = "        FillPartnerParty(gPartnerTrainerId);\n"
            p.write_text(t.replace(call, "        UpcPartnerTeamIn();\n" + call).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_partner_team.h"\n', 1))
    return []


def _scripts(tree: Path) -> str:
    return "\n".join(p.read_text(errors="replace") for p in [*sorted((tree / "data/maps").glob("*/scripts.inc")), *sorted((tree / "data/scripts").glob("upc_*.inc"))])


def variables(text: str, two: int) -> tuple[int, set[int], dict[int, int]] | None:
    """(second opponent's variable, the trainers scripts put there, {partner: back picture})."""
    from collections import Counter
    num = r"(0x[0-9A-Fa-f]+|\d+)"
    if two == 0x909:            # CFRU's published config, where the variables are published too
        seen = Counter({0x5010: 1})
    else:
        seen = Counter(int(m[1], 0) for m in re.finditer(rf"\tsetflag 0x0*{two:x}\n\tsetvar {num}, {num}\n", text, re.I))
    if not seen:
        return None
    var = seen.most_common(1)[0][0]
    if var < 0x5000:
        return None
    given = lambda v: re.finditer(rf"\tsetvar 0x{v:x}, {num}\n(?:\tsetvar 0x{v + 1:x}, {num}\n)?", text, re.I)
    partners: dict[int, int] = {}
    for m in given(var + 1):
        partners[int(m[1], 0)] = int(m[2], 0) if m[2] else partners.get(int(m[1], 0), 0)
    return var, {int(m[1], 0) for m in given(var)}, partners


VAR_GET, VAR_8000 = 0x0806E569, 0x020370B8          # FireRed 1.0


def picked(text: str, var: int, data: bytes) -> dict[int, int]:
    """Partners a small routine picks (the rival's team by starter): the routine is run for every value the variable it asks for may
    have, and what it leaves in VAR_0x8000 counts. {trainer: back picture}"""
    from .export_behaviors import run_check
    out: dict[int, int] = {}
    num = r"(0x[0-9A-Fa-f]+|\d+)"
    for m in re.finditer(rf"\tcallnative UpcNative_([0-9A-F]{{8}})\w*\n\tcopyvar 0x{var + 1:x}, VAR_0x8000\n(?:\tsetvar 0x{var + 2:x}, {num}\n)?", text, re.I):
        for v in range(8):
            wrote: list = []
            if run_check(data, int(m[1], 16) - 0x08000000 & ~1, 0, 400, {VAR_GET: lambda _: v}, wrote) is not None:
                out.update({x: int(m[2], 0) if m[2] else 0 for a, x in wrote if a == VAR_8000 and 0 < x < 0x1000})
    return out


def install(tree: Path, rom) -> dict:
    from . import export_cfru, export_graphics, firered
    from .export import TABLES, expansion_constants, trainer_block
    from .export_rules import flag_const
    tree = Path(tree)
    flags = export_cfru.read_battle_flags(rom.data)
    text = _scripts(tree)
    pairs_failed = two_on_the_map(tree, text)
    got = variables(text, flags["TWO_OPPONENTS"]) if "TWO_OPPONENTS" in flags else None
    if not got and "UpcSecondTrainerText" not in text:
        return {"skipped": "no such battles in the scripts", **({"failed": bad} if (tree / "src/upc_raids.c").exists() and (bad := team(tree)) else {})}
    var, seconds, partners = got or (0x5010, set(), {})         # CFRU's published number
    partners = {**picked(text, var, rom.data), **partners}
    rep: dict = {"second_opponents": [], "partners": [], **({"two_on_the_map": pairs_failed or "yes"} if pairs_failed is not None else {})}
    valid = {"species": expansion_constants(tree, "species.h", "SPECIES_"), "moves": expansion_constants(tree, "moves.h", "MOVE_"),
             "items": expansion_constants(tree, "items.h", "ITEM_")}
    have = expansion_constants(tree, "opponents_frlg.h", "TRAINER_")
    trainers = {t["id"]: t for t in firered.read_trainers(rom)}
    rows = []
    for t in sorted(seconds):
        c = TABLES["trainers"].get(str(t))
        if c and c in have and t in trainers:
            rows.append(f"{{{t}, {c}}}")
            rep["second_opponents"].append(c)
        else:
            rep.setdefault("without_a_trainer", []).append(t)      # the battle facility's own numbers among them
    backs = set(export_graphics.register_back_pictures(rom, tree, [b for b in partners.values() if b > 5]))
    header = tree / "include/constants/battle_partner.h"
    ht = header.read_text()
    party = tree / "src/data/battle_partners.party"
    n = int(re.search(r"#define PARTNER_COUNT\s+(\d+)", ht)[1])
    pairs, blocks, consts = [], [], []
    for t, back in sorted(partners.items()):
        if t not in trainers or not trainers[t].get("party"):
            continue
        const = f"PARTNER_UPC_{t}"
        block = trainer_block(trainers[t], const, valid, {})
        female = "Gender: Female" in block
        block = re.sub(r"^Pic: .*$", f"Pic: Upc Back {back}" if back in backs else "Pic: " + ("Leaf" if female else "Red"), block, count=1, flags=re.M)
        block = re.sub(r"^(?:Mugshot|Double Battle|Items): .*\n", "", block, flags=re.M)
        pairs.append(f"{{{t}, {const}}}")
        rep["partners"].append(trainers[t]["name"])
        if const not in ht:
            blocks.append(block)
            consts.append(f"#define {const} {n}\n")
            n += 1
    if blocks:
        header.write_text(re.sub(r"#define PARTNER_COUNT\s+\d+", "".join(consts) + f"#define PARTNER_COUNT {n}", ht))
        party.write_text(party.read_text().rstrip("\n") + "\n\n" + "\n".join(blocks))
    code = CODE.replace("{SECONDS}", ", ".join(rows) or "{0, 0}").replace("{PARTNERS}", ", ".join(pairs) or "{0, 0}")
    code = code.replace("{TAG}", flag_const(tree, flags["TAG_BATTLE"]) if "TAG_BATTLE" in flags else "0").replace("{TWO}", flag_const(tree, flags["TWO_OPPONENTS"]) if "TWO_OPPONENTS" in flags else "0")
    code = code.replace("{SVAR}", f"{var:#x}").replace("{PVAR}", f"{var + 1:#x}")
    (tree / "src/upc_partners.c").write_text(code)
    (tree / "include/upc_partners.h").write_text(HEADER)
    p = tree / "src/battle_setup.c"
    t = p.read_text()
    if "UpcBattleSides" not in t:
        a = "    if (TRAINER_BATTLE_PARAM.earlyRival && GetRivalBattleFlags() & RIVAL_BATTLE_TUTORIAL)\n        gBattleTypeFlags |= BATTLE_TYPE_FIRST_BATTLE;\n"
        b = "    if (TRAINER_BATTLE_PARAM.opponentB != 0)\n        FlagSet(GetTrainerBFlag());\n"
        if a not in t or b not in t:
            rep["failed"] = ["src/battle_setup.c"]
            return rep
        t = t.replace(a, "    gBattleTypeFlags = UpcBattleSides(gBattleTypeFlags);\n" + a, 1)
        t = t.replace(b, b.replace("!= 0)", "!= 0 && TRAINER_BATTLE_PARAM.opponentB != 0xFFFF)"), 1)
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_partners.h"\n', 1)
        p.write_text(t)
    r = tree / "src/upc_raids.c"        # a scripted boss fought at someone's side
    if r.exists() and "UpcTagPartner" not in (t := r.read_text()):
        a = "    else if (FlagGet(UPC_RAID_DOUBLE) && able >= 2)\n"
        t = t.replace(a, "    else if (UpcTagPartner() != 0)\n    {\n        type = BATTLE_TYPE_DOUBLE | BATTLE_TYPE_MULTI | BATTLE_TYPE_INGAME_PARTNER;\n    }\n" + a, 1)
        r.write_text(t.replace('#include "upc_raids.h"\n', '#include "upc_partners.h"\n#include "upc_raids.h"\n', 1))
    if bad := team(tree):
        rep["failed"] = bad
    return rep
