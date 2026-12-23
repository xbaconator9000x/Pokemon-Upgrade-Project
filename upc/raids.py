"""Raid battles of the Complete Fire Red Upgrade, on the expansion's battle engine.

A CFRU hack has raid dens: a table of Pokemon and drops for every map section and star level, and partners with teams of their own.
Its scripts reach them through specials 0x115 to 0x11C, and use 0x118 for scripted bosses too (Unbound's legendaries), so without
it those battles never start. The tables are read from the ROM; the battle is the expansion's, with these rules from CFRU:

- the boss has 2, 3 or 4 times its HP, by stars (a scripted boss 4 times);
- one hit cannot take it past the next half, third or quarter of its HP (by level), where CFRU puts up its shields;
- it cannot be caught until it is beaten: the hit that would finish it leaves it at 1 HP, exhausted for a turn, and a ball then has
  four times the usual chance. Hitting it again ends the battle.

Not carried: the picture screen before the battle (a question with the Pokemon's picture instead), the shields' sprites, Max Moves of
the boss, and the limit of ten turns.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

STARS = 7
SPECIALS = {0x115: "UpcRaidAvailable", 0x116: "UpcRaidIntro", 0x117: "UpcRaidMakeMon", 0x118: "UpcRaidBattle", 0x119: "UpcRaidSetDone",
            0x11A: "UpcRaidClearDone", 0x11B: "UpcRaidAllDone", 0x11C: "UpcRaidReward"}
GET_MAP_HEADER = 0x08055239          # Overworld_GetMapHeaderByGroupAndId, FireRed 1.0
LEVELS = bytes([0, 0, 15, 20, 25, 30, 36, 40, 50, 55, 55, 62, 75, 90])
BADGES = bytes([0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 4, 6])
EGGS = bytes([0, 0, 10, 30, 50, 70, 70])
RATES = bytes([100, 80, 80, 50, 50, 30, 30, 25, 25, 5, 4, 1])
NATURES = ("Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly Naive Modest Mild Quiet Bashful Rash "
           "Calm Gentle Sassy Careful Quirky").split()


def _u32(d: bytes, o: int) -> int:
    return struct.unpack_from("<I", d, o)[0] if 0 <= o <= len(d) - 4 else 0


def _literals(d: bytes, o: int, size: int) -> list[int]:
    out = []
    for k in range(o, min(o + size, len(d) - 2), 2):
        h = struct.unpack_from("<H", d, k)[0]
        if h >> 11 == 9:
            out.append(_u32(d, ((k + 4) & ~3) + (h & 0xFF) * 4))
    return out


def _calls(d: bytes, o: int, size: int) -> list[int]:
    out = []
    for k in range(o, o + size, 2):
        a, b = struct.unpack_from("<HH", d, k)
        if a >> 11 == 0x1E and b >> 11 == 0x1F:
            s = ((a & 0x7FF) << 12 | (b & 0x7FF) << 1)
            out.append(k + 4 + (s - (1 << 23) if s >> 22 else s))
    return out


def _special(d: bytes, n: int) -> int:
    from . import native
    t = _u32(d, native.SPECIAL_TABLE_LITERAL) - 0x08000000
    p = _u32(d, t + 4 * n) if 0 < t < len(d) - 0x500 else 0
    return p - 0x08000001 if p & 1 and 0x08700000 < p < 0x08000000 + len(d) else -1


def read(d: bytes) -> dict | None:
    """{"places": {section: [None or [(species, ability, drops), ...] by star]}, "partners": [...], ...} or None."""
    reward, done = _special(d, 0x11C), _special(d, 0x119)
    if reward < 0 or done < 0:
        return None
    ptr = lambda v: 0x08000000 < v < 0x08000000 + len(d)

    def raids(p: int, n: int):
        if not p:
            return None if n == 0 else False
        if not ptr(p) or not 0 < n < 100 or p - 0x08000000 + 30 * n > len(d):
            return False
        out = []
        for k in range(n):
            v = struct.unpack_from("<HHBB12H", d, p - 0x08000000 + 30 * k)
            if not 0 < v[0] < 0x1000 or v[2] > 4 or v[3] or any(x >= 0x400 for x in v[4:]):
                return False
            out.append((v[0], v[2], v[4:]))
        return out

    table = None
    for v in _literals(d, reward, 0x180):
        if not ptr(v) or v & 3:
            continue
        rows, a = [], v - 0x08000000
        while len(rows) < 160 and a + 56 <= len(d):
            row = [raids(*struct.unpack_from("<IH", d, a + 8 * s)) for s in range(STARS)]
            if False in row:
                break
            rows.append(row)
            a += 8 * STARS
        if sum(any(r) for r in rows) >= 2:
            table = (v, rows)
            break
    if not table:
        return None
    where = next(iter(_calls(d, done, 0x10)), None)
    code = d[where:where + 0x60] if where is not None else b""
    base = next((code[k] for k in range(0, len(code), 2) if code[k + 1] == 0x38 and 0x50 <= code[k] <= 0x60), 0x57)
    dynamic = where is not None and GET_MAP_HEADER in _literals(d, where, 0x60)
    here = _own_sections(code) if dynamic else None
    flag = 0x1800
    for k in range(done, done + 0x14, 2):
        a, b = struct.unpack_from("<HH", d, k)
        if a >> 8 == 0x23 and b & 0xF83F == 0x001B:
            flag = (a & 0xFF) << (b >> 6 & 31)
    levels, badges, eggs = LEVELS, BADGES, EGGS
    r = d.find(RATES, 0x700000)                    # the small tables sit together: stars by badges, levels, Egg move chances, ..., drop rates
    e = d.rfind(EGGS, max(0, r - 0x80), r)
    if r >= 0 and e >= 0:
        lv, bd = d[e - 14:e], d[e - 34:e - 14]
        if all(lv[i] < lv[i + 1] <= 100 for i in range(2, 14, 2)) and all(bd[i] <= bd[i + 1] < STARS for i in range(0, 20, 2)):
            levels, badges = lv, bd
    return {"places": {base + i: r for i, r in enumerate(table[1]) if any(r)}, "here": here, "flag": flag, "base": base, "count": len(table[1]),
            "partners": _partners(d, table[0] - 0x08000000), "levels": levels, "badges": badges}


def _own_sections(code: bytes) -> set[int]:
    """The map sections whose dens go by the section the player stands in (elsewhere it is the one the den was entered from)."""
    out = set()
    h = struct.unpack(f"<{len(code) // 2}H", code)
    for k in range(len(h) - 1):
        if h[k] >> 8 == 0x2B and h[k + 1] >> 8 == 0xD0:               # cmp r3, #n; beq
            n = h[k] & 0xFF
            mask = next((x & 0xFF for x in h[max(0, k - 3):k] if x >> 8 == 0x23), 0xFF)
            out |= {s for s in range(256) if s & mask == n}
    for k in range(len(h) - 1):                                       # subs r3, #first ... a word with a bit for each
        if h[k] >> 8 == 0x3B:
            for j in range(k, min(k + 8, len(h))):
                if h[j] >> 8 == 0x4A:
                    o = ((j * 2 + 4) & ~3) + (h[j] & 0xFF) * 4
                    if o + 4 <= len(code):
                        bits = struct.unpack_from("<I", code, o)[0]
                        out |= {(h[k] & 0xFF) + b for b in range(32) if bits >> b & 1}
    return out


def _partners(d: bytes, table: int) -> list[dict]:
    """gRaidPartners sits in front of the raid table: sixty bytes each, a team for every star level."""
    from . import text
    ptr = lambda v: 0x08700000 < v < 0x08000000 + len(d)

    def one(a: int):
        ow, cls, back, gender, _, pad, otid, name, *rest = struct.unpack_from("<HBBBBHII7I7H", d, a)
        teams, sizes = rest[:7], rest[7:]
        if pad or gender > 1 or name and not ptr(name) or not any(teams) or teams[0] or any(p and (not ptr(p) or not 0 < n <= 6) for p, n in zip(teams, sizes)):
            return None
        if not name:
            return {"name": None}
        s, bad = text.to_source(d[name - 0x08000000:d.index(b"\xff", name - 0x08000000) + 1])
        return None if bad or not 0 < len(s) <= 16 else {"name": s, "class": cls, "gender": gender, "back": back, "teams": [_team(d, p - 0x08000000, n) if p else None for p, n in zip(teams, sizes)]}

    best: list = []
    for a in range(max(0, table - 0x2000), table - 60, 4):
        run, b = [], a
        while (x := one(b)) is not None:
            run.append(x)
            b += 60
        if len(run) > len(best):
            best = run
        if len(best) > 3:
            break
    return [x for x in best if x["name"]] if len(best) > 3 else []


def _team(d: bytes, a: int, n: int) -> tuple:
    out = []
    for k in range(n):
        v = struct.unpack_from("<HBBI6BH4HBB", d, a + 28 * k)
        iv = [v[3] >> 5 * i & 31 for i in range(6)]
        out.append((v[0], v[1], (iv[0], iv[1], iv[2], iv[4], iv[5], iv[3]), (v[4], v[5], v[6], v[8], v[9], v[7]), v[10], v[11:15], v[16] & 1))
    return tuple(out)


C_HEAD = """// Written by upc.raids from the hack's ROM: raid dens, their Pokemon and rewards, and the rules of a raid battle.
#include "global.h"
#include "battle.h"
#include "battle_partner.h"
#include "battle_setup.h"
#include "berry.h"
#include "event_data.h"
#include "item.h"
#include "overworld.h"
#include "pokemon.h"
#include "random.h"
#include "rtc.h"
#include "script_menu.h"
#include "script_pokemon_util.h"
#include "string_util.h"
#include "constants/abilities.h"
#include "constants/battle_partner.h"
#include "constants/event_objects.h"
#include "constants/items.h"
#include "constants/moves.h"
#include "constants/region_map_sections.h"
#include "constants/trainers.h"
#include "upc_raids.h"

// flags kept with the hack's own: UPCFLAGS

struct UpcRaidMon
{
    u16 species;
    u8 ability; // 0 hidden, 1 first, 2 second, 3 either of those, 4 any
    u16 drops[12];
};

struct UpcRaidPlace
{
    u16 section;
    u16 flag;
    bool8 here; // goes by the section the player is in, not by the one the den was entered from
    u8 count[7];
    const struct UpcRaidMon *mons[7];
};

struct UpcRaidPartner
{
    const u8 *name;
    u16 ids[7]; // the partner's number for each star level, 0 where it does not come along
};
"""

C_BODY = r"""
static EWRAM_DATA u16 sRaidSpecies = 0;
static EWRAM_DATA u8 sRaidLevel = 0;
static EWRAM_DATA u8 sRaidStars = 0;
static EWRAM_DATA u16 sRaidPartner = 0;
static EWRAM_DATA u8 sRaidOffer[3] = {0};
static EWRAM_DATA u16 sRaidBrokenTurn = 0;
static EWRAM_DATA bool8 sRaidBroken = FALSE;

static const struct UpcRaidPlace *RaidPlace(void)
{
    u32 i, here = GetCurrentRegionMapSectionId();
    u32 from = Overworld_GetMapHeaderByGroupAndId(gSaveBlock1Ptr->dynamicWarp.mapGroup, gSaveBlock1Ptr->dynamicWarp.mapNum)->regionMapSectionId;

    for (i = 0; i < ARRAY_COUNT(sRaidPlaces); i++)
        if (sRaidPlaces[i].here && sRaidPlaces[i].section == here)
            return &sRaidPlaces[i];
    for (i = 0; i < ARRAY_COUNT(sRaidPlaces); i++)
        if (!sRaidPlaces[i].here && sRaidPlaces[i].section == from)
            return &sRaidPlaces[i];
    return NULL;
}

// The same number for the whole hour at one den, as CFRU has it
static u32 RaidRandom(void)
{
    u32 group = (u8)gSaveBlock1Ptr->dynamicWarp.mapGroup, num = (u8)gSaveBlock1Ptr->dynamicWarp.mapNum, day, hour;

    RtcCalcLocalTime();
    day = gLocalTime.days % 31 + 2;
    hour = gLocalTime.hours + 1;
    return ((hour * day * (group + 1) * (num + 2)) + ((hour * day) ^ (gLocalTime.days % 7 + 1)) + VarGet(UPC_RAID_OFFSET)) ^ T1_READ_32(gSaveBlock2Ptr->playerTrainerId);
}

static u32 RaidStars(void)
{
    u32 i, badges = 0, low, high;

    for (i = 0; i < NUM_BADGES; i++)
        badges += FlagGet(FLAG_BADGE01_GET + i) != 0;
    if (FlagGet(FLAG_SYS_GAME_CLEAR))
        badges = 9;
    low = sRaidStarsByBadges[badges][0];
    high = sRaidStarsByBadges[badges][1];
    return low + RaidRandom() % (high + 1 - low);
}

static bool32 RaidPick(void)
{
    const struct UpcRaidPlace *place = RaidPlace();
    u32 low, high;

    if (FlagGet(UPC_RAID_FACILITY)) // the battle facility's raids: any den's Pokemon, at the top star levels
    {
        sRaidStars = 5 + RaidRandom() % 2;
        do
            place = &sRaidPlaces[Random() % ARRAY_COUNT(sRaidPlaces)];
        while (place->count[sRaidStars] == 0);
    }
    else
    {
        sRaidStars = RaidStars();
    }
    if (place == NULL || sRaidStars == 0 || place->count[sRaidStars] == 0)
        return FALSE;
    sRaidSpecies = place->mons[sRaidStars][RaidRandom() % place->count[sRaidStars]].species;
    low = sRaidLevels[sRaidStars][0];
    high = sRaidLevels[sRaidStars][1];
    sRaidLevel = low + RaidRandom() % (high - low);
    return sRaidSpecies != SPECIES_NONE;
}

static const struct UpcRaidMon *RaidEntry(void)
{
    const struct UpcRaidPlace *place = RaidPlace();
    u32 i, k;

    if (place != NULL)
        for (i = 0; i < place->count[sRaidStars]; i++)
            if (place->mons[sRaidStars][i].species == sRaidSpecies)
                return &place->mons[sRaidStars][i];
    for (k = 0; k < ARRAY_COUNT(sRaidPlaces); k++)
        for (i = 0; i < sRaidPlaces[k].count[sRaidStars]; i++)
            if (sRaidPlaces[k].mons[sRaidStars][i].species == sRaidSpecies)
                return &sRaidPlaces[k].mons[sRaidStars][i];
    return NULL;
}

void UpcRaidAvailable(void)
{
    const struct UpcRaidPlace *place = RaidPlace();

    gSpecialVar_Result = FlagGet(UPC_RAID_FACILITY) || (place != NULL && !FlagGet(place->flag) && RaidPick());
}

// Is there one? STR_VAR_1 its stars, STR_VAR_2 its name, STR_VAR_3 the level to come with
void UpcRaidIntro(void)
{
    gSpecialVar_Result = RaidPick();
    sRaidPartner = 0;
    if (gSpecialVar_Result)
    {
        ConvertIntToDecimalStringN(gStringVar1, sRaidStars, STR_CONV_MODE_LEFT_ALIGN, 1);
        StringCopy(gStringVar2, GetSpeciesName(sRaidSpecies));
        ConvertIntToDecimalStringN(gStringVar3, sRaidLevels[sRaidStars][1] + 5, STR_CONV_MODE_LEFT_ALIGN, 3);
    }
}

void UpcRaidShowMon(void)
{
    ScriptMenu_ShowPokemonPic(sRaidSpecies, 10, 3);
}

// Up to three partners who come along at this star level; their names go to STR_VAR_1 to STR_VAR_3
u16 UpcRaidPartners(void)
{
    u32 i, k, n = 0, start = RaidRandom() % ARRAY_COUNT(sRaidPartners);
    u8 *names[] = {gStringVar1, gStringVar2, gStringVar3};

    for (k = 0; k < ARRAY_COUNT(sRaidPartners) && n < 3; k++)
    {
        i = (start + k * UPC_RAID_STEP) % ARRAY_COUNT(sRaidPartners);
        if (sRaidPartners[i].ids[sRaidStars] == 0)
            continue;
        StringCopy(names[n], sRaidPartners[i].name);
        sRaidOffer[n++] = i;
    }
    if (n == 0)
        StringCopy(gStringVar1, GetSpeciesName(sRaidSpecies));
    return n;
}

void UpcRaidTakePartner(void)
{
    sRaidPartner = gSpecialVar_Result < 3 ? sRaidPartners[sRaidOffer[gSpecialVar_Result]].ids[sRaidStars] : 0;
    StringCopy(gStringVar1, GetSpeciesName(sRaidSpecies)); // the scripts name it from here on
}

static void GiveHiddenAbility(struct Pokemon *mon, u32 ability)
{
    u8 num;

    if (ability == 3 || (ability == 4 && Random() % 2))
        return; // one of the usual two, as made
    num = ability == 1 ? 0 : ability == 2 ? 1 : 2;
    if (GetSpeciesAbility(GetMonData(mon, MON_DATA_SPECIES), num) != ABILITY_NONE)
        SetMonData(mon, MON_DATA_ABILITY_NUM, &num);
}

void UpcRaidMakeMon(void)
{
    static const u8 sEggMoveChance[] = {0, 0, 10, 30, 50, 70, 70};
    struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
    const struct UpcRaidMon *entry = RaidEntry();
    const u16 *egg = GetSpeciesEggMoves(sRaidSpecies);
    u32 i, n, perfect = sRaidStars > 0 ? sRaidStars - 1 : 0, done = 0;
    u8 max = MAX_PER_STAT_IVS;

    CreateScriptedWildMon(sRaidSpecies, sRaidLevel, ITEM_NONE);
    if (entry != NULL)
        GiveHiddenAbility(mon, entry->ability);
    for (n = 0; egg != NULL && egg[n] != MOVE_UNAVAILABLE; n++)
        ;
    if (n != 0 && Random() % 100 < sEggMoveChance[sRaidStars])
    {
        u16 move = egg[Random() % n];

        for (i = 0; i < MAX_MON_MOVES && GetMonData(mon, MON_DATA_MOVE1 + i) != move; i++)
            ;
        if (i == MAX_MON_MOVES && GiveMoveToMon(mon, move) == MON_HAS_MAX_MOVES)
            DeleteFirstMoveAndGiveMoveToMon(mon, move);
    }
    while (perfect != 0)
    {
        i = Random() % NUM_STATS;
        if (done & (1u << i))
            continue;
        done |= 1u << i;
        SetMonData(mon, MON_DATA_HP_IV + i, &max);
        perfect--;
    }
    CalculateMonStats(mon);
}

bool32 UpcIsRaid(void)
{
    return FlagGet(UPC_RAID_FLAG) && !(gBattleTypeFlags & BATTLE_TYPE_TRAINER);
}

static bool32 IsRaidBoss(u32 battler)
{
    return UpcIsRaid() && GetBattlerPosition(battler) == B_POSITION_OPPONENT_LEFT;
}

// No ball works on it until it is beaten
bool32 UpcRaidStopsBalls(void)
{
    return UpcIsRaid() && !sRaidBroken;
}

u32 UpcRaidBallBonus(void)
{
    return UpcIsRaid() ? 4 : 1;
}

s32 UpcRaidDamage(u32 battler, s32 damage)
{
    struct BattlePokemon *boss = &gBattleMons[battler];
    u32 i, part;

    if (!IsRaidBoss(battler))
        return damage;
    part = boss->level < 20 ? 1 : boss->level <= 40 ? 2 : boss->level <= 70 ? 3 : 4;
    for (i = part - 1; i > 0; i--)
    {
        s32 mark = boss->maxHP / part * i;

        if (boss->hp > mark && boss->hp - damage < mark)
            damage = boss->hp - mark;
    }
    if (damage >= boss->hp && !FlagGet(WE_FLAG_NO_CATCHING))
    {
        if (!sRaidBroken)
        {
            sRaidBroken = TRUE;
            sRaidBrokenTurn = gBattleTurnCounter;
            boss->volatiles.rechargeTimer = 2;
        }
        if (sRaidBrokenTurn == gBattleTurnCounter) // for the rest of this turn nothing finishes it: there is one throw at least
            damage = boss->hp - 1;
    }
    return damage;
}

// Poison, weather and the like never finish the boss either
s32 UpcRaidPassive(u32 battler, s32 damage)
{
    if (damage > 0 && IsRaidBoss(battler) && !FlagGet(WE_FLAG_NO_CATCHING) && damage >= gBattleMons[battler].hp)
        return gBattleMons[battler].hp - 1;
    return damage;
}

// What the caught Pokemon's HP really is
void UpcRaidCaught(struct Pokemon *mon)
{
    u16 hp;

    if (!UpcIsRaid())
        return;
    CalculateMonStats(mon);
    hp = GetMonData(mon, MON_DATA_MAX_HP);
    SetMonData(mon, MON_DATA_HP, &hp);
}

// Everything but the callback, which battle_setup.c keeps to itself
u32 UpcRaidPrepare(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
    u16 hp = GetMonData(mon, MON_DATA_MAX_HP);
    u32 i, able = 0, type = 0;
    bool32 den = GetMonData(mon, MON_DATA_SPECIES) == sRaidSpecies && sRaidStars != 0;

    hp *= !den ? 4 : sRaidStars <= 2 ? 2 : sRaidStars <= 4 ? 3 : 4;
    if (GetMonData(mon, MON_DATA_SPECIES) == SPECIES_SHEDINJA)
        hp = 1;
    SetMonData(mon, MON_DATA_MAX_HP, &hp);
    SetMonData(mon, MON_DATA_HP, &hp);
    sRaidBroken = FALSE;
    FlagSet(UPC_RAID_FLAG);
    for (i = 0; i < PARTY_SIZE; i++)
        if (GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG) != SPECIES_NONE && GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG) != SPECIES_EGG
         && GetMonData(&gPlayerParty[i], MON_DATA_HP) != 0)
            able++;
    if (FlagGet(UPC_RAID_TAG) && den && sRaidPartner != 0)
    {
        gPartnerTrainerId = TRAINER_PARTNER(sRaidPartner);
        FillPartnerParty(gPartnerTrainerId);
        for (i = 0; i < PARTY_SIZE; i++) // partners come at the raid's level
        {
            struct Pokemon *ally = &gParties[B_TRAINER_PARTNER][i];
            u32 species = GetMonData(ally, MON_DATA_SPECIES), exp;

            if (species == SPECIES_NONE)
                continue;
            exp = gExperienceTables[gSpeciesInfo[species].growthRate][sRaidLevels[sRaidStars][0] + Random() % (sRaidLevels[sRaidStars][1] - sRaidLevels[sRaidStars][0])];
            SetMonData(ally, MON_DATA_EXP, &exp);
            CalculateMonStats(ally);
            hp = GetMonData(ally, MON_DATA_MAX_HP);
            SetMonData(ally, MON_DATA_HP, &hp);
        }
        type = BATTLE_TYPE_DOUBLE | BATTLE_TYPE_MULTI | BATTLE_TYPE_INGAME_PARTNER;
    }
    else if (FlagGet(UPC_RAID_DOUBLE) && able >= 2)
    {
        type = BATTLE_TYPE_DOUBLE;
    }
    sRaidPartner = 0;
    return type;
}

void UpcRaidSetDone(void)
{
    const struct UpcRaidPlace *place = RaidPlace();

    if (place != NULL)
        FlagSet(place->flag);
}

void UpcRaidNewDay(void)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sRaidPlaces); i++)
        FlagClear(sRaidPlaces[i].flag);
}

// VAR_0x8000: 0 this den, 1 all of them
void UpcRaidClearDone(void)
{
    const struct UpcRaidPlace *place = RaidPlace();

    if (gSpecialVar_0x8000 == 1)
        UpcRaidNewDay();
    else if (gSpecialVar_0x8000 == 0 && place != NULL)
        FlagClear(place->flag);
}

void UpcRaidAllDone(void)
{
    u32 i;

    gSpecialVar_Result = TRUE;
    for (i = 0; i < ARRAY_COUNT(sRaidPlaces); i++)
        if (!FlagGet(sRaidPlaces[i].flag))
            gSpecialVar_Result = FALSE;
}

static u32 RewardAmount(u32 item)
{
    if (GetItemPocket(item) == POCKET_POKE_BALLS)
        return Random() % 5 + 1;
    if (GetItemPocket(item) == POCKET_BERRIES)
        return Random() % 3 + 1;
    if (item >= ITEM_HEALTH_FEATHER && item <= ITEM_SWIFT_FEATHER)
        return Random() % 21 + 10;
    if (GetItemPrice(item) != 0 && GetItemPrice(item) < 3000 && GetItemHoldEffect(item) == HOLD_EFFECT_NONE)
        return Random() % 5 + 1;
    return 1;
}

// VAR_TEMP_0 counts the drops looked at. An item in VAR_0x8000 and how many in VAR_0x8001; VAR_RESULT is TRUE once there are no more
void UpcRaidReward(void)
{
    const struct UpcRaidMon *entry = RaidEntry();
    u16 *at = GetVarPointer(VAR_TEMP_0);

    gSpecialVar_Result = FALSE;
    for (; entry != NULL && *at < ARRAY_COUNT(entry->drops); (*at)++)
    {
        if (entry->drops[*at] != ITEM_NONE && Random() % 100 < sRaidDropRates[*at])
        {
            gSpecialVar_LastTalked = 0xFD; // no one disappears when the item is picked up
            gSpecialVar_0x8000 = entry->drops[*at];
            gSpecialVar_0x8001 = RewardAmount(gSpecialVar_0x8000);
            (*at)++;
            return;
        }
    }
    gSpecialVar_Result = TRUE;
}
"""

HEADER = """#ifndef GUARD_UPC_RAIDS_H
#define GUARD_UPC_RAIDS_H

bool32 UpcIsRaid(void);
bool32 UpcRaidStopsBalls(void);
u32 UpcRaidBallBonus(void);
s32 UpcRaidDamage(u32 battler, s32 damage);
void UpcRaidCaught(struct Pokemon *mon);
u32 UpcRaidPrepare(void);
void UpcRaidNewDay(void);

#endif // GUARD_UPC_RAIDS_H
"""

SCRIPT = """@ Written by upc.raids: the question before a raid, in place of CFRU's picture screen
UpcEventScript_RaidIntro::
	special UpcRaidIntro
	fadescreen FADE_FROM_BLACK
	goto_if_eq VAR_RESULT, FALSE, UpcEventScript_RaidNone
	special UpcRaidShowMon
	msgbox UpcText_RaidQuestion, MSGBOX_YESNO
	hidemonpic
	goto_if_eq VAR_RESULT, NO, UpcEventScript_RaidNone
	specialvar VAR_RESULT, UpcRaidPartners
	goto_if_eq VAR_RESULT, 0, UpcEventScript_RaidGo
	dynmultipush UpcText_RaidPartner1, 0
	call_if_ge VAR_RESULT, 2, UpcEventScript_RaidSecond
	call_if_ge VAR_RESULT, 3, UpcEventScript_RaidThird
	dynmultipush UpcText_RaidAlone, 3
	message UpcText_RaidWho
	waitmessage
	dynmultistack 18, 1, TRUE, 4, FALSE, 0, DYN_MULTICHOICE_CB_NONE
	special UpcRaidTakePartner
	closemessage
UpcEventScript_RaidGo::
	setvar VAR_RESULT, TRUE
	return

UpcEventScript_RaidSecond::
	dynmultipush UpcText_RaidPartner2, 1
	return

UpcEventScript_RaidThird::
	dynmultipush UpcText_RaidPartner3, 2
	return

UpcEventScript_RaidNone::
	closemessage
	setvar VAR_RESULT, FALSE
	return

UpcText_RaidQuestion::
	.string "It's a {STR_VAR_1}-star raid!\\n"
	.string "{STR_VAR_2} is waiting in the den.\\p"
	.string "You should be around level {STR_VAR_3}.\\n"
	.string "Take it on?$"

UpcText_RaidWho::
	.string "Who will battle at your side?$"

UpcText_RaidPartner1::
	.string "{STR_VAR_1}$"

UpcText_RaidPartner2::
	.string "{STR_VAR_2}$"

UpcText_RaidPartner3::
	.string "{STR_VAR_3}$"

UpcText_RaidAlone::
	.string "No one$"
"""


def _patch(tree: Path, rel: str, pairs: list[tuple[str, str]], rep: dict, include: bool = True) -> None:
    p = tree / rel
    t = p.read_text() if p.exists() else ""
    if pairs[0][1] in t:
        return
    if not t or any(a not in t for a, _ in pairs):
        rep.setdefault("failed", []).append(rel)
        return
    for a, b in pairs:
        t = t.replace(a, b, 1)
    if include:
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_raids.h"\n', 1)
    p.write_text(t)


def install(tree: Path, rom) -> dict:
    """Write the tables and the engine side. Call it once the scripts that use the specials are in the tree."""
    from . import export_cfru
    from .export import TABLES, _title, expansion_constants
    from .export_maps import T as MT, _mapsec_ids
    from .export_rules import flag_const
    from .export_text import _maps
    from .script_code import facility_vars
    tree, d, rep = Path(tree), rom.data, {}
    data, flags = read(d), export_cfru.read_battle_flags(d)
    if not data or "RAID_BATTLE" not in flags:
        return {"skipped": "no raid tables"}
    sp, mv, it = _maps(rom, tree)
    secs = _mapsec_ids(tree) or expansion_constants(tree, "region_map_sections.h", "MAPSEC_")
    lists: dict[tuple, str] = {}
    out, rows, lost = [], [], 0
    for sec, stars in sorted(data["places"].items()):
        const = MT["mapsec"].get(str(sec))
        if not const or const not in secs:
            rep.setdefault("no_section", []).append(hex(sec))
            continue
        cells = []
        for r in stars:
            keep = [(sp(s), a, tuple(it(x) or "ITEM_NONE" if x else "ITEM_NONE" for x in drops)) for s, a, drops in r or [] if sp(s)]
            lost += len(r or []) - len(keep)
            key = tuple(keep)
            if keep and key not in lists:
                lists[key] = f"sRaid{len(lists)}"
                out.append(f"static const struct UpcRaidMon {lists[key]}[] =\n{{\n" + "".join(f"    {{{s}, {a}, {{{', '.join(dr)}}}}},\n" for s, a, dr in keep) + "};\n")
            cells.append((lists.get(key, "NULL"), len(keep)))
        here = data["here"] is None or sec in data["here"]
        rows.append(f"    {{{const}, {data['flag'] + sec - data['base']:#x}, {'TRUE' if here else 'FALSE'}, {{{', '.join(str(n) for _, n in cells)}}}, {{{', '.join(x for x, _ in cells)}}}}},\n")
    if not rows:
        return {"skipped": "no den in a place the port has"}
    used = [data["flag"] + s - data["base"] for s in data["places"]]
    partners, blocks, consts = [], [], []
    header = tree / "include/constants/battle_partner.h"
    ht = header.read_text()
    first = int(re.search(r"#define PARTNER_COUNT\s+(\d+)", ht)[1])
    report: dict = {}
    from . import export_graphics
    backs = set(export_graphics.register_back_pictures(rom, tree, sorted({p["back"] for p in data["partners"] if p["back"] > 5})))
    for p in data["partners"]:
        p["pic"] = f"Upc Back {p['back']}" if p["back"] in backs else "Leaf" if p["gender"] else "Red"
        ids, seen = [], {}
        for team in p["teams"]:
            if not team:
                ids.append("0")
                continue
            if team not in seen:
                const = f"PARTNER_UPC_RAID_{len(consts) + 1}"
                body = _party(const, p, team, _title(TABLES["trainer_class"], p["class"], "class", report, "Cooltrainer"), sp, mv, it)
                if body is None:
                    ids.append("0")
                    continue
                seen[team] = const
                consts.append(const)
                blocks.append(body)
            ids.append(seen[team])
        if any(i != "0" for i in ids):
            partners.append(f'    {{COMPOUND_STRING("{p["name"]}"), {{{", ".join(ids)}}}}},\n')
    if consts and "PARTNER_UPC_RAID_1" not in ht:
        ht = re.sub(r"#define PARTNER_COUNT\s+\d+", "".join(f"#define {c} {first + k}\n" for k, c in enumerate(consts)) + f"#define PARTNER_COUNT {first + len(consts)}", ht)
        header.write_text(ht)
        party = tree / "src/data/battle_partners.party"
        party.write_text(party.read_text().rstrip("\n") + "\n\n" + "\n".join(blocks))
    pairs = lambda b: "{" + ", ".join(f"{{{b[i]}, {b[i + 1]}}}" for i in range(0, len(b), 2)) + "}"
    f = {n: flag_const(tree, v) for n, v in flags.items()}
    code = C_HEAD.replace("UPCFLAGS", f"{min(used):#x} to {max(used):#x}") + "".join(
        f"#define {a} {b}\n" for a, b in (("UPC_RAID_FLAG", f["RAID_BATTLE"]), ("UPC_RAID_TAG", f.get("TAG_BATTLE", "0")), ("UPC_RAID_DOUBLE", f.get("DOUBLE_WILD_BATTLE", "0")),
                                          ("UPC_RAID_FACILITY", _facility_flag(d, tree)), ("UPC_RAID_OFFSET", _offset_var(d)), ("UPC_RAID_STEP", _step(len(partners))))) + "\n"
    code += "".join(out) + "\nstatic const struct UpcRaidPlace sRaidPlaces[] =\n{\n" + "".join(rows) + "};\n\n"
    code += "static const struct UpcRaidPartner sRaidPartners[] =\n{\n" + ("".join(partners) or "    {NULL, {0}},\n") + "};\n\n"
    code += f"static const u8 sRaidStarsByBadges[][2] = {pairs(data["badges"])};\nstatic const u8 sRaidLevels[][2] = {pairs(data["levels"])};\nstatic const u8 sRaidDropRates[] = {{{', '.join(map(str, RATES))}}};\n"
    (tree / "src/upc_raids.c").write_text(code + C_BODY)
    (tree / "include/upc_raids.h").write_text(HEADER)
    _engine(tree, rep)
    inc = tree / "data/scripts/upc_raids.inc"
    inc.write_text(SCRIPT)
    ev = tree / "data/event_scripts.s"
    t = ev.read_text()
    if "upc_raids.inc" not in t:
        ev.write_text(t.rstrip("\n") + '\n\t.include "data/scripts/upc_raids.inc"\n')
    rep.update({"dens": len(rows), "pokemon": sum(len(k) for k in lists), "partners": len(partners), "partner_teams": len(consts)})
    if lost:
        rep["pokemon_without_a_match"] = lost
    return rep


def _step(n: int) -> int:
    from math import gcd
    return next(s for s in (7, 5, 11, 3, 1) if gcd(s, max(n, 1)) == 1)


def _facility_flag(d: bytes, tree: Path) -> str:
    """The flag special 0x118 asks for first ("only heal in battle facilities"): movs r0, #n; lsls r0, #4."""
    from .export_rules import flag_const
    o = _special(d, 0x118)
    h = struct.unpack_from("<16H", d, o) if o > 0 else ()
    n = next((x & 0xFF for x in h if x >> 8 == 0x20), None)
    s = next((x >> 6 & 31 for x in h if x & 0xF83F == 0x0000 and x >> 6), None)
    return flag_const(tree, n << s) if n and s else "0"


def _offset_var(d: bytes) -> str:
    """The variable a Wishing Piece changes to get another Pokemon (VAR_RAID_NUMBER_OFFSET), read by the den's number routine."""
    at = _special(d, 0x116)
    seen, todo = set(), [at] if at > 0 else []
    while todo and len(seen) < 40:
        o = todo.pop(0)
        if o in seen or not 0x700000 < o < len(d) - 0x200:
            continue
        seen.add(o)
        lits = _literals(d, o, 0xC0)
        got = [v for v in lits if 0x5000 <= v < 0x5200]
        if 0x0300500C in lits and got and any(0x0203B000 <= v < 0x02040000 for v in lits):
            return hex(got[0])
        todo += _calls(d, o, 0xC0)
    return "0x5069" if b"\x69\x50\x00\x00" in d[0x900000:] else "VAR_TEMP_0"


def _party(const: str, p: dict, team: tuple, klass: str, sp, mv, it) -> str | None:
    from .export import TRAINER_NAME_LENGTH
    lines = [f"=== {const} ===", f"Name: {p['name'][:TRAINER_NAME_LENGTH]}", f"Class: {klass}", "Pic: " + p["pic"],
             "Gender: " + ("Female" if p["gender"] else "Male"), "Music: " + ("Female" if p["gender"] else "Male"), "AI: Basic Trainer"]
    names = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")
    n = 0
    for species, nature, ivs, evs, item, moves, shiny in team[:3]:
        if not sp(species):
            continue
        n += 1
        held = it(item) if item else None
        lines += ["", sp(species) + (f" @ {held}" if held else ""), NATURES[nature % 25] + " Nature", "Level: 50", "IVs: " + " / ".join(f"{v} {s}" for v, s in zip(ivs, names))]
        if any(evs) and sum(evs) <= 510:
            lines.append("EVs: " + " / ".join(f"{v} {s}" for v, s in zip(evs, names) if v))
        if shiny:
            lines.append("Shiny: Yes")
        lines += [f"- {mv(m)}" for m in moves if m and mv(m)]
    return "\n".join(lines) + "\n" if n else None


def _engine(tree: Path, rep: dict) -> None:
    _patch(tree, "src/battle_util.c", [("    if (gBattleMons[ctx->battlerDef].hp > damage)\n        return damage;\n",
                                        "    damage = UpcRaidDamage(ctx->battlerDef, damage);\n    if (gBattleMons[ctx->battlerDef].hp > damage)\n        return damage;\n")], rep)
    _patch(tree, "include/battle.h", [("static inline void SetPassiveDamageAmount(enum BattlerId battler, s32 value)\n{\n    if (value == 0)\n        value = 1;\n",
                                       "s32 UpcRaidPassive(u32 battler, s32 damage);\nstatic inline void SetPassiveDamageAmount(enum BattlerId battler, s32 value)\n{\n"
                                       "    if (value == 0)\n        value = 1;\n    value = UpcRaidPassive(battler, value);\n")], rep, include=False)
    _patch(tree, "src/item_use.c", [("    else if (FlagGet(WE_FLAG_NO_CATCHING) || !IsAllowedToUseBag())\n",
                                     "    else if (FlagGet(WE_FLAG_NO_CATCHING) || !IsAllowedToUseBag() || UpcRaidStopsBalls())\n")], rep)
    _patch(tree, "src/battle_script_commands.c", [("    odds = odds * ball.multiplier / ball.divider;\n", "    odds = odds * ball.multiplier / ball.divider * UpcRaidBallBonus();\n"),
                                                  ("        gBattleResults.caughtMonSpecies = GetMonData(caughtMon, MON_DATA_SPECIES);\n",
                                                   "        UpcRaidCaught(caughtMon);\n        gBattleResults.caughtMonSpecies = GetMonData(caughtMon, MON_DATA_SPECIES);\n")], rep)
    _patch(tree, "src/clock.c", [("    ClearDailyFlags();\n", "    ClearDailyFlags();\n    UpcRaidNewDay();\n")], rep)
    p = tree / "src/battle_setup.c"
    t = p.read_text()
    if "void UpcRaidBattle(void)" not in t:
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_raids.h"\n', 1)
        t = t.rstrip("\n") + """

// A raid or a scripted boss (CFRU's special 0x118). The Pokemon is already in the enemy party.
void UpcRaidBattle(void)
{
    LockPlayerFieldControls();
    gMain.savedCallback = CB2_EndScriptedWildBattle;
    gBattleTypeFlags = UpcRaidPrepare();
    CreateBattleStartTask(GetWildBattleTransition(), 0);
    IncrementGameStat(GAME_STAT_TOTAL_BATTLES);
    IncrementGameStat(GAME_STAT_WILD_BATTLES);
}
"""
        p.write_text(t)
