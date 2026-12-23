"""FireRed's Vs. Seeker and trainer rematches.

The expansion has the Vs. Seeker, but it ships switched off (I_VS_SEEKER_CHARGING 0) and its rematch table is Emerald's, so in a
FireRed port the item says it cannot be used and no beaten trainer ever battles again. This carries the ROM's own table (sRematches:
six trainer ids a row, 0 ends a row, 0xFFFF skips a stage) and FireRed's rules for which rematch comes next."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .rom import Rom

LITERALS = (0x10C7EC, 0x10CC58, 0x10CD70, 0x10CEA4)   # FireRed 1.0: code words that name the table
ROWS, MAX_TRAINER = 221, 0x7FF
VS_SEEKER = 362
FIELD_FUNC = 0x080A1D9D

BLOCK = """
// UPC: FireRed's rematches
static const u16 sUpcRematches[][6] =
{
%s};

static s32 UpcRematchRow(u32 trainerId, bool32 anyStage)
{
    u32 i, j;

    for (i = 0; i < ARRAY_COUNT(sUpcRematches); i++)
    {
        for (j = 0; j < (anyStage ? 6 : 1); j++)
        {
            if (sUpcRematches[i][j] == trainerId && trainerId != 0)
                return i;
        }
    }
    return -1;
}

// The next stage of a trainer that has not been beaten (or the last one), 0 if it never battles again
u32 UpcNextRematch(u32 trainerId)
{
    s32 row = UpcRematchRow(trainerId, FALSE);
    u32 j;

    if (row < 0)
        return 0;
    for (j = 1; j < 6; j++)
    {
        if (sUpcRematches[row][j] == TRAINER_NONE)
            return j - 1;
        if (sUpcRematches[row][j] != 0xFFFF && !HasTrainerBeenFought(sUpcRematches[row][j]))
            return j;
    }
    return j - 1;
}

// The trainer for that stage, held back until the story is far enough
static u16 UpcRematchTrainer(u32 trainerId)
{
    static const u16 sNeeds[6] = {0, FLAG_GOT_VS_SEEKER, FLAG_WORLD_MAP_CELADON_CITY, FLAG_WORLD_MAP_FUCHSIA_CITY, FLAG_SYS_GAME_CLEAR, /*RS*/};
    s32 row = UpcRematchRow(trainerId, FALSE);
    u32 stage = UpcNextRematch(trainerId);

    if (row < 0 || stage == 0)
        return 0;
    if (!FlagGet(sNeeds[stage]))
    {
        while (--stage != 0 && sUpcRematches[row][stage] == 0xFFFF)
            ;
    }
    while (stage != 0 && sUpcRematches[row][stage] == 0xFFFF)
        stage--;
    return sUpcRematches[row][stage];
}

bool32 UpcTrainerHasRematches(u32 trainerId)
{
    return UpcRematchRow(trainerId, FALSE) >= 0;
}

"""
DECLINES = """
// 3 in 10 say no; two trainers who fight as a pair answer the same
static bool32 UpcDeclinesRematch(s32 idx)
{
    s32 i, j;
    u32 roll = Random() % 100;

    for (i = 0; i < idx; i++)
    {
        if (sVsSeeker->trainerInfo[i].trainerIdx == sVsSeeker->trainerInfo[idx].trainerIdx && IsTrainerVisibleOnScreen(&sVsSeeker->trainerInfo[i]))
        {
            for (j = 0; j < sVsSeeker->numRematchableTrainers; j++)
            {
                if (sVsSeeker->trainerIdxArray[j] == i)
                    return FALSE;
            }
            return TRUE;
        }
    }
    return roll < 30;
}

"""


def read_rematches(rom: Rom) -> list[list[int]]:
    d = rom.data
    if rom.game_code != "BPRE" or rom.revision != 0:
        return []
    at = {struct.unpack_from("<I", d, p)[0] for p in LITERALS}
    if len(at) != 1:
        return []
    t = at.pop() - 0x08000000
    out = []
    for i in range(ROWS):
        if not 0 <= t + 16 * i < len(d) - 16:
            break
        ids = list(struct.unpack_from("<6H", d, t + 16 * i))
        if not 0 < ids[0] <= MAX_TRAINER or any(x > MAX_TRAINER and x != 0xFFFF for x in ids):
            break
        out.append(ids)
    return out


def usable(rom: Rom) -> bool:
    """The item still is a Vs. Seeker: FireRed's routine, or the hack's own under the same name."""
    from . import firered
    it = next((x for x in firered.read_items(rom) if x["id"] == VS_SEEKER), None)
    return bool(it) and (it["field_use_ptr"] == FIELD_FUNC or "seeker" in it["name"].lower())


def _sub(text: str, name: str, body: str) -> str:
    """Replace the body of a function defined at the start of a line."""
    m = re.search(rf"^[\w \*]+\b{name}\([^;{{]*\)\n\{{\n", text, re.M)
    if not m:
        raise ValueError(name)
    end = text.index("\n}\n", m.end() - 1)
    return text[:m.end()] + body.rstrip("\n") + text[end:]


def export_rematches(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    from .export import TABLES
    from .export_rules import flag_const
    tree, rep = Path(tree), {"difference_counts": {}}
    vs, bs, ih = tree / "src/vs_seeker.c", tree / "src/battle_setup.c", tree / "include/config/item.h"
    if not (vs.exists() and bs.exists() and ih.exists()):
        return rep
    rows = read_rematches(rom)
    if not rows or not usable(rom):
        rep["skipped"] = "no rematch table" if not rows else "the hack uses the Vs. Seeker's item for something else"
        return rep
    consts = tree / "include/constants/opponents_frlg.h"
    known = set(re.findall(r"#define (TRAINER_\w+)", consts.read_text())) if consts.exists() else set()
    lines, lost = [], []
    for ids in rows:
        names = [("0xFFFF" if x == 0xFFFF else "0" if x == 0 else TABLES["trainers"].get(str(x))) for x in ids]
        if names[0] not in known:
            lost.append(ids[0])
            continue
        # a stage the port has no trainer for is skipped, like the ones FireRed skips
        names = [n if n in ("0", "0xFFFF") or n in known else "0xFFFF" for n in names]
        lines.append("    {" + ", ".join(names) + "},\n")
    v, b, h = vs.read_text(), bs.read_text(), ih.read_text()
    if "sUpcRematches" in v:
        rep["skipped"] = "already applied"
        return rep
    try:
        h, n = re.subn(r"^(#define I_VS_SEEKER_CHARGING\s+)0\b", r"\1FLAG_SYS_VS_SEEKER_CHARGING", h, count=1, flags=re.M)
        if not n:
            raise ValueError("I_VS_SEEKER_CHARGING")
        a = "static const u8 sMovementScript_Wait48[] = {"
        v = v.replace(a, (BLOCK % "".join(lines)).lstrip("\n").replace("/*RS*/", flag_const(tree, 0x844)) + a, 1)
        v = _sub(v, "GetRematchTrainerIdVSSeeker", "    return UpcRematchTrainer(trainerId); // UPC\n")
        v = _sub(v, "VsSeekerConvertLocalIdToTableId", "    return localId < MAX_REMATCH_ENTRIES ? localId : 0; // UPC: kept by local id, as FireRed does\n")
        v = v.replace("TrainerIdToRematchTableId(gRematchTable, TRAINER_BATTLE_PARAM.opponentA)", "UpcRematchRow(TRAINER_BATTLE_PARAM.opponentA, TRUE)", 1)
        v = v.replace("TrainerIdToRematchTableId(gRematchTable, GetTrainerFlagFromScript(objectEventTemplates[i].script))",
                      "UpcRematchRow(GetTrainerFlagFromScript(objectEventTemplates[i].script), TRUE)", 1)
        for old, new in (("localId)] = rematchTrainerIdx;", "localId)] = UpcNextRematch(trainerIdx);"),
                         ("localId)] = GetRematchTrainerIdVSSeeker(sVsSeeker->trainerInfo[j].trainerIdx);", "localId)] = UpcNextRematch(sVsSeeker->trainerInfo[j].trainerIdx);"),
                         ("        if (rematchTrainerIdx == 0)\n", "        if (rematchTrainerIdx == 0 || UpcDeclinesRematch(vsSeekerIdx))\n"),
                         ("static u8 GetVsSeekerResponseInArea(void)\n{", DECLINES.lstrip("\n") + "static u8 GetVsSeekerResponseInArea(void)\n{")):
            if old not in v:
                raise ValueError(old.strip())
            v = v.replace(old, new, 1)
        b = _sub(b, "ShouldTryRematchBattleForTrainerId", "    return UpcTrainerHasRematches(trainerId) && (UpcWantsRematch() || HasTrainerBeenFought(trainerId)); // UPC\n")
        b = _sub(b, "IsTrainerReadyForRematch", "    return UpcWantsRematch(); // UPC\n")
        b = _sub(b, "ClearCurrentTrainerWantRematchVsSeeker", "    if ((gBattleTypeFlags & BATTLE_TYPE_TRAINER) && UpcWantsRematch()) // UPC\n        gSaveBlock1Ptr->trainerRematches[gSpecialVar_LastTalked] = 0;\n")
        b = _sub(b, "GetRematchTrainerId", "    return GetRematchTrainerIdVSSeeker(trainerId); // UPC\n")
        at = re.search(r"^static u16 GetRematchTrainerId\(u16 trainerId\);\n", b, re.M)
        if not at:
            raise ValueError("GetRematchTrainerId")
        b = b[:at.end()] + ("bool32 UpcTrainerHasRematches(u32 trainerId);\nstatic bool32 UpcWantsRematch(void)\n{\n    return gSpecialVar_LastTalked < MAX_REMATCH_ENTRIES"
                            " && gSaveBlock1Ptr->trainerRematches[gSpecialVar_LastTalked] != 0;\n}\n") + b[at.end():]
    except ValueError as e:
        rep["failed"] = f"the expansion's rematch code is not the one expected ({e})"
        return rep
    if not dry_run:
        for p, t in ((vs, v), (bs, b), (ih, h)):
            p.write_text(t)
    rep["rematches"] = len(lines)
    if lost:
        rep["trainers_not_in_tree"] = lost
    rep["difference_counts"]["rematches"] = len(lines)
    return rep
