"""What Unbound's Game Settings do outside their screen (see own_unbound_options): Audio Quality, Item Restrictions, Quick Run, Team Preview, Last Used
Ball, Fast Messages, Take Wild Item, Auto Item Sort, Semi-Shift, Capped Exp. Share, and the extra speed on the bike and the water that L switches.

The rules follow CFRU's source and Unbound's own code; the words, the pictures and the levels of the cap come out of the ROM. The cap has no table
in the ROM, it is a routine that asks for badges: it is run on the ROM (`thumb.Thumb`) with one more badge each time and the answers are written down."""
from __future__ import annotations

import re
import struct
from pathlib import Path

LEVEL_CAP = 0xA10474                                   # GetCurrentLevelCap
CAPPED, DIFFICULTY = 0x16E0, 0x50DF
FLAG_SET, VAR_SET = 0x0806E680, 0x0806E584
TEXTS = {"SemiShift": 0xA4BA90, "OfferItem": 0xA4B9BE, "TookItem": 0xA4BA36, "Team": 0xA4C88B, "Teams": 0xA4C8A3}
TEAM_TILES, TEAM_MAP, TEAM_PROMPT = 0xACA030, 0xACA0D4, 0xA500F8
TURBO_SCRIPTS = {"BikeOff": 0xA05EA0, "BikeOn": 0xA05EA8, "SurfOff": 0xA05EB4, "SurfOn": 0xA05EB8}
SAVE1, SAVE2, SAVE1_AT, SAVE2_AT = 0x03005008, 0x0300500C, 0x02025534, 0x02024588


NAMES = ("Exp. Gain", "Type Icons", "Nickname Offer", "Overworld Theme", "Bike&Surf Music", "Wild and Trainer Theme", "Sound Effects", "Background Music", "R-Button Mode", "room for the settings", "Audio Quality", "Item Restrictions", "Quick Run", "Team Preview", "Last Used Ball", "Fast Messages", "Capped Exp. Share", "Auto Item Sort", "Take Wild Item and Semi-Shift", "L on the bike and the water")


def level_caps(d: bytes) -> list[tuple[int, list[tuple[str, int, int]]]]:
    """For each difficulty (as its variable has it) the steps of the cap: ("FLAG" or "VAR", its number, the level while it is not set), in the
    order the routine asks; past the last step there is no cap."""
    from .thumb import Thumb
    ids = sorted({w for o in range(LEVEL_CAP + 0x100, LEVEL_CAP + 0x240, 4) if (w := struct.unpack_from("<I", d, o)[0]) in range(0x820, 0x840) or w in range(0x5000, 0x5200)} | {0x820} - {DIFFICULTY})
    ids = [i for i in ids if i != DIFFICULTY]

    def ask(kind: int, done: list[int]) -> int:
        cpu = Thumb(d, {SAVE1: SAVE1_AT, SAVE2: SAVE2_AT})
        cpu.call(FLAG_SET, CAPPED)
        cpu.call(VAR_SET, DIFFICULTY, kind)
        for i in done:
            cpu.call(VAR_SET, i, 1) if i >= 0x4000 else cpu.call(FLAG_SET, i)
        return cpu.call(0x08000000 + LEVEL_CAP, limit=20000) & 0xFF
    out = []
    for kind in range(4):
        done, steps, now = [], [], ask(kind, [])
        while now < 100:
            nxt = next(((i, v) for i in ids if i not in done and (v := ask(kind, [*done, i])) != now), None)
            if nxt is None:
                raise ValueError("Unbound's level cap: the routine is not as expected")
            steps.append(("VAR" if nxt[0] >= 0x4000 else "FLAG", nxt[0], now))
            done.append(nxt[0])
            now = nxt[1]
        out.append((kind, steps))
    return out


CODE = r"""// What Unbound's Game Settings do in the engine (upc.unbound_settings)
#include "global.h"
#include "battle.h"
#include "battle_ai_main.h"
#include "battle_anim.h"
#include "battle_bg.h"
#include "battle_controllers.h"
#include "battle_gfx_sfx_util.h"
#include "battle_interface.h"
#include "battle_message.h"
#include "battle_scripts.h"
#include "bg.h"
#include "decompress.h"
#include "dma3.h"
#include "event_data.h"
#include "gpu_regs.h"
#include "item.h"
#include "item_menu.h"
#include "main.h"
#include "m4a.h"
#include "palette.h"
#include "pokeball.h"
#include "pokemon.h"
#include "pokemon_icon.h"
#include "sound.h"
#include "sprite.h"
#include "string_util.h"
#include "task.h"
#include "window.h"
#include "gba/m4a_internal.h"
#include "constants/battle.h"
#include "constants/items.h"
#include "constants/rgb.h"
#include "constants/songs.h"

// the arguments behind a callnative in a battle script
#define CMD_ARGS(...) const struct __attribute__((packed)) { u8 opcode; void (*func)(void); RECURSIVELY(R_FOR_EACH(APPEND_SEMICOLON, ##__VA_ARGS__)) const u8 nextInstr[0]; } *const cmd UNUSED = (const void *)gBattlescriptCurrInstr

enum { ITEMS_FREE, ITEMS_FOUR, ITEMS_NONE, ITEMS_ENEMY };
enum { TAG_TEAM_PROMPT = 0x2720, TAG_TEAM_FAINTED };

// Audio Quality: how many samples a second the mixer makes ----------------------------------------------------------------------
void UpcSettings_AudioQuality(void)
{
    static const u32 sRates[] = { SOUND_MODE_FREQ_13379, SOUND_MODE_FREQ_07884, SOUND_MODE_FREQ_26758 };
    u32 kind = VarGet(0x50E2);          // the hack keeps Medium as 0 and Low as 1

    m4aSoundMode(SOUND_MODE_DA_BIT_8 | (12 << SOUND_MODE_MASVOL_SHIFT) | (5 << SOUND_MODE_MAXCHN_SHIFT) | sRates[kind < ARRAY_COUNT(sRates) ? kind : 0]);
}

// Item Restrictions, and what Expert and Insane allow by themselves -----------------------------------------------------------------
bool32 UpcSettings_BagIsShut(void)
{
    u32 difficulty = VarGet(0x50DF), rule = VarGet(0x50E6), used = gBattleStruct->upcItemsUsed;

    if (!(gBattleTypeFlags & BATTLE_TYPE_TRAINER))
        return FALSE;
    if (rule >= ITEMS_NONE || difficulty > 2)
        return TRUE;
    return (rule == ITEMS_FOUR || difficulty == 2) && used > 3;
}

bool32 UpcSettings_EnemyHasNoItems(void)
{
    return gBattleTypeFlags & BATTLE_TYPE_TRAINER && VarGet(0x50E6) == ITEMS_NONE;
}

// Last Used Ball ----------------------------------------------------------------------------------------------------------------
static bool32 ThrewABall(void)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(gBattleResults.catchAttempts); i++)
        if (gBattleResults.catchAttempts[i] != 0)
            return TRUE;
    return FALSE;
}

bool32 UpcSettings_ShowsLastBall(void)
{
    return FlagGet(0x1704) || ThrewABall();
}

bool32 UpcSettings_WantsBestBall(void)
{
    return FlagGet(0x8D7) && !FlagGet(0x16E4);
}

// Capped Exp. Share: the strongest level of the next Gym is the limit ----------------------------------------------------------------
u32 UpcSettings_LevelCap(void)
{
    if (!FlagGet(0x16E0))
        return MAX_LEVEL;
    switch (VarGet(0x50DF))
    {
@CAPS@    }
    return MAX_LEVEL;
}

bool32 UpcSettings_IsCapped(struct Pokemon *mon)
{
    return FlagGet(0x16E0) && GetMonData(mon, MON_DATA_LEVEL) >= UpcSettings_LevelCap();
}

// Auto Item Sort ------------------------------------------------------------------------------------------------------------------
void UpcSettings_SortItems(void)
{
    static const u8 sHow[] = { SORT_ALPHABETICALLY, SORT_BY_TYPE, SORT_BY_AMOUNT };
    u32 how = VarGet(0x50E4);

    if (how != 0 && how <= ARRAY_COUNT(sHow))
        SortItemsInBag(&gBagPockets[POCKET_ITEMS], sHow[how - 1]);
}

// Take Wild Item ------------------------------------------------------------------------------------------------------------------
void BS_UpcWildItem(void)       // no item, no room or Never: to the first script; Always: to the second
{
    CMD_ARGS(const u8 *nothing, const u8 *take);
    struct Pokemon *mon = GetBattlerMon(gBattlerTarget);
    enum Item item = GetMonData(mon, MON_DATA_HELD_ITEM);
    u32 choice = VarGet(0x50E5);

    if (item == ITEM_NONE || choice == 2 || !CheckBagHasSpace(item, 1))
    {
        gBattlescriptCurrInstr = cmd->nothing;
        return;
    }
    gLastUsedItem = item;
    PREPARE_MON_NICK_BUFFER(gBattleTextBuff1, gBattlerTarget, gBattlerPartyIndexes[gBattlerTarget]);
    gBattlescriptCurrInstr = choice == 1 ? cmd->take : cmd->nextInstr;
}

void BS_UpcTakeWildItem(void)
{
    CMD_ARGS();
    struct Pokemon *mon = GetBattlerMon(gBattlerTarget);
    enum Item item = GetMonData(mon, MON_DATA_HELD_ITEM);
    u16 none = ITEM_NONE;

    AddBagItem(item, 1);
    SetMonData(mon, MON_DATA_HELD_ITEM, &none);
    gBattlescriptCurrInstr = cmd->nextInstr;
}

// Semi-Shift: the switch is offered, but not who comes ----------------------------------------------------------------------------
void BS_UpcIsSemiShift(void)
{
    CMD_ARGS(const u8 *semi);

    if (FlagGet(0x9F1))
        gBattlescriptCurrInstr = cmd->semi;
    else
        gBattlescriptCurrInstr = cmd->nextInstr;
}

// Team Preview --------------------------------------------------------------------------------------------------------------------
static const u32 sTeamTiles[] = INCBIN_U32("@DIR@/team.4bpp.lz");
static const u32 sTeamMap[] = INCBIN_U32("@DIR@/team.bin.lz");
static const u8 sPromptGfx[] = INCBIN_U8("@DIR@/team_prompt.4bpp");
static const u8 sText_Team[] = _("@Team@");
static const u8 sText_Teams[] = _("@Teams@");

static const struct OamData sOam_Prompt = { .shape = SPRITE_SHAPE(32x32), .size = SPRITE_SIZE(32x32), .priority = 1 };
static const struct SpriteSheet sSheet_Prompt = { sPromptGfx, sizeof(sPromptGfx), TAG_TEAM_PROMPT };
static void SpriteCB_Prompt(struct Sprite *sprite);
static const struct SpriteTemplate sTemplate_Prompt = { TAG_TEAM_PROMPT, TAG_HEALTHBOX_PAL, &sOam_Prompt, gDummySpriteAnimTable, NULL, gDummySpriteAffineAnimTable, SpriteCB_Prompt };

static bool32 OffersTeam(void)
{
    if (!(gBattleTypeFlags & BATTLE_TYPE_TRAINER) || gBattleTypeFlags & (BATTLE_TYPE_LINK | BATTLE_TYPE_RECORDED))
        return FALSE;
    return gBattleTypeFlags & BATTLE_TYPE_FRONTIER || FlagGet(0x16EB);
}

static void SpriteCB_Prompt(struct Sprite *sprite)     // slides in while an action is chosen, out again afterwards
{
    bool32 stay = gBattle_BG0_Y == DISPLAY_HEIGHT && gBattleStruct->upcTeamPreview < 2;

    if (stay && sprite->x2 < 0)
        sprite->x2 += 2;
    else if (!stay && sprite->x2 > -32)
        sprite->x2 -= 2;
    else if (!stay)
    {
        DestroySprite(sprite);
        FreeSpriteTilesByTag(TAG_TEAM_PROMPT);
        if (gBattleStruct->upcTeamPreview == 1)
            gBattleStruct->upcTeamPreview = 0;
    }
}

static struct Sprite *IconAt(u32 at)
{
    return &gSprites[gBattleStruct->upcTeamIcons[at]];
}

static bool32 WasSeen(u32 at)
{
    enum BattlerId battler;

    for (battler = 0; battler < gBattlersCount; battler++)
        if (!IsOnPlayerSide(battler) && gBattlerPartyIndexes[battler] == at && GetBattlerTrainer(battler) == B_TRAINER_OPPONENT_A)
            return TRUE;
    return gAiPartyData->mons[B_TRAINER_OPPONENT_A][at].wasSentInBattle;
}

static void HideBattlers(bool32 hide)
{
    enum BattlerId battler;

    for (battler = 0; battler < gBattlersCount; battler++)
    {
        if (gAbsentBattlerFlags & (1u << battler))
            continue;
        gSprites[gBattlerSpriteIds[battler]].invisible = hide || gBattleSpritesDataPtr->battlerData[battler].invisible;
        if (hide)
            SetHealthboxSpriteInvisible(gHealthboxSpriteIds[battler]);
        else
            SetHealthboxSpriteVisible(gHealthboxSpriteIds[battler]);
    }
}

static void ShowTeam(void)
{
    u32 i;

    HideBattlers(TRUE);
    gBattle_BG0_Y = 0;
    gBattle_BG1_X = 0;
    gBattle_BG1_Y = 0;
    DecompressDataWithHeaderVram(sTeamTiles, (void *)BG_CHAR_ADDR(1));
    DecompressDataWithHeaderVram(sTeamMap, (void *)BG_SCREEN_ADDR(28));
    SetGpuReg(REG_OFFSET_BG1CNT, GetGpuReg(REG_OFFSET_BG1CNT) | BGCNT_CHARBASE(1));
    SetGpuRegBits(REG_OFFSET_DISPCNT, DISPCNT_BG1_ON);
    LoadMonIconPalettes();
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][i];
        enum Species species = GetMonData(mon, MON_DATA_SPECIES_OR_EGG);
        bool32 fainted = GetMonData(mon, MON_DATA_HP) == 0;

        gBattleStruct->upcTeamIcons[i] = MAX_SPRITES;
        if (species == SPECIES_NONE || species == SPECIES_EGG)
            continue;
        if (!WasSeen(i))
            species = SPECIES_NONE;     // a question mark until it was seen
        gBattleStruct->upcTeamIcons[i] = CreateMonIcon(species, fainted ? SpriteCallbackDummy : SpriteCB_MonIcon, 80 + 40 * (i % 3), 36 + 40 * (i / 3), 1, GetMonData(mon, MON_DATA_PERSONALITY));
        if (gBattleStruct->upcTeamIcons[i] >= MAX_SPRITES)
            continue;
        IconAt(i)->oam.priority = 0;
        if (fainted)                    // white
        {
            static const u16 sWhite[16] = {[0 ... 15] = RGB_WHITE};
            static const struct SpritePalette sFainted = { sWhite, TAG_TEAM_FAINTED };

            LoadSpritePalette(&sFainted);
            IconAt(i)->oam.paletteNum = IndexOfSpritePaletteTag(TAG_TEAM_FAINTED);
        }
    }
    BattleStringExpandPlaceholdersToDisplayedString(gBattleTypeFlags & BATTLE_TYPE_TWO_OPPONENTS ? sText_Teams : sText_Team);
    BattlePutTextOnWindow(gDisplayedStringBattle, B_WIN_MSG);
}

static void HideTeam(void)
{
    u32 i;

    HideBattlers(FALSE);
    for (i = 0; i < PARTY_SIZE; i++)
        if (gBattleStruct->upcTeamIcons[i] < MAX_SPRITES)
            FreeAndDestroyMonIconSprite(IconAt(i));
    FreeMonIconPalettes();
    FreeSpritePaletteByTag(TAG_TEAM_FAINTED);
    RequestDma3Fill(0, (void *)BG_SCREEN_ADDR(28), BG_SCREEN_SIZE, 1);
    BattlePutTextOnWindow(gText_EmptyString3, B_WIN_MSG);
    gBattle_BG0_Y = DISPLAY_HEIGHT;
}

// called while an action is chosen: TRUE while the team is on the screen and has the keys
bool32 UpcSettings_TeamPreview(void)
{
    if (!OffersTeam())
        return FALSE;
    if (gBattleStruct->upcTeamPreview == 2)
    {
        if (JOY_NEW(A_BUTTON | B_BUTTON | L_BUTTON))
        {
            PlaySE(SE_SELECT);
            HideTeam();
            gBattleStruct->upcTeamPreview = 0;
        }
        return TRUE;
    }
    if (gBattleStruct->upcTeamPreview == 0 && gBattle_BG0_Y == DISPLAY_HEIGHT)
    {
        u32 spriteId;

        LoadSpriteSheet(&sSheet_Prompt);
        spriteId = CreateSprite(&sTemplate_Prompt, 16, 88, 1);
        if (spriteId != MAX_SPRITES)
            gSprites[spriteId].x2 = -32;
        gBattleStruct->upcTeamPreview = 1;
    }
    if (JOY_NEW(L_BUTTON) && gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_L_EQUALS_A)
    {
        PlaySE(SE_SELECT);
        gBattleStruct->upcTeamPreview = 2;
        ShowTeam();
        return TRUE;
    }
    return FALSE;
}

// The extra speed on the bike and the water: B gives it, or takes it away once L has turned it on -------------------------------------
bool32 UpcSettings_RidesFast(u32 heldKeys, bool32 surfing)
{
    return FlagGet(surfing ? 0x8EC : 0x8F1) != ((heldKeys & B_BUTTON) != 0);
}
"""


def _caps(d: bytes) -> str:
    out = ""
    for kind, steps in level_caps(d):
        out += f"    case {kind}:\n" + "".join(f"        if (!FlagGet({i:#x}))\n            return {v};\n" if k == "FLAG" else f"        if (VarGet({i:#x}) == 0)\n            return {v};\n" for k, i, v in steps) + "        break;\n"
    return out


def _script_text(d: bytes, at: int) -> str:
    """The message of the little script a pointer in the code leads to."""
    from .own_unbound_options import _text
    s = struct.unpack_from("<I", d, at)[0] & 0x1FFFFFF
    k = d.index(b"\x0f\x00", s, s + 24)
    return _text(d, struct.unpack_from("<I", d, k + 2)[0])


def turbo_texts(d: bytes) -> dict[str, str]:
    return {k: _script_text(d, a) for k, a in TURBO_SCRIPTS.items()}


def install(tree: Path, d: bytes, step) -> None:
    """Writes src/upc_settings.c and the places that call it. `step(name, edits)` does a set of edits or none."""
    from .export_tilesets import lz77_decompress
    from .own_menus import FOLDER, _esc
    from .own_unbound_options import _text
    from .battle_look import lz77_length
    tree = Path(tree)
    at = tree / FOLDER / "option_menu"
    at.mkdir(parents=True, exist_ok=True)
    for n, a in (("team.4bpp.lz", TEAM_TILES), ("team.bin.lz", TEAM_MAP)):
        (at / n).write_bytes(d[a:a + lz77_length(d, a)])
    prompt = struct.unpack_from("<I", d, TEAM_PROMPT)[0] & 0x1FFFFFF
    (at / "team_prompt.4bpp").write_bytes(lz77_decompress(d, prompt)[:512].ljust(512, b"\0"))
    words = {k: _esc(_text(d, a)) for k, a in TEXTS.items()}
    code = CODE.replace("@CAPS@", _caps(d)).replace("@DIR@", f"{FOLDER}/option_menu").replace("@Teams@", words["Teams"].replace("{B_TRAINER2_LOSE_TEXT} {B_TRAINER2_WIN_TEXT}", "{B_TRAINER2_CLASS} {B_TRAINER2_NAME}")).replace("@Team@", words["Team"])
    (tree / "src/upc_settings.c").write_text(code)
    fields = "#if IS_FRLG\n    u8 lastAttackerToFaintOpponent; // used by the Quest Log\n"
    step("room for the settings", [("include/battle.h", "struct BattleStruct\n{\n" + fields, "struct BattleStruct\n{\n    u8 upcItemsUsed;    // upc: what the hack's settings ask for\n    u8 upcTeamPreview;  // 0 nothing, 1 the button is shown, 2 the team is\n    u8 upcTeamIcons[PARTY_SIZE];\n" + fields)])
    step("Audio Quality", [
        ("src/overworld.c", "void CB2_ContinueSavedGame(void)\n{\n    u8 trainerHillMapId;\n", "void UpcSettings_AudioQuality(void);\nvoid CB2_ContinueSavedGame(void)\n{\n    u8 trainerHillMapId;\n\n    UpcSettings_AudioQuality();\n"),
        ("src/option_menu.c", "    SetPokemonCryStereo(gSaveBlock2Ptr->optionsSound);\n    if (FlagGet(0x905))", "    SetPokemonCryStereo(gSaveBlock2Ptr->optionsSound);\n    UpcSettings_AudioQuality();\n    if (FlagGet(0x905))"),
        ("src/option_menu.c", "static void SaveSettings(void)\n", "void UpcSettings_AudioQuality(void);\nstatic void SaveSettings(void)\n")])
    step("Item Restrictions", [
        ("src/battle_main.c", "                    if (ShouldBattleRestrictionsApply(battler) && !IsAllowedToUseBag())\n", "                    if ((ShouldBattleRestrictionsApply(battler) && !IsAllowedToUseBag()) || UpcSettings_BagIsShut())\n"),
        ("src/battle_main.c", "static void HandleTurnActionSelectionState(void)\n{\n", "bool32 UpcSettings_BagIsShut(void);\nstatic void HandleTurnActionSelectionState(void)\n{\n"),
        ("src/battle_util.c", "void HandleAction_UseItem(void)\n{\n    gBattlerAttacker = gBattlerByTurnOrder[gCurrentTurnActionNumber];\n", "void HandleAction_UseItem(void)\n{\n    gBattlerAttacker = gBattlerByTurnOrder[gCurrentTurnActionNumber];\n    if (IsOnPlayerSide(gBattlerAttacker))\n        gBattleStruct->upcItemsUsed++;\n"),
        ("src/battle_ai_items.c", "bool32 ShouldUseItem(enum BattlerId battler)\n{\n", "bool32 UpcSettings_EnemyHasNoItems(void);\nbool32 ShouldUseItem(enum BattlerId battler)\n{\n    if (UpcSettings_EnemyHasNoItems()) // upc: Item Restrictions\n        return FALSE;\n\n")])
    step("Quick Run", [
        ("src/battle_controller_player.c", "    if (JOY_NEW(A_BUTTON))\n    {\n        PlaySE(SE_SELECT);\n        TryHideLastUsedBall();\n",
         "    if (JOY_NEW(R_BUTTON) && VarGet(0x50E3) == 0 && !(gBattleTypeFlags & BATTLE_TYPE_TRAINER)) // upc: Quick Run\n    {\n        PlaySE(SE_SELECT);\n        TryHideLastUsedBall();\n"
         "        BtlController_EmitTwoReturnValues(battler, B_COMM_TO_ENGINE, B_ACTION_RUN, 0);\n        BtlController_Complete(battler);\n    }\n    else if (JOY_NEW(A_BUTTON))\n    {\n        PlaySE(SE_SELECT);\n        TryHideLastUsedBall();\n"),
        ("src/battle_controller_player.c", "        else if (B_QUICK_MOVE_CURSOR_TO_RUN)\n", "        else if (B_QUICK_MOVE_CURSOR_TO_RUN || (VarGet(0x50E3) == 1 && !(gBattleTypeFlags & BATTLE_TYPE_TRAINER)))\n"),
        ("src/battle_controller_player.c", '#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n')])
    step("Team Preview", [("src/battle_controller_player.c", "static void HandleInputChooseAction(enum BattlerId battler)\n{\n    enum Item itemId = gBattleResources->bufferA[battler][2] | (gBattleResources->bufferA[battler][3] << 8);\n",
                           "bool32 UpcSettings_TeamPreview(void);\nstatic void HandleInputChooseAction(enum BattlerId battler)\n{\n    enum Item itemId = gBattleResources->bufferA[battler][2] | (gBattleResources->bufferA[battler][3] << 8);\n\n"
                           "    if (UpcSettings_TeamPreview())\n        return;\n")])
    step("Last Used Ball", [
        ("include/config/battle.h", "#define B_LAST_USED_BALL_BUTTON     R_BUTTON ", "#define B_LAST_USED_BALL_BUTTON     L_BUTTON /* upc: R runs in this hack */ "),
        ("src/battle_interface.c", "    if (B_LAST_USED_BALL == FALSE)\n        return FALSE;\n    if (!CanThrowBall())\n", "    if (B_LAST_USED_BALL == FALSE || !UpcSettings_ShowsLastBall())\n        return FALSE;\n    if (!CanThrowBall())\n"),
        ("src/battle_interface.c", "bool32 CanThrowLastUsedBall(void)\n{\n", "bool32 UpcSettings_ShowsLastBall(void);\nbool32 UpcSettings_WantsBestBall(void);\nenum Item UpcBestBall(void);\nbool32 CanThrowLastUsedBall(void)\n{\n"),
        ("src/battle_interface.c", "    if (!CanThrowLastUsedBall())\n        return;\n\n    // ball\n", "    if (UpcSettings_WantsBestBall() && UpcBestBall() != ITEM_NONE)\n        gBallToDisplay = UpcBestBall();\n\n    if (!CanThrowLastUsedBall())\n        return;\n\n    // ball\n"),
        ("src/battle_script_commands.c", "static u32 ComputeCaptureOdds(u32 wildMonBattler, u32 playerBattler)\n{\n", BEST_BALL + "static u32 ComputeCaptureOdds(u32 wildMonBattler, u32 playerBattler)\n{\n")])
    step("Fast Messages", [("src/battle_script_commands.c", "            u16 toWait = cmd->time;\n", "            u16 toWait = cmd->time;\n\n            if (FlagGet(0x903) || JOY_NEW(A_BUTTON)) // upc: Fast Messages; A always goes on\n                toWait = 0;\n")])
    step("Capped Exp. Share", [                         # at the cap: 1 point from a fight (cfru_exp), no Rare Candy, Exp. Candies up to the cap
        ("include/config/caps.h", "#define B_RARE_CANDY_CAP                FALSE", "#define B_RARE_CANDY_CAP                TRUE "),
        ("src/caps.c", "u32 GetCurrentLevelCap(void)\n{\n", "u32 UpcSettings_LevelCap(void);\nu32 GetCurrentLevelCap(void)\n{\n    if (TRUE) // upc: the hack's own cap\n        return UpcSettings_LevelCap();\n\n"),
        ("src/pokemon.c", "if (B_RARE_CANDY_CAP && B_EXP_CAP_TYPE == EXP_CAP_HARD)", "if (B_RARE_CANDY_CAP)"),
        ("src/pokemon.c", "    if (nextLevel > GetCurrentLevelCap() || expPoints <", "    if (nextLevel > MAX_LEVEL || expPoints <")])
    step("Auto Item Sort", [
        ("src/item_menu.c", "void GoToBagMenu(u8 location, u8 pocket, MainCallback exitCallback)\n{\n", "void UpcSettings_SortItems(void);\nvoid GoToBagMenu(u8 location, u8 pocket, MainCallback exitCallback)\n{\n    UpcSettings_SortItems();\n")])
    ids = "    STRINGID_COUNT\n"
    step("Take Wild Item and Semi-Shift", [
        ("include/constants/battle_string_ids.h", ids, "    STRINGID_UPC_SEMISHIFT,\n    STRINGID_UPC_OFFERITEM,\n    STRINGID_UPC_TOOKITEM,\n" + ids),
        ("src/battle_message.c", "\n};\n\nconst u16 gTrainerUsedItemStringIds[] =", "\n" + "".join(f'    [STRINGID_UPC_{k.upper()}] = COMPOUND_STRING("{words[k].replace("{UNKNOWN_STR}", "{B_BUFF1}")}"),\n' for k in ("SemiShift", "OfferItem", "TookItem")) + "};\n\nconst u16 gTrainerUsedItemStringIds[] ="),
        ("data/battle_scripts_1.s", "\tsetbyte sILLUSION_NICK_HACK, 1\n@ Yes/No for sending out a new Pokémon when the opponent is switching\n\tprintstring STRINGID_ENEMYABOUTTOSWITCHPKMN\n",
         "\tcallnative BS_UpcIsSemiShift\n\t.4byte BattleScript_UpcSemiShift\n\tsetbyte sILLUSION_NICK_HACK, 1\n@ Yes/No for sending out a new Pokémon when the opponent is switching\n\tprintstring STRINGID_ENEMYABOUTTOSWITCHPKMN\nBattleScript_UpcOfferedSwitch:\n"),
        ("data/battle_scripts_1.s", "BattleScript_FaintedMonSendOutNew:\n", "BattleScript_FaintedMonSendOutNew:\n@UPC\n"),
        ("data/battle_scripts_1.s", "BattleScript_FaintedMonTryChoose:\n", "BattleScript_UpcSemiShift::\n\tprintstring STRINGID_UPC_SEMISHIFT\n\tgoto BattleScript_UpcOfferedSwitch\n\nBattleScript_FaintedMonTryChoose:\n"),
        ("data/battle_scripts_1.s", "BattleScript_FaintedMonSendOutNew:\n@UPC\n", "BattleScript_FaintedMonSendOutNew:\n"),
        ("data/battle_scripts_2.s", "BattleScript_TryPrintCaughtMonInfo:\n\tjumpifbattletype BATTLE_TYPE_RECORDED, BattleScript_GiveCaughtMonEnd\n",
         "BattleScript_TryPrintCaughtMonInfo:\n\tjumpifbattletype BATTLE_TYPE_RECORDED, BattleScript_GiveCaughtMonEnd\n\tcallnative BS_UpcWildItem\n\t.4byte BattleScript_UpcNoWildItem\n\t.4byte BattleScript_UpcTakeWildItem\n"
         "\tprintstring STRINGID_UPC_OFFERITEM\n\tsetbyte gBattleCommunication, 0\n\tyesnobox\n\tjumpifbyte CMP_EQUAL, gBattleCommunication + 1, 1, BattleScript_UpcNoWildItem\nBattleScript_UpcTakeWildItem::\n"
         "\tcallnative BS_UpcTakeWildItem\n\tprintstring STRINGID_UPC_TOOKITEM\n\twaitmessage B_WAIT_TIME_LONG\nBattleScript_UpcNoWildItem::\n")])
    step("L on the bike and the water", [
        ("src/field_player_avatar.c", "        else\n        {\n            // speed 2 is fast, same speed as running\n            PlayerWalkFast(direction);\n",
         "        else if (UpcSettings_RidesFast(heldKeys, TRUE) && !PlayerHasFollowerNPC()) // upc: Turbo Surf\n        {\n            PlayerWalkFaster(direction);\n        }\n"
         "        else\n        {\n            // speed 2 is fast, same speed as running\n            PlayerWalkFast(direction);\n"),
        ("src/field_player_avatar.c", '#include "global.h"\n', '#include "global.h"\n#include "follower_npc.h"\nbool32 UpcSettings_RidesFast(u32 heldKeys, bool32 surfing);\n'),
        ("src/bike.c", RIDE + DOWNHILL, "        else if (UpcSettings_RidesFast(gMain.heldKeys, FALSE) && !PlayerHasFollowerNPC()) // upc: Turbo boost\n            PlayerWalkFaster(direction);\n" + RIDE + DOWNHILL),
        ("src/bike.c", '#include "global.h"\n', '#include "global.h"\n#include "follower_npc.h"\n#include "main.h"\nbool32 UpcSettings_RidesFast(u32 heldKeys, bool32 surfing);\n')])


RIDE = "        else\n            PlayerRideWaterCurrent(direction);\n"
DOWNHILL = "    }\n}\n\nstatic void StandardBikeTransition_Downhill(u8 v)\n"
BEST_BALL = """// upc: the Ball in the bag most likely to catch what is there (Last Used Ball: Always Best Ball)
static u32 ComputeCaptureOdds(u32 wildMonBattler, u32 playerBattler);
enum Item UpcBestBall(void)
{
    u32 i, odds, most = 0;
    enum Item item, best = ITEM_NONE, was = gLastUsedItem, thrown = gLastThrownBall;

    for (i = 0; i < gBagPockets[POCKET_POKE_BALLS].capacity; i++)
    {
        item = GetBagItemId(POCKET_POKE_BALLS, i);
        if (item == ITEM_NONE || item == ITEM_MASTER_BALL)     // the Master Ball is never thrown by mistake
            continue;
        gLastUsedItem = gLastThrownBall = item;
        odds = ComputeCaptureOdds(GetBattlerAtPosition(B_POSITION_OPPONENT_LEFT), GetBattlerAtPosition(B_POSITION_PLAYER_LEFT));
        if (odds > most)
        {
            most = odds;
            best = item;
        }
    }
    gLastUsedItem = was;
    gLastThrownBall = thrown;
    return best;
}

"""
