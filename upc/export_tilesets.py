"""Slice 2 exporter: tilesets (graphics, palettes, metatiles, metatile attributes) from a FireRed ROM.

A map layout in the ROM points at two `struct Tileset` records (primary, secondary). Each record points at
LZ77 (or raw) 4bpp tiles, sixteen 16-colour palettes, metatile definitions (16 bytes each) and metatile attributes
(4 bytes each in FireRed). The expansion keeps the same things as files under data/tilesets/<primary|secondary>/<name>/
(tiles.png, palettes/NN.pal, metatiles.bin, metatile_attributes.bin) that its C headers include by path, so a
tileset is exported by overwriting those files. Which expansion tileset a ROM tileset corresponds to comes from the
layouts: the expansion's layout entry (already chosen by the map export) names its two tilesets.

Moving tiles come from running the hack's animation code (upc.tileset_anims). Tilesets that no exported layout reaches are not touched. A tileset that has no expansion counterpart
is reported, not invented.
"""

from __future__ import annotations

import json
import re
import struct
import zlib
from pathlib import Path

from .rom import Rom

BEHAVIORS = json.loads((Path(__file__).parent / "data" / "metatile_behaviors.json").read_text()) \
    if (Path(__file__).parent / "data" / "metatile_behaviors.json").exists() else {"map": {}}
PRIMARY_METATILES = 640  # NUM_METATILES_IN_PRIMARY in FireRed
TOTAL_METATILES = 1024
MAX_TILES = 1024


def lz77_decompress(data: bytes, off: int = 0) -> bytes:
    """GBA BIOS LZ77 (type 0x10). Raises ValueError on a malformed stream."""
    if off + 4 > len(data) or data[off] != 0x10:
        raise ValueError("not an LZ77 stream")
    size = data[off + 1] | data[off + 2] << 8 | data[off + 3] << 16
    out = bytearray()
    p = off + 4
    while len(out) < size:
        if p >= len(data):
            raise ValueError("LZ77 stream ends early")
        flags = data[p]
        p += 1
        for bit in range(8):
            if len(out) >= size:
                break
            if flags & (0x80 >> bit):
                if p + 2 > len(data):
                    raise ValueError("LZ77 stream ends early")
                b0, b1 = data[p], data[p + 1]
                p += 2
                n = (b0 >> 4) + 3
                disp = ((b0 & 15) << 8 | b1) + 1
                if disp > len(out):
                    raise ValueError("LZ77 back reference before start")
                for _ in range(n):
                    out.append(out[-disp])
            else:
                out.append(data[p])
                p += 1
    return bytes(out[:size])


def lz77_lenient(data: bytes, off: int, cap: int) -> bytes:
    """What the BIOS makes of a stream whose header is damaged: it never looks at the type, and a size that is too big only writes on past
    the tiles. At most `cap` bytes, as far as the stream makes sense (Jessie & James's harbour starts with C7 C9 FF 00)."""
    out, p = bytearray(), off + 4
    while len(out) < cap and p < len(data):
        flags, p = data[p], p + 1
        for bit in range(8):
            if flags & (0x80 >> bit):
                if p + 2 > len(data):
                    return bytes(out[:cap])
                n, disp = (data[p] >> 4) + 3, ((data[p] & 15) << 8 | data[p + 1]) + 1
                p += 2
                if disp > len(out):
                    return bytes(out[:cap])
                for _ in range(n):
                    out.append(out[-disp])
            elif p < len(data):
                out.append(data[p])
                p += 1
    return bytes(out[:cap])


def lz77_compress(data: bytes) -> bytes:
    """Literal-only LZ77 stream (valid, not small). Used by tests to make fixtures."""
    out = bytearray([0x10, len(data) & 255, len(data) >> 8 & 255, len(data) >> 16 & 255])
    for i in range(0, len(data), 8):
        chunk = data[i:i + 8]
        out.append(0)
        out += chunk
    return bytes(out)


def read_tileset(rom: Rom, off: int) -> dict | None:
    """Parse a FireRed `struct Tileset` at file offset `off`; None if it does not look like one."""
    if off is None or off + 24 > rom.size:
        return None
    comp, sec = rom.u8(off), rom.u8(off + 1)
    if comp > 1 or sec > 1:
        return None
    t = {"offset": off, "compressed": bool(comp), "secondary": bool(sec)}
    for key, o in (("tiles", 4), ("palettes", 8), ("metatiles", 12), ("attributes", 20)):
        p = rom.ptr_at(off + o)
        if p is None:
            return None
        t[key] = p
    t["callback"] = rom.u32(off + 16)
    return t


def decode_tiles(rom: Rom, t: dict) -> bytes:
    if t["compressed"]:
        try:
            return lz77_decompress(rom.data, t["tiles"])
        except ValueError:
            cap = 32 * (PRIMARY_METATILES if not t["secondary"] else MAX_TILES - PRIMARY_METATILES)
            tiles = lz77_lenient(rom.data, t["tiles"], cap)
            if len(tiles) < 32 * 64:      # nothing the game could have drawn either
                raise
            return tiles[:len(tiles) // 32 * 32]
    return rom.raw(t["tiles"], 32 * (PRIMARY_METATILES if not t["secondary"] else MAX_TILES - PRIMARY_METATILES))


def gba_pal_to_jasc(raw: bytes) -> str:
    """16 little-endian BGR555 colours to a JASC-PAL file the way gbagfx writes it (CRLF, 5 to 8 bit by *255/31)."""
    lines = ["JASC-PAL", "0100", "16"]
    for i in range(16):
        v = raw[2 * i] | raw[2 * i + 1] << 8
        lines.append(" ".join(str(c * 255 // 31) for c in (v & 31, v >> 5 & 31, v >> 10 & 31)))
    return "\r\n".join(lines) + "\r\n"


def jasc_to_gba_pal(text: str) -> bytes:
    vals = text.replace("\r", "").split("\n")[3:19]
    out = bytearray()
    for ln in vals:
        r, g, b = (int(x) // 8 for x in ln.split())
        out += struct.pack("<H", r | g << 5 | b << 10)
    return bytes(out)


def tile_columns(count: int) -> int:
    """Image width in tiles: 16 when the count allows it, else the largest divisor of the count up to 16."""
    for w in (16, 8, 4, 2):
        if count % w == 0:
            return w
    return 1


def _chunk(kind: bytes, body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def tiles_to_png(tiles: bytes, palette: bytes | None = None, cols: int | None = None) -> bytes:
    """4bpp tile data to a 4-bit indexed PNG: tiles left to right, top to bottom. The palette is cosmetic; the
    build reads the pixel values, which are the palette indexes."""
    count = len(tiles) // 32
    cols = cols or tile_columns(count)
    rows = count // cols
    w, h = cols * 8, rows * 8
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        ty, py = divmod(y, 8)
        row = bytearray(w // 2)
        for tx in range(cols):
            base = (ty * cols + tx) * 32 + py * 4
            for k in range(4):
                b = tiles[base + k]  # low nibble is the left pixel in GBA 4bpp
                row[tx * 4 + k] = (b & 15) << 4 | b >> 4
        raw += row
    pal = bytearray()
    for i in range(16):
        if palette and len(palette) >= 32:
            v = palette[2 * i] | palette[2 * i + 1] << 8
            pal += bytes((c * 255 // 31) for c in (v & 31, v >> 5 & 31, v >> 10 & 31))
        else:
            pal += bytes([i * 17] * 3)
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 4, 3, 0, 0, 0))
            + _chunk(b"PLTE", bytes(pal)) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b""))


def read_png(png: bytes) -> tuple[int, int, int, list[list[int]]]:
    """Non-interlaced indexed PNG (1, 2, 4 or 8 bits) -> (width, height, bit depth, rows of palette indexes)."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    p, idat, hdr = 8, b"", None
    while p < len(png):
        n, kind = struct.unpack(">I4s", png[p:p + 8])
        body = png[p + 8:p + 8 + n]
        if kind == b"IHDR":
            hdr = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        p += 12 + n
    w, h, depth, ctype, _, _, interlace = hdr
    if ctype != 3 or depth not in (1, 2, 4, 8) or interlace:
        raise ValueError("only non-interlaced indexed PNGs are supported")
    stride = (w * depth + 7) // 8
    raw = zlib.decompress(idat)
    rows, prev = [], bytearray(stride)
    bpp = 1
    q = 0
    for _ in range(h):
        f = raw[q]
        line = bytearray(raw[q + 1:q + 1 + stride])
        q += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if f == 1:
                line[i] = (line[i] + a) & 255
            elif f == 2:
                line[i] = (line[i] + b) & 255
            elif f == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif f == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                pr = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pr) & 255
        rows.append(bytes(line))
        prev = line
    px = []
    mask = (1 << depth) - 1
    for line in rows:
        if depth == 8:
            px.append(list(line))
        else:
            r = []
            for v in line:
                for s in range(8 - depth, -1, -depth):
                    r.append(v >> s & mask)
            px.append(r[:w])
    return w, h, depth, px


def png_colours(png: bytes) -> list[tuple[int, int, int]]:
    """Every colour of a PNG's palette."""
    p = 8
    while p < len(png):
        n, kind = struct.unpack_from(">I4s", png, p)
        if kind == b"PLTE":
            return [tuple(png[p + 8 + i:p + 11 + i]) for i in range(0, n, 3)]
        p += 12 + n
    return []


def write_png(width: int, rows: list[bytes], colours: list[tuple[int, int, int]]) -> bytes:
    """An indexed PNG with a byte for each pixel."""
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, len(rows), 8, 3, 0, 0, 0)) + _chunk(b"PLTE", b"".join(bytes(c) for c in colours))
            + _chunk(b"IDAT", zlib.compress(b"".join(b"\0" + bytes(r) for r in rows), 9)) + _chunk(b"IEND", b""))


def png_palette(png: bytes) -> bytes | None:
    """The first 16 PLTE colours of a PNG as 32 bytes of little-endian BGR555 (the way gbagfx builds a .gbapal from it)."""
    p = 8
    while p < len(png):
        n, kind = struct.unpack(">I4s", png[p:p + 8])
        if kind == b"PLTE":
            body = png[p + 8:p + 8 + n]
            out = bytearray()
            for i in range(16):
                r, g, b = (body[3 * i:3 * i + 3] + b"\0\0\0")[:3]
                out += struct.pack("<H", r // 8 | g // 8 << 5 | b // 8 << 10)
            return bytes(out)
        p += 12 + n
    return None


def png_to_tiles(png: bytes) -> bytes:
    """Inverse of tiles_to_png for non-interlaced 4-bit and 8-bit indexed PNGs (as the expansion's tiles are)."""
    w, h, depth, px = read_png(png)
    if depth not in (4, 8):
        raise ValueError("only non-interlaced indexed PNGs are supported")
    px = [[v & 15 for v in row] for row in px]
    cols, trows = w // 8, h // 8
    out = bytearray()
    for ty in range(trows):
        for tx in range(cols):
            for py in range(8):
                row = px[ty * 8 + py]
                for k in range(4):
                    out.append(row[tx * 8 + 2 * k] | row[tx * 8 + 2 * k + 1] << 4)
    return bytes(out)


def parse_tree(tree: Path) -> dict:
    """tileset C name -> {tiles, palettes[16], metatiles, attributes} file paths (relative to the tree), read from the
    expansion's own headers.h, graphics.h and metatiles.h."""
    base = tree / "src/data/tilesets"
    tiles, pals, metas, attrs = {}, {}, {}, {}
    gt = (base / "graphics.h").read_text() if (base / "graphics.h").exists() else ""
    if (tree / "src/graphics.c").exists():           # Emerald's first tileset is kept there
        gt += "\n" + (tree / "src/graphics.c").read_text()
    for m in re.finditer(r"gTilesetTiles_(\w+)\[\]\s*=\s*INCGFX_U32\(\"([^\"]+)\"", gt):
        tiles[m[1]] = m[2]
    for m in re.finditer(r"gTilesetPalettes_(\w+)\[\]\[16\]\s*=\s*\{(.*?)\};", gt, re.S):
        pals[m[1]] = re.findall(r"\"([^\"]+\.pal)\"", m[2])
    mt = (base / "metatiles.h").read_text() if (base / "metatiles.h").exists() else ""
    for m in re.finditer(r"gMetatiles_(\w+)\[\]\s*=\s*INCBIN_U16\(\"([^\"]+)\"", mt):
        metas[m[1]] = m[2]
    for m in re.finditer(r"gMetatileAttributes_(\w+)\[\]\s*=\s*INCBIN_U16\(\"([^\"]+)\"", mt):
        attrs[m[1]] = m[2]
    out = {}
    hd = (base / "headers.h").read_text() if (base / "headers.h").exists() else ""
    for m in re.finditer(r"const struct Tileset (gTileset_\w+)\s*=\s*\{(.*?)\};", hd, re.S):
        body = m[2]
        def key(field, prefix):
            r = re.search(r"\." + field + r"\s*=\s*" + prefix + r"(\w+)\s*,", body)
            return r[1] if r else None
        kt, kp, km, ka = key("tiles", "gTilesetTiles_"), key("palettes", "gTilesetPalettes_"), \
            key("metatiles", "gMetatiles_"), key("metatileAttributes", "gMetatileAttributes_")
        if kt in tiles and kp in pals and km in metas and ka in attrs:
            out[m[1]] = {"tiles": tiles[kt], "palettes": pals[kp], "metatiles": metas[km], "attributes": attrs[ka],
                         "symbols": {"palettes": "gTilesetPalettes_" + kp, "metatiles": "gMetatiles_" + km,
                                     "attributes": "gMetatileAttributes_" + ka},
                         "secondary": "TRUE" in re.search(r"\.isSecondary\s*=\s*(\w+)", body)[1] if re.search(r"\.isSecondary\s*=\s*(\w+)", body) else None}
    return out


def _to_the_attributes(t: dict, cap: int) -> int:
    """How many metatiles lie between a tileset's two tables when one follows the other: what the tools that made it wrote out."""
    a, m = t["attributes"], t["metatiles"]
    gap, size = (a - m, 16) if a > m else (m - a, 4)
    return gap // size if 0 < gap <= cap * size and gap % size == 0 else 0


def metatile_counts(layouts: list[dict], rom: Rom) -> dict:
    """Highest metatile id used per ROM tileset offset, from the block data of every layout that uses it."""
    best: dict[int, int] = {}
    for lay in layouts:
        bd, w, h = lay.get("blockdata_offset"), lay["width"], lay["height"]
        if bd is None or not (0 < w <= 1024 and 0 < h <= 1024):
            continue
        ids = [rom.u16(bd + 2 * i) & 0x3FF for i in range(w * h)]
        if lay.get("border_offset") is not None:      # what is drawn outside the map
            ids += [rom.u16(lay["border_offset"] + 2 * i) & 0x3FF for i in range(lay.get("border_width", 2) * lay.get("border_height", 2))]
        hi_p = max([i for i in ids if i < PRIMARY_METATILES], default=-1) + 1
        hi_s = max([i - PRIMARY_METATILES for i in ids if i >= PRIMARY_METATILES], default=-1) + 1
        for key, hi in (("primary_tileset_offset", hi_p), ("secondary_tileset_offset", hi_s)):
            o = lay.get(key)
            if o is not None:
                best[o] = max(best.get(o, 0), hi)
    return best


def remap_attributes(raw: bytes, table: dict | None = None) -> bytes:
    """FireRed metatile attributes (u32 each): the 9-bit behavior id is renumbered to the expansion's FRLG id, the
    terrain, encounter and layer bits are the same in both and stay."""
    table = BEHAVIORS["map"] if table is None else table
    out = bytearray(raw)
    for i in range(0, len(raw) - 3, 4):
        v = struct.unpack_from("<I", raw, i)[0]
        b = v & 0x1FF
        struct.pack_into("<I", out, i, (v & ~0x1FF) | table.get(str(b), b))
    return bytes(out)


def pad_to_referenced(tiles: bytes, metatiles: bytes, secondary: bool) -> bytes:
    """Blank tiles up to the highest tile slot this tileset's metatiles draw. A hack's metatile can point past the end of
    its tileset's tiles; on FireRed that video memory is empty, so the tile draws nothing. The expansion keeps other
    graphics there (Ash Gray's bedroom TV grew a striped stand), so the slots are filled with transparent tiles."""
    first, limit = (640, 1024) if secondary else (0, 640)
    top = 0
    for k in range(0, len(metatiles) - 1, 2):
        i = (metatiles[k] | metatiles[k + 1] << 8) & 0x3FF
        if first <= i < limit:
            top = max(top, i - first + 1)
    have = len(tiles) // 32
    return tiles + bytes(32 * (top - have)) if top > have else tiles


def export_tilesets(rom: Rom, pairs: list[tuple[dict, dict]], tree: Path, layouts: list[dict], remap_behaviors: bool = True) -> dict:
    """pairs: (ROM layout dict, expansion layout entry) for every exported map. Writes the tileset files into `tree`."""
    tree = Path(tree)
    known = parse_tree(tree)
    used = metatile_counts(layouts, rom)
    plan: dict[str, int] = {}  # expansion tileset name -> ROM offset
    conflicts, unnamed = [], set()
    for lay, ent in pairs:
        for rkey, ekey in (("primary_tileset_offset", "primary_tileset"), ("secondary_tileset_offset", "secondary_tileset")):
            off, name = lay.get(rkey), ent.get(ekey)
            if off is None or not name:
                continue
            if name not in known:
                unnamed.add(name)
                continue
            if plan.setdefault(name, off) != off:
                conflicts.append({"tileset": name, "offsets": [hex(plan[name]), hex(off)]})
    if _own_files(rom, tree, plan, known):
        known = parse_tree(tree)
    written, errors, hints = [], [], 0
    table, behave = None, {}
    if remap_behaviors:
        from . import export_behaviors
        table, behave = export_behaviors.apply(rom, tree, pairs, BEHAVIORS["map"])
    for name, off in sorted(plan.items()):
        t = read_tileset(rom, off)
        files = known[name]
        if t is None:
            errors.append({"tileset": name, "error": "no struct Tileset at ROM offset " + hex(off)})
            continue
        try:
            tiles = decode_tiles(rom, t)
        except ValueError as e:
            errors.append({"tileset": name, "error": str(e)})
            continue
        pal_raw = rom.raw(t["palettes"], 16 * 32)
        stock = tree / files["metatiles"]
        if stock.exists():
            # the expansion's own count keeps unused trailing metatiles; a hack that grew the tileset needs the higher
            # count its layouts use, or its extra metatiles are cut off and the map draws the wrong tiles
            n = max(stock.stat().st_size // 16, used.get(off, 0))
            hints += 1
        else:
            n = used.get(off, 0)
        cap = PRIMARY_METATILES if not t["secondary"] else TOTAL_METATILES - PRIMARY_METATILES
        n = min(max(n, _to_the_attributes(t, cap)), cap)      # a script can put down one that no map starts with
        for rel in files["palettes"]:
            (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        (tree / files["tiles"]).parent.mkdir(parents=True, exist_ok=True)
        tiles = pad_to_referenced(tiles, rom.raw(t["metatiles"], 16 * n) if n else b"", t["secondary"])
        (tree / files["tiles"]).write_bytes(tiles_to_png(tiles, pal_raw[:32]))
        for i, rel in enumerate(files["palettes"][:16]):
            with open(tree / rel, "w", newline="") as f:
                f.write(gba_pal_to_jasc(pal_raw[32 * i:32 * i + 32]))
        (tree / files["metatiles"]).parent.mkdir(parents=True, exist_ok=True)
        (tree / files["metatiles"]).write_bytes(rom.raw(t["metatiles"], 16 * n))
        attrs = rom.raw(t["attributes"], 4 * n)
        (tree / files["attributes"]).write_bytes(remap_attributes(attrs, table) if remap_behaviors else attrs)
        written.append({"tileset": name, "tiles": len(tiles) // 32, "metatiles": n, "rom_offset": hex(off)})
    from . import tileset_anims
    ok = {w["tileset"] for w in written}
    moving = tileset_anims.export(rom, tree, {n: o for n, o in plan.items() if n in ok}, {n: bool(read_tileset(rom, plan[n])["secondary"]) for n in ok})
    return {"tilesets_written": len(written), "tilesets": written, "conflicts": conflicts,
            "layout_tilesets_unknown_to_tree": sorted(unnamed), "errors": errors,
            "metatile_count_from_tree": hints, "tile_behaviours": behave,
            "animations": moving}


def _own_files(rom: Rom, tree: Path, plan: dict[str, int], known: dict) -> list[str]:
    """FireRed draws two pairs of tilesets from the same tiles and colours (Silph Co. and the condominiums), and the expansion keeps one file
    for both. A hack that redrew one of them needs two: the later one gets files of its own."""
    first: dict[str, tuple] = {}
    split = []
    base = tree / "src/data/tilesets"
    for name, off in sorted(plan.items()):
        t = read_tileset(rom, off)
        if t is None:
            continue
        for key, path in (("tiles", known[name]["tiles"]), ("palettes", known[name]["palettes"][0]), ("metatiles", known[name]["metatiles"]),
                          ("attributes", known[name]["attributes"])):
            who, where = first.setdefault(path, (name, t[key]))
            if who == name or where == t[key]:
                continue
            short = name.replace("gTileset_", "") + "_Own"
            rel = ("secondary/" if t["secondary"] else "primary/") + short.lower()
            field, sym, file, add = {
                "tiles": ("tiles", "gTilesetTiles_", "graphics.h", f'\nconst u32 gTilesetTiles_{short}[] = INCGFX_U32("data/tilesets/{rel}/tiles.png", "{".4bpp.fastSmol" if t["secondary"] else ".4bpp.smol"}");\n'),
                "palettes": ("palettes", "gTilesetPalettes_", "graphics.h", _pal_block(rel, short)),
                "metatiles": ("metatiles", "gMetatiles_", "metatiles.h", f'\nconst u16 gMetatiles_{short}[] = INCBIN_U16("data/tilesets/{rel}/metatiles.bin");\n'),
                "attributes": ("metatileAttributes", "gMetatileAttributes_", "metatiles.h", f'\nconst u16 gMetatileAttributes_{short}[] = INCBIN_U16("data/tilesets/{rel}/metatile_attributes.bin");\n')}[key]
            with open(base / file, "a") as f:
                f.write(add)
            h = (base / "headers.h").read_text()
            m = re.search(r"const struct Tileset " + name + r"\s*=\s*\{.*?\};", h, re.S)
            (base / "headers.h").write_text(h.replace(m[0], re.sub(r"(\." + field + r"\s*=\s*)\w+", rf"\g<1>{sym}{short}", m[0]), 1))
            split.append(f"{name}: {key}")
    return split


def _pal_block(rel_dir: str, name: str) -> str:
    rows = ",\n".join(f'    INCGFX_U16("data/tilesets/{rel_dir}/palettes/{i:02d}.pal", ".gbapal")' for i in range(16))
    return f"\nconst u16 gTilesetPalettes_{name}[][16] =\n{{\n{rows},\n}};\n"


def add_new_tileset(tree: Path, name: str, secondary: bool) -> None:
    """Declare a tileset the hack made (no counterpart in the expansion) in the expansion's own tileset tables, so
    export_tilesets treats it like any other name. `name` is the C suffix, e.g. Upc_2d4c14. Idempotent."""
    tree = Path(tree)
    base = tree / "src/data/tilesets"
    base.mkdir(parents=True, exist_ok=True)
    rel = ("secondary/" if secondary else "primary/") + name.lower()
    hd = base / "headers.h"
    old = hd.read_text() if hd.exists() else ""
    if f"gTileset_{name} =" in old:
        return
    kind = ".4bpp.fastSmol" if secondary else ".4bpp.smol"
    with open(base / "graphics.h", "a") as f:
        f.write(_pal_block(rel, name))
        f.write(f'\nconst u32 gTilesetTiles_{name}[] = INCGFX_U32("data/tilesets/{rel}/tiles.png", "{kind}");\n')
    with open(base / "metatiles.h", "a") as f:
        f.write(f'\nconst u16 gMetatiles_{name}[] = INCBIN_U16("data/tilesets/{rel}/metatiles.bin");\n'
                f'const u16 gMetatileAttributes_{name}[] = INCBIN_U16("data/tilesets/{rel}/metatile_attributes.bin");\n')
    with open(hd, "a") as f:
        f.write(f"\nconst struct Tileset gTileset_{name} =\n{{\n    .isCompressed = TRUE,\n"
                f"    .isSecondary = {'TRUE' if secondary else 'FALSE'},\n    .tiles = gTilesetTiles_{name},\n"
                f"    .palettes = gTilesetPalettes_{name},\n    .metatiles = gMetatiles_{name},\n"
                f"    .metatileAttributes = gMetatileAttributes_{name},\n    .callback = NULL,\n}};\n")
    th = tree / "include/tilesets.h"
    if th.exists():
        t = th.read_text()
        line = f"extern const struct Tileset gTileset_{name};\n"
        if line not in t:
            th.write_text(t.replace("\n#endif", line + "\n#endif", 1) if "\n#endif" in t else t + line)
