"""Overworld sprite export tests: synthetic tree and ROM graphics (no ROM needed)."""
from upc import export_graphics as eg
from upc import firered_gfx as fg
from upc.export_tilesets import gba_pal_to_jasc, jasc_to_gba_pal, png_to_tiles, tiles_to_png
from upc.rom import Rom

POINTERS = "    [OBJ_EVENT_GFX_RED_NORMAL] = &gObjectEventGraphicsInfo_RedNormal,\n    [OBJ_EVENT_GFX_MAN_FRLG] = &gObjectEventGraphicsInfo_ManFrlg,\n"
INFO = """\
const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_RedNormal = {
    .paletteTag = OBJ_EVENT_PAL_TAG_PLAYER_RED,
    .width = 16,
    .height = 32,
    .images = sPicTable_RedNormal,
};

const struct ObjectEventGraphicsInfo gObjectEventGraphicsInfo_ManFrlg = {
    .paletteTag = OBJ_EVENT_PAL_TAG_NPC_BLUE,
    .width = 16,
    .height = 32,
    .images = sPicTable_ManFrlg,
};
"""
TABLES = """\
static const struct SpriteFrameImage sPicTable_RedNormal[] = {
    overworld_frame(gObjectEventPic_RedNormal, 2, 4, 0),
    overworld_frame(gObjectEventPic_RedNormal, 2, 4, 1),
    overworld_frame(gObjectEventPic_RedRun, 2, 4, 1),
};

static const struct SpriteFrameImage sPicTable_ManFrlg[] = {
    overworld_ascending_frames(gObjectEventPic_ManFrlg, 2, 4),
};
"""
GRAPHICS = """\
const u16 gObjectEventPic_RedNormal[] = INCGFX_U16("graphics/object_events/pics/people/red/red_normal.png", ".4bpp", "-mwidth 2 -mheight 4");
const u16 gObjectEventPic_RedRun[] = INCGFX_U16("graphics/object_events/pics/people/red/red_run.png", ".4bpp", "-mwidth 2 -mheight 4");
const u16 gObjectEventPic_ManFrlg[] = INCGFX_U16("graphics/object_events/pics/people/man_frlg.png", ".4bpp", "-mwidth 2 -mheight 4");
const u16 gObjectEventPal_PlayerFrlg[] = INCGFX_U16("graphics/object_events/palettes/player_frlg.pal", ".gbapal");
const u16 gObjectEventPal_NpcBlue[] = INCGFX_U16("graphics/object_events/palettes/npc_blue.pal", ".gbapal");
const u32 gObjectEventPic_Multi[] = INCBIN_U32("graphics/object_events/pics/people/a.4bpp", "graphics/object_events/pics/people/b.4bpp");
"""
MOVEMENT = "    {gObjectEventPal_PlayerFrlg, OBJ_EVENT_PAL_TAG_PLAYER_RED},\n    {gObjectEventPal_NpcBlue, OBJ_EVENT_PAL_TAG_NPC_BLUE},\n"
FRAME = 256  # 16x32 pixels, 4bpp


def pal(n):
    return bytes((n + i) & 255 if k == 0 else 0 for i in range(16) for k in (0, 1))


def frame(n):
    return bytes([n]) * FRAME


def make_tree(tmp_path):
    d = tmp_path / "src/data/object_events"
    d.mkdir(parents=True)
    (d / "object_event_graphics_info_pointers.h").write_text(POINTERS)
    (d / "object_event_graphics_info.h").write_text(INFO)
    (d / "object_event_pic_tables.h").write_text(TABLES)
    (d / "object_event_graphics.h").write_text(GRAPHICS)
    (tmp_path / "src/event_object_movement.c").write_text(MOVEMENT)
    p = tmp_path / "graphics/object_events"
    (p / "pics/people/red").mkdir(parents=True)
    (p / "palettes").mkdir(parents=True)
    blank = bytes(FRAME)
    (p / "pics/people/red/red_normal.png").write_bytes(tiles_to_png(bytes(FRAME * 2), None, 4))
    (p / "pics/people/red/red_run.png").write_bytes(tiles_to_png(bytes(FRAME * 2), None, 4))
    (p / "pics/people/man_frlg.png").write_bytes(tiles_to_png(bytes(FRAME * 3), None, 6))
    return tmp_path


def fake_rom(monkeypatch):
    art = {0: {"tag": 0x1100, "w": 16, "h": 32, "size": FRAME, "pics": [0, 256, 512], "pal": pal(3)},
           1: {"tag": 0x1103, "w": 16, "h": 32, "size": FRAME, "pics": [1024, 1280, 1536], "pal": pal(9)}}
    monkeypatch.setattr(fg, "read_object_graphics", lambda rom: art)
    d = bytearray(2048)
    for i, o in enumerate((0, 256, 512, 1024, 1280, 1536)):
        d[o:o + FRAME] = frame(i + 1)
    return Rom(bytes(d), "x")


def names(monkeypatch):
    import json
    from pathlib import Path
    real = json.loads((Path(eg.__file__).parent / "data" / "frlg_objgfx.json").read_text())
    real["gfx"] = {"0": "OBJ_EVENT_GFX_RED_NORMAL", "1": "OBJ_EVENT_GFX_MAN"}
    monkeypatch.setattr(json, "loads", lambda t, _l=json.loads: real if "OBJ_EVENT_GFX_RED_NORMAL" in t and '"pal_tags"' in t else _l(t))


def test_tree_maps_follow_the_wiring(tmp_path):
    m = eg._object_tree_maps(make_tree(tmp_path))
    assert m["ptrs"]["OBJ_EVENT_GFX_RED_NORMAL"] == "gObjectEventGraphicsInfo_RedNormal"
    assert m["info"]["gObjectEventGraphicsInfo_RedNormal"] == ("OBJ_EVENT_PAL_TAG_PLAYER_RED", "sPicTable_RedNormal", 16, 32)
    assert m["tables"]["sPicTable_RedNormal"] == [("gObjectEventPic_RedNormal", 2, 4, 0), ("gObjectEventPic_RedNormal", 2, 4, 1), ("gObjectEventPic_RedRun", 2, 4, 1)]
    assert m["tables"]["sPicTable_ManFrlg"] == [("gObjectEventPic_ManFrlg", 2, 4, -1)]
    assert "gObjectEventPic_Multi" not in m["pics"]  # built from several files: not a sheet we can write
    assert m["tagpal"]["OBJ_EVENT_PAL_TAG_PLAYER_RED"].endswith("player_frlg.pal")


def test_put_frame_places_tiles_in_row_order():
    t = bytearray(8 * 32)  # a sheet of 2 frames, each 1 tile wide and 2 tall: 2 columns, 2 rows... 4 tiles per row is 2 frames x 2 tiles
    eg._put_frame(t, 4, 1, 2, 1, bytes([7]) * 64)
    assert bytes(t[64:128]) == bytes([7]) * 64 and not any(t[:64])


def test_export_writes_frames_and_palettes_and_is_idempotent(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom = fake_rom(monkeypatch)
    names(monkeypatch)
    rep = eg.export_object_graphics(rom, tree)
    assert rep["graphics_matched"] == 2 and not rep.get("conflicts")
    normal = png_to_tiles((tree / "graphics/object_events/pics/people/red/red_normal.png").read_bytes())
    # frame 0 and 1 of the sheet come from the ROM's entries 0 and 1; frame tiles are 2 wide, 4 tall: 8 tiles per frame, row order
    assert normal[:64] == frame(1)[:64] and normal[64:128] == frame(2)[:64]
    run = png_to_tiles((tree / "graphics/object_events/pics/people/red/red_run.png").read_bytes())
    assert run[64:128] == frame(3)[:64] and not any(run[:64])  # the entry that names the other sheet's frame 1
    man = png_to_tiles((tree / "graphics/object_events/pics/people/man_frlg.png").read_bytes())
    assert man[:64] == frame(4)[:64]
    assert jasc_to_gba_pal((tree / "graphics/object_events/palettes/player_frlg.pal").read_text()) == pal(3)
    assert eg.export_object_graphics(rom, tree)["differences"] == {}


def test_shared_sheet_with_different_art_is_a_conflict(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom = fake_rom(monkeypatch)
    names(monkeypatch)
    (tree / "src/data/object_events/object_event_pic_tables.h").write_text(TABLES.replace("gObjectEventPic_ManFrlg", "gObjectEventPic_RedRun"))
    before = (tree / "graphics/object_events/pics/people/red/red_run.png").read_bytes()
    rep = eg.export_object_graphics(rom, tree)
    assert rep["conflicts"] and (tree / "graphics/object_events/pics/people/red/red_run.png").read_bytes() == before


def test_wrong_frame_count_is_reported_not_written(tmp_path, monkeypatch):
    tree = make_tree(tmp_path)
    rom = fake_rom(monkeypatch)
    names(monkeypatch)
    (tree / "src/data/object_events/object_event_pic_tables.h").write_text(TABLES.replace("    overworld_frame(gObjectEventPic_RedRun, 2, 4, 1),\n", ""))
    rep = eg.export_object_graphics(rom, tree)
    assert "OBJ_EVENT_GFX_RED_NORMAL" in rep["frame_mismatch"]


def test_anchors_find_the_tables_by_structure():
    n = 150
    d = bytearray(0x4000)
    info = 0x2000
    for i in range(n):
        o = info + 0x24 * i
        d[o + 8:o + 10] = (16).to_bytes(2, "little")
        d[o + 10:o + 12] = (32).to_bytes(2, "little")
        for k in (0x10, 0x14, 0x18, 0x1C):
            d[o + k:o + k + 4] = (0x08000000 + 0x100).to_bytes(4, "little")
        d[0x400 + 4 * i:0x400 + 4 * i + 4] = (0x08000000 + o).to_bytes(4, "little")
    for i in range(16):
        d[0x1000 + 8 * i:0x1000 + 8 * i + 4] = (0x08000000 + 0x200).to_bytes(4, "little")
        d[0x1000 + 8 * i + 4:0x1000 + 8 * i + 6] = (0x1100 + i).to_bytes(2, "little")
    r = Rom(bytes(d), "x")
    assert fg.anchor_object_graphics(r) == 0x400
    assert fg.anchor_object_palettes(r) == 0x1000


def test_pic_coords_are_found_by_vote_and_read():
    rows = [(0x88, 0)] + [(0x55, 16), (0x66, 10), (0x87, 4), (0x55, 13), (0x76, 9), (0x88, 1), (0x65, 12), (0x76, 9)] + [(0x44, 3)] * 20
    d = bytearray(0x400)
    for i, (s, y) in enumerate(rows):
        d[0x100 + 4 * i:0x100 + 4 * i + 2] = bytes([s, y])
    r = Rom(bytes(d), "x")
    assert fg._coord_sig("5510660a") == bytes.fromhex("5510000066" "0a0000")
    assert fg.anchor_pic_coords(r, "front") == 0x100


def test_pic_coords_export_replaces_both_branches(tmp_path, monkeypatch):
    from upc import export_species
    d = tmp_path / "src/data/pokemon/species_info"
    d.mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/species.h").write_text("")
    (d / "gen_1_families.h").write_text("""\
    [SPECIES_BULBASAUR] =
    {
        .frontPicSize = P_GBA_STYLE_SPECIES_GFX ? MON_COORDS_SIZE(32, 40) : MON_COORDS_SIZE(40, 40),
        .frontPicYOffset = P_GBA_STYLE_SPECIES_GFX ? 14 : 13,
        .backPicSize = MON_COORDS_SIZE(64, 64),
        .backPicYOffset = 0,
    },
""")
    monkeypatch.setattr(fg, "read_pic_coords", lambda rom, *a: {1: {"front": (0x55, 16), "back": (0x64, 3)}})
    monkeypatch.setitem(export_species.TABLES["species"], "1", "SPECIES_BULBASAUR")
    rep = eg.export_pic_coords(Rom(bytes(0x100), "x"), tmp_path)
    text = (d / "gen_1_families.h").read_text()
    assert ".frontPicSize = MON_COORDS_SIZE(40, 40)," in text and ".frontPicYOffset = 16," in text
    assert ".backPicSize = MON_COORDS_SIZE(48, 32)," in text and ".backPicYOffset = 3," in text
    assert rep["difference_counts"] == {"frontPicSize": 1, "frontPicYOffset": 1, "backPicSize": 1, "backPicYOffset": 1}
    assert eg.export_pic_coords(Rom(bytes(0x100), "x"), tmp_path)["differences"] == {}
