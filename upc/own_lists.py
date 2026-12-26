"""FireRed's own list menus (special ListMenu): the badges in Cerulean City, Silph Co.'s lift, the berry powder shop.

The expansion's ShowScrollableMultichoice does the same job, but its lists have Emerald's numbers: FireRed's list 1, the floors of Silph Co., is
the Glass Workshop's flutes there, and list 5 the Battle Frontier's vitamins. The game's lists go behind the expansion's own, in the hack's words."""
from __future__ import annotations

import re
from pathlib import Path

LABELS = 0x3F5BCC            # sListMenuLabels in FireRed 1.0: twelve pointers for each list
# FireRed's numbers -> entries, shown at once, left, stays open after a choice (tiles high: two for each line, which is 16 pixels in the expansion)
LISTS = {0: (9, 4, 1, True), 1: (12, 6, 1, False), 2: (4, 4, 1, False), 3: (6, 4, 1, False), 4: (4, 4, 1, True), 5: (12, 6, 16, False), 6: (3, 3, 1, False)}
_BADGES = [f"{b}BADGE" for b in ("BOULDER", "CASCADE", "THUNDER", "RAINBOW", "SOUL", "MARSH", "VOLCANO", "EARTH")]
_POWDER = [("ENERGYPOWDER", 116, "50"), ("ENERGY ROOT", 116, "80"), ("HEAL POWDER", 116, "50"), ("REVIVAL HERB", 111, "300")] \
    + [(n, 101, "1,000") for n in ("PROTEIN", "IRON", "CARBOS", "CALCIUM", "ZINC", "HP UP")] + [("PP UP", 101, "3,000")]
FIRERED = {0: _BADGES + ["EXIT"], 1: [f"{i}F" for i in range(11, 0, -1)] + ["EXIT"], 2: ["B1F", "B2F", "B4F", "EXIT"],
           3: ["5F", "4F", "3F", "2F", "1F", "EXIT"], 4: ["LINKED GAME PLAY", "DIRECT CORNER", "UNION ROOM", "QUIT"],
           5: [f"{n}{{CLEAR_TO {x}}}{{FONT_SMALL}}{p}" for n, x, p in _POWDER] + ["EXIT"], 6: ["ROOFTOP", "B1F", "EXIT"]}


def labels(rom) -> dict[int, list[str]]:
    from .own_menus import decode
    out = {}
    for n, (count, *_) in LISTS.items():
        words = []
        for i in range(count):
            o = rom.ptr_at(LABELS + 4 * (12 * n + i)) if LABELS + 0x150 < rom.size else None
            s = decode(rom.raw(o, 48)) if o and 0xFF in rom.raw(o, 48) else None
            words.append(s if s and "\n" not in s and "\\" not in s else None)
        out[n] = [w or f for w, f in zip(words, FIRERED[n])] if all(words) else FIRERED[n]
    return out


def install(rom, tree: Path) -> bool:
    h, c = Path(tree) / "include/constants/field_specials.h", Path(tree) / "src/field_specials.c"
    ht, ct = h.read_text(), c.read_text()
    if "SCROLL_MULTI_UPC_0" in ht:
        return True
    from .own_menus import _esc
    cases = names = ""
    for n, (count, shown, left, stays) in LISTS.items():
        cases += (f"    case SCROLL_MULTI_UPC_{n}:\n        task->tMaxItemsOnScreen = {shown};\n        task->tNumItems = {count};\n"
                  f"        task->tLeft = {left};\n        task->tTop = 1;\n        task->tHeight = {2 * shown};\n        task->tKeepOpenAfterSelect = {str(stays).upper()};\n"
                  + ("        task->tScrollOffset = sElevatorScroll;\n        task->tSelectedRow = sElevatorCursorPos;\n" if n == 1 else "")
                  + "        task->tTaskId = taskId;\n        break;\n")
        names += f"    [SCROLL_MULTI_UPC_{n}] =\n    {{\n" + "".join(f'        COMPOUND_STRING("{_esc(w)}"),\n' for w in labels(rom)[n]) + "    },\n"
    for a, b in ((r"^    case SCROLL_MULTI_SILPHCO_FLOORS:\n", cases), (r"^    \[SCROLL_MULTI_SILPHCO_FLOORS\] =\n", names)):
        ct, k = re.subn(a, lambda m: b + m[0], ct, count=1, flags=re.M)
        if not k:
            return False
    # the list is the one the menu was opened with, and one that opens further down has its arrows right from the start
    ct, k = re.subn(r"sScrollableMultichoiceOptions\[gSpecialVar_0x8004\]\[i\]", "sScrollableMultichoiceOptions[task->tScrollMultiId][i]", ct)
    ct, j = re.subn(r"(static void Task_ShowScrollableMultichoice\(u8 taskId\)\n\{.*?gScrollableMultichoice_ScrollOffset = )0;", r"\1task->tScrollOffset;", ct, count=1, flags=re.S)
    ht, i = re.subn(r"(    SCROLL_MULTI_SILPHCO_FLOORS,\n)", r"\1    SCROLL_MULTI_UPC_0,      // FireRed's own lists, by FireRed's numbers\n" + "".join(f"    SCROLL_MULTI_UPC_{n},\n" for n in range(1, len(LISTS))), ht, count=1)
    if not (i and j and k):
        return False
    h.write_text(ht)
    c.write_text(ct)
    return True
