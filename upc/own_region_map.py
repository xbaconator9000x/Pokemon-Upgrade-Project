"""FireRed's own Town Map and Fly map, for games that should keep their screens: pret/pokefirered's region_map.c, fitted to the expansion.

The expansion shows Emerald's kind of map with FireRed's Kanto on it, whatever a hack drew. Here the screen is FireRed's again, with the hack's
pictures (map, frame, icons), names, squares, sizes, dungeon texts and Fly spots. Inside this file a map section keeps the number the hack gives
it (OWNSEC_), so nothing depends on which sections the expansion has; only `OwnSection` turns the header of a map into that number.

Two families of hacks replaced the routines that decide which squares count as visited: the "world map flags" tool (Ghost Grey, Odyssey, Ash
Gray: one flag per section in a table) and CFRU (Unbound: the same idea in C, with a list of Fly spots of its own). Both are read here.
"""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

FIRST, NONE, COUNT = 88, 197, 109
W, H = 22, 15

HEAD = r"""// The game's own Town Map: FireRed's (from pret/pokefirered), with the pictures, names, squares and Fly spots this hack gave it.
// Made by upc.own_region_map. The expansion's own ones are still in region_map.c and field_region_map.c; UPC_OWN_REGION_MAP picks one.
#include "global.h"
#include "bg.h"
#include "decompress.h"
#include "event_data.h"
#include "field_effect.h"
#include "gpu_regs.h"
#include "m4a.h"
#include "main.h"
#include "malloc.h"
#include "map_preview_screen.h"
#include "menu.h"
#include "overworld.h"
#include "palette.h"
#include "party_menu.h"
#include "quest_log.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "window.h"
#include "constants/flags.h"
#include "constants/heal_locations.h"
#include "constants/map_groups.h"
#include "constants/region_map_sections.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "upc_own_region_map.h"
#include "data/upc_own_region_map_text.h"
#include "data/upc_own_region_map_data.h"

#undef FONT_NORMAL
#define FONT_NORMAL FONT_OWN      // lines 14 apart, as the screen was drawn for
#define JOY_REPT(button) JOY_REPEAT(button)

enum { REGIONMAP_TYPE_NORMAL, REGIONMAP_TYPE_WALL, REGIONMAP_TYPE_FLY, REGIONMAP_TYPE_COUNT };
extern const struct MapPreviewScreen *UpcMapPreviewInfo(u32 section);

// The hack's number of the section a map is in
static u32 OwnSection(const struct MapHeader *header)
{
    u32 section = header->regionMapSectionId;

    return section < MAPSEC_COUNT && sOwnSections[section] != 0 ? sOwnSections[section] : OWNSEC_SPECIAL_AREA;
}

static u32 OwnSize(u32 section, u32 which)
{
    return section < OWN_SECTIONS && sMapSectionDimensions[section][which] != 0 ? sMapSectionDimensions[section][which] : 1;
}

static u32 OwnCorner(u32 section, u32 which)
{
    return section < OWN_SECTIONS ? sMapSectionTopLeftCorners[section][which] : 0;
}

"""

HEADER = """#ifndef GUARD_UPC_OWN_REGION_MAP_H
#define GUARD_UPC_OWN_REGION_MAP_H

// TRUE: the game's own (FireRed) Town Map and Fly map. FALSE: the expansion's.
#define UPC_OWN_REGION_MAP TRUE

void UpcOwnRegionMap_OpenWall(void (*callback)(void));
void UpcOwnRegionMap_OpenItem(void (*callback)(void));
void UpcOwnRegionMap_OpenFly(void);

#endif
"""

TAIL = r"""
// On a wall, or from a script: nothing but the map
void UpcOwnRegionMap_OpenWall(void (*callback)(void))
{
    InitRegionMapWithExitCB(REGIONMAP_TYPE_WALL, callback);
}

// The Town Map item: it unfolds, has a guide to the caves and the button for the other maps
void UpcOwnRegionMap_OpenItem(void (*callback)(void))
{
    InitRegionMapWithExitCB(REGIONMAP_TYPE_NORMAL, callback);
}

void UpcOwnRegionMap_OpenFly(void)
{
    InitFlyMap();
    InitRegionMap(REGIONMAP_TYPE_FLY);
}
"""

TYPE_TABLE = r"""{
    u32 flag = mapsec >= OWNSEC_START && mapsec < OWNSEC_NONE ? %s[mapsec - OWNSEC_START] : %s;

    if (flag == 0xFFFF)
        return MAPSECTYPE_ROUTE;
    if (flag == 0xFFFE)
        return MAPSECTYPE_NONE;
    if (flag == 0)
        return MAPSECTYPE_NOT_VISITED;
%s    return FlagGet(flag) ? MAPSECTYPE_VISITED : MAPSECTYPE_NOT_VISITED;
}
"""


def _swap(t: str, old: str, new: str, n: int | None = 1) -> str:
    k = t.count(old)
    if not k or n is not None and k != n:
        raise ValueError(f"own Town Map: {old!r} found {k} times")
    return t.replace(old, new)


def _body(t: str, name: str, body: str) -> str:
    m = re.search(r"^(?:static )?\w[\w ]*[ *]" + name + r"\([^;{]*\)\n\{\n.*?^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"own Town Map: {name} not found")
    return t[:m.start()] + m[0][:m[0].index("{\n")] + body + t[m.end():]


def _drop(t: str, name: str) -> str:
    return re.sub(r"^(?:static )?\w[\w ]*[ *]" + name + r"\([^;{]*\)\n\{\n.*?^\}\n\n?", "", t, count=1, flags=re.M | re.S)


def convert(src: str, d: dict) -> str:
    t = re.sub(r"^#include .*\n", "", src, flags=re.M)
    # the original's data tables: the hack's own come from the data header
    for a, b in (("static const struct DungeonMapInfo sDungeonInfo[] = {", "\n};\n"), ("static const u8 sSeviiMapsecs[3][30] = {", "\n};\n"),
                 ("static const u8 sMapFlyDestinations[][3] = {", "\n};\n")):
        i = t.index(a)
        t = t[:i] + t[t.index(b, i) + len(b):]
    t = re.sub(r"^struct DungeonMapInfo\n\{.*?^\};\n", "", t, flags=re.M | re.S)
    t = _swap(t, "ALIGNED(4) const u8 sTextColor_", "ALIGNED(4) static const u8 sTextColor_", 3)
    for f in ("GetMapName", "GetMapNameGeneric", "GetMapNameGeneric_", "CB2_OpenFlyMap"):
        t = _drop(t, f)
    # names: never the fill of the original's helper, which nothing here uses
    t = _swap(t, "GetMapName(sRegionMap->mapName, GetMapsecUnderCursor(), 0);", "OwnMapName(sRegionMap->mapName, GetMapsecUnderCursor());")
    t = re.sub(r"sMapNames\[(\w+)\]", r"sOwnMapNames[\1]", t)
    t = t.replace("static void DisplayCurrentMapName(void)\n{", r"""static void OwnMapName(u8 *dest, u32 section)
{
    if (section >= OWNSEC_START && section < OWNSEC_NONE)
        StringCopy(dest, sOwnMapNames[section - OWNSEC_START]);
    else
        dest[0] = EOS;
}

static void DisplayCurrentMapName(void)
{""", 1)
    t = _swap(t, "    u8 mapName[19];\n    u8 dungeonName[19];\n", "    u8 mapName[OWN_NAME_LENGTH];\n    u8 dungeonName[OWN_NAME_LENGTH];\n")
    # where the player is
    t = t.replace("gMapHeader.regionMapSectionId", "OwnSection(&gMapHeader)")
    t = re.sub(r"(\w+)->regionMapSectionId", r"OwnSection(\1)", t)
    t = re.sub(r"Overworld_GetMapHeaderByGroupAndId\(([^;]*?)\)->regionMapSectionId", r"OwnSection(Overworld_GetMapHeaderByGroupAndId(\1))", t)
    t = _swap(t, "OwnSection(&gMapHeader) >= SEVII_MAPSEC_START", f"OwnSection(&gMapHeader) > {d['last_kanto']}")
    t = re.sub(r"sMapSectionDimensions\[([\w>-]+)\]\[([01])\]", r"(s32)OwnSize(\1, \2)", t)
    t = re.sub(r"sMapSectionTopLeftCorners\[([\w>-]+)\]\[([01])\]", r"OwnCorner(\1, \2)", t)
    if d["plain_position"]:
        i = t.index("static void GetPlayerPositionOnRegionMap_HandleOverrides(void)\n{")
        j = t.index("    default:\n", i)
        k = t.index("}\n", j)
        t = t[:i] + "static void GetPlayerPositionOnRegionMap_HandleOverrides(void)\n{\n    GetPlayerPositionOnRegionMap();\n    sMapCursor->selectedMapsec = GetSelectedMapSection(GetSelectedRegionMap(), LAYER_MAP, sMapCursor->y, sMapCursor->x);\n}\n" \
            + t[t.index("\n}\n", k) + 3:]
    # which squares are towns, and which of them the player has been to
    if d["types"]:
        t = _body(t, "GetMapsecType", TYPE_TABLE % ("sOwnPlaceFlags", "0xFFFE", "    if (mapsec == OWNSEC_ROUTE_4_POKECENTER && !GetRegionMapPermission(MAPPERM_HAS_FLY_DESTINATIONS))\n        return MAPSECTYPE_NONE;\n" if d["types"] == "tool" else ""))
        t = _body(t, "GetDungeonMapsecType", TYPE_TABLE % ("sOwnDungeonFlags", "0xFFFE", ""))
    if d["types"] == "cfru":       # its squares need no story flag to show
        t = re.sub(r"    if \(\(mapsec == MAPSEC_NAVEL_ROCK .*?\n.*?\n", "", t)
        t = re.sub(r"\n[^\n]*mapsec == MAPSEC_CERULEAN_CAVE && !FlagGet\(FLAG_SYS_CAN_LINK_WITH_RS\)[^\n]*\n[^\n]*", "", t)
    t = _swap(t, "sMapCursor->y < MAP_HEIGHT - 1", f"sMapCursor->y <= {d['lowest']}")
    # dungeon texts
    t = re.sub(r"sDungeonInfo\[i\]\.id == mapsec", "sOwnDungeons[i].id == mapsec", t).replace("sDungeonInfo", "sOwnDungeons")
    # Fly
    if d["spots"]:
        t = _body(t, "CreateFlyIcons", """{
    u32 i, numIcons = 0;

    if (!GetRegionMapPermission(MAPPERM_HAS_FLY_DESTINATIONS))
        return;
    for (i = 0; i < ARRAY_COUNT(sOwnFlySpots) && numIcons < OWN_ICONS; i++)
    {
        if (GetMapsecType(sOwnFlySpots[i].section) != MAPSECTYPE_VISITED)
            continue;
        CreateFlyIconSprite(sOwnFlySpots[i].region, numIcons, sOwnFlySpots[i].iconX, sOwnFlySpots[i].iconY, numIcons + 10, 10);
        numIcons++;
    }
}
""")
        t = _body(t, "SetFlyWarpDestination", """{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sOwnFlyAlias); i++)
    {
        if (sOwnFlyAlias[i][0] == mapsec)
        {
            mapsec = sOwnFlyAlias[i][1];
            break;
        }
    }
    for (i = 0; i < ARRAY_COUNT(sOwnFlySpots); i++)
    {
        if (sOwnFlySpots[i].section == mapsec)
        {
            SetWarpDestination(sOwnFlySpots[i].map >> 8, sOwnFlySpots[i].map & 0xFF, WARP_ID_NONE, sOwnFlySpots[i].x, sOwnFlySpots[i].y);
            ReturnToFieldFromFlyMapSelect();
            return;
        }
    }
    ReturnToFieldFromFlyMapSelect();
}
""")
    else:
        t = t.replace("sMapFlyDestinations[", "sOwnFlyDestinations[")
        t = re.sub(r"(    u16 idx = mapsec - KANTO_MAPSEC_START;\n)", r"\1\n    if (idx >= OWN_SECTIONS)\n        return;\n", t, count=1)
    t = re.sub(r"struct MapIconSprite (dungeonIcons|flyIcons)\[25\]", r"struct MapIconSprite \1[OWN_ICONS]", t)
    t = re.sub(r"numIcons \+ 35", "numIcons + 10 + OWN_ICONS", t)
    t = re.sub(r"\bi < 25\b|\bi < NELEMS\(sMapIcons->\w+\)", "i < OWN_ICONS", t)
    # names the expansion has under another name
    t = t.replace("        SetUsedFlyQuestLogEvent(sOwnFlyDestinations[idx]);\n", "        QL_USED_FLY(sOwnSectionsBack[idx]);\n")
    t = re.sub(r"\bSE_(BAG_CURSOR|CARD_FLIP|CARD_FLIPPING|CARD_OPEN)\b", r"SE_RG_\1", t).replace("FLAG_SYS_CAN_LINK_WITH_RS", "FLAG_IS_CHAMPION")
    if d["plain_frame"]:
        t = _swap(t, "        LoadPalette(sRegionMap_Pal, 0, sizeof(sRegionMap_Pal));\n        TintMapEdgesPalette();\n", "        LoadPalette(sRegionMap_Pal, 0, sizeof(sRegionMap_Pal));\n")
        t = _drop(t, "TintMapEdgesPalette") if t.count("TintMapEdgesPalette") < 3 else t
    # pictures
    t = re.sub(r"LZ77UnCompWram\((sDungeonMapPreview->mapPreviewInfo->\w+), ", r"DecompressDataWithHeaderWram(\1, ", t)
    t = t.replace("GetDungeonMapPreviewScreenInfo(", "UpcMapPreviewInfo(")
    t = re.sub(r"UpcMapPreviewInfo\(([^)]*)\)", r"UpcMapPreviewInfo(sOwnSectionsBack[(\1) - OWNSEC_START])", t)
    t = re.sub(r"\bSEVII_MAPSEC_START\b", "OWNSEC_ONE_ISLAND", t)
    t = re.sub(r"\bKANTO_MAPSEC_START\b", "OWNSEC_START", t)
    t = re.sub(r"\bMAPSEC_(\w+)", r"OWNSEC_\1", t).replace("sOwnSections[OWNSEC_COUNT", "sOwnSections[MAPSEC_COUNT")
    for f in ("SetMainMapTask", "SetRegionMapPlayerIsOn", "GetPlayerCurrentMapSectionId", "IsCeladonDeptStoreMapsec"):
        t = _drop(t, f) if len(re.findall(rf"\b{f}\(", re.sub(rf"(?m)^(?:static )?\w[\w ]*[ *]{f}\([^;{{]*\)(?:;|\n\{{)", "", t))) == 0 else t
    t = re.sub(r"\bSetHelpContext\w*\([^;]*;|\bHelpSystem_\w+\([^;]*;", ";", t)
    t = re.sub(r"^((?!static|return|else|struct|enum|extern|typedef|EWRAM|ALIGNED)(?:void|u8|s8|bool8|int|bool32|u16) (?:\*)?\w+\([^;{}]*\)(?:;|\n\{))", r"static \1", t, flags=re.M)
    return HEAD + t.rstrip() + "\n" + TAIL


# ---------------------------------------------------------------------------------------------------------------- the hack's data

def _rom(o, name: str) -> int:
    return o.symbols[name][0] - 0x08000000


def _word(b: bytes, a: int) -> int:
    return struct.unpack_from("<I", b, a)[0]


def _map_names(tree: Path) -> dict[tuple[int, int], str]:
    """(group, number) in the hack -> the MAP_ constant of its map in the tree."""
    known = json.loads((Path(__file__).parent / "data/frlg_maps.json").read_text())["maps"]
    out = {}
    for f in (tree / "data/maps").glob("*/map.json"):
        if m := re.match(r"UpcMap(\d+)_(\d+)_Frlg$", f.parent.name):
            out[int(m[1]), int(m[2])] = json.loads(f.read_text())["id"]
    for k, v in known.items():
        g, n = map(int, re.split(r"\D", k))
        f = tree / "data/maps" / (v["exp"]["name"] if v.get("exp") else "-") / "map.json"
        if (g, n) not in out and f.is_file():
            out[g, n] = json.loads(f.read_text())["id"]
    return out


def _heals(tree: Path) -> list[str]:
    """Heal location ids in the hack's order: FireRed's twenty, then the hack's."""
    ids = [r["id"] for r in json.loads((tree / "src/data/heal_locations.json").read_text())["heal_locations"]]
    first = ids.index("HEAL_LOCATION_PALLET_TOWN")
    return ["HEAL_LOCATION_NONE"] + ids[first:first + 20] + [i for i in ids if i.startswith("HEAL_LOCATION_UPC_")]


def read(o, tree: Path) -> dict:
    """What the hack's region map code and tables say."""
    hack = o.hack
    d: dict = {"types": "", "spots": [], "alias": []}
    a = _rom(o, "InitRegionMapType") + 0x94
    d["last_kanto"] = hack[a] if hack[a + 1] == 0x28 else 142
    a = _rom(o, "HandleRegionMapInput") + 0x38
    d["lowest"] = hack[a] if hack[a + 1] == 0x28 else H - 2
    a = _rom(o, "LoadRegionMapGfx") + 0x6A
    d["plain_frame"] = hack[a:a + 4] == bytes.fromhex("c046c046")        # the call that tints the frame round the map, taken out
    a, b = _rom(o, "GetMapsecType"), _rom(o, "GetDungeonMapsecType")
    a0 = a
    if hack[a:a + 2] != o.base[a:a + 2] or hack[a + 2:a + 4] != o.base[a + 2:a + 4]:
        if hack[a:a + 10] == bytes.fromhex("00b51cb40004000c5838") and hack[b:b + 10] == bytes.fromhex("00b512b40004000c7e38"):
            d["types"] = "tool"
            t, end = _word(hack, a + 0x64) - 0x08000000, _word(hack, a + 0x74) & 0xFFFF
            u, uend = _word(hack, b + 0x44) - 0x08000000, _word(hack, b + 0x4C) & 0xFFFF
            f = lambda v, e: 0xFFFF if v == e else 0xFFFE if v == 0 else v
            d["places"] = [f(v, end) for v in struct.unpack_from(f"<{COUNT}H", hack, t)]
            d["dungeons"] = [0xFFFF] * (126 - FIRST) + [f(v, uend) for v in struct.unpack_from("<71H", hack, u)]
        elif hack[a:a + 4] == bytes.fromhex("00490847"):
            a = _word(hack, a + 4) - 0x08000001
            if hack[a + 2:a + 8] != bytes.fromhex("573840 00c05a".replace(" ", "")):
                raise ValueError("this hack's own test for visited places is not one I know")
            d["types"] = "cfru"
            t = _word(hack, a + 0x28) - 0x08000000
            flags = [0 if v == 0xFFFF else v for v in struct.unpack_from(f"<{COUNT + 1}H", hack, t)][1:]
            d["places"] = d["dungeons"] = flags
        else:
            raise ValueError("this hack's own test for visited places is not one I know")
    f = _rom(o, "GetPlayerPositionOnRegionMap_HandleOverrides")
    d["plain_position"] = hack[f:f + 2] != o.base[f:f + 2]
    grids = []
    for n in ("Kanto", "Sevii123", "Sevii45", "Sevii67"):
        g = o.follow(o.symbols[f"sRegionMapSections_{n}"][0])
        grids.append(hack[g:g + 2 * W * H])
    d["grids"] = grids
    c, s = o.follow(o.symbols["sMapSectionTopLeftCorners"][0]), o.follow(o.symbols["sMapSectionDimensions"][0])
    d["corners"] = [struct.unpack_from("<HH", hack, c + 4 * i) for i in range(COUNT)]
    d["sizes"] = [struct.unpack_from("<HH", hack, s + 4 * i) for i in range(COUNT)]
    # the caves and their texts
    at, n = o.follow(o.symbols["sDungeonInfo"][0]), 19
    g = _rom(o, "GetDungeonName")
    if hack[g:g + 4] == bytes.fromhex("00490847"):
        x = _word(hack, g + 4) - 0x08000001
        for i in range(x, x + 0x24, 2):
            if hack[i + 1] == 0x2B:       # cmp r3, #how many
                n = hack[i]
        at = _word(hack, x + 0x24) - 0x08000000
    from . import text
    from .own_menus import decode
    d["caves"] = []
    for i in range(n):
        sec, name, desc = struct.unpack_from("<H2xII", hack, at + 12 * i)
        words = []
        for p in (name, desc):
            p -= 0x08000000
            e = hack.find(b"\xff", p) if 0 < p < len(hack) else -1
            words.append(decode(hack[p:e + 1]) if 0 <= e - p < 300 else None)
        if FIRST <= sec < NONE and None not in words:
            d["caves"].append((sec, *words))
    sv = _rom(o, "sSeviiMapsecs")
    d["sevii"] = [hack[sv + 30 * i:sv + 30 * i + 30] for i in range(3)]
    fly = o.follow(o.symbols["sMapFlyDestinations"][0])
    d["fly"] = [tuple(hack[fly + 3 * i:fly + 3 * i + 3]) for i in range(COUNT)]
    w = _rom(o, "SetFlyWarpDestination")
    if d["types"] == "cfru" and hack[w:w + 4] == bytes.fromhex("00490847"):
        d["spots"], d["alias"] = _cfru_spots(hack, _word(hack, w + 4) - 0x08000001)
    return d


def _bl(b: bytes, a: int) -> int | None:
    h, l = struct.unpack_from("<HH", b, a)
    if h >> 11 != 0x1E or l >> 11 != 0x1F:
        return None
    v = (h & 0x7FF) << 12 | (l & 0x7FF) << 1
    return a + 4 + (v - (1 << 23) if v >> 22 else v)


def _cfru_spots(b: bytes, a: int) -> tuple[list, list]:
    """CFRU's Fly spots {section, map, x, y, place of the icon} for each map, and the sections that stand for another one."""
    alias: list[tuple[int, int]] = []
    # cmp r0, #x; beq there; ... there: movs r4, #y
    for i in range(a, a + 0x2C, 2):
        op, nxt = struct.unpack_from("<HH", b, i)
        if op >> 8 != 0x28:
            continue
        for v in ([b[i]] if nxt >> 8 in (0xD0, 0xD1) else []):
            off = struct.unpack_from("<b", b, i + 2)[0] * 2 + i + 6
            there = off if nxt >> 8 == 0xD0 else i + 4
            t = struct.unpack_from("<H", b, there)[0]
            if t >> 8 == 0x24:
                alias.append((v, t & 0xFF))
    fn = next((x for i in range(a, a + 0x60, 2) if (x := _bl(b, i))), None)
    if fn is None:
        raise ValueError("the list of Fly spots was not found")
    n = next(b[i] for i in range(fn, fn + 0x24, 2) if b[i + 1] == 0x23 and b[i] > 4)
    out = []
    for region, lit in enumerate((0x30, 0x34)):
        t = _word(b, fn + lit) - 0x08000000
        for i in range(n):
            sec, m, x, y, ix, iy = struct.unpack_from("<BxHhhBB", b, t + 10 * i)
            if FIRST <= sec < NONE and ix < W and iy < H:
                out.append((region, sec, m >> 8, m & 0xFF, x, y, ix, iy))
            elif region:
                break
    return out, alias


def data(o, d: dict, tree: Path, names: dict[int, str], dry_run: bool = False) -> str:
    from .own_menus import _esc
    from .export_maps import T as MT, _mapsec_ids
    enum = re.search(r"enum[^{]*\{(.*?)\};", o.source("include/constants/region_map_sections.h"), re.S)
    ids, n = {}, 0
    for w in re.findall(r"\b(MAPSEC_\w+)\s*(?:=\s*(\w+))?\s*,?", enum[1]):
        n = int(w[1], 0) if w[1] else n
        ids[w[0]] = n
        n += 1
    have = _mapsec_ids(tree)
    maps, heals = _map_names(tree), _heals(tree)
    icons = max(25, len(d["spots"]) + 1, *(sum(v != NONE for g in d["grids"] for v in g[k * W * H:(k + 1) * W * H]) + 1 for k in (1,)))
    L = ["// The hack's own Town Map (made by upc.own_region_map)", f"#define OWNSEC_START {FIRST}", f"#define OWN_SECTIONS {COUNT}", f"#define OWN_ICONS {min(icons, 60)}",
         f"#define OWN_NAME_LENGTH {max(24, 4 + max((len(v) for v in names.values()), default=0))}"]
    L += [f"#define OWN{k[3:]} {v}" for k, v in ids.items() if FIRST <= v <= NONE and k not in ("MAPSEC_COUNT",)]
    L += ["", "struct DungeonMapInfo { u16 id; const u8 *name; const u8 *desc; };", "", "static const u8 sOwnSections[MAPSEC_COUNT] =", "{"]
    back = {}
    for i in range(FIRST, NONE):
        c = MT["mapsec"].get(str(i))
        if c in have and c not in back.values():
            back[i] = c
            L.append(f"    [{c}] = {i},")
    L += ["};", "", "static const u16 sOwnSectionsBack[OWN_SECTIONS] =", "{"] + [f"    [{i - FIRST}] = {back.get(i, 'MAPSEC_NONE')}," for i in range(FIRST, NONE)] + ["};", ""]
    L += ["static const u8 *const sOwnMapNames[OWN_SECTIONS] =", "{"] + [f'    COMPOUND_STRING("{_esc(names.get(i, ""))}"),' for i in range(FIRST, NONE)] + ["};", ""]
    for n, g in zip(("Kanto", "Sevii123", "Sevii45", "Sevii67"), d["grids"]):
        L.append(f"static const u8 sRegionMapSections_{n}[2][{H}][{W}] =\n{{")
        for k in range(2):
            L += ["    {"] + ["        {" + ", ".join(str(v) for v in g[k * W * H + y * W:k * W * H + (y + 1) * W]) + "}," for y in range(H)] + ["    },"]
        L.append("};\n")
    for n, k in (("sMapSectionTopLeftCorners", "corners"), ("sMapSectionDimensions", "sizes")):
        L += [f"static const u8 {n}[OWN_SECTIONS][2] =", "{", "    " + " ".join("{%d, %d}," % (min(x, W), min(y, H)) for x, y in d[k]), "};", ""]
    L += ["static const u8 sSeviiMapsecs[3][30] =", "{"] + ["    {" + ", ".join(map(str, s)) + "}," for s in d["sevii"]] + ["};", ""]
    L += ["static const struct DungeonMapInfo sOwnDungeons[] =", "{"] + [f'    {{{s}, COMPOUND_STRING("{_esc(a)}"), COMPOUND_STRING("{_esc(b)}")}},' for s, a, b in d["caves"]] + ["};", ""]
    if d["types"]:
        from .export_rules import flag_const
        f = lambda v: f"{v:#x}" if v in (0, 0xFFFE, 0xFFFF) else flag_const(tree, v)
        for n, k in (("sOwnPlaceFlags", "places"), ("sOwnDungeonFlags", "dungeons")):
            L += [f"static const u16 {n}[OWN_SECTIONS] =", "{"] + [f"    {f(v)}," for v in (d[k] + [0xFFFF] * COUNT)[:COUNT]] + ["};", ""]
    if d["spots"]:
        L += ["static const u8 sOwnFlyAlias[][2] =", "{"] + ["    {%d, %d}," % x for x in d["alias"] or [(0, 0)]] + ["};", ""]
        L += ["static const struct { u16 map; s16 x; s16 y; u8 section; u8 region; u8 iconX; u8 iconY; } sOwnFlySpots[] =", "{"]
        L += [f"    {{{maps[g, m]}, {x}, {y}, {s}, {r}, {ix}, {iy}}}," for r, s, g, m, x, y, ix, iy in d["spots"] if (g, m) in maps] + ["};", ""]
    else:
        home = next(iter(maps.values()))
        L += ["static const u8 sOwnFlyDestinations[OWN_SECTIONS][3] =", "{"]
        for g, m, h in d["fly"]:
            c = maps.get((g, m), maps.get((3, 0), home))
            L.append(f"    {{MAP_GROUP({c}), MAP_NUM({c}), {heals[h] if h < len(heals) else 'HEAL_LOCATION_NONE'}}},")
        L += ["};", ""]
    return "\n".join(L)


def preview_time(tree: Path, dry_run: bool = False) -> str | None:
    """How long the picture stays: long the first time, as FireRed decides it (the map's own script has set the flag by then)."""
    f = Path(tree) / "src/map_preview_screen.c"
    if not f.exists():
        return None
    t = f.read_text()
    a = """    if (flagId == MPS_FLAG_NULL)
    {
        return MPS_DURATION_NO_FLAG;
    }
    else
    {
        if (!FlagGet(flagId))
        {
            FlagSet(flagId);
            return MPS_DURATION_LONG;
        }
        else
        {
            return MPS_DURATION_SHORT;
        }
    }
"""
    if t.count(a) != 1:
        return None
    if not dry_run:
        f.write_text(t.replace(a, """    // as FireRed: before the map is there its flag tells, afterwards what the flag was when the map's script set it
    if (sMapPreviewScreenData[idx].type == MPS_TYPE_CAVE)
        return FlagGet(flagId) ? MPS_DURATION_SHORT : MPS_DURATION_LONG;
    return sHasVisitedMapBefore ? MPS_DURATION_LONG : MPS_DURATION_SHORT;
"""))
    return "cave pictures stay as long as FireRed's"


def previews(o, tree: Path, dry_run: bool = False) -> str | None:
    """The pictures shown on the way into a cave: the hack's rows (which section, which kind, which picture), when it changed any."""
    from .export_maps import T as MT, _mapsec_ids
    from .export_rules import flag_const
    from .own_menus import FOLDER, lz77_length
    f = tree / "src/map_preview_screen.c"
    if not f.exists() or "sMapPreviewScreenData" not in o.symbols or "OWN_PREVIEW_COUNT" in f.read_text():
        return None

    def rows(rom: bytes, at: int) -> list[tuple]:
        g = _rom(o, "GetMapPreviewScreenIdx")
        m = re.search(rb"\x01\x31(.)\x29", rom[g:g + 0x40], re.S)
        out = []
        for i in range(m[1][0] + 1 if m else 28):
            sec, kind, flag, a, b, c = struct.unpack_from("<BBHIII", rom, at + 16 * i)
            if FIRST <= sec < NONE and kind < 3:
                a, b, c = (x - 0x08000000 for x in (a, b, c))
                try:
                    out.append((sec, kind, flag, rom[a:a + lz77_length(rom, a)], rom[b:b + lz77_length(rom, b)], rom[c:c + 0x60]))
                except (ValueError, IndexError):
                    pass
        return out
    home = o.symbols["sMapPreviewScreenData"][0]
    new = rows(o.hack, o.follow(home))
    if new == rows(o.base, home - 0x08000000):
        return None
    have, files, art, body = _mapsec_ids(tree), {}, [], []
    for sec, kind, flag, *parts in new:
        c = MT["mapsec"].get(str(sec))
        if c not in have:
            continue
        names = []
        for raw, what, u in zip(parts, ("tiles", "map", "pal"), (32, 32, 16)):
            if raw not in files:
                files[raw] = f"preview_{what}_{len(files)}"
                art.append(f'static const u{u} ALIGNED(4) sOwn_{files[raw]}[] = INCBIN_U{u}("{FOLDER}/previews/{files[raw]}.bin");')
            names.append("sOwn_" + files[raw])
        kinds = ("MPS_TYPE_CAVE", "MPS_TYPE_FADE_IN", "MPS_TYPE_BASIC")
        body.append(f"    {{.mapsec = {c}, .type = {kinds[kind]}, .flagId = {flag_const(tree, flag)}, .tilesptr = {names[0]}, .tilemapptr = {names[1]}, .palptr = {names[2]}}},")
    t = f.read_text()
    m = re.search(r"static const struct MapPreviewScreen sMapPreviewScreenData\[MPS_COUNT\] = \{\n.*?^\};\n", t, re.M | re.S)
    if not m:
        return None
    t = t[:m.start()] + "// the hack's own (made by upc.own_region_map)\n" + "\n".join(art) + f"\n\n#define OWN_PREVIEW_COUNT {len(body)}\nstatic const struct MapPreviewScreen sMapPreviewScreenData[OWN_PREVIEW_COUNT] = {{\n" \
        + "\n".join(body) + "\n};\n" + t[m.end():].replace("MPS_COUNT", "OWN_PREVIEW_COUNT")
    # FireRed's pictures: nothing names them any more
    t = re.sub(r"^static const u\d+ s\w+MapPreview(?:Palette|Tiles|Tilemap)\[\] = INC\w+\([^\n]*\);\n", "", t, flags=re.M)
    if not dry_run:
        (tree / FOLDER / "previews").mkdir(parents=True, exist_ok=True)
        for raw, n in files.items():
            (tree / FOLDER / "previews" / f"{n}.bin").write_bytes(raw)
        f.write_text(t)
    return f"cave pictures: {len(body)} of the hack's own"
