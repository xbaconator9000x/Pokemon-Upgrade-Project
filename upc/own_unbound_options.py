"""Unbound's Game Settings: three pages of settings (General, Battle, Audio) with a line about each, in its own look.

The port had FireRed's six settings; the rest could not be reached, and with them Skip Cutscenes, Puzzle Difficulty, Save Prompts, Quick HMs and
the battle difficulty, which the scripts and the trainers' teams do ask for. The words, choices, themes and pictures come out of the ROM; where each
setting is kept (variables and flags) is Unbound's, so a converted save keeps its settings. What they do outside this screen is in
unbound_settings. (L has more choices in the ROM's list than the hack offers.)"""
from __future__ import annotations

import re
import struct
from pathlib import Path

HOOK = 0x088388, bytes.fromhex("0048004781dbeb09")
GENERAL, AUDIO, BATTLE = 0x1FB3788, 0x1FB3800, 0x1FB3930        # rows of name, choices, description
TITLES = (0x1F4DB6A, 0x1F4DB88, 0x1F4DB7A)
WARNING, WARNING_NEW, SAVE, CHOICES, DONE, NONE, PUZZLE = 0x1F4E26F, 0x1F4E328, 0x1F4E4E2, 0x1F4E230, 0x1F4E214, 0x1F4DA6C, 0x1F4E3CB
THEMES = {"Map": (0x1FB3CC4, 8, 96), "Wild": (0x1FB3B74, 12, 28), "Trainer": (0x1FB3A7C, 8, 31)}
PICTURES = {"tiles": 0x1FC2E2C, "map": 0x1FC2F90, "pal": 0x1FC3088, "arrow": 0x1FC30AC, "arrow_pal": 0x1FC30C8}
# page, row in the ROM's table, how many choices to offer (0: all it has), kind, number. The kinds are the C code's.
SETTINGS = [
    (0, 0, 4, "RBUTTON", 0x506D), (0, 1, 2, "LBUTTON", 0), (0, 2, 2, "FLAG", 0x901), (0, 3, 3, "VAR", 0x5045), (0, 4, 2, "NOTFLAG", 0x16E3), (0, 5, 4, "VAR", 0x50E4), (0, 6, 2, "FLAG", 0x902),
    (0, 7, 0, "FRAME", 0),
    (1, 0, 2, "SCENE", 0), (1, 1, 3, "STYLE", 0x9F1), (1, 2, 4, "DIFFICULTY", 0x50DF), (1, 3, 4, "VAR", 0x50E6), (1, 4, 3, "EXP", 0x9F2), (1, 5, 2, "VAR", 0x50E3), (1, 6, 2, "FLAG", 0x16EB),
    (1, 7, 3, "LASTBALL", 0x1704), (1, 8, 2, "FLAG", 0x903), (1, 9, 2, "FLAG", 0x2F6), (1, 10, 2, "FLAG", 0x1705), (1, 11, 3, "VAR", 0x50E5),
    (2, 0, 0, "MAP_THEME", 0x506E), (2, 1, 0, "WILD_THEME", 0x506F), (2, 2, 0, "TRAINER_THEME", 0x5070), (2, 3, 3, "QUALITY", 0x50E2), (2, 4, 2, "SOUND", 0), (2, 5, 2, "FLAG", 0x904), (2, 6, 2, "FLAG", 0x905),
    (2, 7, 2, "FLAG", 0x1703),
]

CODE = r"""// Unbound's Game Settings, put over the expansion's option menu by upc.own_unbound_options
#include "global.h"
#include "bg.h"
#include "decompress.h"
#include "event_data.h"
#include "gpu_regs.h"
#include "help_system.h"
#include "international_string_util.h"
#include "m4a.h"
#include "main.h"
#include "malloc.h"
#include "menu.h"
#include "menu_helpers.h"
#include "option_menu.h"
#include "overworld.h"
#include "palette.h"
#include "pokedex.h"
#include "scanline_effect.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "strings.h"
#include "task.h"
#include "text.h"
#include "text_window.h"
#include "window.h"
#include "gba/m4a_internal.h"
#include "constants/rgb.h"
#include "constants/songs.h"

#define ROWS 6
#define ROW_HEIGHT 14
#define PAGES 3
#define SHOWN_FONT @FONT@

enum { KIND_DONE, KIND_VAR, KIND_FLAG, KIND_NOTFLAG, KIND_RBUTTON, KIND_LBUTTON, KIND_FRAME, KIND_SCENE, KIND_STYLE, KIND_DIFFICULTY, KIND_EXP, KIND_LASTBALL, KIND_QUALITY, KIND_SOUND, KIND_MAP_THEME, KIND_WILD_THEME, KIND_TRAINER_THEME };
enum { WIN_MESSAGE, WIN_CHOICE, WIN_TITLE, WIN_ABOUT, WIN_NAMES, WIN_VALUES };
enum { TAG_DOT = 0x2710, TAG_SCROLL, TAG_SIDES };

struct Setting
{
    const u8 *name;
    const u8 *about;
    const u8 *const *choices;
    u8 page;
    u8 kind;
    u16 count;
    u16 id;
};

struct Theme
{
    const u8 *name;
    u16 number;      // the hack's own number for the song, which its variable keeps
    u16 song;
    u16 flag;        // 0: there from the start
    const u16 *species;     // or once one of these was caught
};

@SONGS@

@DATA@

struct SettingsMenu
{
    u16 value[ARRAY_COUNT(sSettings)];
    u16 was[ARRAY_COUNT(sSettings)];
    u8 list[ARRAY_COUNT(sSettings) + 1];
    u8 count;
    u8 page;
    u8 cursor;
    u8 top;
    u8 state;
    u8 dots[PAGES];
    u8 sideArrows;
    u16 both;               // what the arrows beside a choice look at: they always show
    u16 scroll;
    u8 scrollArrows;
    u16 tilemap[0x400];
};

static EWRAM_DATA struct SettingsMenu *sMenu = NULL;

static const u32 sTiles[] = INCBIN_U32("@DIR@/tiles.4bpp.lz");
static const u32 sMap[] = INCBIN_U32("@DIR@/map.bin.lz");
static const u16 sPal[] = INCBIN_U16("@DIR@/pal.gbapal");
static const u8 sDotGfx[] = INCBIN_U8("@DIR@/dots.4bpp");
static const u16 sDotPal[] = INCBIN_U16("@DIR@/dots.gbapal");

static const u8 sSaveOrder[] = {0, 1, 2};
static const u8 sColourName[] = {0, 1, 2};
static const u8 sColourValue[] = {0, 9, 8};
static const u8 sColourTitle[] = {0, 5, 4};
static const u8 sColourAbout[] = {1, 2, 3};

static const struct BgTemplate sBgs[] =
{
    { .bg = 0, .charBaseIndex = 0, .mapBaseIndex = 30, .priority = 0 },
    { .bg = 1, .charBaseIndex = 1, .mapBaseIndex = 28, .priority = 1 },
    { .bg = 2, .charBaseIndex = 1, .mapBaseIndex = 27, .priority = 2 },
    { .bg = 3, .charBaseIndex = 3, .mapBaseIndex = 26, .priority = 3 },
};

static const struct WindowTemplate sWindows[] =
{
    [WIN_MESSAGE] = { .bg = 0, .tilemapLeft = 1, .tilemapTop = 15, .width = 28, .height = 4, .paletteNum = 15, .baseBlock = 0x01 },
    [WIN_CHOICE]  = { .bg = 0, .tilemapLeft = 19, .tilemapTop = 7, .width = 8, .height = 6, .paletteNum = 14, .baseBlock = 0xB4 },
    [WIN_TITLE]   = { .bg = 2, .tilemapLeft = 9, .tilemapTop = 0, .width = 12, .height = 3, .paletteNum = 15, .baseBlock = 0x01 },
    [WIN_ABOUT]   = { .bg = 1, .tilemapLeft = 1, .tilemapTop = 17, .width = 28, .height = 2, .paletteNum = 14, .baseBlock = 0x221 },
    [WIN_NAMES]   = { .bg = 2, .tilemapLeft = 1, .tilemapTop = 5, .width = 13, .height = 12, .paletteNum = 15, .baseBlock = 0x25 },
    [WIN_VALUES]  = { .bg = 2, .tilemapLeft = 15, .tilemapTop = 5, .width = 15, .height = 12, .paletteNum = 15, .baseBlock = 0xC1 },
    DUMMY_WIN_TEMPLATE
};

static const struct OamData sOam_Dot = { .shape = SPRITE_SHAPE(8x8), .size = SPRITE_SIZE(8x8), .priority = 1 };
static const struct SpriteSheet sSheet_Dot = { sDotGfx, sizeof(sDotGfx), TAG_DOT };
static const struct SpritePalette sPalette_Dot = { sDotPal, TAG_DOT };
static const struct SpriteTemplate sTemplate_Dot = { TAG_DOT, TAG_DOT, &sOam_Dot, gDummySpriteAnimTable, NULL, gDummySpriteAffineAnimTable, SpriteCallbackDummy };

static void CB2_Load(void);
static void CB2_Run(void);
static void Task_Input(u8 taskId);
static void Task_Leave(u8 taskId);
static void Task_Ask(u8 taskId);

static bool32 ThemeKnown(const struct Theme *theme)
{
    u32 i;

    if (theme->number != 0 && theme->song == 0)
        return FALSE;
    if (theme->species != NULL)
    {
        for (i = 0; theme->species[i] != SPECIES_NONE; i++)
            if (GetSetPokedexFlag(SpeciesToNationalPokedexNum(theme->species[i]), FLAG_GET_CAUGHT))
                return TRUE;
        return FALSE;
    }
    return theme->flag == 0 || FlagGet(theme->flag);
}

static const struct Theme *Themes(u32 kind)
{
    return kind == KIND_MAP_THEME ? sMapThemes : kind == KIND_WILD_THEME ? sWildThemes : sTrainerThemes;
}

static u32 ReadSetting(const struct Setting *s)
{
    u32 v = 0, i;

    switch (s->kind)
    {
    case KIND_VAR:
    case KIND_RBUTTON:
        v = VarGet(s->id);
        break;
    case KIND_FLAG:
        v = FlagGet(s->id);
        break;
    case KIND_NOTFLAG:
        v = !FlagGet(s->id);
        break;
    case KIND_LBUTTON:
        v = gSaveBlock2Ptr->optionsButtonMode == OPTIONS_BUTTON_MODE_L_EQUALS_A;
        break;
    case KIND_FRAME:
        v = gSaveBlock2Ptr->optionsWindowFrameType;
        break;
    case KIND_SCENE:
        v = gSaveBlock2Ptr->optionsBattleSceneOff;
        break;
    case KIND_STYLE:
        v = FlagGet(s->id) ? 2 : gSaveBlock2Ptr->optionsBattleStyle;
        break;
    case KIND_SOUND:
        v = gSaveBlock2Ptr->optionsSound;
        break;
    case KIND_QUALITY:               // here Medium is 0
    case KIND_DIFFICULTY:            // the variable has 0 for Difficult, which the game calls normal, and 1 for Vanilla
        v = VarGet(s->id);
        v = v == 0 ? 1 : v == 1 ? 0 : v;
        break;
    case KIND_EXP:
        v = FlagGet(s->id) ? 1 + FlagGet(0x16E0) : 0;
        break;
    case KIND_LASTBALL:
        v = FlagGet(s->id) ? 1 + FlagGet(0x8D7) : 0;
        break;
    case KIND_MAP_THEME:
        v = VarGet(s->id);
        break;
    case KIND_WILD_THEME:
    case KIND_TRAINER_THEME:
        for (i = 0; i < s->count; i++)
            if (Themes(s->kind)[i].number == VarGet(s->id))
                v = i;
        break;
    }
    return v < s->count ? v : 0;
}

static void SetFlag(u32 flag, bool32 on)
{
    if (on)
        FlagSet(flag);
    else
        FlagClear(flag);
}

static void WriteSetting(const struct Setting *s, u32 v)
{
    switch (s->kind)
    {
    case KIND_VAR:
    case KIND_RBUTTON:
    case KIND_MAP_THEME:
        VarSet(s->id, v);
        break;
    case KIND_FLAG:
        SetFlag(s->id, v);
        break;
    case KIND_NOTFLAG:
        SetFlag(s->id, !v);
        break;
    case KIND_LBUTTON:
        gSaveBlock2Ptr->optionsButtonMode = v ? OPTIONS_BUTTON_MODE_L_EQUALS_A : OPTIONS_BUTTON_MODE_LR;
        break;
    case KIND_FRAME:
        gSaveBlock2Ptr->optionsWindowFrameType = v;
        break;
    case KIND_SCENE:
        gSaveBlock2Ptr->optionsBattleSceneOff = v;
        break;
    case KIND_STYLE:
        gSaveBlock2Ptr->optionsBattleStyle = v & 1;
        SetFlag(s->id, v == 2);
        break;
    case KIND_SOUND:
        gSaveBlock2Ptr->optionsSound = v;
        break;
    case KIND_QUALITY:
        VarSet(s->id, v == 0 ? 1 : v == 1 ? 0 : v);
        break;
    case KIND_DIFFICULTY:
        VarSet(s->id, v == 0 ? 1 : v == 1 ? 0 : v);
        FlagSet(0x16DC);                 // it was not one difficulty all the way
        if (v > 2 && !FlagGet(0x16DB))   // Insane has no Semi-Shift
            FlagClear(0x9F1);
        break;
    case KIND_EXP:
        SetFlag(s->id, v != 0);
        SetFlag(0x16E0, v == 2);
        break;
    case KIND_LASTBALL:
        SetFlag(s->id, v != 0);
        SetFlag(0x8D7, v == 2);
        break;
    case KIND_WILD_THEME:
    case KIND_TRAINER_THEME:
        VarSet(s->id, Themes(s->kind)[v].number);
        break;
    }
}

static const u8 *ValueText(u32 which)
{
    const struct Setting *s = &sSettings[which];
    u32 v = sMenu->value[which];

    switch (s->kind)
    {
    case KIND_FRAME:
        StringCopy(gStringVar1, s->name);
        StringAppend(gStringVar1, sText_Space);
        ConvertIntToDecimalStringN(gStringVar2, v + 1, STR_CONV_MODE_LEFT_ALIGN, 2);
        return StringAppend(gStringVar1, gStringVar2), gStringVar1;
    case KIND_RBUTTON:
        if (v == 0 && !FlagGet(DN_FLAG_DEXNAV_GET))
            return sText_None;
        break;
    case KIND_MAP_THEME:
    case KIND_WILD_THEME:
    case KIND_TRAINER_THEME:
        return Themes(s->kind)[v].name;
    }
    return s->choices[v];
}

static bool32 DifficultyIsFree(void)    // the game was won, or finished once before
{
    return FlagGet(FLAG_SYS_GAME_CLEAR) || FlagGet(0x16DB);
}

static u32 CountChoices(const struct Setting *s)
{
    if (s->kind == KIND_DIFFICULTY && !DifficultyIsFree())      // until then nothing above Difficult can be gone back to
    {
        if (FlagGet(0x16E4))
            return VarGet(s->id) == 3 ? 4 : 1;
        return VarGet(s->id) > 1 ? VarGet(s->id) + 1 : 2;
    }
    return s->count;
}

static void Switch(u32 which, s32 by)
{
    const struct Setting *s = &sSettings[which];
    u32 v = sMenu->value[which], count = CountChoices(s);

    do
        v = (v + count + by) % count;
    while (s->kind >= KIND_MAP_THEME && !ThemeKnown(&Themes(s->kind)[v]));
    sMenu->value[which] = v;
}

static void PrintTitle(void)
{
    u32 i;

    FillWindowPixelBuffer(WIN_TITLE, PIXEL_FILL(0));
    AddTextPrinterParameterized3(WIN_TITLE, SHOWN_FONT, GetStringCenterAlignXOffset(SHOWN_FONT, sTitles[sMenu->page], 96), 4, sColourTitle, TEXT_SKIP_DRAW, sTitles[sMenu->page]);
    for (i = 0; i < PAGES; i++)
        gSprites[sMenu->dots[i]].oam.tileNum = GetSpriteTileStartByTag(TAG_DOT) + (i == sMenu->page);
    CopyWindowToVram(WIN_TITLE, COPYWIN_GFX);
}

static void PrintAbout(void)
{
    u32 at = sMenu->list[sMenu->cursor];

    FillWindowPixelBuffer(WIN_ABOUT, PIXEL_FILL(1));
    AddTextPrinterParameterized3(WIN_ABOUT, SHOWN_FONT, 1, 1, sColourAbout, TEXT_SKIP_DRAW, sMenu->cursor + 1 == sMenu->count ? sText_AboutDone : sSettings[at].about);
    CopyWindowToVram(WIN_ABOUT, COPYWIN_GFX);
}

static void PrintRow(u32 row)
{
    u32 i = sMenu->top + row, y = 2 + ROW_HEIGHT * row, x = 8;
    bool32 here = i == sMenu->cursor;
    const u8 *text;

    if (i >= sMenu->count)
        return;
    if (here)
        AddTextPrinterParameterized3(WIN_NAMES, SHOWN_FONT, 2, y, sColourName, TEXT_SKIP_DRAW, gText_SelectorArrow2);
    if (i + 1 == sMenu->count)
    {
        AddTextPrinterParameterized3(WIN_NAMES, SHOWN_FONT, 10, y, sColourName, TEXT_SKIP_DRAW, sText_Done);
        return;
    }
    AddTextPrinterParameterized3(WIN_NAMES, SHOWN_FONT, 10, y, sColourName, TEXT_SKIP_DRAW, sSettings[sMenu->list[i]].name);
    text = ValueText(sMenu->list[i]);
    AddTextPrinterParameterized3(WIN_VALUES, GetFontIdToFit(text, SHOWN_FONT, 0, 104), x, y, sColourValue, TEXT_SKIP_DRAW, text);
    if (here)
    {
        u32 end = min(GetStringWidth(GetFontIdToFit(text, SHOWN_FONT, 0, 104), text, 0), 104);

        sMenu->both = 1;
        sMenu->sideArrows = AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_LEFT, 5 * 8 + y + 7, 15 * 8, 15 * 8 + x + end + 8, 2, TAG_SIDES, TAG_SIDES, &sMenu->both);
    }
}

static void RemoveSideArrows(void)
{
    if (sMenu->sideArrows != TASK_NONE)
        RemoveScrollIndicatorArrowPair(sMenu->sideArrows);
    sMenu->sideArrows = TASK_NONE;
}

static void PrintRows(void)
{
    u32 i;

    RemoveSideArrows();
    FillWindowPixelBuffer(WIN_NAMES, PIXEL_FILL(0));
    FillWindowPixelBuffer(WIN_VALUES, PIXEL_FILL(0));
    for (i = 0; i < ROWS; i++)
        PrintRow(i);
    CopyWindowToVram(WIN_NAMES, COPYWIN_GFX);
    CopyWindowToVram(WIN_VALUES, COPYWIN_GFX);
    PrintAbout();
}

static void RemoveScrollArrows(void)
{
    if (sMenu->scrollArrows != TASK_NONE)
        RemoveScrollIndicatorArrowPair(sMenu->scrollArrows);
    sMenu->scrollArrows = TASK_NONE;
}

static void OpenPage(u32 page)
{
    u32 i;

    sMenu->page = page;
    sMenu->count = sMenu->cursor = sMenu->top = sMenu->scroll = 0;
    for (i = 0; i < ARRAY_COUNT(sSettings); i++)
        if (sSettings[i].page == page)
            sMenu->list[sMenu->count++] = i;
    sMenu->count++;                    // Confirm
    RemoveScrollArrows();
    if (sMenu->count > ROWS)
        sMenu->scrollArrows = AddScrollIndicatorArrowPairParameterized(SCROLL_ARROW_UP, 64, 38, 130, sMenu->count - ROWS, TAG_SCROLL, TAG_SCROLL, &sMenu->scroll);
    PrintTitle();
    PrintRows();
}

static void MoveRow(s32 by)
{
    sMenu->cursor = (sMenu->cursor + sMenu->count + by) % sMenu->count;
    if (sMenu->cursor < sMenu->top)
        sMenu->top = sMenu->cursor;
    else if (sMenu->cursor >= sMenu->top + ROWS)
        sMenu->top = sMenu->cursor - ROWS + 1;
    sMenu->scroll = sMenu->top;
    PlaySE(SE_SELECT);
    PrintRows();
}

void CB2_InitOptionMenu(void)
{
    u32 i;

    if (gMain.savedCallback == NULL)
        gMain.savedCallback = CB2_ReturnToFieldWithOpenMenu;
    sMenu = AllocZeroed(sizeof(*sMenu));
    sMenu->scrollArrows = sMenu->sideArrows = TASK_NONE;
    for (i = 0; i < ARRAY_COUNT(sSettings); i++)
        sMenu->value[i] = sMenu->was[i] = ReadSetting(&sSettings[i]);
    SetHelpContext(HELPCONTEXT_OPTIONS);
    gMain.state = 0;
    SetMainCallback2(CB2_Load);
}

static void VBlankCB_Settings(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void CB2_Load(void)
{
    u32 i;

    switch (gMain.state)
    {
    case 0:
        SetVBlankCallback(NULL);
        SetHBlankCallback(NULL);
        ResetVramOamAndBgCntRegs();
        SetGpuReg(REG_OFFSET_DISPCNT, 0);
        ResetTasks();
        ResetPaletteFade();
        ScanlineEffect_Stop();
        ResetSpriteData();
        FreeAllSpritePalettes();
        break;
    case 1:
        ResetBgsAndClearDma3BusyFlags(0);
        InitBgsFromTemplates(0, sBgs, ARRAY_COUNT(sBgs));
        SetBgTilemapBuffer(3, sMenu->tilemap);
        for (i = 0; i < 4; i++)
        {
            ChangeBgX(i, 0, BG_COORD_SET);
            ChangeBgY(i, 0, BG_COORD_SET);
        }
        InitWindows(sWindows);
        DeactivateAllTextPrinters();
        DecompressDataWithHeaderVram(sTiles, (void *)BG_CHAR_ADDR(3));
        DecompressDataWithHeaderWram(sMap, sMenu->tilemap);
        CopyBgTilemapBufferToVram(3);
        break;
    case 2:
        LoadPalette(sPal, BG_PLTT_ID(0), PLTT_SIZE_4BPP);
        LoadPalette(GetTextWindowPalette(2), BG_PLTT_ID(15), PLTT_SIZE_4BPP);
        LoadPalette(sTextPal, BG_PLTT_ID(15), PLTT_SIZE_4BPP);
        LoadPalette(GetTextWindowPalette(0), BG_PLTT_ID(14), PLTT_SIZE_4BPP);
        LoadMessageBoxGfx(WIN_MESSAGE, 0x90, BG_PLTT_ID(13));
        LoadUserWindowBorderGfx(WIN_MESSAGE, 0xA8, BG_PLTT_ID(12));
        LoadSpriteSheet(&sSheet_Dot);
        LoadSpritePalette(&sPalette_Dot);
        for (i = 0; i < PAGES; i++)
            sMenu->dots[i] = CreateSprite(&sTemplate_Dot, 110 + 12 * i, 25, 0);
        LoadUserWindowBorderGfxOnBg(1, 0x259, BG_PLTT_ID(12));
        break;
    case 3:
        PutWindowTilemap(WIN_TITLE);
        DrawStdFrameWithCustomTileAndPalette(WIN_ABOUT, FALSE, 0x259, 12);
        PutWindowTilemap(WIN_NAMES);
        PutWindowTilemap(WIN_VALUES);
        OpenPage(0);
        CopyBgTilemapBufferToVram(1);
        CopyBgTilemapBufferToVram(2);
        break;
    default:
        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_MODE_0 | DISPCNT_OBJ_1D_MAP | DISPCNT_OBJ_ON);
        for (i = 0; i < 4; i++)
            ShowBg(i);
        BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
        CreateTask(Task_Input, 0);
        SetVBlankCallback(VBlankCB_Settings);
        SetMainCallback2(CB2_Run);
        return;
    }
    gMain.state++;
}

static void CB2_Run(void)
{
    RunTasks();
    RunTextPrinters();
    AnimateSprites();
    BuildOamBuffer();
    DoScheduledBgTilemapCopiesToVram();
    UpdatePaletteFade();
}

static void StartLeaving(u8 taskId)
{
    BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);
    gTasks[taskId].func = Task_Leave;
}

static bool32 Changed(void)
{
    return memcmp(sMenu->value, sMenu->was, sizeof(sMenu->value)) != 0;
}

static void SaveSettings(void)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sSettings); i++)
        if (sMenu->value[i] != sMenu->was[i])
            WriteSetting(&sSettings[i], sMenu->value[i]);
    SetPokemonCryStereo(gSaveBlock2Ptr->optionsSound);
    if (FlagGet(0x905))
        m4aMPlayStop(&gMPlayInfo_BGM);
    else
        m4aMPlayContinue(&gMPlayInfo_BGM);
}

enum { ASK_SAVE, ASK_WARNING, ASK_NOTE };

static void Ask(u8 taskId, const u8 *text, u32 what)
{
    RemoveSideArrows();
    RemoveScrollArrows();
    sMenu->state = 0;
    gTasks[taskId].data[0] = what;
    gTasks[taskId].func = Task_Ask;
    if (what == ASK_SAVE)
    {
        FillWindowPixelBuffer(WIN_ABOUT, PIXEL_FILL(1));
        StringExpandPlaceholders(gStringVar4, text);
        AddTextPrinterParameterized3(WIN_ABOUT, SHOWN_FONT, 1, 1, sColourAbout, TEXT_SKIP_DRAW, gStringVar4);
        CopyWindowToVram(WIN_ABOUT, COPYWIN_GFX);
        return;
    }
    DrawDialogFrameWithCustomTileAndPalette(WIN_MESSAGE, FALSE, 0x90, 13);
    StringExpandPlaceholders(gStringVar4, text);
    AddTextPrinterParameterized2(WIN_MESSAGE, FONT_NORMAL, gStringVar4, GetPlayerTextSpeedDelay(), NULL, TEXT_COLOR_DARK_GRAY, TEXT_COLOR_WHITE, TEXT_COLOR_LIGHT_GRAY);
    gTextFlags.canABSpeedUpPrint = TRUE;
    CopyWindowToVram(WIN_MESSAGE, COPYWIN_FULL);
}

static u32 Position(u32 kind)
{
    u32 i;

    for (i = 0; sSettings[i].kind != kind; i++)
        ;
    return i;
}

static void Confirm(u8 taskId, u32 asked)
{
    u32 hard = Position(KIND_DIFFICULTY), puzzle = Position(KIND_NOTFLAG);

    if (asked < ASK_WARNING && sMenu->value[hard] < sMenu->was[hard] && sMenu->was[hard] > 1 && !DifficultyIsFree())
    {
        Ask(taskId, FlagGet(0x16E4) ? sText_WarningNew : sText_Warning, ASK_WARNING);
    }
    else if (asked < ASK_NOTE && sMenu->value[puzzle] != sMenu->was[puzzle])
    {
        Ask(taskId, sText_Puzzle, ASK_NOTE);
    }
    else
    {
        SaveSettings();
        StartLeaving(taskId);
    }
}

static void Task_Ask(u8 taskId)
{
    static const struct WindowTemplate sYesNo = { .bg = 0, .tilemapLeft = 23, .tilemapTop = 9, .width = 6, .height = 4, .paletteNum = 14, .baseBlock = 0x71 };
    u32 what = gTasks[taskId].data[0];
    s32 answer;

    if (sMenu->state == 0)
    {
        if (what == ASK_SAVE)
        {
            DrawStdFrameWithCustomTileAndPalette(WIN_CHOICE, FALSE, 0xA8, 12);
            PrintMenuActionTexts(WIN_CHOICE, SHOWN_FONT, 8, 2, 0, ROW_HEIGHT, ARRAY_COUNT(sSaveChoices), sSaveChoices, sSaveOrder);
            InitMenuNormal(WIN_CHOICE, SHOWN_FONT, 0, 2, ROW_HEIGHT, ARRAY_COUNT(sSaveChoices), 0);
            CopyWindowToVram(WIN_CHOICE, COPYWIN_FULL);
        }
        else if (IsTextPrinterActiveOnWindow(WIN_MESSAGE))
        {
            return;
        }
        else if (what == ASK_WARNING)
        {
            CreateYesNoMenu(&sYesNo, 0xA8, 12, 1);
        }
        sMenu->state++;
        return;
    }
    if (what == ASK_NOTE)
    {
        if (JOY_NEW(A_BUTTON | B_BUTTON))
            Confirm(taskId, ASK_NOTE);
        return;
    }
    answer = what == ASK_SAVE ? Menu_ProcessInputNoWrap() : Menu_ProcessInputNoWrapClearOnChoose();
    if (answer == MENU_NOTHING_CHOSEN)
        return;
    if (what == ASK_SAVE)
        ClearStdWindowAndFrameToTransparent(WIN_CHOICE, TRUE);
    else
        ClearDialogWindowAndFrame(WIN_MESSAGE, TRUE);
    if (answer == 0)
    {
        Confirm(taskId, what);
    }
    else if (what == ASK_SAVE && answer == 1)
    {
        StartLeaving(taskId);
    }
    else
    {
        OpenPage(sMenu->page);
        gTasks[taskId].func = Task_Input;
    }
}

static void Task_Input(u8 taskId)
{
    u32 which = sMenu->list[sMenu->cursor];

    if (gPaletteFade.active || MenuHelpers_IsLinkActive() == TRUE)
        return;
    if (JOY_REPEAT(DPAD_UP))
    {
        MoveRow(-1);
    }
    else if (JOY_REPEAT(DPAD_DOWN))
    {
        MoveRow(1);
    }
    else if (JOY_REPEAT(DPAD_LEFT | DPAD_RIGHT) && sMenu->cursor + 1 != sMenu->count)
    {
        Switch(which, JOY_REPEAT(DPAD_LEFT) ? -1 : 1);
        PlaySE(SE_SELECT);
        if (sSettings[which].kind == KIND_FRAME)
            LoadBgTiles(1, GetWindowFrameTilesPal(sMenu->value[which])->tiles, 0x120, 0x259), LoadPalette(GetWindowFrameTilesPal(sMenu->value[which])->pal, BG_PLTT_ID(12), PLTT_SIZE_4BPP);
        PrintRows();
    }
    else if (JOY_NEW(L_BUTTON | R_BUTTON))
    {
        PlaySE(SE_SELECT);
        OpenPage((sMenu->page + (JOY_NEW(R_BUTTON) ? 1 : PAGES - 1)) % PAGES);
    }
    else if (JOY_NEW(A_BUTTON) && sMenu->cursor + 1 == sMenu->count)
    {
        PlaySE(SE_SELECT);
        Confirm(taskId, ASK_SAVE);
    }
    else if (JOY_NEW(B_BUTTON))
    {
        PlaySE(SE_SELECT);
        if (Changed())
            Ask(taskId, sText_Save, ASK_SAVE);
        else
            StartLeaving(taskId);
    }
}

static void Task_Leave(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    RemoveSideArrows();
    RemoveScrollArrows();
    DestroyTask(taskId);
    FreeAllWindowBuffers();
    FREE_AND_SET_NULL(sMenu);
    SetMainCallback2(gMain.savedCallback);
}

// what the engine asks for ------------------------------------------------------------------------------------------------------

static u32 ChosenSong(const struct Theme *themes, u32 count, u32 number)
{
    u32 i;

    if (number == 0)
        return 0;
    for (i = 1; i < count; i++)
        if (themes[i].number == number)
            return themes[i].song;
    return 0;
}

u32 UpcSettings_WildSong(void)
{
    return ChosenSong(sWildThemes, ARRAY_COUNT(sWildThemes), VarGet(0x506F));
}

u32 UpcSettings_TrainerSong(void)
{
    return ChosenSong(sTrainerThemes, ARRAY_COUNT(sTrainerThemes), VarGet(0x5070));
}

u32 UpcSettings_MapSong(void)
{
    u32 which = VarGet(0x506E);

    return which < ARRAY_COUNT(sMapThemes) ? sMapThemes[which].song : 0;
}

bool32 UpcSettings_RideMusic(void)      // a chosen theme goes on playing on the bike and the water
{
    return !FlagGet(0x1703) && UpcSettings_MapSong() == 0;
}
"""


def _text(d: bytes, p: int) -> str:
    from .own_menus import decode
    r = d[p & 0x1FFFFFF:(p & 0x1FFFFFF) + 400]
    s = decode(r) if 0xFF in r else None
    if not s:
        raise ValueError(f"Unbound's settings: no text at {p:#x}")
    return s


def data(d: bytes, species: dict[int, str]) -> tuple[str, dict]:
    """The C tables, and the songs they name."""
    from .export_rules import _song_expr, _song_guards
    from .own_menus import _esc, decode
    w = lambda o: struct.unpack_from("<I", d, o)[0]
    songs: dict = {}
    said = lambda name, s: f'static const u8 {name}[] = _("{_esc(s)}");\n'
    out = [said("sText_None", _text(d, NONE)), said("sText_AboutDone", _text(d, DONE)), said("sText_Warning", _text(d, WARNING)), said("sText_WarningNew", _text(d, WARNING_NEW)), said("sText_Puzzle", _text(d, PUZZLE).replace("{PAUSE_UNTIL_PRESS}", "")), said("sText_Save", _text(d, SAVE)),
           said("sText_Done", "Confirm"), "static const struct MenuAction sSaveChoices[] = {" + ", ".join(f'{{COMPOUND_STRING("{_esc(c)}"), {{NULL}}}}' for c in decode(d[CHOICES:CHOICES + 40]).split("\\n")) + "};\n", said("sText_Space", " "),
           "static const u8 *const sTitles[PAGES] = {" + ", ".join(f'COMPOUND_STRING("{_esc(_text(d, t))}")' for t in TITLES) + "};\n",
           "static const u16 sTextPal[] = {" + ", ".join(f"{c:#06x}" for c in TEXT_PAL) + "};\n"]
    for name, (at, size, most) in THEMES.items():
        rows = []
        for i in range(most):
            p = w(at + size * i)
            if p >> 24 not in (8, 9) or not d[p & 0x1FFFFFF:(p & 0x1FFFFFF) + 1]:
                break
            try:
                label = _text(d, p)
            except ValueError:
                break
            if i and re.search("[\u3040-\u30ff]", label):
                break
            v = w(at + size * i + 4)
            number, flag, some = v & 0xFFFF, v >> 16, "NULL"
            if name == "Wild":
                x = w(at + size * i + 8)
                flag = 0
                if x >> 24 in (8, 9):
                    ids, o = [], x & 0x1FFFFFF
                    while (s := struct.unpack_from("<H", d, o)[0]) != 0xFEFE and len(ids) < 40:
                        ids.append(s)
                        o += 2
                elif x and x < 0x600 and x in species:
                    ids = [x]
                else:
                    ids, flag = [], x
                names = [species[s] for s in ids if s in species]
                if names:
                    some = "(const u16[]){" + ", ".join([*names, "SPECIES_NONE"]) + "}"
            macro = "0"
            if number:
                macro, cands = _song_expr(number)
                songs[number] = cands
            rows.append(f'    {{COMPOUND_STRING("{_esc(label)}"), {number:#x}, {macro}, {flag:#x}, {some}}},\n')
        out.append(f"static const struct Theme s{name}Themes[] =\n{{\n" + "".join(rows) + "};\n")
    starts = (GENERAL, BATTLE, AUDIO)
    rows, lists = [], []
    for k, (page, row, count, kind, number) in enumerate(SETTINGS):
        n, c, a = (w(starts[page] + 12 * row + 4 * j) for j in range(3))
        choices = "NULL"
        size = str(count)
        if kind == "LBUTTON":
            lists.append(f'static const u8 *const sChoices{k}[] = {{COMPOUND_STRING("{_esc(_text(d, w(c & 0x1FFFFFF)))}"), COMPOUND_STRING("{_esc(_text(d, w((c & 0x1FFFFFF) + 4)))}")}};\n')
            choices = f"sChoices{k}"
        elif count:
            lists.append(f"static const u8 *const sChoices{k}[] = {{" + ", ".join(f'COMPOUND_STRING("{_esc(_text(d, w((c & 0x1FFFFFF) + 4 * j)))}")' for j in range(count)) + "};\n")
            choices = f"sChoices{k}"
        elif kind == "FRAME":
            size = "10"
        else:
            size = f"ARRAY_COUNT(s{kind.split('_')[0].capitalize()}Themes)"
        rows.append(f'    {{COMPOUND_STRING("{_esc(_text(d, n))}"), COMPOUND_STRING("{_esc(_text(d, a))}"), {choices}, {page}, KIND_{kind}, {size}, {number:#x}}},\n')
    out += lists + ["static const struct Setting sSettings[] =\n{\n" + "".join(rows) + "};\n"]
    return "".join(out), _song_guards(songs)


# the colours of the words on this screen (read off the running game): white, and light blue for what is chosen
TEXT_PAL = [((b >> 3) << 10) | ((g >> 3) << 5) | (r >> 3) for r, g, b in ((248, 248, 248), (248, 248, 248), (96, 96, 96), (208, 208, 200), (224, 8, 8), (248, 184, 112), (32, 152, 8), (144, 240, 144),
            (48, 80, 200), (160, 192, 240), (248, 248, 248), (248, 248, 248), (240, 224, 184), (208, 152, 48), (160, 120, 32), (48, 48, 48))]


def _once(p: Path, a: str, b: str) -> None:
    t = p.read_text()
    if t.count(a) != 1:
        raise ValueError(f"Unbound's settings: {p.name} is not as expected ({a.splitlines()[0].strip()})")
    p.write_text(t.replace(a, b))


DECLARE = "u32 UpcSettings_MapSong(void);\nbool32 UpcSettings_RideMusic(void);\n"
RIDE = "static bool32 IsRideMusic(u32 song)\n{\n    return song == MUS_RG_CYCLING || song == MUS_CYCLING || song == MUS_RG_SURF || song == MUS_SURF;\n}\n\n"
BACK = "    SetMainCallback2(CB2_ReturnToFieldWithOpenMenu);\n"
RUN_TEXTS = 0x9A460E, 0x9A4620        # where the two scripts L starts have their message
AUTO_RUN = """extern const u8 EventScript_UpcAutoRunOn[], EventScript_UpcAutoRunOff[], EventScript_UpcBikeOn[], EventScript_UpcBikeOff[], EventScript_UpcSurfOn[], EventScript_UpcSurfOff[];

static bool32 UpcAutoRun(void)          // L: running by itself, or the extra speed on the bike and the water, on and off
{
    static const struct { u16 flag; const u8 *on; const u8 *off; } sSwitches[] = {
        { FLAG_SYS_B_DASH, EventScript_UpcAutoRunOn, EventScript_UpcAutoRunOff },
        { 0x8F1, EventScript_UpcBikeOn, EventScript_UpcBikeOff },
        { 0x8EC, EventScript_UpcSurfOn, EventScript_UpcSurfOff },
    };
    u32 which;

    if (!JOY_NEW(L_BUTTON) || gSaveBlock2Ptr->optionsButtonMode == OPTIONS_BUTTON_MODE_L_EQUALS_A || gPlayerAvatar.tileTransitionState == T_TILE_TRANSITION)
        return FALSE;
    which = TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_MACH_BIKE | PLAYER_AVATAR_FLAG_ACRO_BIKE) ? 1 : TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING) ? 2 : 0;
    if (FlagGet(sSwitches[which].flag))
    {
        FlagClear(sSwitches[which].flag);
        ScriptContext_SetupScript(sSwitches[which].off);
    }
    else
    {
        FlagSet(sSwitches[which].flag);
        ScriptContext_SetupScript(sSwitches[which].on);
    }
    return TRUE;
}

"""


def effects(tree: Path, d: bytes) -> list[str]:
    """What the settings do in the engine."""
    from .own_menus import _esc
    from .own_option_menu import PARTY, RED_FIELD
    src, done = Path(tree) / "src", []

    def step(name, edits) -> None:
        was = {src.parent / f: (src.parent / f).read_text() for f, _, _ in edits}
        try:
            for f, a, b in edits:
                _once(src.parent / f, a, b)
            done.append(name)
        except ValueError:
            for p, t in was.items():
                p.write_text(t)
    share = "    if (I_EXP_SHARE_FLAG <= TEMP_FLAGS_END)\n        return FALSE;\n\n    return FlagGet(I_EXP_SHARE_FLAG);"           # resolve makes it "always" later, for the games that leave it to the engine
    if share not in (src / "battle_util.c").read_text():
        share = "    return TRUE; // upc: Exp. Share on the whole party, always"
    step("Exp. Gain", [("src/battle_util.c", share, "    return FlagGet(0x9F2); // upc: Exp. Gain in the settings")])
    step("Type Icons", [("src/type_icons.c", '#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n'), ("src/type_icons.c", "    if (B_SHOW_TYPES == SHOW_TYPES_NEVER\n", "    if (!FlagGet(0x2F6)) // upc: Type Icons in the settings\n        return;\n    if (B_SHOW_TYPES == SHOW_TYPES_NEVER\n")])
    step("Nickname Offer", [("data/battle_scripts_2.s", "BattleScript_TryNicknameCaughtMon::\n\tprintstring STRINGID_GIVENICKNAMECAPTURED\n\twaitstate\n\tsetbyte gBattleCommunication, 0\n\ttrygivecaughtmonnick\n",
                             "BattleScript_TryNicknameCaughtMon::\n\tcallnative BS_UpcOfferNickname\n\t.4byte BattleScript_UpcNoNickname\n\tprintstring STRINGID_GIVENICKNAMECAPTURED\n\twaitstate\n"
                             "\tsetbyte gBattleCommunication, 0\n\ttrygivecaughtmonnick\nBattleScript_UpcNoNickname::\n"),
                            ("src/battle_script_commands.c", "static void Cmd_trygivecaughtmonnick(void)\n{\n", "void BS_UpcOfferNickname(void) // upc: Nickname Offer in the settings\n{\n    NATIVE_ARGS(const u8 *noOffer);\n\n"
                             "    if (FlagGet(0x1705))\n        gBattlescriptCurrInstr = cmd->noOffer;\n    else\n        gBattlescriptCurrInstr = cmd->nextInstr;\n}\n\nstatic void Cmd_trygivecaughtmonnick(void)\n{\n")])
    step("Overworld Theme", [
        ("src/overworld.c", "    music = GetLocationMusic(&gSaveBlock1Ptr->location);\n    if (music != MUS_ROUTE118)\n    {\n        return music;\n",
         "    music = GetLocationMusic(&gSaveBlock1Ptr->location);\n    if (UpcSettings_MapSong() != 0) // upc: Overworld Theme in the settings\n        return UpcSettings_MapSong();\n    if (music != MUS_ROUTE118)\n    {\n        return music;\n"),
        ("src/overworld.c", "u16 GetWarpDestinationMusic(void)\n{\n", "u16 GetWarpDestinationMusic(void)\n{\n    if (UpcSettings_MapSong() != 0) // upc: Overworld Theme in the settings\n        return UpcSettings_MapSong();\n"),
        ("src/overworld.c", "u16 GetCurrLocationDefaultMusic(void)\n{", DECLARE + "u16 GetCurrLocationDefaultMusic(void)\n{")])
    step("Bike&Surf Music", [
        ("src/overworld.c", "        else if (TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))\n            music = ", "        else if (TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING) && UpcSettings_RideMusic())\n            music = "),
        ("src/overworld.c", "            if (TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING))\n                newMusic = ", "            if (TestPlayerAvatarFlags(PLAYER_AVATAR_FLAG_SURFING) && UpcSettings_RideMusic())\n                newMusic = "),
        ("src/overworld.c", "void Overworld_SetSavedMusic(u16 songNum)\n{\n", RIDE + "void Overworld_SetSavedMusic(u16 songNum)\n{\n    if (IsRideMusic(songNum) && !UpcSettings_RideMusic()) // upc: Bike&Surf Music in the settings\n        return;\n"),
        ("src/overworld.c", "void Overworld_ChangeMusicTo(u16 newMusic)\n{\n    u16 currentMusic = GetCurrentMapMusic();\n", "void Overworld_ChangeMusicTo(u16 newMusic)\n{\n    u16 currentMusic = GetCurrentMapMusic();\n\n"
         "    if (IsRideMusic(newMusic) && !UpcSettings_RideMusic())\n        return;\n")])
    usual = lambda k: next(iter(re.findall(r"song = (\w+); // any other " + k, (src / "pokemon.c").read_text())), "?")  # noqa: E731
    step("Wild and Trainer Theme", [
        ("src/pokemon.c", f"song = {(n := usual('trainer'))}; // any other trainer's\n", f"song = UpcSettings_TrainerSong() != 0 ? UpcSettings_TrainerSong() : {n}; // Trainer Theme in the settings, or any other trainer's\n"),
        ("src/pokemon.c", f"song = {(n := usual('wild'))}; // any other wild one's\n", f"song = UpcSettings_WildSong() != 0 ? UpcSettings_WildSong() : {n}; // Wild Theme in the settings, or any other wild one's\n"),
        ("src/pokemon.c", "static u16 UpcVanillaGetBattleBGM(void)\n{", "u32 UpcSettings_WildSong(void);\nu32 UpcSettings_TrainerSong(void);\nstatic u16 UpcVanillaGetBattleBGM(void)\n{")])
    step("Sound Effects", [
        ("src/sound.c", "    if (gDisableMapMusicChangeOnMapLoad == MUSIC_DISABLE_OFF && !QL_IN_PLAYBACK)\n        m4aSongNumStart(songNum);\n",
         "    if (gDisableMapMusicChangeOnMapLoad == MUSIC_DISABLE_OFF && !QL_IN_PLAYBACK && !(gSaveBlock1Ptr != NULL && FlagGet(0x904))) // upc: Sound Effects in the settings\n        m4aSongNumStart(songNum);\n"),
        ("src/sound.c", "    // Set default values\n    // May be overridden depending on mode.\n", "    if (gSaveBlock1Ptr != NULL && FlagGet(0x904)) // upc: cries too\n        return;\n\n    // Set default values\n    // May be overridden depending on mode.\n"),
        ("src/sound.c", '#include "battle.h"\n', '#include "battle.h"\n#include "event_data.h"\n'),
    ])
    step("Background Music", [
        ("src/sound.c", "void FadeInNewBGM(u16 songNum, u8 speed)\n{\n    if (gDisableMusic)\n", "void FadeInNewBGM(u16 songNum, u8 speed)\n{\n    if (gDisableMusic || (gSaveBlock1Ptr != NULL && FlagGet(0x905))) // upc: Background Music in the settings\n"),
        ("src/sound.c", "void PlayBGM(u16 songNum)\n{\n    if (gDisableMusic)\n", "void PlayBGM(u16 songNum)\n{\n    if (gDisableMusic || (gSaveBlock1Ptr != NULL && FlagGet(0x905)))\n")])
    f = src / "field_control_avatar.c"
    c, call, head = f.read_text(), "    if (input->pressedRButton && TryStartDexNavSearch())", "int ProcessPlayerFieldInput(struct FieldInput *input)\n{"
    if call in c and head in c and "UpcRButton" not in c:
        code = RED_FIELD.replace("@R_VAR@", "0x506D")
        m = src / "upc_missions.c"
        if m.exists() and (mt := m.read_text()).count(BACK) == 1:
            m.write_text(mt.replace(BACK, "    SetMainCallback2(gFieldCallback != NULL ? CB2_ReturnToField : CB2_ReturnToFieldWithOpenMenu); // upc: opened with R, or from the menu\n"))
            code = code.replace("    default:\n", "    case 3:\n        sUpcROpens = UpcMissions_Open;\n        break;\n    default:\n").replace("static EWRAM_DATA MainCallback", "void UpcMissions_Open(void);\nstatic EWRAM_DATA MainCallback", 1)
        code += AUTO_RUN
        s = src.parent / "data/event_scripts.s"
        from .unbound_settings import turbo_texts
        said = {f"AutoRun{k}": _text(d, struct.unpack_from("<I", d, at)[0]) for k, at in zip(("On", "Off"), RUN_TEXTS)} | turbo_texts(d)
        s.write_text(s.read_text().rstrip("\n") + "\n" + "".join(
            f"\nEventScript_Upc{k}::\n\tplayse {'SE_PC_LOGIN' if k.endswith('On') else 'SE_PC_OFF'}\n\tmsgbox Text_Upc{k}, MSGBOX_SIGN\n\tend\n\nText_Upc{k}:\n\t.string \"{_esc(w)}$\"\n" for k, w in said.items()))
        i = c.index(head)
        c = (c[:i] + code + c[i:]).replace(call, "    if (UpcAutoRun())\n        return TRUE;\n\n    if (input->pressedRButton && UpcRButton())", 1)
        for inc in ("event_object_movement.h", "field_screen_effect.h", "field_weather.h", "item_menu.h", "item_use.h", "menu.h", "overworld.h", "palette.h", "pokemon.h", "task.h"):
            if f'#include "{inc}"' not in c:
                c = c.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
        f.write_text(c)
        pm = src / "party_menu.c"
        if "CB2_UpcPartyFromField" not in pm.read_text():
            pm.write_text(pm.read_text().rstrip("\n") + "\n" + PARTY)
        done.append("R-Button Mode")
    from . import unbound_settings
    unbound_settings.install(tree, d, step)
    return done


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    from .export import TABLES
    from .export_tilesets import lz77_decompress
    from .own_menus import FOLDER
    tree = Path(tree)
    f = tree / "src/option_menu.c"
    if o.hack[HOOK[0]:HOOK[0] + 8] != HOOK[1] or not f.exists() or "own_unbound_options" in f.read_text():
        return None
    species = re.findall(r"\b(SPECIES_\w+)", (tree / "include/constants/species.h").read_text())
    tables, songs = data(o.hack, {int(k): v for k, v in TABLES["species"].items() if v in set(species)})
    code = CODE.replace("@FONT@", "FONT_OWN" if "FONT_OWN" in (tree / "include/text.h").read_text() else "FONT_NORMAL").replace("@SONGS@", songs).replace("@DATA@", tables).replace("@DIR@", f"{FOLDER}/option_menu")
    if dry_run:
        return "the option screen: the hack's own settings"
    at = tree / FOLDER / "option_menu"
    at.mkdir(parents=True, exist_ok=True)
    raw = {k: lz77_decompress(o.hack, a) for k, a in PICTURES.items()}
    from .battle_look import lz77_length
    for k, n in (("tiles", "tiles.4bpp.lz"), ("map", "map.bin.lz")):
        a = PICTURES[k]
        (at / n).write_bytes(o.hack[a:a + lz77_length(o.hack, a)])
    for k, n in (("pal", "pal.gbapal"), ("arrow", "dots.4bpp"), ("arrow_pal", "dots.gbapal")):
        (at / n).write_bytes(raw[k])
    f.write_text(code)
    done = effects(tree, o.hack)
    from .unbound_settings import NAMES
    lost = [n for n in NAMES if n not in done]
    return (f"the option screen: the hack's own settings ({len(SETTINGS)} of them; in the engine: {', '.join(done)})"
            + (f"; WITHOUT EFFECT, the engine's code is not as expected: {', '.join(lost)}" if lost else ""))
