"""Game rules a hack changes in the engine's data and constants: the type chart, type names and shiny odds.

Every hack tested changes the type chart (`gTypeEffectiveness`), and two change the shiny threshold in `IsMonShiny`. Neither is
a picture or a text, so none of the other exporters touch them.

Where the data is. The decomp's linker map names each table, and retail code reaches it through literal pool words. A hack that
moves the table (Rocket Edition, Odyssey and Unbound all do) has to update those words, so `upc/data/code_slots.json`, built
from the four vanilla builds by `tools/gen_code_slots.py`, says where the words are and the same words in the hack give the
table's new home.

What gets written. Only what differs from retail FireRed. The expansion keeps its own chart and names where the hack agrees
with retail, so a clean ROM changes nothing, and the expansion's version-dependent cells (`STL_RS`, `FIR_RS`...) survive unless
the hack changed that very matchup.

Limits. Types are matched by id with the same table the species exporter uses (ids 0 to 17). A matchup that names a type id the
table lacks (a hack's added Fairy at 23) is reported, not written. The Foresight marker is ignored: the expansion handles
Ghost immunity in code.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from . import literals
from .export_species import ST
from .rom import ROM_BASE, Rom, RomError

SLOTS = json.loads((Path(__file__).parent / "data" / "code_slots.json").read_text())
VANILLA = SLOTS["vanilla"]
NORMAL_MULT = 10
MAX_ENTRIES = 600
NAME_LEN = 7  # TYPE_NAME_LENGTH + 1


def _entry(rom: Rom, table: str) -> dict:
    e = SLOTS.get(literals.version_key(rom), {}).get("tables", {}).get(table)
    if not e:
        raise RomError(f"no known code words for {table} in {literals.version_key(rom)}")
    return e


def table_offset(rom: Rom, table: str) -> int:
    """Where the table is in this ROM: the address the code's literal words agree on, else the retail place."""
    e = _entry(rom, table)
    votes: Counter = Counter()
    for s in e["slots"]:
        if s + 4 <= rom.size:
            v = rom.u32(s)
            if ROM_BASE <= v < ROM_BASE + rom.size - 3:
                votes[v - ROM_BASE] += 1
    if votes:
        return votes.most_common(1)[0][0]
    return e["offset"]


# ---- type chart ---------------------------------------------------------------------------------------------------
def read_chart(rom: Rom) -> list[tuple[int, int, int]]:
    """(attacking type, defending type, multiplier x10) in ROM order. The 0xFE foresight marker is skipped."""
    o = table_offset(rom, "gTypeEffectiveness")
    out = []
    for i in range(MAX_ENTRIES):
        p = o + 3 * i
        if p + 3 > rom.size or rom.u8(p) == 0xFF:
            break
        a, d, m = rom.u8(p), rom.u8(p + 1), rom.u8(p + 2)
        if a == 0xFE:
            continue
        out.append((a, d, m))
    return out


def _matrix(entries) -> dict[tuple[int, int], int]:
    out: dict[tuple[int, int], int] = {}
    for a, d, m in entries:
        out.setdefault((a, d), m)
    return out


def chart_changes(rom: Rom) -> tuple[dict[tuple[int, int], tuple[int, int]], list[str]]:
    """{(atk, def): (retail multiplier, hack multiplier)} for every matchup the hack changed, and the problems found."""
    hack = read_chart(rom)
    problems = []
    if not hack:
        raise RomError("the type chart is empty")
    if len(hack) >= MAX_ENTRIES:
        problems.append("the type chart did not end (no 0xFF terminator within 600 entries); left alone")
        return {}, problems
    van = _matrix(VANILLA["type_chart"] and [t for t in VANILLA["type_chart"] if t[0] != 0xFE])
    now = _matrix(hack)
    ch = {}
    for k in sorted(set(van) | set(now)):
        a, b = van.get(k, NORMAL_MULT), now.get(k, NORMAL_MULT)
        if a != b:
            ch[k] = (a, b)
    return ch, problems


def _cell(m: int) -> str:
    return "______" if m == NORMAL_MULT else f"X({m / 10:.1f})"


def _type_values(tree: Path) -> dict[str, int]:
    h = (tree / "include/constants/pokemon.h").read_text()
    return {m[1]: int(m[2]) for m in re.finditer(r"\b(TYPE_[A-Z_]+)\s*=\s*(\d+)", h)}


def export_type_chart(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    rep: dict = {"changed": [], "unmapped_types": [], "difference_counts": {}}
    ch, problems = chart_changes(rom)
    if problems:
        rep["problems"] = problems
    path = tree / "src/data/types_info.h"
    src = path.read_text()
    vals = _type_values(tree)
    rows = {m[2]: m for m in re.finditer(r"^(\s*\[(TYPE_\w+)\]\s*=\s*\{)(.*?)(\},?)[ \t]*$", src, re.M)
            if m[2] in vals}
    edits: dict[str, dict[int, str]] = {}
    for (a, d), (old, new) in ch.items():
        an, dn = ST["types"].get(str(a)), ST["types"].get(str(d))
        if an is None or dn is None or an not in rows or dn not in vals:
            rep["unmapped_types"].append(f"{a}->{d}")
            continue
        edits.setdefault(an, {})[vals[dn]] = _cell(new)
        rep["changed"].append(f"{an} -> {dn}: x{old / 10:g} to x{new / 10:g}")
    if rep["changed"]:
        rep["difference_counts"]["type_chart"] = len(rep["changed"])
    if edits and not dry_run:
        for an, cells in edits.items():
            m = rows[an]
            parts = m[3].split(",")
            for col, txt in cells.items():
                if col >= len(parts):
                    continue
                pad = re.match(r"\s*", parts[col])[0]
                parts[col] = pad + txt
            line = m[1] + ",".join(parts) + m[4]
            src = src.replace(m[0], line)
        path.write_text(src)
    return rep


# ---- type names ---------------------------------------------------------------------------------------------------
def export_type_names(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """A type the hack renamed (not just re-cased: the retail names are upper case) gets the new name in `gTypesInfo`."""
    from . import text
    tree = Path(tree)
    rep: dict = {"changed": [], "difference_counts": {}}
    o = table_offset(rom, "gTypeNames")
    path = tree / "src/data/types_info.h"
    src = path.read_text()
    for t in range(18):
        p = o + NAME_LEN * t
        if p + NAME_LEN > rom.size:
            break
        nm = text.decode(rom.raw(p, NAME_LEN).split(b"\xff")[0]).strip()
        old = VANILLA["type_names"][t]
        const = ST["types"].get(str(t))
        if not nm or nm.lower() == old.lower() or const is None or any(c in nm for c in '"\\'):
            continue
        # a hack's abbreviation of the expansion's own word (Fight, Electr) is not a rename
        m = re.search(r"(\[" + const + r"\]\s*=\s*\{\s*\.name\s*=\s*_\(\")([^\"]*)(\"\))", src)
        if not m or m[2].lower().startswith(nm.lower()):
            continue
        rep["changed"].append(f"{const}: {m[2]} to {nm}")
        src = src[:m.start(2)] + nm + src[m.end(2):]
    if rep["changed"]:
        rep["difference_counts"]["type_names"] = len(rep["changed"])
        if not dry_run:
            path.write_text(src)
    return rep


# ---- shiny odds ---------------------------------------------------------------------------------------------------
def read_shiny_threshold(rom: Rom) -> int | None:
    """The hack's `shinyValue < N` limit, read from the `cmp r2, #N-1` retail code has in IsMonShiny; None when the code there
    is not that instruction any more (the hack rewrote the function)."""
    off = SLOTS.get(literals.version_key(rom), {}).get("shiny_cmp")
    if off is None or off + 2 > rom.size:
        return None
    if rom.u8(off + 1) != 0x2A:
        return None
    return rom.u8(off) + 1


def export_shiny_odds(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """SHINY_ODDS in include/constants/pokemon.h (the chance is SHINY_ODDS / 65536)."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    n = read_shiny_threshold(rom)
    if n is None:
        rep["skipped"] = "IsMonShiny no longer has the retail comparison"
        return rep
    path = tree / "include/constants/pokemon.h"
    src = path.read_text()
    m = re.search(r"(#define SHINY_ODDS )(\d+)", src)
    if not m:
        rep["skipped"] = "SHINY_ODDS not found in the tree"
        return rep
    rep["odds"] = f"{n}/65536"
    if n != 8 and n != int(m[2]):
        rep["difference_counts"]["shiny_odds"] = 1
        rep["changed"] = f"SHINY_ODDS {m[2]} to {n}"
        if not dry_run:
            path.write_text(src[:m.start(2)] + str(n) + src[m.end(2):])
    return rep


# ---- enemy sprite elevation ---------------------------------------------------------------------------------------
SPECIES_COUNT = 412        # FireRed's own species ids; later ids are the hack's own and have no fixed name


def export_enemy_elevation(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """How high above the ground each species' enemy sprite floats in battle (`gEnemyMonElevation`) into the species'
    `.enemyMonElevation`. Only species whose value differs from retail are written, and the whole expression is replaced (the
    expansion picks a value by P_GBA_STYLE_SPECIES_GFX; the ROM's value is written for both)."""
    from .export_species import TABLES, _blocks, aliases
    tree = Path(tree)
    o = table_offset(rom, "gEnemyMonElevation")
    van = VANILLA["elevation"]
    al = aliases(tree, "species.h", "SPECIES_")
    want: dict[str, int] = {}
    for sid in range(1, SPECIES_COUNT):
        if 252 <= sid <= 276 or o + sid >= rom.size:  # the unused slots between Celebi and Treecko
            continue
        n = TABLES["species"].get(str(sid))
        v = rom.u8(o + sid)
        if n and n != "SPECIES_NONE" and v != van[sid]:
            want[al.get(n, n)] = v
    diff: list[str] = []
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        parts, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            if name not in want:
                continue
            body = text[a:b]
            pat = re.compile(r"^( {1,8}\.enemyMonElevation\s*=\s*)(.*?)(,[ \t]*)$", re.M)
            if pat.search(body):
                if any(m[2].strip() != str(want[name]) for m in pat.finditer(body)):
                    diff.append(name)
                    parts.append(text[pos:a] + pat.sub(lambda m: m[1] + str(want[name]) + m[3], body))
                    pos = b
            elif want[name] != 0:  # the expansion leaves the field out when it is 0
                diff.append(name)
                at = re.search(r"^ {8}\.frontPicYOffset\s*=.*$", body, re.M)
                ins = f"        .enemyMonElevation = {want[name]},"
                body = body[:at.end()] + "\n" + ins + body[at.end():] if at else body + "\n" + ins
                parts.append(text[pos:a] + body)
                pos = b
        parts.append(text[pos:])
        if not dry_run and "".join(parts) != text:
            f.write_text("".join(parts))
    rep = {"differences": {"enemy_elevation": diff} if diff else {}, "species_wanted": len(want)}
    rep["difference_counts"] = {k: len(v) for k, v in rep["differences"].items()}
    return rep
