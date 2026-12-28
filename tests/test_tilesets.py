"""Tileset exporter tests with synthetic data: compression, palettes, PNG round trip, behavior remapping and a
whole synthetic ROM exported into a synthetic expansion tree."""
import struct
from pathlib import Path

import pytest

from upc import export_tilesets as ts
from upc.rom import Rom, ROM_BASE


def test_lz77_literals_and_back_reference():
    # 'abcabcabc': literals a b c then a copy of length 6 at distance 3
    stream = bytes([0x10, 9, 0, 0, 0b00010000]) + b"abc" + bytes([(6 - 3) << 4, 3 - 1])
    assert ts.lz77_decompress(stream) == b"abcabcabc"
    data = bytes(range(40))
    assert ts.lz77_decompress(ts.lz77_compress(data)) == data


def test_lz77_rejects_garbage():
    with pytest.raises(ValueError):
        ts.lz77_decompress(b"\x11\x04\x00\x00")
    with pytest.raises(ValueError):  # back reference before the start
        ts.lz77_decompress(bytes([0x10, 4, 0, 0, 0x80, 0x00, 0x05]))


def test_palette_round_trip_matches_gbagfx_rounding():
    raw = b"".join(struct.pack("<H", c) for c in [0, 0x7FFF, 0x001F, 0x03E0, 0x7C00] + [0x1234] * 11)
    text = ts.gba_pal_to_jasc(raw)
    assert text.startswith("JASC-PAL\r\n0100\r\n16\r\n") and "255 255 255" in text
    assert ts.jasc_to_gba_pal(text) == raw


def test_tiles_png_round_trip():
    tiles = bytes((i * 7 + j) & 255 for i in range(76) for j in range(32))  # 76 tiles: not a multiple of 16
    assert ts.tile_columns(76) == 4 and ts.tile_columns(80) == 16
    png = ts.tiles_to_png(tiles)
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert ts.png_to_tiles(png) == tiles
    assert ts.png_to_tiles(ts.tiles_to_png(tiles[:32 * 80 // 80 * 16])) == tiles[:512]


def test_tile_pixel_order():
    # one tile, first byte 0x21: left pixel 1 (low nibble), right pixel 2
    tile = bytes([0x21]) + bytes(31)
    png = ts.tiles_to_png(tile)
    assert ts.png_to_tiles(png) == tile


def test_remap_attributes_keeps_upper_bits():
    raw = struct.pack("<II", 0x20000000 | 0x20, 0x2200002D)
    out = ts.remap_attributes(raw, {"32": 35, "45": 7})
    assert struct.unpack("<II", out) == (0x20000023, 0x22000007)
    assert ts.remap_attributes(raw, {}) == raw  # unknown ids stay


def make_rom(prim_meta=4, sec_meta=2):
    """A ROM with two tilesets (primary compressed, secondary raw-pointed) and one layout using both."""
    buf = bytearray(b"\xff" * 0x2000)
    ptr = lambda o: struct.pack("<I", ROM_BASE + o)
    tiles_p = bytes(range(64))  # 2 tiles
    buf[0x100:0x100 + len(ts.lz77_compress(tiles_p))] = ts.lz77_compress(tiles_p)
    tiles_s = bytes(range(64, 128))
    buf[0x200:0x200 + len(ts.lz77_compress(tiles_s))] = ts.lz77_compress(tiles_s)
    for base in (0x300, 0x500):  # palettes: 16 x 32 bytes, filled with a recognisable colour
        for i in range(16):
            buf[base + 32 * i:base + 32 * i + 32] = struct.pack("<H", 0x0421 * (i + 1)) * 16
    buf[0x700:0x700 + 16 * prim_meta] = bytes(i & 255 for i in range(16 * prim_meta))
    buf[0x800:0x800 + 16 * sec_meta] = bytes(255 - i for i in range(16 * sec_meta))
    attrs_p = b"".join(struct.pack("<I", 0x20000000 | (0x20 if i % 2 else 0x23)) for i in range(prim_meta))
    attrs_s = b"".join(struct.pack("<I", 0x2B + i) for i in range(sec_meta))
    buf[0x900:0x900 + len(attrs_p)] = attrs_p
    buf[0xA00:0xA00 + len(attrs_s)] = attrs_s
    for off, comp, sec, tiles, pal, meta, attr in ((0x1000, 1, 0, 0x100, 0x300, 0x700, 0x900),
                                                   (0x1040, 1, 1, 0x200, 0x500, 0x800, 0xA00)):
        buf[off] = comp
        buf[off + 1] = sec
        buf[off + 4:off + 8] = ptr(tiles)
        buf[off + 8:off + 12] = ptr(pal)
        buf[off + 12:off + 16] = ptr(meta)
        buf[off + 16:off + 20] = struct.pack("<I", 0)
        buf[off + 20:off + 24] = ptr(attr)
    # block data: 2x2, one primary metatile 3 and one secondary metatile 640+1
    blocks = struct.pack("<HHHH", 3, 640 + 1, 0, 0)
    buf[0xB00:0xB08] = blocks
    buf[0xC00:0xC04] = struct.pack("<HH", 0, 0)
    data = bytes(buf)
    return Rom(data, "synthetic.gba")


def make_tree(tmp_path: Path, with_stock_files: bool) -> Path:
    base = tmp_path / "src/data/tilesets"
    base.mkdir(parents=True)
    pal = lambda p: ",\n".join(f'    INCGFX_U16("data/tilesets/{p}/palettes/{i:02d}.pal", ".gbapal")' for i in range(16))
    (base / "graphics.h").write_text(
        'const u32 gTilesetTiles_A[] = INCGFX_U32("data/tilesets/primary/a/tiles.png", ".4bpp.smol");\n'
        f"const u16 gTilesetPalettes_A[][16] =\n{{\n{pal('primary/a')},\n}};\n"
        'const u32 gTilesetTiles_B[] = INCGFX_U32("data/tilesets/secondary/b/tiles.png", ".4bpp.fastSmol");\n'
        f"const u16 gTilesetPalettes_B[][16] =\n{{\n{pal('secondary/b')},\n}};\n")
    (base / "metatiles.h").write_text(
        'const u16 gMetatiles_A[] = INCBIN_U16("data/tilesets/primary/a/metatiles.bin");\n'
        'const u16 gMetatileAttributes_A[] = INCBIN_U16("data/tilesets/primary/a/metatile_attributes.bin");\n'
        'const u16 gMetatiles_B[] = INCBIN_U16("data/tilesets/secondary/b/metatiles.bin");\n'
        'const u16 gMetatileAttributes_B[] = INCBIN_U16("data/tilesets/secondary/b/metatile_attributes.bin");\n')
    (base / "headers.h").write_text(
        "const struct Tileset gTileset_A =\n{\n    .isCompressed = TRUE,\n    .isSecondary = FALSE,\n"
        "    .tiles = gTilesetTiles_A,\n    .palettes = gTilesetPalettes_A,\n    .metatiles = gMetatiles_A,\n"
        "    .metatileAttributes = gMetatileAttributes_A,\n    .callback = NULL,\n};\n"
        "const struct Tileset gTileset_B =\n{\n    .isCompressed = TRUE,\n    .isSecondary = TRUE,\n"
        "    .tiles = gTilesetTiles_B,\n    .palettes = gTilesetPalettes_B,\n    .metatiles = gMetatiles_B,\n"
        "    .metatileAttributes = gMetatileAttributes_B,\n    .callback = NULL,\n};\n")
    if with_stock_files:
        d = tmp_path / "data/tilesets/primary/a"
        d.mkdir(parents=True)
        (d / "metatiles.bin").write_bytes(bytes(16 * 4))  # four metatiles in the stock file
    return tmp_path


LAYOUT = {"width": 2, "height": 2, "blockdata_offset": 0xB00, "primary_tileset_offset": 0x1000,
          "secondary_tileset_offset": 0x1040}
ENTRY = {"primary_tileset": "gTileset_A", "secondary_tileset": "gTileset_B"}


def test_parse_tree(tmp_path):
    known = ts.parse_tree(make_tree(tmp_path, False))
    assert set(known) == {"gTileset_A", "gTileset_B"}
    assert known["gTileset_A"]["tiles"] == "data/tilesets/primary/a/tiles.png"
    assert len(known["gTileset_B"]["palettes"]) == 16 and known["gTileset_B"]["secondary"] is True


def test_read_tileset_and_rejects_non_tileset():
    rom = make_rom()
    t = ts.read_tileset(rom, 0x1040)
    assert t["secondary"] and t["compressed"] and t["tiles"] == 0x200
    assert ts.read_tileset(rom, 0x1800) is None


def test_export_tilesets(tmp_path):
    tree = make_tree(tmp_path, with_stock_files=True)
    rom = make_rom()
    rep = ts.export_tilesets(rom, [(LAYOUT, ENTRY)], tree, [LAYOUT], remap_behaviors=False)
    assert rep["tilesets_written"] == 2 and not rep["errors"] and not rep["conflicts"]
    a = tmp_path / "data/tilesets/primary/a"
    got = ts.png_to_tiles((a / "tiles.png").read_bytes())
    assert got[:64] == bytes(range(64)) and not any(got[64:])  # metatiles past the 2 tiles get blank padding
    assert (a / "metatiles.bin").read_bytes()[:64] == bytes(i & 255 for i in range(64))  # the stock count is 4; the tables lie further apart
    assert len((a / "metatile_attributes.bin").read_bytes()) == (a / "metatiles.bin").stat().st_size // 4
    pal = (a / "palettes/01.pal").read_bytes().decode()
    assert pal.startswith("JASC-PAL\r\n0100\r\n16\r\n")
    assert ts.jasc_to_gba_pal(pal)[:2] == struct.pack("<H", 0x0421 * 2)
    # the secondary tileset had no stock file: its count comes from the block data (metatile 641 -> index 1 -> 2)
    b = tmp_path / "data/tilesets/secondary/b"
    assert (b / "metatiles.bin").read_bytes()[:32] == bytes(255 - i for i in range(32))
    assert all(t["metatiles"] >= n for t, n in zip(rep["tilesets"], (4, 2)))


def test_export_tilesets_remaps_behaviors(tmp_path, monkeypatch):
    tree = make_tree(tmp_path, True)
    monkeypatch.setitem(ts.BEHAVIORS, "map", {"32": 35, "35": 32})
    ts.export_tilesets(make_rom(), [(LAYOUT, ENTRY)], tree, [LAYOUT])
    out = (tmp_path / "data/tilesets/primary/a/metatile_attributes.bin").read_bytes()
    got = [struct.unpack_from("<I", out, 4 * i)[0] & 0x1FF for i in range(4)]
    assert got == [32, 35, 32, 35]  # ROM had 35, 32, 35, 32


def test_unknown_tileset_name_is_reported_not_invented(tmp_path):
    tree = make_tree(tmp_path, False)
    rep = ts.export_tilesets(make_rom(), [(LAYOUT, {"primary_tileset": "gTileset_Nope", "secondary_tileset": "gTileset_B"})], tree, [LAYOUT])
    assert rep["layout_tilesets_unknown_to_tree"] == ["gTileset_Nope"] and rep["tilesets_written"] == 1


def test_bad_compression_is_an_error_not_a_crash(tmp_path):
    rom = make_rom()
    data = bytearray(rom.data)
    data[0x100] = 0x00
    rom2 = Rom(bytes(data), "x")
    rep = ts.export_tilesets(rom2, [(LAYOUT, ENTRY)], make_tree(tmp_path, False), [LAYOUT])
    assert rep["errors"] and rep["tilesets_written"] == 1


def test_grown_tileset_keeps_the_hacks_extra_metatiles(tmp_path):
    """The stock file has 4 metatiles; the hack's layouts use a higher one, so the count must grow, not be cut to stock."""
    tree = make_tree(tmp_path, with_stock_files=True)
    rom = make_rom(prim_meta=8)
    data = bytearray(rom.data)
    data[0xB00:0xB02] = struct.pack("<H", 6)  # block uses primary metatile 6 (count 7)
    lay = dict(LAYOUT)
    rep = ts.export_tilesets(Rom(bytes(data), "x"), [(lay, ENTRY)], tree, [lay], remap_behaviors=False)
    assert (tmp_path / "data/tilesets/primary/a/metatiles.bin").stat().st_size >= 16 * 7
    assert [t["metatiles"] for t in rep["tilesets"]][0] >= 7


def test_new_tileset_is_declared_then_exported_like_any_other(tmp_path):
    tree = make_tree(tmp_path, with_stock_files=False)
    (tree / "include").mkdir()
    (tree / "include/tilesets.h").write_text("extern const struct Tileset gTileset_A;\n\n#endif //GUARD\n")
    ts.add_new_tileset(tree, "Upc_1040", secondary=True)
    ts.add_new_tileset(tree, "Upc_1040", secondary=True)  # idempotent
    known = ts.parse_tree(tree)
    assert known["gTileset_Upc_1040"]["secondary"] is True
    assert known["gTileset_Upc_1040"]["tiles"] == "data/tilesets/secondary/upc_1040/tiles.png"
    assert (tree / "src/data/tilesets/headers.h").read_text().count("gTileset_Upc_1040 =") == 1
    assert "extern const struct Tileset gTileset_Upc_1040;" in (tree / "include/tilesets.h").read_text()
    ent = {"primary_tileset": "gTileset_A", "secondary_tileset": "gTileset_Upc_1040"}
    rep = ts.export_tilesets(make_rom(), [(LAYOUT, ent)], tree, [LAYOUT], remap_behaviors=False)
    assert not rep["errors"] and rep["tilesets_written"] == 2
    assert (tree / "data/tilesets/secondary/upc_1040/metatiles.bin").exists()


def test_pad_to_referenced():
    # a secondary metatile drawing slot 0x393 (tile 0x113 of the secondary) when the tileset has 2 tiles
    mt = (0x393).to_bytes(2, "little") + (0x281).to_bytes(2, "little") + (0x57).to_bytes(2, "little")
    out = ts.pad_to_referenced(bytes(64), mt, True)
    assert len(out) == 32 * 0x114 and not any(out)
    assert ts.pad_to_referenced(bytes(64), (0x10).to_bytes(2, "little"), True) == bytes(64)   # primary slot: not ours


def test_retail_defaults(tmp_path, monkeypatch):
    from upc import resolve
    monkeypatch.setattr(resolve, "default_extras", lambda: [])
    cfg = tmp_path / "include/config"
    cfg.mkdir(parents=True)
    (cfg / "overworld.h").write_text("#define OW_ENABLE_DNS                   TRUE    // tint\n#define OW_PC_HEAL GEN_LATEST\n")
    (cfg / "battle.h").write_text("#define B_MOVE_REARRANGEMENT_IN_BATTLE  GEN_LATEST\n")
    got = resolve.resolve_engine_defaults(tmp_path)
    t = (cfg / "overworld.h").read_text()
    assert "OW_ENABLE_DNS                   FALSE    // tint" in t and "OW_PC_HEAL GEN_3" in t
    assert "GEN_3" in (cfg / "battle.h").read_text() and len(got) == 3
    assert resolve.resolve_engine_defaults(tmp_path) == []   # idempotent


def test_strings_loose_and_nested(tmp_path):
    from upc import resolve_strings as rs
    (tmp_path / "src/data/text").mkdir(parents=True)
    (tmp_path / "include").mkdir()
    (tmp_path / "src/data/text/quest_log.h").write_text('const u8 gText_QuestLog_SSAnne[] = _("S.S. ANNE");\n')
    (tmp_path / "src/strings.c").write_text('const u8 gText_OddEggFoundByCouple[] = _("An odd POKéMON EGG found\\nby the DAY CARE couple.");\n')
    ch = [{"name": "gText_QuestLog_SSAnne", "old": "S.S. ANNE", "new": "ST. ANNE"},
          {"name": "gText_PokeSum_EggOrigin_DayCare", "old": "An odd POKéMON EGG found by the\\nDAY-CARE couple.",
           "new": "An odd POKéMON EGG discovered at\\nGRANDPA CANYON."}]
    rep = rs.apply(tmp_path, ch)
    assert "ST. ANNE" in (tmp_path / "src/data/text/quest_log.h").read_text()
    assert "GRANDPA CANYON" in (tmp_path / "src/strings.c").read_text() and not rep["missing"]


def test_bag_sheet_and_windows():
    from upc import bag_skin
    fr = b"".join(bytes([i]) * bag_skin.FRAME for i in range(4))
    out = bag_skin.expansion_bag_sheet(fr)
    assert len(out) == 6 * bag_skin.FRAME and [out[i * bag_skin.FRAME] for i in range(6)] == [0, 2, 3, 1, 2, 2]
    t = "    [WIN_DESCRIPTION] = {\n        .bg = 0,\n        .tilemapLeft = 0,\n        .tilemapTop = 13,\n        .width = 14,\n        .height = 6,\n        .paletteNum = 1,\n        .baseBlock = 0x117,\n    },"
    t2, ok = bag_skin._window(t, "WIN_DESCRIPTION", (5, 14, 25, 6, 11, 0x338))
    assert ok and ".tilemapLeft = 5" in t2 and ".width = 25" in t2 and ".baseBlock = 0x338" in t2


def test_reflow_wrap(tmp_path):
    from upc import reflow
    cmap = {c: i for i, c in enumerate(" abcdefghijklmnopqrstuvwxyz")}
    widths = [3] + [6] * 26
    lines = reflow.wrap("aaaa bbbb cccc dddd", 60, cmap, widths)
    assert lines == ["aaaa bbbb", "cccc dddd"]


def test_chosen_extras_stay_modern(tmp_path):
    from upc import resolve
    cfg = tmp_path / "include/config"
    cfg.mkdir(parents=True)
    (cfg / "overworld.h").write_text("#define OW_ENABLE_DNS TRUE\n#define OW_PC_HEAL GEN_LATEST\n")
    resolve.resolve_engine_defaults(tmp_path)
    t = (cfg / "overworld.h").read_text()
    assert "OW_ENABLE_DNS TRUE" in t and "OW_PC_HEAL GEN_3" in t


def test_shiny_odds(tmp_path):
    from upc import resolve
    (tmp_path / "include/constants").mkdir(parents=True)
    f = tmp_path / "include/constants/pokemon.h"
    f.write_text("#define SHINY_ODDS 8 // x\n")
    mp = "                0x08000010                IsMonShiny\n"
    base = bytes(0x200)
    assert "4096" in resolve.resolve_shiny_odds(tmp_path, base, base, mp)[0]
    assert "SHINY_ODDS 16" in f.read_text()
    f.write_text("#define SHINY_ODDS 8\n")
    hack = bytearray(base); hack[0x20] = 1
    assert "changed" in resolve.resolve_shiny_odds(tmp_path, bytes(hack), base, mp)[0]
    assert "SHINY_ODDS 8" in f.read_text()


def test_chosen_modern(tmp_path):
    from upc import resolve
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "src").mkdir()
    (tmp_path / "include/config/battle.h").write_text("#define B_SHOW_PARTNER_TARGET FALSE // x\n#define B_SHOW_TYPES SHOW_TYPES_NEVER // y\n")
    (tmp_path / "src/battle_util.c").write_text("    if (I_EXP_SHARE_FLAG <= TEMP_FLAGS_END)\n        return FALSE;\n\n    return FlagGet(I_EXP_SHARE_FLAG);")
    assert len(resolve.resolve_chosen_modern(tmp_path)) == 3
    assert "return TRUE" in (tmp_path / "src/battle_util.c").read_text()


def test_ash_obedience_needs_the_rom_routine(tmp_path):
    from upc import resolve
    (tmp_path / "src").mkdir()
    (tmp_path / "src/battle_util.c").write_text("x")
    assert resolve.resolve_ash_obedience(tmp_path, bytes(0x900000)) == []


def test_start_help_patch(tmp_path):
    from upc import resolve
    (tmp_path / "src").mkdir()
    (tmp_path / "src/help_message.c").write_text("")
    (tmp_path / "src/menu.c").write_text("x AddWindowParameterized(0, 22, 1, 7, (numActions * 2) + 2, 15, 0x139) y")
    (tmp_path / "src/start_menu.c").write_text('#include "global.h"\nstatic void RemoveExtraStartMenuWindows(void)\n{\nstatic bool32 InitStartMenuStep(void)\n{\n'
        '        sStartMenuCursorPos = InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, 9, 16, sNumStartMenuActions, sStartMenuCursorPos);\n'
        '        sStartMenuCursorPos = Menu_MoveCursor(-1);\n        sStartMenuCursorPos = Menu_MoveCursor(1);\nstatic bool8 StartMenuSaveCallback(void)\n{\n(index << 4) + 9, TEXT_SKIP_DRAW\nsStartMenuItems[sCurrentStartMenuActions[index]].text, 8, (index << 4) + 9);\n')
    assert "description bar" in resolve.resolve_start_help(tmp_path)[0]
    assert resolve.resolve_start_help(tmp_path) == []


def test_npc_text_colour(tmp_path):
    from upc import resolve
    s = tmp_path / "src"; s.mkdir()
    (s / "scrcmd.c").write_text("    u16 UNUSED gSpecialVar_TextColor = ScriptReadByte(ctx);")
    (s / "field_message_box.c").write_text("static void ExpandStringAndStartDrawFieldMessage(const u8 *str, bool32 allowSkippingDelayWithButtonPress)\n{\n    AddTextPrinterForMessage(allowSkippingDelayWithButtonPress);\n    CreateTask_DrawFieldMessage();\n}\n    AddTextPrinterForMessage(TRUE);\n    CreateTask_DrawFieldMessage();\n")
    (s / "script.c").write_text("    InitScriptContext(&sGlobalScriptContext, gScriptCmdTable, gScriptCmdTableEnd);\n    SetupBytecodeScript(&sGlobalScriptContext, ptr);")
    assert "red or blue" in resolve.resolve_npc_text_colour(tmp_path)[0]
    assert "UpcAddNpcText(TRUE)" in (s / "field_message_box.c").read_text()
    assert resolve.resolve_npc_text_colour(tmp_path) == []


def test_ash_light_ball_and_whiteout(tmp_path):
    import hashlib
    from upc import resolve
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/config/battle.h").write_text("#define B_LIGHT_BALL_ATTACK_BOOST   GEN_LATEST\n")
    assert resolve.resolve_ash_light_ball(tmp_path, bytes(0x800000)) == []
    hack = bytearray(0x800000)
    hack[0x728950:0x728980] = b"\x01" * 0x30
    resolve.ASH_LIGHT_BALL = dict(resolve.ASH_LIGHT_BALL, sha1=hashlib.sha1(bytes(hack[0x728950:0x728980])).hexdigest())
    assert resolve.resolve_ash_light_ball(tmp_path, bytes(hack))
    assert "GEN_4" in (tmp_path / "include/config/battle.h").read_text()


def test_whiteout_vars(tmp_path):
    from upc import resolve
    (tmp_path / "src").mkdir()
    src = ("void SetWhiteoutRespawnWarpAndHealerNPC(struct WarpData *warp)\n{\n    if (!x)\n    {\n"
           "        *(warp) = gSaveBlock1Ptr->lastHealLocation;\n        return;\n    }\n"
           "    gSpecialVar_0x800B = healNpcLocalId;\n}\n")
    (tmp_path / "src/heal_location.c").write_text(src)
    mp = "  0x08000100  SetWhiteoutRespawnWarpAndHealerNpc\n  0x08000200  Next\n"
    hack = bytearray(0x400)
    base = bytearray(0x400)
    for i, v in enumerate((0x405A, 0x405B, 0x405C)):
        hack[0x180 + 4 * i:0x184 + 4 * i] = v.to_bytes(4, "little")
    out = resolve.resolve_whiteout_vars(tmp_path, bytes(hack), bytes(base), mp)
    assert out and out[0].startswith("Ash Gray whiteout")
    t = (tmp_path / "src/heal_location.c").read_text()
    assert t.count("UpcWhiteoutVars(warp);") == 2 and "VarGet(0x405A)" in t
    assert resolve.resolve_whiteout_vars(tmp_path, bytes(hack), bytes(base), mp) == []


def test_battle_buttons_come_before_the_help_screen(tmp_path):
    from upc import resolve
    f = tmp_path / "src/help_system_util.c"
    f.parent.mkdir(parents=True)
    assert resolve.resolve_battle_buttons(tmp_path / "none") == []
    at = "        if (JOY_NEW(R_BUTTON) && gHelpSystemToggleWithRButtonDisabled == TRUE)\n            return 0;\n"
    f.write_text("    case 0:\n" + at + "        if (JOY_NEW(L_BUTTON | R_BUTTON))\n")
    assert "L and R" in resolve.resolve_battle_buttons(tmp_path)[0]
    t = f.read_text()
    assert t.index("gMain.inBattle") > t.index(at) and t.index("gMain.inBattle") < t.index("JOY_NEW(L_BUTTON | R_BUTTON)")
    assert resolve.resolve_battle_buttons(tmp_path) == []
