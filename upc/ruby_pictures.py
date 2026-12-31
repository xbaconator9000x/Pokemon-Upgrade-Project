"""Ruby's people and trainers as it drew them, in the files the expansion builds Emerald's from.

Emerald drew some of Ruby's sprites anew (the heroes' clothes, the nurse, Team Magma), under other names in the source. So this goes by what a number shows:
each frame of a Ruby sprite is compared with the frame the expansion shows for the same number."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from . import resolve_interface as ri
from .emerald_base import Ref, name
from .export_learnsets import _diff, _finish
from .export_tilesets import gba_pal_to_jasc, jasc_to_gba_pal, png_to_tiles, read_png, tiles_to_png

OBJ = "src/data/object_events/"
FRONT_PICS, BACK_PICS = 83, ("TRAINER_PIC_BRENDAN", "TRAINER_PIC_MAY", "TRAINER_PIC_WALLY")


class Sheet:
    """A picture of frames, each `w` by `h` tiles."""
    def __init__(self, tree: Path, rel: str, w: int, h: int):
        self.f, self.w, self.h = tree / rel, w, h
        raw = self.f.read_bytes()
        self.cols = read_png(raw)[0] // 8
        self.tiles = bytearray(png_to_tiles(raw))
        self.across = max(1, self.cols // w)
        self.count = self.across * (len(self.tiles) // 32 // self.cols // h)
        self.changed = False

    def _spots(self, i: int):
        x, y = i % self.across * self.w, i // self.across * self.h
        return [32 * ((y + r) * self.cols + x + c) for r in range(self.h) for c in range(self.w)]

    def frame(self, i: int) -> bytes:
        return b"".join(bytes(self.tiles[o:o + 32]) for o in self._spots(i))

    def put(self, i: int, raw: bytes) -> bool:
        if self.frame(i) == raw:
            return False
        for k, o in enumerate(self._spots(i)):
            self.tiles[o:o + 32] = raw[32 * k:32 * k + 32]
        self.changed = True
        return True


def _colours(png: bytes) -> bytes:
    """The colours a picture carries itself, as the game holds them."""
    at = png.index(b"PLTE")
    rgb = png[at + 4:at + 4 + min(48, int.from_bytes(png[at - 4:at], "big"))].ljust(48, b"\0")
    return b"".join(struct.pack("<H", rgb[i] >> 3 | rgb[i + 1] >> 3 << 5 | rgb[i + 2] >> 3 << 10) for i in range(0, 48, 3))


def _pics(tree: Path) -> dict[str, list[str]]:
    """The expansion's sprite -> its picture files (the heroes' are two put together: walking, running)."""
    out = {}
    for n, body in re.findall(r"(gObjectEventPic_\w+)\[\]\s*=\s*INC\w+\((.*?)\);", (tree / OBJ / "object_event_graphics.h").read_text()):
        files = re.findall(r'"(graphics/[^"]+)\.(?:png|4bpp)"', body)
        out[n] = [f + ".png" for f in files]
    return out


def _tables(tree: Path) -> dict[str, list[tuple[str, int]] | str]:
    """sPicTable_X -> (sprite, frame) one by one, or the sprite alone when the frames are taken in order."""
    out: dict[str, list[tuple[str, int]] | str] = {}
    for n, body in re.findall(r"(sPicTable_\w+)\[\]\s*=\s*\{(.*?)\n\};", (tree / OBJ / "object_event_pic_tables.h").read_text(), re.S):
        if m := re.search(r"overworld_ascending_frames\((\w+)", body):
            out[n] = m[1]
        else:
            out[n] = [(p or q, int(i or 0)) for p, i, q in re.findall(r"overworld_frame\((\w+),\s*\d+,\s*\d+,\s*(\d+)\)|obj_frame_tiles\((\w+)\)", body)]
    return out


def objects(ref: Ref, tree: Path, dry: bool = False) -> dict:
    tree, r, rep = Path(tree), ref.hack, {"left": []}
    pics, tables = _pics(tree), _tables(tree)
    info_file = tree / OBJ / "object_event_graphics_info.h"
    infos = info_text = info_file.read_text()
    shows = dict(re.findall(r"\[(OBJ_EVENT_GFX_\w+)\]\s*=\s*&(gObjectEventGraphicsInfo_\w+)", (tree / OBJ / "object_event_graphics_info_pointers.h").read_text()))
    tags = {n: int(v, 16) for n, v in re.findall(r"#define (OBJ_EVENT_PAL_TAG_\w+)\s+(0x[0-9A-Fa-f]+)", (tree / "include/constants/event_objects.h").read_text())}
    tag_name = {v: n for n, v in reversed(list(tags.items()))}
    sheets: dict[str, Sheet] = {}
    done: dict[str, int] = {}
    pointers = ref.symbol("gObjectEventGraphicsInfoPointers")
    for i in range(ref.size(ref.at["gObjectEventGraphicsInfoPointers"]) // 4):
        n, at = name("gfx", i), r.ptr_at(pointers + 4 * i)
        info = shows.get(n or "")
        block = info and re.search(rf"{info} = \{{.*?\n\}};", infos, re.S)
        if at is None or not block or n in done:
            continue
        done[n] = i
        field = lambda k: (re.search(rf"\.{k} = (\w+)", block[0]) or [None, None])[1]
        w, h, images = r.u16(at + 8), r.u16(at + 10), r.ptr_at(at + 28)
        size = w * h // 2
        if images is None:
            continue
        table = tables.get(field("images"))
        if (str(w), str(h)) != (field("width"), field("height")) or table is None:
            rep["left"].append(f"{n}: Ruby's is {w} by {h}, the engine's {field('width')} by {field('height')}")
            continue
        frames = []
        home = ref.size(images) // 8 if images in ref.names else 40
        while len(frames) < min(home, 64) and (a := r.ptr_at(images + 8 * len(frames))) is not None and r.u16(images + 8 * len(frames) + 4) == size:
            frames.append(a)
        if isinstance(table, str):
            table = [(table, k) for k in range(len(frames))]
        if len(frames) != len(table):
            rep["left"].append(f"{n}: {len(frames)} frames, the engine has {len(table)}")
            continue
        touched = False
        for (pic, k), a in zip(table, frames):
            for rel in pics.get(pic, []):
                sh = sheets.get(rel) or sheets.setdefault(rel, Sheet(tree, rel, w // 8, h // 8))
                if k < sh.count:
                    touched |= sh.put(k, r.raw(a, size))
                    break
                k -= sh.count
        tag = tag_name.get(r.u16(at + 2))
        if tag and tag != field("paletteTag") and field("paletteTag") in tags:
            new = re.sub(r"\.paletteTag = \w+", f".paletteTag = {tag}", block[0], count=1)
            infos = infos.replace(block[0], new)
            touched = True
        if touched:
            _diff(rep, "people and things", n)
    pal_files = dict(re.findall(r"(gObjectEventPal_\w+)\[\]\s*=\s*INC\w+\(\"(graphics/[^\"]+)\.(?:pal|gbapal)\"", (tree / OBJ / "object_event_graphics.h").read_text()))
    uses = {t: p for p, t in re.findall(r"\{(gObjectEventPal_\w+),\s*(OBJ_EVENT_PAL_TAG_\w+)\}", (tree / "src/event_object_movement.c").read_text())}
    at = ref.symbol("sObjectEventSpritePalettes")
    for i in range(64):
        p, tag = r.ptr_at(at + 8 * i), r.u16(at + 8 * i + 4)
        if p is None or tag == 0x11FF:
            break
        f = pal_files.get(uses.get(tag_name.get(tag, ""), ""))
        f = f and tree / (f + ".pal")
        if f and f.is_file() and jasc_to_gba_pal(f.read_text())[2:] != (now := r.raw(p, 32))[2:]:
            _diff(rep, "colours", tag_name[tag])
            if not dry:
                f.write_text(gba_pal_to_jasc(now), newline="")
    if not dry:
        for sh in sheets.values():
            if sh.changed:
                sh.f.write_bytes(tiles_to_png(bytes(sh.tiles), None, sh.cols))
        if infos != info_text:
            info_file.write_text(infos)
    return _finish(rep)


def trainers(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """The pictures of trainers in battle, front and back."""
    tree, r, rep = Path(tree), ref.hack, {}
    t = (tree / "src/data/graphics/trainers.h").read_text()
    files = dict(re.findall(r"(gTrainer\w+)\[\]\s*=\s*INC\w+\(\"(graphics/trainers/[^\"]+)\"", t))
    def write(n: str, side: str, tiles: bytes, colours: bytes) -> None:
        m = re.search(rf"\[{n}\] =\s*\{{.*?\.{side}Pic = \w+\((?:\d+, )?(\w+), (\w+)", t, re.S)
        pic, pal = (files.get(x) for x in m.groups()) if m else (None, None)
        if not pic or not pal or not (tree / pic).is_file():
            rep.setdefault("not_in_tree", []).append(f"{n} ({side})")
            return
        old = png_to_tiles((tree / pic).read_bytes())
        if side == "front":
            tiles = tiles[:len(old)]                                     # a hack's picture can be longer; the game shows the first 64
        if len(old) != len(tiles):
            rep.setdefault("issues", []).append(f"{n} ({side}): {len(tiles) // 32} tiles, the engine's has {len(old) // 32}")
            return
        was = jasc_to_gba_pal((tree / pal).read_text()) if pal.endswith(".pal") else _colours((tree / pal).read_bytes())
        if old != tiles or was[2:] != colours[2:32]:
            _diff(rep, side, n)
            if not dry:
                (tree / pic).write_bytes(tiles_to_png(tiles, colours[:32], 8))
                if pal.endswith(".pal"):
                    (tree / pal).write_text(gba_pal_to_jasc(colours[:32]), newline="")
                elif pal != pic:
                    (tree / pal).write_bytes(tiles_to_png(png_to_tiles((tree / pal).read_bytes()), colours[:32], read_png((tree / pal).read_bytes())[0] // 8))
    done = set()
    a, b = ref.symbol("gTrainerFrontPicTable"), ref.symbol("gTrainerFrontPicPaletteTable")
    for i in range(FRONT_PICS):
        n = name("pic", i)
        if not n or n in done or i in (9, 69) and ref.full:              # two of Ruby's that nobody uses
            continue
        done.add(n)
        try:
            write(n, "front", ri.lz77_decompress(r.data, r.ptr_at(a + 8 * i)), ri.lz77_decompress(r.data, r.ptr_at(b + 8 * i)))
        except (ValueError, IndexError, TypeError, struct.error) as e:
            rep.setdefault("issues", []).append(f"{n}: {e}")
    a, b = ref.symbol("gTrainerBackPicTable"), ref.symbol("gTrainerBackPicPaletteTable")
    for i, n in enumerate(BACK_PICS):
        p, c = r.ptr_at(a + 8 * i), r.ptr_at(b + 8 * i)
        if p is not None and c is not None:
            try:
                write(n, "back", ri.lz77_decompress(r.data, p), ri.lz77_decompress(r.data, c))
            except (ValueError, IndexError, struct.error) as e:
                rep.setdefault("issues", []).append(f"{n}: {e}")
    return _finish(rep)


def windows(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """The message box (Ruby's is blue) and the frames to choose from in the options."""
    tree, r, rep, d = Path(tree), ref.hack, {}, Path(tree) / "graphics/text_window"
    def put(f: Path, tiles: bytes, colours: bytes, what: str) -> None:
        old = f.read_bytes()
        if png_to_tiles(old) != tiles or _colours(old)[2:] != colours[2:]:
            _diff(rep, "window frames", what)
            if not dry:
                f.write_bytes(tiles_to_png(tiles, colours, read_png(old)[0] // 8))
    f = d / "message_box.png"
    was, blue = _colours(f.read_bytes()), r.raw(ref.symbol("gFontDefaultPalette"), 32)
    ink = blue[2:4] + blue[16:18]                                       # what is written and its shadow: darker than Emerald's
    put(f, r.raw(ref.symbol("gDialogueFrame_Gfx"), 32 * 14), was[:4] + ink + b"".join(blue[2 * i:2 * i + 2] for i in (2, 5, 3, 7, 4, 6, 9)) + blue[22:30] + was[30:], "message box")   # ruby.COLOURS
    for n, mine in (("std_menu", ink), ("main_menu_text", b"\0\0" + ink[2:])):
        g = tree / f"graphics/interface/{n}.pal"
        have = jasc_to_gba_pal(g.read_text())
        if have[4:8] != mine:
            _diff(rep, "window frames", f"colour of the text ({n})")
            if not dry:
                g.write_text(gba_pal_to_jasc(have[:4] + mine + have[8:]), newline="")
    # the Pokedex is the same drawing in Emerald, in green and yellow instead of blue and orange
    for sym, n in (("gPokedexMenu_Pal", "bg_hoenn"), ("sPokedexSearchPalette", "search_results_bg"), ("sNationalPokedexPalette", "bg_national"), ("gPokedexMenuSearch_Pal", "search_menu")):
        g = tree / f"graphics/pokedex/{n}.pal"
        old = g.read_text().replace("\r", "").split("\n")[3:]
        have = b"".join(jasc_to_gba_pal("\n\n\n" + "\n".join(old[i:i + 16]).rstrip()) for i in range(0, len(old) - 1, 16))
        mine = r.raw(ref.symbol(sym), len(have))
        if have != mine:
            _diff(rep, "window frames", f"colours of the Pokedex ({n})")
            if not dry:
                g.write_text("\r\n".join(["JASC-PAL", "0100", str(len(mine) // 2), *(l for i in range(0, len(mine), 32) for l in gba_pal_to_jasc(mine[i:i + 32]).split("\r\n")[3:19])]) + "\r\n", newline="")
    for n in range(1, 21):
        put(d / f"{n}.png", r.raw(ref.symbol(f"gTextWindowFrame{n}_Gfx"), 32 * 9), r.raw(ref.symbol(f"gTextWindowFrame{n}_Pal"), 32), str(n))
    return _finish(rep)


BIRCH = {"Welcome": "Welcome", "ThisIsPokemon": "Pokemon", "WorldInhabitedByPokemon": "MainSpeech", "AndYouAre": "AndYouAre", "AreYouBoyOrGirl": "BoyOrGirl", "WhatsYourName": "WhatsYourName",
         "SoItsPlayer": "SoItsPlayer", "AhOkayYouArePlayer": "YourePlayer", "AreYouReady": "AreYouReady"}


NAME_MENU = '''
// Ruby and Sapphire offer a few names before they ask for one (upc)
static void Task_UpcRuby_ChooseName(u8 taskId)
{
    s8 choice = Menu_ProcessInput();

    if (choice == MENU_NOTHING_CHOSEN)
        return;
    PlaySE(SE_SELECT);
    if (choice == 0)
    {
        BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);
        gTasks[taskId].func = Task_NewGameBirchSpeech_StartNamingScreen;
        return;
    }
    NewGameBirchSpeech_ClearGenderWindow(2, 1);
    if (choice == MENU_B_PRESSED)
    {
        gTasks[taskId].func = Task_NewGameBirchSpeech_BoyOrGirl;
        return;
    }
    NewGameBirchSpeech_SetDefaultPlayerName(choice - 1);
    gTasks[taskId].func = Task_NewGameBirchSpeech_SoItsPlayerName;
}

static void UpcRuby_ShowNames(void)
{
    const struct MenuAction *names = gSaveBlock2Ptr->playerGender == MALE ? sUpcRuby_MaleNames : sUpcRuby_FemaleNames;

    DrawMainMenuWindowBorder(&sNewGameBirchSpeechTextWindows[2], 0xF3);
    FillWindowPixelBuffer(2, PIXEL_FILL(1));
    PrintMenuTable(2, ARRAY_COUNT(sUpcRuby_MaleNames), names);
    InitMenuInUpperLeftCornerNormal(2, ARRAY_COUNT(sUpcRuby_MaleNames), 0);
    PutWindowTilemap(2);
    CopyWindowToVram(2, COPYWIN_FULL);
}
'''


def _speech_as_in_ruby(ref: Ref, t: str, rep: dict) -> str:
    """What the screens of the main menu and the speech do another way in Emerald: the menu's dark background, the player's own frame around
    what is said, and the names to choose from."""
    from . import text as textmod
    t = t.replace("BLDCNT_EFFECT_DARKEN | BLDCNT_TGT1_BG0);", "BLDCNT_EFFECT_DARKEN | BLDCNT_TGT1_BG0 | BLDCNT_TGT1_OBJ | BLDCNT_TGT1_BD);")
    t = t.replace("palette = RGB(12, 12, 12);", "palette = RGB_BLACK;")               # the words of the main menu
    box = "        .tilemapLeft = 2,\n        .tilemapTop = 15,\n        .width = 27,\n        .height = 4,\n"
    frame = "DrawDialogFrameWithCustomTile(0, TRUE, BIRCH_DLG_BASE_TILE_NUM);"
    if t.count(box) == 1 and frame in t:
        t = t.replace(box, "        .tilemapLeft = 3,\n        .tilemapTop = 14,\n        .width = 24,\n        .height = 4,\n").replace(frame, "DrawMainMenuWindowBorder(&sNewGameBirchSpeechTextWindows[0], 0xF3);\n        FillWindowPixelBuffer(0, PIXEL_FILL(1));\n        PutWindowTilemap(0);\n        CopyWindowToVram(0, COPYWIN_FULL);")
        _diff(rep, "introduction", "frame")
    r, lists = ref.hack, []
    for who, table in (("Male", "gMalePresetNames"), ("Female", "gFemalePresetNames")):
        at = ref.symbol(table)
        said = [textmod.to_source(r.data[p:r.data.index(b"\xff", p) + 1])[0].removesuffix("$") if (p := r.ptr_at(at + 8 * i)) is not None else "" for i in range(5)]
        if not all(said) or any('"' in x or len(x) > 20 for x in said):
            return t
        lists.append((who, said))
    ask = "        gTasks[taskId].func = Task_NewGameBirchSpeech_WaitPressBeforeNameChoice;\n"
    after = re.search(r"^void NewGameBirchSpeech_SetDefaultPlayerName\(u8 nameId\)\n\{.*?^\}\n", t, re.S | re.M)
    if ask not in t or not after or "Task_UpcRuby_ChooseName" in t:
        return t
    code = "".join(f"static const struct MenuAction sUpcRuby_{who}Names[] =\n{{\n" + "".join(f'    {{COMPOUND_STRING("{n}"), {{NULL}}}},\n' for n in said) + "};\n\n" for who, said in lists)
    t = t[:after.end()] + "\n" + code.rstrip("\n") + "\n" + NAME_MENU + t[after.end():]
    t = t.replace(ask, "    {\n        UpcRuby_ShowNames();\n        gTasks[taskId].func = Task_UpcRuby_ChooseName;\n    }\n", 1)
    first = re.search(r"^static void Task_NewGameBirchSpeech_WaitPressBeforeNameChoice\(u8 taskId\)\n\{.*?^\}\n\n", t, re.S | re.M)
    t = t[:first.start()] + t[first.end():]
    t = re.sub(r"^static void Task_NewGameBirchSpeech_WaitPressBeforeNameChoice\(u8\);\n", "static void Task_UpcRuby_ChooseName(u8);\nstatic void UpcRuby_ShowNames(void);\n", t, count=1, flags=re.M)
    for who, said in lists:                                                      # the naming screen starts from one of them too
        t = re.sub(rf"(static const u8 \*const s{who}PresetNames\[\] = \{{\n).*?(\n\}};)", lambda m: m[1] + ",\n".join(f'    COMPOUND_STRING("{n}")' for n in said[1:]) + m[2], t, count=1, flags=re.S)
    _diff(rep, "introduction", "names")
    return t.replace("NewGameBirchSpeech_SetDefaultPlayerName(Random() % NUM_PRESET_NAMES);", "NewGameBirchSpeech_SetDefaultPlayerName(0);")


def birch(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """What Professor Birch says at the start, the Pokemon he shows and the colours behind him."""
    from . import text as textmod
    tree, r, rep = Path(tree), ref.hack, {}
    f = tree / "data/text/birch_speech.inc"
    t = f.read_text()
    for mine, theirs in BIRCH.items():
        at = ref.symbol("gBirchSpeech_" + mine)
        end = r.data.find(b"\xff", at, at + 1500)
        m = re.search(rf"^gText_Birch_{theirs}::\n((?:\t\.string [^\n]*\n)+)", t, re.M)
        if end < 0 or not m:
            continue
        said, bad = textmod.to_source(r.data[at:end + 1])
        old = "".join(re.findall(r'"(.*)"', m[1])).removesuffix("$")
        tail = re.search(r"(?:\\p|\\n|\\l)*$", old)[0]
        said = re.sub(r"(?:\\p|\\n|\\l)*$", "", said)
        if bad or '"' in said or said == old.removesuffix(tail):
            continue
        parts = [p for p in re.split(r"(?<=\\n)|(?<=\\l)|(?<=\\p)", said + tail) if p] or [""]
        _diff(rep, "introduction", theirs)
        t = t[:m.start(1)] + "".join(f'\t.string "{p}"\n' for p in parts) + '\t.string "$"\n' + t[m.end(1):]
    pals = {"bg0": ref.symbol("gUnknown_081E764C"), "bg1": ref.symbol("gUnknown_081E764C") + 32, "bg2": ref.symbol("gUnknown_081E795C")}
    for n, at in pals.items():
        g = tree / f"graphics/birch_speech/{n}.pal"
        if jasc_to_gba_pal(g.read_text()) != r.raw(at, 32):
            _diff(rep, "introduction", n)
            if not dry:
                g.write_text(gba_pal_to_jasc(r.raw(at, 32)), newline="")
    shadow, m = tree / "graphics/birch_speech/shadow.png", tree / "graphics/birch_speech/map.bin"
    tiles, cells = ri.lz77_decompress(r.data, ref.symbol("gBirchIntroShadowGfx")), ri.lz77_decompress(r.data, ref.symbol("gUnknown_081E7834"))
    if len(cells) == m.stat().st_size and m.read_bytes() != cells or png_to_tiles(shadow.read_bytes()) != tiles:
        _diff(rep, "introduction", "ground")
        if not dry:
            m.write_bytes(cells)
            shadow.write_bytes(tiles_to_png(tiles, None, read_png(shadow.read_bytes())[0] // 8))
    table = ref.at["gMonFrontPicTable"]
    azurill = next(o for o in range(ref.at["CB2_InitMainMenu"] & ~3, ref.at["CB2_InitMainMenu"] + 0x4000, 4) if ref.base.u32(o) == 0x08000000 + table + 8 * 350)
    who = name("species", (r.u32(azurill) - 0x08000000 - ref.symbol("gMonFrontPicTable")) // 8 & 0xFFFF)
    g = tree / "src/main_menu.c"
    code = _speech_as_in_ruby(ref, g.read_text(), rep)
    if who:
        _diff(rep, "introduction", who)
        code = code.replace("SPECIES_LOTAD", who)
    if not dry:
        f.write_text(t)
        g.write_text(code)
    return _finish(rep)


MOVING = {"General0": "primary/general/anim/flower", "InsideBuilding0": "primary/building/anim/tv_turned_on", "Mauville0": "secondary/mauville/anim/flower_1", "Mauville1": "secondary/mauville/anim/flower_2",
          "Pacifidlog0": "secondary/pacifidlog/anim/log_bridges", "Rustboro1": "secondary/rustboro/anim/fountain"}       # drawn anew for Emerald
STILL = ("Dewford", "Slateport", "Sootopolis")                          # they move in Emerald only


def moving_tiles(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """Flowers, water, the television: the frames the engine keeps for Emerald's tiles become Ruby's."""
    tree, rep, have = Path(tree), {}, {}
    f = tree / "src/tileset_anims.c"
    t = f.read_text()
    for rel in dict.fromkeys(re.findall(r'"(data/tilesets/[^"]+\.png)"', t)):
        if (tree / rel).is_file() and "frlg" not in rel:
            have.setdefault(bytes(png_to_tiles((tree / rel).read_bytes())), rel)
    for n, at in ref.at.items():
        m = re.fullmatch(r"gTilesetAnims_(\w+)_Frame(\d+)", n)
        if not m or "Unused" in n:
            continue
        size = ref.size(at) & ~31
        rel = f"data/tilesets/{MOVING[m[1]]}/{m[2]}.png" if m[1] in MOVING else next((have[ref.base.raw(at, k)] for k in range(size, 0, -32) if ref.base.raw(at, k) in have), None)
        if not rel or not (tree / rel).is_file():
            rep.setdefault("not_in_tree", []).append(n)
            continue
        old = (tree / rel).read_bytes()
        was = bytes(png_to_tiles(old))
        now = ref.hack.raw(ref.symbol(n), len(was))
        if now != was:
            _diff(rep, "moving tiles", rel[len("data/tilesets/"):-4])
            if not dry:
                (tree / rel).write_bytes(tiles_to_png(now, None, read_png(old)[0] // 8))
    for n in STILL:
        a = f"sSecondaryTilesetAnimCallback = TilesetAnim_{n};"
        if a in t:
            t = t.replace(a, f"sSecondaryTilesetAnimCallback = FALSE ? TilesetAnim_{n} : NULL; // UPC: nothing moves there in Ruby and Sapphire")
            _diff(rep, "moving tiles", f"{n} stands still")
    if not dry:
        f.write_text(t)
    return _finish(rep)


def doors(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """How doors open. The two lists have Ruby's doors in one order; a door the hack put in another place gets that place."""
    tree, r, rep = Path(tree), ref.hack, {}
    f = tree / "src/field_door.c"
    t = f.read_text()
    labels = {n: int(v, 0) for n, v in re.findall(r"#define (METATILE_\w+)\s+(0x[0-9A-Fa-f]+|\d+)", (tree / "include/constants/metatile_labels.h").read_text())}
    body = t[t.index("sDoorAnimGraphicsTable[] ="):]
    rows = [m.groups() for x in re.findall(r"\n    \{\n(.*?)\n    \}", body[:body.index("BattleFrontier_Door_Elevator")], re.S)
            if (m := re.search(r"\.metatileNum = (\w+),.*?(?:\.tiles = |DOOR_SIZE_1x2, )(\w+),\s*\.palettes = (\w+)", x, re.S))]
    a, base = ref.symbol("gDoorAnimGraphicsTable"), ref.at["gDoorAnimGraphicsTable"]
    for i in range(ref.size(base) // 12):
        was, now = ref.base.u16(base + 12 * i), r.u16(a + 12 * i)
        tiles, pals = r.ptr_at(a + 12 * i + 4), r.ptr_at(a + 12 * i + 8)
        k = i if i < len(rows) and labels.get(rows[i][0]) == was else next((k for k, x in enumerate(rows) if labels.get(x[0]) == was and k > i), -1)
        if tiles is None or pals is None or k < 0:
            if tiles is not None:
                rep.setdefault("not_in_tree", []).append(f"door {i} ({was:#x})")
            continue
        label, sheet, colours = rows[k]
        png = re.search(rf'{sheet}\[\] = INCGFX_\w+\("([^"]+)"', t)
        if png and (tree / png[1]).is_file():
            raw = (tree / png[1]).read_bytes()
            s = Sheet(tree, png[1], 2, 4)
            new = b"".join(r.raw(tiles + 256 * k, 256) for k in range(3))
            if s.count == 3 and any([s.put(k, new[256 * k:256 * k + 256]) for k in range(3)]):
                _diff(rep, "doors", label)
                if not dry:
                    s.f.write_bytes(tiles_to_png(bytes(s.tiles), None, s.cols))
        want = ", ".join(map(str, r.raw(pals, 8)))
        m = re.search(rf"({colours}\[\] = \{{)([^}}]*)(\}})", t)
        if m and re.sub(r"\s", "", m[2]).rstrip(",") != want.replace(" ", ""):
            _diff(rep, "door colours", label)
            t = t[:m.start(2)] + want + t[m.end(2):]
        if now != was:
            _diff(rep, "door places", label)
            t = t.replace(f".metatileNum = {label},", f".metatileNum = {now:#x},", 1)
    if not dry:
        f.write_text(t)
    return _finish(rep)
