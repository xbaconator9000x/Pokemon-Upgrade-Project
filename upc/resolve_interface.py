"""The generic interface graphics resolver: Pokedex, type icons, menus and the rest of the art no exporter carries.

Nothing here is a hand written table. The list of assets comes from the decomp's own `INCBIN` / `INCGFX` lines under
`graphics/`; where each sits in the vanilla ROM comes from the linker map (global symbols) or from the built file's bytes
(static ones, found once and only once). Where the hack keeps it comes from the pointer words that named it, as for the title
screen. Only assets whose data the hack changed are looked at, so a vanilla ROM changes nothing.

Which file of the expansion tree takes the new data is decided by content: a source file under `graphics/` that holds the
vanilla asset (or already holds the hack's), ranked by symbol name, path and file name. When the expansion has redrawn the art,
so that no file holds either, the file the same symbol or the same path names is used, and the report says so (`by`).
Anything that cannot be decided is reported and left alone.
"""

from __future__ import annotations

import re
import struct
import zlib
from pathlib import Path

from . import codediff
from .export_tilesets import _chunk, lz77_decompress, png_palette, read_png

# art that another exporter or resolver carries
OTHER_OWNERS = ("graphics/pokemon/", "graphics/pokemon_storage/wallpapers/", "graphics/trainers/", "graphics/items/icons/", "graphics/items/icon_palettes/",
                "graphics/object_events/", "graphics/title_screen/", "graphics/title_screen_frlg/",
                # the healthbox pieces are an atlas the hack's own battle code assembles; the expansion assembles its own layout, so
                # the hack's art lands in the wrong tiles (broken frame, as seen on Unbound). Left as the expansion draws them.
                "graphics/battle_interface/healthbox")
INC = re.compile(r'INC(?:BIN|GFX)_[US](?:8|16|32)\(\s*"(graphics/[^"]+)"(?:\s*,\s*"(\.[\w.]+)")?')
DECL = re.compile(r"\b([A-Za-z_]\w*)\s*(?:\[[^\]\n]*\]\s*)+=\s*[{\s]*$")
KINDS = {".4bpp": ("tiles", 4), ".8bpp": ("tiles", 8), ".gbapal": ("pal", 0), ".bin": ("map", 0)}
# metatile layouts (width, height in tiles) gbagfx is asked for with -mwidth / -mheight
LAYOUTS = ((1, 1), (2, 2), (4, 4), (8, 8), (2, 4), (4, 2), (4, 8), (8, 4))


# ---- the decomp's assets -----------------------------------------------------------------------------------------------

def declarations(root: Path):
    """(symbol or None, source path, built suffix) for every graphics include in `root`'s C sources and headers. The symbol is
    only given to the first include of a declaration; concatenated includes (`INCBIN_U32("a", "b")`) are not understood."""
    for sub in ("src", "include"):
        for f in sorted((root / sub).rglob("*")):
            if f.suffix not in (".c", ".h") or not f.is_file():
                continue
            text = f.read_text(errors="replace")
            for m in INC.finditer(text):
                path, suffix = m[1], m[2]
                if suffix and suffix.startswith(".") and "/" not in suffix:  # INCGFX("x.png", ".4bpp.lz")
                    built = re.sub(r"\.\w+$", "", path) + suffix
                    source = path
                else:
                    built, source = path, None
                d = DECL.search(text[max(0, m.start() - 200):m.start()])
                yield (d[1] if d else None), source, built


def kind_of(built: str):
    """('tiles' | 'pal' | 'map', bits per pixel, compressed) for a built asset name, or None."""
    lz = built.endswith(".lz")
    stem = built[:-3] if lz else built
    for ext, (kind, bpp) in KINDS.items():
        if stem.endswith(ext):
            return kind, bpp, lz
    return None


def _from_source(f: Path, kind: str, bpp: int) -> bytes | None:
    """The raw data a source file builds to."""
    try:
        if kind == "map":
            return f.read_bytes() if f.suffix == ".bin" else None
        if kind == "pal":
            cols = file_colours(f)
            return struct.pack(f"<{len(cols)}H", *cols) if cols else None
        if f.suffix != ".png":
            return None
        return b"".join(png_tiles(f.read_bytes(), bpp))
    except (ValueError, struct.error, zlib.error, OSError):
        return None


def decomp_assets(decomp: Path, base: bytes, map_text: str, owners: tuple = OTHER_OWNERS) -> tuple[list[dict], list[str]]:
    """Every interface asset of the decomp, located in the vanilla ROM: [{symbol, path, kind, bpp, lz, off, data}] with `data`
    the vanilla asset, decompressed. Also the names that could not be located, with the reason."""
    syms = {n: a for a, n in codediff.parse_symbols(map_text)}
    out, lost, seen = [], [], set()
    for symbol, source, built in declarations(decomp):
        k = kind_of(built)
        if built.startswith(owners) or not k or built in seen:
            continue
        seen.add(built)
        kind, bpp, lz = k
        bf = decomp / built
        file = bf.read_bytes() if bf.is_file() else None
        off = syms.get(symbol) if symbol else None
        if off is None:
            if file is None or len(file) < 32:
                lost.append(f"{built}: no symbol in the map and no built file to search for")
                continue
            off = base.find(file)
            if off < 0 or base.find(file, off + 1) >= 0:
                lost.append(f"{built}: {'not found' if off < 0 else 'found more than once'} in the vanilla ROM")
                continue
        try:
            if file is not None:
                data = lz77_decompress(file) if lz else file
                there = lz77_decompress(base, off) if lz else base[off:off + len(file)]
            else:
                stem = re.sub(r"\.lz$", "", built)
                src = decomp / source if source else next(
                    (p for p in (decomp / re.sub(r"\.\w+$", e, stem) for e in (".png", ".pal", ".bin")) if p.is_file()), None)
                data = _from_source(src, kind, bpp) if src and src.is_file() else None
                if data is None:
                    lost.append(f"{built}: neither a built file nor a readable source")
                    continue
                there = lz77_decompress(base, off) if lz else base[off:off + len(data)]
                if lz and len(there) < len(data) and not any(data[len(there):]):
                    data = data[:len(there)]  # the build drops trailing blank tiles (-num_tiles)
        except ValueError as e:
            lost.append(f"{built}: {e}")
            continue
        if there != data:
            lost.append(f"{built}: the vanilla ROM holds something else at 0x{off:06X}")
            continue
        out.append({"symbol": symbol, "path": built, "source": source, "kind": kind, "bpp": bpp, "lz": lz, "off": off, "data": data})
    return out, lost


def hack_location(base: bytes, hack: bytes, off: int) -> list[int]:
    """Where the hack keeps what the base keeps at `off`: every other place a repointed word now names, or [off] when no
    word that named it was changed (edited in place, if edited at all)."""
    want = (codediff.ROM_BASE + off).to_bytes(4, "little")
    found, p = set(), base.find(want)
    while p >= 0:
        if p % 4 == 0 and hack[p:p + 4] != want:
            v = int.from_bytes(hack[p:p + 4], "little")
            if codediff.ROM_BASE <= v < codediff.ROM_BASE + len(hack):
                found.add(v - codediff.ROM_BASE)
        p = base.find(want, p + 1)
    return sorted(found) or [off]


def changed_assets(base: bytes, hack: bytes, assets: list[dict], where=None) -> tuple[list[dict], list[str]]:
    """The assets whose data differs in the hack, each with `new` (the hack's data) and `at`; and what could not be read."""
    out, bad = [], []
    for a in assets:
        results = {}
        for at in ([where(a["off"])] if where else hack_location(base, hack, a["off"])):
            try:
                new = lz77_decompress(hack, at) if a["lz"] else hack[at:at + len(a["data"])]
                unit = {"tiles": 32 if a["bpp"] == 4 else 64, "pal": 2, "map": 1}[a["kind"]]
                if not new or len(new) % unit or (not a["lz"] and len(new) != len(a["data"])):
                    raise ValueError("data of an impossible size")
                results.setdefault(new, at)
            except ValueError as e:
                bad.append(f"{a['path']}: at 0x{at:06X} in the hack: {e}")
        results.pop(a["data"], None)
        if len(results) > 1:
            bad.append(f"{a['path']}: the hack points its references at {len(results)} different pictures")
        elif results:
            new, at = next(iter(results.items()))
            out.append({**a, "new": new, "at": at})
    return out, bad


# ---- files of the expansion tree ---------------------------------------------------------------------------------------

def _order(cols: int, rows: int, mw: int, mh: int) -> list[int]:
    """For each tile in built order, its index in the image (row major)."""
    out = []
    for my in range(rows // mh):
        for mx in range(cols // mw):
            for y in range(mh):
                for x in range(mw):
                    out.append((my * mh + y) * cols + mx * mw + x)
    return out


def _image_tiles(png: bytes, bpp: int) -> tuple[int, int, int, list[bytes]]:
    w, h, depth, px = read_png(png)
    if w % 8 or h % 8 or (bpp == 8 and depth != 8):
        raise ValueError("not a tile picture of this depth")
    tiles = []
    for ty in range(h // 8):
        for tx in range(w // 8):
            t = bytearray()
            for row in px[ty * 8:ty * 8 + 8]:
                seg = row[tx * 8:tx * 8 + 8]
                if bpp == 8:
                    t += bytes(seg)
                else:
                    t += bytes((seg[i] & 15) | (seg[i + 1] & 15) << 4 for i in range(0, 8, 2))
            tiles.append(bytes(t))
    return w // 8, h // 8, depth, tiles


def png_tiles(png: bytes, bpp: int, layout: tuple[int, int] = (1, 1)) -> list[bytes]:
    cols, rows, _, tiles = _image_tiles(png, bpp)
    mw, mh = layout
    if cols % mw or rows % mh:
        raise ValueError("picture does not divide into this metatile size")
    return [tiles[i] for i in _order(cols, rows, mw, mh)]


def tiles_into_png(data: bytes, bpp: int, old: bytes, layout: tuple[int, int]) -> bytes:
    """`old` with its pixels replaced by built tile data: same width, depth and palette; the height follows the data."""
    cols, _, depth, _ = _image_tiles(old, bpp)
    mw, mh = layout
    per = 32 if bpp == 4 else 64
    n = len(data) // per
    rows = max(1, -(-n // (cols * mh))) * mh if cols % mw == 0 else 0
    if not rows:
        raise ValueError("picture does not divide into this metatile size")
    image = [b"\0" * per] * (cols * rows)
    for k, i in enumerate(_order(cols, rows, mw, mh)[:n]):
        image[i] = data[k * per:(k + 1) * per]
    raw = bytearray()
    for y in range(rows * 8):
        px = []
        for tx in range(cols):
            t = image[(y // 8) * cols + tx]
            if bpp == 8:
                px += t[(y % 8) * 8:(y % 8) * 8 + 8]
            else:
                for b in t[(y % 8) * 4:(y % 8) * 4 + 4]:
                    px += (b & 15, b >> 4)
        raw.append(0)
        raw += bytes(px) if depth == 8 else bytes(px[i] << 4 | px[i + 1] for i in range(0, len(px), 2))
    plte = _png_chunk(old, b"PLTE")
    return (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", cols * 8, rows * 8, depth, 3, 0, 0, 0))
            + _chunk(b"PLTE", plte) + _chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + _chunk(b"IEND", b""))


def _png_chunk(png: bytes, kind: bytes) -> bytes | None:
    p = 8
    while p + 8 <= len(png):
        n, k = struct.unpack(">I4s", png[p:p + 8])
        if k == kind:
            return png[p + 8:p + 8 + n]
        p += 12 + n
    return None


def _555(r: int, g: int, b: int) -> int:
    return r >> 3 | g >> 3 << 5 | b >> 3 << 10


def file_colours(f: Path) -> list[int]:
    """The RGB555 colours of a JASC .pal file or of a PNG's palette."""
    if f.suffix == ".pal":
        lines = f.read_text(errors="replace").splitlines()
        if lines[:1] != ["JASC-PAL"]:
            return []
        return [_555(*map(int, ln.split()[:3])) for ln in lines[3:] if ln.strip()]
    plte = _png_chunk(f.read_bytes(), b"PLTE") or b""
    return [_555(*plte[i:i + 3]) for i in range(0, len(plte) - 2, 3)]


def _colours(data: bytes) -> list[int]:
    return [v & 0x7FFF for v in struct.unpack(f"<{len(data) // 2}H", data)]


def with_palette(f: Path, data: bytes) -> bytes:
    """File `f` with its first colours replaced by the palette `data`; colours past those are kept."""
    new = _colours(data)
    rgb = [((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31) for v in new]
    if f.suffix == ".pal":
        old = [ln for ln in f.read_text().splitlines()[3:] if ln.strip()]
        lines = [" ".join(map(str, c)) for c in rgb] + old[len(rgb):]
        return ("\r\n".join(["JASC-PAL", "0100", str(len(lines))] + lines) + "\r\n").encode()
    png = f.read_bytes()
    plte = _png_chunk(png, b"PLTE")
    depth = png[24]
    body = (b"".join(bytes(c) for c in rgb) + plte[3 * len(rgb):])[:3 * (1 << depth)]
    out, p = bytearray(png[:8]), 8
    while p + 8 <= len(png):
        n, k = struct.unpack(">I4s", png[p:p + 8])
        out += _chunk(b"PLTE", body) if k == b"PLTE" else png[p:p + 12 + n]
        p += 12 + n
    return bytes(out)


class Tree:
    """The graphics source files of an expansion checkout, read as they are asked for."""

    def __init__(self, root: Path, owners: tuple = OTHER_OWNERS, near: list[dict] | None = None):
        """`near`: only the folders where these assets can be (by symbol or path), not every picture of the game."""
        self.root = root
        files = [f for f in sorted((root / "graphics").rglob("*")) if f.suffix in (".png", ".pal", ".bin") and f.is_file()]
        self.files = {f.relative_to(root).as_posix(): f for f in files
                      if not f.relative_to(root).as_posix().startswith(owners)}
        self.symbols: dict[str, str] = {}
        for symbol, source, built in declarations(root):
            if symbol:
                self.symbols[symbol] = source or built
        if near is not None:
            folders = {str(Path(p).parent) for a in near for p in (a["path"], self.symbols.get(a["symbol"] or "", "")) if p}
            self.files = {r: f for r, f in self.files.items() if str(Path(r).parent) in folders}
        self._tiles: dict[int, dict] = {}
        self._pals = None

    def source(self, path: str | None, kind: str) -> str | None:
        """The source file in the tree behind an include path (source or built name)."""
        if not path:
            return None
        stem = re.sub(r"(\.(4bpp|8bpp|gbapal|bin))?(\.(lz|smol\w*|rl))?$", "", path)
        stem = re.sub(r"\.(png|pal)$", "", stem)
        for ext in {"tiles": (".png",), "pal": (".pal", ".png"), "map": (".bin",)}[kind]:
            if stem + ext in self.files:
                return stem + ext
        return None

    def tiles(self, data: bytes, bpp: int) -> dict[str, tuple[int, int]]:
        """Pictures that hold exactly this tile data (trailing blank tiles aside): {file: metatile layout}."""
        if bpp not in self._tiles:
            index: dict[bytes, dict] = {}
            for rel, f in self.files.items():
                if f.suffix != ".png":
                    continue
                try:
                    cols, rows, _, tiles = _image_tiles(f.read_bytes(), bpp)
                except (ValueError, struct.error, zlib.error, TypeError, IndexError):
                    continue
                for mw, mh in LAYOUTS:
                    if cols % mw == 0 and rows % mh == 0:
                        key = b"".join(tiles[i] for i in _order(cols, rows, mw, mh)).rstrip(b"\0")
                        index.setdefault(key, {}).setdefault(rel, (mw, mh))
            self._tiles[bpp] = index
        return self._tiles[bpp].get(data.rstrip(b"\0"), {})

    def palettes(self, data: bytes) -> list[str]:
        if self._pals is None:
            self._pals = {}
            for rel, f in self.files.items():
                # a picture's palette only counts when there is no .pal file of the same name to build from
                if f.suffix == ".pal" or (f.suffix == ".png" and rel[:-4] + ".pal" not in self.files):
                    try:
                        c = file_colours(f)
                    except (ValueError, OSError):
                        continue
                    if c:
                        self._pals[rel] = c
        want = _colours(data)
        return [rel for rel, c in self._pals.items() if c[:len(want)] == want]

    def maps(self, data: bytes) -> list[str]:
        return [rel for rel, f in self.files.items() if f.suffix == ".bin" and f.stat().st_size == len(data) and f.read_bytes() == data]

    def holding(self, a: dict, data: bytes) -> dict[str, tuple[int, int]]:
        if a["kind"] == "tiles":
            return self.tiles(data, a["bpp"])
        return {r: (1, 1) for r in (self.palettes(data) if a["kind"] == "pal" else self.maps(data))}


def _rank(rel: str, a: dict, named: str | None) -> tuple:
    mine, theirs = Path(re.sub(r"\.lz$", "", a["path"])), Path(rel)
    return (rel == named, theirs.with_suffix("") == mine.with_suffix(""),
            theirs.stem == mine.stem and theirs.parent.name.removesuffix("_frlg") == mine.parent.name,
            theirs.stem == mine.stem, "frlg" in rel or "firered" in rel or "leafgreen" in rel)


ANOTHER = " belongs to another screen in the expansion"


def _same_screen(have: bytes, was: bytes) -> bool:
    """Is the expansion's tilemap of that name FireRed's, give or take some cells? Emerald's summary screen has a page_info.bin too, of
    another size and for another set of tiles; the hack's map written over it shows noise."""
    if len(have) != len(was):
        return False
    cells = len(was) // 2
    return sum(have[i:i + 2] == was[i:i + 2] for i in range(0, 2 * cells, 2)) * 2 >= cells


def choose(tree: Tree, a: dict) -> tuple[str | None, tuple[int, int], str]:
    """(file, metatile layout, how it was found) for a changed asset; (None, _, reason) when it cannot be decided."""
    named = tree.source(tree.symbols.get(a["symbol"] or ""), a["kind"])
    blank = len(set(a["data"])) < 3 or len(a["data"]) < 32
    found = {} if blank else {**tree.holding(a, a["new"]), **tree.holding(a, a["data"])}
    if found:
        ranked = sorted(found, key=lambda r: _rank(r, a, named), reverse=True)
        if len(ranked) > 1 and _rank(ranked[0], a, named) == _rank(ranked[1], a, named):
            return None, (1, 1), f"several files hold it ({', '.join(ranked[:3])})"
        return ranked[0], found[ranked[0]], "content"
    # the expansion has redrawn it (or it is too plain to search for): go by name
    path = tree.source(a["source"] or a["path"], a["kind"])
    # the expansion keeps FireRed's own version of a shared screen in an `frlg` folder
    frlg = next((r for r in (str(p) for q in (named, path) if q for p in
                             (Path(q).parent / "frlg" / Path(q).name, Path(q).parent.with_name(Path(q).parent.name + "_frlg") / Path(q).name))
                 if r in tree.files), None)
    for rel, how in ((frlg, "frlg folder"), (named, "symbol"), (path, "path")):
        if rel and a["kind"] == "map" and not _same_screen(tree.files[rel].read_bytes(), a["data"]):
            return None, (1, 1), f"{rel}{ANOTHER}"
        if rel:
            return rel, (1, 1), how
    return None, (1, 1), "no counterpart in the expansion"


def _already(tree: Tree, a: dict, rel: str, layout: tuple[int, int]) -> bool:
    f = tree.files[rel]
    if a["kind"] == "map":
        return f.read_bytes() == a["new"]
    if a["kind"] == "pal":
        want = _colours(a["new"])
        return file_colours(f)[:len(want)] == want
    try:
        have = b"".join(png_tiles(f.read_bytes(), a["bpp"], layout))
    except ValueError:
        return False
    return have.rstrip(b"\0") == a["new"].rstrip(b"\0") and len(have) >= len(a["new"])


def resolve_interface(hack: bytes, base: bytes, map_text: str, tree_root: Path, decomp: Path, dry_run: bool = False, owners: tuple = OTHER_OWNERS, where=None) -> dict:
    """Write every interface asset the hack changed into the tree. Returns {assets, changed, written, unchanged, skipped,
    not_located}."""
    assets, lost = decomp_assets(decomp, base, map_text, owners)
    changed, skipped = changed_assets(base, hack, assets, where)
    rep = {"assets": len(assets), "changed": len(changed), "written": [], "unchanged": [], "skipped": skipped, "not_located": lost}
    if not changed:
        return rep
    tree = Tree(tree_root, owners, changed if where else None)
    plans: dict[tuple[str, str], list] = {}
    chosen = [(a, *choose(tree, a)) for a in changed]
    # a screen is a tilemap, its tiles and its colours: when the expansion's of that name is another drawing, none of them fits
    other = {str(Path(a["path"]).parent) for a, rel, _, how in chosen if rel is None and how.endswith(ANOTHER)}
    for a, rel, layout, how in chosen:
        if rel is not None and how != "content" and str(Path(a["path"]).parent) in other:
            rel, how = None, f"goes with a tilemap that{ANOTHER}"
        if rel is None and a["kind"] == "pal" and how.startswith("several files"):      # one palette of FireRed's that the expansion keeps in more than one file
            for r in tree.holding(a, a["data"]):
                if Path(r).parent == Path(a["source"] or a["path"]).parent:
                    plans.setdefault((r, "pal"), []).append((a, (1, 1), "one of several"))
                    how = ""
            if not how:
                continue
        if rel is None:
            rep["skipped"].append(f"{a['path']}: {how}")
        else:
            plans.setdefault((rel, a["kind"]), []).append((a, layout, how))
    for (rel, kind), wanted in sorted(plans.items()):
        a, layout, how = wanted[0]
        if len({w[0]["new"] for w in wanted}) > 1:
            rep["skipped"].append(f"{rel}: the hack gives it different data through {', '.join(w[0]['path'] for w in wanted)}")
            continue
        f = tree.files[rel]
        try:
            if _already(tree, a, rel, layout):
                rep["unchanged"].append(rel)
                continue
            if kind == "map":
                new = a["new"]
            elif kind == "pal":
                new = with_palette(f, a["new"])
            else:
                new = tiles_into_png(a["new"], a["bpp"], f.read_bytes(), layout)
        except (ValueError, struct.error, TypeError, IndexError) as e:
            rep["skipped"].append(f"{rel}: {e}")
            continue
        entry = {"file": rel, "symbol": a["symbol"] or Path(a["path"]).name, "from_offset": f"0x{a['at']:06X}", "by": how}
        if len(a["new"]) != len(a["data"]):
            entry["size"] = [len(a["data"]), len(a["new"])]
        rep["written"].append(entry)
        if not dry_run:
            f.write_bytes(new)
    return rep


# ---- PC box wallpapers --------------------------------------------------------------------------------------------------

WALLPAPERS = ("Forest", "City", "Desert", "Savanna", "Crag", "Volcano", "Snow", "Cave", "Beach", "Seafloor", "River", "Sky", "PolkaDot",
              "Pokecenter", "Machine", "Plain")  # the expansion's names for the sixteen places FireRed's table also has
WALLPAPER_NAMES = {"POLKADOT": "STARS", "MACHINE": "TILES"}  # what FireRed's menu calls the ones that are other pictures


def _wallpaper_table(hack: bytes, base: bytes, decomp: Path) -> int | None:
    """Where the hack keeps {tiles, tilemap, palettes}[16]: found in FireRed by its first picture, then by the code that reads it."""
    f = decomp / "graphics/pokemon_storage/wallpapers/forest/tiles.4bpp.lz"
    at = base.find(f.read_bytes()) if f.is_file() else -1
    entry = base.find(struct.pack("<I", 0x08000000 + at)) if at >= 0 else -1
    if entry < 0:
        return None
    here = base.find(struct.pack("<I", 0x08000000 + entry))
    word = struct.unpack_from("<I", hack, here)[0] - 0x08000000 if here >= 0 else entry
    return word if 0 < word < len(hack) - 192 and word % 4 == 0 else entry


def resolve_wallpapers(hack: bytes, base: bytes, tree: Path, decomp: Path, dry_run: bool = False) -> dict:
    """The PC boxes' backgrounds as the hack has them. Emerald has sixteen of its own under the same names, so the pictures, tilemaps
    and colours go over together."""
    header, storage = Path(tree) / "src/data/wallpapers.h", Path(tree) / "src/pokemon_storage_system.c"
    table = _wallpaper_table(hack, base, decomp)
    if table is None or not header.is_file():
        return {"written": 0, "note": "FireRed's wallpaper table was not found"}
    text, done, bad = header.read_text(), [], []
    for i, name in enumerate(WALLPAPERS):
        tiles, tilemap, pal = (w - 0x08000000 for w in struct.unpack_from("<3I", hack, table + 12 * i))
        try:
            gfx, cells = lz77_decompress(hack, tiles), lz77_decompress(hack, tilemap)
        except (ValueError, IndexError, struct.error):
            bad.append(name)
            continue
        # pictures may hold more tiles than their map shows; the box screen has room for 256
        used = 32 * (1 + max(c & 0x3FF for c in struct.unpack("<%dH" % (len(cells) // 2), cells))) if cells else 0
        gfx = gfx[:max(used, 0x2000)]
        if len(cells) != 720 or not 0 < len(gfx) <= 0x2800 or not 0 < pal <= len(hack) - 64:
            bad.append(name)
            continue
        rel = f"graphics/pokemon_storage/wallpapers/upc_{name.lower()}"
        new = re.sub(rf"static const u16 sWallpaperPalettes_{name}\[\]\[16\] =\n\{{.*?\n\}};\nstatic const u32 sWallpaperTiles_{name}\[\][^\n]*\n"
                     rf"static const u32 sWallpaperTilemap_{name}\[\][^\n]*\n",
                     lambda _: f'static const u16 sWallpaperPalettes_{name}[][16] =\n{{\n    INCBIN_U16("{rel}_frame_colours.bin"),\n    INCBIN_U16("{rel}_bg_colours.bin"),\n}};\n'
                               f'static const u32 sWallpaperTiles_{name}[] = INCGFX_U32("{rel}_tiles.bin", ".smol");\n'
                               f'static const u32 sWallpaperTilemap_{name}[] = INCGFX_U32("{rel}_map.bin", ".smolTM");\n', text, count=1, flags=re.S)
        if new == text and f"{rel}_map.bin" not in text:
            bad.append(name)
            continue
        text = new
        done.append(name)
        if not dry_run:
            for part, data in (("tiles", gfx), ("map", cells), ("frame_colours", hack[pal:pal + 32]), ("bg_colours", hack[pal + 32:pal + 64])):
                (Path(tree) / f"{rel}_{part}.bin").write_bytes(data)
    if not dry_run and done:
        header.write_text(text)
        c = storage.read_text()
        for menu, called in WALLPAPER_NAMES.items():
            c = re.sub(rf'(\[MENU_{menu}\]\s*= COMPOUND_STRING\()"[^"]*"', rf'\1"{called}"', c)
        storage.write_text(c)
    return {"written": len(done), "table": f"0x{table:06X}", "left": bad}
