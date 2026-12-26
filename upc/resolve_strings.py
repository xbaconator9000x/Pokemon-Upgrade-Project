"""Third resolver: text the hack changed, in place or by pointing somewhere else.

A hack that translates or rewrites the game's own wording (the save prompt, the main menu, battle messages) overwrites the
string where the original has it. The decomp's linker map names those strings (gText_..., sText_...), and the expansion keeps
many of them under the same name, so the change can be followed without guessing: the string is at the same offset in the
vanilla ROM and the hack, and the expansion declares a string of the same name.

A string is only rewritten when the expansion's current text is the original FireRed text. A name the expansion reuses for
different wording is left alone, so this never overwrites text the expansion wrote itself.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from . import codediff, text

_SYM = re.compile(r"^\s+0x0*([0-9a-f]{8})\s+((?:gText|sText)_\w+|g\w+_Text_\w+|g[A-Z][A-Za-z]*Text_\w+)\s*$", re.M)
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


# Entries of the party menu's list of messages that the Complete FireRed Upgrade gave to messages of its own (fusing, moving)
_REUSED = {"gText_CutATreeOrGrass", "gText_LightUpDarkness"}
_VARS = re.compile(r"\{(?:STR_VAR_\d|B_\w+|DYNAMIC \d+)\}")
_KANA = re.compile("[\u3040-\u30ff]")


def _references(base: bytes, offs: set[int]) -> dict[int, list[int]]:
    """Every aligned word of the vanilla ROM that points at one of these strings."""
    out: dict[int, list[int]] = {}
    words = memoryview(base[:len(base) & ~3]).cast("I")
    for i, v in enumerate(words):
        if v - 0x08000000 in offs:
            out.setdefault(v - 0x08000000, []).append(i * 4)
    return out


def _is_code(v: int) -> bool:
    return bool(v & 1) and 0x08000000 < v < 0x0A000000


def _is_text(rom: bytes, v: int) -> bool:
    b = _bytes_at(rom, v - 0x08000000) if 0x08000000 < v < 0x08000000 + len(rom) else None
    if not b or not 1 < len(b) < 600:          # a page of the introduction is about 300
        return False
    s, bad = text.to_source(b)
    return not bad and sum(c.isascii() or c in "éÉ’…" for c in s) >= 0.9 * len(s)        # code read as text is mostly kana and accents


def _followed(base: bytes, hack: bytes, off: int, refs: list[int], name: str = "") -> bytes | None:
    """The text a hack shows in a string's place when nothing in the hack points at the old spot any more. What is still
    written there is a leftover. None when it cannot be told for sure, and when the entry now does something else."""
    w = lambda d, i: int.from_bytes(d[i:i + 4], "little")
    old = 0x08000000 + off
    if not refs or name in _REUSED or any(w(hack, i) == old for i in refs):
        return None
    seen: set[bytes] = set()
    for i in refs:
        v = w(hack, i)
        if not 0x08000000 <= v < 0x08000000 + len(hack):
            continue
        if not any(w(hack, k) == w(base, k) or _is_text(base, w(base, k)) and _is_text(hack, w(hack, k)) for k in (i - 4, i + 4)):
            continue  # the code around it was replaced too, so the word may be anything (a list of texts that all moved is still a list)
        if _is_code(w(base, i + 4)) and w(hack, i + 4) != w(base, i + 4) and not _is_text(base, w(base, i + 4)):
            return None  # a menu entry (text, routine) whose routine is another one now
        h = _bytes_at(hack, v - 0x08000000)
        if h and len(h) > 1:
            seen.add(h)
    if len(seen) != 1:
        return None
    h = next(iter(seen))
    new, bad = text.to_source(h)
    was, _ = text.to_source(_bytes_at(base, off) or b"\xff")
    if bad or (_KANA.search(new) and not _KANA.search(was)) or set(_VARS.findall(new)) - set(_VARS.findall(was)):
        return None
    return h


def _swapped(base: bytes, follow: dict[int, bytes], refs: dict[int, list[int]]) -> set[int]:
    """A menu whose lines the hack put in another order: each text went to where another one's was. The port keeps its own order, so
    the words must stay with their lines (and with the descriptions next to them)."""
    plain = lambda b: _loose(text.to_source(b)[0])
    was = {off: plain(_bytes_at(base, off) or b"\xff") for off in follow}
    owner = {t: off for off, t in was.items() if len(t) > 5}
    goes = {off: owner[t] for off, h in follow.items() if (t := plain(h)) in owner and t != was[off]}
    out = {off for off in goes if goes[off] in goes}
    out |= {goes[off] for off in out}
    at = {i: off for off in follow for i in refs.get(off, [])}
    return out | {at[k] for off in out for i in refs.get(off, []) for k in (i - 4, i + 4) if k in at}


def other_use(was: str, new: str) -> bool:
    """A short label the hack's own screens took over for something else, so it no longer names what the port shows with it: Unbound's
    EXP. POINTS became a padded " Confirm", Ghost Grey's INFO a bare "4", Odyssey's NORMAL the name of a song."""
    if len(was) > 14 or "{" in was or not re.search("[A-Za-z]{2}", was) or _loose(was) == _loose(new):
        return False
    return new.startswith(" ") and not was.startswith(" ") or new.isdigit() or "{" not in new and len(new) > max(20, 2 * len(was))


def _source(data: bytes) -> str | None:
    """The string as source, or None. The lines that say what the buttons do ("{A_BUTTON}Exit") too, which text.to_source has no names for."""
    from .own_menus import decode
    s, bad = text.to_source(data)
    if bad:
        s = decode(data)
        s = s and s.replace("{DPAD_ANY}", "{DPAD_NONE}")
    return s


def changed_strings(hack: bytes, base: bytes, map_text: str) -> list[dict]:
    """Strings the hack words differently, in place or at the new address its pointers lead to. A string that is empty or erased
    and cannot be followed is not reported."""
    out = []
    syms = string_symbols(map_text)
    refs = _references(base, {o for o, _ in syms})
    follow = {off: h for off, name in syms if (h := _followed(base, hack, off, refs.get(off, []), name))}
    for off in _swapped(base, follow, refs):
        del follow[off]
    for off, name in syms:
        if off + 2 > min(len(base), len(hack)):
            continue
        b, h = _bytes_at(base, off), _bytes_at(hack, off)
        if not b:
            continue
        h = follow.get(off) or h
        if b == h:
            continue
        if not h or len(h) < 2 or h[0] == 0xFF:
            h = _moved(base, hack, off)  # the hack erased it and repointed the references
            if h is None:
                continue
        sb, sh = _source(b), _source(h)
        if sb is None or sh is None:
            continue
        if sb != sh and not (name.startswith("gText_") and other_use(sb, sh)):
            out.append({"name": name, "old": sb, "new": sh})
    return out


_SCRIPT_SYM = re.compile(r"^\s+0x0*([0-9a-f]{8})\s+((?:\w+_)?Text_\w+)\s*$", re.M)


def _script_references(base: bytes, offs: set[int]) -> dict[int, list[int]]:
    """Every place in the vanilla ROM, aligned or not (scripts are not), that points at one of these texts."""
    out: dict[int, list[int]] = {}
    for shift in range(4):
        words = memoryview(base[shift:shift + ((len(base) - shift) & ~3)]).cast("I")
        for i, v in enumerate(words):
            if v - 0x08000000 in offs:
                out.setdefault(v - 0x08000000, []).append(i * 4 + shift)
    return out


def script_texts(hack: bytes, base: bytes, map_text: str) -> list[dict]:
    """What the hack says for each text the original's own shared scripts say (the bookshelf, the signs, the aides, the Safari Zone):
    [{name, old, new}], the unchanged ones left out."""
    syms = [(int(m[1], 16) - 0x08000000, m[2]) for m in _SCRIPT_SYM.finditer(map_text) if 0x08000000 <= int(m[1], 16) < 0x0A000000]
    refs, out = _script_references(base, {o for o, _ in syms}), []
    for off, name in syms:
        b = _bytes_at(base, off)
        if not b or len(b) < 3:
            continue
        there = [int.from_bytes(hack[i:i + 4], "little") - 0x08000000 for i in refs.get(off, [])]
        if off in there or not there:
            h = _bytes_at(hack, off)
        else:
            news = Counter(h for v in there if 0 < v < len(hack) and _is_text(hack, v + 0x08000000) and (h := _bytes_at(hack, v)))
            h = news.most_common(1)[0][0] if news else None
        if not h or len(h) < 3 or h == b:
            continue
        (was, bad), (new, worse) = text.to_source(b), text.to_source(h)
        if bad or worse or _KANA.search(was) or _KANA.search(new) or set(_VARS.findall(new)) - set(_VARS.findall(was)):
            continue
        out.append({"name": name, "old": was, "new": new})
    return out


def apply_scripts(tree: Path, changed: list[dict], dry_run: bool = False) -> list[str]:
    """Put them where the tree's own scripts still say FireRed's: by label, or by the words when only one text has them."""
    tree, by_name, by_words = Path(tree), {c["name"]: c for c in changed}, {}
    for c in changed:
        by_words.setdefault(_loose(c["old"]), []).append(c)
    done = []
    label = re.compile(r'^(\w+)(::?[^\n]*\n)((?:[ \t]*\.string[ \t]+"(?:[^"\\]|\\.)*"[^\n]*\n)+)', re.M)

    def put(m):
        said = "".join(re.findall(r'\.string[ \t]+"((?:[^"\\]|\\.)*)"', m[3]))
        if not said.endswith("$"):
            return m[0]
        now, c = _loose(said[:-1]), by_name.get(m[1])
        if c is None or _loose(c["old"]) != now:
            same = by_words.get(now, []) if len(now) >= 12 else []
            c = same[0] if same and len({x["new"] for x in same}) == 1 else None
        if c is None or _VARS.findall(c["old"]) != _VARS.findall(said):
            return m[0]
        done.append(m[1])
        return m[1] + m[2] + "\n".join(_inc_lines(_esc(c["new"]))) + "\n"
    for f in [*sorted((tree / "data/text").glob("*.inc")), *sorted((tree / "data/scripts").glob("*.inc")), tree / "data/event_scripts.s"]:
        if f.exists() and not _OTHER_TEXT.search(f.name):
            t = f.read_text()
            u = label.sub(put, t)
            if u != t and not dry_run:
                f.write_text(u)
    return done


_WORD = re.compile(r"\{[^}]*\}|\\[nlp]|[A-Za-zÉé]+(?:[’'][A-Za-z]+)?")


def spelling(changed: list[dict]) -> dict[str, str]:
    """How the hack writes the words FireRed has in capitals (POKéMON -> Pokémon), learnt from the texts it only respelled. A word is in
    when nine of ten times it is written the one way, and often."""
    seen: dict[str, Counter] = {}
    for c in changed:
        a, b = _WORD.findall(_norm(c["old"])), _WORD.findall(_norm(c["new"]))
        if len(a) != len(b) or any(x.lower() != y.lower() for x, y in zip(a, b)):
            continue
        for x, y in zip(a, b):
            if len(x) > 2 and x == x.upper().replace("É", "é") and x[0] not in "{\\":
                seen.setdefault(x, Counter())[y] += 1
    out = {}
    for x, n in seen.items():
        y, k = n.most_common(1)[0]
        if k >= 8 and k >= 0.9 * sum(n.values()) and y != x:
            out[x] = y
    return out


def labels(hack: bytes, base: bytes, map_text: str, changed: list[dict]) -> dict[str, str]:
    """One-word labels in capitals (CANCEL, SWITCH) that the hack writes in small letters nearly everywhere FireRed has them."""
    new, seen = {c["name"]: c["new"] for c in changed}, {}
    for off, name in string_symbols(map_text):
        b, h = _bytes_at(base, off), _bytes_at(hack, off)
        was = text.to_source(b)[0] if b and 2 < len(b) < 16 else ""
        if re.fullmatch("[A-Z]{3,}", was) and (name in new or h and len(h) > 1):          # an erased one says nothing
            seen.setdefault(was, Counter())[new.get(name, was)] += 1
    out = {}
    for was, said in seen.items():
        s, n = said.most_common(1)[0]
        if s != was and s.upper() == was and n >= 0.75 * sum(said.values()) and (n > 1 or s == was.capitalize()):      # "EggS" is a slip
            out[was] = s
    return out


# names out of the hack's own tables, and texts written from the hack: as they are
_NAMES = re.compile(r"/(?:upc_\w+\.\w|region_map_entries\.h|types_info\.h|battle_main\.c|items\.h|moves_info\.h|abilities\.h|trainers\w*\.h|trade\.h"
                    r"|credits\w*\.[ch]|debug\.c)$|/pokemon/|/map_group_count")


def respell(tree: Path, words: dict[str, str], keep: set[str], dry_run: bool = False, label: dict[str, str] | None = None) -> int:
    """The expansion's own texts, which no text of the hack stands for, with the hack's spelling of those words. `keep`: the words of
    every text the hack has (one it left in capitals stays so)."""
    label = label or {}
    if "POKéMON" not in words and not label:
        return 0
    n, everywhere = 0, len(words) >= 40      # a hack that writes every name in small letters does so with names of Hoenn too
    capital = re.compile("[A-ZÉé]{2,}")

    def one(m):
        w = m[0]
        if w in words or w[0] in "{\\":
            return words.get(w, w)
        stem, _, end = _norm(w).partition("'")
        if end and stem in words:
            return words[stem] + "’" + end.lower()
        return w[0] + w[1:].lower() if everywhere and (len(w) > 3 or w in ("SP", "DAY", "BUG", "ICE", "OLD", "ROD", "MAX", "MR", "DR", "SEA")) and w.isalpha() and capital.fullmatch(w) else w

    def said(s: str) -> str:
        if s in label:
            return label[s]
        if "POKéMON" not in words or _loose(s.rstrip("$")) in keep:
            return s
        found = [w for w in _WORD.findall(s) if w[0] not in "{\\" and len(w) > 1]
        if all(capital.fullmatch(w) for w in found) and not all(w in words for w in found):
            return s                         # a label in capitals, of words the hack has not shown how it writes
        return _WORD.sub(one, s)

    def literal(m):
        nonlocal n
        new = said(m[2])
        n += new != m[2]
        return m[0] if new == m[2] else f'{m[1]}"{new}"{m[3]}'

    def block(m):
        nonlocal n
        line = re.compile(r'(\.string[ \t]+")((?:[^"\\]|\\.)*)"')
        parts = [x[1] for x in line.findall(m[0])]
        new = said("\0".join(parts)).split("\0")
        if _loose("".join(parts).rstrip("$")) in keep or len(new) != len(parts):
            return m[0]
        left = iter(new)
        new = line.sub(lambda k: k[1] + next(left) + '"', m[0])
        n += new != m[0]
        return new
    tree = Path(tree)
    for f in sorted((tree / "src").rglob("*.[ch]")):
        t = f.read_text(errors="surrogateescape")
        if not _OTHER_TEXT.search(str(f)) and not _NAMES.search(str(f)) and ("_(" in t or "COMPOUND_STRING(" in t):
            u = _LITERAL.sub(literal, t)
            if u != t and not dry_run:
                f.write_text(u, errors="surrogateescape")
    for f in [*sorted((tree / "data/text").glob("*.inc")), *sorted((tree / "data/scripts").glob("*.inc")), tree / "data/event_scripts.s"]:
        if f.exists() and not _OTHER_TEXT.search(f.name) and not f.name.startswith("upc_"):
            t = f.read_text()
            u = re.sub(r'(?:^[ \t]*\.string[ \t]+"(?:[^"\\]|\\.)*"[^\n]*\n)+', block, t, flags=re.M)
            if u != t and not dry_run:
                f.write_text(u)
    return n


def all_texts(hack: bytes, base: bytes, map_text: str, changed: list[dict]) -> set[str]:
    """The words of every text of the original the hack still has, and of the ones it changed."""
    out = {_loose(c["new"]) for c in changed}
    new = {c["name"] for c in changed}
    for off, name in {*string_symbols(map_text), *((int(m[1], 16) - 0x08000000, m[2]) for m in _SCRIPT_SYM.finditer(map_text))}:
        if name not in new and 0 <= off < len(base) and (b := _bytes_at(base, off)):
            s, bad = text.to_source(b)
            if not bad:
                out.add(_loose(s))
    return out


def _esc(s: str) -> str:
    """Source text from to_source already has its escapes (\\n, \\p); only a bare double quote needs one."""
    return re.sub(r'(?<!\\)"', r'\\"', s)


_LABEL = re.compile(r"^(\w+)::\s*$")
_STRING = re.compile(r'^\s*\.string\s+"((?:[^"\\]|\\.)*)"\s*$')


# a string literal as the expansion writes it: `_("...")` or `COMPOUND_STRING("...")`, in a declaration or inside a table
_LITERAL = re.compile(r"((?:\b_|COMPOUND_STRING)\(\s*)\"((?:[^\"\\]|\\.)*)\"(\s*\))")
_NAMED = re.compile(r"\b(\w+)\s*\[\]\s*=\s*_\(\s*\"((?:[^\"\\]|\\.)*)\"\s*\)")
_STATIC = re.compile(r"\bstatic\s+const\s+u8\s+\w+\s*\[\]\s*=\s*_\(\s*\"((?:[^\"\\]|\\.)*)\"\s*\)")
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


_LEAD = re.compile(r"^(?:\{(?:COLOR|SHADOW|HIGHLIGHT|BACKGROUND|ACCENT|TEXT_COLORS|COLOR_HIGHLIGHT_SHADOW|PALETTE)[^}]*\})*")


def _quotes(s: str) -> str:
    return s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"').replace('\\"', '"')


def apply(tree: Path, changed: list[dict], dry_run: bool = False) -> dict:
    """Rewrite each string in the tree's sources. Returns {"written": [...], "kept": [...], "missing": [...]}."""
    files = sorted(f for f in [*(tree / "src").rglob("*.c"), *(tree / "src").rglob("*.h"), *(tree / "include").glob("*.h")] if f.name != "upc_difficulty_menu.c")      # NORMAL is no type there
    texts = {f: f.read_text() for f in files}
    rep = {"written": [], "kept": [], "missing": [], "ambiguous": []}
    # one pass over the sources: where each name is declared, and where each wording stands
    named: dict[str, tuple] = {}
    worded: dict[str, list] = {}
    loosely: dict[str, list] = {}
    statics: dict[str, list] = {}
    for f, t in texts.items():
        for m in _NAMED.finditer(t):
            named.setdefault(m.group(1), (f, m))
        for m in _STATIC.finditer(t):
            statics.setdefault(m.group(1), []).append((f, m.span(1)))
        if not _OTHER_TEXT.search(str(f)):
            for m in _LITERAL.finditer(t):
                worded.setdefault(_norm(m.group(2)), []).append((f, m))
                loosely.setdefault(_loose(m.group(2)), []).append((f, m))
    news_of: dict[str, set] = {}
    for c in changed:
        news_of.setdefault(c["old"], set()).add(c["new"])
    times = Counter(c["old"] for c in changed)
    edits: dict[Path, dict[tuple[int, int], str]] = {}

    def put(f, span, words):
        edits.setdefault(f, {}).setdefault(span, _esc(words))
    for c in changed:
        if c["name"] in named:
            f, m = named[c["name"]]
            # the port's colours at the start stay, and a straight quote is the same as a curly one
            lead, was = _LEAD.match(m.group(2)).group(0), _LEAD.sub("", c["old"])
            if _quotes(m.group(2)) == _quotes(c["old"]):
                put(f, m.span(2), c["new"])
            elif _quotes(m.group(2)[len(lead):]) != _quotes(was):
                rep["kept"].append(c["name"])
            else:
                put(f, (m.start(2) + len(lead), m.end(2)), _LEAD.sub("", c["new"]))
            if c["name"] not in rep["kept"][-1:]:
                rep["written"].append(c["name"])
            continue
        # the expansion may call it something else; accept a declaration with exactly the original text, if there is one
        hits = worded.get(_norm(c["old"]), [])
        if not hits and len(c["old"]) >= 12:
            # reworded only in layout: accept one declaration whose words match
            hits = loosely.get(_loose(c["old"]), [])
            if len(hits) != 1:
                hits = []
        # several declarations with the same wording are fine when the hack gave every vanilla string
        # with that wording the same new text (the expansion keeps its own static copies, e.g. the main menu)
        same = news_of[c["old"]] == {c["new"]} and times[c["old"]] >= 2
        # SWITCH became Switch: the same word in another case fits wherever that word stands, unless the hack kept one of them in capitals
        same = same or c["old"].lower() == c["new"].lower() and news_of[c["old"]] == {c["new"]}
        if len(hits) > 1 and not same:
            rep["ambiguous"].append(c["name"])  # one change, several unrelated places with that wording: left alone
        if hits and len(c["old"]) >= 4 and (len(hits) == 1 or same):
            for f, m in hits:
                put(f, m.span(2), c["new"])
            rep["written"].append(c["name"] + " (by text)")
        else:
            rep["missing"].append(c["name"])
    # the expansion keeps private copies of some strings (static in main_menu.c); when the hack gave every
    # vanilla string with a wording one new text, any leftover declaration with the old wording follows
    for old, news in news_of.items():
        if len(news) == 1 and len(old) >= 4:
            for f, span in statics.get(old, []):
                put(f, span, next(iter(news)))
    for f, e in edits.items():
        t = texts[f]
        for (a, b), words in sorted(e.items(), reverse=True):
            t = t[:a] + words + t[b:]
        texts[f] = t
    if not dry_run:
        for f, t in texts.items():
            if t != f.read_text():
                f.write_text(t)
    _apply_inc(tree, changed, rep, dry_run)
    return rep


_CODES = re.compile(r"\{[^}]*\}")


# What the expansion says in the same place under another name: its words -> FireRed's label. The blanks are the same ones.
SAME_PLACE = {
    r"DAD's advice…\n{PLAYER}, there's a time and place for\leverything!{PAUSE_UNTIL_PRESS}": "gText_OakForbidsUseOfItemHere",
    r"Boost PP of which move?": "gText_BoostPp",
    r"Oh!\nThe ITEMFINDER's shaking wildly!{PAUSE_UNTIL_PRESS}": "gText_ItemfinderShakingWildly",
    r"Move POKéMON stored in BOXES to\nyour party.": "gText_WithdrawMonDescription",
    r"Store POKéMON in your party in BOXES.": "gText_DepositMonDescription",
    r"Organize the POKéMON in BOXES and\nin your party.": "gText_MoveMonDescription",
    r"Move items held by any POKéMON\nin a BOX or your party.": "gText_MoveItemsDescription",
    r"Return to the previous menu.": "gText_SeeYaDescription",
}


def same_place(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    """The hack's words for each entry of SAME_PLACE, whether or not it changed FireRed's."""
    want = {_loose(k): v for k, v in SAME_PLACE.items()}
    at = {name: off for off, name in string_symbols(map_text) if name in SAME_PLACE.values()}
    refs = _references(base, set(at.values()))
    words = {}
    for name, off in at.items():
        h = _followed(base, hack, off, refs.get(off, []), name) or _bytes_at(hack, off)
        s = h and _source(h)
        if s and "{DYNAMIC" not in s and not _KANA.search(s) and re.search("[A-Za-z]{2}", _CODES.sub("", s)):
            words[name] = s
    done = []
    for f in sorted((Path(tree) / "src").glob("*.c")):
        t = f.read_text()

        def put(m):
            new = words.get(want.get(_loose(m.group(2)), ""))
            if not new:
                return m.group(0)
            done.append(want[_loose(m.group(2))])
            whole = m.group(0)
            return whole[:m.start(2) - m.start()] + _esc(new) + whole[m.end(2) - m.start():]
        n = _LITERAL.sub(put, t)
        if n != t and not dry_run:
            f.write_text(n)
    return done


def native_wording(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    """Interface text both games have under one name but word differently ("Here you are!", "No SURFING here!"): the hack's words are put
    in, changed from FireRed's or not. Only where the blanks are the same, and the port's own colours stay. The names it wrote."""
    words = {}
    syms = string_symbols(map_text)
    refs = _references(base, {o for o, _ in syms})
    for off, name in syms:
        b = _bytes_at(base, off)
        h = b and (_followed(base, hack, off, refs.get(off, []), name) or _bytes_at(hack, off))
        if not b or not h:
            continue
        (was, bad), (new, bad2) = text.to_source(b), text.to_source(h)
        plain = _CODES.sub("", new)
        if bad or bad2 or _KANA.search(was + new) or not re.search("[A-Za-z]{2}", plain) or re.search(r"[^\x20-\x7eéÉ’‘“”…¥♂♀×]", plain) or "?" in was and re.search(r"^\?|\? {2}|\?[^\s\\!?.”]", was):
            continue
        if any(c.split()[0] not in ("{STR_VAR_1}", "{STR_VAR_2}", "{STR_VAR_3}", "{PAUSE_UNTIL_PRESS}") and not _LEAD.fullmatch(c) for c in _CODES.findall(new)):
            continue
        if not other_use(was, new):
            words[name] = (was, _LEAD.sub("", new))
    done = []
    decl = re.compile(r"(\b(gText_\w+)\s*\[\]\s*=\s*_\(\s*)\"((?:[^\"\\]|\\.)*)\"")
    for f in sorted(f for f in [*(tree / "src").rglob("*.c"), *(tree / "src").rglob("*.h")] if f.name != "upc_difficulty_menu.c"):
        if f.name == "battle_message.c":
            continue                      # battle_text.py knows how its blanks are filled
        t = f.read_text()

        def put(m):
            was, new = words.get(m.group(2), ("", ""))
            old = m.group(3)
            lead = _LEAD.match(old).group(0)
            rest = old[len(lead):]
            if new.strip(" "):            # what goes before or after it is put together the port's way
                new = re.match(" *", rest).group(0) + new.strip(" ") + (re.search(" *$", rest).group(0) if rest.strip(" ") else "")
            if not new or rest == _esc(new) or sorted(_CODES.findall(rest)) != sorted(_CODES.findall(new)) or len(rest) <= 14 and len(new) > len(rest) + 6 \
                    or new.count(r"\n") > max(1, rest.count(r"\n")) or m.group(2).endswith("badge"):
                return m.group(0)
            if new.endswith("{PAUSE_UNTIL_PRESS}") != rest.endswith("{PAUSE_UNTIL_PRESS}"):
                return m.group(0)
            done.append(m.group(2))
            return m.group(1) + '"' + lead + _esc(new) + '"'
        n = decl.sub(put, t)
        if n != t and not dry_run:
            f.write_text(n)
    return done
