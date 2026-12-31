"""What Ruby's own code does another way than Emerald's: puzzles with their places in the code, the tombs of the Regis, who roams, whose size is measured.
The expansion has Emerald's; here it gets Ruby's back, with the numbers read from the ROM where they are a table."""
from __future__ import annotations

import re
from pathlib import Path

from .emerald_base import Ref, name
from .export_learnsets import _diff, _finish

C = '''#include "global.h"
#include "event_data.h"
#include "main.h"
#include "script.h"
#include "sound.h"
#include "task.h"
#include "tv.h"
#include "constants/songs.h"
#include "constants/tv.h"

extern const u8 UpcRuby_EventScript_BrailleClose[];
extern const u8 UpcRuby_EventScript_BrailleWaited[];

// Regice's tomb opens in Ruby and Sapphire when nothing is pressed for two minutes (upc)
static void Task_UpcBrailleWait(u8 taskId)
{
    s16 *frames = &gTasks[taskId].data[0];

    if (*frames > 0 && JOY_NEW(KEYS_MASK))
    {
        PlaySE(SE_SELECT);
        DestroyTask(taskId);
        ScriptContext_SetupScript(UpcRuby_EventScript_BrailleClose);
    }
    else if (++*frames >= 7200)
    {
        DestroyTask(taskId);
        ScriptContext_SetupScript(UpcRuby_EventScript_BrailleWaited);
    }
}

void UpcBrailleWait(void)
{
    u8 taskId = CreateTask(Task_UpcBrailleWait, 80);
    gTasks[taskId].data[0] = 0;
}

// The show to see when the one picked is the news of an outbreak
u8 UpcSkipOutbreakShow(void)
{
    u32 i;

    if (gSaveBlock1Ptr->tvShows[gSpecialVar_0x8004].common.kind != TVSHOW_MASS_OUTBREAK || gSaveBlock1Ptr->outbreakPokemonSpecies == SPECIES_NONE)
        return gSpecialVar_0x8004;
    for (i = 0; i < ARRAY_COUNT(gSaveBlock1Ptr->tvShows); i++)
    {
        if (gSaveBlock1Ptr->tvShows[i].common.kind != 0 && gSaveBlock1Ptr->tvShows[i].common.kind != TVSHOW_MASS_OUTBREAK && gSaveBlock1Ptr->tvShows[i].common.active == TRUE)
            return i;
    }
    return 0xFF;
}
'''
SCRIPTS = '''UpcRuby_EventScript_BrailleClose::
	closebraillemessage
	releaseall
	end

UpcRuby_EventScript_BrailleWaited::
	closebraillemessage
	releaseall
	goto S_OpenRegiceChamber
	end
'''


def _literal(ref: Ref, obj: str, value: int) -> int | None:
    """What the hack has where the original's `obj` keeps `value` (once) among its numbers."""
    m = re.search(rf"^ \.text\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+src/{obj}\.o", ref.map_text, re.M)
    if not m:
        return None
    at, n = int(m[1], 16) - 0x08000000, int(m[2], 16)
    hits = [o for o in range(at, at + n, 4) if ref.base.u32(o) == value]
    if hits:
        return ref.hack.u32(hits[0])
    made = lambda rom, o, p: (rom.u16(o) & 0xFF) << (rom.u16(p) >> 6 & 31) if rom.u16(o) >> 11 == 4 and rom.u16(p) >> 11 == 0 else None       # movs, lsls
    for o in range(at, at + n - 8, 2):
        for p in (o + 2, o + 4, o + 6):
            if made(ref.base, o, p) == value and ref.base.u16(p) & 7 == ref.base.u16(o) >> 8 & 7 and ref.base.u16(p) >> 6 & 31:
                return made(ref.hack, o, p)
    return None


SIGN = '''static void UpcClearSign(void)
{
    FillBgTilemapBufferRect_Palette0(0, 0, 0, 0, 14, 4);
    CopyBgTilemapBufferToVram(0);
}

// Ruby and Sapphire write a place's name into a small window with the first of the frames (upc)
static void UpcDrawSign(const u8 *name)
{
    u32 window = GetMapNamePopUpWindowId(), tile = 0x21D;
    u32 fontId = GetFontIdToFit(name, FONT_NORMAL, 0, 96);

    LoadWindowGfx(window, 0, tile, BG_PLTT_ID(14));
    FillBgTilemapBufferRect(0, tile, 0, 0, 1, 1, 14);
    FillBgTilemapBufferRect(0, tile + 1, 1, 0, 12, 1, 14);
    FillBgTilemapBufferRect(0, tile + 2, 13, 0, 1, 1, 14);
    FillBgTilemapBufferRect(0, tile + 3, 0, 1, 1, 2, 14);
    FillBgTilemapBufferRect(0, tile + 5, 13, 1, 1, 2, 14);
    FillBgTilemapBufferRect(0, tile + 6, 0, 3, 1, 1, 14);
    FillBgTilemapBufferRect(0, tile + 7, 1, 3, 12, 1, 14);
    FillBgTilemapBufferRect(0, tile + 8, 13, 3, 1, 1, 14);
    PutWindowTilemap(window);
    FillWindowPixelBuffer(window, PIXEL_FILL(1));
    AddTextPrinterParameterized(window, fontId, name, GetStringCenterAlignXOffset(fontId, name, 96), 1, TEXT_SKIP_DRAW, NULL);
    CopyWindowToVram(window, COPYWIN_FULL);
}

'''


def apply(ref: Ref, tree: Path, red: bool, dry: bool = False) -> dict:
    tree, rep, r = Path(tree), {}, ref.hack
    todo: dict[Path, str] = {}

    def edit(rel: str, what: str, *pairs: tuple[str, str], every: bool = False) -> None:
        f = tree / rel
        t = todo.get(f) or f.read_text()
        for a, b in pairs:
            if a not in t:
                rep.setdefault("issues", []).append(f"{what}: the engine's {rel} is not as expected, left as Emerald's")
                return
            t = t.replace(a, b) if every else t.replace(a, b, 1)
        todo[f] = t
        _diff(rep, "engine", what)

    # the Regis and the sealed chamber
    x = "gSaveBlock1Ptr->pos.x == {} && gSaveBlock1Ptr->pos.y == 23"
    edit("src/braille_puzzles.c", "Regirock's tomb: Strength in the middle", (x.format(6), x.format(10)), (x.format(5), x.format(9)), (x.format(7), x.format(11)))
    edit("src/braille_puzzles.c", "Relicanth first and Wailord last", ("MON_DATA_SPECIES_OR_EGG, 0) == SPECIES_WAILORD", "MON_DATA_SPECIES_OR_EGG, 0) == SPECIES_@"),
         ("MON_DATA_SPECIES_OR_EGG, 0) == SPECIES_RELICANTH", "MON_DATA_SPECIES_OR_EGG, 0) == SPECIES_WAILORD"), ("SPECIES_@", "SPECIES_RELICANTH"))
    tomb = '''    if ({})
    {{
        gSpecialVar_Result = GetCursorSelectionMonId();
        gFieldCallback2 = FieldCallback_PrepareFadeInFromMenu;
        gPostMenuFieldCallback = {};
        return TRUE;
    }}
'''
    edit("src/fldeff_rocksmash.c", "Regirock's tomb: not with Rock Smash", (tomb.format("ShouldDoBrailleRegirockEffect()", "SetUpPuzzleEffectRegirock") + "    else if (", "    if ("))
    edit("src/fldeff_strength.c", "Regirock's tomb: with Strength", ("bool32 SetUpFieldMove_Strength(void)\\n{\\n".replace("\\n", "\n"), "bool32 SetUpFieldMove_Strength(void)\n{\n" + tomb.format("ShouldDoBrailleRegirockEffect()", "SetUpPuzzleEffectRegirock") + "\n"),
         ("#include \"fldeff.h\"\n", "#include \"fldeff.h\"\n#include \"braille_puzzles.h\"\n"))
    edit("src/fldeff_flash.c", "Registeel's tomb: not with Flash", (tomb.format("ShouldDoBrailleRegisteelEffect()", "SetUpPuzzleEffectRegisteel") + "    else if (", "    if ("))
    edit("src/party_menu.c", "Registeel's tomb: with Fly", ("bool32 SetUpFieldMove_Fly(void)\n{\n", "bool32 SetUpFieldMove_Fly(void)\n{\n" + tomb.format("ShouldDoBrailleRegisteelEffect()", "SetUpPuzzleEffectRegisteel") + "\n"),
         ("            gPartyMenu.exitCallback = CB2_OpenFlyMap;\n", "            gPartyMenu.exitCallback = ShouldDoBrailleRegisteelEffect() ? CB2_ReturnToField : CB2_OpenFlyMap;\n"))
    head = (tree / "src/party_menu.c").read_text()
    if "braille_puzzles.h" not in head:
        edit("src/party_menu.c", "Registeel's tomb: with Fly", ('#include "party_menu.h"\n', '#include "party_menu.h"\n#include "braille_puzzles.h"\n'))
    # a box of braille goes with Ruby's `erasebox`
    edit("src/scrcmd.c", "braille closes with erasebox", ("static void CloseBrailleWindow(void)\n{\n", "static void CloseBrailleWindow(void)\n{\n    if (!sUpcBrailleOpen)\n        return;\n    sUpcBrailleOpen = FALSE;\n"),
         ("static void CloseBrailleWindow(void);\n", "static EWRAM_DATA bool8 sUpcBrailleOpen = FALSE;\nstatic void CloseBrailleWindow(void);\n"),
         ("    // Menu_EraseWindowRect(left, top, right, bottom);\n", "    CloseBrailleWindow();\n    if (right > 20)\n        HideFieldMessageBox();\n"),
         ("    u8 UNUSED right = ScriptReadByte(ctx);\n    u8 UNUSED bottom = ScriptReadByte(ctx);\n\n    CloseBraille", "    u8 right = ScriptReadByte(ctx);\n    u8 UNUSED bottom = ScriptReadByte(ctx);\n\n    CloseBraille"),
         ("    PutWindowTilemap(sBrailleWindowId);\n", "    PutWindowTilemap(sBrailleWindowId);\n    sUpcBrailleOpen = TRUE;\n"))

    if ref.faithful:
        edit("src/menu.c", "the sign with a place's name", ("AddWindowParameterized(0, 1, 1, 10, 3, 14, 0x107)", "AddWindowParameterized(0, 1, 1, 12, 2, 15, 0x107)"))
        edit("src/map_name_popup.c", "the sign with a place's name", ("GEN_5) ? 24 : 40)", "GEN_5) ? 24 : 32)"), ("if (++task->tPrintTimer > 30)", "if (++task->tPrintTimer > 1)"),
             *[("ClearStdWindowAndFrame(GetMapNamePopUpWindowId(), TRUE);", "UpcClearSign();")] * 2,
             ("    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]", "    if (OW_POPUP_GENERATION != GEN_5)\n    {\n        UpcDrawSign(withoutPrefixPtr);\n        return;\n    }\n\n    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]"),
             ("\nvoid ShowMapNamePopup(void)\n{", "\n" + SIGN + "void ShowMapNamePopup(void)\n{"), ('#include "text.h"\n', '#include "text.h"\n#include "text_window.h"\n'))
    # puzzles whose places are in the code
    shape, turn = ["L1", "L2", "L3", "L4", "T1", "T2", "T3", "T4"], [0, 90, 180, 270]
    f = tree / "src/rotating_gate.c"
    t = todo.get(f) or f.read_text()
    for n in ("Fortree", "TrickHouse"):
        a, k = ref.symbol(f"sRotatingGate_{n}PuzzleConfig"), ref.size(ref.at[f"sRotatingGate_{n}PuzzleConfig"]) // 8
        rows = [(r.s16(a + 8 * i), r.s16(a + 8 * i + 2), r.u8(a + 8 * i + 4), r.u8(a + 8 * i + 5)) for i in range(k)]
        m = re.search(rf"(sRotatingGate_{n}PuzzleConfig\[\] =\n\{{\n).*?(\n\}};)", t, re.S)
        if m and all(s < 8 and o < 4 for *_, s, o in rows):
            t = t[:m.end(1)] + "\n".join(f"    {{{px}, {py}, GATE_SHAPE_{shape[s]}, GATE_ORIENTATION_{turn[o]}}}," for px, py, s, o in rows) + t[m.start(2):]
            _diff(rep, "engine", f"turning gates ({n})")
    todo[f] = t
    a = ref.symbol("sMauvilleGymSwitchCoords")
    f = tree / "src/field_specials.c"
    t = todo.get(f) or f.read_text()
    m = re.search(r"(sMauvilleGymSwitchCoords\[\] =\n\{\n).*?(\n\};)", t, re.S)
    if m:
        todo[f] = t[:m.end(1)] + ",\n".join(f"    {{{r.u8(a + 2 * i) - 7} + MAP_OFFSET, {r.u8(a + 2 * i + 1) - 7} + MAP_OFFSET}}" for i in range(3)) + t[m.start(2):]
        _diff(rep, "engine", "switches of Mauville's Gym")

    # two pages in Ruby's Pokedex are up to six lines: they go on the one page in small letters
    f = tree / "src/pokedex.c"
    t, was = todo.get(f) or f.read_text(), "    PrintInfoScreenText(description, GetStringCenterAlignXOffset(FONT_NORMAL, description, DISPLAY_WIDTH), 95);\n}\n"
    if t.count(was) == 1:
        t = t.replace(was, """    if (owned && !POKEDEX_PLUS_HGSS) // UPC: Ruby's entries are longer
    {
        static const u8 sColours[] = {TEXT_COLOR_TRANSPARENT, TEXT_DYNAMIC_COLOR_6, TEXT_COLOR_LIGHT_GRAY};

        StringCopy(gStringVar4, description);
        if (CountLineBreaks(gStringVar4) > 3)
        {
            StripLineBreaks(gStringVar4);
            BreakStringAutomatic(gStringVar4, 228, 5, FONT_SMALL_NARROW, HIDE_SCROLL_PROMPT);
            AddTextPrinterParameterized4(0, FONT_SMALL_NARROW, 6, 94, 0, 0, sColours, TEXT_SKIP_DRAW, gStringVar4);
            return;
        }
    }
""" + was)
        todo[f] = t if '"line_break.h"' in t else t.replace('#include "global.h"\n', '#include "global.h"\n#include "line_break.h"\n', 1)
        _diff(rep, "engine", "long Pokedex entries")

    # in the shade people keep their light colours
    f = tree / "src/field_weather.c"
    t = todo.get(f) or f.read_text()
    m = re.search(r"sBasePaletteColorMapTypes\[32\] =\n\{.*?// sprite palettes\n(.*?)\};", t, re.S)
    if m:
        todo[f] = t[:m.start(1)] + m[1].replace("COLOR_MAP_DARK_CONTRAST", "COLOR_MAP_CONTRAST") + t[m.end(1):]

    # how far one sees in the dark: Ruby has fewer steps than Emerald
    f, at = tree / "src/field_screen_effect.c", ref.at.get("sFlashLevelPixelRadii")
    t = todo.get(f) or f.read_text()
    m = re.search(r"(sFlashLevelToRadius\[\] = \{ ).*?( \};)", t)
    if m and at is not None:
        at = ref.symbol("sFlashLevelPixelRadii")
        todo[f] = t[:m.end(1)] + ", ".join(str(r.u16(at + 2 * i)) for i in range(6)) + t[m.start(2):]
        _diff(rep, "engine", "sight in the dark")

    # Mauville's old men: in Ruby each has a number of its own that a hack can give to anybody, the engine only has the one that changes
    f, g = tree / "include/constants/event_objects.h", tree / "src/data/object_events/object_event_graphics_info_pointers.h"
    t, u = todo.get(f) or f.read_text(), todo.get(g) or g.read_text()
    men = [n for n in ("HIPSTER", "TRADER", "STORYTELLER", "GIDDY", "UNUSED_MAUVILLE_OLD_MAN_1", "UNUSED_MAUVILLE_OLD_MAN_2") if f"OBJ_EVENT_GFX_{n}," not in t]
    end = re.search(r"(gObjectEventGraphicsInfoPointers\[NUM_OBJ_EVENT_GFX\] = \{.*?)\n\};", u, re.S)
    if men and end and "    NUM_OBJ_EVENT_GFX,\n" in t:
        info = lambda n: "".join(w.title() for w in n.split("_"))
        todo[f] = t.replace("    NUM_OBJ_EVENT_GFX,\n", "".join(f"    OBJ_EVENT_GFX_{n},\n" for n in men) + "    NUM_OBJ_EVENT_GFX,\n", 1)
        todo[g] = u[:end.end(1)] + "".join(f"\n    [OBJ_EVENT_GFX_{n}] = &gObjectEventGraphicsInfo_{info(n)}," for n in men) + u[end.end(1):]

    # Pokemon named in the code
    big = [name("species", _literal(ref, "pokemon_size_record", v) or v) or d for v, d in ((306, "SPECIES_SHROOMISH"), (323, "SPECIES_BARBOACH"))]
    edit("src/pokemon_size_record.c", f"size records: {big[0]}, {big[1]}", ("(SPECIES_SEEDOT,", f"({big[0]},"), ("(SPECIES_LOTAD,", f"({big[1]},"), every=True)
    roams = name("species", _literal(ref, "roamer", 408 if red else 407) or 0) or ("SPECIES_LATIOS" if red else "SPECIES_LATIAS")
    edit("src/roamer.c", f"{roams} roams", ("""    if (gSpecialVar_0x8004 == 0) // Red
        TryAddRoamer(SPECIES_LATIAS, 40);
    else
        TryAddRoamer(SPECIES_LATIOS, 40);
""", f"    TryAddRoamer({roams}, 40);\n"))
    first = name("species", _literal(ref, "battle_controllers", 286) or 286) or "SPECIES_POOCHYENA"
    edit("src/battle_controllers.c", f"the first battle: {first}", ("CreateWildMon(SPECIES_ZIGZAGOON, 2);", f"CreateWildMon({first}, 2);"))
    if not dry:
        for f, t in todo.items():
            f.write_text(t)
        (tree / "src/upc_ruby.c").write_text(C)
        (tree / "data/scripts/upc_ruby.inc").write_text(SCRIPTS)
        from .emerald_scripts import add_include
        add_include(tree, "data/scripts/upc_ruby.inc")
        s = tree / "data/specials.inc"
        t = s.read_text()
        if "UpcBrailleWait" not in t:
            last = [m for m in re.finditer(r"^\s*def_special \w+[^\n]*\n", t, re.M)][-1]
            s.write_text(t[:last.end()] + "\tdef_special UpcBrailleWait\n\tdef_special UpcSkipOutbreakShow\n" + t[last.end():])
    return _finish(rep)
