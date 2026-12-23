"""Species graphics export tests: synthetic tree, synthetic ROM graphics (no ROM needed)."""
from upc import export_graphics as eg
from upc import firered_gfx as fg
from upc.export_tilesets import gba_pal_to_jasc, jasc_to_gba_pal, png_to_tiles, read_png, tiles_to_png
from upc.rom import Rom

SPECIES_INFO = """\
    [SPECIES_BULBASAUR] =
    {
        .baseHP = 45,
        .frontPic = gMonFrontPic_Bulbasaur,
        .backPic = gMonBackPic_Bulbasaur,
        .palette = gMonPalette_Bulbasaur,
        .shinyPalette = gMonShinyPalette_Bulbasaur,
        .iconSprite = gMonIcon_Bulbasaur,
        .iconPalIndex = P_GBA_STYLE_SPECIES_ICONS ? 1 : 4,
        FOOTPRINT(Bulbasaur)
    },
"""
POKEMON_H = """\
#if !P_GBA_STYLE_SPECIES_GFX
    const u32 gMonFrontPic_Bulbasaur[] = INCGFX_U32("graphics/pokemon/bulbasaur/anim_front.png", ".4bpp.smol");
    const u16 gMonPalette_Bulbasaur[] = INCGFX_U16("graphics/pokemon/bulbasaur/normal.pal", ".gbapal");
    const u32 gMonBackPic_Bulbasaur[] = INCGFX_U32("graphics/pokemon/bulbasaur/back.png", ".4bpp.smol");
    const u16 gMonShinyPalette_Bulbasaur[] = INCGFX_U16("graphics/pokemon/bulbasaur/shiny.pal", ".gbapal");
#else
    const u32 gMonFrontPic_Bulbasaur[] = INCGFX_U32("graphics/pokemon/bulbasaur/anim_front_gba.png", ".4bpp.smol");
    const u16 gMonPalette_Bulbasaur[] = INCGFX_U16("graphics/pokemon/bulbasaur/normal_gba.pal", ".gbapal");
    const u32 gMonBackPic_Bulbasaur[] = INCGFX_U32("graphics/pokemon/bulbasaur/back_gba.png", ".4bpp.smol");
    const u16 gMonShinyPalette_Bulbasaur[] = INCGFX_U16("graphics/pokemon/bulbasaur/shiny_gba.pal", ".gbapal");
#endif
    const u8 gMonIcon_Bulbasaur[] = INCGFX_U8("graphics/pokemon/bulbasaur/icon.png", ".4bpp");
    const u8 gMonFootprint_Bulbasaur[] = INCGFX_U8("graphics/pokemon/bulbasaur/footprint.png", ".1bpp");
"""


def make_tree(tmp_path):
    (tmp_path / "src/data/pokemon/species_info").mkdir(parents=True)
    (tmp_path / "src/data/graphics").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/constants/species.h").write_text("")
    (tmp_path / "src/data/pokemon/species_info/gen_1_families.h").write_text(SPECIES_INFO)
    (tmp_path / "src/data/graphics/pokemon.h").write_text(POKEMON_H)
    d = tmp_path / "graphics/pokemon/bulbasaur"
    d.mkdir(parents=True)
    old = bytes(range(32)) * 64  # 0x800 bytes of other art
    (d / "anim_front.png").write_bytes(tiles_to_png(old + old, None, 8))
    return tmp_path


def pal(n):
    return bytes((n + i) & 255 if k == 0 else 0 for i in range(16) for k in (0, 1))


def rom_art(monkeypatch, front, icon_pal=1):
    art = {1: {"front": front, "back": bytes(0x800), "pal": pal(3), "shiny": pal(5), "icon": bytes([0x21]) * 0x400,
               "footprint": bytes(range(32)), "icon_pal": icon_pal}}
    monkeypatch.setattr(fg, "read_species_graphics", lambda rom, *a: art)
    monkeypatch.setattr(fg, "read_icon_palettes", lambda rom: [pal(0), pal(1), pal(2)])


def test_footprint_png_round_trip():
    fp = bytes(range(32))
    assert eg.png_to_bits(eg.bits_to_png(fp)) == fp
    w, h, depth, px = read_png(eg.bits_to_png(fp))
    assert (w, h, depth) == (16, 16, 1)


def test_tiles_png_round_trip_with_width():
    t = bytes(range(256)) * 8
    assert png_to_tiles(tiles_to_png(t, None, 8)) == t
    assert read_png(tiles_to_png(t, None, 4))[:2] == (32, 128)


def test_palette_text_round_trip():
    p = pal(7)
    assert jasc_to_gba_pal(gba_pal_to_jasc(p)) == p


def test_export_writes_both_variants_and_is_idempotent(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    front = bytes([0x12]) * 0x800
    rom_art(monkeypatch, front)
    r = Rom(bytes(0x100), "x")
    rep = eg.export_graphics(r, tree, dry_run=True)
    assert set(rep["difference_counts"]) == {"front", "back", "pal", "shiny", "icon", "icon_pal", "footprint"}
    assert not (tree / "graphics/pokemon/bulbasaur/back.png").exists()
    eg.export_graphics(r, tree)
    d = tree / "graphics/pokemon/bulbasaur"
    for name in ("anim_front.png", "anim_front_gba.png"):
        tiles = png_to_tiles((d / name).read_bytes())
        assert tiles[:0x800] == front and tiles[0x800:] == front  # frame 2 is a copy of frame 1
    assert jasc_to_gba_pal((d / "normal.pal").read_text()) == pal(3)
    assert jasc_to_gba_pal((d / "shiny_gba.pal").read_text()) == pal(5)
    assert eg.png_to_bits((d / "footprint.png").read_bytes()) == bytes(range(32))
    assert read_png((d / "icon.png").read_bytes())[:2] == (32, 64)
    info = (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    assert ".iconPalIndex = 1," in info and "P_GBA_STYLE" not in info
    assert eg.export_graphics(r, tree, dry_run=True)["difference_counts"] == {}
    before = {p.name: p.read_bytes() for p in d.iterdir()}
    eg.export_graphics(r, tree)
    assert {p.name: p.read_bytes() for p in d.iterdir()} == before


def test_edit_of_one_picture_is_carried(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    r = Rom(bytes(0x100), "x")
    rom_art(monkeypatch, bytes([0x12]) * 0x800)
    eg.export_graphics(r, tree)
    rom_art(monkeypatch, bytes([0x13]) * 0x800)
    rep = eg.export_graphics(r, tree, dry_run=True)
    assert rep["difference_counts"] == {"front": 1}
    eg.export_graphics(r, tree)
    assert png_to_tiles((tree / "graphics/pokemon/bulbasaur/anim_front.png").read_bytes())[:4] == bytes([0x13]) * 4


def _rom_with_tables(n=6):
    """A ROM image with the structures the anchors look for, at small scale."""
    d = bytearray(0x4000)
    base = 0x08000000
    # a decodable LZ77 palette and picture
    from upc.export_tilesets import lz77_compress
    pic, palb = lz77_compress(bytes(0x800)), lz77_compress(bytes(32))
    d[0x3000:0x3000 + len(pic)] = pic
    d[0x3900:0x3900 + len(palb)] = palb
    def ent(o, a, b, c):
        d[o:o + 8] = (base + a).to_bytes(4, "little") + b.to_bytes(2, "little") + c.to_bytes(2, "little")
    for k in range(n):
        ent(0x100 + 8 * k, 0x3000, 0x800, k)
        ent(0x400 + 8 * k, 0x3000, 0x800, k)
        ent(0x700 + 8 * k, 0x3900, k, 0)
        ent(0xA00 + 8 * k, 0x3900, 500 + k, 0)
    return Rom(bytes(d), "x")


def test_anchors_find_runs_by_structure(monkeypatch):
    monkeypatch.setattr(fg, "MIN_RUN", 5)
    r = _rom_with_tables()
    assert fg.anchor_pics(r) == (0x100, 0x400)
    assert fg.anchor_palettes(r) == (0x700, 0xA00)


def test_trainer_and_item_exports(tmp_path, monkeypatch):
    (tmp_path / "src/data/graphics").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/constants/items.h").write_text("")
    (tmp_path / "src/data/graphics/trainers.h").write_text(
        'const u32 gTrainerFrontPic_Red[] = INCGFX_U32("graphics/trainers/front_pics/red.png", ".4bpp.smol");\n'
        'const u16 gTrainerPalette_Red[] = INCGFX_U16("graphics/trainers/front_pics/red.png", ".gbapal");\n'
        'const u32 gTrainerFrontPic_Hiker[] = INCGFX_U32("graphics/trainers/front_pics/hiker.png", ".4bpp.smol");\n'
        'const u16 gTrainerPalette_Hiker[] = INCGFX_U16("graphics/trainers/palettes/hiker.pal", ".gbapal");\n'
        "    [TRAINER_PIC_RED] =\n    {\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Red, gTrainerPalette_Red),\n    },\n"
        "    [TRAINER_PIC_HIKER_FRLG] =\n    {\n        .frontPic = TRAINER_FRONT_PIC(gTrainerFrontPic_Hiker, gTrainerPalette_Hiker, -8, 0),\n    },\n")
    (tmp_path / "src/data/graphics/items.h").write_text(
        'const u32 gItemIcon_Potion[] = INCGFX_U32("graphics/items/icons/potion.png", ".4bpp.smol");\n'
        'const u16 gItemIconPalette_Potion[] = INCGFX_U16("graphics/items/icon_palettes/potion.pal", ".gbapal");\n')
    (tmp_path / "src/data/items.h").write_text(
        "    [ITEM_POTION] =\n    {\n        .iconPic = gItemIcon_Potion,\n        .iconPalette = gItemIconPalette_Potion,\n    },\n")
    from upc.export import TABLES
    red = next(int(k) for k, v in TABLES["trainer_pic"].items() if v == "Hiker Frlg")
    potion = next(int(k) for k, v in TABLES["items"].items() if v == "ITEM_POTION")
    monkeypatch.setattr(fg, "read_trainer_graphics", lambda rom: {red: {"pic": bytes([0x34]) * 0x800, "pal": pal(9)}})
    monkeypatch.setattr(fg, "read_item_icons", lambda rom, *a: {potion: {"icon": bytes([0x56]) * 0x120, "pal": pal(11)}})
    r = Rom(bytes(0x100), "x")
    assert eg.export_trainer_graphics(r, tmp_path, dry_run=True)["difference_counts"] != {}
    for fn in (eg.export_trainer_graphics, eg.export_item_graphics):
        assert fn(r, tmp_path, dry_run=True)["difference_counts"]
        fn(r, tmp_path)
        assert fn(r, tmp_path, dry_run=True)["difference_counts"] == {}
    assert png_to_tiles((tmp_path / "graphics/trainers/front_pics/hiker.png").read_bytes()) == bytes([0x34]) * 0x800
    assert jasc_to_gba_pal((tmp_path / "graphics/trainers/palettes/hiker.pal").read_text()) == pal(9)
    assert read_png((tmp_path / "graphics/items/icons/potion.png").read_bytes())[:2] == (24, 24)
    assert jasc_to_gba_pal((tmp_path / "graphics/items/icon_palettes/potion.pal").read_text()) == pal(11)


def test_png_palette_carries_the_colours():
    from upc.export_tilesets import png_palette
    assert png_palette(tiles_to_png(bytes(32), pal(5), 1)) == pal(5)


def _lz_blob(n):
    from upc.export_tilesets import lz77_compress
    return lz77_compress(bytes(n))


def test_trainer_and_item_tables_are_found_and_read():
    base = 0x08000000
    d = bytearray(0x20000)
    pic, pal, icon = _lz_blob(0x800), _lz_blob(32), _lz_blob(0x120)
    d[0x10000:0x10000 + len(pic)] = pic
    d[0x11000:0x11000 + len(pal)] = pal
    d[0x12000:0x12000 + len(icon)] = icon
    for k in range(110):  # trainer pictures: {ptr, 0x800 or 0x1000, id}; palettes: {ptr, id}
        d[0x100 + 8 * k:0x108 + 8 * k] = (base + 0x10000).to_bytes(4, "little") + (0x1000 if k == 5 else 0x800).to_bytes(2, "little") + k.to_bytes(2, "little")
        d[0x600 + 8 * k:0x608 + 8 * k] = (base + 0x11000).to_bytes(4, "little") + k.to_bytes(2, "little") + b"\0\0"
    for k in range(205):  # item icons: {icon, palette}
        d[0x1000 + 8 * k:0x1008 + 8 * k] = (base + 0x12000).to_bytes(4, "little") + (base + 0x11000).to_bytes(4, "little")
    r = Rom(bytes(d), "x")
    assert fg.anchor_trainer_pics(r) == (0x100, 0x600)
    t = fg.read_trainer_graphics(r, count=110)
    assert len(t[3]["pic"]) == 0x800 and len(t[5]["pic"]) == 0x800 and t[3]["pal"] == bytes(32)
    assert fg.anchor_item_icons(r) == 0x1000
    ic = fg.read_item_icons(r, count=205)
    assert len(ic[204]["icon"]) == 0x120 and ic[0]["pal"] == bytes(32)


def test_registering_hack_trainer_pictures_edits_the_tree_and_is_repeatable(tmp_path):
    from upc import export_graphics as eg
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "src/data/graphics").mkdir(parents=True)
    (tmp_path / "include/constants/trainers.h").write_text("enum {\n    TRAINER_PIC_NONE,\n    TRAINER_PIC_COUNT,\n};\n")
    (tmp_path / "src/data/graphics/trainers.h").write_text(
        "const struct TrainerPicInfo gTrainerPicInfo[TRAINER_PIC_COUNT] =\n{\n    [TRAINER_PIC_NONE] =\n    {\n    },\n};\n")
    assert eg.register_trainer_pics(tmp_path, [148, 149]) == [148, 149]
    assert eg.register_trainer_pics(tmp_path, [148, 149]) == []
    c = (tmp_path / "include/constants/trainers.h").read_text()
    assert c.index("TRAINER_PIC_UPC_148") < c.index("TRAINER_PIC_UPC_149") < c.index("TRAINER_PIC_COUNT")
    g = (tmp_path / "src/data/graphics/trainers.h").read_text()
    assert "[TRAINER_PIC_UPC_149] =" in g and "front_pics/upc_148.png" in g and g.rstrip().endswith("};")
    assert g.index("gTrainerFrontPic_Upc148[]") < g.index("gTrainerPicInfo[")
