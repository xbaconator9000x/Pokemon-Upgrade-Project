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


def status_icons(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool) -> list[str]:
    """PSN, PAR, SLP, FRZ, BRN, PKRS, FNT: one sheet in the same order in both engines."""
    f, got = tree / "graphics/interface/status_icons.png", []
    for n, size in (("gStatusGfx_Icons", 1024), ("gStatusPal_Icons", 32)):
        m = re.search(r"^\s+0x0*([0-9a-f]{8})\s+" + n + r"\s*$", map_text, re.M)
        off = _follow(hack, base, int(m[1], 16)) if m else None
        try:
            got.append(lz77_decompress(hack, off) if off is not None and hack[off] == 0x10 else b"")
        except (ValueError, IndexError):
            got.append(b"")
        if len(got[-1]) < size:
            return []
    if f.exists() and not dry_run:
        to_png(got[0][:1024], got[1][:32], f, 4, 16)
    return ["status icons: the hack's own"] if f.exists() else []


BALLS = ("POKE", "GREAT", "SAFARI", "ULTRA", "MASTER", "NET", "DIVE", "NEST", "REPEAT", "TIMER", "LUXURY", "PREMIER")
OPEN_COLOURS = 0x0840C1C4                                                   # FireRed 1.0: the colour a Pokemon has as it leaves each ball


def ball_colours(hack: bytes, base: bytes, tree: Path, dry_run: bool) -> list[str]:
    """Pink out of a Poke Ball, blue out of a Great Ball ... and grey out of all of them in Ghost Grey."""
    f, at = tree / "src/battle_anim_throw.c", OPEN_COLOURS - 0x08000000
    if hack[0xAC:0xB0] != b"BPRE" or hack[0xBC] or base[at:at + 4] != bytes.fromhex("df7af07a") or not f.exists():
        return []
    off = _follow(hack, base, OPEN_COLOURS)
    if off is None or not 0 < off < len(hack) - 24 or any(hack[off + i] == 0xFF and hack[off + i + 1] == 0xFF for i in range(0, 24, 2)) or hack[off:off + 24] == base[at:at + 24]:
        return []
    c = [int.from_bytes(hack[off + i:off + i + 2], "little") for i in range(0, 24, 2)]
    if any(x > 0x7FFF for x in c) or c[0] != 0x7ADF and 0x7ADF in c:          # CFRU: the same colours, its balls are in another order
        return []
    t, rgb = f.read_text(), lambda x: f"RGB({x & 31}, {x >> 5 & 31}, {x >> 10})"
    new = {f"BALL_{n}": rgb(x) for n, x in zip(BALLS, c)}
    other = rgb(c[0]) if len(set(c)) == 1 else None                           # one colour for all: for the balls only the new engine has too
    u = re.sub(r"(\[(BALL_\w+)\] =\s*\{[^{}]*?(?:\([^)]*\)[^{}]*?)*?\.openFadeColor = )RGB\([^)]*\)", lambda m: m[1] + (new.get(m[2]) or other or m[0][len(m[1]):]), t)
    if u != t and not dry_run:
        f.write_text(u)
    return ["ball colours: the hack's own"] if u != t else []


def to_png(gfx: bytes, pal: bytes, path: Path, wide: int = 8, most: int = 256) -> None:
    from .export_tilesets import write_png
    tiles = len(gfx) // 32
    rows = [bytearray(8 * wide) for _ in range((tiles + wide - 1) // wide * 8)]
    for t in range(tiles):
        for y in range(8):
            for x in range(4):
                b = gfx[t * 32 + y * 4 + x]
                rows[t // wide * 8 + y][t % wide * 8 + x * 2], rows[t // wide * 8 + y][t % wide * 8 + x * 2 + 1] = b & 15, b >> 4
    colours = []
    for i in range(len(pal) // 2):
        c = int.from_bytes(pal[i * 2:i * 2 + 2], "little")
        colours.append(((c & 31) * 255 // 31, (c >> 5 & 31) * 255 // 31, (c >> 10 & 31) * 255 // 31))
    path.write_bytes(write_png(8 * wide, rows, colours + [(0, 0, 0)] * (most - len(colours))))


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
    said = status_icons(hack, base, map_text, tree, dry_run) + ball_colours(hack, base, tree, dry_run)
    if e is None:
        return said + ["party screen: background not found in the ROM, left as the expansion's"]
    if not dry_run:
        to_png(e["gPartyMenuBg_Gfx"], e["gPartyMenuBg_Pal"], d / "bg.png")
        (d / "bg.bin").write_bytes(e["gPartyMenuBg_Tilemap"])
        no_buttons(tree, e["gPartyMenuBg_Tilemap"])
    return said + ["party screen: the hack's own background"]
