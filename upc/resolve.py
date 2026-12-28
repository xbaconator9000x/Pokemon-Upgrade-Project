"""Resolve divergences between a hack and the converted build, one known part of the game at a time.

Each resolver knows what a part of FireRed is called in the decomp (`gGraphics_TitleScreen_BoxArtMonTiles`) and where the same
thing lives in the pokeemerald-expansion tree (`graphics/title_screen_frlg/firered/box_art_mon.png`). It finds where the *hack*
points that symbol (the literal pool word in the title screen code, which a hack repoints), reads the data from there, and writes
it into the tree if it differs. On a vanilla ROM every resolver changes nothing.
"""

from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path

from . import codediff
from .export_tilesets import _chunk, lz77_decompress, png_palette, read_png

TITLE = "graphics/title_screen_frlg"
# decomp symbol -> (tree file, kind, bits per pixel / palette count). The FireRed and LeafGreen title screens keep their art in
# different folders of the tree; `title_assets(version)` swaps the folder.
TITLE_ASSETS = {
    "gGraphics_TitleScreen_GameTitleLogoPals": (f"{TITLE}/firered/game_title_logo.pal", "pal", 13),
    "gGraphics_TitleScreen_GameTitleLogoTiles": (f"{TITLE}/firered/game_title_logo.png", "tiles", 8),
    "gGraphics_TitleScreen_GameTitleLogoMap": (f"{TITLE}/firered/game_title_logo.bin", "map", 0),
    "gGraphics_TitleScreen_BoxArtMonPals": (f"{TITLE}/firered/box_art_mon.pal", "pal", 1),
    "gGraphics_TitleScreen_BoxArtMonTiles": (f"{TITLE}/firered/box_art_mon.png", "tiles", 4),
    "gGraphics_TitleScreen_BoxArtMonMap": (f"{TITLE}/firered/box_art_mon.bin", "map", 0),
    "gGraphics_TitleScreen_BackgroundPals": (f"{TITLE}/firered/background.pal", "pal", 1),
    "gGraphics_TitleScreen_CopyrightPressStartTiles": (f"{TITLE}/copyright_press_start.png", "tiles", 4),
    "gGraphics_TitleScreen_CopyrightPressStartMap": (f"{TITLE}/copyright_press_start.bin", "map", 0),
}


def game_version(rom: bytes) -> str:
    """'leafgreen' for a LeafGreen ROM (game code BPG*), else 'firered'."""
    from . import basegame
    code = rom[0xAC:0xB0].decode("ascii", "replace")
    if code not in ("BPRE", "BPGE"):
        found = basegame.detect(bytes(rom), rom[0xBC]) if len(rom) > 0xBC else None
        code = found[0] if found else code
    return "leafgreen" if code.startswith("BPG") else "firered"


def base_mismatch(hack: bytes, base: bytes) -> str | None:
    """Why `base` cannot be the ROM `hack` was built on: another game or another revision. Every offset the resolvers
    compare would be wrong, and they would write garbage into the tree."""
    def ident(r: bytes) -> str:
        if len(r) <= 0xBC:
            return "not a GBA ROM"
        code = r[0xAC:0xB0].decode("ascii", "replace")
        if code not in ("BPRE", "BPGE", "BPEE", "AXVE", "AXPE"):   # a hack that renamed itself: go by what it was built from
            from . import basegame
            found = basegame.detect(r, r[0xBC])
            code = found[0] if found and found[1] >= 0.9 else code
        return f"{code} revision {r[0xBC]}"
    if ident(hack) != ident(base):
        return (f"the hack is {ident(hack)} but --base is {ident(base)}: give the vanilla ROM of the same game and revision, "
                "with the linker map of that build")
    return None


def title_assets(version: str) -> dict:
    return {k: (v[0].replace("/firered/", f"/{version}/"), v[1], v[2]) for k, v in TITLE_ASSETS.items()}


def _pal_text(raw: bytes, count: int, keep: str | None) -> str:
    cols = [(v & 31, v >> 5 & 31, v >> 10 & 31) for v in struct.unpack(f"<{len(raw) // 2}H", raw)]
    total = 16 * count
    old = [ln for ln in (keep or "").splitlines()[3:] if ln.strip()]
    lines = [" ".join(str(c * 255 // 31) for c in rgb) for rgb in cols[:total]]
    if keep and len(old) > total:
        lines += old[total:]
        total = len(old)
    return "\r\n".join(["JASC-PAL", "0100", str(max(total, len(lines)))] + lines) + "\r\n"


def _indexed_png(tiles: bytes, bpp: int, cols: int, pal_rgb: list[tuple[int, int, int]]) -> bytes:
    per = 32 if bpp == 4 else 64
    rows = (len(tiles) // per + cols - 1) // cols
    tiles = tiles + b"\0" * (rows * cols * per - len(tiles))
    w, h = cols * 8, rows * 8
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        ty, py = divmod(y, 8)
        row = bytearray()
        for tx in range(cols):
            o = (ty * cols + tx) * per + py * (4 if bpp == 4 else 8)
            seg = tiles[o:o + (4 if bpp == 4 else 8)]
            if bpp == 4:
                for b in seg:
                    row.append((b & 15) << 4 | b >> 4)  # left pixel is the low nibble on the GBA
            else:
                row += seg
        raw += row
    n = 16 if bpp == 4 else 256
    pal = bytearray()
    for i in range(n):
        pal += bytes(pal_rgb[i]) if i < len(pal_rgb) else b"\0\0\0"
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, bpp, 3, 0, 0, 0))
            + _chunk(b"PLTE", bytes(pal)) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b""))


def _png_pixels(png: bytes) -> list[list[int]]:
    return read_png(png)[3]


# Assets compiled into title_screen.c as static INCBINs have no symbol in the map. They are found by their content: the decomp's
# own file bytes, searched for in the vanilla ROM, give the place a hack edits in place.
# (compressed tiles, palette, tree PNG that carries both, tiles per row)
TITLE_STATIC_BY_VERSION = {
    "firered": [("graphics/title_screen/firered/flames.4bpp.lz", "graphics/title_screen/firered/flames.gbapal", f"{TITLE}/firered/flames.png", 2)],
    "leafgreen": [("graphics/title_screen/leafgreen/leaves.4bpp.lz", "graphics/title_screen/leafgreen/leaves.gbapal", f"{TITLE}/leafgreen/leaves.png", 2)],
}
TITLE_STATIC = TITLE_STATIC_BY_VERSION["firered"]


def _follow_pointer(base: bytes, hack: bytes, off: int) -> int:
    """Where the hack keeps what the base keeps at `off`: if a pointer word to it (a sprite sheet table entry, say) points
    elsewhere in the hack, that place; otherwise the same place, edited in place."""
    want = (codediff.ROM_BASE + off).to_bytes(4, "little")
    p = base.find(want)
    while p >= 0:
        if p % 4 == 0 and hack[p:p + 4] != want:
            v = int.from_bytes(hack[p:p + 4], "little")
            if codediff.ROM_BASE <= v < codediff.ROM_BASE + len(hack):
                return v - codediff.ROM_BASE
        p = base.find(want, p + 1)
    return off


def _resolve_static(hack: bytes, base: bytes, decomp: Path, tree: Path, rep: dict, dry_run: bool, version: str = "firered") -> None:
    for lz, pal, rel, cols in TITLE_STATIC_BY_VERSION[version]:
        f = tree / rel
        if not f.exists() or not (decomp / lz).exists() or not (decomp / pal).exists():
            rep["skipped"].append(rel)
            continue
        at, pat = base.find((decomp / lz).read_bytes()), base.find((decomp / pal).read_bytes())
        if at < 0 or pat < 0:
            rep["skipped"].append(rel)
            continue
        at, pat = _follow_pointer(base, hack, at), _follow_pointer(base, hack, pat)
        try:
            tiles = lz77_decompress(hack, at)
        except ValueError:
            rep["skipped"].append(f"{rel}: not compressed data in the hack")
            continue
        raw = hack[pat:pat + 32]
        rgb = [((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31) for v in struct.unpack("<16H", raw)]
        new, old = _indexed_png(tiles, 4, cols, rgb), f.read_bytes()
        if not tiles or len(_png_pixels(new)) != len(_png_pixels(old)):
            rep["skipped"].append(f"{rel}: picture size differs from the expansion's")
            continue
        if _png_pixels(new) == _png_pixels(old) and png_palette(new) == png_palette(old):
            rep["unchanged"].append(rel)
            continue
        rep["written"].append({"file": rel, "symbol": Path(lz).name, "from_offset": f"0x{at:06X}"})
        if not dry_run:
            f.write_bytes(new)


def _flip_tile(tile: bytes, bpp: int, h: bool, v: bool) -> bytes:
    rows = [tile[y * bpp:(y + 1) * bpp] for y in range(8)]  # a row of 8 pixels is `bpp` bytes
    if h:
        rows = [bytes((b & 15) << 4 | b >> 4 if bpp == 4 else b for b in row[::-1]) for row in rows]
    return b"".join(rows[::-1] if v else rows)


def repack_tiles(tiles: bytes, tilemap: bytes, bpp: int, capacity: int) -> tuple[bytes, bytes]:
    """Fit a longer picture into `capacity` tiles without changing what is on screen: keep only the tiles the tilemap shows,
    store copies and mirror images once, and point the tilemap at the new places. Tile 0 stays first. Raises ValueError
    when the picture still does not fit, or when the tilemap shows tiles that are not in the picture."""
    per = 8 * bpp
    count = len(tiles) // per
    kept: list[bytes] = []
    seen: dict[bytes, tuple[int, int]] = {}  # tile as shown -> (new index, flip bits)

    def place(i: int) -> tuple[int, int]:
        tile = tiles[i * per:(i + 1) * per]
        if tile not in seen:
            for h, v in ((0, 0), (1, 0), (0, 1), (1, 1)):
                seen.setdefault(_flip_tile(tile, bpp, h, v), (len(kept), h << 10 | v << 11))
            kept.append(tile)
        return seen[tile]

    if count:
        place(0)
    out = []
    for e in struct.unpack(f"<{len(tilemap) // 2}H", tilemap[:len(tilemap) // 2 * 2]):
        if e & 0x3FF >= count:
            raise ValueError(f"its tilemap shows tile {e & 0x3FF}, past the picture's {count}")
        i, flips = place(e & 0x3FF)
        out.append((e & 0xFC00 ^ flips) | i)
    if len(kept) > capacity:
        raise ValueError(f"it shows {len(kept)} different tiles, the expansion has room for {capacity}")
    return b"".join(kept) + bytes((capacity - len(kept)) * per), struct.pack(f"<{len(out)}H", *out)


REWRITTEN = 0.20   # share of the title code's bytes a hack may change before it is treated as different code


def title_status(base: bytes, hack: bytes, map_text: str) -> dict[str, str]:
    """For each title asset, whether the hack's code still uses the decomp's data for it. 'in place': the code word naming it is
    unchanged, so the data at the decomp's address is what the hack shows. 'repointed': the word names new data. 'unverified':
    the hack's title code is largely different (a title written from scratch leaves the old data unused, so equal or empty
    data there says nothing), or the word was replaced by something that is not an address."""
    syms = {n: a for a, n in codediff.parse_symbols(map_text)}
    secs = [x for x in codediff.parse_map(map_text) if x["section"].startswith(".text") and codediff.module(x["obj"]) == "src/title_screen"]
    total = sum(x["size"] for x in secs)
    rewritten = False
    if total:
        diff = sum(base[i] != hack[i] for x in secs for i in range(x["addr"] - codediff.ROM_BASE, x["addr"] - codediff.ROM_BASE + x["size"]))
        rewritten = diff / total > REWRITTEN
    out = {}
    for name in TITLE_ASSETS:
        if name not in syms:
            continue
        if rewritten:
            out[name] = "unverified"
            continue
        want = (syms[name] + codediff.ROM_BASE).to_bytes(4, "little")
        status = "unverified"
        for x in secs:
            o = x["addr"] - codediff.ROM_BASE
            for p in range(o, o + x["size"] - 3, 4):
                if base[p:p + 4] != want:
                    continue
                v = int.from_bytes(hack[p:p + 4], "little")
                if hack[p:p + 4] == want:
                    status = "in place" if status != "repointed" else status
                elif codediff.ROM_BASE <= v < codediff.ROM_BASE + len(hack):
                    status = "repointed"
        out[name] = status
    return out


LOGO_WIDE_ROWS = 128           # 512 eight bit tiles: the logo's own 16 KB block and the next one
TITLE_CODE = "src/title_screen_frlg.c"
_BG_BLOCK = re.compile(r"(\.bg = ([12]),\s*\.charBaseIndex = )(\d)")


def is_empty_picture_header(data: bytes) -> bool:
    return len(data) >= 4 and data[0] == 0x10 and int.from_bytes(data[1:4], "little") == 0


def _is_empty_picture(hack: bytes, off: int) -> bool:
    return is_empty_picture_header(hack[off:off + 4])


def _layer_blocks(tree: Path) -> list[tuple[str, str]] | None:
    f = tree / TITLE_CODE
    return [(m[2], m[3]) for m in _BG_BLOCK.finditer(f.read_text())] if f.exists() else None


def can_widen_logo(tree: Path) -> bool:
    """The title code lays out four layers, one 16 KB block each. The logo (layer 0, 8 bit) may take layer 1's block when the
    box art moves to block 2 and the copyright text to block 3, whose first 8 KB are free of tilemaps, so the copyright
    picture must be 256 tiles or fewer. Already moved counts as possible."""
    blocks = _layer_blocks(tree)
    if blocks not in ([("1", "1"), ("2", "2")], [("1", "2"), ("2", "3")]):
        return False
    png = tree / "graphics/title_screen_frlg/copyright_press_start.png"
    try:
        w, h = read_png(png.read_bytes())[:2]
    except (OSError, ValueError, struct.error):
        return False
    return w * h // 64 <= 256


def widen_logo(tree: Path) -> bool:
    """Move layers 1 and 2 up one block each, so the logo can use two. Safe to run again."""
    if not can_widen_logo(tree):
        return False
    if _layer_blocks(tree) == [("1", "2"), ("2", "3")]:
        return True
    f = tree / TITLE_CODE
    f.write_text(_logo_lz(_BG_BLOCK.sub(lambda m: f"{m[1]}{int(m[3]) + 1}", f.read_text())))
    return True


LAYER_TILES = 512              # a four bit layer has 16 KB of video memory to itself
LOGO_SOLO_ROWS = 160           # 640 eight bit tiles when the logo is the only layer: the engine copies at most 40 KB to video memory at a time
_SOLO_MARK = "// UPC: the logo is the whole title screen"
_SOLO_TITLE = ("gGraphics_TitleScreen_BoxArtMonMap", "gGraphics_TitleScreen_CopyrightPressStartMap")


def _logo_lz(s: str) -> str:
    """The expansion's own tile compressor gives up on a dense picture this large; its LZ77 path takes it."""
    return s.replace('firered/game_title_logo.png", ".8bpp.smol"', 'firered/game_title_logo.png", ".8bpp.lz"')


def solo_logo(tree: Path) -> bool:
    """Drop layers 1 and 2, which the hack leaves blank, so the logo picture can use their video memory. Safe to run again."""
    f = tree / TITLE_CODE
    if not f.exists():
        return False
    s = f.read_text()
    if _SOLO_MARK in s:
        return True
    s, a = re.subn(r"^ +DecompressAndCopyTileDataToVram\([12], .*\n", "", s, flags=re.M)
    s, b = re.subn(r"^( +)ShowBg\(([12])\);", r"\1HideBg(\2);", s, flags=re.M)
    if a != 4 or not b:
        return False
    f.write_text(_logo_lz(s).replace("static const struct BgTemplate sBgTemplates[]", f"{_SOLO_MARK}\nstatic const struct BgTemplate sBgTemplates[]", 1))
    return True


def title_pointers(base: bytes, hack: bytes, map_text: str) -> dict[str, int]:
    """Where the hack points each title screen asset: symbol -> file offset. A symbol no code word names stays where the base has it."""
    syms = {n: a for a, n in codediff.parse_symbols(map_text)}
    secs = [s for s in codediff.parse_map(map_text) if s["section"].startswith(".text") and codediff.module(s["obj"]) == "src/title_screen"]
    out = {}
    for name in TITLE_ASSETS:
        if name not in syms:
            continue
        out[name] = syms[name]
        want = (syms[name] + codediff.ROM_BASE).to_bytes(4, "little")
        for s in secs:
            o = s["addr"] - codediff.ROM_BASE
            for p in range(o, o + s["size"] - 3, 4):
                if base[p:p + 4] == want and hack[p:p + 4] != want:
                    v = int.from_bytes(hack[p:p + 4], "little")
                    if codediff.ROM_BASE <= v < codediff.ROM_BASE + len(hack):
                        out[name] = v - codediff.ROM_BASE
    return out


def resolve_title_screen(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False, decomp: Path | None = None) -> dict:
    ptr = title_pointers(base, hack, map_text)
    rep = {"written": [], "unchanged": [], "skipped": [], "unverified": []}
    widen: set[str] = set()
    status = title_status(base, hack, map_text) if map_text else {}
    version = game_version(hack)
    assets = title_assets(version)
    pals: dict[str, bytes] = {}
    for name, (rel, kind, n) in assets.items():
        if name in ptr and kind == "pal":
            pals[rel.rsplit("/", 1)[1].split(".")[0]] = hack[ptr[name]:ptr[name] + 32 * n]
    pending: list[tuple[str, str, str, int, bytes, bool]] = []  # (group, rel, symbol, offset, data, same)
    bad_groups: set[str] = set()
    solo = all(k in ptr and _is_empty_picture(hack, ptr[k]) for k in _SOLO_TITLE) and (tree / TITLE_CODE).exists()
    remapped: dict[str, bytes] = {}  # tilemaps rewritten because their picture was repacked
    for name, (rel, kind, n) in assets.items():
        group = rel.rsplit("/", 1)[1].split(".")[0]  # a picture, its palette and its tilemap are used together
        if name not in ptr:
            rep["skipped"].append(name)
            continue
        if status.get(name) == "unverified":
            rep["unverified"].append(name)   # its code was rewritten: the data at the decomp's address may be unused
            bad_groups.add(group)
            continue
        f = tree / rel
        if not f.exists():
            rep["skipped"].append(name)
            continue
        off = ptr[name]
        if solo and group in ("box_art_mon", "copyright_press_start") and kind != "pal":
            continue                             # blank in the hack; solo_logo() takes these layers out
        try:
            if kind == "pal":
                new = _pal_text(hack[off:off + 32 * n], n, f.read_text()).encode()
                same = new.splitlines()[3:3 + 16 * n] == f.read_bytes().splitlines()[3:3 + 16 * n]
            elif kind == "map":
                new = remapped.get(name) or lz77_decompress(hack, off)
                if not new:
                    raise ValueError("empty data in the hack")
                same = new == f.read_bytes()
            else:
                tiles = lz77_decompress(hack, off)
                old = f.read_bytes()
                w = read_png(old)[0]
                pal_name = {"game_title_logo": "game_title_logo", "box_art_mon": "box_art_mon"}.get(f.stem)
                raw = pals.get(pal_name or "background", b"")
                rgb = [((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31)
                       for v in struct.unpack(f"<{len(raw) // 2}H", raw)] if raw else []
                if not tiles:
                    if _is_empty_picture(hack, off):   # the hack blanked this layer: it must not show the expansion's art through
                        tiles = bytes(len(_png_pixels(old)) * w * n // 8)
                    else:
                        raise ValueError("empty data in the hack")
                new = _indexed_png(tiles, n, w // 8, rgb)
                cols, px_new, px_old = w // 8, _png_pixels(new), _png_pixels(old)
                if len(px_new) < len(px_old):         # a shorter picture is padded with blank rows to the size the code expects
                    tiles = tiles + bytes((len(px_old) - len(px_new)) * w * n // 8)
                    new = _indexed_png(tiles, n, w // 8, rgb)
                    px_new = _png_pixels(new)
                if len(px_new) > len(px_old):         # a longer picture must be repacked, along with its tilemap
                    size = f"picture is {len(px_new)} rows in the hack, {len(px_old)} in the expansion"
                    partner = name.removesuffix("Tiles") + "Map"
                    if partner not in ptr or not (tree / assets[partner][0]).exists():
                        raise ValueError(f"{size}, and it has no tilemap to repack it with")
                    tmap = lz77_decompress(hack, ptr[partner])
                    room = w * len(px_old) // 64
                    if n == 4:       # a four bit layer has its own 16 KB, less where the wide logo pushed the copyright text up
                        room = 256 if any("Logo" in x for x in widen) and f.stem == "copyright_press_start" else LAYER_TILES
                    try:
                        tiles, remapped[partner] = repack_tiles(tiles, tmap, n, LOGO_SOLO_ROWS * w // 64 if solo and n == 8 else room)
                        if n == 4:       # no more blank tiles than the picture had before
                            used = 1 + max((e & 0x3FF for (e,) in struct.iter_unpack("<H", remapped[partner])), default=0)
                            tiles = tiles[:32 * max(w * len(px_old) // 64, -(-used // (w // 8)) * (w // 8))]
                        if n == 4 or solo:
                            widen.add(name)
                    except ValueError as e:
                        if not (f.stem == "game_title_logo" and n == 8 and can_widen_logo(tree)):
                            raise ValueError(f"{size}, and {e}") from None
                        try:   # two blocks of video memory instead of one, with the title code changed to match
                            tiles, remapped[partner] = repack_tiles(tiles, tmap, n, w * LOGO_WIDE_ROWS // 64)
                        except ValueError as e2:
                            raise ValueError(f"{size}, and {e2}") from None
                        widen.add(name)
                    new = _indexed_png(tiles, n, w // 8, rgb)
                    px_new = _png_pixels(new)
                if len(px_new) != len(px_old) and name not in widen:        # the expansion's code expects this picture's size
                    raise ValueError(f"picture is {len(px_new)} rows in the hack, {len(px_old)} in the expansion")
                same = px_new == px_old
        except (ValueError, struct.error) as e:
            rep["skipped"].append(f"{name}: {e}")
            bad_groups.add(group)
            continue
        pending.append((group, rel, name, off, new, same))
    for group, rel, name, off, new, same in pending:
        if group in bad_groups and name not in rep["unverified"]:
            rep["skipped"].append(f"{name}: left as the expansion has it, because its picture could not be carried")
        elif same:
            rep["unchanged"].append(rel)
        else:
            rep["written"].append({"file": rel, "symbol": name, "from_offset": f"0x{off:06X}"})
            if not dry_run:
                (tree / rel).write_bytes(new)
            if name in widen and solo:
                rep["solo_logo"] = "patched src/title_screen_frlg.c" if not dry_run and solo_logo(tree) else "needs the title code patched"
            elif name in widen and "Logo" in name:
                rep["wide_logo"] = "patched src/title_screen_frlg.c" if not dry_run and widen_logo(tree) else "needs the title code patched"
    if decomp:
        _resolve_static(hack, base, decomp, tree, rep, dry_run, version)
    return rep


# Expansion defaults that make a ported GBA game look or behave unlike any GBA game. Each entry: config file, switch,
# retail value, why. The battle rules (B_* generation switches) are not here: the Classic/Modern option chooses those at
# run time (battle_rules.py).
RETAIL_DEFAULTS = [
    ("species_enabled.h", "P_NEW_EVOS_IN_REGIONAL_DEX", "FALSE", "Pichu, Cleffa, Crobat and the like inside the Kanto Pokedex, which shifts every number after them"),
    ("quickstart.h", "ENABLE_QUICKSTART", "FALSE", "SELECT on the title screen starts a developer new game"),
    ("general.h", "EXPANSION_INTRO", "FALSE", "the expansion's own intro movie after the copyright screen"),
    ("overworld.h", "OW_ENABLE_DNS", "FALSE", "time-of-day tint over the whole overworld"),
    ("overworld.h", "OW_OBJECT_VANILLA_SHADOWS", "TRUE", "a shadow under every overworld sprite"),
    ("overworld.h", "OW_POISON_DAMAGE", "GEN_3", "poison hurts in the field, as in every GBA game"),
    ("overworld.h", "OW_PC_PRESS_B", "GEN_3", "B while holding a Pokemon in the PC"),
    ("overworld.h", "OW_CHOOSE_FROM_PC_AND_PARTY", "FALSE", "a tutor or trader is shown a Pokemon of the team, not of the boxes"),
    ("overworld.h", "OW_PC_HEAL", "GEN_3", "deposited Pokemon heal, as in every GBA game"),
    ("overworld.h", "OW_PC_MOVE_ORDER", "GEN_3", "PC menu order"),
    ("overworld.h", "OW_PC_RELEASE_ITEM", "GEN_3", "a released Pokemon's item"),
    ("overworld.h", "OW_IGNORE_EGGS_ON_HEAL", "GEN_3", "Pokemon Center nurse heals Eggs too"),
    ("item.h", "I_SELL_VALUE_FRACTION", "GEN_3", "items sell for half their price, as in every GBA game"),
    ("item.h", "I_PRICE", "GEN_3", "prices of the GBA games"),
    ("item.h", "I_BERRY_PRICE", "GEN_3", "prices of the GBA games"),
    ("item.h", "I_KEY_ESCAPE_ROPE", "GEN_3", "an Escape Rope is an ordinary item that is used up"),
    ("item.h", "I_KEY_FOSSILS", "GEN_3", "fossils are key items"),
    ("battle.h", "B_OVERWORLD_FOG", "GEN_3", "fog on a map does nothing in battle; the new engine starts Misty Terrain, pink background and all"),
    ("battle.h", "B_THUNDERSTORM_TERRAIN", "FALSE", "a thunderstorm on a map is rain in battle, without Electric Terrain"),
    ("battle.h", "B_OVERWORLD_SNOW", "GEN_3", "snow on a map is hail in battle where it is anything (see resolve_snow)"),
    ("battle.h", "B_MOVE_REARRANGEMENT_IN_BATTLE", "GEN_3", "SELECT swaps move slots in battle, as in every GBA game"),
    ("battle.h", "B_SHOW_EFFECTIVENESS", "SHOW_EFFECTIVENESS_NEVER", "a type-effectiveness label in place of the PP count"),
    ("battle.h", "B_SHOW_CATEGORY_ICON", "FALSE", "move category icons on the summary screen"),
    ("battle.h", "B_SHOW_MOVE_DESCRIPTION", "FALSE", "L opens a move description in battle"),
    ("battle.h", "B_LAST_USED_BALL", "FALSE", "R throws the last used Ball in battle"),
    ("battle.h", "B_SHOW_TARGETS", "FALSE", "target arrows before choosing a move"),
    ("summary_screen.h", "P_SUMMARY_SCREEN_RENAME", "FALSE", "a rename option on the summary screen"),
    ("summary_screen.h", "P_SUMMARY_SCREEN_IV_HYPERTRAIN", "FALSE", "hyper-training marks on stats"),
    ("summary_screen.h", "P_SUMMARY_SCREEN_MOVE_RELEARNER", "FALSE", "a move relearner on the summary screen"),
    ("summary_screen.h", "P_SUMMARY_SCREEN_NATURE_COLORS", "FALSE", "nature colours on stats"),
]


def default_extras() -> list[str]:
    """Switches the user wants at their modern value in every port (upc/data/engine_extras.txt)."""
    f = Path(__file__).parent / "data" / "engine_extras.txt"
    if not f.exists():
        return []
    return [l.strip() for l in f.read_text().splitlines() if l.strip() and not l.startswith("#")]


def has_clock(rom: bytes) -> bool:
    """Whether the game can read a real-time clock. The chip hangs off the cartridge's GPIO port, whose control register no FireRed
    routine touches, so a hack that tells the time has its address in the code and one without a clock does not."""
    i = rom.find(b"\xc8\x00\x00\x08")
    while i >= 0:
        if not i & 3:
            return True
        i = rom.find(b"\xc8\x00\x00\x08", i + 1)
    return False


def resolve_engine_defaults(tree: Path, dry_run: bool = False, keep: tuple = (), hack: bytes | None = None) -> list[str]:
    """Set RETAIL_DEFAULTS in the tree's config headers. Returns 'SWITCH VALUE (why)' for each switch it changed; a switch
    the tree does not have is skipped (older or newer expansions). The day and night tint is only kept for a `hack` with a clock (or
    when asked for by name): a game that never tells the time was drawn to look the same all day."""
    import re
    out = []
    extras = tuple(default_extras())
    if hack is not None and not has_clock(hack):
        extras = tuple(x for x in extras if x != "OW_ENABLE_DNS")
    keep = tuple(keep) + extras
    for fn, name, value, why in RETAIL_DEFAULTS:
        if name in keep:
            continue
        f = tree / "include/config" / fn
        if not f.exists():
            continue
        t = f.read_text()
        n = re.sub(rf"(#define\s+{name}\s+)\S+", lambda m: m.group(1) + value, t, count=1)
        if n == t:
            continue
        if not dry_run:
            f.write_text(n)
        out.append(f"{name} {value} ({why})")
    return out


def resolve_snow(tree: Path, hack: bytes, dry_run: bool = False) -> list[str]:
    """FireRed's battles know nothing of snow on the map. The Complete FireRed Upgrade made it hail, and there it stays."""
    from .battle_scripts import own_engine
    from .rom import Rom
    f = Path(tree) / "src/battle_util.c"
    old = "            case WEATHER_SNOW:\n                if (!(gBattleWeather & B_WEATHER_ICY_ANY))\n"
    if own_engine(Rom(hack)) or not f.exists() or old not in (t := f.read_text()):
        return []
    if not dry_run:
        f.write_text(t.replace(old, old.replace("if (!(", "if (!IS_FRLG && !("), 1))
    return ["snow on a map does nothing in battle, as in FireRed"]


def resolve_tile_alloc(tree: Path, dry_run: bool = False) -> list[str]:
    """The expansion's check in BgTileAllocOp takes 0 for a failure, but 0 is what reserving tiles returns (and a fine first tile), so every
    screen that lets the engine place its windows stops on the crash screen: FireRed's credits and Pokedex. Only -1 is a failure."""
    f = Path(tree) / "src/bg.c"
    if not f.exists() or "    fatal_assertf(result > 0);\n" not in (t := f.read_text()):
        return []
    if not dry_run:
        f.write_text(t.replace("    fatal_assertf(result > 0);\n", "    fatal_assertf(result >= 0);\n"))
    return ["credits: no longer stop on the crash screen (window tiles are handed out from 0 up)"]


def _default_options(rom: bytes, at: int) -> tuple[int, int, int] | None:
    """Bytes 0x13 to 0x15 of the settings after FireRed's SetDefaultOptions has run on zeroes. None when the code is not of that kind."""
    r, m = [0] * 8, {0x13: 0, 0x14: 0, 0x15: 0}
    for x in range(at, at + 0x60, 2):
        op = rom[x] | rom[x + 1] << 8
        if op == 0x4770:                                    # bx lr
            return m[0x13], m[0x14], m[0x15]
        d, s, off = op & 7, op >> 3 & 7, op >> 6 & 31
        if op >> 11 == 0b00100:                             # movs rd, #n
            r[op >> 8 & 7] = op & 0xFF
        elif op >> 11 == 0b01111 and off in m:              # ldrb
            r[d] = m[off]
        elif op >> 11 == 0b01110 and off in m:              # strb
            m[off] = r[d] & 0xFF
        elif op >> 6 == 0b0100001001:                       # negs
            r[d] = -r[s] & 0xFFFFFFFF
        elif op >> 6 == 0b0100000000:                       # ands
            r[d] &= r[s]
        elif op >> 6 == 0b0100001100:                       # orrs
            r[d] |= r[s]
        elif op >> 11 not in (0b01001, 0b01101):            # ldr
            return None
    return None


def resolve_default_options(tree: Path, hack: bytes, base: bytes, map_text: str, dry_run: bool = False) -> list[str]:
    """The settings a new game starts with: text speed, window border, sound, battle style, battle animations, what L and R do."""
    import re
    m = re.search(r"0x0*([0-9a-f]{8})\s+SetDefaultOptions\b", map_text)
    f = Path(tree) / "src/new_game.c"
    if m:
        at = (int(m.group(1), 16) & ~1) - 0x08000000
    else:                                                   # a static routine, not in the map: found by its code
        at = base.find(bytes.fromhex("144b1a68117d0820404208400121084310751a68117d07200840"))
    if at < 0 or not f.exists():
        return []
    was, new = _default_options(base, at), _default_options(hack, at)
    if not was or not new or was == new:
        return []
    t = f.read_text()
    out = []
    speed = new[1] & 7
    for name, value, before, limit in (("optionsTextSpeed", 2 if speed > 3 else speed, was[1] & 7, 3), ("optionsWindowFrameType", new[1] >> 3, was[1] >> 3, 19),
                                       ("optionsSound", new[2] & 1, was[2] & 1, 1), ("optionsBattleStyle", new[2] >> 1 & 1, was[2] >> 1 & 1, 1),
                                       ("optionsBattleSceneOff", new[2] >> 2 & 1, was[2] >> 2 & 1, 1), ("optionsButtonMode", new[0], was[0], 2)):
        if value == before or value > limit:
            continue
        n, k = re.subn(rf"(gSaveBlock2Ptr->{name} = )[^;]+;", rf"\g<1>{value};", t, count=1)
        if not k:
            n, k = re.subn(r"(static void SetDefaultOptions\(void\)\n\{\n)", rf"\g<1>    gSaveBlock2Ptr->{name} = {value};\n", t, count=1)
        if k:
            t = n
            out.append(f"{name[7:]} {value}")
    if out and not dry_run:
        f.write_text(t)
    return ["new game: starts with the hack's settings: " + ", ".join(out)] if out else []


def resolve_intro_gender(tree: Path, dry_run: bool = False) -> list[str]:
    """A hack with no boy/girl question (Ash Gray: you are always Ash) has some other string where the retail game asks it.
    Showing that string in front of a boy/girl menu is wrong, so the step is skipped and the player is the male avatar."""
    import re
    txt = tree / "data/text/new_game_intro_frlg.inc"
    src = tree / "src/oak_speech.c"
    if not txt.exists() or not src.exists():
        return []
    m = re.search(r"gOakSpeech_Text_AskPlayerGender::\n(.*?)\$\"", txt.read_text(), re.S)
    if not m or re.search(r"\b(boy|girl)\b", m.group(1), re.I):
        return []
    t = src.read_text()
    old = ("            OakSpeechPrintMessage(gOakSpeech_Text_AskPlayerGender, sOakSpeechResources->textSpeed, FALSE);\n"
           "            gTasks[taskId].func = Task_OakSpeech_ShowGenderOptions;")
    new = ("            gSaveBlock2Ptr->playerGender = MALE; // the hack has no boy/girl question\n"
           "            gTasks[taskId].func = Task_OakSpeech_LoadPlayerPic;")
    if old not in t:
        return []
    if not dry_run:
        src.write_text(t.replace(old, new))
    return ["boy/girl question skipped (the hack has none; the player is always the male avatar)"]


def resolve_quest_log(tree: Path, dry_run: bool = False) -> list[str]:
    """Turn off the Quest Log recap ("Previously on your quest...") on Continue. The recap replays scenes recorded in
    the hack's own maps and sprites; in an Ash Gray port it ran in greyscale and never finished, leaving the player
    frozen. Saved scenes are dropped on load so older saves recover too."""
    f = tree / "src/quest_log.c"
    if not f.exists():
        return []
    t = f.read_text()
    old = "        if (gSaveBlock1Ptr->questLog[i].startType != 0)\n            sNumScenes++;"
    new = "        gSaveBlock1Ptr->questLog[i].startType = 0; // upc: recap off\n        if (gSaveBlock1Ptr->questLog[i].startType != 0)\n            sNumScenes++;"
    if old not in t:
        return []
    if not dry_run:
        f.write_text(t.replace(old, new, 1))
    return ["Quest Log recap off on Continue (it replays the hack's scenes in grey and can hang)"]


def resolve_faceplayer(tree: Path, dry_run: bool = False) -> list[str]:
    """`faceplayer` must never turn the player. When a script has no talked-to object (a step-on trigger followed by a
    standard NPC message), the expansion's stale 'selected object' is the player, so Ash was turned to face away from
    the person he was speaking to. FireRed leaves him as he was."""
    f = tree / "src/scrcmd.c"
    if not f.exists():
        return []
    t = f.read_text()
    old = "    if (gObjectEvents[gSelectedObjectEvent].active)\n        ObjectEventFaceOppositeDirection(&gObjectEvents[gSelectedObjectEvent], GetPlayerFacingDirection());"
    new = "    if (gObjectEvents[gSelectedObjectEvent].active && gSelectedObjectEvent != gPlayerAvatar.objectEventId) // upc: never turn the player\n        ObjectEventFaceOppositeDirection(&gObjectEvents[gSelectedObjectEvent], GetPlayerFacingDirection());"
    if old not in t:
        return []
    if not dry_run:
        f.write_text(t.replace(old, new, 1))
    return ["faceplayer no longer turns the player when no object was talked to"]


def resolve_shiny_odds(tree: Path, hack: bytes, base: bytes, map_text: str, odds: int = 16, dry_run: bool = False) -> list[str]:
    """Shiny odds follow later generations (16/65536 = 1 in 4096; the expansion ships Gen 3's 8 = 1 in 8192) unless the
    hack changed the odds itself, which shows as different code in IsMonShiny. The Shiny Charm's extra rolls and the
    force flags are in the expansion and keep working on top of whichever value is set."""
    m = re.search(r"0x0*([0-9a-fA-F]{8})\s+IsMonShiny\b", map_text)
    if not m:
        return ["shiny odds: left alone (IsMonShiny not found in the map)"]
    off = int(m.group(1), 16) & 0x1FFFFFF
    n = 0x60
    if hack[off:off + n] != base[off:off + n]:
        return ["shiny odds: left at the expansion's value, the hack changed its shiny check (check by hand)"]
    f = tree / "include/constants/pokemon.h"
    if not f.exists():
        return []
    t = f.read_text()
    cur = re.search(r"#define SHINY_ODDS\s+(\d+)", t)
    if cur and int(cur.group(1)) != 8:
        return [f"shiny odds: left at {cur.group(1)}/65536, the hack sets its own"]
    new, k = re.subn(r"(#define SHINY_ODDS\s+)\d+", lambda mm: mm.group(1) + str(odds), t, count=1)
    if not k:
        return []
    if not dry_run:
        f.write_text(new)
    return [f"shiny odds: SHINY_ODDS {odds} of 65536 (1 in {65536 // odds}); Shiny Charm unchanged"]


# Chosen by Wade, 17 Dec 2026: modern values that are not the expansion's own defaults.
CHOSEN_MODERN = [
    ("battle.h", "B_SHOW_PARTNER_TARGET", "TRUE", "doubles show which foe your partner is aiming at"),
    ("battle.h", "B_SHOW_TYPES", "SHOW_TYPES_SEEN", "foe types next to the HP bar when choosing a target"),
]


def resolve_chosen_modern(tree: Path, dry_run: bool = False) -> list[str]:
    """Switches set modern on purpose, plus the Exp. Share for the whole party (Gen 6+ behaviour, always on, no item
    or flag needed)."""
    import re
    out = []
    for fn, name, val, why in CHOSEN_MODERN:
        f = tree / "include/config" / fn
        if not f.exists():
            continue
        t = f.read_text()
        new, k = re.subn(r"(#define " + name + r"\s+)\S+", lambda m: m.group(1) + val, t, count=1)
        if k and new != t:
            if not dry_run:
                f.write_text(new)
            out.append(f"{name} {val} ({why})")
    f = tree / "src/battle_util.c"
    if f.exists():
        t = f.read_text()
        old = "    if (I_EXP_SHARE_FLAG <= TEMP_FLAGS_END)\n        return FALSE;\n\n    return FlagGet(I_EXP_SHARE_FLAG);"
        if old in t:
            if not dry_run:
                f.write_text(t.replace(old, "    return TRUE; // upc: Exp. Share on the whole party, always", 1))
            out.append("Exp. Share: the whole party gains experience, always")
    f = tree / "src/battle_script_commands.c"
    if f.exists():
        t = f.read_text()
        anchor = "                    ApplyExperienceMultipliers(&gBattleStruct->battlerExpReward, *expMonId, gBattlerFainted);"
        bonus = ("                    if (holdEffect == HOLD_EFFECT_EXP_SHARE) // upc: held Exp. Share bonus: x1.25 if it battled, x1.5 of the reserve half (3/4 of full) if not\n"
                 "                        gBattleStruct->battlerExpReward += wasSentOut ? gBattleStruct->battlerExpReward / 4 : gBattleStruct->battlerExpReward / 2;\n")
        if anchor in t and "upc: held Exp. Share bonus" not in t:
            if not dry_run:
                f.write_text(t.replace(anchor, bonus + anchor, 1))
            out.append("held Exp. Share: bonus on top (125% if it battled, 75% of full if it did not)")
    return out


# Ash Gray's obedience rule, found by the bytes of its routine in the ROM (the hook patched into the FireRed
# 'IsBattlerModernFatefulEncounter' helper). Pikachu stays wilful until variable 0x6079 reaches 3, Charmeleon, Charizard
# and Mew until 0x6199 is non-zero, and Primeape while 0x7025 is 1. While wilful, a mon obeys only about 29% of the
# time (a random byte above 180) and otherwise ignores its trainer whatever the badges.
ASH_OBEDIENCE = {"offset": 0x89ccb0, "length": 0x96, "sha1": "7f4d0da3132004c9305e0f9a5f63086368b52b9f"}


def resolve_ash_obedience(tree: Path, hack: bytes, dry_run: bool = False) -> list[str]:
    import hashlib
    o, n = ASH_OBEDIENCE["offset"], ASH_OBEDIENCE["length"]
    if hashlib.sha1(hack[o:o + n]).hexdigest() != ASH_OBEDIENCE["sha1"]:
        return []
    f = tree / "src/battle_util.c"
    if not f.exists():
        return []
    t = f.read_text()
    if "upc: Ash Gray obedience" in t:
        return []
    a1 = "    if (B_OBEDIENCE_MECHANICS < GEN_8 && !IsOtherTrainer(gBattleMons[gBattlerAttacker].otId, gBattleMons[gBattlerAttacker].otName))\n        return OBEYS;\n    if (FlagGet(FLAG_BADGE08_GET))"
    b1 = ("    bool32 upcWilful = FALSE; // upc: Ash Gray obedience\n"
          "    u32 upcSpecies = gBattleMons[gBattlerAttacker].species;\n"
          "    if (upcSpecies == SPECIES_PIKACHU) upcWilful = VarGet(0x6079) < 3;\n"
          "    else if (upcSpecies == SPECIES_CHARMELEON || upcSpecies == SPECIES_CHARIZARD || upcSpecies == SPECIES_MEW) upcWilful = VarGet(0x6199) == 0;\n"
          "    else if (upcSpecies == SPECIES_PRIMEAPE) upcWilful = VarGet(0x7025) == 1;\n"
          "    if (upcWilful && (Random() & 255) > 180)\n        upcWilful = FALSE;\n"
          "    if (!upcWilful && B_OBEDIENCE_MECHANICS < GEN_8 && !IsOtherTrainer(gBattleMons[gBattlerAttacker].otId, gBattleMons[gBattlerAttacker].otName))\n        return OBEYS;\n"
          "    if (!upcWilful && FlagGet(FLAG_BADGE08_GET))")
    a2 = "    if (levelReferenced <= obedienceLevel)\n        return OBEYS;"
    b2 = "    if (upcWilful)\n    {\n        obedienceLevel = 0;\n        levelReferenced = gBattleMons[gBattlerAttacker].level;\n    }\n" + a2
    if a1 not in t or a2 not in t:
        return ["Ash Gray obedience: the expansion's obedience code is not in the expected shape, left alone"]
    if not dry_run:
        f.write_text(t.replace(a1, b1, 1).replace(a2, b2, 1))
    return ["Ash Gray obedience: Pikachu, Charmeleon, Charizard, Mew and Primeape disobey until their story variables say otherwise"]


def _literal_words(rom: bytes, lo: int, hi: int) -> set[int]:
    return {int.from_bytes(rom[a:a + 4], "little") for a in range(lo + (lo & 3), hi - 3, 4)}


def _heal_point_from_vars(hack: bytes, map_text: str) -> bool:
    """SetLastHealLocationWarp jumps to code that reads the three respawn variables when the id is 1."""
    from .export_rules import _hook_near, _words
    m = re.search(r"0x0*8([0-9a-f]{6})\s+SetLastHealLocationWarp\b", map_text)
    return bool(m) and any({0x405A, 0x405B, 0x405C} <= _words(hack, t, 0xC0) for t in _hook_near(hack, int(m[1], 16), 0x10))


def resolve_whiteout_vars(tree: Path, hack: bytes, base: bytes, map_text: str, dry_run: bool = False) -> list[str]:
    """Ash Gray reads where a whiteout respawns from three variables (0x405A map group and number, 0x405B x, 0x405C y)
    instead of the heal location table. Found from the three variable ids in the hack's SetWhiteoutRespawnWarpAndHealerNpc.
    When the group/number variable is 0 the standard table is used, so a save that never set it still works."""
    from . import codediff
    fr = codediff.function_ranges(map_text, {"SetWhiteoutRespawnWarpAndHealerNpc"}, len(hack)).get("SetWhiteoutRespawnWarpAndHealerNpc")
    if not fr:
        return []
    lits = _literal_words(hack, *fr)
    three = {0x405A, 0x405B, 0x405C}
    # VarGet takes 16 bits, and one hack has leftovers above them
    if not three <= {w & 0xFFFF for w in lits} or three <= {w & 0xFFFF for w in _literal_words(base, *fr)}:
        return []
    f = tree / "src/heal_location.c"
    if not f.exists():
        return []
    t = f.read_text()
    if "upc: Ash Gray whiteout" in t:
        return []
    a_head = "void SetWhiteoutRespawnWarpAndHealerNPC(struct WarpData *warp)\n{"
    a_early = "        *(warp) = gSaveBlock1Ptr->lastHealLocation;\n        return;"
    a_end = "    gSpecialVar_0x800B = healNpcLocalId;\n}"
    if a_head not in t or a_early not in t or a_end not in t:
        return ["Ash Gray whiteout: the expansion's whiteout code is not in the expected shape, left alone"]
    cases = ""
    if len(hack) > 0x1000000 - 1:
        from .export_heal import map_switch
        from .rom import Rom
        cases = map_switch(Rom(hack), tree)
    helper = ("// upc: the hack's scripts store FireRed's map group and number; the tree's maps have other numbers\n"
              "static u16 UpcMapFromHack(u16 map)\n{\n    switch (map)\n    {\n" + cases + "    }\n    return MAP_UNDEFINED;\n}\n\n"
              "// upc: Ash Gray whiteout respawn point comes from variables 0x405A (group, number << 8), 0x405B (x), 0x405C (y)\n"
              "static void UpcWhiteoutVars(struct WarpData *warp)\n{\n"
              "    u16 map = UpcMapFromHack(VarGet(0x405A));\n\n    if (map == MAP_UNDEFINED)\n        return;\n"
              "    warp->mapGroup = MAP_GROUP(map);\n    warp->mapNum = MAP_NUM(map);\n    warp->warpId = WARP_ID_NONE;\n"
              "    warp->x = VarGet(0x405B);\n    warp->y = VarGet(0x405C);\n}\n\n")
    t = t.replace(a_head, helper + a_head, 1)
    t = t.replace(a_early, a_early.replace("        return;", "        UpcWhiteoutVars(warp);\n        return;"), 1)
    t = t.replace(a_end, "    gSpecialVar_0x800B = healNpcLocalId;\n    UpcWhiteoutVars(warp);\n}", 1)
    from .export_engine_scripts import RESPAWN
    t = t.replace(RESPAWN + "    return FALSE;\n", RESPAWN + "    u16 map = UpcMapFromHack(VarGet(0x405A));\n\n"
                  "    return map != MAP_UNDEFINED && gSaveBlock1Ptr->location.mapGroup == MAP_GROUP(map) && gSaveBlock1Ptr->location.mapNum == MAP_NUM(map);\n", 1)
    if _heal_point_from_vars(hack, map_text):   # Unbound: setrespawn 1 means the place in the variables, for Teleport too
        ow, hh = tree / "src/overworld.c", tree / "include/heal_location.h"
        sig = "void SetLastHealLocationWarp(u8 healLocationId)\n{\n    const struct HealLocation *healLocation = GetHealLocation(healLocationId);\n"
        if ow.exists() and hh.exists() and sig in ow.read_text():
            t = t.replace("static void UpcWhiteoutVars", "void UpcWhiteoutVars", 1)
            if not dry_run:
                o = ow.read_text().replace(sig, sig + "\n    if (healLocationId == HEAL_LOCATION_PALLET_TOWN && VarGet(0x405A) != 0) // UPC\n    {\n"
                                           "        UpcWhiteoutVars(&gSaveBlock1Ptr->lastHealLocation);\n        return;\n    }\n", 1)
                if '"constants/heal_locations.h"' not in o:
                    o = o.replace('#include "constants/event_objects.h"\n', '#include "constants/event_objects.h"\n#include "constants/heal_locations.h"\n', 1)
                ow.write_text(o)
                h = hh.read_text()
                hh.write_text(h.replace("#endif", "void UpcWhiteoutVars(struct WarpData *warp);\n\n#endif", 1))
    # such a place has no nurse in the engine's table, so the engine would take the way without words, and the last Pokemon Center instead of it
    ow, hh = tree / "src/overworld.c", tree / "include/heal_location.h"
    scene = "    return GetHealNpcLocalId(GetHealLocationIndexByWarpData(&gSaveBlock1Ptr->lastHealLocation)) != LOCALID_NONE;\n"
    if ow.exists() and hh.exists() and ow.read_text().count(scene) == 1:
        t = t.replace(a_head, "bool32 UpcWhiteoutNamed(void)\n{\n    return UpcMapFromHack(VarGet(0x405A)) != MAP_UNDEFINED;\n}\n\n" + a_head, 1)
        if not dry_run:
            ow.write_text(ow.read_text().replace(scene, "    if (UpcWhiteoutNamed()) // UPC\n        return TRUE;\n" + scene, 1))
            hh.write_text(hh.read_text().replace("#endif", "bool32 UpcWhiteoutNamed(void);\n\n#endif", 1))
    if not dry_run:
        f.write_text(t)
    return ["Ash Gray whiteout: respawn warp read from variables 0x405A/0x405B/0x405C (standard table when 0x405A is 0)"]


def resolve_no_heal_point(tree: Path, dry_run: bool = False) -> list[str]:
    """A game that is lost before any place to wake up was set: home, as in FireRed, not map 0.0 at 0, 0 (which may not even be in the ROM)."""
    f = tree / "src/overworld.c"
    head = "void SetWarpDestinationToLastHealLocation(void)\n{\n"
    t = f.read_text() if f.exists() else ""
    if t.count(head) != 1 or "upc: nowhere set yet" in t:
        return []
    t = t.replace(head, head + "    struct WarpData *last = &gSaveBlock1Ptr->lastHealLocation;\n\n    if (last->mapGroup == 0 && last->mapNum == 0 && last->x == 0 && last->y == 0) // upc: nowhere set yet\n"
                  "        SetLastHealLocationWarp(HEAL_LOCATION_PALLET_TOWN);\n", 1)
    if '"constants/heal_locations.h"' not in t:
        t = t.replace('#include "constants/event_objects.h"\n', '#include "constants/event_objects.h"\n#include "constants/heal_locations.h"\n', 1)
    if not dry_run:
        f.write_text(t)
    return ["whiteout: home when no place to wake up was set yet"]


DREAM_FLAG, WHITEOUT_WORDS = 0x15C9, {"Dream": 0x1F11D89, "Healer": 0x1F11D25}
WHITEOUT_CHOICE = 0x1EC211C, bytes.fromhex("474f484b3a68d45c")          # where Unbound picks what is said on the way back


def resolve_whiteout_words(tree: Path, hack: bytes, dry_run: bool = False) -> list[str]:
    """Unbound says something else after a whiteout when the place comes from its variables: that it was a dream (once, while a story flag is set),
    or that the player went to the nearest healer, for there is no Pokemon Center in those places."""
    from .export_maps import T
    from .own_menus import _esc, decode
    if hack[WHITEOUT_CHOICE[0]:WHITEOUT_CHOICE[0] + 8] != WHITEOUT_CHOICE[1]:
        return []
    f = tree / "src/field_screen_effect.c"
    t = f.read_text()
    head = "static const u8 *GenerateRecoveryMessage(u8 taskId)\n{\n"
    leave = "        gTasks[taskId].tState = WHITEOUT_CUTSCENE_HEAL_SCRIPT;\n        break;\n"
    turn = "            ObjectEventTurn(&gObjectEvents[gPlayerAvatar.objectEventId], DIR_NORTH);\n            gTasks[taskId].tState = WHITEOUT_CUTSCENE_LEAVE_MSG_SCREEN;\n"
    if "sText_UpcDream" in t:
        return []
    if any(t.count(x) != 1 for x in (head, leave, turn)) or "UpcRespawnFromVars" not in t:
        return ["whiteout words: the engine's cutscene is not in the expected shape, left alone"]
    said = {k: _esc(decode(hack[a:a + 200])) for k, a in WHITEOUT_WORDS.items()}
    west = T["mapsec"].get("109", "MAPSEC_NONE")
    t = t.replace(head, "".join(f'static const u8 sText_Upc{k}[] = _("{w}");\n' for k, w in said.items()) + "\n" + head
                  + f"    if (UpcRespawnFromVars()) // upc: a place of the hack's own\n        return FlagGet({DREAM_FLAG:#x}) ? sText_UpcDream : sText_UpcHealer;\n\n", 1)
    t = t.replace(leave, f"        FlagClear({DREAM_FLAG:#x});\n" + leave, 1)
    t = t.replace("DIR_NORTH);\n            gTasks[taskId].tState = WHITEOUT_CUTSCENE_LEAVE_MSG_SCREEN;\n",
                  f"!UpcRespawnFromVars() ? DIR_NORTH : FlagGet({DREAM_FLAG:#x}) ? DIR_EAST : gMapHeader.regionMapSectionId == {west} ? DIR_WEST : DIR_NORTH);\n            gTasks[taskId].tState = WHITEOUT_CUTSCENE_LEAVE_MSG_SCREEN;\n", 1)
    if '"event_data.h"' not in t:
        t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n', 1)
    if not dry_run:
        f.write_text(t)
    return ["whiteout: the hack's own words where it has no Pokemon Center (the nearest healer, a dream)"]


# Ash Gray's Light Ball also doubles Pikachu's Attack (Gen 4 rule): a hook in CalculateBaseDamage, found by its bytes.
ASH_LIGHT_BALL = {"offset": 0x728950, "length": 0x30, "sha1": "afaed80824085483607b87b98e4a93ba8dbfb33c"}


def resolve_ash_light_ball(tree: Path, hack: bytes, dry_run: bool = False) -> list[str]:
    import hashlib
    o, n = ASH_LIGHT_BALL["offset"], ASH_LIGHT_BALL["length"]
    if hashlib.sha1(hack[o:o + n]).hexdigest() != ASH_LIGHT_BALL["sha1"]:
        return []
    f = tree / "include/config/battle.h"
    if not f.exists():
        return []
    t = f.read_text()
    new, k = re.subn(r"(#define B_LIGHT_BALL_ATTACK_BOOST\s+)\S+", lambda m: m.group(1) + "GEN_4", t, count=1)
    if not k or new == t:
        return []
    if not dry_run:
        f.write_text(new)
    return ["Ash Gray Light Ball: doubles Pikachu's Attack as well as Sp. Atk (B_LIGHT_BALL_ATTACK_BOOST GEN_4)"]


# Ash Gray keeps boxes 2, 3 and 6 out of the automatic and scrolling box order (a pair of helper routines at 0x197600).
# Why: the hack's extra variables (ids above 0x40FF) are stored past the end of SaveBlock1, which is where the PC boxes sit
# in memory, so they live in the slots of boxes 2, 3 and 6 (checked against a real 4.5.3 save: the three non-zero bytes
# in those boxes are variables 0x6000, 0x6061 and 0x7000). A Pokemon put there would overwrite them, and the variables
# show up as Bad Eggs. The port keeps those variables in SaveBlock3, so the boxes are clean and the skip is opt-in
# (`--keep ASH_BOX_SKIP`).
ASH_BOXES = {"offset": 0x197600, "length": 0x2C, "sha1": "75d0293b4ffe97a280b71de07af2e6081b936fe5"}


def resolve_ash_boxes(tree: Path, hack: bytes, dry_run: bool = False) -> list[str]:
    import hashlib
    o, n = ASH_BOXES["offset"], ASH_BOXES["length"]
    if hashlib.sha1(hack[o:o + n]).hexdigest() != ASH_BOXES["sha1"]:
        return []
    st, h = tree / "src/pokemon_storage_system.c", tree / "include/pokemon_storage_system.h"
    pk, fs = tree / "src/pokemon.c", tree / "src/field_specials.c"
    if not all(x.exists() for x in (st, h, pk, fs)):
        return []
    ts, th, tp, tf = st.read_text(), h.read_text(), pk.read_text(), fs.read_text()
    if "UpcNextBox" in ts:
        return []
    edits = [
        (tp, "        boxNo++;\n        if (boxNo == TOTAL_BOXES_COUNT)\n            boxNo = 0;", "        boxNo = UpcNextBox(boxNo); // upc: Ash Gray skips boxes 2, 3 and 6"),
        (tf, "        if (++box == TOTAL_BOXES_COUNT)\n            box = 0;", "        box = UpcNextBox(box); // upc: Ash Gray skips boxes 2, 3 and 6"),
        (ts, "    if (++sChooseBoxMenu->curBox >= TOTAL_BOXES_COUNT)\n        sChooseBoxMenu->curBox = 0;", "    sChooseBoxMenu->curBox = UpcNextBox(sChooseBoxMenu->curBox);"),
        (ts, "    sChooseBoxMenu->curBox = (sChooseBoxMenu->curBox == 0 ? TOTAL_BOXES_COUNT - 1 : sChooseBoxMenu->curBox - 1);", "    sChooseBoxMenu->curBox = UpcPrevBox(sChooseBoxMenu->curBox);"),
        (ts, "            sStorage->newCurrBoxId = StorageGetCurrentBox() + 1;\n            if (sStorage->newCurrBoxId >= TOTAL_BOXES_COUNT)\n                sStorage->newCurrBoxId = 0;", "            sStorage->newCurrBoxId = UpcNextBox(StorageGetCurrentBox());"),
        (ts, "            sStorage->newCurrBoxId = StorageGetCurrentBox() - 1;\n            if (sStorage->newCurrBoxId < 0)\n                sStorage->newCurrBoxId = TOTAL_BOXES_COUNT - 1;", "            sStorage->newCurrBoxId = UpcPrevBox(StorageGetCurrentBox());"),
    ]
    for text, a, _ in edits:
        if a not in text:
            return ["Ash Gray boxes: the expansion's box code is not in the expected shape, left alone"]
    helper = ("\n// upc: Ash Gray never lands on boxes 2, 3 and 6 when stepping to the next or previous box (unless one is the current box)\n"
              "static bool32 UpcSkippedBox(u8 b)\n{\n    return (b == 1 || b == 2 || b == 5) && b != StorageGetCurrentBox();\n}\n\n"
              "u8 UpcNextBox(u8 b)\n{\n    do\n    {\n        if (++b >= TOTAL_BOXES_COUNT)\n            b = 0;\n    } while (UpcSkippedBox(b));\n    return b;\n}\n\n"
              "u8 UpcPrevBox(u8 b)\n{\n    do\n    {\n        b = (b == 0 ? TOTAL_BOXES_COUNT - 1 : b - 1);\n    } while (UpcSkippedBox(b));\n    return b;\n}\n")
    for text, a, b in edits:
        pass
    def sub(t, a, b):
        return t.replace(a, b, 1)
    for text_name, (a, b) in [("p", edits[0][1:]), ("f", edits[1][1:])]:
        pass
    tp = sub(tp, edits[0][1], edits[0][2]); tf = sub(tf, edits[1][1], edits[1][2])
    for e in edits[2:]:
        ts = sub(ts, e[1], e[2])
    ts = ts.replace("u8 StorageGetCurrentBox(void)", helper.lstrip("\n") + "\nu8 StorageGetCurrentBox(void)", 1) if False else ts + helper
    th = th.replace("u8 StorageGetCurrentBox(void);", "u8 StorageGetCurrentBox(void);\nu8 UpcNextBox(u8 b);\nu8 UpcPrevBox(u8 b);", 1)
    if not dry_run:
        st.write_text(ts); h.write_text(th); pk.write_text(tp); fs.write_text(tf)
    return ["Ash Gray boxes: next/previous box and the automatic box choice skip boxes 2, 3 and 6"]


START_HELP_TEXT = {
    "POKEDEX": "A device that records POKéMON secrets\\nupon meeting or catching them.",
    "POKEMON": "Check and organize POKéMON that are\\ntraveling with you in your party.",
    "BAG": "Equipped with pockets for storing items\\nyou bought, received, or found.",
    "PLAYER": "Check your money and other game data.",
    "SAVE": "Save your game with a complete record\\nof your progress to take a break.",
    "OPTION": "Adjust various game settings such as text\\nspeed, game rules, etc.",
    "EXIT": "Close this MENU window.",
    "RETIRE_SAFARI": "Retire from the SAFARI GAME and return to\\nthe registration counter.",
}


def resolve_battle_buttons(tree: Path, dry_run: bool = False) -> list[str]:
    """With L=HELP, what a new game starts with, the help screen took L and R before a battle could: no move info on L and no quick ball on R. In battle those
    two go first now. A button whose use is switched off opens the help as before."""
    f = tree / "src/help_system_util.c"
    if not f.exists():
        return []
    t = f.read_text()
    if "upc: battle buttons" in t:
        return []
    at = "        if (JOY_NEW(R_BUTTON) && gHelpSystemToggleWithRButtonDisabled == TRUE)\n            return 0;\n"
    if t.count(at) != 1:
        return ["battle buttons: the help screen is not in the expected shape, left alone"]
    if not dry_run:
        f.write_text(t.replace(at, at + """        if (gMain.inBattle // upc: battle buttons
         && ((B_SHOW_MOVE_DESCRIPTION && JOY_NEW(B_MOVE_DESCRIPTION_BUTTON)) || (B_LAST_USED_BALL && JOY_NEW(B_LAST_USED_BALL_BUTTON))))
            return 0;
"""))
    return ["battle buttons: L and R are the battle's own in battle, also with L=HELP"]


def resolve_start_help(tree: Path, dry_run: bool = False) -> list[str]:
    """FireRed's start menu shows a one-line help bar under the menu when the button mode is HELP (the default). The
    expansion carries the bar's window code (help_message.c) but its start menu never uses it."""
    f = tree / "src/start_menu.c"
    if not f.exists() or not (tree / "src/help_message.c").exists():
        return []
    t = f.read_text()
    if "upc: start menu help" in t:
        return []
    strings = "".join(f'static const u8 sUpcStartHelp_{k}[] = _("{v}");\n' for k, v in START_HELP_TEXT.items())
    cases = "".join(f"    case MENU_ACTION_{k}: d = sUpcStartHelp_{k}; break;\n" for k in START_HELP_TEXT)
    helper = ("// upc: start menu help\n" + strings +
              "static void UpcStartHelp(bool32 first)\n{\n    const u8 *d = NULL;\n"
              "    if (!IS_FRLG || IsOverworldLinkActive() || InUnionRoom() == TRUE || gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_NORMAL)\n        return;\n"
              "    switch (sCurrentStartMenuActions[sStartMenuCursorPos])\n    {\n" + cases + "    default: break;\n    }\n"
              "    if (d == NULL)\n        return;\n    if (first)\n    {\n        LoadPalette(GetTextWindowPalette(2), BG_PLTT_ID(DLG_WINDOW_PALETTE_NUM), PLTT_SIZE_4BPP);\n        MapNamePopupWindowIdSetDummy();\n        CreateHelpMessageWindow();\n        sUpcHelpUp = TRUE;\n    }\n"
              "    PrintTextOnHelpMessageWindow(d, COPYWIN_FULL);\n}\n\n")
    edits = [
        ("static bool32 InitStartMenuStep(void)\n{", helper + "static bool32 InitStartMenuStep(void)\n{"),
        ("        sStartMenuCursorPos = InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, 9, 16, sNumStartMenuActions, sStartMenuCursorPos);\n",
         "        sStartMenuCursorPos = InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, 9, 16, sNumStartMenuActions, sStartMenuCursorPos);\n        UpcStartHelp(TRUE);\n"),
        ("        sStartMenuCursorPos = Menu_MoveCursor(-1);\n", "        sStartMenuCursorPos = Menu_MoveCursor(-1);\n        UpcStartHelp(FALSE);\n"),
        ("        sStartMenuCursorPos = Menu_MoveCursor(1);\n", "        sStartMenuCursorPos = Menu_MoveCursor(1);\n        UpcStartHelp(FALSE);\n"),
        ("static void RemoveExtraStartMenuWindows(void)\n{", "static bool8 sUpcHelpUp; // upc: start menu help\nstatic void UpcHideStartHelp(void)\n{\n    if (sUpcHelpUp)\n    {\n        DestroyHelpMessageWindow(COPYWIN_FULL);\n        sUpcHelpUp = FALSE;\n    }\n}\n\nstatic void RemoveExtraStartMenuWindows(void)\n{\n    UpcHideStartHelp();"),
        ("static bool8 StartMenuSaveCallback(void)\n{", "static bool8 StartMenuSaveCallback(void)\n{\n    UpcHideStartHelp();"),
        ("sStartMenuItems[sCurrentStartMenuActions[index]].text, 8, (index << 4) + 9);", "sStartMenuItems[sCurrentStartMenuActions[index]].text, 8, IS_FRLG ? index * 15 : (index << 4) + 9);"),
        ("(index << 4) + 9, TEXT_SKIP_DRAW", "IS_FRLG ? index * 15 : (index << 4) + 9, TEXT_SKIP_DRAW"),
        ("InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, 9, 16, sNumStartMenuActions", "InitMenuNormal(GetStartMenuWindowId(), FONT_NORMAL, 0, IS_FRLG ? 0 : 9, IS_FRLG ? 15 : 16, sNumStartMenuActions"),
    ]
    if any(t.count(a) != 1 for a, _ in edits):
        return ["start menu help: the expansion's start menu is not in the expected shape, left alone"]
    for a, b in edits:
        t = t.replace(a, b, 1)
    t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "help_message.h"\n#include "text_window.h"\n', 1)
    m = tree / "src/menu.c"
    mt = m.read_text() if m.exists() else ""
    wold = "AddWindowParameterized(0, 22, 1, 7, (numActions * 2) + 2, 15, 0x139)"
    if wold not in mt:
        return ["start menu help: the expansion's start menu window is not in the expected shape, left alone"]
    if not dry_run:
        o = tree / "src/option_menu.c"
        if o.exists():
            ot = o.read_text()
            lab = '{SHADOW LIGHT_GREEN}NORMAL");'
            if ot.count("gText_ButtonTypeNormal[]") == 1 and lab in ot:
                o.write_text(ot.replace(lab, '{SHADOW LIGHT_GREEN}HELP");', 1))
        m.write_text(mt.replace(wold, "AddWindowParameterized(0, 22, 1, 7, IS_FRLG ? (numActions * 2) - 1 : (numActions * 2) + 2, 15, 0x139)", 1))
        f.write_text(t)
    return ["start menu help: the description bar under the menu (button mode HELP)"]


def _tower_colour(f: Path) -> bool:
    """The Trainer Tower's people speak in their colours too: the expansion has that routine as a comment."""
    if not f.exists():
        return False
    t = f.read_text()
    m = re.search(r"^static void TrainerTowerGetOpponentTextColor\(u8 \w+, u8 facilityClass\)\n\{\n((?:    //.*\n)+)\}\n", t, re.M)
    if not m:
        return False
    body = re.sub(r"^    // ?", "    ", m[1], flags=re.M).replace("NELEMS(", "ARRAY_COUNT(")
    body = body.replace("    gSpecialVar_PrevTextColor = gSpecialVar_TextColor;\n", "").replace("gSpecialVar_TextColor = gender;", "gUpcTextColor = gender + 1; // upc")
    f.write_text(t[:m.start(1)] + "    extern u16 gUpcTextColor;\n" + body + t[m.end(1):])
    return True


def resolve_npc_text_colour(tree: Path, dry_run: bool = False) -> list[str]:
    """FireRed's scripts pick a speaker colour with `textcolor` (red for women, blue for men) and the expansion's FRLG
    mode stubs the command out, so every line comes out black. Make the command real: scripts keep the colour until the
    next script starts. (Colour picked from the speaker's sprite when a script gives none is not carried over.)"""
    sc, fm, sr = tree / "src/scrcmd.c", tree / "src/field_message_box.c", tree / "src/script.c"
    if not (sc.exists() and fm.exists() and sr.exists()):
        return []
    a, b, c = sc.read_text(), fm.read_text(), sr.read_text()
    if "gUpcTextColor" in a:
        return []
    e1 = "    u16 UNUSED gSpecialVar_TextColor = ScriptReadByte(ctx);"
    e2 = "static void ExpandStringAndStartDrawFieldMessage(const u8 *str, bool32 allowSkippingDelayWithButtonPress)\n{"
    e3 = "    InitScriptContext(&sGlobalScriptContext, gScriptCmdTable, gScriptCmdTableEnd);\n    SetupBytecodeScript(&sGlobalScriptContext, ptr);"
    if a.count(e1) != 1 or b.count(e2) != 1 or c.count(e3) != 1 or b.count("    AddTextPrinterForMessage(") != 2:
        return ["speaker text colour: the expansion's code is not in the expected shape, left alone"]
    helper = ("EWRAM_DATA u16 gUpcTextColor = 0; // upc: speaker colour set by the textcolor command, stored plus one (0 = none)\n"
              "static void UpcAddNpcText(bool8 allowSkippingDelayWithButtonPress)\n{\n"
              "    if (gUpcTextColor == 1 || gUpcTextColor == 2)\n    {\n"
              "        gTextFlags.canABSpeedUpPrint = allowSkippingDelayWithButtonPress;\n"
              "        AddTextPrinterParameterized2(0, FONT_NORMAL, gStringVar4, GetPlayerTextSpeedDelay(), NULL,\n"
              "                                     gUpcTextColor == 1 ? TEXT_COLOR_BLUE : TEXT_COLOR_RED, TEXT_COLOR_WHITE, TEXT_COLOR_LIGHT_GRAY);\n"
              "    }\n    else\n    {\n        AddTextPrinterForMessage(allowSkippingDelayWithButtonPress);\n    }\n}\n\n")
    if not dry_run:
        sc.write_text(a.replace(e1, "    extern u16 gUpcTextColor;\n    gUpcTextColor = ScriptReadByte(ctx) + 1; // upc", 1))
        nb = b.replace(e2, helper + e2, 1)
        nb = nb.replace("    AddTextPrinterForMessage(allowSkippingDelayWithButtonPress);\n    CreateTask_DrawFieldMessage", "    UpcAddNpcText(allowSkippingDelayWithButtonPress);\n    CreateTask_DrawFieldMessage", 1)
        nb = nb.replace("    AddTextPrinterForMessage(TRUE);\n    CreateTask_DrawFieldMessage", "    UpcAddNpcText(TRUE);\n    CreateTask_DrawFieldMessage", 1)
        fm.write_text(nb)
        _tower_colour(tree / "src/trainer_tower.c")
        sr.write_text(c.replace(e3, e3 + "\n    { extern u16 gUpcTextColor; gUpcTextColor = 0; } // upc", 1))
    return ["speaker text colour: textcolor sets red or blue message text, as in FireRed"]
