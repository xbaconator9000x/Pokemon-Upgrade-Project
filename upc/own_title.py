"""A title screen the hack drew with code of its own: Pokemon Unbound's, built up out of layers between white flashes.

FireRed's title screen fades one picture in and slides the words over it. This one loads an outline, the words and a second layer, shows them one after
another with a white flash each, then swaps the outline for the finished picture and puts two moving sprites on it. The loads are straight-line code, so
they are followed instruction by instruction (`calls`), and the layers, palettes, sprites and waits are read from the ROM. Other titles are left to
`own_opening`."""
from __future__ import annotations

import re
import struct
from pathlib import Path

FOLDER = "graphics/upc_own/opening"
LOAD_PALETTE, TILES, CREATE, UNFADED = 0x080703ED, 0x080F6879, 0x0807741D, 0x020371F8


def _w(rom: bytes, at: int) -> int:
    return int.from_bytes(rom[at:at + 4], "little")


def calls(rom: bytes, at: int, n: int = 200, depth: int = 0, regs: list[int] | None = None) -> list[tuple[int, list[int], int]]:
    """Every (routine, r0-r3, first word on the stack) that straight-line Thumb code at `at` calls through a register; a branch or a return ends it."""
    r, sp, out, stop = list(regs or [0] * 8), {}, [], at + 2 * n
    while at < stop:
        h = int.from_bytes(rom[at:at + 2], "little")
        d = h >> 8 & 7
        if h >> 11 == 0b00100:
            r[d] = h & 0xFF
        elif h >> 11 == 0b00110:
            r[d] = r[d] + (h & 0xFF) & 0xFFFFFFFF
        elif h >> 11 == 0:                                     # lsls, and movs between low registers
            r[h & 7] = r[h >> 3 & 7] << (h >> 6 & 31) & 0xFFFFFFFF
        elif h >> 6 == 0b0100001001:
            r[h & 7] = -r[h >> 3 & 7] & 0xFFFFFFFF
        elif h >> 9 == 0b0001110:
            r[h & 7] = r[h >> 3 & 7] + (h >> 6 & 7) & 0xFFFFFFFF
        elif h >> 11 == 0b01001:
            r[d] = _w(rom, (at + 4 & ~3) + 4 * (h & 0xFF))
        elif h >> 11 == 0b10010:
            sp[h & 0xFF] = r[d]
        elif h >> 11 == 0b11110:
            low = int.from_bytes(rom[at + 2:at + 4], "little")
            off = ((h & 0x7FF) << 11 | low & 0x7FF) << 1
            to = at + 4 + (off - (1 << 23) if off & 1 << 22 else off)
            if not 0 <= to < len(rom) - 2:
                break
            v = int.from_bytes(rom[to:to + 2], "little")
            if v & 0xFF87 == 0x4700:
                out.append((r[v >> 3 & 7], r[:4], sp.get(0, 0)))
            elif depth < 2:
                out += calls(rom, to, n, depth + 1, r)
            at += 2
        elif h >> 9 == 0b1011110 or h >> 12 == 0b1101 or h >> 11 == 0b11100 or h & 0xFF00 == 0x4700:
            break
        at += 2
    return out


def _lz(rom: bytes, v: int) -> bytes | None:
    from .own_opening import _unpacked
    p = v - 0x08000000
    if not 0 < p < len(rom) - 4 or rom[p] != 0x10 or not 0x20 <= int.from_bytes(rom[p + 1:p + 4], "little") <= 0x10000:
        return None
    n = _unpacked(rom, p)
    return rom[p:p + n] + bytes(-n % 4) if n else None


def _anim(rom: bytes, table: int) -> list[tuple[int, int]] | None:
    p = table - 0x08000000
    if not 0 < p < len(rom) - 4 or not 0 < (p := _w(rom, p) - 0x08000000) < len(rom) - 200:
        return None
    out = []
    for i in range(48):
        v = _w(rom, p + 4 * i)
        if v & 0xFFFF == 0xFFFE:
            return out
        if v & 0xFFFF == 0xFFFF:
            return None
        out.append((v & 0xFFFF, v >> 16 & 63))
    return None


def find(o) -> dict | None:
    from .own_start_menu import _hook
    from .resolve import lz77_decompress
    H = o.hack
    first, last, fade, blink = (_hook(o, a) for a in (0x789F0, 0x79648, 0x78DA4, 0x7941C))
    if None in (first, last, fade, blink):
        return None
    # the hook at the loads is `bl` to the routine and a jump back
    seq = calls(H, first)
    tiles, maps, pals, sprites = {}, {}, {}, []
    for fn, r, mode in seq:
        if fn == LOAD_PALETTE and r[2] and r[2] % 32 == 0 and r[1] < 256 and 0 < (p := r[0] - 0x08000000) < len(H) - r[2]:
            pals[r[1]] = H[p:p + r[2]]
        elif fn == TILES and r[0] < 4 and (raw := _lz(H, r[1])):
            (maps if mode else tiles)[r[0]] = raw
        elif fn == 0x0800F035:
            sprites.append(r[0] - 0x08000000)
    if set(tiles) != {0, 1, 2} or set(maps) != {0, 1, 2} or 0 not in pals or len(sprites) != 2:
        return None
    # skipping: a task swaps the outline for the finished picture and makes the sprites
    task = next((r[0] - 0x08000001 for fn, r, _ in calls(H, last + 0x14) if fn == CREATE), None)
    if task is None:
        return None
    seq = calls(H, task + 0x1C)
    final = {bool(mode): _lz(H, r[1]) for fn, r, mode in seq if fn == TILES and r[0] == 1}
    made = [r for fn, r, _ in seq if fn == 0x08006F8D]
    if set(final) != {True, False} or None in final.values() or len(made) != 2:
        return None
    shown = []
    for r in made:
        p = r[0] - 0x08000000
        tag, pal, oam, anims = struct.unpack_from("<HHII", H, p)
        a = _anim(H, anims)
        s = next((q for q in sprites if _w(H, q + 4) >> 16 == tag), None)
        if a is None or s is None or _w(H, s + 12) & 0xFFFF != pal:
            return None
        o0, o1 = struct.unpack_from("<HH", H, oam - 0x08000000)
        sheet, at = _lz(H, _w(H, s)), _w(H, s + 8) - 0x08000000
        if not sheet or not 0 < at < len(H) - 32 or _w(H, at) != 0x2010:
            return None
        shown.append({"tag": tag, "x": r[1], "y": r[2], "shape": o0 >> 14, "size": o1 >> 14, "anim": a, "sheet": sheet, "bytes": _w(H, s + 4) & 0xFFFF, "pal": bytes(lz77_decompress(H, at))})
    # the waits between the flashes: `cmp r3, #n; ble`
    waits = [H[p] for p in range(fade, fade + 0x140, 2) if H[p + 1] == 0x2B and H[p + 3] == 0xDD and H[p] > 10]
    lit = [v for p in range(blink & ~3, blink + 0x140, 4) if 0 <= (v := _w(H, p) - UNFADED) < 0x200]
    at = _w(H, 0x789E8) - 0x08000000
    if len(waits) != 3 or not lit or not 0 < at < len(H) - 16:
        return None
    layers = [_w(H, at + 4 * i) for i in range(4)]
    return {"tiles": tiles, "maps": maps, "pals": pals, "final": final, "sprites": shown, "waits": waits, "layers": layers, "blink": (min(lit) // 2, 160, 4)}


def _body(t: str, name: str, new: str) -> str:
    m = re.search(rf"^static void {name}\([^;{{]*\)\n\{{\n.*?^\}}\n", t, re.M | re.S)
    head = t[m.start():t.index("{", m.start())]
    return t[:m.start()] + head + "{\n" + new + "}\n" + t[m.end():]


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    f = Path(tree) / "src/title_screen_frlg.c"
    if not f.exists() or "sUpcTitle" in (t := f.read_text()):
        return None
    g = find(o)
    if g is None:
        return None
    files, decl = {}, ["// UPC: the hack's own title screen: layers shown one after another with a white flash, then the finished picture and two sprites"]

    def data(name: str, raw: bytes, bits: int = 32):
        files[f"{FOLDER}/title_{name}.bin"] = raw
        decl.append(f'static const u{bits} ALIGNED(4) sUpcTitle_{name}[] = INCBIN_U{bits}("{FOLDER}/title_{name}.bin");')
    for b in range(3):
        data(f"Tiles{b}", g["tiles"][b])
        data(f"Map{b}", g["maps"][b])
    data("FinalTiles", g["final"][False])
    data("FinalMap", g["final"][True])
    for at, raw in g["pals"].items():
        data(f"Pal{at}", raw, 16)
    for i, s in enumerate(g["sprites"]):
        data(f"Sprite{i}", s["sheet"])
        data(f"SpritePal{i}", s["pal"], 16)
        frames = ",\n".join(f"    ANIMCMD_FRAME({a}, {n})" for a, n in s["anim"])
        decl += [f"static const union AnimCmd sUpcTitleAnim{i}_0[] = {{\n{frames},\n    ANIMCMD_JUMP(0),\n}};",
                 f"static const union AnimCmd *const sUpcTitleAnim{i}[] = {{sUpcTitleAnim{i}_0}};",
                 f"static const struct OamData sUpcTitleOam{i} = {{.shape = {s['shape']}, .size = {s['size']}, .priority = 0}};",
                 f"static const struct CompressedSpriteSheet sUpcTitleSheet{i} = {{sUpcTitle_Sprite{i}, {s['bytes']:#x}, {s['tag']:#x}}};",
                 f"static const struct SpritePalette sUpcTitleSpritePal{i} = {{sUpcTitle_SpritePal{i}, {s['tag']:#x}}};",
                 f"static const struct SpriteTemplate sUpcTitleTemplate{i} = {{.tileTag = {s['tag']:#x}, .paletteTag = {s['tag']:#x}, .oam = &sUpcTitleOam{i}, "
                 f".anims = sUpcTitleAnim{i}, .affineAnims = gDummySpriteAffineAnimTable, .callback = SpriteCallbackDummy}};"]
    pals = "".join(f"    LoadPalette(sUpcTitle_Pal{at}, {at}, {len(raw)});\n" for at, raw in g["pals"].items())
    made = "".join(f"    CreateSprite(&sUpcTitleTemplate{i}, {s['x']}, {s['y']}, 0);\n" for i, s in enumerate(g["sprites"]))
    decl.append(f"""
static void UpcTitle_Palettes(void)
{{
{pals}}}

static void UpcTitle_FinalPicture(void)
{{
    HideBg(1);
    HideBg(2);
    DecompressAndCopyTileDataToVram(1, sUpcTitle_FinalTiles, 0, 0, 0);
    DecompressAndCopyTileDataToVram(1, sUpcTitle_FinalMap, 0, 0, 1);
{made}}}

static void Task_UpcTitle_ShowFinal(u8 taskId)
{{
    if (!FreeTempTileDataBuffersIfPossible())
    {{
        ShowBg(0);
        ShowBg(1);
        DestroyTask(taskId);
    }}
}}

static void UpcTitle_Flash(void)
{{
    BlendPalettesGradually(PALETTES_ALL, 1, 16, 0, RGB(30, 30, 31), 0, 0);
}}
""")
    mark = "void CB2_InitTitleScreenFrlg(void)\n"
    t = t.replace(mark, "\n".join(decl) + "\n" + mark, 1)
    loads = "        UpcTitle_Palettes();\n" + "".join(
        f"        DecompressAndCopyTileDataToVram({b}, sUpcTitle_{k}{b}, 0, 0, {n});\n" for b in (1, 0, 2) for k, n in (("Tiles", 0), ("Map", 1))) + "".join(
        f"        LoadCompressedSpriteSheet(&sUpcTitleSheet{i});\n        LoadSpritePalette(&sUpcTitleSpritePal{i});\n" for i in range(2))
    t = re.sub(r"(    case 1:\n)        LoadPalette\(gGraphics_TitleScreen_GameTitleLogoPals.*?(?=        LoadSpriteGfxAndPals\(\);)", lambda m: m[1] + loads, t, count=1, flags=re.S)
    t = _body(t, "SetTitleScreenScene_FlashSprite", "    gScanlineEffect.state = 3;\n    SetTitleScreenScene(data, TITLESCREENSCENE_FADEIN);\n")
    a, b, c = g["waits"]
    t = _body(t, "SetTitleScreenScene_FadeIn", f"""    switch (tState)
    {{
    case 0:
        HideBg(0);
        HideBg(2);
        HideBg(3);
        ShowBg(1);
        BlendPalettesGradually(PALETTES_ALL, 1, 16, 0, RGB_BLACK, 0, 0);
        data[2] = 0;
        tState++;
        break;
    case 1:
    case 3:
    case 5:
        if (++data[2] > (tState == 1 ? {a} : tState == 3 ? {b} : {c}))
        {{
            data[2] = 0;
            tHasCreatedBlankSprite = TRUE;
            UpcTitle_Flash();
            tState++;
        }}
        break;
    case 2:
        ShowBg(2);
        tState++;
        break;
    case 4:
        ShowBg(0);
        tState++;
        break;
    case 6:
        UpcTitle_FinalPicture();
        ShowBg(1);
        tState++;
        break;
    case 7:
        if (!IsBlendPalettesGraduallyTaskActive(0) && !gPaletteFade.active && !FreeTempTileDataBuffersIfPossible())
            SetTitleScreenScene(data, TITLESCREENSCENE_RUN);
        break;
    }}
""")
    t = _body(t, "LoadMainTitleScreenPalsAndResetBgs", """    DestroyBlendPalettesGraduallyTask();
    ResetPaletteFadeControl();
    UpcTitle_Palettes();
    ResetBgPositions();
    ClearGpuRegBits(REG_OFFSET_DISPCNT, DISPCNT_WIN0_ON | DISPCNT_WIN1_ON | DISPCNT_OBJWIN_ON);
    HideBg(3);
    if (gTasks[FindTaskIdByFunc(Task_TitleScreenMain)].data[1] < 7 || gTasks[FindTaskIdByFunc(Task_TitleScreenMain)].data[0] != TITLESCREENSCENE_FADEIN)
        UpcTitle_FinalPicture();
    CreateTask(Task_UpcTitle_ShowFinal, 255);
    UpcTitle_Flash();
""")
    to, frm, n = g["blink"]
    i0 = t.index("static void Task_TitleScreen_BlinkPressStart(u8 taskId)\n{")
    i1 = t.index("static void SignalEndTitleScreenPaletteSomethingTask", i0)
    s = t[i0:i1].replace("i < 5", f"i < {n}").replace("BG_PLTT_ID(15) + 1 + i", f"{to} + i").replace("gGraphics_TitleScreen_BackgroundPals[6]", "RGB_BLACK")
    s = s.replace("gGraphics_TitleScreen_BackgroundPals[1 + i]", f"sUpcTitle_Pal0[{frm} + i]").replace("0x00008000", f"1 << {to // 16}")
    t = t[:i0] + s + t[i1:]
    t = t.replace("        m4aSongNumStart(MUS_TITLE);", "        HideBg(3);\n        m4aSongNumStart(MUS_TITLE);", 1)
    rows = "".join(f"    {{.bg = {v & 3}, .charBaseIndex = {v >> 2 & 3}, .mapBaseIndex = {v >> 4 & 31}, .screenSize = {v >> 9 & 3}, .paletteMode = {v >> 11 & 1}, "
                   f".priority = {v >> 12 & 3}, .baseTile = {v >> 14 & 0x3FF}}},\n" for v in g["layers"])
    t = re.sub(r"(static const struct BgTemplate sBgTemplates\[\] = \{\n).*?^\};", lambda m: m[1] + rows + "};", t, count=1, flags=re.S | re.M)
    if not dry_run:
        for p, raw in files.items():
            (Path(tree) / p).parent.mkdir(parents=True, exist_ok=True)
            (Path(tree) / p).write_bytes(raw)
        f.write_text(t)
    return "title screen: the hack's own, built up in layers between white flashes, with its two moving sprites"

