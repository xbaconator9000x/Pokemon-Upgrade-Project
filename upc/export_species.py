"""Slice 3 exporter: species, moves and item values from a FireRed ROM, written into the expansion's own data files.

The expansion has one table per kind for all its games (src/data/pokemon/species_info/gen_*_families.h,
src/data/moves_info.h, src/data/items.h), there is no FRLG-only copy. So the exporter edits those files in place,
field by field, for the species, moves and items that have a counterpart in the ROM, and only when asked for
(`--species`, `--moves`, `--items`). A hack's values therefore override the expansion's modernised ones and vanilla
FireRed values replace them. With `dry_run` nothing is written and the report lists every field where the ROM and the
tree disagree: for a vanilla FireRed ROM that is exactly the expansion's own changes (docs/progress notes list them).

Fields written (all plain numbers or constants):
  species  base stats, types, catch rate, exp yield, EV yield, gender ratio, egg cycles, friendship, growth rate,
           egg groups, the first two abilities (the third slot, a hidden ability, is left alone)
  moves    power, type, accuracy, pp, priority
  items    price
Not written (reported as gaps): names, level-up learnsets, TM/HM and tutor compatibility, evolutions, move effects and
flags, item hold effects and field use, held items of wild species, dex data, graphics.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from .export import TABLES, second_item
from .rom import Rom

ST = json.loads((Path(__file__).parent / "data" / "species_tables.json").read_text())
ABILITIES0 = dict(ST["abilities"])       # as FireRed numbers them
EV_FIELDS = [("evYield_HP", 0), ("evYield_Attack", 2), ("evYield_Defense", 4), ("evYield_Speed", 6),
             ("evYield_SpAttack", 8), ("evYield_SpDefense", 10)]  # (field, bit offset in the FireRed u16)
MACROS = {"MON_MALE": 0, "MON_FEMALE": 254, "MON_GENDERLESS": 255}


def config_values(tree: Path) -> dict:
    """#define NAME value (raw text or int) from the tree's config and constants, plus GEN_N, the growth rate and
    ability constants, and the gender macros. `evaluate` resolves the text lazily."""
    env: dict = {}
    for sub in ("include/config", "include/constants"):
        for p in (tree / sub).glob("*.h"):
            for m in re.finditer(r"^#define (\w+)\s+(.+?)\s*(?://.*)?$", p.read_text(), re.M):
                env.setdefault(m[1], m[2].strip())
    for p in (tree / "include/constants").glob("*.h"):
        for m in re.finditer(r"\b(GEN_\w+)\s*=\s*(\d+)", p.read_text()):
            env[m[1]] = int(m[2])
    for i, n in ST["growth_rates"].items():  # an enum in the expansion; only equality with the ROM's id matters
        env[n] = int(i)
    env.update(MACROS)
    env.update({"TRUE": 1, "FALSE": 0})
    return env


def _top_split(e: str, ops: tuple[str, ...]):
    """Split at the first top-level (outside parentheses) occurrence of any of `ops`; returns (left, op, right) or None."""
    d = 0
    for i, c in enumerate(e):
        if c == "(":
            d += 1
        elif c == ")":
            d -= 1
        elif d == 0:
            for op in ops:
                if e.startswith(op, i):
                    return e[:i], op, e[i + len(op):]
    return None


def _strip_parens(e: str) -> str:
    e = e.strip()
    while e.startswith("(") and e.endswith(")"):
        d = 0
        for i, c in enumerate(e):
            d += (c == "(") - (c == ")")
            if d == 0 and i < len(e) - 1:
                return e
        e = e[1:-1].strip()
    return e


def evaluate(expr: str, env: dict, depth: int = 0) -> int | None:
    """Value of a field expression the expansion uses: a number, a known constant or define, `cond ? x : y` with
    comparisons joined by || and &&, PERCENT_FEMALE(p). None if it cannot be evaluated here."""
    if depth > 12:
        return None
    e = _strip_parens(expr.strip().rstrip(","))
    q = _top_split(e, ("?",))
    if q:
        rest = _top_split(q[2], (":",))
        if not rest:
            return None
        c = _cond(q[0], env, depth + 1)
        return None if c is None else evaluate(rest[0] if c else rest[2], env, depth + 1)
    if _top_split(e, (">=", "<=", "==", "!=", "&&", "||")):
        c = _cond(e, env, depth + 1)
        return None if c is None else int(c)
    m = re.fullmatch(r"MON_COORDS_SIZE\((\d+),\s*(\d+)\)", e)
    if m:
        return ((int(m[1]) + 7) // 8) << 4 | ((int(m[2]) + 7) // 8)
    m = re.fullmatch(r"PERCENT_FEMALE\(([\d.]+)\)", e)
    if m:
        return min(254, int(float(m[1]) * 255 / 100))
    if re.fullmatch(r"-?\d+", e):
        return int(e)
    v = env.get(e)
    if isinstance(v, int):
        return v
    return evaluate(v, env, depth + 1) if isinstance(v, str) else None


def _cond(c: str, env: dict, depth: int):
    c = _strip_parens(c)
    for op, fn in (("||", any), ("&&", all)):
        parts = []
        rest = c
        while True:
            sp = _top_split(rest, (op,))
            if not sp:
                parts.append(rest)
                break
            parts.append(sp[0])
            rest = sp[2]
        if len(parts) > 1:
            vals = [_cond(x, env, depth + 1) for x in parts]
            return None if None in vals else fn(vals)
    sp = _top_split(c, (">=", "<=", "==", "!=", ">", "<"))
    if not sp:
        v = evaluate(c, env, depth + 1)
        return None if v is None else bool(v)
    a, b = evaluate(sp[0], env, depth + 1), evaluate(sp[2], env, depth + 1)
    if a is None or b is None:
        return None
    return {">=": a >= b, "<=": a <= b, "==": a == b, "!=": a != b, ">": a > b, "<": a < b}[sp[1]]


def aliases(tree: Path, header: str, prefix: str) -> dict[str, str]:
    """`MOVE_HI_JUMP_KICK = MOVE_HIGH_JUMP_KICK` style renames in the expansion's constants: old name -> current name."""
    p = tree / "include/constants" / header
    if not p.exists():
        return {}
    return {m[1]: m[2] for m in re.finditer(r"^\s*(" + prefix + r"\w+)\s*=\s*(" + prefix + r"\w+)\s*,", p.read_text(), re.M)}


def _blocks(text: str, prefix: str):
    """Yield (name, start, end) of every `    [PREFIX_X] =\\n    { ... \\n    },` block (top-level table entries)."""
    for m in re.finditer(r"^    \[(" + prefix + r"\w+)\]\s*=\s*\n    \{\n", text, re.M):
        e = re.compile(r"\n(?:    )?\},").search(text, m.end())      # one entry of the expansion closes at the margin
        if not e:
            continue
        end = e.start()
        yield m[1], m.end(), end


def _field_lines(body: str, field: str):
    # top-level fields only (indent 8 or less); the same names nest deeper, e.g. `.accuracy` inside ADDITIONAL_EFFECTS
    return list(re.finditer(r"^( {1,8})\." + field + r"\s*=\s*(.*?),[ \t]*$", body, re.M))


def _set(body: str, field: str, value: str, report: dict, kind: str, name: str, rom_value: int | None, env: dict, dry: bool):
    """Replace every `.field = ...,` line in the block body. Returns the new body; records a difference."""
    lines = _field_lines(body, field)
    if not lines:
        report.setdefault("field_absent", {}).setdefault(field, []).append(name)
        return body
    differs = False
    for m in lines:
        cur = evaluate(m[2], env)
        if cur is None:
            report.setdefault("unevaluated", []).append(f"{name}.{field} = {m[2]}")
            differs = True
        elif rom_value is not None and cur != rom_value:
            differs = True
    if differs:
        report.setdefault("differences", {}).setdefault(field, []).append(name)
    # "the same" by a config's choice of generation is only the same until a later step changes that config: the number itself is written
    if dry or not differs and (rom_value is None or all(m[2].strip() == value or re.fullmatch(r"-?\d+", m[2].strip()) for m in lines)):
        return body
    return re.sub(r"^( {1,8}\." + field + r"\s*=\s*)(.*?)(,[ \t]*)$", lambda m: m[1] + value + m[3], body, flags=re.M)


def _types_expr(t1: int, t2: int) -> str | None:
    a, b = ST["types"].get(str(t1)), ST["types"].get(str(t2))
    if a is None or b is None:
        return None
    return f"MON_TYPES({a})" if a == b else f"MON_TYPES({a}, {b})"


def _types_of(body: str) -> list[str]:
    m = re.search(r"\.types\s*=\s*MON_TYPES\(([^)]*)\)", body)
    return [x.strip() for x in m[1].split(",")] if m else []


def export_species(rom: Rom, tree: Path, dry_run: bool = False, base: Rom | None = None) -> dict:
    from . import cfru_exp, firered, species_names
    tree = Path(tree)
    env = config_values(tree)
    rep: dict = {"skipped_no_name": [], "not_in_tree": []}
    by_name = {}
    al = aliases(tree, "species.h", "SPECIES_")
    def resolve(i):
        n = TABLES["species"].get(str(i))
        return al.get(n, n) if n and n != "SPECIES_NONE" else None
    species = firered.read_species(rom)
    cfru_exp.yields(bytes(getattr(rom, "data", b"")), species)
    hidden = sum(bool(s.get("hidden_ability")) for s in species) > 300        # CFRU keeps the third ability in a byte FireRed leaves empty
    bsp = {s["id"]: s for s in firered.read_species(base, len(species))} if base else {}  # delta mode: only what the hack changed
    ids = species_names.data_ids(rom, tree, resolve, [s["id"] for s in species])
    for s in species:
        if s["id"] in ids:
            by_name[ids[s["id"]]] = s
        elif s["id"] and not s["name"].startswith("?"):
            rep["skipped_no_name"].append(s["id"])
    seen = set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            s = by_name.get(name)
            if s is None:
                continue
            seen.add(name)
            body = text[a:b]
            sb = bsp.get(species_names.before("species", s["id"]))
            def same(*keys):
                return bool(sb) and all(sb[k] == s[k] for k in keys)
            for field, key in (("baseHP", "hp"), ("baseAttack", "attack"), ("baseDefense", "defense"), ("baseSpeed", "speed"),
                               ("baseSpAttack", "sp_attack"), ("baseSpDefense", "sp_defense"), ("catchRate", "catch_rate"),
                               ("expYield", "exp_yield"), ("eggCycles", "egg_cycles"), ("friendship", "friendship")):
                if not same(key):
                    body = _set(body, field, str(s[key]), rep, "species", name, s[key], env, dry_run)
            g = s["gender_ratio"]
            if not same("gender_ratio"):
              body = _set(body, "genderRatio", {0: "MON_MALE", 254: "MON_FEMALE", 255: "MON_GENDERLESS"}.get(g, str(g)), rep,
                        "species", name, g, env, dry_run)
            gr = ST["growth_rates"].get(str(s["growth_rate"]))
            if gr and not same("growth_rate"):
                body = _set(body, "growthRate", gr, rep, "species", name, env.get(gr), env, dry_run)
            # types, egg groups, abilities are constant lists
            want = _types_expr(s["type1"], s["type2"])
            if want and not same("type1", "type2"):
                cur = _types_of(body)
                exp = [ST["types"][str(s["type1"])], ST["types"][str(s["type2"])]]
                exp = exp[:1] if exp[0] == exp[1] else exp
                if cur and cur != exp and not (len(cur) == 2 and cur[0] == cur[1] and exp == cur[:1]):
                    rep.setdefault("differences", {}).setdefault("types", []).append(name)
                    if not dry_run:
                        body = re.sub(r"\.types\s*=\s*MON_TYPES\([^)]*\)", ".types = " + want, body)
            e1, e2 = ST["egg_groups"].get(str(s["egg_group1"])), ST["egg_groups"].get(str(s["egg_group2"]))
            m = re.search(r"\.eggGroups\s*=\s*MON_EGG_GROUPS\(([^)]*)\)", body)
            if m and e1 and e2 and not same("egg_group1", "egg_group2"):
                cur = [x.strip() for x in m[1].split(",")]
                exp = [e1, e2]
                if cur != exp and not (cur == [e1] and e1 == e2):
                    rep.setdefault("differences", {}).setdefault("eggGroups", []).append(name)
                    if not dry_run:
                        body = body.replace(m[0], f".eggGroups = MON_EGG_GROUPS({e1}, {e2})")
            m = re.search(r"\.abilities\s*=\s*\{\s*(\w+)\s*,\s*(\w+)\s*,\s*(\w+)\s*\}", body)
            a1, a2 = ST["abilities"].get(str(s["ability1"])), ST["abilities"].get(str(s["ability2"]))
            a3 = ST["abilities"].get(str(s.get("hidden_ability") or "")) if hidden else None
            if m and a1 and a2 and (not same("ability1", "ability2") or a3 or any(ST["abilities"].get(str(s[k])) != ABILITIES0.get(str(s[k])) for k in ("ability1", "ability2"))) and [m[1], m[2], m[3]] != [a1, a2, a3 or m[3]]:
                rep.setdefault("differences", {}).setdefault("abilities", []).append(name)
                if not dry_run:
                    body = body.replace(m[0], f".abilities = {{ {a1}, {a2}, {a3 or m[3]} }}")
            ev = s["ev_yield"]
            for fld, sh in EV_FIELDS:
                if same("ev_yield"):
                    break
                want = ev >> sh & 3
                lines = _field_lines(body, fld)
                if lines:
                    body = _set(body, fld, str(want), rep, "species", name, want, env, dry_run)
                elif want:
                    rep.setdefault("differences", {}).setdefault(fld, []).append(name)
                    if not dry_run:  # the field is absent in the stock block: add it before the catch rate
                        body = re.sub(r"^( {1,8}\.catchRate\s*=)", f"        .{fld} = {want},\n" + r"\1", body, count=1, flags=re.M)
            out.append(text[pos:a] + body)
            pos = b
        out.append(text[pos:])
        if not dry_run and "".join(out) != text:
            f.write_text("".join(out))
    rep["not_in_tree"] = sorted(set(by_name) - seen)
    rep["species_matched"] = len(seen)
    rep["skipped_no_name"] = rep["skipped_no_name"][:100]
    return _summarise(rep)


# FireRed move target bits -> the expansion's constants (the expansion splits some of them; any of the listed ones is equal)
TARGET_FR = {0: ("TARGET_SELECTED", {"TARGET_SELECTED", "TARGET_SMART", "TARGET_OPPONENT"}),
             1: ("TARGET_DEPENDS", {"TARGET_DEPENDS"}),
             2: ("TARGET_USER_OR_ALLY", {"TARGET_USER_OR_ALLY"}),
             4: ("TARGET_RANDOM", {"TARGET_RANDOM"}),
             8: ("TARGET_BOTH", {"TARGET_BOTH"}),
             16: ("TARGET_USER", {"TARGET_USER", "TARGET_FIELD", "TARGET_ALL_BATTLERS", "TARGET_USER_AND_ALLY", "TARGET_ALLY"}),
             32: ("TARGET_FOES_AND_ALLY", {"TARGET_FOES_AND_ALLY"}),
             64: ("TARGET_OPPONENTS_FIELD", {"TARGET_OPPONENTS_FIELD"})}
# FireRed flag bit -> (expansion field, true when the bit is set?)
MOVE_FLAGS = [("makesContact", 1, True), ("ignoresProtect", 2, False), ("magicCoatAffected", 4, True),
              ("snatchAffected", 8, True), ("mirrorMoveBanned", 16, False)]
# King's Rock: the expansion lists the moves that ignore it, FireRed the moves it affects (bit 32); only damaging moves
# are compared, the expansion never applies King's Rock to a status move whatever the flag says.
KINGS_ROCK_BIT = 32


def _bool_field(body: str, field: str, want: bool, rep: dict, name: str, env: dict, dry: bool) -> str:
    """A flag the expansion writes as `.field = TRUE,` (or a condition on its config) and leaves out when false.
    Every occurrence (an `#if` can set it in several branches) is set to the ROM's value."""
    pat = re.compile(r"^( +)\." + field + r"\s*=\s*(.*?),[ \t]*\n", re.M)
    lines = list(pat.finditer(body))
    vals = [evaluate(m[2], env) for m in lines]
    if (not lines and not want) or (lines and all(v is not None and bool(v) is want for v in vals)):
        return body
    rep.setdefault("differences", {}).setdefault(field, []).append(name)
    if dry:
        return body
    if lines and not want:
        return pat.sub("", body)
    if lines:
        return pat.sub(lambda m: m[0][:m.start(2) - m.start()] + "TRUE" + m[0][m.end(2) - m.start():], body)
    t = re.search(r"^( +)\.target\s*=.*\n", body, re.M)
    if not t:
        return body
    return body[:t.end()] + f"{t[1]}.{field} = TRUE,\n" + body[t.end():]


def export_moves(rom: Rom, tree: Path, dry_run: bool = False, base: Rom | None = None) -> dict:
    from . import firered, species_names
    tree = Path(tree)
    env = config_values(tree)
    rep: dict = {}
    by_name = {}
    al = aliases(tree, "moves.h", "MOVE_")
    bmv = {m["id"]: m for m in firered.read_moves(base)} if base else {}
    for m in firered.read_moves(rom, firered.move_count(rom)):
        n = TABLES["moves"].get(str(m["id"]))
        if m.get("type") == 255:      # a place in the table without data
            continue
        if n and n != "MOVE_NONE":
            by_name[al.get(n, n)] = m
    path = tree / "src/data/moves_info.h"
    text = path.read_text()
    out, pos, seen = [], 0, set()
    for name, a, b in _blocks(text, "MOVE_"):
        m = by_name.get(name)
        if m is None:
            continue
        seen.add(name)
        body = text[a:b]
        mb = bmv.get(species_names.before("moves", m["id"]))
        later = m["id"] >= firered.NUM_MOVES and not name.startswith("MOVE_UPC_")   # a later generation's: numbers only, and 1 stands for "worked out"
        if later:
            mb = {**m, **{k: None for k in ("power", "accuracy", "pp", "priority", "type") if k != "power" or m["power"] > 1}}
        def same(*keys):
            return bool(mb) and all(mb.get(k) == m.get(k) for k in keys)
        for field, key in (("power", "power"), ("accuracy", "accuracy"), ("pp", "pp"), ("priority", "priority")):
            if not same(key):
                body = _set(body, field, str(m[key]), rep, "moves", name, m[key], env, dry_run)
        want_t = TARGET_FR.get(m.get("target"))
        cur_t = re.search(r"^( +)\.target\s*=\s*(.*?),[ \t]*$", body, re.M)
        if want_t and cur_t and not same("target") and cur_t[2].strip() not in want_t[1]:
            rep.setdefault("differences", {}).setdefault("target", []).append(name)
            if not dry_run:
                body = body[:cur_t.start(2)] + want_t[0] + body[cur_t.end(2):]
        for field, bit, positive in (MOVE_FLAGS if "flags" in m and not same("flags") else []):
            body = _bool_field(body, field, bool(m["flags"] & bit) == positive, rep, name, env, dry_run)
        if "flags" in m and m["power"] > 0 and not same("flags"):
            body = _bool_field(body, "ignoresKingsRock", not m["flags"] & KINGS_ROCK_BIT, rep, name, env, dry_run)
        t = ST["types"].get(str(m["type"]))
        if t and not same("type"):
            cur = re.search(r"^\s*\.type\s*=\s*(\w+),", body, re.M)
            if cur and cur[1] != t:
                rep.setdefault("differences", {}).setdefault("type", []).append(name)
                if not dry_run:
                    body = re.sub(r"^(\s*\.type\s*=\s*)\w+(,)", lambda x: x[1] + t + x[2], body, count=1, flags=re.M)
        out.append(text[pos:a] + body)
        pos = b
    out.append(text[pos:])
    if not dry_run and "".join(out) != text:
        path.write_text("".join(out))
    rep["not_in_tree"] = sorted(set(by_name) - seen)
    rep["moves_matched"] = len(seen)
    return _summarise(rep)


def export_items(rom: Rom, tree: Path, dry_run: bool = False, base: Rom | None = None) -> dict:
    from . import firered, species_names
    tree = Path(tree)
    env = config_values(tree)
    rep: dict = {}
    by_name = {}
    al = aliases(tree, "items.h", "ITEM_")
    bit = {i["id"]: i for i in firered.read_items(base)} if base else {}
    for it in firered.read_items(rom, firered.item_count(rom)):
        n = TABLES["items"].get(str(it["id"]))
        if n and n != "ITEM_NONE" and not second_item(it["id"]):
            by_name[al.get(n, n)] = it
    path = tree / "src/data/items.h"
    text = path.read_text()
    out, pos, seen = [], 0, set()
    for name, a, b in _blocks(text, "ITEM_"):
        it = by_name.get(name)
        if it is None:
            continue
        seen.add(name)
        body = text[a:b]
        # always the ROM's: the expansion's own prices are of a later generation
        if True:
            body = _set(body, "price", str(it["price"]), rep, "items", name, it["price"], env, dry_run)
        out.append(text[pos:a] + body)
        pos = b
    out.append(text[pos:])
    if not dry_run and "".join(out) != text:
        path.write_text("".join(out))
    rep["not_in_tree"] = sorted(set(by_name) - seen)
    rep["items_matched"] = len(seen)
    return _summarise(rep)


def _summarise(rep: dict) -> dict:
    d = rep.get("differences", {})
    rep["difference_counts"] = {k: len(v) for k, v in sorted(d.items())}
    rep["differences"] = {k: v[:12] for k, v in d.items()}  # a sample each; the counts carry the size
    rep["unevaluated"] = rep.get("unevaluated", [])[:20]
    rep["field_absent"] = {k: v[:6] for k, v in rep.get("field_absent", {}).items()}
    return rep
