"""The box beside a trainer's moves in battle. The Complete FireRed Upgrade shows the type and the kind of the move as pictures over the
PP there, where FireRed has the words "PP" and "Type/Normal". The routine that draws them is found in the hack by what it does (the type
sign at 2,3 of window 8, then a 24x15 picture at 38,3), and the places of the windows are read from the hack's own table."""

from __future__ import annotations

import re
import struct
from pathlib import Path

SIGN = struct.pack("<I", 0x08107D69)                  # BlitMenuInfoIcon, FireRed 1.0 (the engine only exists for that one)
WINDOWS = 0x248330                                    # sStandardBattleWindowTemplates there
KINDS = "graphics/battle_interface/upc_move_kinds"
CODE = '''
static const u8 sUpcMoveKinds[] = INCBIN_U8("@KINDS@.4bpp");

// the type and the kind of the move as pictures, as the game's own engine draws them
void UpcShowMoveSigns(enum Type type, enum DamageCategory category)
{
    ListMenuLoadStdPalAt(BG_PLTT_ID(6), 1);
    FillWindowPixelBuffer(B_WIN_MOVE_TYPE, PIXEL_FILL(15));
    BlitMenuInfoIcon(B_WIN_MOVE_TYPE, type + 1, 2, 3);
    BlitBitmapToWindow(B_WIN_MOVE_TYPE, sUpcMoveKinds + 24 * 8 * (category - DAMAGE_CATEGORY_PHYSICAL), 38, 3, 24, 15);
    PutWindowTilemap(B_WIN_MOVE_TYPE);
    CopyWindowToVram(B_WIN_MOVE_TYPE, COPYWIN_FULL);
}
'''


def _words(d: bytes, at: int, n: int):
    """(place of the instruction, word it loads) for every pc-relative load in n bytes of Thumb code."""
    for i in range(at, min(at + n, len(d) - 2), 2):
        h = struct.unpack_from("<H", d, i)[0]
        if h >> 11 == 9:
            w = ((i + 4) & ~3) + 4 * (h & 255)
            if w + 4 <= len(d):
                yield i, struct.unpack_from("<I", d, w)[0], w


def find(d: bytes) -> dict | None:
    """Where the hack keeps the pictures of the three kinds, and where its windows are: {"kinds": offset, "windows": {7: (x, y, w), ...}}."""
    i = d.find(SIGN)
    while i >= 0:
        for at, _, w in _words(d, max(0, (i & ~1) - 600), 600):
            before = struct.unpack_from("<8H", d, at - 16) if at >= 16 else ()
            after = struct.unpack_from("<16H", d, at)
            if w != i or not {0x2303, 0x2202, 0x2008} <= set(before) or 0x2226 not in after or 0x230F not in after:
                continue
            tiles = next((v - 0x08000000 for _, v, _ in _words(d, at + 2, 24) if 0x08000000 <= v < 0x08000000 + len(d)), None)
            if tiles is None or not any(d[tiles:tiles + 192]):
                continue
            windows = {n: struct.unpack_from("<BBBBBBH", d, WINDOWS + 8 * n) for n in (7, 8, 9)}
            if any(not (b == 0 and 21 <= x <= 29 and 55 <= y <= 57 and 1 <= wd <= 8 and h == 2) for b, x, y, wd, h, _, _ in windows.values()):
                return None
            return {"kinds": tiles, "windows": {n: v[1:4] for n, v in windows.items()}}
        i = d.find(SIGN, i + 1)
    return None


def _once(t: str, a: str, b: str) -> str:
    if t.count(a) != 1:
        raise ValueError("move signs: the expansion's source is not what this expects")
    return t.replace(a, b)


def apply(hack: bytes, tree: Path, dry_run: bool = False) -> str | None:
    tree = Path(tree)
    p = find(hack)
    if not p:
        return None
    files = {n: tree / "src" / f"{n}.c" for n in ("battle_bg", "battle_controller_player", "battle_z_move")}
    if not all(f.is_file() for f in files.values()):
        return None
    bg, con, z = (f.read_text() for f in files.values())
    if "UpcShowMoveSigns" in con:
        return None
    for name, n in (("B_WIN_PP", 7), ("B_WIN_MOVE_TYPE", 8), ("B_WIN_PP_REMAINING", 9)):
        x, y, w = p["windows"][n]

        def place(m, x=x, y=y, w=w, n=n):
            body = re.sub(r"(\.tilemapLeft = )\d+", rf"\g<1>{x}", m[0])
            body = re.sub(r"(\.tilemapTop = )\d+", rf"\g<1>{y}", body)
            body = re.sub(r"(\.width = )(\d+)", lambda q: f"{q[1]}{min(w, int(q[2]))}", body)      # never wider: its tiles are full
            return re.sub(r"(\.paletteNum = )\d+", r"\g<1>6", body) if n == 8 else body
        bg, k = re.subn(rf"\[{name}\] = \{{[^}}]*\}}", place, bg)
        if not k:
            raise ValueError("move signs: the expansion's source is not what this expects")
    end = "    end = StringCopy(txtPtr, gTypesInfo[type].name);\n\n    PrependFontIdToFit(txtPtr, end, FONT_NORMAL, WindowWidthPx(B_WIN_MOVE_TYPE) - 25);\n    BattlePutTextOnWindow(gDisplayedStringBattle, B_WIN_MOVE_TYPE);\n"
    con = _once(con, end, "    UpcShowMoveSigns(type, GetBattleMoveCategory(move));\n")
    head = "static void MoveSelectionDisplayMoveType(enum BattlerId battler)\n{\n"
    con = _once(con, head + "    u8 *txtPtr, *end;\n", CODE.replace("@KINDS@", KINDS).lstrip("\n") + "\n" + head)
    con = _once(con, "    txtPtr = StringCopy(gDisplayedStringBattle, gText_MoveInterfaceType);\n", "")
    con = _once(con, "    StringCopy(gDisplayedStringBattle, gText_MoveInterfacePP);\n    BattlePut", "    gDisplayedStringBattle[0] = EOS;\n    BattlePut")
    con = _once(con, "    txtPtr = StringCopy(gDisplayedStringBattle, gText_MoveInterfacePP);\n", "    txtPtr = gDisplayedStringBattle;\n    *txtPtr = EOS;\n")
    for inc in ("list_menu.h", "menu.h"):
        if f'#include "{inc}"' not in con:
            con = _once(con, '#include "main.h"\n', f'#include "main.h"\n#include "{inc}"\n')
    start = z.index("    u8 *txtPtr, *end;\n    enum Type zMoveType")
    stop = z.index("B_WIN_MOVE_TYPE);\n", z.index("PrependFontIdToFit(txtPtr, end", start)) + len("B_WIN_MOVE_TYPE);\n")
    z = z[:start] + "    UpcShowMoveSigns(GetBattleMoveType(zMove), GetBattleMoveCategory(zMove));\n" + z[stop:]
    z = _once(z, "static void ZMoveSelectionDisplayMoveType(enum Move zMove, enum BattlerId battler);\n",
              "static void ZMoveSelectionDisplayMoveType(enum Move zMove, enum BattlerId battler);\nvoid UpcShowMoveSigns(enum Type type, enum DamageCategory category);\n")
    if not dry_run:
        (tree / KINDS).with_suffix(".4bpp").write_bytes(hack[p["kinds"]:p["kinds"] + 3 * 192])
        for f, t in zip(files.values(), (bg, con, z)):
            f.write_text(t)
    return "battle: the type and the kind of a move are shown as pictures, as the hack has them"
