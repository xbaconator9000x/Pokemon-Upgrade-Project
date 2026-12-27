"""More of the hacks' own script routines, read from their Thumb code, and the raw memory addresses scripts read and write.

SIGNATURES and HELPERS extend the tables of native.py and export_scripts.py: a routine is matched on its own instructions, so the
same public routine is recognised in every hack that uses it. `tables()` fills in what a helper needs from the ROM."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from . import raids

# ---- memory the scripts name by address ---------------------------------------------------------------------------------------
# FireRed 1.0 address -> the port's symbol, for data both games lay out the same way
_SPECIAL = {0x020370B8 + 2 * i: "gSpecialVar_" + n for i, n in enumerate(
    ["0x8000", "0x8001", "0x8002", "0x8003", "0x8004", "0x8005", "0x8006", "0x8007", "0x8008", "0x8009", "0x800A", "0x800B", "Result", "LastTalked", "Facing"])}
# address, size, symbol: byte for byte the same structure
_SAME = ((0x02037078, 8, "gPlayerAvatar"), (0x020204B4, 32 * 12, "gWindows"), (0x02036E28, 1, "gGlobalFieldTintMode"), (0x02021CD0, 0x20, "gStringVar1"), (0x02021CF0, 0x14, "gStringVar2"),
         (0x02021D04, 0x14, "gStringVar3"), (0x02021D18, 1000, "gStringVar4"))
_PARTY, _MON = 0x02024284, 100
# address, size, offset in gUpcFrRam, which UpcRefreshRam fills with what FireRed keeps there
_VIEW = ((0x0203F3A8, 6, 0), (0x02031DBC, 2, 6), (0x02036E50, 1, 8), (0x02036E58, 1, 9), (0x0203F4D8, 4, 12),
         (0x03005EA0, 9, 16))      # the public engine's clock: year, month, day, weekday, hour, minute, second
ZERO = "gUpcFrRam+10"


def symbol(addr: int) -> tuple[str, bool] | None:
    """(the port's name for a FireRed address, whether it must be refreshed first), or None for memory the port has no match for."""
    if 0x04000000 <= addr < 0x04000060:
        return f"0x{addr:X}", False               # a hardware register
    for a in (addr, addr - 1):
        if a in _SPECIAL:
            return _SPECIAL[a] + ("+1" if a != addr else ""), False
    for base, size, name in _SAME:
        if base <= addr < base + size:
            return name + (f"+{addr - base}" if addr > base else ""), False
    if _PARTY <= addr < _PARTY + 6 * _MON and (addr - _PARTY) % _MON >= 0x50:   # past the encrypted part both games agree
        return f"gParties+{addr - _PARTY}", False
    for base, size, off in _VIEW:
        if base <= addr < base + size:
            return f"gUpcFrRam+{off + addr - base}", True
    return None


def ram_command(c: dict, res) -> list[str] | None:
    """The lines for a script command that names memory by address, or None when it is not one."""
    n, a = c["name"], c["args"]
    ram = lambda v: isinstance(v, int) and 0x02000000 <= v < 0x08000000
    if n == "setptr" and ram(a["ptr"]) or n == "setptrbyte" and ram(a["destination"]):
        dst, src = (a["ptr"], a["value"]) if n == "setptr" else (a["destination"], a["srcIndex"])
        s = symbol(dst)
        if s is None:
            res.count("ram_write_dropped")
            return [f"\tnop @ UPC: writes 0x{dst:08X}, memory only the hack's own code uses"]
        res.count("ram_named")
        return [f"\t{n} {src}, {s[0]}"]
    if n == "loadword" and ram(a["value"]) and (s := symbol(a["value"])):   # a text the hack builds in memory
        return [f"\tloadword {a['destIndex']}, {s[0]}"]
    if n in ("compare_ptr_to_value", "compare_ptr_to_local", "loadbytefromptr", "compare_local_to_ptr"):
        key = "ptr" if "ptr" in a else "source"
        if not ram(a[key]):
            return None
        s = symbol(a[key])
        res.count("ram_named" if s else "ram_read_unknown")
        name, fresh = s or (ZERO, False)
        first = ["\tspecial UpcRefreshRam"] if fresh else []
        if s is None:
            first = [f"\t@ UPC: 0x{a[key]:08X} is memory only the hack's own code uses, read as 0"]
        args = {"compare_ptr_to_value": (name, a.get("value")), "compare_ptr_to_local": (name, a.get("local")), "loadbytefromptr": (a.get("destIndex"), name),
                "compare_local_to_ptr": (a.get("local"), name)}[n]
        return first + [f"\t{n} {args[0]}, {args[1]}"]
    if n == "copybyte" and (ram(a["source"]) or ram(a["destination"])):
        d, s = symbol(a["destination"]), symbol(a["source"])
        if d is None:
            res.count("ram_write_dropped")
            return [f"\tnop @ UPC: writes 0x{a['destination']:08X}, memory only the hack's own code uses"]
        res.count("ram_named" if s else "ram_read_unknown")
        name, fresh = s or (ZERO, False)
        return (["\tspecial UpcRefreshRam"] if fresh else []) + [f"\tcopybyte {d[0]}, {name}"]
    return None


# ---- routines ------------------------------------------------------------------------------------------------------------------
NATIVES: dict[str, tuple] = {   # callnative; the helper of the same name in NATIVE_HELPERS does the same
    # the public character portrait routines: variable 0x4500 picture, 0x4501 side, 0x4502 slot
    "portrait_show": (0xB5FF, (0, 0x4500), (4, 0x0806E455), ("bl", 0x4720), 0x7805, 0x220C, 0x4355),
    "portrait_hide": (0xB53F, (1, 0x0203C000), 0x7808, 0x2800, 0xD011, 0x2244, 0x4350, (5, 0x0202063C), 0x1940, (4, 0x08007281)),
    # drop party member VAR_0x8004 (never the last one); VAR_RESULT = 1 when done
    "party_remove": (0xB5FF, 0x2500, (6, 0x020370C0), (7, 0x02024029), 0x783C, 0x2C02, 0xDB18, 0x8833, 0x42A3, 0xD215),
    "party_level": (0xB503, (0, 0x020370C0), 0x8800, 0x2164, 0x4348, (1, 0x020242D8), 0x1809, 0x7809, (0, 0x020370B8), 0x8001, 0xBD03),
    # VAR_RESULT = VAR_0x8000 divided by VAR_RESULT, rounded up
    "divide_up": (0xB50F, (0, 0x020370B8), (1, 0x020370D0), 0x8800, 0x8809, 0x2200, 0x2300, 0x3301, 0x1852, 0x4282, 0xDBFB),
    "party_set_level": (0xB5FF, 0x2700, (6, 0x02024029), 0x7836, 0x42B7, 0xD02D, (0, 0x02024284), 0x2164, 0x4379, 0xB480, 0x1840),
    "dex_flag": (0xB510, (0, 0x4001), (3, 0x0806E569), ("bl", 0x4718), 0x1C04, (0, 0x4000), (3, 0x0806E569), ("bl", 0x4718), 0x1C21, 0x2400),
    "set_gender": (0xB507, (0, 0x0300500C), 0x6800, 0x3008, 0x7801, (2, 0x0203C231), 0x7011, (1, 0x020370B8), 0x7809, 0x7001, 0xBD07),
    "recalc_stats": (0xB50F, (0, 0x02024284), (1, 0x020370C0), 0x7809, 0x2264, 0x4351, 0x1840, (3, 0x0803E47D)),
    "set_mon_data": (0xB53F, (0, 0x020370C0), 0x8800, (1, 0x020370C2), 0x8809, (2, 0x020370C4), 0x8812, (3, 0x02024284), 0x2464, 0x4344),
    "find_species": (0xB510, 0x2400, (0, 0x02024284), 0x2164, 0x4361, 0x1840, 0x210B, (2, 0x0803FBE9), ("bl", 0x4710), (1, 0x020370C0), 0x880A, 0x4290),
    "evolve": (0xB510, (0, 0x0300537C), (1, 0x080568E1), 0x6001, (0, 0x020370C0), 0x8841, 0x2201, 0x8A03, (4, 0x080CDDA9)),
    "change_species": (0xB5FF, (0, 0x020370BA), 0x8800, 0x2164, 0x4348, (1, 0x02024284), 0x1840, 0x1C07, 0x210B, (3, 0x0803FBE9)),
    "trainer_pic_show": (0xB570, 0xB082, (0, 0x4001), (4, 0x0806E569), ("bl", 0x4720), 0x1C05, (0, 0x4002), ("bl", 0x4720), 0x1C06),
    "trainer_pic_hide": (0xB500, (1, 0x0203B7A8), 0x2200, 0x7808, 0x700A, (3, 0x0810C2E9), ("bl", 0x4718), 0xBD00),
    "save_game": (0xB500, (3, 0x080590D9), ("bl", 0x4718), 0x2000, (3, 0x080DA365), ("bl", 0x4718), 0xBD00),
    "object_xy": (0xB530, (0, 0x4000), (4, 0x0806E569), ("bl", 0x4720), (4, 0x0805E045), ("bl", 0x4720), (1, 0x02036E38), 0x2224),
    # a see-through text box for a scene, and back
    "glass_text_on": (0xB51F, 0x2380, (4, 0x02037AC0), 0x7023, 0x2210, (1, 0x050001E0)),
    "custom_mon": (0xB5F0, 0xB088, 0x2064, (1, 0x08002BB1), ("bl", 0x4708), 0x4680, (1, 0x0803D995), ("bl", 0x4708), 0x4640, (1, 0x0803D97D)),
    "soft_reset": (0xDF00,),
    # "<name>'s IVs:" (or EVs) of party member VAR_0x8004, written behind gStringVar1 for the message that follows
    "iv_text": (0xB580, 0xAF00, 0x2000, ("bl", 0xB5F0), 0x2001, 0xBC80, 0xBC02, 0x4708),
    "ev_text": (0xB5D0, 0xAF02, 0x2401, 0x0020, ("bl", 0xB5F0), 0x0020, 0xBCD0, 0xBC02, 0x4708),
}
SPECIALS: dict[str, tuple] = {
    # the public battle and wild hooks that keep their switches at 0x0203F480
    "next_shiny": (0xB500, (2, 0x0203F480), 0x7811, 0x2080, 0x4301, 0x7011, 0xBD00),
    # its "special 0x52" and 0x53: the next status written to a Pokemon is VAR_0x8004, which is how Ash Gray's Snorlax starts its battle asleep
    "next_status": (0xB500, (2, 0x020370C0), 0x8810, (3, 0x0203F480), 0x8851, 0x7058, 0x7099, 0x2040),
    "next_status_off": (0xB500, (2, 0x0203F480), 0x2000, 0x7050, 0x7090, 0x20BF, 0x7811, 0x4008),
    "swarm_on": (0xB5F0, (7, 0x020370C0), 0x8838, (6, 0x0203F480), 0x8879, 0x88BA, 0x88FB, 0x2401, 0x0424),
    # Ash Gray's table points two instructions into this one; it switches the swarm off with species and chance 0 as well
    "swarm_off_late": (0x2000, 0x6090, 0x8090, 0x70D0, 0x7190, 0x20DF, 0x7811, 0x4008),
    "swarm_off": (0xB500, (2, 0x0203F480), 0x2000, 0x6090, 0x8090, 0x70D0, 0x7190, 0x20DF),
    # the public "special 0x3F": the variable named at 0x0203F4D8 -= the one named at 0x0203F4DA; TRUE if nothing is left
    "var_subtract": (0xB51E, (3, 0x0203F4D8), 0x8818, 0x885C, ("bl", 0x4900), 0x1C03, 0x1C20, 0x1C1C),
    # the public "special 0x62": drop party member VAR_0x8004, or the whole party for 15
    # Ash Gray's walking scripts ask what is underfoot, roll for an encounter as if in grass or water, and read the Safari counters
    "tile_id": (0xB51E, (1, 0x020370C0), 0x8808, 0x8849, 0x3107, 0x3007, 0x2200, ("bl", 0x4B00)),
    "tile_terrain": (0xB51E, (4, 0x020370C0), 0x8820, 0x8861, 0x3107, 0x3007, 0x22FF, ("bl", 0x4B01)),
    "roll_grass": (0xB5F0, 0x4647, 0xB480, 0xB082, (0, 0x01000202), 0x0604, 0x0E24),
    "roll_water": (0xB5F0, 0x4647, 0xB480, 0xB082, (0, 0x22000410), 0x0604, 0x0E24),
    "safari_balls": (0xB500, (2, 0x020370C0), (1, 0x02039994), 0x7808, 0x7010, 0x7849, 0x7091),
    "safari_steps": (0xB500, (0, 0x02039996), 0x8800, 0xBD00),
    "safari_steps_set": (0xB500, (0, 0x020370C0), 0x8800, (1, 0x02039996), 0x8008, 0xBD00),
    "party_drop": (0xB5FE, 0x2000, (7, 0x020370C0), (6, 0x02024284), (5, 0x02024029), 0x883F, 0x2F0F, 0xD028),
}
NATIVE_HELPERS = {"portrait_show": "UpcPortraitShow", "portrait_hide": "UpcPortraitHide", "party_remove": "UpcPartyRemove", "party_level": "UpcPartyLevel",
                  "divide_up": "UpcDivideUp", "party_set_level": "UpcPartySetLevel", "dex_flag": "UpcDexFlag", "set_gender": "UpcSetPlayerGender",
                  "recalc_stats": "UpcRecalcStats", "set_mon_data": "UpcSetMonDataFr", "find_species": "UpcFindSpecies", "evolve": "UpcEvolvePartyMon",
                  "change_species": "UpcChangeSpecies", "trainer_pic_show": "UpcTrainerPicShow", "trainer_pic_hide": "UpcTrainerPicHide", "save_game": "UpcSaveGame",
                  "object_xy": "UpcGetObjectXY", "glass_text_on": "UpcGlassTextOn", "glass_text_off": "UpcGlassTextOff", "custom_mon": "UpcGiveCustomMon",
                  "soft_reset": "UpcSoftReset", "iv_text": "UpcIvText", "ev_text": "UpcEvText"}
SPECIAL_HELPERS = {"swarm_on": "UpcSwarmOn", "swarm_off": "UpcSwarmOff", "swarm_off_late": "UpcSwarmOff", "next_shiny": "UpcNextWildShinySet", "next_status": "UpcNextWildStatusSet", "next_status_off": "UpcNextWildStatusOff", "var_subtract": "UpcVarSubtract", "party_drop": "UpcPartyDrop",
                   "tile_id": "UpcTileId", "tile_terrain": "UpcTileTerrain", "roll_grass": "UpcRollGrass", "roll_water": "UpcRollWater",
                   "safari_balls": "UpcSafariBalls", "safari_steps": "UpcSafariSteps", "safari_steps_set": "UpcSafariStepsSet"}
# CFRU (skeli's Complete Fire Red Upgrade) numbers its specials the same in every hack; these were read in its source
CFRU_SPECIALS = {0x0F: "UpcCfruAddEv", 0x10: "UpcCfruSetIv", 0x13: "UpcCfruFriendship", 0x16: "UpcCfruSetSpecies", 0x17: "UpcCfruSetMove", 0x64: "UpcCfruSetStatus", 0xAF: "UpcCfruDismount",
                 0xB2: "UpcCfruTypeInParty", 0xCC: "UpcCfruDracoMeteor", 0x101: "UpcCfruCanFly", 0x10A: "UpcCfruCanCut", 0x10B: "UpcCfruCanSmash", 0x10C: "UpcCfruCanPush",
                 **raids.SPECIALS, 0xAC: "UpcSecondTrainerText", 0x55: "UpcFacilityStreakStep", 0x56: "UpcFacilityPoints", 0x57: "UpcFacilityRecords",
                 0x67: "UpcFacilityRandomTeam", 0x68: "UpcFacilityGiveSpecies", 0x69: "UpcFacilityGiveRandom", 0x6A: "UpcFacilityGiveSpread", 0x6E: "UpcFacilityNoRecord",
                 0xEA: "UpcFacilityNoRecord", 0x70: "UpcFacilityMineRules", 0xE7: "UpcFacilityMakeTeam", 0xE9: "UpcFacilityRingChoose", 0x6D: "UpcFacilityPartner", 0x72: "UpcFacilityCircus", 0x58: "UpcCfruSwarm", 0x75: "UpcCfruMeasure", 0x76: "UpcCfruCompareSize", 0x9C: "UpcCfruCatchLesson",
                 0xE2: "UpcCfruDexComplete", 0x12C: "UpcCfruPhrase", 0x14: "UpcCfruSetBall", 0x46: "UpcTimerStart", 0x47: "UpcTimerHalt", 0x48: "UpcTimerResume",
                 0x49: "UpcTimerStop", 0x4A: "UpcTimerValue", 0x4B: "UpcTimerStop", 0x4D: "UpcTimerReached", 0x4E: "UpcTimerHalt", 0x4F: "UpcTimerResume",
                 0x50: "UpcTimerToVar", 0x61: "UpcTimerFromVar", 0x52: "UpcFacilityPickTrainer", 0x53: "UpcFacilityIntroText", 0xD1: "UpcSetFollower"}
# helpers that end by continuing the script themselves keep the script's waitstate
KEEPS_WAITSTATE = {"evolve"}


def is_glass_text_off(data: bytes, o: int) -> bool:
    """Its partner has no unusual first instructions: a run of byte writes to the same blend registers."""
    if data[o:o + 2] != b"\x1f\xb5" and data[o:o + 2] != b"\x03\xb5" and data[o:o + 2] != b"\x07\xb5" and data[o:o + 2] != b"\x0f\xb5":
        return False
    return data.find(struct.pack("<4I", 0x04000048, 0x04000049, 0x04000050, 0x04000051), o, o + 0x140) > 0 and \
        data.find(struct.pack("<I", 0x050001E0), o, o + 0x108) < 0


def is_no_code(data: bytes, o: int, addr: int) -> bool:
    """A callnative into something that is not a routine: the game hangs or restarts there. Hacks end a scene that way."""
    if not addr & 1:
        return True
    code = struct.unpack_from("<160H", data, o) if o + 320 <= len(data) else ()
    # compilers put a constant or two before the push; taking such routines for no code restarted Unbound at the edge of a city
    if not code or any(h >> 8 in (0xB4, 0xB5) for h in code[:6]) or code[0] >> 11 == 9:
        return False
    ends = any(h in (0x4700, 0x4708, 0x4710, 0x4718, 0x4720, 0x4770, 0x46F7) or h >> 8 == 0xBD for h in code)
    return not ends


HELPERS = {
    "UpcRefreshRam": """
// What FireRed keeps at some addresses the hack's scripts read directly, with FireRed's own map numbers:
// 0 to 5 the current map and the two before it, 6 and 7 the last warp's destination, 8 and 9 the player's directions
EWRAM_DATA u8 gUpcFrRam[28] = {0};
static const u16 sUpcFrMaps[][2] = { // the port's map, FireRed's group | number << 8
/*FRMAPS*/};

static u16 UpcFrMap(u32 group, u32 num)
{
    u32 i, map = num | (group << 8);

    for (i = 0; i < ARRAY_COUNT(sUpcFrMaps); i++)
    {
        if (sUpcFrMaps[i][0] == map)
            return sUpcFrMaps[i][1];
    }
    return 0xFFFF;
}

void UpcRefreshRam(void)
{
    struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];
    u16 here = UpcFrMap(gSaveBlock1Ptr->location.mapGroup, gSaveBlock1Ptr->location.mapNum);
    u16 last = UpcFrMap(gLastUsedWarp.mapGroup, gLastUsedWarp.mapNum);

    gUpcFrRam[0] = gUpcFrRam[6] = here;
    gUpcFrRam[1] = gUpcFrRam[7] = here >> 8;
    gUpcFrRam[2] = gUpcFrRam[4] = last;
    gUpcFrRam[3] = gUpcFrRam[5] = last >> 8;
    gUpcFrRam[8] = player->facingDirection | (player->movementDirection << 4);
    gUpcFrRam[9] = player->previousMovementDirection;
    gUpcFrRam[10] = 0;
    {
        struct SiiRtcInfo rtc;
        u32 year;

        RtcGetInfo(&rtc);
        year = 2000 + ConvertBcdToBinary(rtc.year);
        gUpcFrRam[16] = year;
        gUpcFrRam[17] = year >> 8;
        gUpcFrRam[19] = ConvertBcdToBinary(rtc.month);
        gUpcFrRam[20] = ConvertBcdToBinary(rtc.day);
        gUpcFrRam[21] = rtc.dayOfWeek;
        gUpcFrRam[22] = ConvertBcdToBinary(rtc.hour);
        gUpcFrRam[23] = ConvertBcdToBinary(rtc.minute);
        gUpcFrRam[24] = ConvertBcdToBinary(rtc.second);
    }
}
""",
    "UpcTileId": """
u16 UpcTileId(void)
{
    return MapGridGetMetatileIdAt(gSpecialVar_0x8004 + MAP_OFFSET, gSpecialVar_0x8005 + MAP_OFFSET);
}
""",
    "UpcTileTerrain": """
// 1 where grass or cave floor has encounters, 2 where water has, 0 elsewhere (FireRed keeps this in the tile's attributes)
u16 UpcTileTerrain(void)
{
    u32 behavior = MapGridGetMetatileBehaviorAt(gSpecialVar_0x8004 + MAP_OFFSET, gSpecialVar_0x8005 + MAP_OFFSET);
    u32 terrain = MetatileBehavior_IsLandWildEncounter(behavior) ? 1 : MetatileBehavior_IsWaterWildEncounter(behavior) ? 2 : 0;

    gSpecialVar_0x8004 = terrain;
    gSpecialVar_0x8005 = behavior;
    return terrain;
}
""",
    "UpcRollGrass": """
void UpcRollGrass(void)
{
    StandardWildEncounter(MB_TALL_GRASS, MB_TALL_GRASS);
}
""",
    "UpcRollWater": """
void UpcRollWater(void)
{
    StandardWildEncounter(MB_POND_WATER, MB_POND_WATER);
}
""",
    "UpcSafariBalls": """
u16 UpcSafariBalls(void)
{
    gSpecialVar_0x8004 = gNumSafariBalls;
    return gNumSafariBalls;
}
""",
    "UpcSafariSteps": """
u16 UpcSafariSteps(void)
{
    return gSafariZoneStepCounter;
}
""",
    "UpcSafariStepsSet": """
void UpcSafariStepsSet(void)
{
    gSafariZoneStepCounter = gSpecialVar_0x8004;
}
""",
    "UpcVarSubtract": """
u16 UpcVarSubtract(void)
{
    u16 a = gUpcFrRam[12] | (gUpcFrRam[13] << 8), b = gUpcFrRam[14] | (gUpcFrRam[15] << 8);
    s32 left = VarGet(a) - VarGet(b);

    VarSet(a, left);
    return left <= 0;
}
""",
    "UpcPartyRemove": """
void UpcPartyRemove(void)
{
    if (CalculatePlayerPartyCount() < 2 || gSpecialVar_0x8004 >= gPartiesCount[B_TRAINER_PLAYER])
        return;
    ZeroMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004]);
    CompactPartySlots();
    CalculatePlayerPartyCount();
    gSpecialVar_Result = TRUE;
}
""",
    "UpcPartyDrop": """
void UpcPartyDrop(void)
{
    if (gSpecialVar_0x8004 == 15)
        ZeroPlayerPartyMons();
    else if (gSpecialVar_0x8004 < CalculatePlayerPartyCount())
        ZeroMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004]);
    CompactPartySlots();
    CalculatePlayerPartyCount();
}
""",
    "UpcPartyLevel": """
void UpcPartyLevel(void)
{
    gSpecialVar_0x8000 = GetMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004], MON_DATA_LEVEL);
}
""",
    "UpcDivideUp": """
void UpcDivideUp(void)
{
    u32 by = gSpecialVar_Result;

    if (by != 0)
        gSpecialVar_Result = gSpecialVar_0x8000 == 0 ? 1 : (gSpecialVar_0x8000 + by - 1) / by;
}
""",
    "UpcPartySetLevel": """
void UpcPartySetLevel(void)
{
    u32 i, exp, level = gSpecialVar_0x8000 > MAX_LEVEL ? MAX_LEVEL : gSpecialVar_0x8000;

    for (i = 0; i < CalculatePlayerPartyCount(); i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];

        exp = gExperienceTables[gSpeciesInfo[GetMonData(mon, MON_DATA_SPECIES)].growthRate][level];
        SetMonData(mon, MON_DATA_EXP, &exp);
        CalculateMonStats(mon);
    }
}
""",
    "UpcHackNumbers": """
// the hack's species and item numbers, as its scripts hold them
static const u16 sUpcHackSpecies[] = {/*HACKSPECIES*/};
static const u16 sUpcHackItems[] = {/*HACKITEMS*/};
static const u16 UNUSED sUpcHackMoves[] = {/*HACKMOVES*/};

static u16 UNUSED UpcSpecies(u32 id)
{
    return id < ARRAY_COUNT(sUpcHackSpecies) && sUpcHackSpecies[id] ? sUpcHackSpecies[id] : id;
}

static u16 UNUSED UpcItem(u32 id)
{
    return id < ARRAY_COUNT(sUpcHackItems) && sUpcHackItems[id] ? sUpcHackItems[id] : id;
}

static u16 UNUSED UpcMove(u32 id)
{
    return id < ARRAY_COUNT(sUpcHackMoves) && sUpcHackMoves[id] ? sUpcHackMoves[id] : id;
}
""",
    "UpcCfruSwarm": """
// special 0x58: today's swarm. STR_VAR_1 the place, STR_VAR_2 the Pokemon; returns the species. Half the wild Pokemon met there are it.
static const struct { u16 section; u16 species; } sUpcSwarms[] = {/*SWARMS*/};

static u32 UpcSwarmToday(void)
{
    RtcCalcLocalTime();
    return (gLocalTime.days * 7 + gLocalTime.days / 7) % ARRAY_COUNT(sUpcSwarms);
}

u16 UpcCfruSwarm(void)
{
    u32 i = UpcSwarmToday();

    if (sUpcSwarms[i].species == SPECIES_NONE)
        return SPECIES_NONE;
    GetMapName(gStringVar1, sUpcSwarms[i].section, 0);
    StringCopy(gStringVar2, GetSpeciesName(sUpcSwarms[i].species));
    return sUpcSwarms[i].species;
}

void UpcDailySwarm(u16 *species)
{
    u32 i = UpcSwarmToday();

    if (sUpcSwarms[i].species != SPECIES_NONE && sUpcSwarms[i].section == GetCurrentRegionMapSectionId() && Random() % 100 < 50)
        *species = sUpcSwarms[i].species;
}
""",
    "UpcCfruMeasure": """
void UpcMonSizeName(u32 species, u16 *record);
// VAR_0x8005 names the variable that holds the record, VAR_0x8006 the species
void UpcCfruMeasure(void)
{
    UpcMonSizeName(UpcSpecies(gSpecialVar_0x8006), GetVarPointer(gSpecialVar_0x8005));
}
""",
    "UpcCfruCompareSize": """
u32 UpcMonSizeCompare(u32 species, u16 *record);
// 1 another species, 2 smaller, 3 bigger (and the new record), 4 the same
u16 UpcCfruCompareSize(void)
{
    return UpcMonSizeCompare(UpcSpecies(gSpecialVar_0x8006), GetVarPointer(gSpecialVar_0x8005));
}
""",
    "UpcCfruCatchLesson": """
void UpcCatchLesson(u32 species, u32 level);
// someone shows how to catch: species VAR_0x8004 at level VAR_0x8005
void UpcCfruCatchLesson(void)
{
    UpcCatchLesson(UpcSpecies(gSpecialVar_0x8004), gSpecialVar_0x8005);
}
""",
    "UpcCfruDexComplete": """
enum { NUM_LAND_SLOTS = 12, NUM_WATER_SLOTS = 5 };

static bool32 UpcAllCaught(const struct WildPokemonInfo *info, u32 count)
{
    u32 i;

    if (info == NULL)
        return TRUE;
    for (i = 0; i < count; i++)
        if (info->wildPokemon[i].species != SPECIES_NONE
         && !GetSetPokedexFlag(SpeciesToNationalPokedexNum(info->wildPokemon[i].species), FLAG_GET_CAUGHT))
            return FALSE;
    return TRUE;
}

// every wild Pokemon of this place caught?
void UpcCfruDexComplete(void)
{
    u32 id = GetCurrentMapWildMonHeaderId();

    gSpecialVar_Result = TRUE;
    if (id != HEADER_NONE)
        gSpecialVar_Result = UpcAllCaught(gWildMonHeaders[id].encounterTypes[0].landMonsInfo, NUM_LAND_SLOTS)
                          && UpcAllCaught(gWildMonHeaders[id].encounterTypes[0].waterMonsInfo, NUM_WATER_SLOTS);
}
""",
    "UpcDexFlag": """
// species VAR_TEMP_0: case VAR_TEMP_1 0 seen? 1 caught? 2 mark seen, 3 mark caught
void UpcDexFlag(void)
{
    u32 what = VarGet(VAR_TEMP_1), result = GetSetPokedexFlag(SpeciesToNationalPokedexNum(UpcSpecies(VarGet(VAR_TEMP_0))), what);

    if (what <= 1)
        gSpecialVar_Result = result;
}
""",
    "UpcSetPlayerGender": """
void UpcSetPlayerGender(void)
{
    gSaveBlock2Ptr->playerGender = gSpecialVar_0x8000;
}
""",
    "UpcRecalcStats": """
void UpcRecalcStats(void)
{
    if (gSpecialVar_0x8004 < PARTY_SIZE)
        CalculateMonStats(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004]);
}
""",
    "UpcSetMonDataFr": """
// party member VAR_0x8004: FireRed's data field VAR_0x8005 = VAR_0x8006
void UpcSetMonDataFr(void)
{
    static const u8 sFields[][2] =
    {
        {12, MON_DATA_HELD_ITEM}, {26, MON_DATA_HP_EV}, {27, MON_DATA_ATK_EV}, {28, MON_DATA_DEF_EV}, {29, MON_DATA_SPEED_EV}, {30, MON_DATA_SPATK_EV},
        {31, MON_DATA_SPDEF_EV}, {32, MON_DATA_FRIENDSHIP}, {39, MON_DATA_HP_IV}, {40, MON_DATA_ATK_IV}, {41, MON_DATA_DEF_IV}, {42, MON_DATA_SPEED_IV},
        {43, MON_DATA_SPATK_IV}, {44, MON_DATA_SPDEF_IV}, {55, MON_DATA_STATUS}, {57, MON_DATA_HP},
    };
    u32 i, value = gSpecialVar_0x8005 == 12 ? UpcItem(gSpecialVar_0x8006) : gSpecialVar_0x8006;

    for (i = 0; i < ARRAY_COUNT(sFields); i++)
    {
        if (sFields[i][0] == gSpecialVar_0x8005 && gSpecialVar_0x8004 < PARTY_SIZE)
            SetMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004], sFields[i][1], &value);
    }
}
""",
    "UpcFindSpecies": """
// VAR_RESULT = the first party member of species VAR_0x8004 that is not an Egg, or 255
void UpcFindSpecies(void)
{
    u32 i, species = UpcSpecies(gSpecialVar_0x8004);

    gSpecialVar_Result = 255;
    for (i = 0; i < CalculatePlayerPartyCount(); i++)
    {
        if (GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG) == species)
        {
            gSpecialVar_Result = i;
            return;
        }
    }
}
""",
    "UpcEvolvePartyMon": """
// party member VAR_RESULT evolves into species VAR_0x8005
void UpcEvolvePartyMon(void)
{
    if (gSpecialVar_Result < PARTY_SIZE)
    {
        gCB2_AfterEvolution = CB2_ReturnToFieldContinueScriptPlayMapMusic;
        BeginEvolutionScene(&gParties[B_TRAINER_PLAYER][gSpecialVar_Result], UpcSpecies(gSpecialVar_0x8005), TRUE, gSpecialVar_Result);
    }
    else
    {
        ScriptContext_Enable();
    }
}
""",
    "UpcChangeSpecies": """
// party member VAR_0x8001 becomes species VAR_0x8002 at the same level, with a new name unless it was nicknamed
void UpcChangeSpecies(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8001 < PARTY_SIZE ? gSpecialVar_0x8001 : 0];
    u16 old = GetMonData(mon, MON_DATA_SPECIES), species = UpcSpecies(gSpecialVar_0x8002);
    u32 level = GetMonData(mon, MON_DATA_LEVEL), exp = gExperienceTables[gSpeciesInfo[species].growthRate][level];

    GetMonData(mon, MON_DATA_NICKNAME, gStringVar1);
    SetMonData(mon, MON_DATA_SPECIES, &species);
    SetMonData(mon, MON_DATA_EXP, &exp);
    CalculateMonStats(mon);
    if (!StringCompare(gStringVar1, GetSpeciesName(old)))
        SetMonData(mon, MON_DATA_NICKNAME, GetSpeciesName(species));
    GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_SET_SEEN);
    GetSetPokedexFlag(SpeciesToNationalPokedexNum(species), FLAG_SET_CAUGHT);
    gSpecialVar_0x8000 = gSpecialVar_0x8002;
}
""",
    "UpcCfruMon": """
// CFRU's Pokemon routines: party member VAR_0x8004, or box VAR_0x8000 slot VAR_0x8001 when VAR_0x8003 is 1
static struct BoxPokemon *UpcCfruBox(void)
{
    if (gSpecialVar_0x8003 == 1)
        return GetBoxedMonPtr(gSpecialVar_0x8000, gSpecialVar_0x8001);
    return gSpecialVar_0x8004 < PARTY_SIZE ? &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004].box : NULL;
}

static void UpcCfruSet(u32 field, u32 value)
{
    struct BoxPokemon *mon = UpcCfruBox();

    if (mon == NULL)
        return;
    SetBoxMonData(mon, field, &value);
    if (gSpecialVar_0x8003 != 1)
        CalculateMonStats(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004]);
}
""",
    "UpcCfruSetIv": """
// special 0x10: stat VAR_0x8005 (6: all of them) gets the IV VAR_0x8006
void UpcCfruSetIv(void)
{
    u32 i, stat = gSpecialVar_0x8005, value = min(gSpecialVar_0x8006, MAX_PER_STAT_IVS);

    for (i = 0; i < NUM_STATS; i++)
    {
        if (stat == i || stat == NUM_STATS)
            UpcCfruSet(MON_DATA_HP_IV + i, value);
    }
    gSpecialVar_0x8005 = value;
}
""",
    "UpcCfruAddEv": """
// special 0xF: stat VAR_0x8005 gains VAR_0x8006 effort, or loses it when bit 8 is set
void UpcCfruAddEv(void)
{
    struct BoxPokemon *mon = UpcCfruBox();
    s32 value, amount = gSpecialVar_0x8006 & 0xFF;

    if (mon == NULL || gSpecialVar_0x8005 >= NUM_STATS)
        return;
    value = GetBoxMonData(mon, MON_DATA_HP_EV + gSpecialVar_0x8005) + (gSpecialVar_0x8006 & 0x100 ? -amount : amount);
    value = min(max(value, 0), MAX_PER_STAT_EVS);
    UpcCfruSet(MON_DATA_HP_EV + gSpecialVar_0x8005, value);
    gSpecialVar_0x8005 = value;
}
""",
    "UpcCfruSetBall": """
// special 0x14: the ball it was caught in becomes number VAR_0x8005 of CFRU's list
void UpcCfruSetBall(void)
{
    static const u8 sBalls[] = {BALL_MASTER, BALL_ULTRA, BALL_GREAT, BALL_POKE, BALL_SAFARI, BALL_NET, BALL_DIVE, BALL_NEST, BALL_REPEAT, BALL_TIMER,
        BALL_LUXURY, BALL_PREMIER, BALL_DUSK, BALL_HEAL, BALL_QUICK, BALL_CHERISH, BALL_PARK, BALL_FAST, BALL_LEVEL, BALL_LURE, BALL_HEAVY, BALL_LOVE,
        BALL_FRIEND, BALL_MOON, BALL_SPORT, BALL_BEAST, BALL_DREAM};

    if (gSpecialVar_0x8005 < ARRAY_COUNT(sBalls))
        UpcCfruSet(MON_DATA_POKEBALL, sBalls[gSpecialVar_0x8005]);
}
""",
    "UpcTimerCommon": """
// CFRU's timer specials count seconds with two chained hardware timers; the frame counter does the same job
static EWRAM_DATA u32 sUpcTimerFrom = 0;
static EWRAM_DATA u32 sUpcTimerHeld = 0;
static EWRAM_DATA bool8 sUpcTimerRuns = FALSE;

static u32 UpcTimerFrames(void)
{
    return sUpcTimerHeld + (sUpcTimerRuns ? gMain.vblankCounter1 - sUpcTimerFrom : 0);
}
""",
    "UpcTimerStart": """
void UpcTimerStart(void)
{
    sUpcTimerHeld = 0;
    sUpcTimerFrom = gMain.vblankCounter1;
    sUpcTimerRuns = TRUE;
}
""",
    "UpcTimerHalt": """
void UpcTimerHalt(void)
{
    sUpcTimerHeld = UpcTimerFrames();
    sUpcTimerRuns = FALSE;
}
""",
    "UpcTimerResume": """
void UpcTimerResume(void)
{
    if (!sUpcTimerRuns)
        sUpcTimerFrom = gMain.vblankCounter1;
    sUpcTimerRuns = TRUE;
}
""",
    "UpcTimerValue": """
u16 UpcTimerValue(void)
{
    return min(UpcTimerFrames() * 100 / 5973, 0xFFFF);
}
""",
    "UpcTimerStop": """
u16 UpcTimerStop(void)
{
    sUpcTimerHeld = UpcTimerFrames();
    sUpcTimerRuns = FALSE;
    return UpcTimerValue();
}
""",
    "UpcTimerReached": """
// special 0x4D: TRUE once the seconds reach VAR 0x8010
u16 UpcTimerReached(void)
{
    return UpcTimerValue() >= gSpecialVar_MonBoxId;
}
""",
    "UpcTimerToVar": """
void UpcTimerToVar(void)
{
    VarSet(gSpecialVar_0x8006, UpcTimerValue());
}
""",
    "UpcTimerFromVar": """
void UpcTimerFromVar(void)
{
    sUpcTimerHeld = VarGet(gSpecialVar_0x8006) * 5973 / 100;
    sUpcTimerFrom = gMain.vblankCounter1;
}
""",
    "UpcCfruFriendship": """
// special 0x13: friendship plus VAR_0x8005, or minus it when bit 8 is set
void UpcCfruFriendship(void)
{
    struct BoxPokemon *mon = UpcCfruBox();
    s32 value, amount = gSpecialVar_0x8005 & 0xFF;

    if (mon == NULL)
        return;
    value = GetBoxMonData(mon, MON_DATA_FRIENDSHIP) + (gSpecialVar_0x8005 & 0x100 ? -amount : amount);
    value = min(max(value, 0), MAX_FRIENDSHIP);
    UpcCfruSet(MON_DATA_FRIENDSHIP, value);
    gSpecialVar_0x8005 = value;
    gSpecialVar_0x8006 = 0;
}
""",
    "UpcCfruSetSpecies": """
// special 0x16: the Pokemon becomes species VAR_0x8005; its name follows unless it has a nickname
void UpcCfruSetSpecies(void)
{
    struct BoxPokemon *mon = UpcCfruBox();
    u32 old, species = UpcSpecies(gSpecialVar_0x8005);

    if (mon == NULL || species == SPECIES_NONE || species >= NUM_SPECIES)
        return;
    old = GetBoxMonData(mon, MON_DATA_SPECIES);
    GetBoxMonData(mon, MON_DATA_NICKNAME, gStringVar4);
    UpcCfruSet(MON_DATA_SPECIES, species);
    if (!StringCompare(gStringVar4, GetSpeciesName(old)))
        SetBoxMonData(mon, MON_DATA_NICKNAME, GetSpeciesName(species));
}
""",
    "UpcCfruSetMove": """
// special 0x17: teach move VAR_0x8006, over the one in slot VAR_0x8005 when there is no empty slot
void UpcCfruSetMove(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];
    u32 move = UpcMove(gSpecialVar_0x8006);

    if (gSpecialVar_0x8004 >= PARTY_SIZE || gSpecialVar_0x8005 > MAX_MON_MOVES || move == MOVE_NONE)
        return;
    if (GiveMoveToMon(mon, move) == MON_HAS_MAX_MOVES && gSpecialVar_0x8005 < MAX_MON_MOVES)
    {
        SetMonMoveSlot(mon, move, gSpecialVar_0x8005);
        RemoveMonPPBonus(mon, gSpecialVar_0x8005);
    }
}
""",
    "UpcCfruSetStatus": """
// special 0x64: status condition VAR_0x8005 on party member VAR_0x8004 (15: everyone)
void UpcCfruSetStatus(void)
{
    u32 i, status = gSpecialVar_0x8005;

    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];

        if ((gSpecialVar_0x8004 == i || gSpecialVar_0x8004 == 15) && GetMonData(mon, MON_DATA_SPECIES_OR_EGG) != SPECIES_EGG && GetMonData(mon, MON_DATA_HP) != 0)
            SetMonData(mon, MON_DATA_STATUS, &status);
    }
}
""",
    "UpcCfruDismount": """
// special 0xAF: off the bicycle
void UpcCfruDismount(void)
{
    if (TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_MACH_BIKE | PLAYER_AVATAR_FLAG_ACRO_BIKE))
    {
        SetPlayerAvatarTransitionFlags(PLAYER_AVATAR_FLAG_ON_FOOT);
        Overworld_ClearSavedMusic();
        Overworld_PlaySpecialMapMusic();
    }
}
""",
    "UpcCfruFieldMove": """
// specials 0x10A to 0x10C: VAR_0x8004 = the party member that can Cut, Rock Smash or use Strength here (6: none)
static void UpcCfruFieldMoveUser(u32 badge, u32 move, u32 hm)
{
    u32 i;

    gSpecialVar_0x8004 = PARTY_SIZE;
    if (!FlagGet(badge) || TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))
        return;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];
        u32 species = GetMonData(mon, MON_DATA_SPECIES_OR_EGG);

        if (species == SPECIES_NONE || species == SPECIES_EGG)
            continue;
        if (MonKnowsMove(mon, move) || (CheckBagHasItem(hm, 1) && CanLearnTeachableMove(species, move)))
        {
            gSpecialVar_0x8004 = i;
            return;
        }
    }
}
""",
    "UpcCfruCanCut": "\nvoid UpcCfruCanCut(void)\n{\n    UpcCfruFieldMoveUser(FLAG_BADGE02_GET, MOVE_CUT, ITEM_HM01);\n}\n",
    "UpcCfruCanSmash": "\nvoid UpcCfruCanSmash(void)\n{\n    UpcCfruFieldMoveUser(FLAG_BADGE06_GET, MOVE_ROCK_SMASH, ITEM_HM06);\n}\n",
    "UpcCfruCanPush": "\nvoid UpcCfruCanPush(void)\n{\n    UpcCfruFieldMoveUser(FLAG_BADGE04_GET, MOVE_STRENGTH, ITEM_HM04);\n}\n",
    "UpcCfruCanFly": "\n// special 0x101: may the player fly from here?\nvoid UpcCfruCanFly(void)\n{\n    gSpecialVar_Result = Overworld_MapTypeAllowsTeleportAndFly(gMapHeader.mapType);\n}\n",
    "UpcCfruTypeInParty": """
// special 0xB2: VAR_RESULT = the first party member of type VAR_0x8000 (6: none)
void UpcCfruTypeInParty(void)
{
    static const u8 sTypes[] = {TYPE_NORMAL, TYPE_FIGHTING, TYPE_FLYING, TYPE_POISON, TYPE_GROUND, TYPE_ROCK, TYPE_BUG, TYPE_GHOST, TYPE_STEEL, TYPE_MYSTERY, TYPE_FIRE, TYPE_WATER,
                                TYPE_GRASS, TYPE_ELECTRIC, TYPE_PSYCHIC, TYPE_ICE, TYPE_DRAGON, TYPE_DARK, [23] = TYPE_FAIRY};
    u32 i, type = gSpecialVar_0x8000 < ARRAY_COUNT(sTypes) ? sTypes[gSpecialVar_0x8000] : TYPE_NONE;

    gSpecialVar_Result = PARTY_SIZE;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        u32 species = GetMonData(&gParties[B_TRAINER_PLAYER][i], MON_DATA_SPECIES_OR_EGG);

        if (species != SPECIES_NONE && species != SPECIES_EGG && (GetSpeciesType(species, 0) == type || GetSpeciesType(species, 1) == type))
        {
            gSpecialVar_Result = i;
            return;
        }
    }
}
""",
    "UpcCfruDracoMeteor": """
// special 0xCC: is there a Dragon that does not know Draco Meteor yet?
void UpcCfruDracoMeteor(void)
{
    u32 i;

    gSpecialVar_Result = FALSE;
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];
        u32 species = GetMonData(mon, MON_DATA_SPECIES_OR_EGG);

        if (species != SPECIES_NONE && species != SPECIES_EGG && (GetSpeciesType(species, 0) == TYPE_DRAGON || GetSpeciesType(species, 1) == TYPE_DRAGON)
         && !MonKnowsMove(mon, MOVE_DRACO_METEOR))
            gSpecialVar_Result = TRUE;
    }
}
""",
    "UpcCfruPhrase": """
// special 0x12C: type a phrase into gStringVar1 (special 0x12D compares it)
void UpcCfruPhrase(void)
{
    gStringVar1[0] = 0xFF;
#ifdef UPC_NAMING_KINDS
    DoNamingScreen(UPC_NAMING_KINDS > 1 ? NAMING_SCREEN_RIVAL + 2 : NAMING_SCREEN_CODE, gStringVar1, 0, 0, 0, CB2_ReturnToFieldContinueScript);
#else
    DoNamingScreen(NAMING_SCREEN_CODE, gStringVar1, 0, 0, 0, CB2_ReturnToFieldContinueScript);
#endif
}
""",
    "UpcShinyCount": """
// the public shiny counter: the next VAR_0x8003 & 0xFF Pokemon made are shiny; a high byte says which of them (bit 0: the last one)
EWRAM_DATA u16 gUpcShinyCount = 0;

void UpcShinyCount(void)
{
    gUpcShinyCount = gSpecialVar_0x8003;
}

void UpcShinyNow(struct BoxPokemon *mon)
{
    u32 shiny = TRUE;

    if ((gUpcShinyCount & 0xFF) == 0)
        return;
    gUpcShinyCount--;
    if (gUpcShinyCount < 0x100 || (gUpcShinyCount >> 8) & (1 << min(gUpcShinyCount & 0xFF, 7)))
        SetBoxMonData(mon, MON_DATA_IS_SHINY, &shiny);
}
""",
    "UpcSwarmCommon": """
// the public "special 0x56": wild Pokemon are replaced by one species for a while; "special 0x51": the next wild Pokemon is shiny
EWRAM_DATA struct { u16 species; u16 chance; u8 times; u8 level; bool8 on; bool8 counted; } gUpcSwarm = {0};
EWRAM_DATA bool8 gUpcNextWildShiny = FALSE;
EWRAM_DATA u8 gUpcNextWildStatus = 0;

void UpcSwarmReplace(u16 *species, u8 *level)
{
    if (!gUpcSwarm.on || Random() > gUpcSwarm.chance)
        return;
    *species = gUpcSwarm.species;
    if (gUpcSwarm.level != 0)
        *level = gUpcSwarm.level;
    if (gUpcSwarm.counted && --gUpcSwarm.times == 0)
        gUpcSwarm.on = FALSE;
}

void UpcNextWildShinyApply(void)
{
    u32 shiny = TRUE;

    if (gUpcNextWildShiny)
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_IS_SHINY, &shiny);
    gUpcNextWildShiny = FALSE;
    if (gUpcNextWildStatus)
    {
        u32 status = gUpcNextWildStatus;
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_STATUS, &status);
    }
    gUpcNextWildStatus = 0;
}
""",
    "UpcSwarmOn": """
// VAR_0x8004 species, VAR_0x8005 how often of 65535, VAR_0x8006 how many times (0: until switched off), VAR_0x8007 level (0: the place's own)
void UpcSwarmOn(void)
{
    u32 species = gSpecialVar_0x8004 >= VARS_START && gSpecialVar_0x8004 < 0x8000 ? VarGet(gSpecialVar_0x8004) : gSpecialVar_0x8004;

    gUpcSwarm.on = FALSE;
    if (species == SPECIES_NONE || species >= NUM_SPECIES || gSpecialVar_0x8005 == 0)
        return;
    gUpcSwarm.species = UpcSpecies(species);
    gUpcSwarm.chance = gSpecialVar_0x8005;
    gUpcSwarm.times = gSpecialVar_0x8006;
    gUpcSwarm.counted = gSpecialVar_0x8006 != 0;
    gUpcSwarm.level = gSpecialVar_0x8007 > 0 && gSpecialVar_0x8007 <= MAX_LEVEL ? gSpecialVar_0x8007 : 0;
    gUpcSwarm.on = TRUE;
}
""",
    "UpcSwarmOff": "\nvoid UpcSwarmOff(void)\n{\n    gUpcSwarm.on = FALSE;\n}\n",
    "UpcNextWildShinySet": "\nvoid UpcNextWildShinySet(void)\n{\n    gUpcNextWildShiny = TRUE;\n}\n",
    # SetBattleTowerParty: the party becomes the three chosen for the Battle Tower. FireRed has no such place, so nobody is chosen and the party is empty: a hack uses it to
    # hand over borrowed Pokemon next (the League exam in Ash Gray), after SavePlayerParty
    "UpcEmptyParty": "\nvoid UpcEmptyParty(void)\n{\n    ZeroPlayerPartyMons();\n    CalculatePlayerPartyCount();\n}\n",
    "UpcNextWildStatusSet": "\nvoid UpcNextWildStatusSet(void)\n{\n    gUpcNextWildStatus = gSpecialVar_0x8004;\n}\n",
    "UpcNextWildStatusOff": "\nvoid UpcNextWildStatusOff(void)\n{\n    gUpcNextWildStatus = 0;\n}\n",
    "UpcGiveCustomMon": """
// VAR_0x8000 species, 0x8001 level, 0x8002 item, 0x8007 to 0x800B and VAR_RESULT + 0 the IVs; VAR_RESULT not 0 makes it shiny
void UpcGiveCustomMon(void)
{
    struct Pokemon *mon = Alloc(sizeof(struct Pokemon));
    u16 species = UpcSpecies(gSpecialVar_0x8000), item = UpcItem(gSpecialVar_0x8002);
    const u16 ivs[NUM_STATS] = {gSpecialVar_0x8007, gSpecialVar_0x8008, gSpecialVar_0x8009, gSpecialVar_0x800A, gSpecialVar_0x800B, gSpecialVar_Result};
    bool32 shiny = gSpecialVar_Result != 0;
    u32 i;

    if (mon == NULL)
        return;
    CreateRandomMon(mon, species, gSpecialVar_0x8001);
    for (i = 0; i < NUM_STATS; i++)
    {
        u8 iv = min(ivs[i], MAX_PER_STAT_IVS);
        SetMonData(mon, MON_DATA_HP_IV + i, &iv);
    }
    SetMonData(mon, MON_DATA_IS_SHINY, &shiny);
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
    CalculateMonStats(mon);
    GiveScriptedMonToPlayer(mon, PARTY_SIZE);
    Free(mon);
}
""",
    "UpcPicCommon": """
static EWRAM_DATA u8 sUpcTrainerPic = 0; // sprite + 1
""",
    "UpcTrainerPicShow": """
// trainer picture VAR_TEMP_0 - 1 at (VAR_TEMP_1, VAR_TEMP_2)
void UpcTrainerPicShow(void)
{
    static const u16 sPics[][2] = {/*TRAINERPICS*/};
    u32 i, pic = VarGet(VAR_TEMP_0) - 1;

    for (i = 0; i < ARRAY_COUNT(sPics); i++)
    {
        if (sPics[i][0] == pic)
            sUpcTrainerPic = CreateTrainerPicSprite(sPics[i][1], TRUE, VarGet(VAR_TEMP_1), VarGet(VAR_TEMP_2), 6, TAG_NONE) + 1;
    }
}
""",
    "UpcTrainerPicHide": """
void UpcTrainerPicHide(void)
{
    if (sUpcTrainerPic != 0)
        FreeAndDestroyTrainerPicSprite(sUpcTrainerPic - 1);
    sUpcTrainerPic = 0;
}
""",
    "UpcSaveGame": """
void UpcSaveGame(void)
{
    SaveMapView();
    TrySavingData(SAVE_NORMAL);
}
""",
    "UpcGetObjectXY": """
// VAR_TEMP_1, VAR_TEMP_2 = where the object with local id VAR_TEMP_0 stands
void UpcGetObjectXY(void)
{
    u8 id;

    if (!TryGetObjectEventIdByLocalIdAndMap(VarGet(VAR_TEMP_0), gSaveBlock1Ptr->location.mapNum, gSaveBlock1Ptr->location.mapGroup, &id))
    {
        VarSet(VAR_TEMP_1, gObjectEvents[id].currentCoords.x - MAP_OFFSET);
        VarSet(VAR_TEMP_2, gObjectEvents[id].currentCoords.y - MAP_OFFSET);
    }
}
""",
    "UpcGlassCommon": """
static EWRAM_DATA u16 sUpcGlassPal[16] = {0};
static EWRAM_DATA bool8 sUpcGlass = FALSE;

// opening a message loads the box's colours anew, so this runs after each load too
void UpcGlassApply(void)
{
    u32 i, base = BG_PLTT_ID(15);

    if (!sUpcGlass)
        return;
    CpuCopy16(&gPlttBufferUnfaded[base], sUpcGlassPal, sizeof(sUpcGlassPal));
    for (i = 1; i < 16; i++)
    {
        if (i <= 3 || i >= 10)
            gPlttBufferUnfaded[base + i] = gPlttBufferFaded[base + i] = i == 2 ? RGB_WHITE : RGB_BLACK;
    }
}
""",
    "UpcGlassTextOn": """
// white text on a dark see-through box
void UpcGlassTextOn(void)
{
    if (!sUpcGlass)
    {
        sUpcGlass = TRUE;
        UpcGlassApply();
    }
    SetGpuReg(REG_OFFSET_WININ, 0x1F3F);
    SetGpuReg(REG_OFFSET_BLDCNT, 0x3F41);
    SetGpuReg(REG_OFFSET_BLDALPHA, BLDALPHA_BLEND(15, 10));
}
""",
    "UpcGlassTextOff": """
void UpcGlassTextOff(void)
{
    if (sUpcGlass)
    {
        sUpcGlass = FALSE;
        CpuCopy16(sUpcGlassPal, &gPlttBufferUnfaded[BG_PLTT_ID(15)], sizeof(sUpcGlassPal));
        CpuCopy16(sUpcGlassPal, &gPlttBufferFaded[BG_PLTT_ID(15)], sizeof(sUpcGlassPal));
    }
    SetGpuReg(REG_OFFSET_WININ, 0x1F1F);
    SetGpuReg(REG_OFFSET_BLDCNT, 0x1E40);
    SetGpuReg(REG_OFFSET_BLDALPHA, BLDALPHA_BLEND(16, 0));
}
""",
    "UpcStatTextCommon": """
static void UpcStatText(u32 field, const u8 *title)
{
    static const u8 sNames[NUM_STATS][6] = {_("HP "), _("Atk "), _("Def "), _("Spe "), _("SpA "), _("SpD ")};
    static const u8 sBreaks[NUM_STATS][3] = {_(" "), _(" "), _("\\l"), _(" "), _(" "), _("")};
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004 < PARTY_SIZE ? gSpecialVar_0x8004 : 0];
    u8 *end = gStringVar1 + 72;
    u32 i;

    GetMonNickname(mon, gStringVar1);
    end = StringCopy(StringCopy(end, gStringVar1), title);
    for (i = 0; i < NUM_STATS; i++)
    {
        end = StringCopy(end, sNames[i]);
        end = ConvertIntToDecimalStringN(end, GetMonData(mon, field + i), STR_CONV_MODE_LEFT_ALIGN, 3);
        end = StringCopy(end, sBreaks[i]);
    }
}
""",
    "UpcIvText": """
void UpcIvText(void)
{
    UpcStatText(MON_DATA_HP_IV, COMPOUND_STRING("'s IVs:\\n"));
}
""",
    "UpcEvText": """
void UpcEvText(void)
{
    UpcStatText(MON_DATA_HP_EV, COMPOUND_STRING("'s EVs:\\n"));
}
""",
    "UpcSoftReset": """
void UpcSoftReset(void)
{
    DoSoftReset();
}
""",
    "UpcPortraitCommon": """
// Character portraits beside the text box: picture VAR 0x4500, side VAR 0x4501, slot VAR 0x4502
/*PORTRAITS*/
#define TAG_UPC_PORTRAIT (0x7E50 | BLEND_IMMUNE_FLAG)

static EWRAM_DATA u8 sUpcPortraits[2] = {0}; // sprite + 1

static const struct OamData sUpcPortraitOam = {.shape = SPRITE_SHAPE(64x64), .size = SPRITE_SIZE(64x64), .priority = 0};
static const struct SpriteTemplate sUpcPortraitTemplates[2] =
{
    {.tileTag = TAG_UPC_PORTRAIT, .paletteTag = TAG_UPC_PORTRAIT, .oam = &sUpcPortraitOam, .anims = gDummySpriteAnimTable, .affineAnims = gDummySpriteAffineAnimTable, .callback = SpriteCallbackDummy},
    {.tileTag = TAG_UPC_PORTRAIT + 1, .paletteTag = TAG_UPC_PORTRAIT + 1, .oam = &sUpcPortraitOam, .anims = gDummySpriteAnimTable, .affineAnims = gDummySpriteAffineAnimTable, .callback = SpriteCallbackDummy},
};

static void UpcPortraitClear(u32 slot)
{
    struct Sprite *sprite = &gSprites[sUpcPortraits[slot] - 1];

    // a map change clears every sprite, so make sure this one is still ours
    if (sUpcPortraits[slot] != 0 && sprite->inUse && sprite->template == &sUpcPortraitTemplates[slot])
    {
        FreeSpriteTilesByTag(TAG_UPC_PORTRAIT + slot);
        FreeSpritePaletteByTag(TAG_UPC_PORTRAIT + slot);
        DestroySprite(sprite);
    }
    sUpcPortraits[slot] = 0;
}
""",
    "UpcPortraitShow": """
void UpcPortraitShow(void)
{
    u32 id = VarGet(0x4500) & 0xFF, slot = VarGet(0x4502) & 1, i;

    UpcPortraitClear(slot);
    for (i = 0; i < ARRAY_COUNT(sUpcPortraitPics); i++)
    {
        if (sUpcPortraitPics[i].id == id)
        {
            struct CompressedSpriteSheet sheet = {sUpcPortraitPics[i].gfx, 64 * 64 / 2, TAG_UPC_PORTRAIT + slot};
            struct SpritePalette pal = {sUpcPortraitPics[i].pal, TAG_UPC_PORTRAIT + slot};
            u32 sprite;

            LoadCompressedSpriteSheet(&sheet);
            LoadSpritePalette(&pal);
            sprite = CreateSprite(&sUpcPortraitTemplates[slot], 48 + 136 * VarGet(0x4501), 83, 0);
            if (sprite != MAX_SPRITES)
                sUpcPortraits[slot] = sprite + 1;
            return;
        }
    }
}
""",
    "UpcPortraitHide": """
void UpcPortraitHide(void)
{
    UpcPortraitClear(0);
    UpcPortraitClear(1);
}
""",
}
# helpers that need shared code first
NEEDS = {"UpcIvText": "UpcStatTextCommon", "UpcEvText": "UpcStatTextCommon", "UpcVarSubtract": "UpcRefreshRam", "UpcDexFlag": "UpcHackNumbers", "UpcSetMonDataFr": "UpcHackNumbers", "UpcFindSpecies": "UpcHackNumbers",
         "UpcEvolvePartyMon": "UpcHackNumbers", "UpcChangeSpecies": "UpcHackNumbers", "UpcGiveCustomMon": "UpcHackNumbers", "UpcTrainerPicShow": "UpcPicCommon",
         "UpcTrainerPicHide": "UpcPicCommon", "UpcGlassTextOn": "UpcGlassCommon", "UpcGlassTextOff": "UpcGlassCommon", "UpcPortraitShow": "UpcPortraitCommon",
         "UpcPortraitHide": "UpcPortraitCommon", "UpcSwarmOn": "UpcHackNumbers UpcSwarmCommon", "UpcSwarmOff": "UpcSwarmCommon", "UpcNextWildShinySet": "UpcSwarmCommon", "UpcNextWildStatusSet": "UpcSwarmCommon", "UpcNextWildStatusOff": "UpcSwarmCommon", **{n: "UpcCfruMon" for n in ("UpcCfruSetIv", "UpcCfruAddEv", "UpcCfruFriendship", "UpcCfruSetBall")}, **{n: "UpcTimerCommon" for n in ("UpcTimerStart", "UpcTimerHalt", "UpcTimerResume", "UpcTimerValue", "UpcTimerToVar", "UpcTimerFromVar")},
         "UpcTimerStop": "UpcTimerCommon UpcTimerValue", "UpcTimerReached": "UpcTimerCommon UpcTimerValue",
         "UpcCfruSetSpecies": "UpcHackNumbers UpcCfruMon", "UpcCfruSetMove": "UpcHackNumbers", **{n: "UpcHackNumbers" for n in ("UpcCfruMeasure", "UpcCfruCompareSize", "UpcCfruCatchLesson")}, **{n: "UpcCfruFieldMove" for n in ("UpcCfruCanCut", "UpcCfruCanSmash", "UpcCfruCanPush")}}
NOT_SPECIALS = {"UpcTimerCommon", "UpcStatTextCommon", "UpcHackNumbers", "UpcPicCommon", "UpcGlassCommon", "UpcPortraitCommon", "UpcSwarmCommon", "UpcCfruMon", "UpcCfruFieldMove"}
INCLUDES = ("battle.h", "rtc.h", "field_specials.h", "naming_screen.h", "overworld.h", "constants/abilities.h", "constants/moves.h", "event_object_movement.h", "evolution_scene.h", "field_player_avatar.h", "field_screen_effect.h", "fieldmap.h", "gpu_regs.h", "malloc.h", "palette.h", "pokedex.h",
            "save.h", "sprite.h", "decompress.h", "trainer_pokemon_sprites.h", "task.h", "constants/rgb.h", "constants/trainers.h", "constants/maps.h",
            "wild_encounter.h", "metatile_behavior.h", "constants/metatile_behaviors.h", "safari_zone.h", "region_map.h", "constants/region_map_sections.h", "constants/wild_encounter.h")
PORTRAIT_DIR = "graphics/upc_portraits"


def has_shiny_counter(rom) -> bool:
    """SetBoxMonData, where the trainer id is set, calls a routine that looks at VAR_0x8003 (J&J, Ghost Grey)."""
    d = getattr(rom, "data", b"")
    if getattr(rom, "game_code", "") != "BPRE" or rom.revision != 0:
        return False
    p = struct.unpack_from("<I", d, 0x406D4)[0]
    o = (p & 0x1FFFFFF) - 1
    return p & 1 == 1 and p >> 24 in (8, 9) and o + 0x20 < len(d) and struct.unpack_from("<2H", d, o + 2) == (0x2803, 0xD103) and d[o + 0x12:o + 0x14] == b"\x43\x1e"


def hook_shiny(tree: Path) -> bool:
    h, p = Path(tree) / "src/upc_script_helpers.c", Path(tree) / "src/pokemon.c"
    if not h.exists() or "gUpcShinyCount" not in h.read_text():
        return False
    t = p.read_text()
    a = "    SetBoxMonData(boxMon, MON_DATA_IS_SHINY, &isShiny);\n"
    m = re.search(r"^void CreateBoxMon\(", t, re.M)
    if "UpcShinyNow" in t or not m or a not in t[m.start():]:
        return "UpcShinyNow" in t
    p.write_text(t[:m.start()] + "void UpcShinyNow(struct BoxPokemon *mon);\n" + t[m.start():].replace(a, a + "    UpcShinyNow(boxMon);\n", 1))
    return True


def hook_glass(tree: Path) -> bool:
    """The see-through message box stays dark when a message loads its colours."""
    h, w = Path(tree) / "src/upc_script_helpers.c", Path(tree) / "src/field_message_box.c"
    if not h.exists() or not w.exists() or "void UpcGlassApply(" not in h.read_text():
        return False
    t = w.read_text()
    if "UpcGlassApply" in t:
        return True
    u = t.replace("            LoadMessageBoxAndBorderGfx();\n        task->tState++;", "            LoadMessageBoxAndBorderGfx();\n        UpcGlassApply();\n        task->tState++;", 1)
    m = re.search(r"^(?:static )?\w[^;\n]*\([^;\n]*\)\n\{", u, re.M)
    if u == t or not m:
        return False
    w.write_text(u[:m.start()] + "void UpcGlassApply(void);\n\n" + u[m.start():])
    return True


def hook_wild(tree: Path) -> bool:
    """Wild Pokemon ask the swarm and shiny switches, when the hack's scripts use them."""
    h, w, u = (Path(tree) / f"src/{n}.c" for n in ("upc_script_helpers", "wild_encounter", "script_pokemon_util"))
    if h.exists() and w.exists() and "void UpcDailySwarm(" in h.read_text() and "UpcDailySwarm" not in w.read_text():
        t = w.read_text()
        a = "    CreateWildMon(wildMonInfo->wildPokemon[wildMonIndex].species, level);\n    return TRUE;\n"
        i = t.find("bool8 TryGenerateWildMon(const struct WildPokemonInfo *wildMonInfo, enum WildPokemonArea area, u8 flags)\n{")
        if i >= 0 and a in t[i:]:
            w.write_text(t[:i] + "void UpcDailySwarm(u16 *species);\n" + t[i:].replace(
                a, "    u16 upcSpecies = wildMonInfo->wildPokemon[wildMonIndex].species;\n    if (area == WILD_AREA_LAND)\n        UpcDailySwarm(&upcSpecies);\n    CreateWildMon(upcSpecies, level);\n    return TRUE;\n", 1))
    if not h.exists() or "gUpcSwarm" not in h.read_text() or not w.exists():
        return False
    t = w.read_text()
    if "UpcSwarmReplace" in t:
        return True
    a = "    CreateWildMon(wildMonInfo->wildPokemon[wildMonIndex].species, level);\n    return TRUE;\n"
    i = t.find("bool8 TryGenerateWildMon(const struct WildPokemonInfo *wildMonInfo, enum WildPokemonArea area, u8 flags)\n{")
    if i < 0 or a not in t[i:]:
        return False
    t = t[:i] + "void UpcSwarmReplace(u16 *species, u8 *level);\nvoid UpcNextWildShinyApply(void);\n" + t[i:].replace(
        a, "    u16 upcSpecies = wildMonInfo->wildPokemon[wildMonIndex].species;\n    UpcSwarmReplace(&upcSpecies, &level);\n    CreateWildMon(upcSpecies, level);\n    UpcNextWildShinyApply();\n    return TRUE;\n", 1)
    w.write_text(t)
    s = u.read_text()
    m = re.search(r"^void CreateScriptedWildMon\(.*?^\}", s, re.S | re.M)
    if m:
        u.write_text(s[:m.start()] + "void UpcNextWildShinyApply(void);\n" + m[0][:-1] + "    UpcNextWildShinyApply();\n}" + s[m.end():])
    return True


def order(used: list[str]) -> list[str]:
    """The shared code each helper needs goes in front of it."""
    out: list[str] = []
    for n in used:
        for x in (*(NEEDS[n].split() if n in NEEDS else ()), n):
            if x not in out:
                out.append(x)
    return out


def _fr_maps(rom, tree: Path) -> str:
    from .export_maps import T
    groups = tree / "data/maps/map_groups.json"
    listed = set(re.findall(r'"(\w+)"', groups.read_text())) if groups.exists() else None       # a map outside the groups has no constant
    names = {m[1] for f in (tree / "data/maps").glob("*/map.json") if listed is None or f.parent.name in listed for m in [re.search(r'"id":\s*"(MAP_\w+)"', f.read_text(errors="ignore")[:400])] if m}
    out = []
    for key, e in T["maps"].items():
        if e.get("exp"):
            g, n = map(int, key.split("."))
            c = e.get("exp_const") or e["const"]
            if c in names or not names:
                out.append(f"    {{{c}, {g | n << 8:#06x}}},\n")
    return "".join(out)


def _portraits(rom, tree: Path) -> str:
    """Write each portrait the scripts use as a PNG and return its C table."""
    from . import export_item_scripts, firered, native, scripts
    from .export_tilesets import lz77_decompress
    from .resolve import _indexed_png
    d = rom.data
    maps = firered.read_maps(rom)
    maps["maps"].append(export_item_scripts.pseudo_map(export_item_scripts.read_item_scripts(rom)))
    ids, table = set(), None
    for cmds in scripts.decode_all(rom, maps)["scripts"].values():
        for c in cmds:
            if c["name"] == "setvar" and c["args"]["destination"] == 0x4500:
                ids.add(c["args"]["value"] & 0xFF)
            elif c["name"] == "callnative" and table is None and native.callnative_kind(rom, c["args"].get("func", 0)) == "portrait_show":
                o = (c["args"]["func"] & 0x1FFFFFF) - 1
                table = next(v for i in range(o, o + 0x30, 2) if d[i + 1] == 0x49
                             for v in [struct.unpack_from("<I", d, ((i + 4) & ~3) + 4 * d[i])[0]] if v >> 24 in (8, 9)) - 0x08000000
    decl, rows = [], []
    (tree / PORTRAIT_DIR).mkdir(parents=True, exist_ok=True)
    seen: dict[tuple, int] = {}
    for i in sorted(ids) if table is not None else []:
        g, p = struct.unpack_from("<2I", d, table + 12 * i)
        if (g, p) not in seen:
            try:
                tiles = lz77_decompress(d, g - 0x08000000)
                pal = struct.unpack_from("<16H", d, p - 0x08000000)
            except (ValueError, struct.error, IndexError):
                continue
            if len(tiles) != 2048:
                continue
            seen[g, p] = i
            (tree / PORTRAIT_DIR / f"{i:03d}.png").write_bytes(_indexed_png(tiles, 4, 8, [((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31) for v in pal]))
            f = f"{PORTRAIT_DIR}/{i:03d}.png"
            decl.append(f'static const u32 sUpcPortraitGfx{i}[] = INCGFX_U32("{f}", ".4bpp.smol");\nstatic const u16 sUpcPortraitPal{i}[] = INCGFX_U16("{f}", ".gbapal");\n')
        rows.append(f"    {{sUpcPortraitGfx{seen[g, p]}, sUpcPortraitPal{seen[g, p]}, {i}}},\n")
    return "".join(decl) + "static const struct { const u32 *gfx; const u16 *pal; u16 id; } sUpcPortraitPics[] =\n{\n" + ("".join(rows) or "    {NULL, NULL, 0xFFFF},\n") + "};\n"


def _trainer_pics(rom) -> str:
    from . import firered_gfx
    from .export import TABLES
    from .export_graphics import FRLG_TRAINER_PICS, new_pic_constant
    out = []
    for pid, g in firered_gfx.read_trainer_graphics(rom).items():
        title = TABLES["trainer_pic"].get(str(pid))
        if title and pid < FRLG_TRAINER_PICS:
            out.append(f"{{{pid}, TRAINER_PIC_{re.sub(r'[^A-Z0-9]+', '_', title.upper()).strip('_')}}}")
        elif pid > 0 and "pic" in g and "pal" in g:
            out.append(f"{{{pid}, {new_pic_constant(pid)}}}")
    return ", ".join(out)


def read_swarms(data: bytes) -> list[tuple[int, int]]:
    """CFRU's gSwarmTable, [(map section, species)], through the routine of special 0x58 that names today's swarm."""
    from .raids import _literals, _special
    o = _special(data, 0x58)
    for v in _literals(data, o, 0x60) if o > 0 else ():
        a, out = v - 0x08000000, []
        while 0x700000 < a < len(data) - 4:
            sec, pad, sp = struct.unpack_from("<BBH", data, a)
            if not 0x57 <= sec <= 0xC6 or pad or not 0 < sp < 0x700:
                break
            out.append((sec, sp))
            a += 4
        if len(out) >= 5:
            return out
    return []


def _swarms(rom, tree: Path) -> str:
    from .export import expansion_constants
    from .export_maps import T, _mapsec_ids
    from .export_text import _maps
    sp = _maps(rom, tree)[0]
    secs = _mapsec_ids(tree) or expansion_constants(tree, "region_map_sections.h", "MAPSEC_")
    rows = [f"{{{c}, {sp(s)}}}" for sec, s in read_swarms(rom.data) if (c := T["mapsec"].get(str(sec))) in secs and sp(s)]
    return ", ".join(rows) or "{MAPSEC_NONE, SPECIES_NONE}"


def hook_cfru(tree: Path) -> None:
    """The parts of the engine the CFRU helpers reach into: Pokemon sizes for any species, the catching lesson with any Pokemon."""
    h = Path(tree) / "src/upc_script_helpers.c"
    code = h.read_text() if h.exists() else ""
    p = Path(tree) / "src/pokemon_size_record.c"
    if "UpcMonSize" in code and p.exists() and "UpcMonSizeName" not in p.read_text():
        p.write_text(p.read_text().rstrip("\n") + """

void UpcMonSizeName(u32 species, u16 *record)
{
    if (record != NULL)
        GetMonSizeRecordInfo(species, record);
}

u32 UpcMonSizeCompare(u32 species, u16 *record)
{
    return record != NULL ? CompareMonSize(species, record) : 0;
}
""")
    p = Path(tree) / "src/battle_setup.c"
    if "UpcCatchLesson" in code and "UpcCatchLesson" not in p.read_text():
        p.write_text(p.read_text().rstrip("\n") + """

void UpcCatchLesson(u32 species, u32 level)
{
    CreateMaleMon(&gParties[B_TRAINER_OPPONENT_A][0], species, level);
    LockPlayerFieldControls();
    gMain.savedCallback = CB2_ReturnToFieldContinueScriptPlayMapMusic;
    gBattleTypeFlags = BATTLE_TYPE_CATCH_TUTORIAL;
    CreateBattleStartTask(B_TRANSITION_SLICE, 0);
}
""")


def fill(body: str, rom, tree: Path) -> str:
    """Put the ROM's own tables where the helpers in `body` need them."""
    if "/*SWARMS*/" in body:
        body = body.replace("/*SWARMS*/", _swarms(rom, tree))
    if "/*FRMAPS*/" in body:
        body = body.replace("/*FRMAPS*/", _fr_maps(rom, tree))
    if "/*HACKSPECIES*/" in body:
        from .export_text import _maps
        from . import firered
        sp, mv, it = _maps(rom, tree)
        body = body.replace("/*HACKSPECIES*/", ", ".join(sp(i) or "0" for i in range(firered.species_count(rom)))).replace("/*HACKITEMS*/", ", ".join(it(i) or "0" for i in range(firered.item_count(rom))))
        body = body.replace("/*HACKMOVES*/", ", ".join(mv(i) or "0" for i in range(firered.move_count(rom))))
    if "/*PORTRAITS*/" in body:
        body = body.replace("/*PORTRAITS*/", _portraits(rom, tree))
    if "/*TRAINERPICS*/" in body:
        body = body.replace("/*TRAINERPICS*/", _trainer_pics(rom))
    return body


def facility_vars(rom) -> int:
    """The first of CFRU's battle facility variables (how many Pokemon, level, battle type, tier, then names and ids). The hack sets
    them in its build: Unbound has them at 0x50C1, CFRU as published and Radical Red at 0x5015. Read from the routine of special 0x52,
    whose lowest variable is the tier."""
    from .native import SPECIAL_TABLE_LITERAL, _code_offset, _u32
    d = getattr(rom, "data", b"")
    t = _u32(d, SPECIAL_TABLE_LITERAL)
    o = _code_offset(_u32(d, (t & 0x1FFFFFF) + 4 * 0x52)) if t >> 24 in (8, 9) else None
    if o is None:
        return 0x50C1
    got = [v for k in range(o & ~3, o + 0x200, 4) if 0x5000 <= (v := _u32(d, k)) < 0x5200]
    return min(got) - 3 if got else 0x50C1
