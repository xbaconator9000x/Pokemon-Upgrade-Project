"""Battle scenery: the hack's backgrounds (with the grass or water that slides past at the start) and its text box.

FireRed keeps twenty backgrounds in one table, in the same order as the expansion's first twenty environments; the six that Emerald gives to
Team Magma, Team Aqua and the Elite Four are FireRed's two indoor ones and its own Elite Four, so those places are used for them, and a map's
battle scene is pointed there. The text box has the same tiles and layout in both games and is a straight copy.
"""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .bag_skin import _follow
from .export_tilesets import gba_pal_to_jasc, lz77_decompress, png_to_tiles, tiles_to_png
from .speech import _symbol

ORDER = ("GRASS", "LONG_GRASS", "SAND", "UNDERWATER", "WATER", "POND", "MOUNTAIN", "CAVE", "BUILDING", "PLAIN", "FRONTIER", "GYM", "LEADER",
         "MAGMA", "AQUA", "SIDNEY", "PHOEBE", "GLACIA", "DRAKE", "CHAMPION")
SCENES = {"INDOOR_1": "AQUA", "INDOOR_2": "MAGMA", "LORELEI": "SIDNEY", "BRUNO": "PHOEBE", "AGATHA": "GLACIA", "LANCE": "DRAKE", "LINK": "FRONTIER"}
FOLDER = "graphics/battle_environment/upc"
MARK = "// UPC: the hack's own battle backgrounds"


def lz77_length(data: bytes, off: int) -> int:
    """Bytes a packed block takes up, padded to a word."""
    size, p, out = int.from_bytes(data[off + 1:off + 4], "little"), off + 4, 0
    if data[off] != 0x10 or not size:
        raise ValueError("not an LZ77 stream")
    while out < size:
        flags, p = data[p], p + 1
        for bit in range(8):
            if out >= size:
                break
            if flags & (0x80 >> bit):
                out, p = out + (data[p] >> 4) + 3, p + 2
            else:
                out, p = out + 1, p + 1
    return (p - off + 3) & ~3


def _table(hack: bytes, map_text: str) -> int | None:
    """The table's place in the hack: GetBattleTerrainGfxPtrs loads its address."""
    at = _symbol(map_text, "GetBattleTerrainGfxPtrs")
    if at is None:
        return None
    at -= 0x08000000
    for o in range((at + 3) & ~3, at + 0x40, 4):
        t = int.from_bytes(hack[o:o + 4], "little") - 0x08000000
        if 0 < t < len(hack) - 400 and not t & 3 and all(0 < p - 0x08000000 < len(hack) for p in struct.unpack_from("<5I", hack, t)):
            return t
    return None


def backgrounds(hack: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    tree = Path(tree)
    info, types = tree / "src/data/battle_environment.h", tree / "include/constants/map_types.h"
    if not (info.exists() and types.exists()):
        return []
    t, m, table = info.read_text(), types.read_text(), _table(hack, map_text)
    if MARK in t:
        return []
    if table is None:
        return ["battle backgrounds: table not found in the ROM, left as the expansion's"]
    files: dict[str, bytes] = {}
    decl, left = [], []
    for i, name in enumerate(ORDER):
        ptrs = [p - 0x08000000 for p in struct.unpack_from("<5I", hack, table + 20 * i)]
        entry = re.search(r"\[BATTLE_ENVIRONMENT_" + name + r"\] =\n    \{.*?\n    \},", t, re.S)
        try:
            if not entry or any(not 0 < p < len(hack) - 8 for p in ptrs):
                raise ValueError("no such place")
            blobs = [hack[p:p + lz77_length(hack, p)] for p in ptrs[:4]]
            for p in ptrs[:4]:
                lz77_decompress(hack, p)
            pal = lz77_decompress(hack, ptrs[4])[:96].ljust(96, b"\0")
        except (ValueError, IndexError):
            left.append(name.replace("_", " ").lower())
            continue
        names = []
        for p, b, ext in [*zip(ptrs, blobs, ("tiles", "map", "entry_tiles", "entry_map")), (ptrs[4], pal, "pal")]:
            sym = f"sUpcBattle_{p:x}"
            names.append(sym)
            if sym not in files:
                files[sym] = b
                decl.append(f'static const {"u16" if ext == "pal" else "u32"} {sym}[] = INCBIN_{"U16" if ext == "pal" else "U32"}("{FOLDER}/{p:x}.bin");\n')
        body = entry[0]
        for field, val in (("background", f"{{.tileset = {names[0]}, .tilemap = {names[1]}}}"), ("entry", f"{{.tileset = {names[2]}, .tilemap = {names[3]}}}"), ("palette", names[4])):
            body = re.sub(rf"(\.{field}\s*=\s*)[^\n]*,\n", lambda k: f"{k[1]}{val},\n", body, count=1)
        t = t.replace(entry[0], body, 1)
    if len(left) == len(ORDER):
        return ["battle backgrounds: could not be read, left as the expansion's"]
    k = t.index("const struct BattleEnvironment gBattleEnvironmentInfo")
    # a file of its own, read once: the Classic/Modern choice reads battle_environment.h twice
    t = t[:k] + MARK + '\n#include "data/upc_battle_backgrounds.h"\n\n' + t[k:]
    scenes = 0
    for fr, em in SCENES.items():
        m, n = re.subn(rf"(#define MAP_BATTLE_SCENE_{fr}\s+)MAP_BATTLE_SCENE_NORMAL\b", rf"\g<1>MAP_BATTLE_SCENE_{em}", m)
        scenes += n
    if not dry_run:
        (tree / FOLDER).mkdir(parents=True, exist_ok=True)
        for sym, b in files.items():
            (tree / FOLDER / f"{sym[11:]}.bin").write_bytes(b)
        (tree / "src/data/upc_battle_backgrounds.h").write_text("#ifndef GUARD_UPC_BATTLE_BACKGROUNDS_H\n#define GUARD_UPC_BATTLE_BACKGROUNDS_H\n\n" + "".join(decl) + "\n#endif\n")
        info.write_text(t)
        types.write_text(m)
    return [f"battle backgrounds: the hack's own, {len(ORDER) - len(left)} places, {scenes} map scenes" + (f" (left as the expansion's: {', '.join(left)})" if left else "")]


def text_box(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    d = Path(tree) / "graphics/battle_interface"
    got = []
    for s in ("Gfx", "Pal", "Tilemap"):
        a = _symbol(map_text, f"gBattleInterface_Textbox_{s}")
        a = _follow(hack, base, a) if a else None
        if a is None or not (d / "textbox_map.bin").exists():
            return []
        try:
            got.append(lz77_decompress(hack, a))
        except ValueError:
            return ["battle text box: could not be read, left as the expansion's"]
    tiles, pal, tmap = got
    if len(tmap) != (d / "textbox_map.bin").stat().st_size or len(pal) < 32 or not tiles:
        return ["battle text box: not the usual shape, left as the expansion's"]
    if not dry_run:
        (d / "textbox.png").write_bytes(tiles_to_png(tiles, pal[:32], 16))
        (d / "textbox_map.bin").write_bytes(tmap)
        for i in range(2):
            if len(pal) >= 32 * i + 32:
                with open(d / f"textbox_{i}.pal", "w", newline="") as f:
                    f.write(gba_pal_to_jasc(pal[32 * i:32 * i + 32]))
    return ["battle text box: the hack's own"]


BOXES = {"singles_player": ("SinglesPlayer", 8), "singles_opponent": ("SinglesOpponent", 4), "doubles_player": ("DoublesPlayer", 4),
         "doubles_opponent": ("DoublesOpponent", 4), "safari": ("Safari", 8)}
# pieces of FireRed's one sheet (gBattleInterface_Gfx): first tile and count of each of the expansion's files
PIECES = {"hpbar": (0, 12), "expbar": (12, 9), "status": (21, 15), "misc": (36, 11), "hpbar_anim": (47, 18), "misc_frameend": (65, 1), "ball_display": (66, 4),
          "ball_caught_indicator": (70, 1), "status2": (71, 15), "status3": (86, 15), "status4": (101, 15), "healthbox_doubles_player_frameend": (116, 1),
          "healthbox_doubles_player_frameend_bar": (117, 1)}
# FireRed's boxes have "Lv" and the "/" of the HP drawn in; the expansion prints both, so they are painted over: (left, top, right, bottom)
PRINTED = ((56, 4, 80, 15), (56, 21, 76, 35))


def _paint_over(tiles: bytes, tall: int) -> bytes:
    """Text colours (1 and 3) inside the printed places become the colour of the box (2). `tiles`: two blocks of 8 by `tall` tiles."""
    out = bytearray(tiles)
    for x0, y0, x1, y1 in PRINTED if tall == 8 else PRINTED[:1]:      # only the player's box shows HP as figures
        for y in range(y0, min(y1, 8 * tall)):
            for x in range(x0, x1):
                n = (x // 64) * 8 * tall + (y // 8) * 8 + x // 8 % 8
                k, s = 32 * n + y % 8 * 4 + x % 8 // 2, 4 * (x & 1)
                if out[k] >> s & 15 in (1, 3):
                    out[k] = out[k] & ~(15 << s) & 255 | 2 << s
    return bytes(out)


def health_boxes(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    d = Path(tree) / "graphics/battle_interface"

    def at(name):
        a = _symbol(map_text, name)
        return _follow(hack, base, a) if a else None
    sheet, box, bar = at("gBattleInterface_Gfx"), at("gBattleInterface_Healthbox_Pal"), at("gBattleInterface_Healthbar_Pal")
    if not (d / "healthbox_singles_player.png").exists() or None in (sheet, box, bar) or max(sheet + 118 * 32, box + 32, bar + 32) > len(hack):
        return []
    out: dict[str, bytes] = {}
    try:
        for name, (sym, tall) in BOXES.items():
            a = at(f"gHealthbox{sym}Gfx")
            try:
                raw = lz77_decompress(hack, a) if a is not None else b""
            except (ValueError, IndexError):
                if name != "safari":      # the least seen one may be broken in the hack too
                    raise
                continue
            if len(raw) != 128 * tall * 4:
                return ["health boxes: not the usual shape, left as the expansion's"]
            if name != "safari":
                raw = _paint_over(raw, tall)
            order = [(c // 8) * 8 * tall + r * 8 + c % 8 for r in range(tall) for c in range(16)]
            out[f"healthbox_{name}"] = tiles_to_png(b"".join(raw[32 * n:32 * n + 32] for n in order), hack[box:box + 32], 16)
    except (ValueError, IndexError):
        return ["health boxes: could not be read, left as the expansion's"]
    for name, (first, count) in PIECES.items():
        f = d / f"{name}.png"
        if not f.exists():
            return ["health boxes: the expansion's files are not the expected ones, left alone"]
        png = f.read_bytes()
        was, wide = png_to_tiles(png), int.from_bytes(png[16:20], "big") // 8
        new = hack[sheet + 32 * first:sheet + 32 * (first + count)]
        out[name] = tiles_to_png(new + was[len(new):], hack[bar:bar + 32] if name == "ball_display" else hack[box:box + 32], wide)
    f = d / "ball_status_bar.png"
    png = f.read_bytes()
    out["ball_status_bar"] = tiles_to_png(png_to_tiles(png), hack[box:box + 32], int.from_bytes(png[16:20], "big") // 8)
    if not dry_run:
        for name, b in out.items():
            (d / f"{name}.png").write_bytes(b)
    return ["health boxes: the hack's own boxes, bars, status marks and colours"]


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    return backgrounds(hack, map_text, tree, dry_run) + text_box(hack, base, map_text, tree, dry_run) + health_boxes(hack, base, map_text, tree, dry_run)
