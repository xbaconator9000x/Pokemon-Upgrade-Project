"""The people who made the hack, in its credits. A hack that changed FireRed's credits gets its own names, their order and pace, and the
places that scroll by; the engine underneath is the expansion's FireRed credits."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from .resolve_strings import _bytes_at, _esc

FILE = "src/credits_frlg.c"
MARK = "sUpcCredits"
_PRINT, _MAPS, _MON, _END_PICTURE, _WAIT = 0, (1, 2), 3, 4, 5
_RETAIL_SCENES = 13


def _script(rom: bytes, at: int) -> list[tuple[int, int, int]] | None:
    out = []
    while at + 4 <= len(rom) and len(out) < 400:
        row = struct.unpack_from("<BBH", rom, at)
        if row[0] > _WAIT or row[0] == _MON and row[1] > 3 or row[0] == _END_PICTURE and row[1] > 1:
            return None
        out.append(row)
        if row[0] == _WAIT:
            return out
        at += 4
    return None


def _scene(rom: bytes, at: int) -> list[tuple[int, int, int]] | None:
    """[(0xFE, group, number), (x, y, delay), (x speed, y speed, length)...] up to the end mark, which is left out."""
    out = []
    while 0 <= at and at + 8 <= len(rom) and len(out) < 40:
        row = struct.unpack_from("<3h", rom, at)
        if row[0] == 0xFD:
            return out if out and out[0][0] == 0xFE else None
        out.append(row)
        at += 8                           # three halfwords and two bytes nobody uses
    return None


def read(rom: bytes, at: dict[str, int]) -> dict | None:
    from .own_menus import decode
    script = _script(rom, at["script"])
    if not script:
        return None
    ptr = lambda a: int.from_bytes(rom[a:a + 4], "little") - 0x08000000
    texts, scenes = [], []
    for i in range(max((p for c, p, _ in script if c == _PRINT), default=-1) + 1):
        row = [ptr(at["texts"] + 12 * i + 4 * k) for k in (0, 1)]
        if all(-0x08000000 == p for p in row):
            texts.append(("", "", 0))
            continue
        words = [decode(s) if 0 <= p < len(rom) and (s := _bytes_at(rom, p)) else "" for p in row]
        if any(w is None for w in words) or not all(0 <= p < len(rom) for p in row):
            return None
        texts.append((*words, rom[at["texts"] + 12 * i + 8] & 1))
    for i in range(max((p for c, p, _ in script if c in _MAPS), default=-1) + 1):
        s = _scene(rom, ptr(at["scenes"] + 4 * i))
        if s is None:
            return None
        scenes.append(s)
    return {"script": script, "texts": texts, "scenes": scenes}


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    """`o` is an own_menus.Original."""
    from .resolve_newgame import map_const
    f = Path(tree) / FILE
    names = {"script": "sCreditsScript", "texts": "sCreditsTexts", "scenes": "sOverworldMapScenes"}
    if not f.exists() or not all(n in o.symbols for n in names.values()):
        return None
    t = f.read_text()
    if MARK in t:
        return None
    was = read(o.base, {k: o.symbols[n][0] - 0x08000000 for k, n in names.items()})
    new = read(o.hack, {k: o.follow(o.symbols[n][0]) for k, n in names.items()})
    if new is None:
        return "credits: left as FireRed's (the hack's cannot be read)"
    if was is None or new == was:
        return None

    def swap(head: str, body: str) -> None:
        nonlocal t
        t, n = re.subn(re.escape(head) + r"\[\] = \{\n.*?\n\};", lambda m: f"{head}[] = {{\n{body}}};", t, count=1, flags=re.S)
        if not n:
            raise ValueError("credits: the expansion's source is not what this expects")
    swap("static const struct CreditsScrcmd sCreditsScript", "".join(f"    {{ {c}, {p}, {d} }},\n" for c, p, d in new["script"]))
    words = lambda s: f'COMPOUND_STRING("{_esc(s)}")'
    swap("static const struct CreditsTextHeader sCreditsTexts", "".join(f"    {{ {words(a)}, {words(b)}, {'TRUE' if u else 'FALSE'} }},\n" for a, b, u in new["texts"]))
    if new["scenes"] != was["scenes"]:
        lists = ""
        for i, s in enumerate(new["scenes"]):
            const = map_const(s[0][1], s[0][2])
            rows = [f"{{ CREDITSOVWLDCMD_LOADMAP, MAP_GROUP({const}), MAP_NUM({const}) }}"] + [f"{{ {a}, {b}, {c} }}" for a, b, c in s[1:]] + ["CREDITSOVWLDEND"]
            lists += f"static const struct CreditsOverworldCmd {MARK}Scene_{i}[] = {{\n" + "".join(f"    {r},\n" for r in rows) + "};\n\n"
        head = "static const struct CreditsOverworldCmd *const sOverworldMapScenes"
        swap(head, "".join(f"    {MARK}Scene_{i},\n" for i in range(len(new["scenes"]))))
        t = t.replace(head, lists + head, 1)
    if not dry_run:
        f.write_text(t)
    people = {w for _, b, _ in new["texts"] for w in b.split("\\n") if w.strip()}
    return f"credits: the hack's own, {len(people)} names" + (", with its own places" if new["scenes"] != was["scenes"] else "")


ENGINE = "Pokémon Upgrade Project"


def engine(tree: Path, dry_run: bool = False) -> bool:
    """One page more, naming those whose engine the game now runs on. It stands in for their picture at start-up, which no hack has."""
    f = Path(tree) / FILE
    if not f.exists() or ENGINE in (t := f.read_text()):
        return False
    m = re.search(r"static const struct CreditsTextHeader sCreditsTexts\[\] = \{\n(.*?)^\};", t, re.S | re.M)
    s = re.search(r"static const struct CreditsScrcmd sCreditsScript\[\] = \{\n(.*?)^\};", t, re.S | re.M)
    if not m or not s:
        return False
    pages = [r for r in re.finditer(r"^    (?:CREDITS_PRINT\(\w+, (\d+)\)|\{ 0, \d+, (\d+) \}),\n", s[1], re.M) if int(r[1] or r[2]) >= 120]
    if not pages:
        return False
    if not m[1].rstrip().endswith(","):
        t = t[:m.start(1) + len(m[1].rstrip())] + "," + t[m.start(1) + len(m[1].rstrip()):]
        m = re.search(r"static const struct CreditsTextHeader sCreditsTexts\[\] = \{\n(.*?)^\};", t, re.S | re.M)
    row = f"    {{ 0, {m[1].count(chr(10))}, {pages[-1][1] or pages[-1][2]} }},\n"
    page = f'    {{ COMPOUND_STRING("\\n{ENGINE}\\n\\n\\n\\n\\n"), COMPOUND_STRING("\\n\\npokeemerald-expansion\\nby RHH and pret\\n\\n\\n"), FALSE }},\n'
    t = t[:m.end(1)] + page + t[m.end(1):]                    # the texts come after the script
    at = s.start(1) + pages[-1].end()
    t = t[:at] + row + t[at:]
    if not dry_run:
        f.write_text(t)
    return True
