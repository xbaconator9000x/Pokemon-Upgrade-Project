"""How people talk: the hack's message box, window frames and prompt arrow, and FireRed's speaker colours.

The expansion's FRLG mode draws every message in Emerald's green box and in grey. FireRed's box has another shape (two columns of border on
each side, and 26 tiles of text instead of 27) and hacks redraw it; and FireRed prints men in blue and women in red, by a table from the
speaker's sprite, unless a script says otherwise (`textcolor`, see resolve.resolve_npc_text_colour).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .bag_skin import _follow
from .export_tilesets import tiles_to_png

ART, PALETTES, COLOUR = "gMenuMessageWindow_Gfx", "gTextWindowPalettes", "GetColorFromTextColorTable"
TILES = 14                     # the box uses tiles 0 to 13; the expansion loads as many

# rows of the frame: (row, tiles of the two left columns, the edge between them or None, tiles of the two right columns, upside down)
ROWS = ((0, (0, 1), 2, (3, 4), 0), (1, (5, 6), None, (8, 9), 0), (2, (10, 11), None, (12, 13), 0), (3, (10, 11), None, (12, 13), 1),
        (4, (5, 6), None, (8, 9), 1), (5, (0, 1), 2, (3, 4), 1))


def _symbol(map_text: str, name: str) -> int | None:
    m = re.search(rf"^\s+0x0*([0-9a-f]+)\s+{name}\s*$", map_text, re.M)
    return int(m[1], 16) if m else None


def _frame(call, rows=ROWS) -> str:
    out = []
    for y, left, mid, right, flip in rows:
        t = (lambda n: f"BG_TILE_V_FLIP({n})") if flip else str
        out += [call(t(left[0]), -2, y, "1"), call(t(left[1]), -1, y, "1")]
        if mid is not None:
            out.append(call(t(mid), 0, y, "width"))
        out += [call(t(right[0]), "width", y, "1"), call(t(right[1]), "width + 1", y, "1")]
    return "".join(f"    {s}\n" for s in out)


def _in_menu(tile: str, x, y: int, w: str) -> str:
    left = f"left + {x}" if isinstance(x, str) else f"left - {-x}" if x else "left"
    return f"FillMenuTilemapBufferRect(bg, {tile}, {left}, top {'-' if not y else '+'} {abs(y - 1)}, {w}, 1);"


def _in_battle(tile: str, x, y: int, w: str) -> str:
    n = f"BG_TILE_V_FLIP(0x30 + {tile[15:-1]})" if "FLIP" in tile else f"0x30 + {tile}"
    return f"FillBgTilemapBufferRect(0, {n}, {f'2 + {x}' if isinstance(x, str) else 2 + x}, {14 + y}, {w}, 1, 7);"


def _body(t: str, head: str, body: str) -> str | None:
    """Replace the body of the function whose first line is `head`."""
    i = t.find(head + "\n{\n")
    j = t.find("\n}\n", i)
    return None if i < 0 or j < 0 else t[:i] + head + "\n{\n" + body + t[j + 1:]


def message_box(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    tree = Path(tree)
    art, pals = _symbol(map_text, ART), _symbol(map_text, PALETTES)
    png, menu, oak = tree / "graphics/text_window/message_box.png", tree / "src/menu.c", tree / "src/battle_controller_oak_old_man.c"
    if art is None or pals is None or not (png.exists() and menu.exists()):
        return []
    a, p = _follow(hack, base, art), _follow(hack, base, pals)
    tiles = hack[a:a + 32 * TILES] if a is not None else b""
    if len(tiles) != 32 * TILES or p is None or not any(tiles):
        return ["message box: not found in the ROM, left as the expansion's"]
    args = "(u8 bg, u8 left, u8 top, u8 width, u8 height, u8 paletteNum)"
    t = _body(menu.read_text(), "static void WindowFunc_DrawDialogueFrame" + args, _frame(_in_menu))
    t = t and _body(t, "static void WindowFunc_RedrawDialogueFrame" + args, _frame(_in_menu, ROWS[:1]))
    if t is None:
        return ["message box: the expansion's code is not in the expected shape, left alone"]
    changed = {menu: t}
    if oak.exists():
        o = _body(oak.read_text(), "void BtlCtrl_DrawVoiceoverMessageFrame(void)", "    u8 width = 26;\n\n" + _frame(_in_battle))
        if o:
            changed[oak] = o
    # the text itself is 26 tiles wide: Emerald's 27th column is where this frame's right side starts
    wide = re.compile(r"(\.tilemapLeft = 2,\s*\.tilemapTop = 15,\s*\.width = )27(,\s*\.height = 4,)")
    for f in (tree / "src").glob("*.c"):
        s = changed.get(f) or f.read_text(errors="surrogateescape")
        n = wide.sub(r"\g<1>26\2", s)
        if n != s or f in changed:
            changed[f] = n
    if not dry_run:
        png.write_bytes(tiles_to_png(tiles, hack[p:p + 32], 7))
        for f, s in changed.items():
            f.write_text(s, errors="surrogateescape")
    return ["message box: the hack's own frame, in FireRed's shape"]


def window_frames(hack: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    """The ten frames of the OPTIONS menu (start menu, choices, portraits), asked of the routine that hands them out."""
    from .tileset_anims import Cpu, Lost
    d, at = Path(tree) / "graphics/text_window", _symbol(map_text, "GetUserWindowGraphics")
    if at is None or not (d / "1.png").exists():
        return []
    got = {}
    try:
        for i in range(10):
            cpu = Cpu(hack)
            r = cpu.call(at, i)
            tiles, pal = cpu.rd(r, 4) - 0x08000000, cpu.rd(r + 4, 4) - 0x08000000
            if not (0 < tiles <= len(hack) - 288 and 0 < pal <= len(hack) - 32):
                return ["window frames: not found in the ROM, left as the expansion's"]
            got[i + 1] = tiles_to_png(hack[tiles:tiles + 288], hack[pal:pal + 32], 3)
    except Lost:
        return ["window frames: the hack's routine could not be followed, left as the expansion's"]
    if not dry_run:
        for i, png in got.items():
            (d / f"{i}.png").write_bytes(png)
    return ["window frames: the hack's own, all ten"]


def prompt_arrow(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    """The arrow at the end of a page: 10 by 12 dots in FireRed, each step of its bounce drawn, where Emerald slides one of 8 by 16."""
    f, png, at = Path(tree) / "src/text.c", Path(tree) / "graphics/fonts/down_arrow.png", _symbol(map_text, "TextPrinterDrawDownArrow")
    if at is None or not (f.exists() and png.exists()):
        return []
    at -= 0x08000000
    where = next((o for o in range((at + 3) & ~3, at + 0x100, 4) if 0x081E0000 <= int.from_bytes(base[o:o + 4], "little") < 0x08F00000
                  and not int.from_bytes(base[o:o + 4], "little") & 3), None)
    art = int.from_bytes(hack[where:where + 4], "little") - 0x08000000 if where else -1
    t = f.read_text()
    n = t.replace("sDownArrowYCoords[] = { 0, 1, 2, 1 };", "sDownArrowYCoords[] = { 0, 16, 32, 16 }; // UPC: FireRed's sheet", 1)
    n = n.replace("arrowTiles = sDarkDownArrowTiles;", "arrowTiles = &sDownArrowTiles[256];")
    n, a = re.subn(r"(printerTemplate\.currentX,\s*textPrinter->printerTemplate\.currentY,\s*)8,(\s*)16\);", r"\g<1>10,\g<2>12);", n)
    n, b = re.subn(r"arrowTiles,\s*0,\s*(sDownArrowYCoords\[textPrinter->downArrowYPosIdx\]),\s*8,\s*16,", r"arrowTiles,\n                \1,\n                0,\n                128,\n                16,", n)
    n, c = re.subn(r"arrowTiles, 0, (sDownArrowYCoords\[\*yCoordIndex & 3\]), 8, 16, x, y - 2, 8, 16\)", r"arrowTiles, \1, 0, 128, 16, x, y - 2, 10, 12)", n)
    n, d = re.subn(r"\(bgColor << 4\) \| bgColor, x, y, 0x8, 0x10\)", "(bgColor << 4) | bgColor, x, y, 10, 12)", n)
    if not 0 < art <= len(hack) - 1024 or (a, b, c, d) != (3, 1, 1, 1) or "FireRed's sheet" not in n:
        return ["prompt arrow: not in the expected shape, left as the expansion's"]
    if not dry_run:
        png.write_bytes(tiles_to_png(hack[art:art + 1024], None, 16))
        f.write_text(n.replace("static const u8 sDarkDownArrowTiles[]", "static const u8 UNUSED sDarkDownArrowTiles[]", 1))
    return ["prompt arrow: the hack's own"]


def colours(hack: bytes, routine: int) -> dict[int, int]:
    """Sprite number -> 0 (blue) or 1 (red), asked of the hack's own routine."""
    from .tileset_anims import Cpu, Lost
    out = {}
    for i in range(256):
        try:
            c = Cpu(hack).call(routine, i)
        except Lost:
            return {}
        if c in (0, 1):
            out[i] = c
    return out


def speaker_colours(hack: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    tree = Path(tree)
    f, h = tree / "src/field_message_box.c", tree / "include/constants/event_objects.h"
    at = _symbol(map_text, COLOUR)
    if at is None or not (f.exists() and h.exists()):
        return []
    t, known = f.read_text(), set(re.findall(r"\bOBJ_EVENT_GFX_\w+", h.read_text()))
    old = "    if (gUpcTextColor == 1 || gUpcTextColor == 2)\n"
    if old not in t:
        return []
    names = json.loads((Path(__file__).parent / "data/frlg_maps.json").read_text())["gfx"]
    rows = []
    for i, c in colours(hack, at).items():
        for n in (names.get(str(i)), f"OBJ_EVENT_GFX_UPC_{i}"):
            if n in known and "_VAR_" not in n:         # not the slots whose look a script picks
                rows.append(f"    [{n}] = {c + 1},\n")
    if not rows:
        return []
    t = t.replace(old, "    u32 colour = gUpcTextColor <= 4 ? gUpcTextColor : 0;\n\n    if (colour == 0 && gSelectedObjectEvent != 0)\n"
                       "        colour = UpcSpeakerColour(gObjectEvents[gSelectedObjectEvent].graphicsId);\n"
                       "    if (colour == 1 || colour == 2)\n", 1).replace("gUpcTextColor == 1 ? TEXT_COLOR_BLUE", "colour == 1 ? TEXT_COLOR_BLUE", 1)
    fn = ("static const u8 sUpcSpeakerColours[NUM_OBJ_EVENT_GFX] = // upc: men blue, women red, from the hack's table\n{\n" + "".join(dict.fromkeys(rows)) + "};\n\n"
          "static u32 UpcSpeakerColour(u32 gfx)\n{\n    if (gfx >= OBJ_EVENT_GFX_VARS && gfx "
          + ("<= OBJ_EVENT_GFX_UPC_VAR_F" if "OBJ_EVENT_GFX_UPC_VAR_F" in known else "< OBJ_EVENT_GFX_VARS + 16") + ")\n"
          "        gfx = VarGetObjectEventGraphicsId(gfx - OBJ_EVENT_GFX_VARS);\n    return gfx < NUM_OBJ_EVENT_GFX ? sUpcSpeakerColours[gfx] : 0;\n}\n\n")
    k = t.index("static void UpcAddNpcText(")
    t = t[:k] + fn + t[k:]
    for inc in ("event_object_movement.h", "event_data.h", "field_control_avatar.h", "constants/event_objects.h"):
        if f'#include "{inc}"' not in t:
            t = t.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
    if not dry_run:
        f.write_text(t)
    return [f"speaker text colour: {len(set(rows))} sprites speak in blue or red, from the hack's table"]


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    return (message_box(hack, base, map_text, tree, dry_run) + window_frames(hack, map_text, tree, dry_run)
            + prompt_arrow(hack, base, map_text, tree, dry_run) + speaker_colours(hack, map_text, tree, dry_run))
