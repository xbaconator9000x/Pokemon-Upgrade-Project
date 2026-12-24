"""The game's own menu screens instead of the expansion's (`--look own`, or `auto` for games without the Complete FireRed Upgrade).

pokeemerald-expansion draws some screens the way Emerald did, even in its FireRed mode: the summary screen, the Pokedex and the sign with
the name of a place. A FireRed hack has FireRed's, often with pictures and words of its own. Here the original screens come back: their
source is read from the pret/pokefirered checkout the port already builds, fitted to the expansion (own_summary.py, own_pokedex.py), and
every picture, palette and text in them is taken from the hack's ROM.
"""
from __future__ import annotations

import re
import shutil
import subprocess
from pathlib import Path

from . import own_pokedex, own_summary, text
from .bag_skin import _follow
from .battle_look import lz77_length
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
        nm = shutil.which("arm-none-eabi-nm")
        if nm and self.elf.is_file():
            for line in subprocess.run([nm, str(self.elf)], capture_output=True, text=True, check=False).stdout.splitlines():
                p = line.split()
                if len(p) == 3 and 0x08000000 <= (a := int(p[0], 16)) < 0x0A000000:
                    self.symbols.setdefault(p[2], []).append(a)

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
            h = _follow(self.hack, self.base, a)
            h = o if h is None else h
            if not packed:
                return self.hack[h:h + n] if h + n <= len(self.hack) else was
            try:
                size = int.from_bytes(self.hack[h + 1:h + 4], "little")
                want = int.from_bytes(was[1:4], "little")
                m = lz77_length(self.hack, h)
                if 0 < size <= max(want, 0x4000) and m < 0x8000:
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
            w = fr[name]
        lines.append(f'static const u8 sOwn_{name}[] = _("{_esc(w)}");\n#define {name} sOwn_{name}\n')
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
    src = _fill(own_summary.convert(o.source("src/pokemon_summary_screen.c")), o, tree, "summary", "upc_own_summary_text.h", dry_run)
    if not dry_run:
        (tree / "src/upc_own_summary_screen.c").write_text(src)
        (tree / "include/upc_own_summary_screen.h").write_text(own_summary.HEADER)
        f.write_text(t)
    return "summary screen: the game's own three pages, with its pictures and words"


SIGN = """
// The game's own sign: a plain window that hangs from the top of the screen, wider when it also names the floor
static u32 UpcSignWidth(void)
{
    return gMapHeader.floorNum == 0 ? 14 : gMapHeader.floorNum == FLOOR_ROOFTOP ? 22 : 19;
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
              "AddWindowParameterized(0, 1, 0, gMapHeader.floorNum == 0 ? 14 : gMapHeader.floorNum == 127 ? 22 : 19, 2, 14, 0x107)", what)
    t = _once(t, "GEN_5) ? 24 : 40)", "GEN_5) ? 24 : 24)", what)
    t = _once(t, "if (++task->tPrintTimer > 30)", "if (++task->tPrintTimer > 1)", what)
    if t.count("ClearStdWindowAndFrame(GetMapNamePopUpWindowId(), TRUE);") != 2:
        raise ValueError(f"{what}: the expansion's source is not what this expects")
    t = t.replace("ClearStdWindowAndFrame(GetMapNamePopUpWindowId(), TRUE);", "UpcClearSign();")
    t = _once(t, "    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]", "    if (OW_POPUP_GENERATION != GEN_5)\n    {\n        UpcDrawSign(withoutPrefixPtr);\n        return;\n    }\n\n"
              "    LoadMapNamePopUpWindowBg();\n\n    mapDisplayHeader[0]", what)
    t = _once(t, "\nvoid ShowMapNamePopup(void)\n{", SIGN + "void ShowMapNamePopup(void)\n{", what)
    t = _once(t, '#include "text.h"\n', '#include "text.h"\n#include "text_window.h"\n', what)
    if not dry_run:
        f.write_text(t)
        menu.write_text(m)
    return "map name sign: the game's own window"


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


def pokedex(o: Original, tree: Path, dry_run: bool = False) -> str:
    from .export_learnsets import _maps
    from .firered import species_count
    from .rom import Rom
    rom = Rom(o.hack)
    o.species_count = species_count(rom)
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
    src = own_pokedex.convert(*(o.source(x) for x in ("src/pokedex_screen.c", "src/pokedex_area_markers.c", "src/wild_pokemon_area.c", "include/pokedex.h")))
    src = _fill(src, o, tree, "pokedex", "upc_own_pokedex_text.h", dry_run)
    if not dry_run:
        (tree / "src/upc_own_pokedex.c").write_text(src)
        (tree / "include/upc_own_pokedex.h").write_text(header)
        (tree / "src/data/upc_own_pokedex_data.h").write_text(data)
        (tree / "src/data/upc_own_pokedex_pages.h").write_text(pages)
        f.write_text(t)
        cursor.write_text(c)
        if own.exists():                  # the number on the summary screen is the same one
            s = own.read_text().replace("dexNum = SpeciesToPokedexNum(", "dexNum = UpcOwnDexNumber(")
            own.write_text(s.replace('#include "upc_own_summary_screen.h"\n', '#include "upc_own_pokedex.h"\n#include "upc_own_summary_screen.h"\n', 1))
    return "Pokedex: the game's own, with its numbers, habitats, pictures and words"


def wanted(look: str, hack: bytes) -> bool:
    """`own` always, `expansion` never, `auto` unless the hack runs on the Complete FireRed Upgrade, whose screens show more than FireRed's."""
    if look in ("own", "expansion"):
        return look == "own"
    from .export_cfru import read_battle_flags
    return not read_battle_flags(hack)


def apply(hack: bytes, base: bytes, map_file: Path, tree: Path, dry_run: bool = False) -> list[str]:
    o = Original(hack, base, map_file)
    if not o.usable():
        return ["own menus: left as the expansion's (they need the built pokefirered checkout the map came from)"]
    out = []
    for step in (summary, pokedex, map_sign):
        try:
            out.append(step(o, Path(tree), dry_run))
        except (ValueError, OSError) as e:
            out.append(f"{step.__name__}: left as the expansion's ({e})")
    return out
