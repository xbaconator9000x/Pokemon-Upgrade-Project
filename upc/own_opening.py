"""From switching on to the first step: the opening, the title screen and the speech that starts a new game, as the hack has them.

The expansion keeps FireRed's opening, title and Oak speech under the names pret/pokefirered gives them, so every picture, map and palette
in them can be the hack's own bytes. Converting them to the expansion's PNGs first would lose those of another size or layout."""
from __future__ import annotations

import re
from pathlib import Path

from .battle_look import lz77_length
from .resolve_strings import _esc

FOLDER = "graphics/upc_own/opening"
# the expansion's file, and where the original has the same things
FILES = {"src/intro_frlg.c": ("src/intro.c",), "src/title_screen_frlg.c": ("src/title_screen.c", "src/graphics.c"), "src/oak_speech.c": ("src/oak_speech.c",)}
_DECL = re.compile(r"^((?:static )?const u(\d+) (?:ALIGNED\(4\) )?(\w+)\[\]\s*=\s*)INC(?:GFX|BIN)_U\d+\([^)]*\);", re.M)
_LAYER = re.compile(r"(\.bg = ([12]),\s*\.charBaseIndex = )\d")
_THEIRS = re.compile(r'^(?:static )?(?:const u\d+|ALIGNED\(4\) const u\d+) (?:ALIGNED\(4\) )?(\w+)\[[^\]]*\]\s*=\s*INCBIN_U\d+\(\s*"([^"]+)"\)', re.M)


def _unpacked(rom: bytes, at: int) -> int:
    return int.from_bytes(rom[at + 1:at + 4], "little")


def pictures(o) -> dict[str, bytes]:
    """{name: the hack's bytes} for everything in those screens that the hack changed."""
    out = {}
    for names in FILES.values():
        for src in names:
            for name, path in _THEIRS.findall(o.source(src)):
                if name not in o.symbols or name in out or src.endswith("graphics.c") and not name.startswith("gGraphics_TitleScreen_"):
                    continue
                home, at = o.symbols[name][0] - 0x08000000, o.follow(o.symbols[name][0])
                if path.endswith(".lz"):
                    before, size = _unpacked(o.base, home), _unpacked(o.hack, at)
                    if o.hack[at] != 0x10 and before <= size <= before + 0x40:
                        # a head the console does not mind (it looks only at the size) but the expansion does
                        fixed = b"\x10" + before.to_bytes(3, "little") + o.hack[at + 4:at + 0x10000]
                        try:
                            out[name] = (raw := fixed[:lz77_length(fixed, 0)]) + bytes(-len(raw) % 4)
                        except (ValueError, IndexError):
                            pass
                        continue
                    try:
                        n = lz77_length(o.hack, at)
                    except (ValueError, IndexError):
                        continue                     # wiped: the hack has nothing there (see resolve.solo_logo)
                    was, new = o.base[home:home + lz77_length(o.base, home)], o.hack[at:at + n]
                    # these two are unpacked into a buffer of just their size
                    if not 0 < size <= 0x10000 or name in ("sGameFreakText_Gfx", "sGameFreakLogo_Gfx") and size > before:
                        continue
                else:
                    if not (o.root / path).is_file():
                        continue
                    n = (o.root / path).stat().st_size
                    was, new = o.base[home:home + n], o.hack[at:at + n]
                if new != was:
                    out[name] = new + bytes(-len(new) % 4)
    return out


def wiped(o) -> list[str]:
    """Title pictures the hack emptied (nothing is loaded there, and what lies under them stays)."""
    out = []
    for name in o.symbols:
        if name.startswith("gGraphics_TitleScreen_") and name.endswith(("Tiles", "Map")):
            at = o.follow(o.symbols[name][0])
            if o.hack[at:at + 4] == b"\x10\0\0\0":
                out.append(name)
    return out


def art(o, tree: Path, dry_run: bool = False) -> list[str]:
    tree, new, said = Path(tree), pictures(o), []
    for name in FILES:
        f = tree / name
        if not f.exists():
            continue
        done = []

        def put(m):
            if m.group(3) not in new:
                return m.group(0)
            done.append(m.group(3))
            path = f"{FOLDER}/{m.group(3)}.bin"
            if not dry_run:
                (tree / path).parent.mkdir(parents=True, exist_ok=True)
                (tree / path).write_bytes(new[m.group(3)])
            head = m.group(1) if "ALIGNED" in m.group(1) else m.group(1).replace(f"const u{m.group(2)} ", f"const u{m.group(2)} ALIGNED(4) ")
            return f'{head}INCBIN_U{m.group(2)}("{path}");'
        t = f.read_text()
        u = _DECL.sub(put, t)
        if "title" in name and "gGraphics_TitleScreen_GameTitleLogoTiles" in done:
            # a picture too large for its place runs into the next layer's in the hack too; what shows is what is loaded last
            u = _LAYER.sub(lambda m: f"{m[1]}{m[2]}", u)
        for w in wiped(o) if "title" in name else ():
            u = re.sub(r"\n +DecompressAndCopyTileDataToVram\(\d, " + w + r",[^\n]*", "", u)
        if u != t and not dry_run:
            f.write_text(u)
        if done:
            said.append(f"{Path(name).stem.replace('_frlg', '').replace('_', ' ')}: {len(set(done))} pictures and palettes, byte for byte the hack's")
    return said


def logo_sprite_palette(o, tree: Path, dry_run: bool = False) -> str | None:
    """FireRed colours the maker's logo and the word PRESENTS from one palette, named in two places. A hack can point only one of them elsewhere (Unbound)."""
    f = Path(tree) / "src/intro_frlg.c"
    at = [int.from_bytes(o.hack[a:a + 4], "little") - 0x08000000 for a in (0xEC984, 0x40BBF8)]
    if not f.exists() or any(o.base[a:a + 4] != (0x0840270C).to_bytes(4, "little") for a in (0xEC984, 0x40BBF8)) or any(not 0 < p < len(o.hack) - 32 for p in at):
        return None
    pals = [o.hack[p:p + 32] for p in at]
    t, row = f.read_text(), "    {sGameFreakLogo_Pal, PALTAG_GF},"
    if pals[0] == pals[1] or t.count(row) != 1 or any(b & 0x80 for b in pals[1][1::2]):
        return None
    m = re.search(r"^static const u16 (?:ALIGNED\(4\) )?sGameFreakLogo_Pal\[\][^\n]*\n", t, re.M)
    if not m:
        return None
    if not dry_run:
        (Path(tree) / FOLDER).mkdir(parents=True, exist_ok=True)
        (Path(tree) / FOLDER / "logo_sprites.bin").write_bytes(pals[1])
        f.write_text(t[:m.end()] + f'static const u16 ALIGNED(4) sUpcLogoSprites_Pal[] = INCBIN_U16("{FOLDER}/logo_sprites.bin");\n' + t[m.end():].replace(row, "    {sUpcLogoSprites_Pal, PALTAG_GF},"))
    return "the maker's sprites in colours of their own"


def _species(o, tree: Path, number: int) -> str | None:
    """The expansion's constant for a species the hack names by number; None for an empty one."""
    from .species_names import hack_names, norm, tree_species
    from .rom import Rom
    name = hack_names(Rom(o.hack)).get(number)
    return tree_species(tree).get(norm(name)) if name else None


def _imm(o, at: int, was: int) -> int | None:
    """The small number an instruction loads, when the hack changed only the number."""
    b, h = (int.from_bytes(r[at:at + 2], "little") for r in (o.base, o.hack))
    return h & 0xFF if b == was and h != b and h >> 8 == b >> 8 else None


def code(o, tree: Path, dry_run: bool = False) -> list[str]:
    """The numbers the hack changed in those screens: whose cry the title has, how long it waits, who comes out of Oak's ball."""
    tree, said = Path(tree), []
    title, oak = tree / "src/title_screen_frlg.c", tree / "src/oak_speech.c"
    film = tree / "src/intro_frlg.c"
    if film.exists() and o.hack[0xBC] == 0 and o.hack[0xECE1C:0xECE24] == o.base[0xECE1C:0xECE24]:
        # FireRed 1.0 forgets this word; hacks that brought it back changed the code here
        t = film.read_text()
        u = t.replace("            GFScene_CreatePresentsSprite();\n", "", 1)
        if u != t:
            u = u.replace("static void GFScene_CreatePresentsSprite(void)\n{", "static void UNUSED GFScene_CreatePresentsSprite(void)\n{", 1)
            said.append("no PRESENTS under the maker's name, as in FireRed 1.0")
            if not dry_run:
                film.write_text(u)
    if title.exists():
        t = u = title.read_text()
        if (n := _imm(o, 0x791EE, 0x2006)) is not None:
            who = _species(o, tree, n)
            if who:
                u = re.sub(r"#define TITLE_SPECIES SPECIES_\w+", f"#define TITLE_SPECIES {who}", u)
                said.append(f"the title screen's cry is {who.removeprefix('SPECIES_').title()}'s")
            else:
                u = u.replace("            PlayCry_Normal(TITLE_SPECIES, 0);\n", "")
                said.append("no cry on the title screen")
        # `ble` made `b`: the title screen stays until START
        if o.base[0x78C04:0x78C06] == b"\x05\xdd" and o.hack[0x78C05] == 0xE0:
            u = u.replace("    if (data[0] >= 2700)\n    {\n        sTitleScreenTimerTaskId", "    if (FALSE) // UPC: the hack's title screen waits for ever\n    {\n        sTitleScreenTimerTaskId")
            said.append("the title screen waits for START, without going back to the opening")
        if u != t and not dry_run:
            title.write_text(u)
    if oak.exists():
        t = u = oak.read_text()
        n = _imm(o, 0x130F4C, 0x201D)
        if n is not None:
            who = _species(o, tree, n)
            if who:
                u = u.replace("#define INTRO_SPECIES SPECIES_NIDORAN_F", f"#define INTRO_SPECIES {who}")
                said.append(f"{who.removeprefix('SPECIES_').title()} comes out of the ball in the opening speech")
            else:
                u = u.replace("            PlayCry_Normal(INTRO_SPECIES, 0);\n", "").replace(
                    "    gTasks[taskId].tNidoranFSpriteId = spriteId;\n", "    gTasks[taskId].tNidoranFSpriteId = spriteId;\n    gSprites[spriteId].oam.objMode = ST_OAM_OBJ_WINDOW; // UPC: nothing to see, as in the hack\n")
                said.append("nothing comes out of the ball in the opening speech")
        # FireRed's letters are 14 high, the expansion's 16: without this the last line of a full page is cut off (the sum wraps at 256)
        u = re.sub(r"(AddTextPrinterParameterized4\([^;]*FONT_NORMAL, \d, \d, 1, )([01])(, sTextColor_)", lambda m: f"{m[1]}(u8)({m[2]} - 2){m[3]}", u)
        # the word that names what follows the empty screen: a hack goes past the controls guide by naming the next part there
        if o.base[0x12EE8C:0x12EE90] == b"\xb1\xf0\x12\x08" and o.hack[0x12EE8C:0x12EE90] == b"\x3d\xf3\x12\x08":
            before = u
            u, n = re.subn(r"        FillBgTilemapBufferRect_Palette0\(1, 0xD00F, 0,  0, 30, 2\);\n(?:.*\n){2}        ControlsGuide_LoadPage1\(\);\n(.*\n).*CreateTextCursorSprite.*\n",
                           r"\1", u, count=1)
            v = u.replace("        BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);\n        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_MODE_0 |", "        SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_MODE_0 |", 1)
            v = v.replace("        PlayBGM(MUS_RG_NEW_GAME_INSTRUCT);\n        gTasks[taskId].func = Task_ControlsGuide_HandleInput;", "        gTasks[taskId].func = Task_PikachuIntro_LoadPage1; // UPC: no controls guide", 1)
            if n and v != u:
                u = v
                said.append("no controls guide before the speech")
            else:
                u = before
        if (n := _imm(o, 0x12FDA4, 0x2030)) is not None:
            u = re.sub(r"(CreateFadeInTask\(taskId, 2\);\n\s+tTimer = )48;", rf"\g<1>{n};", u, count=1)
        if u != t and not dry_run:
            oak.write_text(u)
    return said


def intro_mon(o, tree: Path, dry_run: bool = False) -> str | None:
    """The very picture the opening speech shows: a hack that gave its games' species a new list of pictures often left the old one here."""
    from .export_tilesets import lz77_compress
    from .resolve import lz77_decompress
    f = Path(tree) / "src/oak_speech.c"
    if not f.exists() or "INTRO_SPECIES" not in (t := f.read_text()) or "UPC: nothing to see" in t:
        return None
    word = lambda a: int.from_bytes(o.hack[a:a + 4], "little") - 0x08000000
    try:
        pic, pal = word(word(0x130FA0)), word(word(0x130FA4))
        raw, colours = o.hack[pic:pic + lz77_length(o.hack, pic)], lz77_decompress(o.hack, pal)
        if _unpacked(o.hack, pic) not in (0x800, 0x1000) or len(colours) != 32:
            return None
        if _unpacked(o.hack, pic) == 0x800:        # the expansion plays the second picture as it comes out: without one it would vanish
            raw = lz77_compress(lz77_decompress(o.hack, pic) * 2)
    except (ValueError, IndexError):
        return None
    u, n = re.subn(r"    LoadSpecialPokePic\(MonSpritesGfxManager_GetSpritePtr\(MON_SPR_GFX_MANAGER_A, 0\), INTRO_SPECIES, 0, TRUE\);\n    LoadSpritePaletteWithTag\([^\n]*, INTRO_SPECIES\);\n",
                   "    DecompressDataWithHeaderWram(sUpcIntroMon_Gfx, MonSpritesGfxManager_GetSpritePtr(MON_SPR_GFX_MANAGER_A, 0));\n    LoadSpritePaletteWithTag(sUpcIntroMon_Pal, INTRO_SPECIES);\n", t)
    if n != 1:
        return None
    u = u.replace("static void CreateNidoranFSprite(u8 taskId)\n{", f'static const u32 sUpcIntroMon_Gfx[] = INCBIN_U32("{FOLDER}/intro_mon.4bpp.lz");\nstatic const u16 sUpcIntroMon_Pal[] = INCBIN_U16("{FOLDER}/intro_mon.gbapal");\n\n'
                  "static void CreateNidoranFSprite(u8 taskId)\n{", 1)
    if not dry_run:
        d = Path(tree) / FOLDER
        d.mkdir(parents=True, exist_ok=True)
        (d / "intro_mon.4bpp.lz").write_bytes(raw + bytes(-len(raw) % 4))
        (d / "intro_mon.gbapal").write_bytes(colours)
        f.write_text(u)
    return "the opening speech's own picture of its Pokémon"


def naming(o, tree: Path, dry_run: bool = False) -> str | None:
    """The keys in the bar over the naming screen: at the right, in the hack's words."""
    f, w = Path(tree) / "src/naming_screen.c", o.words("gText_MoveOkBack")
    if not f.exists() or not w:
        return None
    t = f.read_text()
    u = re.sub(r'(sText_MoveOkBack\[\] = _\()"[^"]*"', lambda m: f'{m[1]}"{_esc(w.replace("DPAD_ANY", "DPAD_NONE"))}"', t)
    u = re.sub(r"(AddTextPrinterParameterized3\(sNamingScreen->windows\[WIN_BANNER\], FONT_SMALL, )\d+, \d(, color, 0, sText_MoveOkBack\))", r"\1DISPLAY_WIDTH - 4 - GetStringWidth(FONT_SMALL, sText_MoveOkBack, 0), 0\2", u)
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "the naming screen's keys"


RIVAL_STEP, RIVAL_NAME = 0x13059A, 0x130348       # the YES branch after the player's name; where the usual edit keeps the name it gives him
_NO_RIVAL = bytes.fromhex("014830604ee0b1011308")   # ldr r0, =the step that moved the rival's picture; str r0, [r6]; b end


def rival(o, tree: Path, dry_run: bool = False) -> str | None:
    """A speech that never asks for the rival's name. A much shared edit (Rocket Edition, Jessie and James, Unbound): YES to the player's own name
    slides his picture back to the middle, writes a fixed name for the rival and goes on to the last words."""
    from .own_menus import decode
    f = Path(tree) / "src/oak_speech.c"
    if not f.exists() or o.hack[RIVAL_STEP:RIVAL_STEP + len(_NO_RIVAL)] != _NO_RIVAL:
        return None
    at = int.from_bytes(o.hack[RIVAL_NAME:RIVAL_NAME + 4], "little") - 0x08000000
    raw = o.hack[at:at + 8] if 0 < at < len(o.hack) - 8 else b""
    name = decode(raw[:raw.find(b"\xff") + 1]) if 0 < raw.find(b"\xff") < 8 else None
    t = f.read_text()
    head = "static void Task_OakSpeech_HandleConfirmNameInput(u8 taskId)\n{"
    was = re.compile(r"            ClearDialogWindowAndFrame\(WIN_INTRO_TEXTBOX, TRUE\);\n            CreateFadeInTask\(taskId, 2\);\n"
                     r"            gTasks\[taskId\]\.func = Task_OakSpeech_FadeOutPlayerPic;\n")
    if not name or head not in t or len(was.findall(t)) != 1 or "Task_UpcOakSpeech_SlidePlayerBack" in t:
        return None
    if not dry_run:
        t = was.sub("            StringCopy(gSaveBlock1Ptr->rivalName, sUpcFixedRivalName); // the hack never asks for it\n"
                    "            gTasks[taskId].func = Task_UpcOakSpeech_SlidePlayerBack;\n", t)
        t = t.replace(head, f'''static const u8 sUpcFixedRivalName[] = _("{_esc(name)}");

static void Task_UpcOakSpeech_SlidePlayerBack(u8 taskId)
{{
    s16 *data = gTasks[taskId].data;

    if (tTrainerPicPosX < 0)
    {{
        tTrainerPicPosX += 2;
        gSpriteCoordOffsetX -= 2;
        ChangeBgX(2, 0x200, BG_COORD_ADD);
    }}
    else
    {{
        tTrainerPicPosX = 0;
        tTrainerPicFadeState = 1; // the next step waits for a fade, and there is none here
        gTasks[taskId].func = Task_OakSpeech_LetsGo;
    }}
}}

''' + head, 1)
        # nothing leads here any more
        t = re.sub(r"^(static void Task_OakSpeech_FadeOutPlayerPic\(u8(?: taskId)?\))", r"UNUSED \1", t, flags=re.M)
        f.write_text(t)
    return f"the opening speech does not ask for the rival's name (he is {name})"


NAMES = {"sMaleNameChoices": 19, "sFemaleNameChoices": 21, "sRivalNameChoices": 4}


def name_choices(o, tree: Path, dry_run: bool = False) -> str | None:
    """The ready-made names: the rival's list, and those the player's empty name is filled with (Ghost Grey asks for happiness: Fame, Love, Power, Nothing)."""
    from .own_menus import decode
    f = Path(tree) / "src/oak_speech.c"
    if not f.exists():
        return None
    t, said = f.read_text(), []

    def read(rom: bytes, at: int, n: int) -> list[bytes] | None:
        out = []
        for i in range(n):
            a = int.from_bytes(rom[at + 4 * i:at + 4 * i + 4], "little") - 0x08000000
            raw = rom[a:a + 8] if 0 < a < len(rom) - 8 else b""
            if b"\xff" not in raw:
                return None
            out.append(raw[:raw.index(b"\xff") + 1])
        return out
    for table, n in NAMES.items():
        m = re.search(rf"static const u8 \*const {table}\[\] =\n\{{\n.*?\n\}};\n", t, re.S)
        if not m or table not in o.symbols or "COMPOUND_STRING" in m[0]:
            continue
        home, at = o.symbols[table][0] - 0x08000000, o.follow(o.symbols[table][0])
        n = min(n, len(set(re.findall(r"gNameChoice_\w+", m[0].split("#else")[0] + m[0].split("#endif")[-1]))))
        was, new = read(o.base, home, n), read(o.hack, at, n)
        if not new or new == was or None in (words_ := [decode(x) for x in new]):
            continue
        body = "\n".join(f'    COMPOUND_STRING("{_esc(w)}"),' for w in words_)
        t = t.replace(m[0], f"static const u8 *const {table}[] =\n{{\n{body}\n}};\n")
        said.append("the rival's" if "Rival" in table else "the player's")
    if not said:
        return None
    if not dry_run:
        f.write_text(t)
    return f"the ready-made names the opening speech offers ({' and '.join(dict.fromkeys(said))})"


KEY_HANDLER = 0x3E23D0       # sKeyboardKeyHandlers: what a letter key does


def lowercase(o, tree: Path, dry_run: bool = False) -> str | None:
    """FireRed's keyboard stays on capitals. The expansion turns to small letters after the first one, as the hacks built on CFRU do: they replaced what a letter key does."""
    f = Path(tree) / "include/config/general.h"
    if not f.exists() or o.hack[KEY_HANDLER:KEY_HANDLER + 4] != o.base[KEY_HANDLER:KEY_HANDLER + 4]:
        return None
    t = f.read_text()
    u = re.sub(r"(#define AUTO_LOWERCASE_KEYBOARD\s+)GEN_LATEST", r"\1GEN_3", t)
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "the naming screen's keyboard stays on capitals"


# the expansion's name: the original's, and the size
NAMING_ART = {"sPCIconOff_Gfx": ("sPCIconOff_Gfx", 0xC0), "sPCIconOn_Gfx": ("sPCIconOn_Gfx", 0xC0), "sRival_Gfx": ("sRival_Gfx", 0x900), "sRival_Pal": ("gNamingScreenRival_Pal", 32)}


def naming_icons(o, tree: Path, dry_run: bool = False) -> str | None:
    """The rival's and the PC's picture beside the name, when the hack drew its own (Ghost Grey: a question mark)."""
    f = Path(tree) / "src/naming_screen.c"
    if not f.exists():
        return None
    t = u = f.read_text()
    for name, (theirs, size) in NAMING_ART.items():
        if theirs not in o.symbols:
            continue
        home, at = o.symbols[theirs][0] - 0x08000000, o.follow(o.symbols[theirs][0])
        new = o.hack[at:at + size]
        if len(new) != size or new == o.base[home:home + size]:
            continue
        path = f"{FOLDER}/naming_{name}.bin"
        v = re.sub(rf"^(static )(const u(\d+)) ({name}\[\] = )INCGFX_U\d+\([^)]*\);", rf'\1\2 ALIGNED(4) \4INCBIN_U\3("{path}");', u, flags=re.M)
        if v != u and not dry_run:
            (Path(tree) / path).parent.mkdir(parents=True, exist_ok=True)
            (Path(tree) / path).write_bytes(new)
        u = v
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "the naming screen's own icons"


def words(o, tree: Path, dry_run: bool = False) -> list[str]:
    """The top bar's words of the controls guide, which the expansion keeps under names of its own."""
    f = Path(tree) / "src/strings.c"
    if not f.exists():
        return []
    t = u = f.read_text()
    for theirs, ours in (("gText_Controls", "gText_Controls"), ("gText_ABUTTONNext", "gText_Next"), ("gText_ABUTTONNext_BBUTTONBack", "gText_NextBack")):
        if new := o.words(theirs):
            u = re.sub(rf'(const u8 {ours}\[\] = _\()"[^"]*"', lambda m: f'{m[1]}"{_esc(new)}"', u)
    if u != t and not dry_run:
        f.write_text(u)
    return ["the words of the guide's top bar"] if u != t else []


def apply(o, tree: Path, dry_run: bool = False) -> list[str]:
    """All of it, and no engine makers' picture between the splash and the film: they are named in the credits instead."""
    from . import own_credits, own_title
    said = art(o, tree, dry_run) + code(o, tree, dry_run) + [x for x in (own_title.apply(o, tree, dry_run),) if x] + words(o, tree, dry_run) + [x for x in (logo_sprite_palette(o, tree, dry_run), intro_mon(o, tree, dry_run), naming(o, tree, dry_run), naming_icons(o, tree, dry_run), rival(o, tree, dry_run), name_choices(o, tree, dry_run), lowercase(o, tree, dry_run)) if x]
    f = Path(tree) / "include/config/general.h"
    if f.exists() and own_credits.engine(tree, dry_run):
        t = f.read_text()
        u = re.sub(r"(#define EXPANSION_INTRO\s+)TRUE", r"\1FALSE", t)
        if u != t:
            if not dry_run:
                f.write_text(u)
            said.append("no PRET and RHH picture at start-up (both are named in the credits)")
    return said
