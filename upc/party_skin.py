"""FireRed's party screen background on the expansion's party screen.

The expansion's party menu draws Emerald's olive background; FireRed's is blue-green. The three pieces (tiles, tilemap,
palette) come from the hack's ROM (found through the code that loads them, as the bag background is) and replace the
expansion's `graphics/party_menu/bg.png` and `bg.bin`, which the build turns into its own formats."""
from __future__ import annotations

import re
from pathlib import Path

from .bag_skin import _follow
from .export_tilesets import lz77_decompress

SYMBOLS = ("gPartyMenuBg_Gfx", "gPartyMenuBg_Pal", "gPartyMenuBg_Tilemap")


def extract(hack: bytes, base: bytes, map_text: str) -> dict[str, bytes] | None:
    out = {}
    for n in SYMBOLS:
        m = re.search(r"^\s+0x0*([0-9a-f]{8})\s+" + n + r"\s*$", map_text, re.M)
        if not m:
            return None
        off = _follow(hack, base, int(m[1], 16))
        if off is None or off >= len(hack):
            return None
        if hack[off] == 0x10:
            out[n] = lz77_decompress(hack, off)
        elif n == "gPartyMenuBg_Pal":
            out[n] = hack[off:off + 352]
        else:
            return None
    if len(out["gPartyMenuBg_Gfx"]) % 32 or len(out["gPartyMenuBg_Tilemap"]) != 2048:
        return None
    return out


def to_png(gfx: bytes, pal: bytes, path: Path) -> None:
    from PIL import Image
    tiles = len(gfx) // 32
    rows = (tiles + 7) // 8
    im = Image.new("P", (64, rows * 8), 0)
    px = im.load()
    for t in range(tiles):
        for y in range(8):
            for x in range(4):
                b = gfx[t * 32 + y * 4 + x]
                for k, v in enumerate((b & 15, b >> 4)):
                    px[(t % 8) * 8 + x * 2 + k, (t // 8) * 8 + y] = v
    colours = []
    for i in range(len(pal) // 2):
        c = int.from_bytes(pal[i * 2:i * 2 + 2], "little")
        colours += [(c & 31) * 255 // 31, ((c >> 5) & 31) * 255 // 31, ((c >> 10) & 31) * 255 // 31]
    im.putpalette(colours + [0] * (768 - len(colours)))
    im.save(path)


def no_buttons(tree: Path, tilemap: bytes) -> None:
    """The screen that shows two partners' teams has no buttons and paints FireRed's plain tile, number 14, over their place. Another
    tile sits there in CFRU's art, which gave a striped box; the place is painted like what is beside it."""
    cell = int.from_bytes(tilemap[2 * (17 * 32 + 22):][:2], "little")
    f = tree / "src/party_menu.c"
    if f.exists():
        t = f.read_text()
        f.write_text(re.sub(r"FillBgTilemapBufferRect\(1, \d+, 23, 17, 7, 2, \d+\)", f"FillBgTilemapBufferRect(1, {cell & 0x3FF}, 23, 17, 7, 2, {cell >> 12})", t))


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    d = tree / "graphics/party_menu"
    if not (d / "bg.png").exists():
        return []
    e = extract(hack, base, map_text)
    if e is None:
        return ["party screen: background not found in the ROM, left as the expansion's"]
    if not dry_run:
        to_png(e["gPartyMenuBg_Gfx"], e["gPartyMenuBg_Pal"], d / "bg.png")
        (d / "bg.bin").write_bytes(e["gPartyMenuBg_Tilemap"])
        no_buttons(tree, e["gPartyMenuBg_Tilemap"])
    return ["party screen: the hack's own background"]
