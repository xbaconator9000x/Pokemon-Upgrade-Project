"""The experience a fight gives in the games built on CFRU (Radical Red, Unbound).

CFRU has the scaled formula of Generations 5 and 7 like the engine, but it works in whole numbers and rounds down at every step, so weak opponents give much less.
The bonuses differ from hack to hack: how much a Lucky Egg gives (a variable can raise it), whether the bonus of a friendly Pokemon and the one of trainer battles
wait for the end of the story. All of it is read from the routine itself, which is found through the largest gain it allows."""
from __future__ import annotations

import struct
from pathlib import Path

from .level_cap import _bl, _h, _w

LARGEST, VANILLA = struct.pack("<I", 1640000), 0x253F9C         # the value is in an experience table of the original game too
CLEARED, VAR_GET = 0x82C, 0x0806E569


def _literal(d: bytes, a: int) -> int | None:
    return _w(d, (a + 4 & ~3) + 4 * (_h(d, a) & 0xFF)) if _h(d, a) >> 11 == 9 else None


def find(d: bytes) -> dict | None:
    """{egg, egg_var, friendly_after, trainer_after} (tenths; a flag, 0 = always, None = never)."""
    at = -1
    while (at := d.find(LARGEST, at + 1)) >= 0:
        if at == VANILLA or at % 4:
            continue
        end = next((a for a in range(at - 0x400, at, 2) if _h(d, a) >> 11 == 9 and _literal(d, a) == 1640000), None)     # "ldr r0, =1640000"
        if end is None:
            continue
        code = range(end - 0x1C0, end, 2)
        egg = next((a for a in code if _h(d, a) & 0xF8FF == 0x2828), None)                      # cmp rX, #HOLD_EFFECT_LUCKY_EGG
        if egg is None or not any(_h(d, a) & 0xF8FF == 0x2032 for a in range(egg, end, 2)):     # movs rX, #50
            continue
        near = range(egg - 0x10, egg + 0x24, 2)
        values = [_h(d, a) & 0xFF for a in near if _h(d, a) >> 11 == 4 and 10 < _h(d, a) & 0xFF <= 50]
        out = {"egg": values[0] if values else 15, "egg_var": next((v for a in range(egg, egg + 0x14, 2) if (v := _literal(d, a)) is not None and 0x4000 <= v < 0x8000), 0),
               "friendly_after": None, "trainer_after": None, "yields": None}
        for a in range(egg - 0x20, egg, 2):                                                       # gBaseExpBySpecies, a number of 16 bits for each species
            to = _literal(d, a)
            if to is not None and 0x08000000 <= to < 0x08000000 + len(d) - 0x400 and to % 2 == 0 and all(20 <= _h(d, to - 0x08000000 + 2 * s) <= 1000 for s in range(1, 151)):
                out["yields"] = to - 0x08000000
        for a in range(egg, end, 2):
            if _h(d, a) & 0xF8FF == 0x28DB:                                                       # cmp rX, #219: friendship, on the spot
                out["friendly_after"] = 0
            elif (to := _bl(d, a)) is not None and 0 < to < len(d) - 0x40 and any(_h(d, i) & 0xF8FF == 0x28DB for i in range(to, to + 0x24, 2)):
                flags = [v for i in range(to, to + 0x24, 2) if (v := _literal(d, i)) is not None and 0 < v < 0x4000]
                out["friendly_after"] = flags[0] if flags else 0
        for a in range(end, end + 0xE0, 2):                                                       # out of the way, behind the routine: a flag, then movs rX, #15
            if _literal(d, a) == CLEARED and any(_h(d, i) & 0xF8FF == 0x200F for i in range(a, a + 0x14, 2)):
                out["trainer_after"] = CLEARED
        return out
    return None


HEAD = "void ApplyExperienceMultipliers(s32 *expAmount, u8 expGetterMonId, u8 faintedBattler)\n{\n"
NEXT = "\nvoid BS_ItemRestoreHP(void)\n"


def yields(d: bytes, species: list[dict]) -> None:
    """The base statistics keep a byte for the experience; CFRU has the numbers of the newer games in a table of its own."""
    f = find(d)
    if f and f["yields"]:
        for s in species:
            s["exp_yield"] = _h(d, f["yields"] + 2 * s["id"]) or s["exp_yield"]


def _code(f: dict, capped: bool) -> str:
    def after(flag: int | None, test: str) -> str:
        return "FALSE" if flag is None else test + (f" && FlagGet({flag:#x})" if flag else "")
    egg = str(f["egg"])
    if f["egg_var"]:
        egg += f" + (VarGet({f['egg_var']:#x}) >= 2 ? (VarGet({f['egg_var']:#x}) - 1) * 5 : 0)"
    return f"""#include "event_data.h"
{"bool32 UpcSettings_IsCapped(struct Pokemon *mon);" if capped else ""}
// upc: the hack's own sum (CFRU), which rounds down at every step
{HEAD}    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][expGetterMonId];
    enum HoldEffect holdEffect = GetMonHoldEffect(mon);
    bool32 fought = (gBattleStruct->expSentInMons & (1u << expGetterMonId)) != 0;
    u32 level = gBattleMons[faintedBattler].level;
    u32 sum = level + GetMonData(mon, MON_DATA_LEVEL) + 10;
    u32 trainer = {after(f['trainer_after'], '(gBattleTypeFlags & BATTLE_TYPE_TRAINER)')} ? 15 : 10;
    u32 traded = IsTradedMon(mon) ? 15 : 10;
    u32 egg = holdEffect == HOLD_EFFECT_LUCKY_EGG ? {egg} : 10;
    u32 friendly = {after(f['friendly_after'], 'GetMonData(mon, MON_DATA_FRIENDSHIP) >= 220')} ? 12 : 10;
    u32 waits = IsMonPastEvolutionLevel(mon) ? 12 : 10;
    u32 exp;

{'''    if (UpcSettings_IsCapped(mon))
    {
        *expAmount = 1;
        return;
    }
''' if capped else ''}    exp = trainer * gSpeciesInfo[gBattleMons[faintedBattler].species].expYield * level / (50 * (fought ? 1 : 2));
    exp = exp * (2 * level + 10) * (2 * level + 10) / (sum * sum * Sqrt(sum));
    exp = exp * Sqrt(2 * level + 10) + 1;
    exp = exp * traded * egg * waits / 1000 * friendly / 10;
    if (holdEffect == HOLD_EFFECT_EXP_SHARE)
        exp += fought ? exp / 4 : exp / 2;
    if (CheckBagHasItem(ITEM_EXP_CHARM, 1))
        exp = exp * 150 / 100;
    *expAmount = min(1640000, exp);
}}
"""


def apply(tree: Path, d: bytes, dry_run: bool = False) -> list[str]:
    f = find(d)
    if f is None:
        return []
    file = tree / "src/battle_script_commands.c"
    t = file.read_text()
    if t.count(HEAD) != 1 or t.count(NEXT) != 1 or "(CFRU), which rounds" in t:
        return [] if "(CFRU), which rounds" in t else ["experience: the engine's code is not in the expected shape, its own sum stays"]
    capped = (tree / "src/upc_settings.c").exists() and "UpcSettings_IsCapped" in (tree / "src/upc_settings.c").read_text()
    a, b = t.index(HEAD), t.index(NEXT)
    if not dry_run:
        file.write_text(t[:a] + _code(f, capped) + t[b:])
    say = lambda v, x: f"{x} after the story" if v else x if v == 0 else ""
    more = [f"Lucky Egg x{f['egg'] / 10:g}" + (" and up, by a variable" if f["egg_var"] else ""), say(f["friendly_after"], "friendship x1.2"), say(f["trainer_after"], "trainers x1.5")]
    return ["experience: the hack's own sum (" + ", ".join(x for x in more if x) + ")"]
