"""FireRed's own Pokedex, for games that should keep their menus: pret/pokefirered's source of it, fitted to the expansion.

Like own_summary.py this holds only what has to differ. Three original files become src/upc_own_pokedex.c: the screens themselves, the
markers on the area page and the search for where a species lives. The numbers, the habitat pages and the length of the list are data of
the hack: which species has which number is read from the ROM (`numbers`), so a game with a Pokedex of its own lists it in its own order.
"""
from __future__ import annotations

import re
import struct

HEAD = r"""// The game's own Pokedex: FireRed's (from pret/pokefirered), with the pictures, words, numbers and habitats this hack gave it.
// Made by upc.own_pokedex. The expansion's own one is still in pokedex.c; UPC_OWN_POKEDEX picks one.
#include "global.h"
#include "bg.h"
#include "data.h"
#include "decompress.h"
#include "event_data.h"
#include "field_specials.h"
#include "gpu_regs.h"
#include "graphics.h"
#include "help_system.h"
#include "international_string_util.h"
#include "list_menu.h"
#include "m4a.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "overworld.h"
#include "palette.h"
#include "pokedex.h"
#include "pokemon.h"
#include "pokemon_icon.h"
#include "roamer.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "trainer_pokemon_sprites.h"
#include "wild_encounter.h"
#include "window.h"
#include "constants/flags.h"
#include "constants/help_system.h"
#include "constants/map_groups.h"
#include "constants/region_map_sections.h"
#include "constants/rgb.h"
#include "constants/songs.h"
#include "constants/sound.h"
#include "constants/vars.h"
#include "upc_own_pokedex.h"
#include "data/upc_own_pokedex_text.h"
#include "data/upc_own_pokedex_data.h"

#undef FONT_NORMAL
#define FONT_NORMAL FONT_OWN      // lines 14 apart, as the screen was drawn for

#define MENU_INFO_ICON_CAUGHT 0
#define LAND_WILD_COUNT 12
#define WATER_WILD_COUNT 5
#define ROCK_WILD_COUNT 5
#define FISH_WILD_COUNT 10
#define FONT_NORMAL_COPY_1 FONT_NORMAL
#define JOY_REPT(button) JOY_REPEAT(button)
#define BG_TILE_H_V_FLIP(n) (BG_TILE_H_FLIP(BG_TILE_V_FLIP(n)))
#define SetBGMVolume_SuppressHelpSystemReduction(volume) m4aMPlayVolumeControl(&gMPlayInfo_BGM, TRACKS_ALL, volume)
#define BGMVolumeMax_EnableHelpSystemReduction() m4aMPlayVolumeControl(&gMPlayInfo_BGM, TRACKS_ALL, 256)

extern const u16 gDexScreen_TopMenuIconPals_AtoZ[];
extern const u32 gDexScreen_TopMenuIconTiles_AtoZ[];

static bool32 DexScreen_GetSetPokedexFlag(u16 nationalDexNo, u8 caseId, bool8 indexIsSpecies);
#define DEX_CATEGORY_GRASSLAND      0
#define DEX_CATEGORY_FOREST         1
#define DEX_CATEGORY_WATERS_EDGE    2
#define DEX_CATEGORY_SEA            3
#define DEX_CATEGORY_CAVE           4
#define DEX_CATEGORY_MOUNTAIN       5
#define DEX_CATEGORY_ROUGH_TERRAIN  6
#define DEX_CATEGORY_URBAN          7
#define DEX_CATEGORY_RARE           8
#define DEX_CATEGORY_COUNT          9
#define DEX_ORDER_NUMERICAL_KANTO    0
#define DEX_ORDER_ATOZ               1
#define DEX_ORDER_TYPE               2
#define DEX_ORDER_LIGHTEST           3
#define DEX_ORDER_SMALLEST           4
#define DEX_ORDER_NUMERICAL_NATIONAL 5
#define DEX_MODE(name) (DEX_CATEGORY_COUNT + DEX_ORDER_##name)

// The hack's number of a species (a form has the number of the species it belongs to), 0 when it has none
u32 UpcOwnDexNumber(enum Species species)
{
    if (species >= NUM_SPECIES)
        return 0;
    if (sOwnDexNumbers[species] == 0)
        species = GET_BASE_SPECIES_ID(species);
    return sOwnDexNumbers[species];
}

static enum Species OwnDexSpecies(u32 number)
{
    return number >= 1 && number <= OWN_DEX_COUNT ? sOwnDexOrder[number - 1] : SPECIES_NONE;
}

static u32 GetUnlockedSeviiAreas(void)
{
    static const u16 sFlags[] = {FLAG_WORLD_MAP_ONE_ISLAND, FLAG_WORLD_MAP_TWO_ISLAND, FLAG_WORLD_MAP_THREE_ISLAND, FLAG_WORLD_MAP_FOUR_ISLAND,
                                 FLAG_WORLD_MAP_FIVE_ISLAND, FLAG_WORLD_MAP_SIX_ISLAND, FLAG_WORLD_MAP_SEVEN_ISLAND};
    u32 i, areas = 0;

    for (i = 0; i < NELEMS(sFlags); i++)
        if (FlagGet(sFlags[i]))
            areas |= 1 << i;
    return areas;
}

static void OwnLoadMonPicInWindow(enum Species species, u32 personality, u32 palSlot, u32 windowId)
{
    u8 *pic = AllocZeroed(2 * MON_PIC_SIZE);

    if (species == SPECIES_NONE || pic == NULL)
        return;
    LoadSpecialPokePic(pic, species, personality, TRUE);
    CopyToWindowPixelBuffer(windowId, pic, MON_PIC_SIZE, 0);
    LoadPalette(GetMonSpritePalFromSpeciesAndPersonality(species, FALSE, personality), BG_PLTT_ID(palSlot), PLTT_SIZE_4BPP);
    Free(pic);
}

"""

HEADER = """#ifndef GUARD_UPC_OWN_POKEDEX_H
#define GUARD_UPC_OWN_POKEDEX_H

// TRUE: the game's own (FireRed) Pokedex. FALSE: the expansion's.
#define UPC_OWN_POKEDEX TRUE

void UpcOwnPokedex_Open(void);
u8 UpcOwnPokedex_Register(enum Species species);
u32 UpcOwnDexNumber(enum Species species);

#endif
"""

LISTS = r"""// Is `a` listed after `b`? Numbers settle a draw.
static bool32 OwnDexIsAfter(u32 order, enum Species a, enum Species b)
{
    s32 d = 0;

    switch (order)
    {
    case DEX_ORDER_ATOZ:
        d = StringCompare(GetSpeciesName(a), GetSpeciesName(b));
        break;
    case DEX_ORDER_TYPE:
        d = gSpeciesInfo[a].types[0] - gSpeciesInfo[b].types[0];
        break;
    case DEX_ORDER_LIGHTEST:
        d = gSpeciesInfo[a].weight - gSpeciesInfo[b].weight;
        break;
    case DEX_ORDER_SMALLEST:
        d = gSpeciesInfo[a].height - gSpeciesInfo[b].height;
        break;
    }
    return d != 0 ? d > 0 : UpcOwnDexNumber(a) > UpcOwnDexNumber(b);
}

static u16 DexScreen_CountMonsInOrderedList(u8 order)
{
    struct ListMenuItem *items = sPokedexScreenData->listItems;
    u32 max = IsNationalPokedexEnabled() ? OWN_DEX_COUNT : OWN_KANTO_COUNT;
    u32 number, count = 0, gap;

    if (order == DEX_ORDER_NUMERICAL_KANTO || order == DEX_ORDER_NUMERICAL_NATIONAL)
    {
        max = order == DEX_ORDER_NUMERICAL_KANTO ? OWN_KANTO_COUNT : OWN_DEX_COUNT;
        for (number = 1; number <= max; number++)
        {
            bool32 seen = DexScreen_GetSetPokedexFlag(number, FLAG_GET_SEEN, FALSE);
            bool32 caught = DexScreen_GetSetPokedexFlag(number, FLAG_GET_CAUGHT, FALSE);

            items[number - 1].name = seen ? GetSpeciesName(OwnDexSpecies(number)) : gText_5Dashes;
            items[number - 1].id = (caught << 17) + (seen << 16) + OwnDexSpecies(number);
            if (seen)
                count = number;
        }
        return count;
    }

    for (number = 1; number <= max; number++)
    {
        if (DexScreen_GetSetPokedexFlag(number, order == DEX_ORDER_ATOZ ? FLAG_GET_SEEN : FLAG_GET_CAUGHT, FALSE))
        {
            bool32 caught = DexScreen_GetSetPokedexFlag(number, FLAG_GET_CAUGHT, FALSE);

            items[count].name = GetSpeciesName(OwnDexSpecies(number));
            items[count].id = (caught << 17) + (1 << 16) + OwnDexSpecies(number);
            count++;
        }
    }
    for (gap = count / 2; gap > 0; gap /= 2)
    {
        for (number = gap; number < count; number++)
        {
            struct ListMenuItem item = items[number];
            u32 i = number;

            while (i >= gap && OwnDexIsAfter(order, items[i - gap].id & 0xFFFF, item.id & 0xFFFF))
            {
                items[i] = items[i - gap];
                i -= gap;
            }
            items[i] = item;
        }
    }
    return count;
}

"""

# Many hacks swapped the size comparison on the area page for the species' stats and Abilities (a well-known patch; the same two jumps in all)
STATS = r"""static const struct WindowTemplate sWindowTemplate_OwnStats = {
    .bg = 2,
    .tilemapLeft = 1,
    .tilemapTop = 7,
    .width = 15,
    .height = 10,
    .paletteNum = 0,
    .baseBlock = 0x02d8
};

static void OwnDexPrintStats(u32 windowId, enum Species species)
{
    static const u8 *const sNames[] = {COMPOUND_STRING("HP"), COMPOUND_STRING("Atk"), COMPOUND_STRING("Def"), COMPOUND_STRING("SpA"), COMPOUND_STRING("SpD"), COMPOUND_STRING("Spe")};
    const struct SpeciesInfo *info = &gSpeciesInfo[species];
    const u8 stats[] = {info->baseHP, info->baseAttack, info->baseDefense, info->baseSpAttack, info->baseSpDefense, info->baseSpeed};
    u8 num[4];
    u32 i, y = 50;

    for (i = 0; i < 6; i++)
    {
        DexScreen_AddTextPrinterParameterized(windowId, FONT_SMALL, sNames[i], (i & 1) * 44, 8 + (i >> 1) * 14, 0);
        ConvertIntToDecimalStringN(num, stats[i], STR_CONV_MODE_RIGHT_ALIGN, 3);
        DexScreen_AddTextPrinterParameterized(windowId, FONT_SMALL, num, 17 + (i & 1) * 44, 8 + (i >> 1) * 14, 0);
    }
    for (i = 0; i < NUM_ABILITY_SLOTS; i++)
    {
        enum Ability ability = info->abilities[i];

        if (ability == ABILITY_NONE || (i > 0 && ability == info->abilities[0]) || y > 64)
            continue;
        DexScreen_AddTextPrinterParameterized(windowId, FONT_SMALL, gAbilitiesInfo[ability].name, 0, y, 0);
        y += 14;
    }
}

"""

FLAG = r"""    u32 number;
    enum Species species = indexIsSpecies ? nationalDexNo : OwnDexSpecies(nationalDexNo);

    if (species == SPECIES_NONE || species >= NUM_SPECIES)
        return FALSE;
    number = SpeciesToNationalPokedexNum(species);
    return number != 0 && GetSetPokedexFlag(number, caseId);
"""

FOOTPRINT = r"""#if P_FOOTPRINTS
    u32 i, j;
    u8 pixels[TILE_SIZE_4BPP * 4];
    const u8 *footprint = gSpeciesInfo[species].footprint;

    if (footprint == NULL || !DexScreen_GetSetPokedexFlag(species, FLAG_GET_CAUGHT, TRUE))
        return;
    // Expand 1bpp to 4bpp
    for (i = 0; i < 32; i++)
        for (j = 0; j < 4; j++)
            pixels[i * 4 + j] = ((footprint[i] >> (j * 2)) & 1) | (((footprint[i] >> (j * 2 + 1)) & 1) << 4);
    BlitBitmapRectToWindow(windowId, pixels, 0, 0, 16, 16, x, y, 16, 16);
#endif
"""

FLAVOR = r"""    if (DexScreen_GetSetPokedexFlag(species, FLAG_GET_CAUGHT, TRUE))
    {
        static const u8 sColors[] = {0, 1, 2};
        const u8 *str = gSpeciesInfo[species].description;
        s32 xCenter = x + (240 - (s32)GetStringWidth(FONT_NORMAL, str, 1)) / 2;

        AddTextPrinterParameterized4(windowId, FONT_NORMAL, max(xCenter, 0), y, 1, 0, sColors, TEXT_SKIP_DRAW, str);
    }
"""

TAIL = r"""
void UpcOwnPokedex_Open(void)
{
    CB2_OpenPokedexFromStartMenu();
}

u8 UpcOwnPokedex_Register(enum Species species)
{
    return DexScreen_RegisterMonToPokedex(species);
}
"""


def _swap(t: str, old: str, new: str, n: int | None = None) -> str:
    k = t.count(old)
    if not k or n is not None and k != n:
        raise ValueError(f"own Pokedex: {old!r} found {k} times")
    return t.replace(old, new)


def _fn(t: str, name: str, body: str) -> str:
    m = re.search(r"^(?:static )?\w[\w ]*\b" + name + r"\([^;{]*\)\n\{\n.*?^\}\n", t, re.M | re.S)
    if not m:
        raise ValueError(f"own Pokedex: {name} not found")
    return t[:m.start()] + m.group(0)[:m.group(0).index("{\n") + 2] + body + "}\n" + t[m.end():]


def _no_includes(t: str) -> str:
    return re.sub(r"^#include .*\n", "", t, flags=re.M)


def shows_stats(o) -> bool:
    """Whether the hack's area page skips the size comparison (its frame, then its pictures), the way the stats patch does."""
    a = o.symbols["DexScreen_DrawMonAreaPage"][0] - 0x08000000
    return o.hack[a + 0xE2:a + 0xE4] == b"\x43\xe0" and o.hack[a + 0x4F4:a + 0x4F6] == b"\xce\xe0"


def metric(o) -> bool:
    """Does the hack's Pokedex print metres and kilograms? Its weight routine then writes the letter k itself."""
    a = o.symbols["DexScreen_PrintMonHeight"][0] - 0x08000000
    k = lambda rom: any(rom[x] == 0xDF and rom[x + 1] >> 3 == 4 for x in range(a, a + 0x380, 2))
    return k(o.hack) and not k(o.base)


def _metric(t: str) -> str:
    t = _swap(t, "        lbs = (weight * 100000) / 4536;", "        lbs = weight * 10;")
    t = _swap(t, "    lbsText = gText_Lbs;", '    lbsText = COMPOUND_STRING("kg");')
    i = t.index("        inches = 10000 * height / 254;")
    j = t.index("        buffer[i++] = EOS;\n", i)
    t = t[:i] + """        buffer[i++] = height >= 100 ? height / 100 + CHAR_0 : 0;
        buffer[i++] = height / 10 % 10 + CHAR_0;
        buffer[i++] = CHAR_PERIOD;
        buffer[i++] = height % 10 + CHAR_0;
        buffer[i++] = CHAR_SPACE;
        buffer[i++] = CHAR_m;
""" + t[j:]
    i = t.index("        buffer[i++] = CHAR_QUESTION_MARK;\n", i)
    j = t.index("    }\n", i)
    t = t[:i] + """        buffer[i++] = CHAR_QUESTION_MARK;
        buffer[i++] = CHAR_QUESTION_MARK;
        buffer[i++] = CHAR_PERIOD;
        buffer[i++] = CHAR_QUESTION_MARK;
        buffer[i++] = CHAR_SPACE;
        buffer[i++] = CHAR_m;
""" + t[j:]
    return t.replace("    u32 inches, feet;\n", "", 1)


def convert(screen: str, markers: str, areas: str, pokedex_h: str, stats: bool = False, metres: bool = False) -> str:
    if metres:
        screen = _metric(screen)
    enum = re.search(r"enum \{\n\s*DEX_AREA_NONE,.*?\};\n", pokedex_h, re.S)
    if not enum:
        raise ValueError("own Pokedex: the area list is not in pokedex.h")
    areas = _no_includes(areas)
    areas = _swap(areas, "    for (i = 0, areaCount = 0; gWildMonHeaders[i].mapGroup != MAP_GROUP(MAP_UNDEFINED); i++)", "    for (i = 0, areaCount = 0; gWildMonHeaders[i].mapGroup != MAP_GROUP(MAP_UNDEFINED) && areaCount < 120; i++)", 1)
    areas = re.sub(r"static bool32 IsSpeciesOnMap\(const struct WildPokemonHeader \* data, s32 species\)\n\{.*?^\}\n", r"""static bool32 IsSpeciesOnMap(const struct WildPokemonHeader * data, s32 species)
{
    u32 time;

    for (time = 0; time < TIMES_OF_DAY_COUNT; time++)
    {
        const struct WildEncounterTypes *types = &data->encounterTypes[time];

        if (IsSpeciesInEncounterTable(types->landMonsInfo, species, LAND_WILD_COUNT)
         || IsSpeciesInEncounterTable(types->waterMonsInfo, species, WATER_WILD_COUNT)
         || IsSpeciesInEncounterTable(types->fishingMonsInfo, species, FISH_WILD_COUNT)
         || IsSpeciesInEncounterTable(types->rockSmashMonsInfo, species, ROCK_WILD_COUNT))
            return TRUE;
    }
    return FALSE;
}
""", areas, count=1, flags=re.M | re.S)
    areas = _swap(areas, "GetRoamerLocationMapSectionId()", "OwnRoamerMapSection(species)")
    areas = _swap(areas, "s32 GetSpeciesPokedexAreaMarkers(", "static s32 GetSpeciesPokedexAreaMarkers(")
    areas = _swap(areas, "sRoamerPairs[roamerIdx].starter != GetStarterSpecies()", "OwnRoamerMapSection(species) == MAPSEC_NONE")
    areas = r"""// Where a roaming species is now, MAPSEC_NONE when it does not roam
static u32 OwnRoamerMapSection(u32 species)
{
    u32 i;

    for (i = 0; i < ROAMER_COUNT; i++)
    {
        u8 group, num;

        if (!gSaveBlock1Ptr->roamer[i].active || gSaveBlock1Ptr->roamer[i].species != species)
            continue;
        GetRoamerLocation(i, &group, &num);
        return Overworld_GetMapHeaderByGroupAndId(group, num)->regionMapSectionId;
    }
    return MAPSEC_NONE;
}

""" + areas
    markers = _no_includes(markers)
    markers = markers.replace("\nvoid GetAreaMarkerSubsprite(", "\nstatic void GetAreaMarkerSubsprite(").replace("\nu8 CreatePokedexAreaMarkers(", "\nstatic u8 CreatePokedexAreaMarkers(")
    markers = markers.replace("\nvoid DestroyPokedexAreaMarkers(", "\nstatic void DestroyPokedexAreaMarkers(").replace("\nu8 GetNumPokedexAreaMarkers(", "\nstatic u8 GetNumPokedexAreaMarkers(")

    t = _no_includes(screen)
    t = t.replace('static const u8 gExpandedPlaceholder_PokedexDescription[] = _("");\n', "")
    a = t.index("static u16 DexScreen_CountMonsInOrderedList(u8 orderIdx)\n{")
    t = t[:a] + LISTS + t[t.index("static void DexScreen_InitListMenuForOrderedList(const struct ListMenuTemplate * template, u8 order)\n{"):]
    t = _fn(t, "DexScreen_GetSetPokedexFlag", FLAG)
    t = _fn(t, "DexScreen_DrawMonFootprint", FOOTPRINT)
    t = _fn(t, "DexScreen_PrintMonFlavorText", FLAVOR)
    t = _fn(t, "DexScreen_LoadMonPicInWindow", "    OwnLoadMonPicInWindow(species, DexScreen_GetDefaultPersonality(species), paletteOffset >> 4, windowId);\n")
    t = _swap(t, "s8 DexScreen_GetSetPokedexFlag(u16 nationalDexNo,", "static bool32 DexScreen_GetSetPokedexFlag(u16 nationalDexNo,", 1)
    # the entry page looks species up by number; here by species
    t = re.sub(r"\n    species = SpeciesToNationalPokedexNum\(species\);\n", "\n", t)
    t = t.replace("DexScreen_GetSetPokedexFlag(species, FLAG_GET_CAUGHT, FALSE)", "DexScreen_GetSetPokedexFlag(species, FLAG_GET_CAUGHT, TRUE)")
    t = t.replace("gPokedexEntries[speciesId]", "gSpeciesInfo[species]").replace("gPokedexEntries[species]", "gSpeciesInfo[species]")
    t = _swap(t, "    speciesId = SpeciesToNationalPokedexNum(species);\n", "", 1)
    t = _swap(t, "    u16 speciesId, species;\n", "    u16 species;\n", 1)
    t = _swap(t, "categoryStr[12]", "categoryStr[16]", 1)
    t = re.sub(r"#if REVISION == 0\n.*?#else\n(.*?)#endif\n", r"\1", t, count=1, flags=re.S)
    t = _swap(t, "(categoryName[index] != EOS) && (index < 11)", "categoryName[index] != EOS && index < 13", 1)
    t = _swap(t, "SpeciesToNationalPokedexNum(species)", "UpcOwnDexNumber(species)")
    t = t.replace("NationalPokedexNumToSpecies(", "OwnDexSpecies(")
    t = re.sub(r"gSpeciesNames\[((?:[^\[\]]|\[[^\]]*\])*)\]", r"GetSpeciesName(\1)", t)
    # GetSetPokedexFlag above is the expansion's: put back the one call this swap reached
    t = t.replace("    number = UpcOwnDexNumber(species);\n    return number != 0 && GetSetPokedexFlag", "    number = SpeciesToNationalPokedexNum(species);\n    return number != 0 && GetSetPokedexFlag")
    t = t.replace("KANTO_DEX_COUNT", "OWN_KANTO_COUNT").replace("NATIONAL_DEX_COUNT", "OWN_DEX_COUNT")
    t = t.replace(".label", ".name")
    t = re.sub(r"(listItems\[[^\]]*\])\.index\b", r"\1.id", t)
    t = t.replace("ListMenuAddCursorObjectInternal(&", "ListMenuAddCursorObjectInternal((struct CursorStruct *)&")
    t = t.replace("ListMenuInitInRect(template,", "ListMenuInitInRect((struct ListMenuTemplate *)template,")
    t = _swap(t, "ListMenu_LoadMonIconPalette(BG_PLTT_ID(10), species);", "LoadPalette(GetValidMonIconPalettePtr(species), BG_PLTT_ID(10), PLTT_SIZE_4BPP);", 1)
    t = re.sub(r"ListMenu_DrawMonIconGraphics\((.*?), species, DexScreen_GetDefaultPersonality\(species\), 0, 0\);",
               r"BlitBitmapToWindow(\1, GetMonIconPtr(species, DexScreen_GetDefaultPersonality(species)), 0, 0, 32, 32);", t, count=1)
    t = _swap(t, "CreateMonPicSprite_HandleDeoxys(species, SHINY_ODDS, DexScreen_GetDefaultPersonality(species), TRUE, 40, 104, 0, 0xFFFF)",
              "CreateMonPicSprite(species, FALSE, DexScreen_GetDefaultPersonality(species), TRUE, 40, 104, 0, TAG_NONE)", 1)
    t = _swap(t, "PlayerGenderToFrontTrainerPicId(gSaveBlock2Ptr->playerGender, TRUE), 1,", "PlayerGenderToFrontTrainerPicId(gSaveBlock2Ptr->playerGender), TRUE,", 1)
    if stats:
        a = t.index("    width = 10;\n    height = 6;\n")
        b = t.index("\n", t.index("BG_TILE_H_FLIP(31)", a)) + 1
        t = t[:a] + t[b:]
        a = t.index('    // Print "Size"\n')
        b = t.index('    // Print "Area"\n')
        t = t[:a] + "    if (monIsCaught)\n    {\n        FillWindowPixelBuffer(sPokedexScreenData->windowIds[9], PIXEL_FILL(0));\n        OwnDexPrintStats(sPokedexScreenData->windowIds[9], species);\n" \
            "        PutWindowTilemap(sPokedexScreenData->windowIds[9]);\n        CopyWindowToVram(sPokedexScreenData->windowIds[9], COPYWIN_GFX);\n    }\n\n" + t[b:]
        t = _swap(t, "AddWindow(&sWindowTemplate_AreaMap_Size)", "AddWindow(&sWindowTemplate_OwnStats)", 1)
        a = t.index("    // Show size comparison\n")
        b = t.index("    // Create the area markers\n")
        t = t[:a] + "    ResetAllPicSprites();\n    sPokedexScreenData->windowIds[14] = 0xff;\n    sPokedexScreenData->windowIds[15] = 0xff;\n\n" + t[b:]
        t = _swap(t, "u8 DexScreen_DrawMonAreaPage(void)\n{", STATS + "u8 DexScreen_DrawMonAreaPage(void)\n{", 1)
    # a species the habitat pages do not have goes straight to its entry
    t = _swap(t, "    DexScreen_LookUpCategoryBySpecies(species);\n", "    if (DexScreen_LookUpCategoryBySpecies(species))\n    {\n        sPokedexScreenData->pageSpecies[0] = species;\n"
              "        sPokedexScreenData->state = 20;\n    }\n", 1)
    t = _swap(t, "    case 11:\n        if (JOY_NEW(A_BUTTON | B_BUTTON))\n            sPokedexScreenData->state = 2;\n        break;\n",
              "    case 11:\n        if (JOY_NEW(A_BUTTON | B_BUTTON))\n            sPokedexScreenData->state = 1;\n        break;\n"
              "    case 20:\n        PutWindowTilemap(0);\n        PutWindowTilemap(1);\n        CopyBgTilemapBufferToVram(3);\n        CopyBgTilemapBufferToVram(2);\n"
              "        CopyBgTilemapBufferToVram(1);\n        CopyBgTilemapBufferToVram(0);\n        gPaletteFade.bufferTransferDisabled = FALSE;\n"
              "        BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_WHITEALPHA);\n        ShowBg(3);\n        ShowBg(2);\n        ShowBg(1);\n        ShowBg(0);\n"
              "        sPokedexScreenData->state = 7;\n        break;\n", 1)
    # the pages use a struct that is declared in the middle of the file
    t = _swap(t, "\nvoid VBlankCB(void)\n{", '\n#include "data/upc_own_pokedex_pages.h"\n\nvoid VBlankCB(void)\n{', 1)
    # names other files have too
    t = _swap(t, "void VBlankCB(void)", "static void OwnDexVBlankCB(void)", 1).replace("SetVBlankCallback(VBlankCB)", "SetVBlankCallback(OwnDexVBlankCB)")
    t = re.sub(r"^((?!static|return|else|struct|enum|extern|typedef|EWRAM)(?:void|u8|s8|bool8|int|bool32|u16) (?:\*)?\w+\([^;{}]*\)(?:;|\n\{))", r"static \1", t, flags=re.M)
    t = re.sub(r"^const (u\d+) (s\w+\[)", r"static const \1 \2", t, flags=re.M)
    return HEAD + enum.group(0) + "\n" + markers.replace("static const u16 sMarkerPal", "static s32 GetSpeciesPokedexAreaMarkers(u16 species, struct Subsprite * subsprites);\n\nstatic const u16 sMarkerPal", 1) \
        + "\n" + areas + "\n" + t.rstrip() + "\n" + TAIL


# ---------------------------------------------------------------------------------------------------------------- the hack's data

def _compare(hack: bytes, base: bytes, at: int, was: int) -> int | None:
    """The hack's number in a `cmp rX, #was` or `movs rX, #was` of the original at this place, when the instruction is still one."""
    b, h = int.from_bytes(base[at:at + 2], "little"), int.from_bytes(hack[at:at + 2], "little")
    if b & 0xFF != was or b >> 11 not in (4, 5) or h >> 11 != b >> 11:
        return None
    return h & 0xFF


def numbers(o, species) -> tuple[str, str]:
    """(src/data/upc_own_pokedex_data.h, src/data/upc_own_pokedex_pages.h): the numbers and the habitat pages, as the hack has them.
    `species` maps its ids to constants."""
    hack, base = o.hack, o.base
    at = o.symbols["sSpeciesToNationalPokedexNum"][0] - 0x08000000
    tab = o.follow(at + 0x08000000)
    fn = o.symbols["DexScreen_GetDexCount"][0] - 0x08000000
    kanto = 151
    for i in range(fn, fn + 0x60, 2):
        if base[i] == 150 and base[i + 1] >> 3 == 5 and (v := _compare(hack, base, i, 150)):
            kanto = v + 1
            break
    order: dict[int, str] = {}
    count = o.species_count
    for sid in range(1, count):
        n = struct.unpack_from("<H", hack, tab + 2 * (sid - 1))[0]
        c = species(sid)
        if c and c not in ("SPECIES_NONE", "SPECIES_EGG") and 0 < n <= 1300 and not c.startswith("SPECIES_OLD_UNOWN") and n not in order:
            order[n] = c
    last = max(order, default=0)
    # numbers nobody uses at the end would only make the list longer
    total = max(last, kanto)
    lines = ["// The hack's own Pokedex numbers and habitat pages (made by upc.own_pokedex)", f"#define OWN_KANTO_COUNT {kanto}", f"#define OWN_DEX_COUNT {total}", "",
             "static const u16 sOwnDexOrder[OWN_DEX_COUNT] =", "{"]
    lines += [f"    [{n} - 1] = {c}," for n, c in sorted(order.items())]
    lines += ["};", "", "static const u16 sOwnDexNumbers[NUM_SPECIES] =", "{"]
    seen: set[str] = set()
    for n, c in sorted(order.items()):
        if c not in seen:
            lines.append(f"    [{c}] = {n},")
            seen.add(c)
    lines.append("};")
    cats = o.follow(o.symbols["gDexCategories"][0])
    pages, body = [], []
    for k in range(9):
        p, n = struct.unpack_from("<IB", hack, cats + 8 * k)
        names = []
        for j in range(n):
            q, m = struct.unpack_from("<IB", hack, p - 0x08000000 + 8 * j)
            if not 0x08000000 <= q < 0x08000000 + len(hack) or m > 4:
                raise ValueError("the habitat pages cannot be read")
            mons = [c for i in range(m) if (c := species(struct.unpack_from("<H", hack, q - 0x08000000 + 2 * i)[0])) and c != "SPECIES_NONE"]
            pages.append(f"static const u16 sOwnDexPage_{k}_{j}[] = {{{', '.join(mons) or 'SPECIES_NONE'}}};")
            names.append(f"    {{sOwnDexPage_{k}_{j}, {len(mons)}}},")
        body += [f"static const struct PokedexCategoryPage sOwnDexPages_{k}[] =", "{", *names, "};", ""]
    cat = pages + [""] + body + ["static const struct { const struct PokedexCategoryPage *page; u8 count; } gDexCategories[] =", "{"]
    cat += [f"    {{sOwnDexPages_{k}, NELEMS(sOwnDexPages_{k})}}," for k in range(9)] + ["};"]
    return "\n".join(lines) + "\n", "\n".join(cat) + "\n"
