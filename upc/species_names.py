"""Species identified by name.

A hack's species ids need not be FireRed's: Unbound and others number species past 412, and some reorder the ones below. The
expansion names every species (`.speciesName = _("Pikachu")`), and a hack's names table is readable, so a hack id is matched to
an expansion constant by name. The result replaces the id -> constant table that every exporter shares, so trainers, wild
encounters, scripts and learnsets all follow it.
"""
from __future__ import annotations

import difflib
import json
import re
import struct
from pathlib import Path

from . import firered, text
from .export import TABLES
from .rom import Rom, RomError

MAX_SPECIES = 2048
RENUMBERED: dict[int, str] = {}  # ids where this hack differs from the retail table, filled by apply(); scripts follow it
BATTLE_FORM = re.compile(r"_(MEGA|MEGA_[XYZ]|GMAX|PRIMAL)$")  # never the species a hack's plain name means


def norm(name: str) -> str:
    """Names compared without case, spaces or punctuation; the gender signs stay distinct (Nidoran)."""
    return re.sub(r"[^a-z0-9]", "", name.replace("♀", "f").replace("♂", "m").replace("é", "e").replace("É", "e").replace("!", "exclamation").replace("?", "question").lower()
                  if re.fullmatch(r"(?i)unown ?[!?]", name) else name.replace("♀", "f").replace("♂", "m").lower().replace("é", "e"))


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
        done = getattr(rom, "_species_applied", False)     # apply() has told the forms apart
        c = TABLES["species"].get(str(i)) if done else None
        if c is None and not done:
            c = known.get(norm(names[i])) if i in names else None
            c = None if c and BATTLE_FORM.search(c) else c
        if c and (c := al.get(c, c)) not in taken:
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
        s = firered.long_name(rom, o) or s
        end = max(end, 1) if firered.long_name(rom, o) else end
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
    past = [i for i in out if i >= vanilla_cap]
    if len(past) < 3:                    # text after a table that did not grow ("Buy")
        for i in past:
            del out[i]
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


LOST: dict[int, str] = {}                    # species ids without an entry of their own yet -> the species they are a form of
TABLES0 = {k: dict(TABLES[k]) for k in ("species", "moves", "items")}   # as FireRed numbers them
OWN: dict[str, set[int]] = {}        # ids below FireRed's count that hold something of the hack's own, filled by apply()


def before(kind: str, i: int) -> int | None:
    """The id in plain FireRed of what the hack has at this id, None when FireRed has no such thing. `--modernise` compares a hack with
    FireRed, and Plusle at number 249 is to be compared with FireRed's Plusle, not with its Lugia."""
    now, was = TABLES[kind].get(str(i)), TABLES0[kind]
    if i in OWN.get(kind, ()):
        return None
    if now == was.get(str(i)):
        return i if now else None
    return next((int(k) for k, c in was.items() if c == now), None) if now else None


def unmoved(kind: str, ids) -> bool:
    """Do these ids still mean what they mean in plain FireRed?"""
    return all(not i or before(kind, i) == i for i in ids)


def _own(kind: str, ids: set[int], known: int) -> None:
    """A translation names everything anew: then the names tell nothing."""
    OWN[kind] = ids if len(ids) <= known else set()
SHORT = json.loads((Path(__file__).parent / "data/cfru_names.json").read_text())
ALIAS = json.loads((Path(__file__).parent / "data/name_aliases.json").read_text())
BLANK: set[int] = set()                      # item numbers the hack left without a name: another number may hold the item itself
SHORTENED: dict[str, set[int]] = {}          # kind -> ids whose name is a short form: the port keeps the full one
UNMATCHED: dict[str, dict[int, str]] = {}   # kind -> {id: name} of what the expansion does not have (upc/export_new.py makes entries for them)


def _words(name: str) -> list[str]:
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+", re.sub(r"['’]", "", name))]


def shortened(name: str, full: dict[str, str]) -> str | None:
    """The constant whose name `name` shortens to fit the ROM's field ("HiHorsepower", "Kow. Cleave", "Toxic Mem."), when only one
    does. `full`: display name -> constant. Every word must abbreviate the word in its place, from the same first letter."""
    ws, got = _words(name), set()
    if sum(map(len, ws)) < 7:
        return None

    def fits(short: str, word: str) -> bool:
        it = iter(word)
        return short[0] == word[0] and all(c in it for c in short) and (len(short) >= 2 or len(word) == 1)
    for n, c in full.items():
        vs = _words(n)
        if len(vs) == len(ws) and len(vs) > 1 and all(map(fits, ws, vs)) and any(a == b for a, b in zip(ws, vs)) or len(vs) == len(ws) > 1 and "." in name and all(map(fits, ws, vs)):
            got.add(c)
    return got.pop() if len(got) == 1 else None


def _display_names(files: list[Path], head: str, name: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for f in files:
        t = f.read_text(errors="ignore")
        heads = list(re.finditer(head, t, re.M))
        for h, nxt in zip(heads, heads[1:] + [None]):
            n = re.search(name, t[h.end():nxt.start() if nxt else len(t)])
            if n:
                out.setdefault(n[1], h[1])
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
            at = anchor(rom)
            if kind == "abilities":
                size = firered_data.ability_name_size(rom, at)
            names = _read_names(rom, at, size, cap, cap, firered.ITEM_STRUCT if kind == "items" else None)
        except RomError as e:
            rep[kind] = {"failed": str(e)}
            continue
        known = _tree_names([f for f in files if f.exists()], head, name, kind)
        r = rep[kind] = {"hack": len(names), "matched": 0, "renumbered": [], "unmatched": [], "shortened": []}
        if kind == "abilities":
            names = {i: nm for i, nm in names.items() if i < 256}           # an ability number is a byte
        if kind != "abilities":
            setattr(rom, "_move_count" if kind == "moves" else "_item_count", max(names, default=0) + 1)
        shown = _display_names([f for f in files if f.exists()], head, name)
        prefix = kind[:-1].upper().replace("ABILITIE", "ABILITY")
        consts = set(re.findall(rf"\b({prefix}_\w+)", (tree / f"include/constants/{kind}.h").read_text()))
        end = next((i for i, nm in names.items() if nm == "Z-Move 1"), None)      # from here on CFRU's table has Z-Moves and Max Moves
        names = {i: nm for i, nm in names.items() if end is None or i < end}
        rows = _move_rows(rom, names) if kind == "moves" else {}
        types = _move_types(tree) if kind == "moves" else {}
        direct = {c for nm in names.values() if (c := known.get(norm(nm)))}
        lost = UNMATCHED[kind] = {}
        SHORTENED[kind], own = set(), set()
        for i, nm in names.items():
            const = known.get(norm(nm))
            if const is None:
                cur = table.get(str(i))
                k = norm(nm)
                const = ALIAS.get(kind, {}).get(k)
                if const is None and (i >= cap or cur not in consts):      # a vanilla entry the hack renamed keeps its place
                    const = SHORT.get(kind, {}).get(k) or shortened(nm, shown)
                    if const and kind == "moves" and types.get(const) != rows.get(i, {}).get("type_name"):
                        const = None
                if const in direct or const not in consts:
                    const = None
                if const:
                    r["shortened"].append(f"{i} {nm} = {const}")
                    SHORTENED.setdefault(kind, set()).add(i)
            if const is None:
                if set(nm) <= {"."} or nm.startswith("TM") and nm[2:].isdigit() or nm.startswith("HM") and nm[2:].isdigit():
                    continue
                if re.match(r"FREE ?SPACE|PLACEHOLDER|DON.?T USE|NOP$|CACOPHONY$", nm.strip("- ").upper()):
                    continue
                if i < cap and norm((table.get(str(i)) or "_").split("_", 1)[-1]) == norm(nm):       # FireRed's own (Cacophony)
                    continue
                if i >= cap or table.get(str(i)) not in consts:
                    r["unmatched"].append(f"{i} {nm}")
                    lost[i] = nm
                elif i and not set(nm) <= {"?"}:
                    own.add(i)
                continue
            r["matched"] += 1
            cur = table.get(str(i), "")
            if cur and norm(cur.split("_", 1)[-1]) == norm(nm):  # ITEM_UP_GRADE already is "Up-Grade"
                continue
            if table.get(str(i)) != const and norm(nm) != norm(known_name(known, cur)):
                r["renumbered"].append(f"{i} {nm} -> {const}")
                table[str(i)] = const
        _own(kind, own, r["matched"])
        # an entry whose constant now belongs to another id (Ghost Grey's third room key) is one of the hack's own
        owner = {table[str(i)]: i for i in names if i not in lost and str(i) in table and (known.get(norm(names[i])) or ALIAS.get(kind, {}).get(norm(names[i]))) == table[str(i)]}
        for i, nm in names.items():
            c = table.get(str(i))
            if i not in lost and owner.get(c, i) != i and norm(nm) != norm(names[owner[c]]):
                lost[i] = nm
                table.pop(str(i))
                r["unmatched"].append(f"{i} {nm}")
        if kind == "items":
            BLANK.clear()
            BLANK.update(int(i) for i in table if int(i) < cap and norm(names.get(int(i), "")) in ("", "nop"))
            # a treasure and a key item of one name (Odyssey's Sapphire and FireRed's) are two items
            try:
                pocket = {x["id"]: x["pocket"] for x in firered.read_items(rom, firered.item_count(rom))}
            except (RomError, IndexError, struct.error):
                pocket = {}
            first: dict[str, int] = {}
            for i in sorted(names, key=lambda i: (TABLES0["items"].get(str(i)) != table.get(str(i)), i)):
                c = table.get(str(i))
                if c is None or i in lost or i in BLANK:
                    continue
                j = first.setdefault(c, i)
                if j != i and (pocket.get(i) == 2) != (pocket.get(j) == 2):
                    lost[i] = names[i]
                    table.pop(str(i))
                    r["unmatched"].append(f"{i} {names[i]} (another item than {j})")
        r["renumbered"], r["unmatched"] = r["renumbered"][:300], r["unmatched"][:200]
    return rep


def _move_rows(rom: Rom, names: dict[int, str]) -> dict[int, dict]:
    """The hack's move data for every named id, with the type as the expansion's constant."""
    from .export_species import ST
    try:
        return {m["id"]: {**m, "type_name": ST["types"].get(str(m["type"]))} for m in firered.read_moves(rom, max(names, default=0) + 1)}
    except RomError:
        return {}


def _move_types(tree: Path) -> dict[str, str]:
    t = (tree / "src/data/moves_info.h").read_text()
    heads = list(re.finditer(r"^    \[(MOVE_\w+)\]\s*=", t, re.M))
    out = {}
    for h, nxt in zip(heads, heads[1:] + [None]):
        if m := re.search(r"^\s*\.type\s*=.*?(TYPE_\w+),", t[h.end():nxt.start() if nxt else len(t)], re.M):
            out[h[1]] = m[1]
    return out


def known_name(known: dict[str, str], const: str | None) -> str:
    for k, c in known.items():
        if c == const:
            return k
    return ""


def _constants(tree: Path) -> set[str]:
    p = tree / "include/constants/species.h"
    return set(re.findall(r"\b(SPECIES_\w+)", p.read_text())) if p.exists() else set()


def _dpe_ids(tree: Path, names: dict[int, str]) -> dict[int, str]:
    """{id: constant} for a hack whose species are numbered as in the Dynamic Pokemon Expansion: there the number tells the form."""
    table = {int(k): v for k, v in json.loads((Path(__file__).parent / "data/dpe_species.json").read_text()).items()}
    consts = _constants(tree)

    def fits(i: int) -> bool:
        k = norm(names[i])
        c = table[i][len("SPECIES_"):].replace("_", "").lower()
        return c.startswith(k[:6]) or k.startswith("unown") and c.startswith("unown")
    seen = [i for i in names if 440 <= i <= 1000 and i in table]
    if len(seen) < 300 or sum(map(fits, seen)) < 0.9 * len(seen):
        return {}
    return {i: table[i] for i in names if i >= firered.NUM_SPECIES and i in table and table[i] in consts and fits(i)}


def _stats(tree: Path) -> dict[str, tuple]:
    """constant -> (types, six base stats) from the expansion's species_info files, where they can be worked out."""
    from .export_species import _blocks, config_values, evaluate
    env, out = config_values(tree), {}
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        t = f.read_text()
        for name, a, b in _blocks(t, "SPECIES_"):
            body = t[a:b]
            vals = []
            for k in ("HP", "Attack", "Defense", "Speed", "SpAttack", "SpDefense"):
                m = re.search(rf"\.base{k}\s*=\s*(.*?),[ \t]*$", body, re.M)
                v = evaluate(m[1], env) if m else None
                vals.append(v if isinstance(v, int) else None)
            m = re.search(r"\.types\s*=\s*MON_TYPES\(([^)]*)\)", body)
            if m and None not in vals:
                ty = re.findall(r"TYPE_\w+", m[1])
                out[name] = (frozenset(ty), tuple(vals))
    return out


HAS_FORMS = re.compile(r"SPECIES_(UNOWN|CASTFORM|DEOXYS|NINCADA|SHEDINJA|EGG|NONE)")


class _Looks:
    """The hack's pictures, read when they are asked for, and the species the expansion draws a female of."""
    def __init__(self, rom: Rom, tree: Path):
        self.rom, self.pics = rom, None
        text = "".join(p.read_text() for p in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")))
        self.sexes = {m[1] for m in re.finditer(r"^    \[(SPECIES_\w+)\] =\n    \{\n(.*?)^    \},", text, re.S | re.M) if re.search(r"\.(?:front|icon)\w*Female", m[2])}

    def differ(self, a: int, b: int) -> bool:
        if self.pics is None:
            from . import firered_gfx
            try:
                self.pics = firered_gfx.read_species_graphics(self.rom, firered.species_count(self.rom))
            except (RomError, IndexError, struct.error, ValueError):
                self.pics = {}
        x, y = (self.pics.get(i, {}).get("front") for i in (a, b))
        return x is not None and y is not None and x != y


def _tell_apart(rom: Rom, tree: Path, names: dict[int, str], table: dict, consts: set[str], own: set[int], rep: dict) -> None:
    """No two ids may share a constant. Forms carry their species' name, so types and stats say which form an id is. A species of the
    hack's own whose slot now belongs to another id gets the constant of a species the hack dropped."""
    from .export_species import ST, aliases
    al = aliases(tree, "species.h", "SPECIES_")
    LOST.clear()
    held: dict[str, list[int]] = {}
    for i in sorted(names):
        if c := table.get(str(i)):
            held.setdefault(al.get(c, c), []).append(i)
    for c, ids in held.items():           # the id FireRed gave the species comes first: it is the species, the others its forms
        ids.sort(key=lambda i: (al.get(was := TABLES0["species"].get(str(i)), was) != c, i))
    twice = {c: ids for c, ids in held.items() if len(ids) > 1}
    for i in own:
        # FireRed's 25 empty places after Celebi (old Unown) have no entry in the expansion; hacks keep people and pictures there
        if (i >= firered.NUM_SPECIES or 252 <= i <= 276) and norm(names[i]) not in ("badegg", "egg", "missingno", "") and i < max(species_count(rom), firered.NUM_SPECIES):
            LOST[i] = ""
    if not twice:
        return
    stats, looks = _stats(tree), _Looks(rom, tree)
    try:
        rows = {s["id"]: s for s in firered.read_species(rom, max(names) + 1)}
    except (RomError, IndexError):
        return
    row = lambda i: (frozenset(ST["types"].get(str(rows[i][k]), "?") for k in ("type1", "type2")),
                     tuple(rows[i][k] for k in ("hp", "attack", "defense", "speed", "sp_attack", "sp_defense")))

    def far(i: int, c: str) -> int:
        if c not in stats or i not in rows:
            return 999
        (t, v), (u, w) = row(i), stats[c]
        return sum(abs(a - b) for a, b in zip(v, w)) + 80 * (t != u)
    # what a Pokemon evolves into is no battle form, and what it Gigantamaxes into is one
    grown: set[int] = set()
    try:
        from .firered_data import FORM_CHANGE_METHODS, read_evolutions
        if max(names) >= firered.NUM_SPECIES:
            grown = {e["species"] for lst in read_evolutions(rom).values() for e in lst if e["method"] not in FORM_CHANGE_METHODS}
    except (RomError, IndexError, struct.error):
        pass
    lost: list[int] = []
    rep["forms"], rep["moved_to_free_slot"] = [], []
    for c, ids in twice.items():
        named = [i for i in ids if i not in own]
        lost += [i for i in ids if i in own and named or i in own and i != ids[0]]
        if len(named) < 2:
            continue
        root = next((c[:j] for j in range(len("SPECIES_"), len(c)) if c[j] == "_" and c[:j] in consts), c)
        ours = root.replace("SPECIES_", "SPECIES_UPC_", 1)             # in a tree that is already ported (the save converter reads one)
        forms = {al.get(x, x) for x in consts if x.startswith(root + "_") or x == ours or x.startswith(ours + "_")} & set(stats) | {c}
        free = forms - {k for k in held if k != c}
        for i in named[1:]:                            # the first holds the species itself
            fit = {x for x in free if not (i in grown and BATTLE_FORM.search(x))}
            best = min(sorted(fit - {c}), key=lambda x: (far(i, x), not x.endswith("_GMAX")), default=None)
            here, there = far(i, c), far(i, best) if best else 999
            if i >= firered.NUM_SPECIES and here <= 20 and here <= there and not (best and here == there and best.endswith("_GMAX")):
                if best and here == there and c not in looks.sexes and looks.differ(ids[0], i):
                    here += 1                          # the same numbers under another picture: a form that only looks different (Toxtricity's)
                else:
                    continue                           # a second number for the same Pokemon, or the female
            if here < there:
                there = 999
            if there <= 100 or len(free - {c}) == 1 and there <= 300:
                table[str(i)] = best
                RENUMBERED[i] = best
                free.discard(best)
                rep["forms"].append(f"{i} {names[i]} -> {best}")
            else:
                lost.append(i)
    used = {al.get(c, c) for i in names if i not in lost and (c := table.get(str(i)))}
    spare = [c for i in range(1, firered.NUM_SPECIES) if (c := TABLES0["species"].get(str(i))) and al.get(c, c) not in used and not HAS_FORMS.match(c) and c in consts]
    for i in sorted(lost):
        if i < firered.NUM_SPECIES and spare:
            c = spare.pop(0)
            table[str(i)] = c
            RENUMBERED[i] = c
            OWN.setdefault("species", set()).add(i)       # nothing of the species that had the place may stay
            rep["moved_to_free_slot"].append(f"{i} {names[i]} -> {c}")
        else:
            LOST[i] = table.pop(str(i), "")
            rep["unmatched"].append(f"{i} {names[i]} (a form the expansion does not have)")


def apply(rom: Rom, tree: Path) -> dict:
    """Update the shared id -> constant table from the hack's names. Returns what changed."""
    names = hack_names(rom)
    dpe = _dpe_ids(tree, names)
    if names.get(1, "").isupper():  # a vanilla style table: what follows the 411th name is another table
        names = {i: n for i, n in names.items() if i < species_count(rom)}
    of: dict[str, str] = {}
    known = tree_species(tree, of)
    table = TABLES["species"]
    rep: dict = {"hack_species": len(names), "matched": 0, "renumbered": [], "unmatched": []}
    RENUMBERED.clear()
    rom._species_applied = True
    consts = _constants(tree)
    flat = {c[len("SPECIES_"):].replace("_", "").lower(): c for c in consts}
    singles = {k: c for k, c in flat.items() if not any(c[:j] in consts for j, ch in enumerate(c) if ch == "_" and j > len("SPECIES_"))}
    own: set[int] = set()          # ids whose name the expansion does not know
    for i, nm in names.items():
        const = dpe.get(i) or known.get(norm(nm)) or flat.get(norm(nm))
        if const is None and (i >= firered.NUM_SPECIES or "." in nm) and len(norm(nm)) >= 7:        # "Fletchindr", "Crabminble"
            k = norm(nm)
            close = difflib.get_close_matches(k, [x for x in singles if x[0] == k[0]], 2, 0.8)
            const = singles[close[0]] if close and (len(close) == 1 or difflib.SequenceMatcher(None, k, close[0]).ratio() - difflib.SequenceMatcher(None, k, close[1]).ratio() > 0.05) else None
        if const is None:
            own.add(i)
            if i >= firered.NUM_SPECIES:
                rep["unmatched"].append(f"{i} {nm}")
            continue
        rep["matched"] += 1
        cur = table.get(str(i), "")
        if i not in dpe and of.get(cur) == norm(nm) or (cur and norm(cur.split("_", 1)[-1]) == norm(nm)):  # the id already holds that species
            continue
        if table.get(str(i)) != const:
            rep["renumbered"].append(f"{i} {nm} -> {const}")
            table[str(i)] = const
            RENUMBERED[i] = const
    _own("species", {i for i in own if i < firered.NUM_SPECIES and not re.fullmatch(r"\?*", names[i])}, rep["matched"])
    if names:
        _tell_apart(rom, tree, names, table, consts, own, rep)
    rep["unmatched"] = rep["unmatched"][:200]
    rep["renumbered"] = rep["renumbered"][:400]
    return rep
