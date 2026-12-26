"""Re-break text so it fits the window that shows it.

A hack's text is line-broken for its own game's windows and font. In the expansion the same text can land in a narrower
window (FireRed's item descriptions in the Emerald-style bag: FireRed's description bar is the screen's width, the bag's
box is 14 tiles), so lines run past the edge and are cut off. Lines are measured with the tree's own font widths and
charmap, and only text with a line that does not fit is re-broken.
"""
from __future__ import annotations

import re
from pathlib import Path

BAG_DESCRIPTION_WIDTH = 14 * 8 - 3   # WIN_DESCRIPTION is 14 tiles; the bag prints at x = 3
BAG_DESCRIPTION_LINES = 3


def load_metrics(tree: Path) -> tuple[dict[str, int], list[int]]:
    """(character -> glyph byte, FONT_NORMAL Latin glyph widths) from the tree."""
    cmap: dict[str, int] = {}
    for line in (Path(tree) / "charmap.txt").read_text(encoding="utf-8").splitlines():
        m = re.match(r"^'(.)'\s*=\s*([0-9A-Fa-f]{2})\s*$", line)
        if m:
            cmap.setdefault(m[1], int(m[2], 16))
    t = (Path(tree) / "src/fonts.c").read_text()
    m = re.search(r"gFontNormalLatinGlyphWidths\[\]\s*=\s*\{(.*?)\};", t, re.S)
    widths = [int(x) for x in re.findall(r"\d+", m[1])] if m else []
    return cmap, widths


def text_width(s: str, cmap: dict[str, int], widths: list[int]) -> int:
    w = 0
    for ch in s:
        b = cmap.get(ch)
        w += widths[b] if b is not None and b < len(widths) else 6
    return w


def wrap(text: str, maxw: int, cmap: dict[str, int], widths: list[int]) -> list[str]:
    """Greedy word wrap of `text` (its own line breaks are treated as spaces). A single word wider than the box
    stays on its own line."""
    words = text.split()
    lines: list[str] = []
    cur = ""
    for wd in words:
        trial = wd if not cur else cur + " " + wd
        if cur and text_width(trial, cmap, widths) > maxw:
            lines.append(cur)
            cur = wd
        else:
            cur = trial
    if cur:
        lines.append(cur)
    return lines


_DESC = re.compile(r'(\.description\s*=\s*COMPOUND_STRING\()((?:\s*"(?:[^"\\]|\\.)*")+)(\s*\))')
_LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')


def reflow_item_descriptions(tree: Path, dry_run: bool = False, maxw: int = BAG_DESCRIPTION_WIDTH,
                             max_lines: int = BAG_DESCRIPTION_LINES) -> dict:
    """Re-break every item description with a line wider than the bag's description box, or more lines than it shows
    (FireRed's TM Case has narrow lines and more of them). Returns
    {"reflowed": n, "too_long": [first words of descriptions that need more than max_lines lines]}."""
    tree = Path(tree)
    f = tree / "src/data/items.h"
    rep: dict = {"reflowed": 0, "too_long": []}
    if not f.exists() or not (tree / "charmap.txt").exists():
        return rep
    cmap, widths = load_metrics(tree)
    if not widths:
        return rep
    src = f.read_text()

    def fix(m: re.Match) -> str:
        text = "".join(_LIT.findall(m.group(2)))
        if "{" in text or "\\l" in text or "\\p" in text:
            return m.group(0)   # placeholders and paging: widths unknown, left as written
        lines = text.split("\\n")
        if len(lines) <= max_lines and all(text_width(x, cmap, widths) <= maxw for x in lines):
            return m.group(0)
        new = wrap(text.replace("\\n", " "), maxw, cmap, widths)
        if len(new) > max_lines:
            rep["too_long"].append(" ".join(new)[:40])
        rep["reflowed"] += 1
        indent = "\n            "
        body = indent + indent.join(f'"{x}\\n"' if i < len(new) - 1 else f'"{x}"' for i, x in enumerate(new))
        return m.group(1) + body + m.group(3)

    out = _DESC.sub(fix, src)
    if out != src and not dry_run:
        f.write_text(out)
    return rep
