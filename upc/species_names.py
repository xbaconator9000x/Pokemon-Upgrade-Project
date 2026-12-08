"""Species identified by name.

A hack's species ids need not be FireRed's: Unbound and others number species past 412, and some reorder the ones below. The
expansion names every species (`.speciesName = _("Pikachu")`), and a hack's names table is readable, so a hack id is matched to
an expansion constant by name. The result replaces the id -> constant table that every exporter shares, so trainers, wild
encounters, scripts and learnsets all follow it.
"""
from __future__ import annotations

import re
from pathlib import Path

from . import firered, text
from .export import TABLES
from .rom import Rom, RomError

MAX_SPECIES = 2048
RENUMBERED: dict[int, str] = {}  # ids where this hack differs from the retail table, filled by apply(); scripts follow it
BATTLE_FORM = re.compile(r"_(MEGA|MEGA_[XYZ]|GMAX|PRIMAL)$")  # never the species a hack's plain name means


def norm(name: str) -> str:
    """Names compared without case, spaces or punctuation; the gender signs stay distinct (Nidoran)."""
    return re.sub(r"[^a-z0-9]", "", name.replace("♀", "f").replace("♂", "m").lower())


def tree_species(tree: Path, all_names: dict | None = None) -> dict[str, str]:
    """normalised name -> SPECIES_ constant of the expansion. A form (SPECIES_VENUSAUR_MEGA is also named Venusaur) loses to
    the base species: the one declared first in species.h."""
    order: dict[str, int] = {}
    sh = tree / "include/constants/species.h"
    if sh.exists():
        for i, c in enumerate(re.findall(r"#define\s+(SPECIES_\w+)\s", sh.read_text())):
            order.setdefault(c, i)
    based = {c for _, c in re.findall(r"(SPECIES_\w+)\s*=\s*(SPECIES_\w+)\s*,", sh.read_text())} if sh.exists() else set()
    out: dict[str, tuple[tuple[int, int, int], str]] = {}
    d = tree / "src/data/pokemon/species_info"
    for f in sorted(d.glob("*.h")) if d.exists() else []:
        t = f.read_text(errors="ignore")
        heads = list(re.finditer(r"^    \[(SPECIES_\w+)\]\s*=", t, re.M))
        for h, nxt in zip(heads, heads[1:] + [None]):
            body = t[h.end():nxt.start() if nxt else len(t)]
            body = re.split(r"^#define\b", body, maxsplit=1, flags=re.M)[0]  # a family macro between two entries is neither's
            n = re.search(r'\.speciesName\s*=\s*_\("([^"]*)"\)', body)  # the species' own name, up to the next species
            if not n:
                continue
            k = norm(n[1])
            if all_names is not None:
                all_names[h[1]] = k
            rank = (h[1] not in based, len(h[1]), order.get(h[1], 1 << 30))  # the base species: aliased as SPECIES_X, else the shortest name
            if k and (k not in out or rank < out[k][0]):
                out[k] = (rank, h[1])
    alias: dict[str, str] = {}  # SPECIES_CASTFORM = SPECIES_CASTFORM_NORMAL: the species info lives under the longer name
    if sh.exists():
        for a, c in re.findall(r"(SPECIES_\w+)\s*=\s*(SPECIES_\w+)\s*,", sh.read_text()):
            if a not in alias.values():
                alias.setdefault(c, a)
    if all_names is not None:
        for c, a in alias.items():
            if c in all_names:
                all_names.setdefault(a, all_names[c])
    return {k: (alias[v[1]] if v[1] in alias and len(alias[v[1]]) < len(v[1]) else v[1]) for k, v in out.items()}


def hack_names(rom: Rom) -> dict[int, str]:
    """id -> name from the hack's species names table, as far as it reads as names."""
    base = firered.anchor_species_names(rom)
    n = firered.SPECIES_NAME_LEN
    out: dict[int, str] = {}
    bad = 0
    for i in range(1, MAX_SPECIES):
        o = base + i * n
        if o + n > rom.size:
            break
        raw = rom.raw(o, n)
        end = raw.find(b"\xff")
        s = text.decode(raw[:end + 1]).strip() if end > 0 else ""
        if end <= 0 or not re.fullmatch(r"[A-Za-z0-9 .'’♀♂:!?\-é]+", s) or set(s) <= {"?", "-"}:
            bad += 1
            if i > 400 and bad >= 8:  # past the real names the table runs into other data
                break
            continue
        bad = 0
        out[i] = s
    return out


def species_count(rom: Rom) -> int:
    """Species entries (id 0 included) in the hack's data tables: as far as the names table reads as names, bounded by the
    unbroken run of the level-up learnset pointer table (a vanilla names table runs straight into the move names). Never below
    the retail 412, which is also the answer when either table cannot be found."""
    cached = getattr(rom, "_species_count", None)
    if cached is None:
        from . import firered_data
        cached = firered.NUM_SPECIES
        try:
            last = max(hack_names(rom), default=0)
            base = firered_data.anchor_level_up(rom)
            run = 0
            while run < MAX_SPECIES and rom.ptr_at(base + 4 * run) is not None:
                run += 1
            cached = max(cached, min(last + 1, run))
        except RomError:
            pass
        rom._species_count = cached
    return cached


def data_ids(rom: Rom, tree: Path, resolve, present) -> dict[int, str]:
    """id -> constant for the species data exporters. Retail ids go through `resolve` (the shared table). An added id counts
    only when its name matches an expansion species that no lower id already holds: hacks give their forms the base species'
    name, and a form's data must not land on the base species. `present` are the ids of the table being exported: when
    none of them is past retail there is nothing to add."""
    out = {i: c for i in range(1, firered.NUM_SPECIES) if (c := resolve(i))}
    if max(present, default=0) < firered.NUM_SPECIES:
        return out
    count = species_count(rom)
    from .export_species import aliases
    al = aliases(tree, "species.h", "SPECIES_")
    known, names = tree_species(tree), hack_names(rom)
    taken = set(out.values())
    for i in range(firered.NUM_SPECIES, count):
        c = known.get(norm(names[i])) if i in names else None
        if c and (c := al.get(c, c)) not in taken and not BATTLE_FORM.search(c):
            out[i] = c
            taken.add(c)
    return out


def _read_names(rom: Rom, base: int, size: int, first_gap: int, vanilla_cap: int, stride: int | None = None) -> dict[int, str]:
    """id -> name from a table of fixed-size names, until it runs into other data (past vanilla_cap only for title case tables)."""
    out: dict[int, str] = {}
    bad = 0
    upper = None
    for i in range(1, MAX_SPECIES):
        o = base + i * (stride or size)
        if o + size > rom.size:
            break
        raw = rom.raw(o, size)
        end = raw.find(b"\xff")
        s = text.decode(raw[:end + 1]).strip() if end > 0 else ""
        if end <= 0 or not re.fullmatch(r"[A-Za-z0-9 .'’♀♂:!?\-é/]+", s) or set(s) <= {"?", "-"}:
            bad += 1
            if i > first_gap and bad >= 8:
                break
            continue
        bad = 0
        if upper is None:
            upper = s.isupper()
        if upper and i >= vanilla_cap:  # a vanilla style table ends there; what follows is another table
            break
        out[i] = s
    return out


def _tree_names(files: list[Path], head: str, name: str, prefix: str) -> dict[str, str]:
    """normalised name -> constant, the shortest constant when several share a name."""
    out: dict[str, str] = {}
    for f in files:
        t = f.read_text(errors="ignore")
        heads = list(re.finditer(head, t, re.M))
        for h, nxt in zip(heads, heads[1:] + [None]):
            body = t[h.end():nxt.start() if nxt else len(t)]
            n = re.search(name, body)
            if n:
                k = norm(n[1])
                if k and (k not in out or len(h[1]) < len(out[k])):
                    out[k] = h[1]
    return out


def apply_moves(rom: Rom, tree: Path) -> dict:
    """Moves and abilities the same way: a hack's Gen 4+ ids are matched to the expansion's constants by name."""
    from . import export_species, firered_data
    rep: dict = {}
    sets = (("items", TABLES["items"], firered.anchor_items, 14, firered.NUM_ITEMS,
             [tree / "src/data/items.h"], r"^    \[(ITEM_\w+)\]\s*=", r'\.name\s*=\s*(?:ITEM_NAME|_)\("([^"]*)"\)'),
            ("moves", TABLES["moves"], firered.anchor_move_names, firered.MOVE_NAME_LEN, 355,
             [tree / "src/data/moves_info.h"], r"^    \[(MOVE_\w+)\]\s*=", r'\.name\s*=\s*COMPOUND_STRING\("([^"]*)"\)'),
            ("abilities", export_species.ST["abilities"], lambda r: firered.anchor_names(r, ["stench", "drizzle", "speed boost"], firered_data.ABILITY_NAME_LEN, "ability names"),
             firered_data.ABILITY_NAME_LEN, firered_data.NUM_ABILITIES,
             [tree / "src/data/abilities.h"], r"^    \[(ABILITY_\w+)\]\s*=", r'\.name\s*=\s*_\("([^"]*)"\)'))
    for kind, table, anchor, size, cap, files, head, name in sets:
        try:
            names = _read_names(rom, anchor(rom), size, cap, cap, firered.ITEM_STRUCT if kind == "items" else None)
        except RomError as e:
            rep[kind] = {"failed": str(e)}
            continue
        known = _tree_names([f for f in files if f.exists()], head, name, kind)
        r = rep[kind] = {"hack": len(names), "matched": 0, "renumbered": [], "unmatched": []}
        for i, nm in names.items():
            const = known.get(norm(nm))
            if const is None:
                if i >= cap:
                    r["unmatched"].append(f"{i} {nm}")
                continue
            r["matched"] += 1
            cur = table.get(str(i), "")
            if cur and norm(cur.split("_", 1)[-1]) == norm(nm):  # ITEM_UP_GRADE already is "Up-Grade"
                continue
            if table.get(str(i)) != const and norm(nm) != norm(known_name(known, cur)):
                r["renumbered"].append(f"{i} {nm} -> {const}")
                table[str(i)] = const
        r["renumbered"], r["unmatched"] = r["renumbered"][:300], r["unmatched"][:100]
    return rep


def known_name(known: dict[str, str], const: str | None) -> str:
    for k, c in known.items():
        if c == const:
            return k
    return ""


def apply(rom: Rom, tree: Path) -> dict:
    """Update the shared id -> constant table from the hack's names. Returns what changed."""
    names = hack_names(rom)
    if names.get(1, "").isupper():  # a vanilla style table: what follows the 411th name is another table
        names = {i: n for i, n in names.items() if i < species_count(rom)}
    of: dict[str, str] = {}
    known = tree_species(tree, of)
    table = TABLES["species"]
    rep: dict = {"hack_species": len(names), "matched": 0, "renumbered": [], "unmatched": []}
    RENUMBERED.clear()
    for i, nm in names.items():
        const = known.get(norm(nm))
        if const is None:
            if i >= firered.NUM_SPECIES:
                rep["unmatched"].append(f"{i} {nm}")
            continue
        rep["matched"] += 1
        cur = table.get(str(i), "")
        if of.get(cur) == norm(nm) or (cur and norm(cur.split("_", 1)[-1]) == norm(nm)):  # the id already holds that species
            continue
        if table.get(str(i)) != const:
            rep["renumbered"].append(f"{i} {nm} -> {const}")
            table[str(i)] = const
            RENUMBERED[i] = const
    rep["unmatched"] = rep["unmatched"][:200]
    rep["renumbered"] = rep["renumbered"][:400]
    return rep
