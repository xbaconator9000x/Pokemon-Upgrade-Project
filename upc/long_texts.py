"""Texts too long for the engine's message buffer.

A message is copied to gStringVar4 before it is printed, and that holds 1,000 bytes. FireRed never checks, and a hack's credits sign of
3,400 letters writes over whatever follows. In FireRed that happens to be harmless; in the port it was the start of a crash (Ghost Grey).
Such a text is cut at its page breaks and shown as several messages, which look the same to the player.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOM = 900                  # leaves some for names put in while it runs
LABEL = re.compile(r"^(\w+)(::?)\n((?:\t\.string \".*\"\n)+)", re.M)
FIRST = {"MSGBOX_NPC": ["\tlock", "\tfaceplayer"], "MSGBOX_SIGN": ["\tlockall"]}      # what the box type does before its message


def length(line: str) -> int:
    s = re.search(r'\.string "(.*)"', line)[1]
    s = re.sub(r"\{(PLAYER|RIVAL|STR_VAR_\d)\}", "#" * 10, s)
    s = re.sub(r"\{([^}]*)\}", lambda m: "#" * (2 + m[1].count(" ")), s)
    return len(re.sub(r"\\.", "#", s))


def cut(lines: list[str]) -> list[list[str]] | None:
    """The lines in parts that fit, each ending with a page break; None when one page alone is too long."""
    pages, page = [], []
    for x in lines:
        page.append(x)
        if x.rstrip().endswith('\\p"'):
            pages.append(page)
            page = []
    if page:
        pages.append(page)
    whole, pages = pages, []
    for p in whole:             # a page that scrolls on and on is cut where it scrolls
        while sum(map(length, p)) > ROOM:
            n = size = 0
            for i, x in enumerate(p):
                size += length(x)
                if size > ROOM:
                    break
                n = i + 1 if x.rstrip().endswith('\\l"') else n
            if not n:
                return None
            pages.append([*p[:n - 1], re.sub(r'\\l"\s*$', r'\\p"', p[n - 1])])
            p = p[n:]
        pages.append(p)
    parts, size = [[]], 0
    for p in pages:
        n = sum(map(length, p))
        if size + n > ROOM:
            parts.append([])
            size = 0
        parts[-1] += p
        size += n
    return parts


def apply(tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    files = [*sorted((tree / "data/maps").glob("*/scripts.inc")), *sorted((tree / "data/scripts").glob("*.inc"))]
    texts = {f: f.read_text(errors="replace") for f in files}
    rep: dict = {"split": [], "left": []}
    parts: dict[str, int] = {}
    for f, t in texts.items():
        def one(m):
            lines = m[3].splitlines()
            if sum(map(length, lines)) <= ROOM + 80:
                return m[0]
            p = cut(lines)
            if not p or len(p) < 2:
                rep["left"].append(m[1])
                return m[0]
            parts[m[1]] = len(p)
            out = []
            for k, chunk in enumerate(p):       # the last part keeps the label, for the box type it is shown with
                last = k == len(p) - 1
                body = "\n".join(chunk) if last else "\n".join(chunk)[:-1] + '$"'
                out.append((f"{m[1]}{m[2]}" if last else f"{m[1]}_Page{k + 1}{m[2]}") + "\n" + body + "\n")
            return "\n".join(out)
        texts[f] = LABEL.sub(one, t)
    if parts:
        names = "|".join(sorted(map(re.escape, parts), key=len, reverse=True))
        use = re.compile(rf"^((?:\tsetspeaker \w+\n)?)\t(msgbox|message) ({names})(?:, (\w+))?[ \t]*\n", re.M)
        used = set()

        def show(m):
            used.add(m[3])
            before = FIRST.get(m[4] or "", []) if m[2] == "msgbox" else []
            out = "".join(x + "\n" for x in before)
            for k in range(1, parts[m[3]]):
                out += f"{m[1]}\tmessage {m[3]}_Page{k}\n\twaitmessage\n"
            return out + m[0]
        for f, t in texts.items():
            texts[f] = use.sub(show, t)
        rep["split"] = sorted(used)
        rep["not_shown_by_a_message"] = sorted(set(parts) - used)
        # the first pages of a shared text are reached from other files
        for f, t in texts.items():
            texts[f] = re.sub(r"^(\w+_Page\d+):\n", r"\1::\n", t, flags=re.M)
    if not dry_run:
        for f in files:
            if texts[f] != f.read_text(errors="replace"):
                f.write_text(texts[f])
    return rep
