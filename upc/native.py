"""Hack routines that can be replaced: the signatures, and a small evaluator for the trainer pickers.

CFRU based hacks such as Unbound add their own `callnative` routines and fill FireRed's empty special slots. Each one
handled here was read from the Thumb code and is matched instruction for instruction (see translate.matches_signature
for the form of a signature), so a hack with different code at the same address is left alone.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import battle_scripts, script_code

# specials in the hack's own table that a small C helper can stand in for (export_scripts.HELPERS)
SPECIAL_SIGNATURES: dict[str, tuple] = {
    # Unbound's Battle Tower (CFRU frontier). Matched on their first instructions; replaced by helpers built on the
    # expansion's own Battle Frontier code (upc_script_helpers.c): pick a trainer, its intro text, the current streak,
    # and cut the party down to the chosen Pokemon.
    "facility_pick": (0x4B4B, 0xB5F7, 0x4F4B, 0x881C, 0xF001, 0xFAA0, 0x4B4A, 0x0625, 0x4A4A, 0x881B),
    "facility_intro": (0x4B19, 0x8818, 0x4B19, 0x18C0, 0x0400, 0x4B19, 0xB510, 0x0C00, 0xF001, 0xF9D6),
    "facility_streak": (0xB513, 0x4C07, 0x4B07, 0x7824, 0x4A07, 0x4908, 0x4808, 0x881B, 0x8812, 0x8809),
    "facility_reduce": (0xB5F7, 0x4832, 0x4D32, 0xF000, 0xFA5B, 0x0604, 0x0E24, 0x2005, 0x2C04, 0xD010),
    # open the bag at pocket VAR_0x8000 (0-3) to pick an item: GoToBagMenu(12, pocket, CB2_ReturnToFieldContinueScript)
    "choose_item": ((3, 0x0807B005), 0xB510, ("bl", 0x4718), (3, 0x020370B8), 0x881B, (1, 0x080568C5), 0x2B05, 0xD818),
    # CFRU follow-me NPC (state at 0x0203B818): start following (VAR_0x8000 local id, VAR_0x8001 flags), stop, face, check
    "follower_set": (0xB5F0, (3, 0x020370B8), 0xB087, 0x8818, (3, 0x0806E569), ("bl", 0x4718), (3, 0x0203B818), 0x781F, 0x2F00),
    "follower_destroy": (0xB510, (4, 0x0203B818), 0x7823, 0x2B00, 0xD00E, 0x2224, 0x7863, 0x0010, 0x4358, (3, 0x02036E38), 0x18C0, (3, 0x0805E4B5)),
    "follower_face": ((1, 0x0203B818), 0x780B, 0xB570, 0x2B00, 0xD026, (3, 0x02037078), 0x795A),
    "follower_check": ((3, 0x0203B818), 0x781A, (3, 0x020370D0), 0x801A, 0x4770),
    # VAR_0x8004 -= VAR_0x8005 (each may name a variable), floored at 0; returns TRUE if it was floored
    "math_sub": (0xB5F8, (5, 0x020370C0), (3, 0x020370C2), 0x8828, (6, 0x0806E569), 0x881F, ("bl", 0x4730), 0x0004, 0x0038, ("bl", 0x4730), 0x4284, 0xD309, 0x1A21, 0x2400),
    # CFRU: copy the loadword pointer into dynamic multichoice slot VAR_0x8006 (0-6); a later multichoice shows them
    "dyn_multi": ((3, 0x020370C4), 0x781B, 0x2B06, 0xD804, (1, 0x03000F14), (2, 0x0203E088), 0x6809, 0x00DB, 0x5099, 0x4770),
    # stops the two sound-effect players (m4aMPlayStop via _call_via_r4)
    "stop_se": (0xB510, (0, 0x03007340), (4, 0x081DD93D), ("bl", 0x4720), (0, 0x03007380), ("bl", 0x4720), 0xBD10),
    "math_add": (0xB5F8, (4, 0x020370C0), (3, 0x020370C2), 0x8820, (6, 0x0806E569), 0x881F, ("bl", 0x4730), 0x0005, 0x0038, ("bl", 0x4730), (1, 0x0000FFFF), 0x1828, 0x0023, 0x2401, 0x4288, 0xDC01, 0x0001, 0x2400, 0x0409, 0x0C09, 0x8818, (3, 0x0806E585), ("bl", 0x4718), 0x0020, 0xBDF8,),
    "math_div": (0xB570, (3, 0x020370C2), (6, 0x020370C0), 0x881D, 0x8834, 0x0029, 0x0020, ("bl", 0x4B18), 0x0029, 0x8030, 0x0020, ("bl", 0xB500), 0x0408, 0x0C00, 0xBD70,),
    "time_of_day": ((3, 0x020370B8), 0xB510, 0x881C, 0x2C01, 0xD106, ("bl", 0x220E), 0x2800, 0xD100, 0x2403, 0x0020, 0xBD10, ("bl", 0x4B04), 0x2800, 0xD1F8, ("bl", 0x2202), 0x2402, 0x2800, 0xD1F4, ("bl", 0x2208), 0x0004, 0x1E60, 0x4184, 0xE7EE,),
    "hour": ((3, 0x03005EA0), 0x7998, 0x4770,),
    "weekday": ((3, 0x03005EA0), 0x7958, 0x4770,),
    "ab_held": (0x2003, (3, 0x04000130), 0x881B, 0x4398, 0x4770,),
    # Ash Gray's own specials (read from its Thumb code): a scratch copy of a party Pokemon that is loaded with special 6
    # (VAR_0x8004 = slot), edited, and written back by a second special 6; plus a party HP editor and a dynamic
    # multichoice kept in its own table. The hack works on the Pokemon's decrypted substructures; the helpers use
    # the expansion's Get/SetMonData on a copy instead.
    "ab_held_ash": (0xB502, (0, 0x04000130), 0x8800, 0x43C0, 0x2103, 0x4008, 0xBD02,),
    "ash_timer_start": (0xB500, (0, 0x04000108), 0x2100, 0x7101, 0x2184, 0x7181, 0x21C0, 0x0209, 0x8001,),
    "ash_timer_read": (0xB500, (1, 0x04000108), 0x8888, 0xBD00,),
    "ash_timer_resume": (0xB500, ("bl", 0xB500), (1, 0x0203F4DC), 0x2200, 0x7182, 0x880A, 0x8082, 0x2284, 0x7182,),
    "ash_mon_swap": (0xB5FE, (7, 0x0203F400), 0x683E, 0x687D, 0x432E, 0x2E00, 0xD03E, 0xE001,),
    "ash_get_ev": (0xB506, (2, 0x020370C2), 0x8811, (0, 0x0203F400), 0x290B, 0xDC03, 0x306C, 0x6800, 0x1840,),
    "ash_get_iv": (0xB50E, (2, 0x020370C2), 0x8811, (0, 0x0203F400), 0x2905, 0xDC0E, 0x3070, 0x6800, 0x231F,),
    "ash_get_friendship": ((0, 0x0203F464), 0x6800, 0x7A40, 0x4770,),
    "ash_get_item": ((0, 0x0203F464), 0x6800, 0x8840, 0x4770,),
    "ash_add_ev": (0xB50F, (2, 0x020370C2), 0x8810, 0x280B, 0xDC19, 0x3202, 0x8811, (3, 0x0203F46C), 0x681B,),
    "ash_add_friendship": (0xB507, (0, 0x020370C2), 0x8800, (2, 0x0203F464), 0x6812, 0x7A51, 0x28FF, 0xDC03, 0x1841,),
    "ash_set_ball": (0xB50F, (0, 0x020370C2), 0x8800, 0x2800, 0xD00A, 0x280C, 0xDC08, (3, 0x0203F470), 0x00C0,),
    "ash_set_item": (0xB50F, (0, 0x020370C2), 0x8802, (3, 0x0203F464), 0x681B, 0x3010, 0x8859, 0x2A00, 0xD001,),
    "ash_set_species": (0xB503, (0, 0x020370C2), 0x8800, 0x2167, 0x0089, 0x4288, 0xDA02, (1, 0x0203F464), 0x6809,),
    "ash_set_move": (0xB53F, (0, 0x020370C2), 0x8801, (3, 0x0203F468), 0x8840, 0x681B, 0x2903, 0xDC20, 0x22B1,),
    "ash_get_species": ((0, 0x0203F464), 0x6800, 0x8800, 0x46F7,),
    "ash_get_status": (0xB502, (0, 0x020370C0), 0x2164, 0x7800, 0x2805, 0xDC03, 0x4348, (1, 0x020242D4), 0x1840,),
    "ash_set_status": (0xB51E, (1, 0x020370C0), 0x8848, 0x8809, 0x290F, 0xD007, 0x2905, 0xDC04,),
    "dyn_multi_ash": (0xB50F, (3, 0x020370C4), 0x8819, (0, 0x03000F14), 0x6800, (2, 0x0203F4A0), 0x2906, 0xDC02, 0x00C9,),
    "ash_get_hp": (0xB502, (0, 0x020370C0), 0x2164, 0x7800, 0x2805, 0xDC03, 0x4348, (1, 0x020242DA), 0x1840,),
    "ash_add_hp": (0xB51E, (1, 0x020370C0), 0x8848, 0x888B, 0x8809, 0x290F, 0xD014, 0x2905, 0xDCFE,),
}
SPECIAL_HELPERS = {"facility_pick": "UpcFacilityPickTrainer", "facility_intro": "UpcFacilityIntroText", "facility_streak": "UpcFacilityStreak", "facility_reduce": "UpcFacilityReduceParty", "choose_item": "UpcChooseItem", "follower_set": "UpcSetFollower", "follower_destroy": "UpcDestroyFollower", "follower_face": "UpcFaceFollower", "follower_check": "UpcCheckFollower", "math_sub": "UpcMathSubtract", "dyn_multi": "UPC_DYN_MULTI", "stop_se": "UpcStopSoundEffects", "math_add": "UpcMathAdd", "math_div": "UpcMathDivide", "time_of_day": "UpcGetTimeOfDay",
                   "hour": "UpcGetHour", "weekday": "UpcGetDayOfWeek", "ab_held": "UpcGetABHeld", "ab_held_ash": "UpcGetABHeld", "ash_timer_start": "UpcAshTimerStart", "ash_timer_read": "UpcAshTimerRead", "ash_timer_resume": "UpcAshTimerStart",
                   "ash_mon_swap": "UpcAshMonSwap", "ash_get_ev": "UpcAshGetEV", "ash_get_iv": "UpcAshGetIV", "ash_get_friendship": "UpcAshGetFriendship", "ash_get_item": "UpcAshGetItem", "ash_add_ev": "UpcAshAddEV", "ash_add_friendship": "UpcAshAddFriendship", "ash_set_ball": "UpcAshSetBall", "ash_set_item": "UpcAshSetItem", "ash_set_species": "UpcAshSetSpecies", "ash_set_move": "UpcAshSetMove", "ash_get_species": "UpcAshGetSpecies", "dyn_multi_ash": "UPC_DYN_MULTI", "ash_get_hp": "UpcAshGetHP", "ash_get_status": "UpcAshGetStatus", "ash_set_status": "UpcAshSetStatus", "ash_add_hp": "UpcAshAddHP"}

# the intro's character select: reads the buttons, steps a choice with left and right, A confirms (result 1)
CHARSELECT = ((3, 0x020370B8), 0x881B, 0xB573, (4, 0x020370D0), 0x069A, 0xD519, 0x466B, 0x1C9E, 0x1CDD, (3, 0x020370BA), 0x0032, 0x8818, 0xA901, 0x002B, ("bl", 0x3801), 0x9A01, 0x7831, 0x8813, 0x4299, 0xD101, 0x782B, 0xE000, 0x3B01, 0x8013, 0x2005, (3, 0x080722CD), ("bl", 0x4718), 0x2302, 0x8023, 0xE017, 0x06DA, 0xD510, 0x466B, 0x1CDE, 0x1C9D, (3, 0x020370BA), 0x002A, 0x8818, 0xA901, 0x0033, ("bl", 0x3801), 0x9A01, 0x7831, 0x8813, 0x4299, 0xD0E3, 0x3301, 0xE7E4, 0x2201, 0x001D, 0x4015, 0xD001, 0x8022, 0xBD73, 0x079B, 0xD5E1, 0x2016, (3, 0x080722CD), ("bl", 0x4718), 0x8025, 0xE7F6,)

# (list of items, length): pick a random one the bag has room for
PICKER = (0xB5F8, 0x0005, 0x000E, 0x2400, (7, 0x0809A001), 0x0063, 0x5AE8, 0x2101, ("bl", 0x4738), 0x2800, 0xD107, 0x3401, 0x42A6, 0xD1F5, 0x2000, 0x882A, (3, 0x020370B8), 0x801A, 0xBDF8, 0x42A6, 0xD0F8, (4, 0x08044EC9), ("bl", 0x4720), 0x0031, ("bl", 0xB500), 0x0049, 0x5B48, (3, 0x020370B8), 0x2101, 0x8018, ("bl", 0x4738), 0x2800, 0xD0F1, 0x2001, (3, 0x020370BA), 0x8018, 0xE7E9,)


def _u16(data: bytes, o: int) -> int:
    return int.from_bytes(data[o:o + 2], "little") if 0 <= o and o + 2 <= len(data) else -1


def _u32(data: bytes, o: int) -> int:
    return int.from_bytes(data[o:o + 4], "little") if 0 <= o and o + 4 <= len(data) else -1


def _bl_target(data: bytes, o: int) -> int | None:
    h, low = _u16(data, o), _u16(data, o + 2)
    if h < 0 or low < 0 or h >> 11 != 0x1E or low >> 11 != 0x1F:
        return None
    off = (h & 0x7FF) << 12 | (low & 0x7FF) << 1
    return o + 4 + off - (0x800000 if off & 0x400000 else 0)


def matches_signature(data: bytes, o: int, sig: tuple) -> bool:
    """Is the code at file offset `o` the one described by `sig`? A number is a Thumb halfword, (register, value) is a
    literal load and ("bl", halfword) is a call to something starting with that instruction."""
    for want in sig:
        h = _u16(data, o)
        if h < 0:
            return False
        if isinstance(want, int):
            if h != want:
                return False
        elif want[0] == "bl":
            t = _bl_target(data, o)
            if t is None or _u16(data, t) != want[1]:
                return False
            o += 2
        else:
            if h >> 11 != 9 or h >> 8 & 7 != want[0] or _u32(data, ((o + 4) & ~3) + (h & 0xFF) * 4) != want[1]:
                return False
        o += 2
    return True


def _code_offset(addr: int) -> int | None:
    return (addr & 0x1FFFFFF) - 1 if addr >> 24 in (8, 9) and addr & 1 else None


SPECIAL_TABLE_LITERAL = 0x69F18  # where FireRed 1.0's special command loads the address of its table


def special_helper(rom, index: int) -> str | None:
    """The upc helper that does what the hack's special number `index` does, or None."""
    data = getattr(rom, "data", b"")
    table = _u32(data, SPECIAL_TABLE_LITERAL)
    if table >> 24 not in (8, 9):
        return None
    o = _code_offset(_u32(data, (table & 0x1FFFFFF) + 4 * index))
    if o is None:
        return None
    known = next((SPECIAL_HELPERS[n] for n, s in SPECIAL_SIGNATURES.items() if matches_signature(data, o, s)), None)
    if known is None and index in script_code.CFRU_SPECIALS and o >= 0x800000 and battle_scripts.own_engine(rom):
        return script_code.CFRU_SPECIALS[index]
    return known


# callnative routines the expansion has its own script command for
CALLNATIVE_SIGNATURES: dict[str, tuple] = {
    # Unbound: show the name in the loadword 0 pointer in a box over the next message (the expansion's setspeaker)
    "speaker": (0xB530, (3, 0x03000F14), 0xB091, 0x6819, 0xA808),
    # gSaveBlock1Ptr->pos = (VAR_0x8002, VAR_0x8003): where the map view is drawn from (camera scenes)
    # Overworld_SetSavedMusic(the map's default): forget a song saved with savebgm
    "default_music": (0xB510, (3, 0x08055D8D), ("bl", 0x4718), (3, 0x08055E79), ("bl", 0x4718), 0xBD10),
    # StringCopy(gStringVar1, GetBoxNamePtr(StorageGetCurrentBox()))
    "box_name": (0xB510, (3, 0x0808B9F5), ("bl", 0x4718), (3, 0x0808BD6D), ("bl", 0x4718), (3, 0x02021CD0), 0x0001, 0x0018,
                 (3, 0x08008D85), ("bl", 0x4718), 0xBD10),
    # VAR_RESULT = GetGameStat(VAR_0x8004), 0xFFFF if it does not fit
    "game_stat": (0xB570, (5, 0x020370C0), (4, 0x08054EC5), 0x7828, ("bl", 0x4720), (3, 0x0000FFFE), 0x4298, 0xD807),
    # variable 0x50CC = 0x10 | which of Atk, Def, Speed, SpAtk, SpDef (1 to 5) is highest on the first enemy Pokemon
    "enemy_best_stat": (0xB570, 0x2600, 0x2501, 0x243B, (0, 0x0202402C), 0x2200, 0x0021, (3, 0x0803FBE9), ("bl", 0x4718),
                        0x42B0, 0xD902),
    # Unbound: the Battle Tower style chosen in a menu (VAR_RESULT) goes to variable 0x50C3
    "facility_style": (0xB5F8, 0x4B4C, 0x881E, 0x484C, 0x0635, 0x4C4C, 0x0E2D, 0xF002, 0xFE12, 0x2801),
    # Unbound Battle Tower: BP for a won round in VAR_0x8005 (2, or 4 later on); the scripts add it to variable 0x5034
    "facility_bp": (0x4B04, 0x781A, 0x4B04, 0x2A05, 0xD802, 0x2202, 0x801A, 0x4770, 0x2204, 0xE7FB),
    "save_pos": (0xB507, (0, 0x03005008), 0x6801, (2, 0x020370BC), 0x8812, 0x800A, 0x3102, (2, 0x020370BE), 0x8812, 0x800A, 0xBD07),
}


CALLNATIVE_HELPERS = {"facility_bp": "UpcFacilityBpAmount", "facility_style": "UpcFacilitySetStyle", "save_pos": "UpcSetSavedPos", "box_name": "UpcBufferBoxName", "game_stat": "UpcGetGameStat",
                      "enemy_best_stat": "UpcEnemyBestStat"}


_ROUTINES: dict[str, list[str]] = {}


def firered_routine(rom, addr: int) -> str | None:
    """The port's routine of the same name, when a script calls straight into FireRed's own code and the hack left that code alone."""
    if not _ROUTINES:
        _ROUTINES.update(json.loads((Path(__file__).parent / "data/firered_routines.json").read_text()))
    name, code = _ROUTINES.get(f"{addr & ~1:08X}", (None, ""))
    o = addr & 0x1FFFFFE
    return name if name and getattr(rom, "data", b"")[o:o + 12].hex() == code else None


def callnative_kind(rom, addr: int) -> str | None:
    o = _code_offset(addr)
    data = getattr(rom, "data", b"")
    if addr >> 24 in (8, 9) and data and script_code.is_no_code(data, addr & 0x1FFFFFE, addr):
        return "soft_reset"
    if o is None:
        return None
    kind = next((n for n, s in CALLNATIVE_SIGNATURES.items() if matches_signature(data, o, s)), None)
    return kind or ("glass_text_off" if script_code.is_glass_text_off(data, o) else None)


def is_charselect(rom, addr: int) -> bool:
    o = _code_offset(addr)
    return o is not None and matches_signature(getattr(rom, "data", b""), o, CHARSELECT)


def gift_items(rom, addr: int) -> list[int] | None:
    """If the routine at `addr` picks a random item from a list, the list (repeats are the hack's weighting)."""
    data, o = getattr(rom, "data", b""), _code_offset(addr)
    if o is None:
        return None
    # ldr r0, =table; push {r4, lr}; adds r0, #offset; movs r1, #count; bl picker; ldr r3, =result; strh r0, [r3]; pop
    h = [_u16(data, o + 2 * i) for i in range(10)]
    if not (h[0] & 0xFF00 == 0x4800 and h[1] == 0xB510 and h[2] & 0xFF00 == 0x3000 and h[3] & 0xFF00 == 0x2100
            and h[6] & 0xFF00 == 0x4B00 and h[7] == 0x8018 and h[8] == 0xBD10):
        return None
    t = _bl_target(data, o + 8)
    if t is None or not matches_signature(data, t, PICKER):
        return None
    if _u32(data, ((o + 12 + 4) & ~3) + (h[6] & 0xFF) * 4) != 0x020370D0:
        return None
    table = _u32(data, ((o + 4) & ~3) + (h[0] & 0xFF) * 4) + (h[2] & 0xFF)
    count = h[3] & 0xFF
    start = table & 0x1FFFFFF
    if table >> 24 not in (8, 9) or not count or start + 2 * count > len(data):
        return None
    return [_u16(data, start + 2 * i) for i in range(count)]


def gift_script(items: list[str]) -> list[str]:
    """The picker as a script: VAR_RESULT 1, VAR_0x8000 the item and VAR_0x8001 one of it, or VAR_RESULT 0 (and the
    list's first item) if the bag has room for none of them. Uses GNU as numbered local labels."""
    out = []
    for item in dict.fromkeys(items):
        out += [f"\tcheckitemspace {item}", "\tgoto_if_eq VAR_RESULT, TRUE, 81f"]
    out += [f"\tsetvar VAR_0x8000, {items[0]}", "\tsetvar VAR_RESULT, 0", "\tgoto 89f", "81:", f"\trandom {len(items)}"]
    for i, item in enumerate(items):
        out += [f"\tgoto_if_ne VAR_RESULT, {i}, 82f", f"\tsetvar VAR_0x8000, {item}", "\tgoto 83f", "82:"]
    out += ["83:", "\tcheckitemspace VAR_0x8000", "\tgoto_if_eq VAR_RESULT, FALSE, 81b",
            "\tsetvar VAR_0x8001, 1", "\tsetvar VAR_RESULT, 1", "89:"]
    return out


# ---- trainer pickers -------------------------------------------------------------------------------------------
# Before a gym or rival battle Unbound runs a routine that leaves the trainer number in a variable, chosen by its
# difficulty setting (and sometimes VAR_0x8000). The port does not carry that setting, so the number it gives with
# the setting at 0 is the one to battle. A routine that reads any other saved variable (story progress, say) depends
# on what the player has done and is left alone.

VAR_DIFFICULTY = 0x50DF  # Unbound's
_VARGET = 0x0806E569
_SPECIAL_VARS = {0x020370B8: 0x8000, 0x020370D0: 0x800D}
_SWITCH = (0xB402, 0x4671, 0x0849, 0x0049, 0x5C09, 0x0049, 0x448E, 0xBC02, 0x4770)  # gcc's byte switch table helper
_PARTY_LEVEL = (0xB5F8, 0x2400, 0x0025, 0x2664)  # start of "highest level in the party", used on harder settings only


def pick_result(rom, addr: int, var8000: int | None = None) -> dict[int, int] | None:
    """Run the Thumb routine at `addr` with the difficulty variable reading 0. Returns the variables it wrote (0x8000,
    0x800D), or None for anything beyond the few instructions the pickers use."""
    data, pc = getattr(rom, "data", b""), _code_offset(addr)
    if pc is None:
        return None
    r: list[int | None] = [None] * 8
    z = c = None
    written: dict[int, int] = {}
    M = 0xFFFFFFFF
    for _ in range(120):
        h = _u16(data, pc)
        if h < 0:
            return None
        nxt, d, s, imm = pc + 2, h & 7, h >> 3 & 7, h & 0xFF

        def add(a, b, carry=0):
            v = a + b + carry
            return v & M, v & M == 0, v > M

        try:
            if h & 0xFE00 == 0xB400:      # push
                pass
            elif h & 0xFF00 == 0xBD00:    # pop {..., pc}
                return written
            elif h >> 11 == 9:            # ldr rX, [pc]
                r[h >> 8 & 7] = _u32(data, ((pc + 4) & ~3) + imm * 4)
            elif h >> 11 == 4:            # movs
                r[h >> 8 & 7], z = imm, imm == 0
            elif h >> 11 == 5:            # cmp rX, #imm
                _, z, c = add(r[h >> 8 & 7], ~imm & M, 1)
            elif h >> 11 in (6, 7):       # adds/subs rX, #imm
                x = h >> 8 & 7
                r[x], z, c = add(r[x], imm) if h >> 11 == 6 else add(r[x], ~imm & M, 1)
            elif h >> 11 == 3:            # adds/subs rd, rs, rn or #imm3
                v = h >> 6 & 7
                b = v if h & 0x400 else r[v]
                r[d], z, c = add(r[s], ~b & M, 1) if h & 0x200 else add(r[s], b)
            elif h >> 11 in (0, 1):       # lsls/lsrs #imm
                n, a = h >> 6 & 31, r[s]
                if h >> 11 == 0 and not n:   # movs rd, rs: an unknown value stays unknown
                    r[d] = a
                elif h >> 11 == 0:
                    r[d] = a << n & M
                else:
                    r[d] = a >> (n or 32)
                z = r[d] == 0
            elif h & 0xFFC0 == 0x4240:    # rsbs rd, rs, #0
                r[d], z, c = add(~r[s] & M, 0, 1)
            elif h & 0xFFC0 == 0x4140:    # adcs
                r[d], z, c = add(r[d], r[s], int(c))
            elif h & 0xFFC0 == 0x4000:    # ands
                r[d] &= r[s]
                z = r[d] == 0
            elif h & 0xFFC0 == 0x4280:    # cmp
                _, z, c = add(r[d], ~r[s] & M, 1)
            elif h & 0xFFC0 == 0x8800:    # ldrh rd, [rs]
                if r[s] != 0x020370B8 or (0x8000 not in written and var8000 is None):
                    return None
                r[d] = written.get(0x8000, var8000)
            elif h & 0xFFC0 == 0x8000:    # strh rd, [rs]
                written[_SPECIAL_VARS[r[s]]] = r[d] & 0xFFFF
            elif h >> 11 == 0x1E:         # bl: only a call to VarGet through a veneer
                t = _bl_target(data, pc)
                if t is None:
                    return None
                veneer = _u16(data, t)
                nxt = pc + 4
                if matches_signature(data, t, _SWITCH):
                    nxt = pc + 4 + 2 * data[pc + 4 + r[0]]
                elif matches_signature(data, t, _PARTY_LEVEL):
                    r[0] = r[1] = r[2] = r[3] = None
                elif veneer & 0xFF87 == 0x4700 and r[veneer >> 3 & 7] == _VARGET and r[0] == VAR_DIFFICULTY:
                    r[0] = 0
                    r[1] = r[2] = r[3] = None
                else:
                    return None
            elif h >> 11 == 0x1C:         # b
                nxt = pc + 4 + ((h & 0x7FF) - (0x800 if h & 0x400 else 0)) * 2
            elif h >> 12 == 0xD and h >> 8 & 15 in (0, 1, 8, 9):  # beq, bne, bhi, bls
                cond = h >> 8 & 15
                take = {0: z, 1: not z, 8: c and not z, 9: not c or z}[cond]
                if take:
                    nxt = pc + 4 + (imm - (0x100 if imm & 0x80 else 0)) * 2
            else:
                return None
        except (TypeError, KeyError):     # used a value that is not known
            return None
        pc = nxt
    return None


SPECIAL_SIGNATURES.update(script_code.SPECIALS)
SPECIAL_HELPERS.update(script_code.SPECIAL_HELPERS)
CALLNATIVE_SIGNATURES.update(script_code.NATIVES)
CALLNATIVE_HELPERS.update(script_code.NATIVE_HELPERS)
