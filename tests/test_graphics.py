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
    monkeypatch.setattr(fg, "read_species_graphics", lambda rom: art)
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
