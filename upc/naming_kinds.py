"""Kinds of naming screen a hack added after FireRed's five ("Enter a Number", "Enter a Phrase"): title, length, first page and icon."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .text import decode

LITERAL, FIRERED = 0x9DB58, 0x083E248C       # NamingScreen_Init's table; the original
ICONS = {0: 0, 1: 1, 2: 2, 3: 3, 4: 6}       # FireRed's icon routines in the expansion's list


def kinds(rom: bytes) -> list[dict]:
    table = struct.unpack_from("<I", rom, LITERAL)[0]
    out: list[dict] = []
    if table == FIRERED or not 0x08000000 <= table < 0x08000000 + len(rom) - 64:
        return out
    for i in range(5, 21):
        p = struct.unpack_from("<I", rom, table - 0x08000000 + 4 * i)[0]
        if p & 3 or not 0x08000000 < p < 0x08000000 + len(rom) - 12:
            break
        old, most, icon, gender, page, _, _, title = struct.unpack_from("<8BI", rom, p - 0x08000000)[:6] + (0, struct.unpack_from("<I", rom, p - 0x08000000 + 8)[0])
        if old > 1 or not 0 < most <= 15 or icon not in ICONS or gender > 1 or page > 2 or not 0x08000000 < title < 0x08000000 + len(rom):
            break
        if i == 5:          # the public engine's number screen opens with the digits
            page = 0
        out.append({"old": old, "most": most, "icon": ICONS[icon], "gender": gender, "page": page, "title": decode(rom[title - 0x08000000:rom.index(b"\xff", title - 0x08000000)])})
    return out


def apply(rom: bytes, tree: Path) -> dict:
    found = kinds(rom)
    c, h = Path(tree) / "src/naming_screen.c", Path(tree) / "include/naming_screen.h"
    if not found or not c.exists() or "UPC_NAMING_KINDS" in h.read_text():
        return {"kinds": 0}
    n, t = len(found), c.read_text()
    names = [f"sUpcNamingTemplate{i}" for i in range(n)]
    made = "".join(f"static const struct NamingScreenTemplate {names[i]} =\n{{\n    .copyExistingString = {k['old']},\n    .maxChars = {k['most']},\n"
                   f"    .iconFunction = {k['icon']},\n    .addGenderIcon = {k['gender']},\n    .initialPage = {k['page']},\n    .unused = 35,\n"
                   f"    .title = COMPOUND_STRING(\"{k['title']}\"),\n}};\n\n" for i, k in enumerate(found))
    head = "static const struct NamingScreenTemplate *const sNamingScreenTemplates[] =\n"
    a, n1 = re.subn(r"^    \[NAMING_SCREEN_RIVAL\]( +)= &sRivalNamingScreenTemplate,\n", lambda m: m[0] + "".join(
        f"    [NAMING_SCREEN_RIVAL + {i + 1}] = &{x},\n" for i, x in enumerate(names)), t.replace(head, made + head), flags=re.M)
    b, n2 = re.subn(r"^    \[NAMING_SCREEN_RIVAL\]( +)= DrawNormalTextEntryBox,?\n", lambda m: f"    [NAMING_SCREEN_RIVAL ... NAMING_SCREEN_RIVAL + {n}] = DrawNormalTextEntryBox,\n", a, flags=re.M)
    b, n3 = re.subn(r"    sNamingScreen->currentPage = KBPAGE_LETTERS_UPPER;\n(    DrawBgTilemap\(2, )gNamingScreenKeyboardLower_Tilemap\);\n(    DrawBgTilemap\(1, )gNamingScreenKeyboardUpper_Tilemap\);\n"
                    r"(    PrintKeyboardKeys\(sNamingScreen->windows\[WIN_KB_PAGE_2\], )KEYBOARD_LETTERS_LOWER\);\n(    PrintKeyboardKeys\(sNamingScreen->windows\[WIN_KB_PAGE_1\], )KEYBOARD_LETTERS_UPPER\);\n",
                    lambda m: f"""    bool32 digits = sNamingScreen->template->initialPage == KBPAGE_SYMBOLS; // the hack's number screen

    sNamingScreen->currentPage = sNamingScreen->template->initialPage;
{m[1]}digits ? gNamingScreenKeyboardUpper_Tilemap : gNamingScreenKeyboardLower_Tilemap);
{m[2]}digits ? gNamingScreenKeyboardSymbols_Tilemap : gNamingScreenKeyboardUpper_Tilemap);
{m[3]}digits ? KEYBOARD_LETTERS_UPPER : KEYBOARD_LETTERS_LOWER);
{m[4]}digits ? KEYBOARD_SYMBOLS : KEYBOARD_LETTERS_UPPER);
""", b)
    if n1 != 1 or n2 != 1 or n3 != 1:
        return {"kinds": 0, "failed": "naming_screen.c looks different"}
    c.write_text(b)
    h.write_text(h.read_text().replace("extern void BattleMainCB2", f"#define UPC_NAMING_KINDS {n} // the hack's own, after NAMING_SCREEN_RIVAL\n\nextern void BattleMainCB2", 1))
    return {"kinds": n, "titles": [k["title"] for k in found]}
