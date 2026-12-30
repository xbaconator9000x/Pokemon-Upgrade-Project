"""Ruby's and Sapphire's title screen. Emerald's is built the same way (logo, a legendary Pokemon that glows, a moving layer over it), so the engine's
routine stays and shows this game's pictures and colours; and the film before it stops before Emerald's Rayquaza comes."""
from __future__ import annotations

from pathlib import Path

from .emerald_base import Ref
from .export_learnsets import _diff, _finish

DIR = "graphics/title_screen/rs"
PACKED = {"logo": "gUnknown_08E9D8CC", "logo_map": "gUnknown_08E9F7E4", "version": "gVersionTiles", "press_start": "gTitleScreenPressStart_Gfx",
          "shine": "sLogoShineTiles", "mon": "sLegendaryMonPixelData", "mon_map": "sLegendaryMonTilemap", "backdrop_map": "sBackdropTilemap"}
PLAIN = {"colours": ("gUnknown_08E9F624", 0x1C0), "mon_colours": ("sLegendaryMonPalettes", 64), "shine_colours": ("gTitleScreenLogoShinePalette", 32)}


def packed(d: bytes, at: int) -> bytes:
    """The LZ77 data at `at`, as it lies there."""
    if d[at] != 0x10:
        raise ValueError(f"no packed picture at {at:06X}")
    size, o, n = int.from_bytes(d[at + 1:at + 4], "little"), at + 4, 0
    while n < size:
        flags, o = d[o], o + 1
        for b in range(8):
            if n >= size:
                break
            if flags << b & 0x80:
                n, o = n + (d[o] >> 4) + 3, o + 2
            else:
                n, o = n + 1, o + 1
    return d[at:o].ljust((o - at + 3) & ~3, b"\0")


def apply(ref: Ref, tree: Path, red: bool, dry: bool = False) -> dict:
    tree, rep = Path(tree), {}
    f, g = tree / "src/title_screen.c", tree / "src/intro.c"
    t, d = f.read_text(), ref.hack.data
    if "sRs_Logo" in t:
        return _finish(rep)
    raw = {k: packed(d, ref.symbol(s)) for k, s in PACKED.items()} | {k: ref.hack.raw(ref.symbol(s), n) for k, (s, n) in PLAIN.items()}
    c = lambda k: "sRs_" + k.title().replace("_", "")
    decl = "// UPC: the game's own title screen\n" + "".join(f'static const {"u16" if k in PLAIN else "u32"} {c(k)}[] = INCBIN_{"U16" if k in PLAIN else "U32"}("{DIR}/{k}.bin");\n' for k in raw)
    glow = "RGB(0, 0, light)" if red else "RGB(light, 0, 0)"
    edits = [
        ("// const rom data\n", "// const rom data\n" + decl),
        ("DecompressDataWithHeaderVram(gTitleScreenPokemonLogoGfx,", f"DecompressDataWithHeaderVram({c('logo')},"),
        ("DecompressDataWithHeaderVram(gTitleScreenPokemonLogoTilemap,", f"DecompressDataWithHeaderVram({c('logo_map')},"),
        ("LoadPalette(gTitleScreenBgPalettes, BG_PLTT_ID(0), 15 * PLTT_SIZE_4BPP);",
         f"LoadPalette({c('colours')}, BG_PLTT_ID(0), sizeof({c('colours')}));\n        LoadPalette({c('mon_colours')}, BG_PLTT_ID(14), sizeof({c('mon_colours')}));"),
        ("DecompressDataWithHeaderVram(sTitleScreenRayquazaGfx,", f"DecompressDataWithHeaderVram({c('mon')},"),
        ("DecompressDataWithHeaderVram(sTitleScreenRayquazaTilemap,", f"DecompressDataWithHeaderVram({c('mon_map')},"),
        ("        DecompressDataWithHeaderVram(sTitleScreenCloudsGfx, (void *)(BG_CHAR_ADDR(3)));\n", ""),
        ("DecompressDataWithHeaderVram(gTitleScreenCloudsTilemap,", f"DecompressDataWithHeaderVram({c('backdrop_map')},"),
        ("gReservedSpritePaletteCount = 9;", "gReservedSpritePaletteCount = 14;"),
        ("LoadPalette(gTitleScreenEmeraldVersionPal, OBJ_PLTT_ID(0), PLTT_SIZE_4BPP);", f"LoadPalette({c('colours')}, OBJ_PLTT_ID(0), sizeof({c('colours')}));"),
        ("BGCNT_PRIORITY(2) | BGCNT_CHARBASE(3) | BGCNT_SCREENBASE(27)", "BGCNT_PRIORITY(2) | BGCNT_CHARBASE(2) | BGCNT_SCREENBASE(27)"),
        (".data = gTitleScreenEmeraldVersionGfx,", f".data = {c('version')},"),
        (".data = gTitleScreenPressStartGfx,", f".data = {c('press_start')},"),
        (".data = gTitleScreenPressStartPal,", f".data = {c('shine_colours')},"),
        ("BLDALPHA_BLEND(6, 15)", "BLDALPHA_BLEND(15, 16)"),
        ("gBattle_BG1_Y = gTasks[taskId].tBg1Y / 2;", "gBattle_BG1_Y = gTasks[taskId].tBg1Y;"),
        ("#define START_BANNER_X 128", "#define START_BANNER_X 120"),
        ("    x -= 64;\n    for (i = 0; i < NUM_PRESS_START_FRAMES;", "    x -= 32;\n    for (i = 0; i < NUM_PRESS_START_FRAMES;"),
        ("#define NUM_PRESS_START_FRAMES 5", "#define NUM_PRESS_START_FRAMES 3"),
        ("    sAnim_PressStart_3,\n    sAnim_PressStart_4,\n", ""),
        ("        s32 intensity = Cos(frameNum, Q_8_8(0.5)) + Q_8_8(0.5);\n        u32 r = 31 - Q_8_8_TO_INT(intensity * 31);\n        u32 g = 31 - Q_8_8_TO_INT(intensity * 22);\n        u32 b = 12;\n\n        u16 color = RGB(r, g, b);\n",
         f"        u32 light = (frameNum >> 2) & 31;\n        if ((frameNum >> 2) & 32)\n            light = 31 - light;\n        u16 color = {glow};\n"),
    ]
    edits += [(f"static const union AnimCmd sAnim_PressStart_{i}[] =\n{{\n    ANIMCMD_FRAME({4 * i + 1}, 4),", f"static const union AnimCmd sAnim_PressStart_{i}[] =\n{{\n    ANIMCMD_FRAME({4 * i}, 4),") for i in range(3)]
    edits += [(f"static const union AnimCmd sAnim_PressStart_{i}[] =\n{{\n    ANIMCMD_FRAME({4 * i + 1}, 4),\n    ANIMCMD_END,\n}};\n", "") for i in (3, 4)]
    edits += [(f"ANIMCMD_FRAME({21 + 4 * i}, 4)", f"ANIMCMD_FRAME({12 + 4 * i}, 4)") for i in range(5)]
    for a, b in edits:
        if a not in t:
            return {"failed": f"the engine's title screen is not as expected: {a[:60]!r}", "difference_counts": {}}
        t = t.replace(a, b, 1)
    t = t.replace("sTitleScreenLogoShineGfx,", c("shine") + ",")
    drop = [n for n in ("sTitleScreenRayquazaGfx", "sTitleScreenRayquazaTilemap", "sTitleScreenLogoShineGfx", "sTitleScreenCloudsGfx") if t.count(n) == 1]
    t = "".join(l for l in t.splitlines(True) if not any(f"static const u32 {n}[]" in l for n in drop))
    _diff(rep, "title screen", "the game's own")
    i = g.read_text()
    a = "gTasks[taskId].func = Task_Scene3_LoadClouds1;"
    if a in i:
        i = i.replace(a, "gTasks[taskId].func = Task_EndIntroMovie; // UPC: Rayquaza is Emerald's", 1)
    else:
        rep["issues"] = ["the film before the title ends as Emerald's"]
    if not dry:
        (tree / DIR).mkdir(parents=True, exist_ok=True)
        for k, v in raw.items():
            (tree / DIR / f"{k}.bin").write_bytes(v)
        f.write_text(t)
        g.write_text(i)
    return _finish(rep)
