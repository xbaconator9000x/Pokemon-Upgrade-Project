"""The interface graphics resolver, on a synthetic decomp, ROM pair and expansion tree."""
import struct

from upc import resolve_interface as ri
from upc.export_tilesets import lz77_compress, tiles_to_png

R = 0x08000000


def tiles(seed, n=4):
    return bytes((seed + i * 7 + i // 32) & 0xFF for i in range(32 * n))


def pal(seed):
    return struct.pack("<16H", *((seed + i * 321) & 0x7FFF for i in range(16)))


def jasc(raw):
    from upc.export_tilesets import gba_pal_to_jasc
    return gba_pal_to_jasc(raw).encode()


DEX, ICONS, PAL, MAP_ = tiles(1), tiles(90), pal(5), bytes(range(200)) * 2
DECOMP_C = '''const u32 gDex_Tiles[] = INCBIN_U32("graphics/pokedex/dex.4bpp.lz");
const u16 gDex_Pal[] = INCBIN_U16("graphics/pokedex/dex.gbapal");
static const u8 sTypeIcons[] = INCBIN_U8("graphics/interface/types.4bpp");
const u32 gDex_Map[] = INCBIN_U32("graphics/pokedex/dex.bin.lz");
const u32 gTitle[] = INCBIN_U32("graphics/title_screen/x.4bpp.lz");
'''
FILES = {"graphics/pokedex/dex.4bpp.lz": lz77_compress(DEX), "graphics/pokedex/dex.gbapal": PAL,
         "graphics/interface/types.4bpp": ICONS, "graphics/pokedex/dex.bin.lz": lz77_compress(MAP_)}
AT = {"graphics/pokedex/dex.4bpp.lz": 0x200, "graphics/pokedex/dex.gbapal": 0x400,
      "graphics/interface/types.4bpp": 0x500, "graphics/pokedex/dex.bin.lz": 0x700}
LINK = f" .rodata 0x08000200 0x800 build/src/x.o\n 0x{R+0x200:08x} gDex_Tiles\n 0x{R+0x400:08x} gDex_Pal\n 0x{R+0x700:08x} gDex_Map\n"


def make(tmp_path):
    decomp, tree = tmp_path / "decomp", tmp_path / "tree"
    base = bytearray(b"\xff" * 0x2000)
    for i, (name, data) in enumerate(FILES.items()):
        (decomp / name).parent.mkdir(parents=True, exist_ok=True)
        (decomp / name).write_bytes(data)
        base[AT[name]:AT[name] + len(data)] = data
        base[0x100 + 4 * i:0x104 + 4 * i] = (R + AT[name]).to_bytes(4, "little")
    (decomp / "src").mkdir()
    (decomp / "src/x.c").write_text(DECOMP_C)
    (tree / "src").mkdir(parents=True)
    d = tree / "graphics/pokedex_frlg"
    d.mkdir(parents=True)
    (d / "screen.png").write_bytes(tiles_to_png(DEX, PAL, 2))  # renamed in the tree: found by content
    (d / "screen.pal").write_bytes(jasc(PAL))
    (d / "screen.bin").write_bytes(MAP_)
    (tree / "graphics/types").mkdir()
    (tree / "graphics/types/types.png").write_bytes(tiles_to_png(ICONS, None, 4))
    return decomp, tree, bytes(base)


def snapshot(tree):
    return {p: p.read_bytes() for p in tree.rglob("*") if p.is_file()}


def run(decomp, tree, base, hack, **kw):
    return ri.resolve_interface(hack, base, LINK, tree, decomp, **kw)


def test_vanilla_changes_nothing(tmp_path):
    decomp, tree, base = make(tmp_path)
    before = snapshot(tree)
    r = run(decomp, tree, base, base)
    assert r["assets"] == 4 and r["changed"] == 0 and not r["written"] and not r["skipped"] and not r["not_located"]
    assert snapshot(tree) == before


def test_repointed_and_in_place_changes_arrive_and_a_second_run_writes_nothing(tmp_path):
    decomp, tree, base = make(tmp_path)
    hack = bytearray(base)
    new_dex, new_icons, new_pal, new_map = tiles(33, 6), tiles(140), pal(900), bytes(reversed(MAP_))
    for slot, at, blob in ((0, 0x1000, lz77_compress(new_dex)), (1, 0x1400, new_pal), (3, 0x1600, lz77_compress(new_map))):
        hack[at:at + len(blob)] = blob
        hack[0x100 + 4 * slot:0x104 + 4 * slot] = (R + at).to_bytes(4, "little")
    hack[0x500:0x500 + len(new_icons)] = new_icons  # static asset, edited in place
    before = snapshot(tree)
    dry = run(decomp, tree, base, bytes(hack), dry_run=True)
    assert len(dry["written"]) == 4 and snapshot(tree) == before
    r = run(decomp, tree, base, bytes(hack))
    d = tree / "graphics/pokedex_frlg"
    assert not r["skipped"] and {w["by"] for w in r["written"]} == {"content"}
    assert b"".join(ri.png_tiles((d / "screen.png").read_bytes(), 4)) == new_dex
    assert ri.file_colours(d / "screen.pal") == list(struct.unpack("<16H", new_pal))
    assert (d / "screen.bin").read_bytes() == new_map
    assert b"".join(ri.png_tiles((tree / "graphics/types/types.png").read_bytes(), 4)) == new_icons
    again = run(decomp, tree, base, bytes(hack))
    assert again["written"] == [] and len(again["unchanged"]) == 4


def test_metatile_layout_is_kept(tmp_path):
    data = tiles(3, 8)
    blank = tiles_to_png(bytes(32 * 8), None, 4)
    png = ri.tiles_into_png(data, 4, blank, (2, 2))
    assert b"".join(ri.png_tiles(png, 4, (2, 2))) == data and b"".join(ri.png_tiles(png, 4)) != data
    t = tmp_path / "graphics"
    t.mkdir()
    (t / "a.png").write_bytes(png)
    assert ri.Tree(tmp_path).tiles(data, 4)["graphics/a.png"] == (2, 2)


def test_redrawn_art_goes_by_name_and_ties_are_left_alone(tmp_path):
    decomp, tree, base = make(tmp_path)
    hack = bytearray(base)
    hack[0x500:0x580] = tiles(200)
    (tree / "graphics/types/types.png").write_bytes(tiles_to_png(tiles(77), None, 4))
    (tree / "src/y.c").write_text('static const u8 sTypeIcons[] = INCGFX_U8("graphics/types/types.png", ".4bpp");\n')
    r = run(decomp, tree, base, bytes(hack), dry_run=True)
    assert [(w["file"], w["by"]) for w in r["written"]] == [("graphics/types/types.png", "symbol")]
    (tree / "src/y.c").unlink()
    r = run(decomp, tree, base, bytes(hack), dry_run=True)
    assert not r["written"] and "no counterpart" in r["skipped"][0]
    for n in ("one", "two"):
        (tree / f"graphics/types/{n}.png").write_bytes(tiles_to_png(ICONS, None, 4))
    r = run(decomp, tree, base, bytes(hack), dry_run=True)
    assert not r["written"] and "several files" in r["skipped"][0]
