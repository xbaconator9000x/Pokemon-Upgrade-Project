"""The team screen's slots where the hack put them: a hack can lay the six out as two columns of three (Odyssey) by changing the original's
tables of places and sizes and a few numbers in its code. Emerald's and FireRed's screens are the same program, so the tables go over as they are."""
from __future__ import annotations

import re
import struct
from pathlib import Path

LAYOUTS = ("PARTY_LAYOUT_SINGLE", "PARTY_LAYOUT_DOUBLE", "PARTY_LAYOUT_MULTI", "PARTY_LAYOUT_MULTI_SHOWCASE")
WINDOWS = ("sSinglePartyMenuWindowTemplate", "sDoublePartyMenuWindowTemplate", "sMultiPartyMenuWindowTemplate", "sShowcaseMultiPartyMenuWindowTemplate")


def _at(o, name: str) -> int:
    return o.symbols[name][0] - 0x08000000


def find(o) -> dict | None:
    """The slots' places when every slot is of the one kind and they stand in two equal columns; None when the hack left the screen's layout alone."""
    need = ("sPartyBoxInfoRects", "sPartyMenuSpriteCoords", *WINDOWS)
    if any(n not in o.symbols for n in need):
        return None
    win = [[struct.unpack_from("<6BH", o.hack, o.follow(o.symbols[n][0]) + 8 * i) for i in range(6)] for n in WINDOWS]
    if len({w[3:5] for w in win[0]}) != 1 or len({w[1] for w in win[0]}) != 2 or win[0][0][1] == win[0][1][1]:
        return None
    w, h = win[0][0][3:5]
    word = lambda a: int.from_bytes(o.hack[a:a + 4], "little") - 0x08000000
    maps = {"slot_wide": word(0x1213E4), "slot_wide_no_hp": word(0x121400), "slot_wide_empty": word(0x121428)}
    if o.hack[0x1213C8] != w or o.hack[0x1213CA] != h or any(not 0 < a < len(o.hack) - w * h for a in maps.values()):
        return None
    rects = _at(o, "sPartyBoxInfoRects") + 32
    coords = _at(o, "sPartyMenuSpriteCoords")
    return {"windows": win, "size": (w, h), "maps": {n: o.hack[a:a + w * h] for n, a in maps.items()}, "rects": list(o.hack[rects + 4:rects + 32]),
            "coords": [[list(o.hack[coords + 48 * k + 8 * i:coords + 48 * k + 8 * i + 8]) for i in range(6)] for k in range(4)]}


NAV = """static void UpdatePartySelectionSingleLayout(s8 *slotPtr, s8 movementDir)
{
    // UPC: two columns of three. PARTY_SIZE + 1 is Cancel, PARTY_SIZE is Confirm
    enum BattleTrainer partyTrainer = (gPartyMenu.layout == PARTY_LAYOUT_MULTI_FULL_PARTNER) ? B_TRAINER_PARTNER : B_TRAINER_PLAYER;
    s32 count = gPartiesCount[partyTrainer];
    s32 slot = *slotPtr;
    s32 after = sPartyMenuInternal->chooseHalf ? PARTY_SIZE : PARTY_SIZE + 1;
    s32 step = (movementDir == MENU_DIR_UP || movementDir == MENU_DIR_DOWN) ? 2 : 1;

    if (movementDir == MENU_DIR_UP || movementDir == MENU_DIR_LEFT)
    {
        if (slot == PARTY_SIZE + 1)
            slot = sPartyMenuInternal->chooseHalf ? PARTY_SIZE : count - 1;
        else if (slot == PARTY_SIZE)
            slot = count - 1;
        else
            slot = slot < step ? PARTY_SIZE + 1 : slot - step;
    }
    else
    {
        if (slot == PARTY_SIZE + 1)
            slot = 0;
        else if (slot == PARTY_SIZE)
            slot = PARTY_SIZE + 1;
        else
            slot = slot + step < count ? slot + step : after;
    }
    *slotPtr = slot;
}
"""


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    tree = Path(tree)
    code, data, g = tree / "src/party_menu.c", tree / "src/data/party_menu.h", find(o)
    if g is None or not code.exists() or not data.exists():
        return None
    c, d, (w, h) = code.read_text(), data.read_text(), g["size"]
    if "UPC: two columns of three" in c:
        return None

    def once(t: str, pattern: str, new, times: int = 1) -> str:
        t, n = re.subn(pattern, new, t, flags=re.S | re.M)
        if n != times:
            raise ValueError("team screen: the expansion's source is not what this expects")
        return t
    # places
    r = g["rects"]
    body = "             " + "".join(", ".join(map(str, r[4 * i:4 * i + 4])) + ",\n             " for i in range(6)).rstrip()
    d = once(d, r"(        BlitBitmapToPartyWindow_RightColumn,\n        \{\n).*?\n        \},\n        \d+, \d+, \d+, \d+", lambda m: f"{m[1]}{body}\n        }},\n        {', '.join(map(str, r[24:28]))}")
    for k, name in enumerate(LAYOUTS):
        rows = "".join("        {" + ", ".join(map(str, x)) + "},\n" for x in g["coords"][k])
        d = once(d, r"(    \[" + name + r"\] =\n    \{\n).*?(^    \},?\n)", lambda m: m[1] + rows + m[2])
    for name, slots in zip(WINDOWS, g["windows"]):
        rows = "".join(f"    {{\n        .bg = {b},\n        .tilemapLeft = {x},\n        .tilemapTop = {y},\n        .width = {ww},\n        .height = {hh},\n        .paletteNum = {p},\n        .baseBlock = 0x{t:X},\n    }},\n"
                       for b, x, y, ww, hh, p, t in slots)
        head = re.search(r"static const struct WindowTemplate " + name + r"\[\] =\n\{\n", d)
        if not head:
            raise ValueError("team screen: the expansion's source is not what this expects")
        at = head.end()
        for _ in range(6):
            at = d.index("\n    }", at) + len("\n    }")
            at = d.index("\n", at) + 1
        d = d[:head.end()] + rows + d[at:]
    # sizes: every slot is one kind
    c = once(c, r"(static void BlitBitmapToPartyWindow_RightColumn\(u8 windowId, [^\n]*\n\{\n.*?)width = 18;(\n +)height = 3;(.*?)_Wide, 18,(.*?)_WideNoHP, 18,", rf"\g<1>width = {w};\g<2>height = {h};\g<3>_Wide, {w},\g<4>_WideNoHP, {w},")
    c = once(c, r"sSlotTilemap_WideEmpty, 18, 0, 0, 18, 3\)", f"sSlotTilemap_WideEmpty, {w}, 0, 0, {w}, {h})")
    c = once(c, r"    // The first party mon goes in the left column\n.*?(^\}\n)", r"\1")
    c = once(c, r"tSlot([12])Width == 10", r"tSlot\1Left < 8", 2)
    c = once(c, r"\(menuBox->infoRects->dimensions\[(5|9|13)\] >> 3\) \+ 1, menuBox->infoRects->dimensions\[(\d+)\] >> 3, menuBox->infoRects->dimensions\[\d+\] >> 3",
             r"menuBox->infoRects->dimensions[\1] >> 3, menuBox->infoRects->dimensions[\2] >> 3, 2", len(re.findall(r"\(menuBox->infoRects->dimensions\[(?:5|9|13)\] >> 3\) \+ 1, menuBox", c)))
    c = once(c, r"^static void UpdatePartySelectionSingleLayout\(s8 \*slotPtr, s8 movementDir\)\n\{\n.*?^\}\n", lambda m: NAV)
    c = once(c, r"^    if \(layout == PARTY_LAYOUT_SINGLE\n", "    if (layout == PARTY_LAYOUT_SINGLE\n     || layout == PARTY_LAYOUT_DOUBLE\n")
    if not dry_run:
        code.write_text(c)
        data.write_text(d)
        (tree / "graphics/party_menu").mkdir(parents=True, exist_ok=True)
        for n, raw in g["maps"].items():
            (tree / f"graphics/party_menu/{n}.bin").write_bytes(raw)
    return f"team screen: the hack's own places, {w // 1}x{h} tiles to a slot in two columns"
