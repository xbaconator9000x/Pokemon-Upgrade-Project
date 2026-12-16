"""Third resolver: text the hack changed in place.

A hack that translates or rewrites the game's own wording (the save prompt, the main menu, battle messages) overwrites the
string where the original has it. The decomp's linker map names those strings (gText_..., sText_...), and the expansion keeps
many of them under the same name, so the change can be followed without guessing: the string is at the same offset in the
vanilla ROM and the hack, and the expansion declares a string of the same name.

A string is only rewritten when the expansion's current text is the original FireRed text. A name the expansion reuses for
different wording is left alone, so this never overwrites text the expansion wrote itself.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import codediff, text

_SYM = re.compile(r"^\s+0x0*([0-9a-f]{8})\s+((?:gText|sText)_\w+|g\w+_Text_\w+)\s*$", re.M)
_MAX = 400


def string_symbols(map_text: str) -> list[tuple[int, str]]:
    out = []
    for m in _SYM.finditer(map_text):
        a = int(m.group(1), 16)
        if 0x08000000 <= a < 0x0A000000:
            out.append((a - 0x08000000, m.group(2)))
    return sorted(out)


def _bytes_at(rom: bytes, off: int) -> bytes | None:
    end = rom.find(b"\xff", off, off + _MAX)
    return rom[off:end + 1] if end > off else None


def _moved(base: bytes, hack: bytes, off: int) -> bytes | None:
    """Where the hack put a string it moved: the references to the old address, read from the same places in the hack."""
    want = (0x08000000 + off).to_bytes(4, "little")
    seen: set[bytes] = set()
    i = base.find(want)
    while i >= 0:
        if i % 4 == 0 and hack[i:i + 4] != want:
            v = int.from_bytes(hack[i:i + 4], "little")
            if 0x08000000 <= v < 0x08000000 + len(hack):
                h = _bytes_at(hack, v - 0x08000000)
                if h and len(h) > 1:
                    seen.add(h)
        i = base.find(want, i + 1)
    return next(iter(seen)) if len(seen) == 1 else None


def changed_strings(hack: bytes, base: bytes, map_text: str) -> list[dict]:
    """Strings that differ in place. A hack string that is empty or erased (moved elsewhere) is not reported."""
    out = []
    for off, name in string_symbols(map_text):
        if off + 2 > min(len(base), len(hack)):
            continue
        b, h = _bytes_at(base, off), _bytes_at(hack, off)
        if not b or b == h:
            continue
        if not h or len(h) < 2 or h[0] == 0xFF:
            h = _moved(base, hack, off)  # the hack erased it and repointed the references
            if h is None:
                continue
        sb, pb = text.to_source(b)
        sh, ph = text.to_source(h)
        if pb or ph:
            continue
        if sb != sh:
            out.append({"name": name, "old": sb, "new": sh})
    return out


def _esc(s: str) -> str:
    """Source text from to_source already has its escapes (\\n, \\p); only a bare double quote needs one."""
    return re.sub(r'(?<!\\)"', r'\\"', s)


_LABEL = re.compile(r"^(\w+)::\s*$")
_STRING = re.compile(r'^\s*\.string\s+"((?:[^"\\]|\\.)*)"\s*$')


# a string literal as the expansion writes it: `_("...")` or `COMPOUND_STRING("...")`, in a declaration or inside a table
_LITERAL = re.compile(r"((?:\b_|COMPOUND_STRING)\(\s*)\"((?:[^\"\\]|\\.)*)\"(\s*\))")
# text the hack does not own the wording of: help system pages, trainer tower sets, easy chat words
_OTHER_TEXT = re.compile(r"help_system|trainer_tower|easy_chat")


def _norm(s: str) -> str:
    return s.replace("\u2019", "'").replace("\u2018", "'")


def _loose(s: str) -> str:
    """The words of a string without its layout: the expansion re-breaks lines and respells a few words (DAY-CARE is
    DAY CARE), so line breaks, spacing, hyphens and case are ignored."""
    t = _norm(s)
    for code in ("\\n", "\\l", "\\p", "\n"):
        t = t.replace(code, " ")
    return re.sub(r"[\s\-]+", " ", t).strip().upper()


def _inc_blocks(tree: Path) -> list[dict]:
    """Strings in data/text/*.inc: a label followed by .string lines, the last ending in $."""
    out = []
    for f in sorted((tree / "data/text").glob("*.inc")):
        lines = f.read_text().split("\n")
        i = 0
        while i < len(lines):
            m = _LABEL.match(lines[i])
            if not m:
                i += 1
                continue
            j, parts = i + 1, []
            while j < len(lines) and _STRING.match(lines[j]):
                parts.append(_STRING.match(lines[j]).group(1))
                j += 1
            joined = "".join(parts)
            if parts and joined.endswith("$"):
                out.append({"file": f, "label": m.group(1), "first": i + 1, "last": j, "text": joined[:-1]})
            i = max(j, i + 1)
    return out


def _inc_lines(new: str) -> list[str]:
    pieces = re.split(r"(?<=\\n)|(?<=\\l)|(?<=\\p)", new)
    pieces = [p for p in pieces if p]
    pieces[-1] += "$"
    return [f'\t.string "{p}"' for p in pieces]


def _apply_inc(tree: Path, changed: list[dict], rep: dict, dry_run: bool) -> None:
    """Strings the C pass did not place: asm text files, by name, or by exact original text when that is unambiguous."""
    pending = [c for c in changed if c["name"] in rep["missing"]]
    if not pending:
        return
    blocks = _inc_blocks(tree)
    edits: dict[Path, list[tuple[int, int, list[str]]]] = {}
    for c in pending:
        by_name = [b for b in blocks if b["label"] == c["name"]]
        by_text = [b for b in blocks if _norm(b["text"]) == _norm(c["old"])]
        hit = by_name[0] if by_name else (by_text[0] if len(by_text) == 1 and len(c["old"]) >= 4 else None)
        if hit is None:
            continue
        rep["missing"].remove(c["name"])
        if _norm(hit["text"]) != _norm(c["old"]):
            rep["kept"].append(c["name"])
            continue
        edits.setdefault(hit["file"], []).append((hit["first"], hit["last"], _inc_lines(c["new"])))
        rep["written"].append(c["name"] + ("" if by_name else " (by text)"))
    if dry_run:
        return
    for f, es in edits.items():
        lines = f.read_text().split("\n")
        for first, last, new in sorted(es, reverse=True):
            lines[first:last] = new
        f.write_text("\n".join(lines))


def apply(tree: Path, changed: list[dict], dry_run: bool = False) -> dict:
    """Rewrite each string in the tree's sources. Returns {"written": [...], "kept": [...], "missing": [...]}."""
    files = sorted(list((tree / "src").rglob("*.c")) + list((tree / "src").rglob("*.h")) + list((tree / "include").glob("*.h")))
    texts = {f: f.read_text() for f in files}
    rep = {"written": [], "kept": [], "missing": [], "ambiguous": []}
    for c in changed:
        pat = re.compile(r"(\b" + re.escape(c["name"]) + r"\s*\[\]\s*=\s*_\(\s*)\"((?:[^\"\\]|\\.)*)\"(\s*\))")
        found = False
        for f, t in texts.items():
            m = pat.search(t)
            if not m:
                continue
            found = True
            if m.group(2).replace("\\n", "\n") != c["old"].replace("\\n", "\n") and m.group(2) != c["old"]:
                rep["kept"].append(c["name"])
                break
            texts[f] = t[:m.start(2)] + _esc(c["new"]) + t[m.end(2):]
            rep["written"].append(c["name"])
            break
        if not found:
            # the expansion may call it something else; accept a declaration with exactly the original text, if there is one
            hits = [(f, m) for f, t in texts.items() if not _OTHER_TEXT.search(str(f)) for m in _LITERAL.finditer(t)
                    if _norm(m.group(2)) == _norm(c["old"])]
            if not hits and len(c["old"]) >= 12:
                # reworded only in layout: accept one declaration whose words match
                hits = [(f, m) for f, t in texts.items() if not _OTHER_TEXT.search(str(f)) for m in _LITERAL.finditer(t)
                        if _loose(m.group(2)) == _loose(c["old"])]
                if len(hits) != 1:
                    hits = []
            # several declarations with the same wording are fine when the hack gave every vanilla string
            # with that wording the same new text (the expansion keeps its own static copies, e.g. the main menu)
            same = {x["new"] for x in changed if x["old"] == c["old"]} == {c["new"]} and sum(1 for x in changed if x["old"] == c["old"]) >= 2
            if len(hits) > 1 and not same:
                rep.setdefault("ambiguous", []).append(c["name"])  # one change, several unrelated places with that wording: left alone
            if hits and len(c["old"]) >= 4 and (len(hits) == 1 or same):
                for f, m in reversed(sorted(hits, key=lambda h: (str(h[0]), h[1].start()))):
                    t = texts[f]
                    texts[f] = t[:m.start(0)] + m.group(1) + '"' + _esc(c["new"]) + '"' + m.group(3) + t[m.end(0):]
                rep["written"].append(c["name"] + " (by text)")
            else:
                rep["missing"].append(c["name"])
    # the expansion keeps private copies of some strings (static in main_menu.c); when the hack gave every
    # vanilla string with a wording one new text, any leftover declaration with the old wording follows
    for old in {c["old"] for c in changed}:
        news = {c["new"] for c in changed if c["old"] == old}
        if len(news) != 1 or len(old) < 4:
            continue
        new = news.pop()
        decl = re.compile(r"(\bstatic\s+const\s+u8\s+\w+\s*\[\]\s*=\s*_\(\s*)\"" + re.escape(old) + r"\"(\s*\))")
        for f, t in texts.items():
            texts[f] = decl.sub(lambda m: m.group(1) + '"' + _esc(new) + '"' + m.group(2), t)
    if not dry_run:
        for f, t in texts.items():
            if t != f.read_text():
                f.write_text(t)
    _apply_inc(tree, changed, rep, dry_run)
    return rep
