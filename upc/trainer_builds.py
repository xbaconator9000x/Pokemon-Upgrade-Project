"""What CFRU's own team builder makes of a trainer's Pokemon, and how it keeps teams level with the player.

FireRed's trainer data gives each Pokemon one number for its IVs. A game with CFRU's builder reads that number as a row of a table of
spreads instead (nature, IVs, EVs, ball, ability), and gives everyone else IVs by trainer class. Read FireRed's way, the numbers are
small, so a port's trainers had IVs near 0, no EVs and no set nature or ability: far weaker than the hack's.

`attach` puts the real values on the trainers `firered.read_trainers` returns; `install` writes the level rules:

- a flag that puts every trainer Pokemon at the level of the player's strongest (Radical Red's rematches);
- Unbound's scaling by badges and by the player's team, bosses one level above the strongest, and evolution to go with it.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

HOOK = 0xFF7E                                   # FireRed 1.0: where CFRU's BuildTrainerPartyHook takes over
ROW_10 = bytes([3, 31, 6, 252, 0, 252, 0, 0])    # the first spread: Adamant, a physical sweeper
ROW_11 = bytes([3, 0, 31, 6, 252, 0, 252, 0, 0])  # Radical Red has a type for Hidden Power after the nature
STANDARD_IV = 10
SCALES = bytes([0, 19, 15, 26, 20, 32, 25, 36, 30, 45, 38, 54, 47, 58, 51, 63, 58, 70, 70, 0])   # Unbound: least level, and level to scale from, by badges
FLAG_GET, BATTLE_FLAGS = 0x0806E6D1, 0x02022B4C
NATURES = ("Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly Naive Modest Mild Quiet Bashful Rash Calm "
           "Gentle Sassy Careful Quirky").split()
BALLS = ("Master Ultra Great Poke Safari Net Dive Nest Repeat Timer Luxury Premier Dusk Heal Quick Cherish Park Fast Level Lure Heavy Love Friend Moon "
         "Sport Beast Dream").split()
CLASS_BALL = 254                                 # in a spread's row; 255 is any ball
DIFFICULTY_VAR = 0x50DF                          # Unbound: 0 normal, 1 easy, 2 hard, 3 hardest
BOSS_CLASSES = {0x02, 0x18, 0x53, 0x54, 0x57, 0x59, 0x5A}      # Unbound, as its routine at 0x9C2E28 compares them
ALWAYS_SCALED = {0x223}                          # Unbound: a trainer that keeps up on easy too


def _u32(d: bytes, o: int) -> int:
    return struct.unpack_from("<I", d, o)[0]


def _pool(d: bytes, o: int) -> int | None:
    """The word a `ldr rN, [pc, #n]` at o loads."""
    h = struct.unpack_from("<H", d, o)[0]
    at = ((o + 4) & ~3) + (h & 0xFF) * 4
    return _u32(d, at) if h >> 11 == 9 and at + 4 <= len(d) else None


def hooked(d: bytes) -> bool:
    h = struct.unpack_from("<2H", d, HOOK) if len(d) > HOOK + 4 else (0, 0)
    return h[0] >> 11 == 9 and h[1] & 0xFF87 == 0x4700 and _pool(d, HOOK) >> 24 in (8, 9)


def hidden_power_ivs(kind: int) -> list[int]:
    """The best IVs (HP, Atk, Def, Spe, SpA, SpD) whose Hidden Power has FireRed's type number `kind`."""
    want = kind - 1 if kind < 9 else kind - 2
    best = max((b for b in range(64) if b * 15 // 63 == want), key=lambda b: (bin(b).count("1"), b))
    return [31 if best >> i & 1 else 30 for i in range(6)]


class Builds:
    def __init__(self, d: bytes):
        self.rows, self.class_ivs, self.class_balls = self._rows(d), self._class_ivs(d), self._class_balls(d)

    @staticmethod
    def _class_balls(d: bytes) -> bytes:
        """SetMonData(mon, 38, &table[trainer->class]): ldrb r2, [trainer, #1]; ldr r3, =T; then adds r2, r2, r3 and movs r1, #38"""
        for m in re.finditer(rb"[\x42-\x7f]\x78[\x00-\xff]\x4b", d):
            o = m.start()
            h = struct.unpack_from("<5H", d, o) if not o & 1 and o + 10 <= len(d) else (0,) * 5
            if h[0] & 0xFFC7 == 0x7842 and {0x18D2, 0x2126} <= set(h[2:]):
                t = _pool(d, o + 2) - 0x08000000
                row = d[t:t + 107] if t > 0 else b""
                if len(row) == 107 and max(row) < len(BALLS):
                    return row
        return b""

    @staticmethod
    def _rows(d: bytes) -> list[dict]:
        for row, w in ((ROW_10, 10), (ROW_11, 11)):
            o = d.find(row)
            while o > 0 and any(d[o - w:o]):
                o = d.find(row, o + 1)
            if o <= 0:
                continue
            out = [{}]
            for i in range(1, 256):
                r = list(d[o + (i - 1) * w:o + i * w])
                hp = r.pop(1) if w == 11 else 0
                nature, iv, *ev, ball, ability = r
                if len(r) < 10 or nature > 24 or iv > 31 or ability > 4 or hp > 17:
                    break
                ivs = hidden_power_ivs(hp) if hp not in (0, 9) else [iv] * 6
                h, a, de, sp, sa, sd = ev
                out.append({"nature": NATURES[nature], "ivs": ivs if iv or hp else None, "evs": [h, a, de, sa, sd, sp], "ability": ability,
                            "ball": BALLS[ball] if ball < len(BALLS) else None})
            return out
        return []

    @staticmethod
    def _class_ivs(d: bytes) -> bytes | None:
        """`min(table[trainer->class], 31)`, 10 for a class without a number: ldr r3, =T; ldrb r2, [trainer, #1]; ...; ldrb r0, [..]; movs r1, #31."""
        for m in re.finditer(rb"[\x00-\xff]\x4b[\x50-\x7f]\x78[\x00-\xff]{2}[\x00-\xff]{2}\x1f\x21", d):
            o = m.start()
            if o & 1:
                continue
            _, load, mid, take, _ = struct.unpack_from("<5H", d, o)
            t = _pool(d, o)
            if load & 0xFFC7 != 0x7842 or not (take >> 11 == 0xF or take >> 9 == 0x2E) or t is None or t >> 24 not in (8, 9):
                continue
            at = t - 0x08000000 + (take >> 6 & 31 if take >> 11 == 0xF else 0) + (mid & 0xFF if mid >> 8 == 0x33 else 0)
            row = d[at:at + 107]
            if len(row) == 107 and max(row) <= 31 and sum(b > 0 for b in row) > 30:
                return row
        return None

    def of(self, trainer: dict, mon: dict) -> dict | None:
        """The build of one Pokemon; None when the game keeps FireRed's rule."""
        if self.class_ivs is None:
            return None
        k = trainer["trainer_class"]
        iv = min(self.class_ivs[k], 31) if k < len(self.class_ivs) else 0
        out = {"ivs": [iv or STANDARD_IV] * 6}
        if k < len(self.class_balls):
            out["ball"] = BALLS[self.class_balls[k]]
        n, wide = mon["iv"] & 0xFF, self.of_all
        if 0 < n < len(self.rows) and (wide and trainer["party_flags"] & 1 or trainer["party_flags"] & 3 == 3 and trainer["ai_flags"] > 1):
            r = self.rows[n]
            out.update({k: v for k, v in r.items() if v is not None})
        return out

    of_all = False          # Unbound: every trainer whose Pokemon have moves of their own; the published source: items and a clever AI too


def read(rom) -> Builds | None:
    d = rom.data
    if getattr(rom, "game_code", "") != "BPRE" or getattr(rom, "revision", 0) != 0 or not hooked(d):
        return None
    b = Builds(d)
    if b.class_ivs is None:
        return None
    b.of_all = SCALES in d
    return b


def attach(rom, trainers: list[dict]) -> None:
    b = read(rom)
    if not b:
        return
    from . import firered
    species: list[dict] = []
    for t in trainers:
        t["cfru"] = True
        for m in t["party"]:
            x = b.of(t, m)
            slot = x.get("ability")
            if slot in (0, 1, 2):           # 3 and 4: any of the ordinary two, any at all
                species = species or firered.read_species(rom)
                if m["species"] < len(species):
                    s = species[m["species"]]
                    x["ability_id"] = s[("hidden_ability", "ability1", "ability2")[slot]] or s["ability1"]
            m["build"] = x


def lines(build: dict, ability: str | None) -> list[str]:
    """The Pokemon's lines in the expansion's trainer files; IVs are in the order HP, Atk, Def, Spe, SpA, SpD here."""
    h, a, d, s, sa, sd = build["ivs"]
    out = ["IVs: " + " / ".join(f"{v} {n}" for v, n in ((h, "HP"), (a, "Atk"), (d, "Def"), (sa, "SpA"), (sd, "SpD"), (s, "Spe")))]
    if any(build.get("evs") or []):
        out.append("EVs: " + " / ".join(f"{v} {n}" for v, n in zip(build["evs"], ("HP", "Atk", "Def", "SpA", "SpD", "Spe")) if v))
    if build.get("nature"):
        out.append(f"{build['nature']} Nature")
    if ability:
        out.append(f"Ability: {ability}")
    if build.get("ball"):
        out.append(f"Ball: {build['ball']}")
    return out


def level_flag(d: bytes) -> int | None:
    """The flag that puts every trainer Pokemon at the level of the player's strongest: asked for just before the battle's Trainer Tower bit."""
    for m in re.finditer(rb"\x1b\x68\x1b\x03[\x00-\xff]\xd5", d):
        o = m.start()
        if o & 1 or _pool(d, o - 2) != BATTLE_FLAGS:
            continue
        near = [_pool(d, p) for p in range(o - 20, o - 2, 2)]
        flag = [v for v in near if v is not None and 0x800 < v < 0x1900]
        if FLAG_GET in near and len(flag) == 1:
            return flag[0]
    return None


CODE = r"""// Written by upc.trainer_builds: the levels of a trainer's Pokemon, by the hack's rules
#include "global.h"
#include "battle.h"
#include "battle_setup.h"
#include "data.h"
#include "event_data.h"
#include "overworld.h"
#include "pokemon.h"
#include "upc_trainer_levels.h"
#include "constants/flags.h"
#include "constants/items.h"
#include "constants/opponents.h"
#include "constants/region_map_sections.h"

static u32 Strongest(void)
{
    u32 i, best = 0;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        u32 species = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG);

        if (species != SPECIES_NONE && species != SPECIES_EGG)
            best = max(best, GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_LEVEL));
    }
    return best;
}
"""
SCALING = r"""
#define DIFFICULTY VarGet(@VAR@) // 0 normal, 1 easy, 2 hard, 3 hardest
enum { OWN_MOVES = 1, BOSS = 2, ALWAYS = 4 };

static const u8 sKinds[] = {@KINDS@};
static const u8 sScales[][2] = {@SCALES@}; // by badges: the least level, and the level of the player's strongest from which teams keep up

// the average of the player's Pokemon within five levels of the strongest
static u32 Average(u32 best)
{
    u32 i, sum = 0, n = 0;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        u32 species = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG), level = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_LEVEL);

        if (species != SPECIES_NONE && species != SPECIES_EGG && best - level <= 5)
        {
            sum += level;
            n++;
        }
    }
    return n ? sum / n : 0;
}

static u32 Badges(void)
{
    u32 i, n = 0;

    if (FlagGet(FLAG_SYS_GAME_CLEAR))
        return 9;
    for (i = 0; i < NUM_BADGES; i++)
        n += FlagGet(FLAG_BADGE01_GET + i) != 0;
    return n;
}

// as far as it would be at this level: by level, else from 40, with an item from 45, as a friend from 55
static enum Species Evolved(enum Species species, u32 level)
{
    u32 i, steps;

    for (steps = 0; steps < 3; steps++)
    {
        const struct Evolution *evos = GetSpeciesEvolutions(species);

        if (evos == NULL)
            return species;
        for (i = 0; evos[i].method != EVOLUTIONS_END; i++)
        {
            u32 from = 40, j;

            if (evos[i].method == EVO_NONE || evos[i].method == EVO_SPLIT_FROM_EVO)
                continue;
            if (evos[i].method == EVO_ITEM)
                from = 45;
            else if (evos[i].method == EVO_LEVEL && evos[i].param > 1)
                from = evos[i].param;
            for (j = 0; evos[i].params != NULL && evos[i].params[j].condition != CONDITIONS_END; j++)
                if (evos[i].params[j].condition == IF_MIN_FRIENDSHIP)
                    from = 55;
            if (level >= from && IsSpeciesEnabled(evos[i].targetSpecies))
                break;
        }
        if (evos[i].method == EVOLUTIONS_END)
            return species;
        species = evos[i].targetSpecies;
    }
    return species;
}

static void Scale(struct TrainerMon *mon, const struct Trainer *trainer, bool32 partner)
{
    u32 i, kind = 0, id, best, average, less, low = MAX_LEVEL, high = 0, level = mon->lvl, badges, difficulty = DIFFICULTY;
    s32 to;
    bool32 evolve = FALSE, important;

    if (!partner)
    {
        id = trainer - GetTrainerStructFromId(TRAINER_NONE);
        if (id < ARRAY_COUNT(sKinds))
            kind = sKinds[id];
    }
    if (difficulty >= 3 && !partner && mon->ev == NULL)
        mon->iv = TRAINER_PARTY_IVS(31, 31, 31, 31, 31, 31);
    if (difficulty == 1)
    {
        bool32 wildBoss = !(gBattleTypeFlags & BATTLE_TYPE_TRAINER) && FlagGet(@WILD@);

        mon->ev = NULL;
        if (!(kind & ALWAYS) && !wildBoss && GetCurrentRegionMapSectionId() != MAPSEC_INDIGO_PLATEAU)
            return;
        important = wildBoss;
        kind = 0;
    }
    else
    {
        important = (kind & OWN_MOVES) != 0 || partner;
    }
    for (i = 0; i < trainer->partySize; i++)
    {
        low = min(low, trainer->party[i].lvl);
        high = max(high, trainer->party[i].lvl);
    }
    best = Strongest();
    if (kind & BOSS)
    {
        to = best >= MAX_LEVEL ? MAX_LEVEL : (s32)(best - (high - level)) + 1;
        if ((s32)level < to)
        {
            level = to;
            evolve = TRUE;
        }
    }
    else
    {
        static const u8 sLess[] = {3, 3, 5, 6, 7, 8, 8};
        u32 offset = level - low;

        badges = Badges();
        average = Average(best);
        less = important ? 0 : difficulty >= 3 ? 2 : sLess[min(trainer->partySize, 6)];
        if (level < sScales[badges][0] + offset)
        {
            level = min(sScales[badges][0] + offset, MAX_LEVEL);
            evolve = TRUE;
        }
        if (best >= sScales[badges][1] || important || difficulty >= 2)
        {
            to = min(max((s32)(average + offset - less), 1), MAX_LEVEL);
            if ((s32)level < to)
            {
                level = to;
                if (important || difficulty >= 3)
                    evolve = TRUE;
            }
        }
        else if (badges != 0 && best >= sScales[badges - 1][1])
        {
            to = min((s32)(sScales[badges - 1][1] + offset - less), MAX_LEVEL);
            if ((s32)level < to)
                level = to;
        }
    }
    mon->lvl = level;
    // only trainers fought with the scripts' "scaled" battles and rematches evolve theirs, and never one that holds an Eviolite
    if (evolve && !partner && mon->heldItem != ITEM_EVIOLITE && (TRAINER_BATTLE_PARAM.isRematch || TRAINER_BATTLE_PARAM.rivalBattleFlags & UPC_BATTLE_EVOLVES))
    {
        enum Species species = Evolved(mon->species, level);

        if (species != mon->species)
        {
            mon->species = species;
            mon->ability = ABILITY_NONE;
        }
    }
}
"""
END = r"""
void UpcTrainerMonLevel(struct TrainerMon *mon, const struct Trainer *trainer, bool32 partner)
{
@BODY@}
"""
HEADER = """#ifndef GUARD_UPC_TRAINER_LEVELS_H
#define GUARD_UPC_TRAINER_LEVELS_H

#define UPC_BATTLE_EVOLVES 0x80 // in a trainer battle's rivalBattleFlags: the trainer's Pokemon evolve as they are scaled up

struct Trainer;
struct TrainerMon;
void UpcTrainerMonLevel(struct TrainerMon *mon, const struct Trainer *trainer, bool32 partner);

#endif // GUARD_UPC_TRAINER_LEVELS_H
"""


def install(tree: Path, rom, dry_run: bool = False) -> dict:
    from .export import TABLES, expansion_constants
    from .export_cfru import read_battle_flags
    from .export_rules import flag_const
    from . import firered
    tree, d = Path(tree), rom.data
    if not read(rom):
        return {"skipped": "FireRed's own team builder"}
    flag, scaled = level_flag(d), SCALES in d
    if flag is None and not scaled:
        return {"skipped": "levels as written"}
    rep: dict = {"flag": flag, "scales_with_the_player": scaled}
    body = ""
    if flag is not None:
        body += f"    if (FlagGet({flag_const(tree, flag)}))\n        mon->lvl = max(Strongest(), 1);\n"
    code = CODE
    if scaled:
        have = expansion_constants(tree, "opponents_frlg.h", "TRAINER_")
        kinds = []
        for t in firered.read_trainers(rom):
            c = TABLES["trainers"].get(str(t["id"]))
            k = (1 if t["party_flags"] & 1 else 0) | (2 if t["trainer_class"] in BOSS_CLASSES else 0) | (4 if t["id"] in ALWAYS_SCALED else 0)
            if c in have and k and t["party"]:
                kinds.append(f"[{c}] = {k}")
        rep["bosses"], rep["with_own_moves"] = sum(int(k[-1]) >> 1 & 1 for k in kinds), sum(int(k[-1]) & 1 for k in kinds)
        wild = read_battle_flags(d).get("SCALE_WILD_BOSS_LEVEL")
        pairs = ", ".join(f"{{{SCALES[i]}, {SCALES[i + 1]}}}" for i in range(0, 20, 2))
        code += (SCALING.replace("@VAR@", hex(DIFFICULTY_VAR)).replace("@KINDS@", ", ".join(kinds) or "0").replace("@SCALES@", pairs)
                 .replace("@WILD@", flag_const(tree, wild) if wild else "0"))
        body += "    Scale(mon, trainer, partner);\n"
    code += END.replace("@BODY@", body)
    edits = [("src/battle_setup.c", "        GenerateMonFromTrainerMon(&party[i], &trainer->party[monIndex], trainerGen);\n",
              "        struct TrainerMon own = trainer->party[monIndex];\n\n        UpcTrainerMonLevel(&own, trainer, FALSE); // UPC\n"
              "        GenerateMonFromTrainerMon(&party[i], &own, trainerGen);\n"),
             ("src/battle_partner.c", "            GenerateMonFromTrainerMon(&gParties[B_TRAINER_PARTNER][i], &partner->party[i], &partnerGen);\n",
              "            struct TrainerMon own = partner->party[i];\n\n            UpcTrainerMonLevel(&own, partner, TRUE); // UPC\n"
              "            GenerateMonFromTrainerMon(&gParties[B_TRAINER_PARTNER][i], &own, &partnerGen);\n")]
    failed = []
    for name, a, b in edits:
        p = tree / name
        t = p.read_text() if p.exists() else ""
        if "UpcTrainerMonLevel" in t:
            continue
        if a not in t:
            failed.append(name)
            continue
        if not dry_run:
            p.write_text(t.replace(a, b, 1).replace('#include "global.h"\n', '#include "global.h"\n#include "upc_trainer_levels.h"\n', 1))
    if failed:
        rep["failed"] = failed
    if not dry_run:
        (tree / "src/upc_trainer_levels.c").write_text(code)
        (tree / "include/upc_trainer_levels.h").write_text(HEADER)
    return rep
