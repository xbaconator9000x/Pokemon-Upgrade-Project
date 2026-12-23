"""CFRU's scripted battle flags, bound to the expansion's own switches.

A CFRU game's scripts turn battle rules on by flag (no running, no catching, inverse battle, a wild Pokemon with set moves) and the
engine clears them when the battle ends. The expansion has nearly all of these rules, but each waits for a flag number in its config,
0 by default, so in a port the scripts' flags did nothing.

Every game numbers the flags its own way. The numbers are read from the table CFRU's end of battle code clears them with
(gEndBattleFlagClearTable), whose order is fixed by the source; Radical Red's table holds the numbers of CFRU's published config,
which confirms the order. A game built without some of the features has a shorter table (Unbound), so there the names are pinned by
the flags CFRU's own raid routines use, and checked against the catching and running code."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .rom import Rom

FLAG_CLEAR = 0x0806E6A9
# gEndBattleFlagClearTable with every feature on, as in Unbound (CFRU src/end_battle.c)
FULL = ("CATCH_TRAINERS_POKEMON ACTIVATE_TUTORIAL INVERSE SKY_BATTLE NO_CATCHING NO_RUNNING NO_CATCHING_AND_RUNNING ALWAYS_CATCHABLE WILD_CUSTOM_MOVES "
        "SMART_WILD SCALE_WILD_BOSS_LEVEL DOUBLE_WILD_BATTLE SHINY_CREATION CAMOMONS_BATTLE RING_CHALLENGE_BATTLE PRESET_FRONTIER_OPPONENT_TEAM PRESET_RANDOM_TEAM "
        "TWO_WILD_POKEMON_ATTACKED_STRING WORST_NIGHTMARE_STRING LEGENDARY_APPEARED_STRING SINGLE_TRAINER_MON_TOTEM_BOOST BAD_THOUGHTS_BATTLE TAILWIND_BATTLE "
        "DELTA_STREAM_BATTLE MAGNET_RISE_BATTLE TRICK_ROOM_BATTLE WEIGHT_SPEED_BATTLE PRIMORDIAL_SEA_BATTLE VICIOUS_SANDSTORM_BATTLE SHADOW_SHIELD_BATTLE "
        "PIXIE_BATTLE RAINBOW_BATTLE DYNAMAX_BATTLE RAID_BATTLE RAID_BATTLE_NO_FORCE_END START_WITH_RAID_SHIELDS KEEP_CONSUMABLE_ITEMS HIDDEN_ABILITY "
        "GIGANTAMAXABLE TEMP_DISABLE_RANDOMIZER AI_CONTROL_BATTLE USE_HALF_PARTNER_TEAM BATTLE_YOURSELF DISPLAY_OPPOSING_FOR_WILD HOOPA_SOS_BATTLE TAG_BATTLE "
        "TWO_OPPONENTS").split()
# CFRU's published config.h
PUBLIC = {"INVERSE": 0x900, "SKY_BATTLE": 0x901, "NO_CATCHING": 0x902, "NO_RUNNING": 0x903, "NO_CATCHING_AND_RUNNING": 0x904, "WILD_CUSTOM_MOVES": 0x90B,
          "SMART_WILD": 0x90C, "HIDDEN_ABILITY": 0x90F, "DOUBLE_WILD_BATTLE": 0x910, "SHINY_CREATION": 0x913, "DISABLE_BAG": 0x915, "DYNAMAX_BATTLE": 0x918,
          "RAID_BATTLE": 0x919, "TAG_BATTLE": 0x908, "TWO_OPPONENTS": 0x909}
CONFIG = {"INVERSE": ("battle.h", "B_FLAG_INVERSE_BATTLE"), "SKY_BATTLE": ("battle.h", "B_FLAG_SKY_BATTLE"), "DYNAMAX_BATTLE": ("battle.h", "B_FLAG_DYNAMAX_BATTLE"),
          "NO_CATCHING": ("wild_encounter.h", "WE_FLAG_NO_CATCHING"), "NO_RUNNING": ("wild_encounter.h", "WE_FLAG_NO_RUNNING"),
          "DOUBLE_WILD_BATTLE": ("wild_encounter.h", "WE_FLAG_FORCE_DOUBLE_WILD"), "SMART_WILD": ("wild_encounter.h", "WE_SMART_WILD_AI_FLAG"),
          "SHINY_CREATION": ("pokemon.h", "P_FLAG_FORCE_SHINY")}
PATCHED = ("NO_CATCHING_AND_RUNNING", "ALWAYS_CATCHABLE", "WILD_CUSTOM_MOVES", "HIDDEN_ABILITY", "DISABLE_BAG", "SCALE_WILD_BOSS_LEVEL", "LEGENDARY_APPEARED_STRING",
           "RAID_BATTLE", "RAID_BATTLE_NO_FORCE_END", "START_WITH_RAID_SHIELDS")


def _is_flag(v: int) -> bool:
    return 0x20 < v < 0x1900


def _constants(data: bytes, at: int, size: int) -> list[int]:
    """The flag numbers a routine loads from its literal pools, in the order it uses them."""
    out = []
    for o in range(at, at + size, 2):
        h = struct.unpack_from("<H", data, o)[0]
        if h >> 11 == 9:                                    # ldr rN, [pc, #n]
            v = struct.unpack_from("<I", data, ((o + 4) & ~3) + (h & 0xFF) * 4)[0]
            if _is_flag(v) and v not in out:
                out.append(v)
    return out


def _anchors(data: bytes) -> dict[str, int]:
    """Flags named by what CFRU's raid specials do with them: 0x118 (start the battle) sets RAID_BATTLE and asks for DOUBLE_WILD_BATTLE
    and TAG_BATTLE, 0x117 (make the Pokemon) sets HIDDEN_ABILITY and clears WILD_CUSTOM_MOVES."""
    from . import native
    table = native._u32(data, native.SPECIAL_TABLE_LITERAL) - 0x08000000
    if not 0 < table < len(data) - 0x118 * 4 - 4:
        return {}
    out = {}
    for n, names, size in ((0x118, ("RAID_BATTLE", "DOUBLE_WILD_BATTLE", "TAG_BATTLE"), 0x70), (0x117, ("HIDDEN_ABILITY", "WILD_CUSTOM_MOVES"), 0x60)):
        p = native._u32(data, table + 4 * n) - 0x08000001
        if not 0x700000 < p < len(data) - 0x200:
            return {}
        got = _constants(data, p, size)
        if len(got) < len(names):
            return {}
        out.update(zip(names, got))
    return out


def name_flags(run: tuple[int, ...], anchors: dict[str, int]) -> dict[str, int]:
    """Name the numbers of a clear table that lacks some of the source's features, from the ones the code gives away. The order is
    fixed, so a number sits between the same neighbours; where features are missing between two anchors the first one's count is
    kept, and a name that would land on or past the next anchor is not given out."""
    pos = {FULL.index(n): run.index(f) for n, f in anchors.items() if f in run}
    if len(pos) != len(anchors) or [pos[k] for k in sorted(pos)] != sorted(pos.values()):
        return {}
    marks = sorted((i, k) for k, i in pos.items())
    out = {}
    for i, f in enumerate(run[:marks[-1][0] + 2]):          # TWO_OPPONENTS closes the table, right after TAG_BATTLE
        left = [m for m in marks if m[0] <= i]
        right = next((m for m in marks if m[0] > i), None)
        k = left[-1][1] + i - left[-1][0] if left else marks[0][1] - (marks[0][0] - i)
        if 0 <= k < (right[1] if right else len(FULL)) and not (FULL[k] == "DYNAMAX_BATTLE"):
            out[FULL[k]] = f
    return out


def read_battle_flags(data: bytes) -> dict[str, int]:
    """{CFRU flag name (without FLAG_): number} for a CFRU ROM, {} otherwise."""
    lit = struct.pack("<I", FLAG_CLEAR)
    anchors = _anchors(data)
    at = data.find(lit, 0x760000)
    while at >= 0:
        for k in (-8, -4, 4, 8):
            t = struct.unpack_from("<I", data, at + k)[0]
            if at % 4 or t & 1 or t >> 24 not in (8, 9) or t - 0x08000000 + 2 * len(FULL) + 2 > len(data):
                continue
            v = struct.unpack_from(f"<{len(FULL) + 1}H", data, t - 0x08000000)
            if v[:7] == (0x905, 0x90A, 0x900, 0x901, 0x902, 0x903, 0x904):
                return {n: f for n, f in PUBLIC.items() if f in v[:28]}
            run = []
            for f in v:
                if not _is_flag(f) or f in run:
                    break
                run.append(f)
            if anchors and len(run) > 20 and (got := name_flags(tuple(run), anchors)) \
                    and _next_to(data, got.get("NO_CATCHING", 0), got.get("NO_CATCHING_AND_RUNNING", 0)) \
                    and _next_to(data, got.get("NO_RUNNING", 0), got.get("NO_CATCHING_AND_RUNNING", 0)):
                return got
        at = data.find(lit, at + 1)
    return {}


def _next_to(data: bytes, a: int, b: int) -> bool:
    """CFRU's ball check tests NO_CATCHING and then NO_CATCHING_AND_RUNNING: the two numbers sit close together in a literal pool."""
    pa, at = struct.pack("<I", a), 0x760000
    while (at := data.find(pa, at + 1)) >= 0:
        if at % 4 == 0 and any(struct.unpack_from("<I", data, at + k)[0] == b for k in (4, 8, 12) if at + k + 4 <= len(data)):
            return True
    return False


def _scripted_mon(rom: Rom, tree: Path, c: dict[str, str]) -> str:
    from . import firered
    from .export_text import _maps
    out = ""
    if "WILD_CUSTOM_MOVES" in c:
        mv = _maps(rom, tree)[1]
        names = [mv(i) or "0" for i in range(firered.move_count(rom))]
        out += ("// UPC: the script chose its moves: VAR_0x8000 on, in the hack's numbers; 0xFFFF leaves a slot alone\n"
                f"static const u16 sUpcMoveNumbers[] = {{{', '.join(names)}}};\n\nstatic void UpcGiveCustomMoves(struct Pokemon *mon)\n{{\n"
                "    const u16 *moves = &gSpecialVar_0x8000;\n    u32 i;\n\n"
                f"    if (!FlagGet({c['WILD_CUSTOM_MOVES']}))\n        return;\n"
                "    for (i = 0; i < MAX_MON_MOVES; i++)\n        if (moves[i] != 0xFFFF)\n"
                "            SetMonMoveSlot(mon, moves[i] < ARRAY_COUNT(sUpcMoveNumbers) ? sUpcMoveNumbers[moves[i]] : MOVE_NONE, i);\n}\n\n")
    if "SCALE_WILD_BOSS_LEVEL" in c:
        out += ("// UPC: a boss that keeps up with the team: one level above the average of the Pokemon within five levels of the strongest\n"
                "static u32 UpcScaledBossLevel(u32 level)\n{\n    u32 i, best = 0, sum = 0, n = 0;\n\n"
                f"    if (!FlagGet({c['SCALE_WILD_BOSS_LEVEL']}))\n        return level;\n"
                "    for (i = 0; i < PARTY_SIZE; i++)\n        if (GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG) != SPECIES_NONE && GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG) != SPECIES_EGG)\n"
                "            best = max(best, GetMonData(&gPlayerParty[i], MON_DATA_LEVEL));\n"
                "    for (i = 0; i < PARTY_SIZE; i++)\n    {\n        u32 species = GetMonData(&gPlayerParty[i], MON_DATA_SPECIES_OR_EGG), l = GetMonData(&gPlayerParty[i], MON_DATA_LEVEL);\n\n"
                "        if (species == SPECIES_NONE || species == SPECIES_EGG || best - l > 5)\n            continue;\n        sum += l;\n        n++;\n    }\n"
                "    if (n != 0 && level < sum / n + 1)\n        level = sum / n + 1;\n    return min(level, MAX_LEVEL);\n}\n\n")
    return out


def export_battle_flags(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    from .export_rules import flag_const
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    flags = read_battle_flags(rom.data) if rom.game_code == "BPRE" else {}
    if not flags:
        return rep
    c = {n: flag_const(tree, v) for n, v in flags.items()}
    done, failed = [], []

    def edit(label: str, rel: str, pairs: list[tuple[str, str]]) -> None:
        p = tree / rel
        t = p.read_text() if p.exists() else ""
        if not t or any(a not in t for a, _ in pairs):
            failed.append(label)
            return
        for a, b in pairs:
            t = t.replace(a, b, 1)
        if '#include "event_data.h"' not in t and rel.endswith(".c"):
            t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n', 1)
        if not dry_run:
            p.write_text(t)
        done.append(label)

    for n, (rel, macro) in CONFIG.items():
        if n in c:
            p = tree / "include/config" / rel
            t, k = re.subn(rf"^(#define {macro}\s+)0\b", rf"\g<1>{c[n]}", p.read_text() if p.exists() else "", count=1, flags=re.M)
            if k and not dry_run:
                p.write_text(t)
            (done if k else failed).append(n)
    if "NO_CATCHING_AND_RUNNING" in c:
        edit("NO_CATCHING_AND_RUNNING", "src/event_data.c", [
            ("bool8 FlagGet(u16 id)\n{\n    u8 *ptr = GetFlagPointer(id);\n",
             "bool8 FlagGet(u16 id)\n{\n    u8 *ptr = GetFlagPointer(id);\n\n"
             f"    if (id != 0 && (id == WE_FLAG_NO_CATCHING || id == WE_FLAG_NO_RUNNING) && FlagGet({c['NO_CATCHING_AND_RUNNING']})) // UPC: one flag for both\n"
             "        return TRUE;\n")])
    if "ALWAYS_CATCHABLE" in c:
        edit("ALWAYS_CATCHABLE", "src/battle_script_commands.c", [
            ("    if (ball.guaranteedCapture)\n        return CAPTURE_GUARANTEED;\n",
             f"    if (ball.guaranteedCapture || FlagGet({c['ALWAYS_CATCHABLE']})) // UPC\n        return CAPTURE_GUARANTEED;\n")])
    if "DISABLE_BAG" in c:
        edit("DISABLE_BAG", "src/battle_util.c", [
            ("bool32 IsAllowedToUseBag(void)\n{\n", f"bool32 IsAllowedToUseBag(void)\n{{\n    if (FlagGet({c['DISABLE_BAG']})) // UPC\n        return FALSE;\n")])
    if "HIDDEN_ABILITY" in c:
        edit("HIDDEN_ABILITY", "src/pokemon.c", [
            ("    if (GetSpeciesAbility(species, 1))\n        SetBoxMonData(boxMon, MON_DATA_ABILITY_NUM, &value);\n}\n",
             "    if (GetSpeciesAbility(species, 1))\n        SetBoxMonData(boxMon, MON_DATA_ABILITY_NUM, &value);\n"
             f"    if (trainerId.method == OT_ID_PLAYER_ID && FlagGet({c['HIDDEN_ABILITY']}) && GetSpeciesAbility(species, 2)) // UPC: gifts and wild Pokemon\n"
             "    {\n        value = 2;\n        SetBoxMonData(boxMon, MON_DATA_ABILITY_NUM, &value);\n    }\n}\n")])
    if "WILD_CUSTOM_MOVES" in c or "SCALE_WILD_BOSS_LEVEL" in c:
        edit("WILD_CUSTOM_MOVES", "src/script_pokemon_util.c", [      # `setwildbattle` makes its Pokemon here
            ("void CreateScriptedWildMon(enum Species species, u8 level, enum Item item)\n{\n    u8 heldItem[2];\n",
             _scripted_mon(rom, tree, c) + "void CreateScriptedWildMon(enum Species species, u8 level, enum Item item)\n{\n    u8 heldItem[2];\n\n"
             + ("    if (level != 0)\n        level = UpcScaledBossLevel(level);\n" if "SCALE_WILD_BOSS_LEVEL" in c else "")),
            ("    GiveMonInitialMoveset(&gParties[B_TRAINER_OPPONENT_A][0]);\n",
             "    GiveMonInitialMoveset(&gParties[B_TRAINER_OPPONENT_A][0]);\n" + ("    UpcGiveCustomMoves(&gParties[B_TRAINER_OPPONENT_A][0]);\n" if "WILD_CUSTOM_MOVES" in c else ""))])
    if "LEGENDARY_APPEARED_STRING" in c:
        edit("LEGENDARY_APPEARED_STRING", "src/battle_message.c", [
            ("            else if (gBattleTypeFlags & BATTLE_TYPE_LEGENDARY)\n",
             f"            else if (gBattleTypeFlags & BATTLE_TYPE_LEGENDARY || FlagGet({c['LEGENDARY_APPEARED_STRING']}))\n")])
    clears = "".join(f"    FlagClear({c[n]}); // {n}\n" for n in c)
    edit("cleared after a battle", "src/battle_main.c", [
        ("static void ReturnFromBattleToOverworld(void)\n{\n", "// UPC: the battle rules a script set last for one battle\nstatic void UpcClearBattleFlags(void)\n{\n" + clears
         + "}\n\nstatic void ReturnFromBattleToOverworld(void)\n{\n    UpcClearBattleFlags();\n")])
    once = [c[n] for n in ("SHINY_CREATION", "HIDDEN_ABILITY") if n in c]
    if once:   # a gift uses these up, as the engine does
        edit("cleared after a gift", "src/script_pokemon_util.c", [
            ("    CreateMonFromTemplate(&mon, monTemplate);\n\n    if (side == B_SIDE_PLAYER)\n        return GiveScriptedMonToPlayer(&mon, slot);\n",
             "    CreateMonFromTemplate(&mon, monTemplate);\n\n    if (side == B_SIDE_PLAYER)\n    {\n"
             + "".join(f"        FlagClear({x}); // UPC\n" for x in once) + "        return GiveScriptedMonToPlayer(&mon, slot);\n    }\n")])
    rep["flags"] = {n: hex(v) for n, v in flags.items() if n in CONFIG or n in PATCHED}
    rep["carried"] = done
    left = [n for n in flags if n not in CONFIG and n not in PATCHED]
    if left:
        rep["flags_without_an_equivalent"] = left
    if failed:
        rep["failed"] = failed
    rep["difference_counts"]["cfru_battle_flags"] = len(done)
    return rep
