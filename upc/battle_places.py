"""Battle backgrounds that go by where the fight is: snow, autumn, desert, bog, a volcano, and for some hacks the evening and the night (Unbound).

FireRed picks one of twenty from the kind of ground and the map. CFRU hacks have more of them and a routine of their own. That routine is run on the ROM for every map
and every kind of ground; the port gets the answers as a table, and the pictures the engine has no place for (battle_look has carried the first twenty)."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from .battle_look import FOLDER, ORDER, _table, lz77_length
from .export_tilesets import lz77_decompress

GET_ID, OVERRIDE, TABLE_WORD = 0x7FC5C, 0xFC2C, 0xF320                                     # FireRed 1.0: BattleSetup_GetTerrainId, GetBattleTerrainOverride
VAR_GET, VAR_SET = 0x0806E568, 0x0806E584
COORDS, BEHAVIOUR = 0x5C538, 0x58F78                                                       # PlayerGetDestCoords, MapGridGetMetatileBehaviorAt
FLAGS, TERRAIN, HEADER, AVATAR, SAVE1, SAVE1_AT, GROUND = 0x02022B4C, 0x02022B50, 0x02036DFC, 0x02037078, 0x03005008, 0x02025500, 0x0203FFF0
LATER = 0x088288A0                                                                         # Unbound: the tables for the evening and the night
# kinds of ground: (FireRed's behaviour, on the water, how the port asks for it), in the order the port asks
KINDS = ((0x02, 0, "MetatileBehavior_IsTallGrass(ground)"), (0x03, 0, "MetatileBehavior_IsLongGrass(ground)"), (0x21, 0, "MetatileBehavior_IsSandOrDeepSand(ground)"),
         (0x0C, 0, "MetatileBehavior_IsMountain(ground)"), (0x23, 0, "MetatileBehavior_IsIce(ground) || MetatileBehavior_IsThinIce(ground) || MetatileBehavior_IsCrackedIce(ground)"),
         (0x0B, 0, "MetatileBehavior_IsIndoorEncounter(ground)"), (0x15, 8, "MetatileBehavior_IsDeepOrOceanWater(ground)"),
         (0x10, 8, "MetatileBehavior_IsSurfableWaterOrUnderwater(ground)"), (0x00, 8, "TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING)"), (0x00, 0, "TRUE"))


def ask(d: bytes, headers: dict[tuple[int, int], int]) -> dict[tuple[int, int], list[int]]:
    """(group, map) -> the background on each kind of ground, for a fight with a wild Pokemon. headers: where each map's header is."""
    from .thumb import Thumb
    rom = bytearray(d)
    rom[COORDS:COORDS + 8] = bytes.fromhex("0022" "0280" "0a80" "7047")                     # the player stands at 0, 0
    rom[BEHAVIOUR:BEHAVIOUR + 12] = bytes.fromhex("0148" "0068" "7047" "0000") + struct.pack("<I", GROUND)
    rom, out, known = bytes(rom), {}, {}
    for where, at in headers.items():
        row = []
        for ground, water, _ in KINDS:
            cpu = Thumb(rom, {SAVE1: SAVE1_AT, GROUND: ground})
            for i in range(28):
                cpu.write(HEADER + i, 1, d[at + i])
            cpu.write(SAVE1_AT + 4, 1, where[0])
            cpu.write(SAVE1_AT + 5, 1, where[1])
            cpu.write(AVATAR, 1, water or 1)
            cpu.write(TERRAIN, 1, cpu.call(0x08000000 + GET_ID, limit=30000) & 0xFF)
            row.append(cpu.call(0x08000000 + OVERRIDE, limit=30000) & 0xFF)
        out[where] = known.setdefault(tuple(row), row)
    return out


def forced(d: bytes, header: int) -> tuple[int, list[int]] | None:
    """(variable, values) when scripts of the hack can name the background themselves (CFRU's VAR_BATTLE_BG)."""
    from .thumb import Thumb
    here = struct.unpack_from("<I", d, OVERRIDE + 4)[0] if d[OVERRIDE:OVERRIDE + 4] == bytes.fromhex("0048" "0047") else 0
    at = here - 0x08000001
    if not 0 < at < len(d) - 0x400:
        return None
    for var in sorted({w for w in struct.unpack_from("<256I", d, at & ~3) if 0x4000 < w < 0x8000}):
        cpu = Thumb(d, {SAVE1: SAVE1_AT})
        for i in range(28):
            cpu.write(HEADER + i, 1, d[header + i])
        cpu.call(VAR_SET, var, 17, limit=30000)
        if cpu.call(VAR_GET, var, limit=30000) == 17 == cpu.call(0x08000000 + OVERRIDE, limit=30000) & 0xFF:
            said = {struct.unpack_from("<H", d, m.start() + 3)[0] for m in re.finditer(re.escape(b"\x16" + struct.pack("<H", var)) + b"(?=..)", d, re.S)}
            return var, sorted(v for v in said if 0 < v < 256)
    return None


def _headers(d: bytes) -> dict[tuple[int, int], int]:
    from . import firered
    from .rom import Rom
    return {(m["group"], m["num"]): m["header_offset"] for m in firered.read_maps(Rom(d))["maps"]}


def _constant(tree: Path, group: int, num: int) -> str | None:
    from .export_maps import T
    m = T["maps"].get(f"{group}.{num}")
    if m and m.get("exp_const"):
        return m["exp_const"]
    f = tree / f"data/maps/UpcMap{group}_{num}_Frlg/map.json"
    return json.loads(f.read_text())["id"] if f.exists() else None


def apply(tree: Path, d: bytes, map_text: str, dry_run: bool = False) -> list[str]:
    from .thumb import Gave
    f = tree / "src/battle_bg.c"
    if d[0xAC:0xB0] != b"BPRE" or d[0xBC] or d[GET_ID:GET_ID + 4] == bytes.fromhex("10b5" "82b0") or not f.exists():
        return []
    t = f.read_text()
    first = _table(d, map_text)
    if "sUpcPlaces" in t or first is None:
        return []
    try:
        heads = _headers(d)
        rows = ask(d, heads)
        force = forced(d, heads[3, 0])
    except (Gave, struct.error, IndexError, KeyError) as e:
        return [f"battle backgrounds by place: the hack's routine could not be followed ({e}), the engine's rule stays"]
    def there(i: int) -> bool:
        try:
            return all(lz77_length(d, x - 0x08000000) for x in struct.unpack_from("<5I", d, first + 20 * i))
        except (ValueError, IndexError, struct.error):
            return False
    ids = sorted({i for r in rows.values() for i in r})
    empty = {i for i in ids if not there(i)}                                               # Unbound has nothing for water in a cave: the cave then
    rows = {w: [r[-1] if i in empty else i for i in r] for w, r in rows.items()}
    ids = [i for i in ids if i not in empty]
    named = [v for v in force[1] if there(v)] if force else []
    if ids[-1] < len(ORDER) and not named:
        return []                                                                          # nothing beyond the twenty
    ids = sorted({*ids, *named})
    tables = [first]
    later = [w - 0x08000000 for w in struct.unpack_from("<2I", d, LATER - 0x08000000)]
    if all(0 < w < len(d) - 20 * 256 and w % 4 == 0 and 0 < struct.unpack_from("<I", d, w)[0] - 0x08000000 < len(d) for w in later):
        tables += later
    h = tree / "src/data/upc_battle_backgrounds.h"
    known = h.read_text() if h.exists() else ""                                            # the first twenty are declared there
    names: dict[int, str] = {}
    decl = []

    def picture(p: int, colours: bool) -> str:
        if p not in names:
            names[p] = f"sUpcBattle_{p:x}"
            out = tree / FOLDER / f"{p:x}.bin"
            raw = lz77_decompress(d, p)[:96].ljust(96, b"\0") if colours else d[p:p + lz77_length(d, p)]
            if f" {names[p]}[]" not in known:
                kind = "U16" if colours else "U32"
                decl.append(f'static const {kind.lower()} {names[p]}[] = INCBIN_{kind}("{FOLDER}/{p:x}.bin");\n')
                if not dry_run:
                    out.parent.mkdir(parents=True, exist_ok=True)
                    out.write_bytes(raw)
        return names[p]
    places = []
    try:
        for table in tables:
            for i in ids:
                p = [x - 0x08000000 for x in struct.unpack_from("<5I", d, table + 20 * i)]
                places.append("    {" + ", ".join(picture(x, k == 4) for k, x in enumerate(p)) + "},\n")
    except (ValueError, IndexError, struct.error) as e:
        return [f"battle backgrounds by place: a picture could not be read ({e}), the engine's rule stays"]
    # one row for each different answer, the maps that have it behind it
    by: dict[tuple, list[str]] = {}
    for (g, n), r in rows.items():
        if c := _constant(tree, g, n):
            by.setdefault(tuple(ids.index(i) for i in r), []).append(c)
    usual = max(by, key=lambda k: len(by[k]))
    order = [usual] + [k for k in by if k != usual]
    cases = "".join("".join(f"    case {c}:\n" for c in sorted(set(by[k]))) + f"        return {n};\n" for n, k in enumerate(order) if n)
    times = "\n    if (IsMapTypeOutdoors(gMapHeader.mapType))\n    {\n        enum TimeOfDay now = GetTimeOfDay();\n\n" + (
        f"        if (now == TIME_NIGHT)\n            place += 2 * {len(ids)};\n        else if (now == TIME_EVENING)\n            place += {len(ids)};\n    }}\n") if len(tables) == 3 else ""
    asked = (f"    switch (VarGet(0x{force[0]:X})) // a script has named the place\n    {{\n" + "".join(f"    case {v}:\n        place = {ids.index(v)};\n        break;\n" for v in named) + "    }\n") if named else ""
    code = f"""// upc: the hack's own backgrounds, by map, kind of ground{" and time of day" if len(tables) == 3 else ""}
static const struct {{ const u32 *tiles; const u32 *map; const u32 *entryTiles; const u32 *entryMap; const u16 *pal; }} sUpcPlaces[] =
{{
{"".join(places)}}};

static const u8 sUpcPlaceRows[][{len(KINDS)}] =
{{
{"".join("    {" + ", ".join(map(str, k)) + "}," + chr(10) for k in order)}}};

static u32 UpcPlaceRow(void)
{{
    switch ((gSaveBlock1Ptr->location.mapGroup << 8) | gSaveBlock1Ptr->location.mapNum)
    {{
{cases}    }}
    return 0;
}}

// the place's number, or -1 where the engine has a background for the fight itself
static s32 UpcPlace(void)
{{
    s16 x, y;
    u32 ground, kind, place;

    if (gBattleTypeFlags & (BATTLE_TYPE_LINK | BATTLE_TYPE_RECORDED | BATTLE_TYPE_FRONTIER | BATTLE_TYPE_EREADER_TRAINER | BATTLE_TYPE_CATCH_TUTORIAL))
        return -1;
    PlayerGetDestCoords(&x, &y);
    ground = MapGridGetMetatileBehaviorAt(x, y);
    {"".join(f"{'else ' if n else ''}if ({k[2]}){chr(10)}        kind = {n};{chr(10)}    " for n, k in enumerate(KINDS[:-1]))}else
        kind = {len(KINDS) - 1};
    place = sUpcPlaceRows[UpcPlaceRow()][kind];
{asked}{times}    return place;
}}

"""
    m1 = re.search(r"(?:static )?void LoadBattleEnvironmentGfx\((\w+) environment\)\n\{\n", t)
    m2 = re.search(r"(?:static )?void LoadBattleEnvironmentEntryGfx\((\w+) environment\)\n\{\n", t)
    if not m1 or not m2:
        return ["battle backgrounds by place: the engine's code is not in the expected shape, its rule stays"]
    t = t.replace(m2[0], m2[0] + "    s32 place = UpcPlace();\n\n    if (place >= 0)\n    {\n        DecompressDataWithHeaderVram(sUpcPlaces[place].entryTiles, (void *)BG_CHAR_ADDR(1));\n"
                  "        DecompressDataWithHeaderVram(sUpcPlaces[place].entryMap, (void *)BG_SCREEN_ADDR(28));\n        return;\n    }\n", 1)
    t = t.replace(m1[0], m1[0] + "    s32 place = UpcPlace();\n\n    if (place >= 0)\n    {\n        DecompressDataWithHeaderVram(sUpcPlaces[place].tiles, (void *)(BG_CHAR_ADDR(2)));\n"
                  "        DecompressDataWithHeaderVram(sUpcPlaces[place].map, (void *)(BG_SCREEN_ADDR(26)));\n        LoadPalette(sUpcPlaces[place].pal, BG_PLTT_ID(2), 3 * PLTT_SIZE_4BPP);\n        return;\n    }\n", 1)
    for part, own in (("background.tileset", "tiles"), ("background.tilemap", "map"), ("palette", "pal")):
        whole = f"gBattleEnvironmentInfo[GetBattleEnvironmentOverride()].{part}"
        t = t.replace(whole, f"(UpcPlace() >= 0 ? sUpcPlaces[UpcPlace()].{own} : {whole})")
    at = min(t.index(m1[0].split("\n")[0]), t.index(m2[0].split("\n")[0]))
    t = t[:at] + code + t[at:]
    for inc in ("rtc.h", "overworld.h", "metatile_behavior.h", "fieldmap.h", "field_player_avatar.h", "constants/map_types.h", "constants/maps.h", "event_data.h"):
        if f'"{inc}"' not in t:
            t = t.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
    if not dry_run:
        f.write_text(t.replace(code, "".join(decl) + "\n" + code, 1))
    return [f"battle backgrounds by place: {len(ids)} kinds of place, {len(order)} ways to pick, {sum(len(v) for v in by.values())} maps" + (f", {len(named)} a script can name (variable 0x{force[0]:X})" if named else "") + (", with an evening and a night" if len(tables) == 3 else "")]
