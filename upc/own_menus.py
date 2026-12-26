"""The game's own menu screens instead of the expansion's (`--look own`, the default).

pokeemerald-expansion draws some screens the way Emerald did, even in its FireRed mode: the summary screen, the Pokedex and the sign with
the name of a place. A FireRed hack has FireRed's, often with pictures and words of its own. Here the original screens come back: their
source is read from the pret/pokefirered checkout the port already builds, fitted to the expansion (own_summary.py, own_pokedex.py), and
every picture, palette and text in them is taken from the hack's ROM.
"""
from __future__ import annotations

import re
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

from . import own_pokedex, own_summary, text
from .battle_look import lz77_length
from .export_tilesets import gba_pal_to_jasc, lz77_decompress, tiles_to_png
from .resolve_strings import _KANA, _bytes_at, _esc, _followed, _references

FOLDER = "graphics/upc_own"
_INCBIN = re.compile(r"((?:static\s+)?const\s+u(?:8|16|32)\s+(\w+)\s*\[[^\]]*\]\s*=\s*INCBIN_U(?:8|16|32)\(\s*)\"([^\"]+)\"(\s*\))")


class Original:
    """The unmodified game's source and symbols, and where the hack keeps the same things."""

    def __init__(self, hack: bytes, base: bytes, map_file: Path):
        self.hack, self.base, self.root = hack, base, Path(map_file).parent
        self.elf = Path(map_file).with_suffix(".elf")
        self.symbols: dict[str, list[int]] = {}
        self._strings = None
        nm, listed = shutil.which("arm-none-eabi-nm"), self.elf.with_suffix(".sym")
        lines = listed.read_text().splitlines() if listed.is_file() else []              # the same list, made beforehand (the app)
        if not lines and nm and self.elf.is_file():
            lines = subprocess.run([nm, str(self.elf)], capture_output=True, text=True, check=False).stdout.splitlines()
        if lines:
            for line in lines:
                p = line.split()
                if len(p) == 3 and 0x08000000 <= (a := int(p[0], 16)) < 0x0A000000:
                    self.symbols.setdefault(p[2], []).append(a)

    def follow(self, addr: int) -> int:
        """Where the hack keeps what the original has at this address (ROM offset). When several routines use it and only some were pointed
        elsewhere, the hack's new place is meant."""
        word, moved, i = addr.to_bytes(4, "little"), [], self.base.find(addr.to_bytes(4, "little"))
        while i >= 0:
            if not i & 3 and self.hack[i:i + 4] != word:
                v = int.from_bytes(self.hack[i:i + 4], "little") - 0x08000000
                if 0 < v < len(self.hack):
                    moved.append(v)
            i = self.base.find(word, i + 1)
        return max(moved, key=moved.count) if moved else addr - 0x08000000

    def usable(self) -> bool:
        return bool(self.symbols) and (self.root / "src/pokemon_summary_screen.c").is_file()

    def source(self, name: str) -> str:
        return (self.root / name).read_text()

    def picture(self, name: str, path: str) -> bytes:
        """The hack's version of one included file. The original's when the hack's cannot be found."""
        f = self.root / path
        was = f.read_bytes()
        for a in self.symbols.get(name, []):
            o = a - 0x08000000
            n = len(was)
            packed = path.endswith(".lz")
            if packed:
                try:
                    n = lz77_length(self.base, o)
                except (ValueError, IndexError):
                    continue
            if self.base[o:o + min(n, len(was))] != was[:min(n, len(was))]:
                continue                  # a static of the same name in another file
            h = self.follow(a)
            if not packed:
                return self.hack[h:h + n] if h + n <= len(self.hack) else was
            try:
                size = int.from_bytes(self.hack[h + 1:h + 4], "little")
                want = int.from_bytes(was[1:4], "little")
                m = lz77_length(self.hack, h)
                if 0 < size <= max(want, 0x6000) and m < 0x8000:
                    return self.hack[h:h + m]
            except (ValueError, IndexError):
                pass
            return was
        return was

    def words(self, name: str) -> str | None:
        """What the hack says where the original has this text."""
        if self._strings is None:
            offs = {a - 0x08000000 for n, l in self.symbols.items() if re.match(r"[gs]\w*Text_|gString_|gFameChecker", n) for a in l}
            self._strings = _references(self.base, offs)
        for a in self.symbols.get(name, []):
            o = a - 0x08000000
            h = _followed(self.base, self.hack, o, self._strings.get(o, []), name) or _bytes_at(self.hack, o)
            return decode(h) if h else None
        return None


_KEYS = ("A_BUTTON B_BUTTON L_BUTTON R_BUTTON START_BUTTON SELECT_BUTTON DPAD_UP DPAD_DOWN DPAD_LEFT DPAD_RIGHT DPAD_UPDOWN DPAD_LEFTRIGHT DPAD_ANY").split()


def decode(data: bytes) -> str | None:
    """Menu text as source: button pictures and numbered blanks too, which text.to_source leaves out."""
    out, run, i = [], b"", 0

    def flush() -> bool:
        nonlocal run
        s, bad = text.to_source(run + b"\xff")
        out.append(s)
        run = b""
        return not bad
    while i < len(data) and data[i] != 0xFF:
        b = data[i]
        if b in (0xF7, 0xF8) and i + 1 < len(data):
            if not flush() or b == 0xF8 and data[i + 1] >= len(_KEYS):
                return None
            out.append(f"{{DYNAMIC {data[i + 1]}}}" if b == 0xF7 else "{" + _KEYS[data[i + 1]] + "}")
            i += 2
            continue
        n = 2 + text._FC_ARGS.get(data[i + 1], 0) if b == 0xFC and i + 1 < len(data) else 2 if b in (0xF9, 0xFD) else 1
        run += data[i:i + n]
        i += n
    return "".join(out) if flush() else None


def _fill(t: str, o: Original, tree: Path, folder: str, texts: str, dry_run: bool) -> str:
    """Point every included picture of a screen's source at the hack's copy, and write its texts as `src/data/<texts>`."""
    gfx = o.source("src/graphics.c")
    # pictures the original keeps in graphics.c: give this file its own
    def own(m):
        kind, name = m.groups()
        d = re.search(r"const u\d+ " + name + r"\[[^\]]*\] = INCBIN_U\d+\(([^)]*)\)", gfx)
        return f"#define {name} sOwn_{name}\nstatic const u{kind} {name}[] = INCBIN_U{kind}({d.group(1)});" if d else m.group(0)
    t = re.sub(r"^extern const u(\d+) (g\w+)\[\];", own, t, flags=re.M)
    at = tree / FOLDER / folder
    if not dry_run:
        at.mkdir(parents=True, exist_ok=True)

    def put(m):
        name = m.group(2)
        if not (o.root / m.group(3)).is_file():
            raise ValueError(f"{m.group(3)} is not in the pokefirered checkout (build it first)")
        if not dry_run:
            (at / f"{name}.bin").write_bytes(o.picture(name, m.group(3)))
        return f'{m.group(1)}"{FOLDER}/{folder}/{name}.bin"{m.group(4)}'
    t = _INCBIN.sub(put, t)
    fr = {m.group(1): m.group(2) for f in ("src/strings.c",) for m in re.finditer(r'const u8 (\w+)\[\] = _\("((?:[^"\\]|\\.)*)"\)', o.source(f))}
    lines = []
    for name in (k for k in fr if re.search(r"\b" + k + r"\b", t)):
        w = o.words(name)
        if w is None or _KANA.search(w) and not _KANA.search(fr[name]) or bool(w) != bool(fr[name]):
            w = fr[name].replace("‥", "…")
        lines.append(f'static const u8 sOwn_{name}[] = _("{_esc(w).replace("DPAD_ANY", "DPAD_NONE")}");\n#define {name} sOwn_{name}\n')
    if not dry_run:
        (tree / "src/data" / texts).write_text("// The hack's own words for this screen (made by upc.own_menus)\n" + "".join(lines))
    return t


def _once(t: str, old: str, new: str, what: str) -> str:
    if t.count(old) != 1:
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    return t.replace(old, new)


def summary(o: Original, tree: Path, dry_run: bool = False) -> str:
    f = tree / "src/pokemon_summary_screen.c"
    t = f.read_text()
    what = "summary screen"
    t = _once(t, "\nEWRAM_DATA ", '\n#include "upc_own_summary_screen.h"\n\nEWRAM_DATA ', what) if t.count("\nEWRAM_DATA ") == 1 else \
        _once(t, '#include "pokemon_summary_screen.h"\n', '#include "pokemon_summary_screen.h"\n#include "upc_own_summary_screen.h"\n', what)
    t = _once(t, "void ShowPokemonSummaryScreen(u8 mode, void *mons, u8 monIndex, u8 maxMonIndex, void (*callback)(void))\n{\n",
              "void ShowPokemonSummaryScreen(u8 mode, void *mons, u8 monIndex, u8 maxMonIndex, void (*callback)(void))\n{\n"
              "    if (UPC_OWN_SUMMARY_SCREEN)\n    {\n        UpcOwnSummaryScreen_Show(mode, mons, monIndex, maxMonIndex, callback, MOVE_NONE);\n        return;\n    }\n\n", what)
    t = _once(t, "void ShowSelectMovePokemonSummaryScreen(struct Pokemon *mons, u8 monIndex, void (*callback)(void), u16 newMove)\n{\n",
              "void ShowSelectMovePokemonSummaryScreen(struct Pokemon *mons, u8 monIndex, void (*callback)(void), u16 newMove)\n{\n"
              "    if (UPC_OWN_SUMMARY_SCREEN)\n    {\n        UpcOwnSummaryScreen_Show(SUMMARY_MODE_SELECT_MOVE, mons, monIndex, gPartiesCount[B_TRAINER_PLAYER] - 1, callback, newMove);\n"
              "        return;\n    }\n\n", what)
    t = _once(t, "    return sMoveSlotToReplace;\n", "    return UPC_OWN_SUMMARY_SCREEN ? UpcOwnSummaryScreen_GetMoveSlot() : sMoveSlotToReplace;\n", what)
    src, more = own_summary.extras(o, own_summary.layout(o, own_summary.convert(o.source("src/pokemon_summary_screen.c"))), tree)
    if not dry_run:
        for n, raw in more.items():
            (tree / FOLDER / "summary").mkdir(parents=True, exist_ok=True)
            (tree / FOLDER / "summary" / n).write_bytes(raw)
    # (_fill looks for the pictures of the original; these are written already)
    mine = {n: f"//own:{i}//" for i, n in enumerate(more)}
    for n, k in mine.items():
        src = src.replace(f'"@DIR@/{n}"', k)
    src = _fill(src, o, tree, "summary", "upc_own_summary_text.h", dry_run)
    for n, k in mine.items():
        src = src.replace(k, f'"{FOLDER}/summary/{n}"')
    if not dry_run:
        (tree / "src/upc_own_summary_screen.c").write_text(src)
        (tree / "include/upc_own_summary_screen.h").write_text(own_summary.HEADER)
        f.write_text(t)
    return "summary screen: the game's own three pages, with its pictures and words"


def main_menu(o: Original, tree: Path, dry_run: bool = False) -> str:
    from . import own_main_menu as own
    f, what = tree / "src/main_menu.c", "main menu"
    t = _once(f.read_text(), '#include "main_menu.h"\n', '#include "main_menu.h"\n#include "upc_own_main_menu.h"\n', what)
    t = _once(t, "void CB2_InitMainMenu(void)\n{\n", "void CB2_InitMainMenu(void)\n{\n    if (UPC_OWN_MAIN_MENU)\n    {\n        UpcOwnMainMenu_Init();\n        return;\n    }\n", what)
    panels = own.find_panels(o)
    if panels:
        folder = f"{FOLDER}/main_menu"
        src = (Path(__file__).parent / "main_menu_panels.c.txt").read_text().replace("@DIR@", folder)
        for k, w in panels["words"].items():
            src = src.replace(f"@{k}@", _esc(w))
        if not dry_run:
            (tree / folder).mkdir(parents=True, exist_ok=True)
            for n, (a, size) in panels["art"].items():
                (tree / folder / n).write_bytes(o.hack[a:a + (size or lz77_length(o.hack, a))])
    else:
        src = _fill(own.options(o, own.layout(o, own.convert(o.source("src/main_menu.c")))), o, tree, "main_menu", "upc_own_main_menu_text.h", dry_run)
    if not dry_run:
        (tree / "src/upc_own_main_menu.c").write_text(src)
        (tree / "include/upc_own_main_menu.h").write_text(own.HEADER)
        f.write_text(t)
    if panels:
        return "main menu: the hack's own panels, with the team and the place"
    return "main menu: the game's own, straight to a new game when nothing is saved"


SIGN = """
// The game's own sign: a plain window that hangs from the top of the screen, wider when it also names the floor
static u32 UpcSignWidth(void)
{
    return gMapHeader.floorNumber == 0 ? 14 : gMapHeader.floorNumber == FLOOR_ROOFTOP ? 22 : 19;
}

static void UpcClearSign(void)
{
    FillBgTilemapBufferRect_Palette0(0, 0, 0, 0, 24, 3);
    CopyBgTilemapBufferToVram(0);
}

static void UpcDrawSign(const u8 *name)
{
    u32 window = GetMapNamePopUpWindowId(), width = UpcSignWidth(), tile = 0x21D;
    u32 fontId = GetFontIdToFit(name, FONT_NORMAL, 0, width * 8);

    LoadStdWindowGfx(window, tile, BG_PLTT_ID(14));
    FillBgTilemapBufferRect(0, tile + 3, 0, 0, 1, 2, 14);
    FillBgTilemapBufferRect(0, tile + 5, 1 + width, 0, 1, 2, 14);
    FillBgTilemapBufferRect(0, tile + 6, 0, 2, 1, 1, 14);
    FillBgTilemapBufferRect(0, tile + 7, 1, 2, width, 1, 14);
    FillBgTilemapBufferRect(0, tile + 8, 1 + width, 2, 1, 1, 14);
    PutWindowTilemap(window);
    FillWindowPixelBuffer(window, PIXEL_FILL(1));
    AddTextPrinterParameterized(window, fontId, name, GetStringCenterAlignXOffset(fontId, name, width * 8), 2, TEXT_SKIP_DRAW, NULL);
    CopyWindowToVram(window, COPYWIN_FULL);
}

"""


def map_sign(o: Original, tree: Path, dry_run: bool = False) -> str:
    """The name of a place slides in on a plain white window at the top, not on Emerald's wooden board."""
    f, menu, what = tree / "src/map_name_popup.c", tree / "src/menu.c", "map name sign"
    t, m = f.read_text(), menu.read_text()
    m = _once(m, "AddWindowParameterized(0, 1, 1, 10, 3, 14, 0x107)",
              "AddWindowParameterized(0, 1, 0, gMapHeader.floorNumber == 0 ? 14 : gMapHeader.floorNumber == 127 ? 22 : 19, 2, 14, 0x107)", what)
    t = _once(t, "GEN_5) ? 24 : 40)", "GEN_5) ? 24 : 24)", what)
    t = _once(t, "if (++task->tPrintTimer > 30)", "if (++task->tPrintTimer > 1)", what)
    if t.count("ClearStdWindowAndFrame(GetMapNamePopUpWindowId(), TRUE);") != 2:
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    t = t.replace("ClearStdWindowAndFrame(GetMapNamePopUpWindowId(), TRUE);", "UpcClearSign();")
    t = _once(t, "    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]", "    if (OW_POPUP_GENERATION != GEN_5)\n    {\n        UpcDrawSign(withoutPrefixPtr);\n        return;\n    }\n\n"
              "    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]", what)
    t = _once(t, "\nvoid ShowMapNamePopup(void)\n{", SIGN + "void ShowMapNamePopup(void)\n{", what)
    t = _once(t, '#include "text.h"\n', '#include "text.h"\n#include "text_window.h"\n', what)
    if o.symbols.get("sMapsecName_CELADON_DEPT_"):
        a = o.follow(o.symbols["sMapsecName_CELADON_DEPT_"][0])
        if name := decode(o.hack[a:o.hack.find(b"\xff", a) + 1][:24]):
            t = t.replace('COMPOUND_STRING("CELADON DEPT.")', f'COMPOUND_STRING("{_esc(name)}")')
    if not dry_run:
        f.write_text(t)
        menu.write_text(m)
    return "map name sign: the game's own window"


_SIGNS = ("CAUGHT NORMAL FIGHTING FLYING POISON GROUND ROCK BUG GHOST STEEL MYSTERY FIRE WATER GRASS ELECTRIC PSYCHIC ICE DRAGON DARK "
          "TYPE POWER ACCURACY PP EFFECT FAIRY").split()


def type_signs(hack: bytes, base: bytes, map_file: Path, tree: Path, dry_run: bool = False) -> list[str]:
    """The little signs with a type's name (summary, Pokedex, move lists). A hack that added Fairy moved the others about on the sheet or
    made it longer, and has a table that says where each one is; the expansion's table is another. So every sign goes to the expansion's
    place for it. A type the hack does not have keeps the expansion's sign."""
    from .export_tilesets import png_to_tiles, tiles_to_png
    o, f = Original(hack, base, map_file), Path(tree) / "graphics/interface/menu_info.png"
    menu = Path(tree) / "src/menu.c"
    if not o.symbols.get("sMenuInfoIcons") or not f.exists() or not menu.exists():
        return []
    a = o.symbols["sMenuInfoIcons"][0]
    at, sheet = o.follow(a), o.follow(o.symbols["gMenuInfoElements_Gfx"][0])
    icons = [struct.unpack_from("<BBH", hack, at + 4 * i) for i in range(len(_SIGNS))]
    if any(w not in (12, 32, 40, 42) or h != 12 or off > 0x3FF for w, h, off in icons[:24]):
        return ["type signs: the hack's table could not be read, left as they are"]
    if icons[24][:2] != (32, 12) or icons[24][2] > 0x3FF:
        icons = icons[:24]
    b = o.symbols["gMenuInfoElements_Gfx"][0] - 0x08000000
    if hack[sheet:sheet + 0x2000] == base[b:b + 0x2000] and len(icons) == 24:
        return []
    kept = tree / ".upc-pristine/graphics/interface/menu_info.png"
    if kept.is_file():
        clean = kept.read_bytes()
    else:
        r = subprocess.run(["git", "-C", str(tree), "show", "HEAD:graphics/interface/menu_info.png"], capture_output=True, check=False)
        clean = r.stdout if r.returncode == 0 else b""
    ours = bytearray(png_to_tiles(clean if clean[:4] == b"\x89PNG" else f.read_bytes()))
    place = {}
    for m in re.finditer(r"\[(?:TYPE_(\w+) \+ 1|MENU_INFO_ICON_(\w+))\]\s*=\s*\{\s*\d+,\s*\d+,\s*(0x[0-9A-Fa-f]+)", menu.read_text()):
        place.setdefault(m.group(1) or m.group(2), int(m.group(3), 16))
    place["CAUGHT"] = 0
    for name, (w, _, off) in zip(_SIGNS, icons):
        if name not in place or name == "EFFECT":        # nothing shows that one
            continue
        for row in (0, 16):
            for x in range((w + 7) // 8 if name not in ("TYPE", "POWER", "ACCURACY", "PP", "EFFECT") else 5):
                s, d = sheet + 32 * (off + row + x), 32 * (place[name] + row + x)
                if d + 32 <= len(ours):
                    ours[d:d + 32] = hack[s:s + 32]
    if not dry_run:
        f.write_bytes(tiles_to_png(bytes(ours), cols=16))
    return ["type signs: the hack's own" + (", Fairy too" if len(icons) > 24 else "")]


NBSP = 0x39
FONT = "FONT_OWN"          # FireRed's own spacing: lines 14 apart where Emerald's are 16


def _latfont(png: bytes) -> bytes:
    """What gbagfx makes of one of the expansion's font sheets: 64 bytes a glyph, four 8x8 squares of 2 bits a pixel."""
    from .export_tilesets import read_png
    w, h, _, px = read_png(png)
    out = bytearray()
    for gy in range(h // 16):
        for gx in range(w // 16):
            for sq in range(4):
                for y in range(8):
                    row = px[gy * 16 + (sq >> 1) * 8 + y][gx * 16 + (sq & 1) * 8:][:8]
                    v = 0
                    for c in row:
                        v = v << 2 | c & 3
                    out += v.to_bytes(2, "little")
    return bytes(out)


def _flat(glyph: bytes) -> bytes:
    """A glyph without its shadow (colour 2 becomes background, 3)."""
    return bytes(sum((3 if (b >> s & 3) == 2 else b >> s & 3) << s for s in (0, 2, 4, 6)) for b in glyph)


def fonts(o: Original, tree: Path, dry_run: bool = False) -> str:
    """The letters. FireRed's are not quite Emerald's, and some hacks draw their own. Both games number the characters alike and draw them
    on the same line, so a glyph can take the other's place; characters only the expansion has stay."""
    c, src = tree / "src/fonts.c", tree / "src/text.c"
    t, x, what = c.read_text(), src.read_text(), "letters"
    if "upc_latin_normal" in t:
        return "letters: already the game's own"
    plain, count = True, 0
    for ours, theirs, size in (("Normal", "sFontNormalLatinGlyphs", 64), ("Small", "sFontSmallLatinGlyphs", 32)):
        if theirs not in o.symbols or theirs.replace("Glyphs", "GlyphWidths") not in o.symbols:
            raise ValueError("the fonts are not in the symbol table")
        a, b = o.symbols[theirs][0], o.symbols[theirs.replace("Glyphs", "GlyphWidths")][0]
        g, w, was = o.follow(a), o.follow(b), a - 0x08000000
        name = f"latin_{ours.lower()}"
        sheet = bytearray(_latfont((tree / f"graphics/fonts/{name}.png").read_bytes()))
        m = re.search(r"(gFont" + ours + r"LatinGlyphWidths\[\] = \{)([^}]*)\}", t)
        widths = [int(v, 0) for v in re.findall(r"\w+", re.sub(r"//.*", "", m.group(2)))] if m else []
        if len(sheet) != 512 * 64 or len(widths) != 512 or not all(0 <= v <= 16 for v in o.hack[w:w + 512]):
            raise ValueError("the font sheets are not the size this expects")
        for i in range(512):
            if 0x118 <= i <= 0x11A:       # characters the expansion added
                continue
            new = o.hack[g + size * i:g + size * (i + 1)]
            if not any(v not in (0, 0xFF) for v in o.base[was + size * i:was + size * (i + 1)]) and not any(v not in (0, 0xFF) for v in new) \
                    and any(v not in (0, 0xFF) for v in sheet[64 * i:64 * i + 64]):
                continue
            if size == 32:                # one square wide there, two here
                new = new[:16] + bytes(16) + new[16:] + bytes(16)
            else:                         # the cell is a line shorter
                new = bytearray(new)
                for k in (44, 60):
                    new[k:k + 2] = new[k - 2:k] and (b"\xff\xff" if new[k - 2:k] != b"\0\0" else b"\0\0")
            plain = plain and bytes(new) == _flat(new) if any(new) else plain
            sheet[64 * i:64 * i + 64] = new
            widths[i] = o.hack[w + i]
            count += 1
        # the space inside a name, where no line may break, is a character only the expansion has
        sheet[64 * NBSP:64 * NBSP + 64], widths[NBSP] = sheet[:64], widths[0]
        t = t[:m.start(2)] + "\n" + "".join("    " + ", ".join(map(str, widths[k:k + 16])) + ",\n" for k in range(0, 512, 16)) + t[m.end(2):]
        t = _once(t, f'INCGFX_U16("graphics/fonts/{name}.png", ".latfont")', f'INCBIN_U16("graphics/fonts/upc_{name}.bin")', what)
        if not dry_run:
            (tree / f"graphics/fonts/upc_{name}.bin").write_bytes(sheet)
    if plain:                             # the hack's letters have no shadow: the expansion's narrow ones lose theirs too
        for m in list(re.finditer(r'INCGFX_U16\("graphics/fonts/(latin_\w+)\.png", "\.latfont"\)', t)):
            sheet = _latfont((tree / f"graphics/fonts/{m.group(1)}.png").read_bytes())
            t = t.replace(m.group(0), f'INCBIN_U16("graphics/fonts/upc_{m.group(1)}.bin")')
            if not dry_run:
                (tree / f"graphics/fonts/upc_{m.group(1)}.bin").write_bytes(_flat(sheet))
    h = tree / "include/text.h"
    ht = _once(h.read_text(), "    FONT_SHORT_NARROWER,\n};", f"    FONT_SHORT_NARROWER,\n    {FONT}, // FONT_NORMAL with FireRed's line spacing\n}};\n#define UPC_FONT_OWN {FONT}", what)
    x = _once(x, "    { FONT_NORMAL,         GetGlyphWidth_Normal },\n", f"    {{ FONT_NORMAL,         GetGlyphWidth_Normal }},\n    {{ {FONT},            GetGlyphWidth_Normal }},\n", what)
    m = re.search(r"    \[FONT_NORMAL\] = \{\n        \.fontFunction.*?\n    \},\n", x, re.S)
    if not m:
        raise ValueError("the font table is not what this expects")
    x = x[:m.end()] + re.sub(r"(maxLetterHeight = )\d+", r"\g<1>14", m.group(0).replace("FONT_NORMAL", FONT)) + x[m.end():]
    x = _once(x, "    [FONT_NORMAL]         = { 8,  15 },\n", f"    [FONT_NORMAL]         = {{ 8,  15 }},\n    [{FONT}]            = {{ 8,  14 }},\n", what)
    x = _once(x, "        case FONT_NORMAL:\n            DecompressGlyph_Normal(currChar", f"        case FONT_NORMAL:\n        case {FONT}:\n            DecompressGlyph_Normal(currChar", what)
    x = _once(x, "    [FONT_NORMAL] = FONT_NARROW,\n", f"    [FONT_NORMAL] = FONT_NARROW,\n    [{FONT}] = FONT_NARROW,\n", what)
    if not dry_run:
        c.write_text(t)
        src.write_text(x)
        h.write_text(ht)
    return "letters: the game's own" + (", without a shadow" if plain else "")


def arrows(o: Original, tree: Path, dry_run: bool = False) -> str:
    """The arrows that say a list goes on, and the frame round a chosen line."""
    from .export_tilesets import gba_pal_to_jasc, lz77_decompress, read_png, tiles_to_png
    n = 0
    for sym, path, ours in (("sRedArrowOtherGfx", "red_arrow_other.4bpp.lz", "scroll_indicator.png"), ("sSelectorOutlineGfx", "selector_outline.4bpp.lz", "outline_cursor.png"),
                            ("sRedArrowGfx", "red_arrow.4bpp.lz", "arrow_cursor.png")):
        new, was, f = o.picture(sym, f"graphics/interface/{path}"), (o.root / "graphics/interface" / path).read_bytes(), tree / "graphics/interface" / ours
        a, b = lz77_decompress(new, 0), lz77_decompress(was, 0)
        if a == b:
            continue
        w, h, _, _ = read_png(f.read_bytes())
        size = w * h // 2
        n += 1
        if not dry_run:
            f.write_bytes(tiles_to_png(bytes(a[:size]).ljust(size, b"\0"), cols=w // 8))
    p = o.picture("sRedArrowPal", "graphics/interface/red_arrow.gbapal")
    if p != (o.root / "graphics/interface/red_arrow.gbapal").read_bytes():
        n += 1
        if not dry_run:
            (tree / "graphics/interface/red.pal").write_bytes(gba_pal_to_jasc(p).encode())
    return "list arrows: the game's own" if n else ""


LIST_MENU = """
// Two things FireRed's Pokedex asks of a list: columns with palettes of their own, and greyed out lines
u8 ListMenuInitInRect(struct ListMenuTemplate *template, const struct ListMenuWindowRect *rect, u16 scrollOffset, u16 selectedRow)
{
    u32 i;
    u8 taskId = ListMenuInitInternal(template, scrollOffset, selectedRow);

    for (i = 0; rect[i].palNum != 0xFF; i++)
        PutWindowRectTilemapOverridePalette(template->windowId, rect[i].x, rect[i].y, rect[i].width, rect[i].height, rect[i].palNum);
    CopyWindowToVram(template->windowId, COPYWIN_GFX);
    return taskId;
}

void ListMenuOverrideSetColors(u8 cursorPal, u8 fillValue, u8 cursorShadowPal)
{
    gListMenuOverride.cursorPal = cursorPal;
    gListMenuOverride.fillValue = fillValue;
    gListMenuOverride.cursorShadowPal = cursorShadowPal;
    gListMenuOverride.enabled = TRUE;
}
"""


def grey_game(o: Original) -> bool:
    """Is this a game drawn in black, white and grey (Ghost Grey)? Counted in the pixels of the Pokemon pictures, since such hacks leave
    the old colours in the places of a palette that no pixel uses."""
    if not {"gMonFrontPicTable", "gMonPaletteTable"} <= o.symbols.keys():
        return False
    pics, pals, seen, coloured = o.follow(o.symbols["gMonFrontPicTable"][0]), o.follow(o.symbols["gMonPaletteTable"][0]), 0, 0
    for i in range(1, 400, 5):
        try:
            a, b = (int.from_bytes(o.hack[t + 8 * i:t + 8 * i + 4], "little") - 0x08000000 for t in (pics, pals))
            pic, pal = lz77_decompress(o.hack, a), lz77_decompress(o.hack, b)
        except (ValueError, IndexError):
            continue
        tint = []
        for k in range(16):
            v = int.from_bytes(pal[2 * k:2 * k + 2], "little")
            c = (v & 31, v >> 5 & 31, v >> 10 & 31)
            tint.append(max(c) - min(c) > 2)
        for v in pic[:0x800]:
            for n in (v & 15, v >> 4):
                if n:
                    seen, coloured = seen + 1, coloured + tint[n]
    return seen > 5000 and coloured < 0.03 * seen


_COLOURED = ("graphics/types/battle_icons1.pal", "graphics/types/battle_icons2.pal", "graphics/battle_interface/*.pal", "graphics/battle_interface/*_trigger.png",
             "graphics/battle_interface/*_indicator.png")


def greys(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    """What the expansion adds to the battle screen (type badges, the last Ball, move info) comes in colour. In a grey game it is grey."""
    if not grey_game(o):
        return None
    level = lambda c: (c[0] * 30 + c[1] * 59 + c[2] * 11) // 100
    n = 0
    for pattern in _COLOURED:
        for f in sorted(tree.glob(pattern)):
            raw = f.read_bytes()
            if f.suffix == ".pal":
                new = re.sub(rb"^(\d+) (\d+) (\d+)(\r?)$", lambda m: b"%d %d %d" % ((level([int(x) for x in m.groups()[:3]]),) * 3) + m.group(4), raw, flags=re.M)
            else:
                new, k = bytearray(raw), 8
                while k < len(raw):
                    size = int.from_bytes(raw[k:k + 4], "big")
                    if raw[k + 4:k + 8] == b"PLTE":
                        for x in range(k + 8, k + 8 + size, 3):
                            new[x:x + 3] = bytes([level(raw[x:x + 3])]) * 3
                        new[k + 8 + size:k + 12 + size] = zlib.crc32(new[k + 4:k + 8 + size]).to_bytes(4, "big")
                    k += 12 + size
            if bytes(new) != raw:
                n += 1
                if not dry_run:
                    f.write_bytes(bytes(new))
    return f"battle screen: the {n} palettes the expansion adds are grey, like the game" if n else None


def message_box(o: Original, tree: Path, dry_run: bool = False) -> str:
    """Battle messages stand where FireRed has them: one tile further left, in a box two tiles wider than Emerald's."""
    bg, msg, head, what = tree / "src/battle_bg.c", tree / "src/battle_message.c", tree / "include/battle_message.h", "battle messages"
    b, m, h = bg.read_text(), msg.read_text(), head.read_text()
    b, n = re.subn(r"(\[B_WIN_MSG\] = \{\n        \.bg = 0,\n        \.tilemapLeft = )2(,\n        \.tilemapTop = 15,\n        \.width = )26,", r"\g<1>1\g<2>28,", b)
    m, k = re.subn(r"(\[B_WIN_MSG\] = \{\n        \.fillValue = [^\n]*\n        \.fontId = FONT_NORMAL,\n        \.x = )0(,\n        \.y = )1,", r"\g<1>2\g<2>2,", m)
    m, j = re.subn(r"(\[B_WIN_ACTION_PROMPT\] = \{\n        \.fillValue = [^\n]*\n        \.fontId = FONT_NORMAL,\n        \.x = )1(,\n        \.y = )1,", r"\g<1>2\g<2>2,", m)
    m, i = re.subn(r"(\[B_WIN_ACTION_MENU\] = \{\n        \.fillValue = [^\n]*\n        \.fontId = FONT_NORMAL,\n        \.x = 0,\n        \.y = )1,", r"\g<1>2,", m)
    if not (n and k and j and i):
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    h = re.sub(r"(#define BATTLE_MSG_MAX_WIDTH\s+)208", r"\g<1>220", h)
    # The wider box ends with tile 0xFF, the one a Pokemon drawn as background is surrounded by: the whole screen turned to the box's colour
    # in many move animations. Tile 0 is the empty one.
    anim = tree / "src/battle_anim.c"
    a = anim.read_text() if anim.exists() else ""
    a = _once(a, "RequestDma3Fill(0xFF, (void *)(BG_SCREEN_ADDR(28)), 0x1000, 0);", "RequestDma3Fill(0, (void *)(BG_SCREEN_ADDR(28)), 0x1000, 1); // UPC", what)
    a = _once(a, "CpuFill16(0xFF, animBg.bgTilemap, 0x800);", "CpuFill16(IsContest() ? 0xFF : 0, animBg.bgTilemap, 0x800); // UPC", what)
    if not dry_run:
        anim.write_text(a)
        bg.write_text(b)
        msg.write_text(m)
        head.write_text(h)
    return "battle messages: in the game's own place"


def bar_colours(hack: bytes, base: bytes, map_file: Path, tree: Path, dry_run: bool = False) -> list[str]:
    """The colours of the bars with help under the menus, of signs and of the other text windows. (The message box has its own step.)"""
    o = Original(hack, base, map_file)
    if "gTextWindowPalettes" not in o.symbols:
        return []
    at, was, n = o.follow(o.symbols["gTextWindowPalettes"][0]), o.symbols["gTextWindowPalettes"][0] - 0x08000000, 0
    for i in range(1, 5):
        f, raw = Path(tree) / f"graphics/text_window/text_pal{i}.pal", hack[at + 32 * i:at + 32 * i + 32]
        if not f.exists() or len(raw) < 32 or any(b & 0x80 for b in raw[1::2]) or f.read_bytes() == (pal := gba_pal_to_jasc(raw).encode()):
            continue                          # (one the hack left alone can still differ from the expansion's, which are Emerald's)
        n += raw != base[was + 32 * i:was + 32 * i + 32]
        if not dry_run:
            f.write_bytes(pal)
    return [f"help bar and text windows: {n} sets of the game's own colours"] if n else []


def bag_letters(o: Original, tree: Path, dry_run: bool = False) -> str:
    """The list in the bag in the normal letters, as FireRed has it; only a name too long for its line gets narrow ones."""
    f, what = tree / "src/item_menu.c", "bag"
    t = f.read_text()
    t = _once(t, "    .fontId = FONT_NARROW,\n", "    .fontId = FONT_NORMAL,\n", what)
    t, n = re.subn(r"(PrependFontIdToFit\(\w+, end, )FONT_NARROW,", r"\1FONT_NORMAL,", t)
    t = _once(t, "GetStringRightAlignXOffset(FONT_NARROW, gStringVar4, 119)", "GetStringRightAlignXOffset(FONT_SMALL, gStringVar4, 119)", what)
    t = _once(t, "BagMenu_Print(windowId, FONT_NARROW, gStringVar4, offset, y,", "BagMenu_Print(windowId, FONT_SMALL, gStringVar4, offset, y,", what)
    t, k = re.subn(r"(BagMenu_Print\(WIN_DESCRIPTION, )FONT_NORMAL(, \w+, )3, 1, ", r"\1" + FONT + r"\g<2>0, 3, ", t)      # three lines fit the box that way
    if n != 3 or not k:
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    if not dry_run:
        f.write_text(t)
        _close_icon(o, tree)
    return "bag: the list and descriptions in the game's letters and place"


def _close_icon(o: Original, tree: Path) -> None:
    """The arrow shown for Cancel in the bag, when the hack drew its own."""
    spots, png = [o.symbols.get(f"gItemIcon{x}_ReturnToFieldArrow") for x in ("", "Palette")], tree / "graphics/items/icons/return_to_field_arrow.png"
    if not all(spots) or not png.exists():
        return
    a, b = (o.follow(s[0]) for s in spots)
    if a == spots[0][0] - 0x08000000 and b == spots[1][0] - 0x08000000 and o.hack[a:a + 0x100] == o.base[a:a + 0x100]:
        return
    try:
        pic, pal = lz77_decompress(o.hack, a), lz77_decompress(o.hack, b)
    except (ValueError, IndexError):
        return
    if len(pic) == 0x120 and len(pal) >= 32:
        png.write_bytes(tiles_to_png(pic, pal[:32], 3))
        (tree / "graphics/items/icon_palettes/return_to_field_arrow.pal").write_bytes(gba_pal_to_jasc(pal[:32]).encode())


def party_options(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    """What can be done with a Pokemon in the party: the list of words is written out in the expansion's table, not in named texts."""
    f, theirs = tree / "src/data/party_menu.h", o.root / "src/data/party_menu.h"
    m = re.search(r"enum\s*\{?\s*\n?[^}]*?CURSOR_OPTION_SUMMARY[^}]*\}", theirs.read_text(), re.S) if theirs.exists() else None
    if not m or not f.exists() or "sCursorOptions" not in o.symbols:
        return None
    at, t, n = o.follow(o.symbols["sCursorOptions"][0]), f.read_text(), 0
    was, small = o.symbols["sCursorOptions"][0] - 0x08000000, False
    for i, name in enumerate(re.findall(r"CURSOR_OPTION_(\w+)", m.group(0))):
        if o.hack[at + 8 * i + 4:at + 8 * i + 8] != o.base[was + 8 * i + 4:was + 8 * i + 8]:
            continue                      # the hack made something else of it (Radical Red: Nickname instead of Mail)
        p = int.from_bytes(o.hack[at + 8 * i:at + 8 * i + 4], "little") - 0x08000000
        said = _bytes_at(o.hack, p) if 0 < p < len(o.hack) else None
        word = decode(said) if said else None
        if not word or not re.fullmatch(r"[A-Za-z .'’é-]{2,12}", word):
            continue
        new = re.sub(r"(\[MENU_" + name + r"\]\s*=\s*\{COMPOUND_STRING\(\")[^\"]*", lambda x: x.group(1) + word, t, count=1)
        n, t = n + (new != t), new
        small = small or name == "SWITCH" and not word.isupper()
    if small:                             # the choices only the expansion has, spelled like the rest
        t = re.sub(r'(\[MENU_\w+\]\s*=\s*\{COMPOUND_STRING\(")([A-Z ]+)"', lambda x: x.group(1) + x.group(2).title() + '"', t)
    if n and not dry_run:
        f.write_text(t)
    return f"party menu: {n} choices in the game's own words" if n else None


def natures(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    """The names of the natures as the game spells them."""
    f = tree / "src/pokemon.c"
    t, n = f.read_text(), 0
    if "gNatureNamePointers" not in o.symbols:
        return None
    at = o.follow(o.symbols["gNatureNamePointers"][0])
    order = re.findall(r"#define NATURE_(\w+)\s+\d+", (o.root / "include/constants/pokemon.h").read_text())[:25]
    for i, name in enumerate(order):
        p = int.from_bytes(o.hack[at + 4 * i:at + 4 * i + 4], "little") - 0x08000000
        said = _bytes_at(o.hack, p) if 0 < p < len(o.hack) else None
        word = decode(said) if said else None
        if not word or not re.fullmatch(r"[A-Za-z' -]{2,12}", word):
            continue
        t, k = re.subn(r"(\[NATURE_" + name + r"\] =\s*\{\s*\.name = COMPOUND_STRING\(\")[^\"]*", lambda m: m.group(1) + word, t, count=1)
        n += k
    if n and not dry_run:
        f.write_text(t)
    return f"natures: {n} names as the game spells them" if n else None


def pokedex(o: Original, tree: Path, dry_run: bool = False) -> str:
    from .export_learnsets import _maps
    from . import species_names
    from .rom import Rom
    rom = Rom(o.hack)
    if not species_names.RENUMBERED:      # resolve on its own, without the export that fills the table of numbers
        species_names.apply(rom, tree)
    o.species_count = species_names.species_count(rom)
    data, pages = own_pokedex.numbers(o, _maps(rom, tree)[0])
    what = "Pokedex"
    f, cursor, own = tree / "src/pokedex.c", tree / "src/list_menu.c", tree / "src/upc_own_summary_screen.c"
    t, c = f.read_text(), cursor.read_text()
    t = _once(t, '#include "pokedex.h"\n', '#include "pokedex.h"\n#include "upc_own_pokedex.h"\n', what)
    t = _once(t, "void CB2_OpenPokedex(void)\n{\n", "void CB2_OpenPokedex(void)\n{\n    if (UPC_OWN_POKEDEX)\n    {\n        UpcOwnPokedex_Open();\n        return;\n    }\n", what)
    t = _once(t, "    u8 taskId = 0;\n    if (POKEDEX_PLUS_HGSS)\n", "    u8 taskId = 0;\n\n    if (UPC_OWN_POKEDEX)\n        return UpcOwnPokedex_Register(species);\n    if (POKEDEX_PLUS_HGSS)\n", what)
    header = own_pokedex.HEADER
    for name in ("ListMenuAddCursorObjectInternal", "ListMenuUpdateCursorObject", "ListMenuRemoveCursorObject"):
        d = re.search(r"^static ((?:u8|void) " + name + r"\([^)]*\);)\n", c, re.M)
        if not d:
            raise ValueError(f"{what}: {name} is not in list_menu.c")
        c = c.replace(f"static {d.group(1)}\n", f"{d.group(1)}\n").replace(f"static {d.group(1)[:-1]}\n", f"{d.group(1)[:-1]}\n")
        header = header.replace("\n#endif", f"\n{d.group(1)}\n#endif", 1)
    c += LIST_MENU
    header = header.replace("\n#endif", "\nu8 ListMenuInitInRect(struct ListMenuTemplate *template, const struct ListMenuWindowRect *rect, u16 scrollOffset, u16 selectedRow);\n"
                            "void ListMenuOverrideSetColors(u8 cursorPal, u8 fillValue, u8 cursorShadowPal);\n#endif", 1)
    src = own_pokedex.convert(*(o.source(x) for x in ("src/pokedex_screen.c", "src/pokedex_area_markers.c", "src/wild_pokemon_area.c", "include/pokedex.h")), stats=own_pokedex.shows_stats(o), metres=own_pokedex.metric(o))
    src = _fill(src, o, tree, "pokedex", "upc_own_pokedex_text.h", dry_run)
    if not dry_run:
        (tree / "src/upc_own_pokedex.c").write_text(src)
        units = tree / "include/config/general.h"
        if own_pokedex.metric(o) and units.exists():
            units.write_text(re.sub(r"(#define UNITS\s+)UNITS_IMPERIAL", r"\1UNITS_METRIC", units.read_text()))
        (tree / "include/upc_own_pokedex.h").write_text(header)
        (tree / "src/data/upc_own_pokedex_data.h").write_text(data)
        (tree / "src/data/upc_own_pokedex_pages.h").write_text(pages)
        f.write_text(t)
        cursor.write_text(c)
        if own.exists():                  # the number on the summary screen is the same one
            s = own.read_text().replace("dexNum = SpeciesToPokedexNum(", "dexNum = UpcOwnDexNumber(")
            own.write_text(s.replace('#include "upc_own_summary_screen.h"\n', '#include "upc_own_pokedex.h"\n#include "upc_own_summary_screen.h"\n', 1))
    return "Pokedex: the game's own, with its numbers, habitats, pictures and words"


def region_map(o: Original, tree: Path, dry_run: bool = False) -> str:
    """The Town Map (on walls and as an item) and the map Fly asks for a place on."""
    from . import firered_data as fd
    from . import own_region_map as own
    from .rom import Rom
    what = "Town Map"
    d = own.read(o, tree)
    names = {i: re.sub(r"\s+$", "", n) for i, n in fd.read_mapsec_names(Rom(o.hack)).items()}
    src = _fill(own.convert(o.source("src/region_map.c"), d), o, tree, "region_map", "upc_own_region_map_text.h", dry_run)
    head = own.data(o, d, tree, names, dry_run)
    edits = {}
    f = tree / "src/region_map.c"
    edits[f] = _once(f.read_text(), "\nvoid CB2_OpenFlyMap(void)\n{\n", '\n#include "upc_own_region_map.h"\n\nvoid CB2_OpenFlyMap(void)\n{\n    if (UPC_OWN_REGION_MAP)\n    {\n        UpcOwnRegionMap_OpenFly();\n        return;\n    }\n', what)
    f = tree / "src/field_specials.c"
    edits[f] = _once(f.read_text(), "static void CB2_FieldShowRegionMap(void)\n{\n", '#include "upc_own_region_map.h"\n\nstatic void CB2_FieldShowRegionMap(void)\n{\n    if (UPC_OWN_REGION_MAP)\n    {\n        UpcOwnRegionMap_OpenWall(CB2_ReturnToFieldContinueScriptPlayMapMusic);\n        return;\n    }\n', what)
    f = tree / "src/item_use.c"
    t = _once(f.read_text(), "void ItemUseOutOfBattle_TownMap(u8 taskId)\n{\n", """#include "upc_own_region_map.h"

static void CB2_OwnTownMapFromBag(void)
{
    UpcOwnRegionMap_OpenItem(CB2_ReturnToBagMenuPocket);
}

static void Task_OwnTownMapFromField(u8 taskId)
{
    if (gPaletteFade.active)
        return;
    CleanupOverworldWindowsAndTilemaps();
    UpcOwnRegionMap_OpenItem(CB2_ReturnToField);
    DestroyTask(taskId);
}

void ItemUseOutOfBattle_TownMap(u8 taskId)
{
    if (UPC_OWN_REGION_MAP)
    {
        if (!gTasks[taskId].tUsingRegisteredKeyItem)
        {
            gBagMenu->newScreenCallback = CB2_OwnTownMapFromBag;
            Task_FadeAndCloseBagMenu(taskId);
        }
        else
        {
            gFieldCallback = FieldCB_ReturnToFieldNoScript;
            FadeScreen(FADE_TO_BLACK, 0);
            gTasks[taskId].func = Task_OwnTownMapFromField;
        }
        return;
    }
""", what)
    edits[f] = t
    f = tree / "src/map_preview_screen.c"
    if "UpcMapPreviewInfo" not in f.read_text():
        edits[f] = f.read_text().rstrip() + """

// What the Town Map's guide to the caves shows of a section
const struct MapPreviewScreen *UpcMapPreviewInfo(u32 section)
{
    u32 i;

    for (i = 0; i < ARRAY_COUNT(sMapPreviewScreenData); i++)
        if (sMapPreviewScreenData[i].mapsec == section)
            return &sMapPreviewScreenData[i];
    return NULL;
}
"""
    if not dry_run:
        for f, t in edits.items():
            f.write_text(t)
        (tree / "src/upc_own_region_map.c").write_text(src)
        (tree / "src/data/upc_own_region_map_data.h").write_text(head)
        (tree / "include/upc_own_region_map.h").write_text(own.HEADER)
    return "Town Map and Fly map: the game's own, with its map, names, places and guide to the caves"


def cave_pictures(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_region_map
    said = own_region_map.preview_time(tree, dry_run)
    return own_region_map.previews(o, tree, dry_run) or said


def relearner(o: Original, tree: Path, dry_run: bool = False) -> str:
    from . import own_relearner as own
    what, f = "Move Relearner", tree / "src/move_relearner.c"
    src = _fill(own.convert(o.source("src/learn_move.c")), o, tree, "relearner", "upc_own_relearner_text.h", dry_run)
    t = _once(f.read_text(), "    if (!gPaletteFade.active)\n    {\n        SetMainCallback2(CB2_InitLearnMove);\n",
              "    if (!gPaletteFade.active)\n    {\n        SetMainCallback2(UPC_OWN_RELEARNER ? CB2_UpcOwnRelearner : CB2_InitLearnMove);\n", what)
    t = _once(t, '#include "move_relearner.h"\n', '#include "move_relearner.h"\n#include "upc_own_relearner.h"\n', what) + own.MOVES
    if not dry_run:
        (tree / "src/upc_own_relearner.c").write_text(src)
        (tree / "include/upc_own_relearner.h").write_text(own.HEADER)
        f.write_text(t)
    return "Move Relearner: the game's own screen"


def name_box(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    """Who is speaking, in a plain window of its own above the message, where the hack (Unbound) has a routine for that."""
    from . import native
    sig, h, i = native.CALLNATIVE_SIGNATURES["speaker"], o.hack, -1
    while (i := h.find(b"\x30\xb5", i + 1)) >= 0:
        if not i & 1 and h[i + 4:i + 6] == b"\x91\xb0" and native.matches_signature(h, i, sig):
            break
    f = tree / "src/field_name_box.c"
    if i < 0 or not f.exists():
        return None
    what = "name box"
    t = f.read_text()
    a = t.index("    u32 fontId = FONT_SMALL;\n")
    b = t.index("    bool32 matchCall = IsMatchCallTaskActive();\n")
    t = t[:a] + """    // UPC: the window the hack shows a speaker's name in
    if (sNameboxWindowId != WINDOW_NONE)
    {
        DestroyNameboxFrame();
        RedrawDialogueFrame();
    }

    struct WindowTemplate own = { .bg = 0, .tilemapLeft = 1, .tilemapTop = 11, .width = GetStringWidth(FONT_OWN, strbuf, 0) / 8 + 1, .height = 2, .paletteNum = 15, .baseBlock = 32 };
    sNameboxWindowId = AddWindow(&own);
    FillWindowPixelBuffer(sNameboxWindowId, PIXEL_FILL(1));
    Free(strbuf);
}

""" + t[t.index("u32 GetNameboxWindowId(void)"):]
    a, c = t.index("void DrawNamebox("), t.index("void SetSpeaker(")
    t = t[:a] + """void DrawNamebox(u32 windowId, u32 tileNum, bool32 copyToVram)
{
    static const u8 colors[3] = { 1, 2, 3 };
    u8 name[32];

    LoadStdWindowGfx(windowId, 0x21D, BG_PLTT_ID(13));
    DrawStdFrameWithCustomTileAndPalette(windowId, FALSE, 0x21D, 13);
    StringExpandPlaceholders(name, gSpeakerName);
    union TextColor saved = SaveTextColors();
    AddTextPrinterParameterized3(windowId, FONT_OWN, 0, 0, colors, TEXT_SKIP_DRAW, name);
    RestoreTextColors(saved);
    if (copyToVram == TRUE)
        CopyWindowToVram(windowId, COPYWIN_FULL);
}

void ClearNamebox(u32 windowId, bool32 copyToVram)
{
    ClearStdWindowAndFrameToTransparent(windowId, copyToVram);
}

""" + t[c:]
    t = re.sub(r"^static void WindowFunc_\w+Namebox\([^;{]*\);\n", "", t, flags=re.M)
    t = _once(t, '#include "field_name_box.h"\n', '#include "field_name_box.h"\n#include "palette.h"\n#include "text_window.h"\n', what)
    for x in ("static const u32 sNameBoxDefaultGfx[] = INCGFX_U32(\"graphics/text_window/name_box.png\", \".4bpp\");\n", "static const u32 sNameBoxPokenavGfx[] = INCGFX_U32(\"graphics/pokenav/name_box.png\", \".4bpp\");\n"):
        t = _once(t, x, "", what)
    a, c = t.index("u32 GetNameboxWidth(void)"), t.index("void DrawNamebox(")
    t = t[:a] + "u32 GetNameboxWidth(void)\n{\n    return gWindows[sNameboxWindowId].window.width;\n}\n\n" + t[c:]
    head = tree / "include/field_name_box.h"
    k = _once(head.read_text(), "void FillNamebox(void);\n", "", what)
    if not dry_run:
        f.write_text(t)
        head.write_text(k)
    return "names of speakers: the game's own window"


def _mark_colours(o: Original) -> tuple[int, ...] | None:
    """A game that loads people's colours as they come (CFRU and its like) gives the marks a set of their own, by its tag. None: the player's."""
    from . import firered_gfx as g
    from .rom import Rom, RomError
    h = o.hack
    at = 0x82624 + 0x40                                        # the start of SetIconSpriteData
    if h[at + 2:at + 4] != b"\x18\x47":
        return None
    p = (struct.unpack_from("<I", h, (at + 4) & ~3)[0] & 0x1FFFFFE)
    if h[p:p + 2] != b"\x07\xb4":
        return None
    q = p + 2
    if h[q + 1] >> 3 == 0x1E:                                 # a routine of its own that only names the set
        a, b = struct.unpack_from("<2H", h, q)
        off = ((a & 0x7FF) << 12 | (b & 0x7FF) << 1)
        q = q + 4 + (off - 0x800000 if off & 0x400000 else off) + 2
    if h[q + 1] != 0x48:
        return None
    tag = struct.unpack_from("<I", h, (q + 4 & ~3) + 4 * h[q])[0]
    rom = Rom(h)
    try:
        t = g.anchor_object_palettes(rom)
    except RomError:
        return None
    while rom.ptr_at(t) is not None and rom.u16(t + 4) >> 8 == 0x11:
        if rom.u16(t + 4) == tag:
            return struct.unpack_from("<16H", h, rom.ptr_at(t))
        t += 8
    return None


def emotes(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    """The marks over people's heads ("!", "?", "!!", X and the smile): FireRed's, with the hack's drawing, in the colours of the player."""
    f, name = tree / "src/trainer_see.c", "sGfx_Emoticons"
    if not f.exists() or name not in o.symbols:
        return None
    what, t = "marks over heads", f.read_text()
    t, n = re.subn(rf"^(static const u16 {name}\[\] = )INCGFX_U16\([^\n]*\);", rf'\1INCBIN_U16("{FOLDER}/emoticons.bin");', t, count=1, flags=re.M)
    if n != 1:
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    for fn, effect, anim in (("ExclamationMarkIcon", "EXCLAMATION_MARK_ICON", 0), ("QuestionMarkIcon", "QUESTION_MARK_ICON", 4), ("DoubleExclMarkIcon", "DOUBLE_EXCL_MARK_ICON", 1),
                             ("XIcon", "X_ICON", 2), ("SmileyFaceIcon", "SMILEY_FACE_ICON", 3)):
        ask = "if (gFieldEffectArguments[7] < 0)\n    " if fn == "QuestionMarkIcon" else ""        # (else a follower's mood)
        t = _once(t, f"u8 FldEff_{fn}(void)\n{{\n", f"u8 FldEff_{fn}(void)\n{{\n    {ask}return UpcMarkOverHead(FLDEFF_{effect}, {anim});\n\n", what)
    own = _mark_colours(o)
    colours = ("        gSprites[spriteId].oam.paletteNum = gSprites[gPlayerAvatar.spriteId].oam.paletteNum;\n" if own is None else
               "        if (IndexOfSpritePaletteTag(sUpcMarkPalette.tag) == 0xFF)\n            UpdateSpritePaletteWithWeather(LoadSpritePalette(&sUpcMarkPalette), FALSE);\n"
               "        gSprites[spriteId].oam.paletteNum = IndexOfSpritePaletteTag(sUpcMarkPalette.tag);\n")
    table = "" if own is None else ("static const u16 sUpcMarkColours[16] = { " + ", ".join(f"0x{c:04X}" for c in own) + " };\n"
                                    "static const struct SpritePalette sUpcMarkPalette = { sUpcMarkColours, 0x1B7F };\n\n")
    t = _once(t, "u8 FldEff_ExclamationMarkIcon(void)\n{\n", table + """static u8 UpcMarkOverHead(u32 effect, u32 anim)
{
    u8 spriteId = CreateSpriteAtEndUnchecked(&sSpriteTemplate_Emoticons, 0, 0, 0x53);

    if (spriteId != MAX_SPRITES)
    {
        SetIconSpriteData(&gSprites[spriteId], effect, anim);
@COLOURS@    }
    return 0;
}

u8 FldEff_ExclamationMarkIcon(void)
{
""".replace("@COLOURS@", colours), what)
    if own is not None and '#include "field_weather.h"' not in t:
        t = _once(t, '#include "global.h"\n', '#include "global.h"\n#include "field_weather.h"\n', what)
    if not dry_run:
        a = o.follow(o.symbols[name][0])
        (tree / FOLDER).mkdir(parents=True, exist_ok=True)
        (tree / FOLDER / "emoticons.bin").write_bytes(o.hack[a:a + 0x780])
        f.write_text(t)
    return "marks over people's heads: the game's own"


def item_words(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_items
    said = [s for s in (own_items.words(o, tree, dry_run), own_items.easy_chat(o, tree, dry_run)) if s]
    return "; ".join(said) or None


def shop(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_shop
    return own_shop.apply(o, tree, dry_run)


def computer(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_shop
    return own_shop.computer(tree, dry_run)


def boxes(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_shop
    return own_shop.boxes(o, tree, dry_run)


def records(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_shop
    return own_shop.records(o, tree, dry_run)


def options(o: Original, tree: Path, dry_run: bool = False) -> str | None:
    from . import own_option_menu
    return own_option_menu.apply(o, tree, dry_run)


def wanted(look: str) -> bool:
    """The game's own screens, unless only its `words` or the `expansion`'s everything was asked for."""
    return look not in ("words", "expansion")


def apply(hack: bytes, base: bytes, map_file: Path, tree: Path, dry_run: bool = False, screens: bool = True) -> list[str]:
    """The letters and list arrows in every game that keeps its own words; the menu screens too when `screens`."""
    o = Original(hack, base, map_file)
    if not o.usable() or not (Path(tree) / "src/text.c").exists():
        return ["own menus: left as the expansion's (they need the built pokefirered checkout the map came from)"]
    out = []
    for step in (fonts, arrows, message_box, bag_letters, party_options, natures, greys, cave_pictures, item_words, name_box, emotes) + ((summary, pokedex, map_sign, region_map, relearner, main_menu, shop, computer, boxes, records, options) if screens else ()):
        try:
            if said := step(o, Path(tree), dry_run):
                out.append(said)
        except (ValueError, OSError) as e:
            out.append(f"{step.__name__}: left as the expansion's ({e})")
    return out
