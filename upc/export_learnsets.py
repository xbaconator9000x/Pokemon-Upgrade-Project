"""Slice 1 exporter, part 1: level-up learnsets, egg moves, evolutions and TM/HM/tutor compatibility.

Same contract as export_species: field-by-field edits of the expansion's own data files, only for the species the ROM
has, only when asked for (`--learnsets`, `--evolutions`), `dry_run` writes nothing and reports every difference, and a
second run after a real export reports none.

  level-up learnsets   src/data/pokemon/level_up_learnsets/gen_*.h        (the array each species points at)
  egg moves            src/data/pokemon/egg_moves.h                       (array per species, added when missing)
  TM/HM and tutors     src/data/pokemon/all_learnables.json               (the expansion derives teachable_learnsets.h
                                                                           from it at build time, see docs/data_export.md)
  evolutions           `.evolutions = EVOLUTION(...)` in species_info/gen_*_families.h
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import firered, firered_data as fd, species_names
from .export import TABLES
from .export_species import _blocks, aliases
from .rom import Rom

# FireRed evolution methods that need a condition list in the expansion's macro
EVO_FRIENDSHIP = "{IF_MIN_FRIENDSHIP, FRIENDSHIP_EVO_THRESHOLD}"


# --modernise: the vanilla ROM. Species whose data the hack left as in vanilla FireRed are skipped, so they keep the
# expansion's modern learnsets, evolutions and compatibility.
BASE: Rom | None = None


def _same_as_base(reader, rom_value_by_sid: dict, uses=lambda v: {}) -> set:
    """Species ids whose value from `reader` is the same in the vanilla ROM, where the same species may have another number. `uses` tells
    which ids a value names ({"moves": [...]}): Pikachu still becoming number 26 is a change when 26 is no longer Raichu."""
    if BASE is None:
        return set()
    try:
        base = reader(BASE)
    except Exception:  # noqa: BLE001 - no delta then
        return set()
    return {sid for sid, v in rom_value_by_sid.items() if (was := species_names.before("species", sid)) is not None and base.get(was) == v
            and all(species_names.unmoved(kind, ids) for kind, ids in uses(v).items())}


def _resolver(tree: Path, header: str, prefix: str, kind: str):
    """ROM id -> the expansion's constant name: through its alias lines, then by ignoring underscores
    (MOVE_SMELLING_SALT is MOVE_SMELLINGSALT there). None when the expansion has no such constant."""
    al = aliases(tree, header, prefix)
    p = tree / "include/constants" / header
    valid = set(re.findall(r"\b(" + prefix + r"\w+)\b", p.read_text())) if p.exists() else set()
    if prefix == "ITEM_" and valid and (t := tree / "include/constants/tms_hms.h").exists():
        for kind_, body in re.findall(r"#define FOREACH_(TM|HM)\(F\)((?:.*\\\n)*.*)", t.read_text()):    # items.h makes these names with a macro
            valid |= {f"ITEM_{kind_}_{m}" for m in re.findall(r"F\((\w+)\)", body)}
    squashed = {v.replace("_", ""): v for v in valid}
    none = f"{prefix}NONE"

    def fn(i):
        n = TABLES[kind].get(str(i))
        if not n or n == none:
            return None
        n = al.get(n, n)
        if not valid or n in valid:
            return n
        return squashed.get(n.replace("_", ""))
    return fn


def _maps(rom: Rom, tree: Path):
    return (_resolver(tree, "species.h", "SPECIES_", "species"), _resolver(tree, "moves.h", "MOVE_", "moves"),
            _resolver(tree, "items.h", "ITEM_", "items"))


def _species_blocks(tree: Path):
    """Yield (family file, species name, block text) for every species block in the family files."""
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        for name, a, b in _blocks(text, "SPECIES_"):
            yield f, name, text[a:b]


def _diff(rep: dict, kind: str, name: str) -> None:
    lst = rep.setdefault("differences", {}).setdefault(kind, [])
    if name not in lst:  # the same array is defined once per generation file
        lst.append(name)


def _finish(rep: dict) -> dict:
    d = rep.get("differences", {})
    rep["difference_counts"] = {k: len(v) for k, v in sorted(d.items())}
    rep["differences"] = {k: v[:12] for k, v in d.items()}
    for k in ("unmapped", "conflicts", "not_in_tree"):
        if k in rep:
            rep[k] = sorted(set(rep[k]))[:40] if isinstance(rep[k], list) else rep[k]
    return rep


# ---- level-up learnsets ------------------------------------------------------------------------------------------
def _levelup_lines(entries: list[tuple[int, str]]) -> str:
    return "".join(f"    LEVEL_UP_MOVE({lv:2d}, {mv}),\n" for lv, mv in entries) + "    LEVEL_UP_END\n"


def export_level_up(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, _ = _maps(rom, tree)
    rep: dict = {"unmapped": []}
    rom_lists = fd.read_level_up(rom)
    for sid in _same_as_base(fd.read_level_up, rom_lists, lambda v: {"moves": [m for _, m in v]}):
        rom_lists.pop(sid)
    by_name = {}
    ids = species_names.data_ids(rom, tree, sp, rom_lists)
    for sid, lst in rom_lists.items():
        n = ids.get(sid)
        if n and (lst or sid < firered.NUM_SPECIES):
            ents = []
            for lv, m in lst:
                mn = mv(m)
                if mn is None:
                    rep["unmapped"].append(f"{n} move {m}")
                    continue
                ents.append((lv, mn))
            by_name[n] = ents
    # array name -> wanted entries, through each species block's `.levelUpLearnset = sName`
    wanted: dict[str, list] = {}
    seen = set()
    for _, name, body in _species_blocks(tree):
        m = re.search(r"\.levelUpLearnset\s*=\s*(\w+)", body)
        if name in by_name and m:
            seen.add(name)
            if m[1] in wanted and wanted[m[1]] != by_name[name]:
                rep.setdefault("conflicts", []).append(f"{name} shares {m[1]} with a species that has other moves")
                continue
            wanted[m[1]] = by_name[name]
    rep["not_in_tree"] = sorted(set(by_name) - seen)
    for f in sorted((tree / "src/data/pokemon/level_up_learnsets").glob("gen_*.h")):
        text = f.read_text()

        def fix(m):
            want = wanted.get(m[2])
            if want is None:
                return m[0]
            cur = re.findall(r"LEVEL_UP_MOVE\(\s*(\d+),\s*(\w+)\)", m[3])
            cur = [(int(a), b) for a, b in cur]
            if cur == want:
                return m[0]
            _diff(rep, "level_up", m[2])
            return m[1] + _levelup_lines(want) + "};"
        new = re.sub(r"(static const struct LevelUpMove (\w+)\[\] = \{\n)(.*?)\};", fix, text, flags=re.S)
        if not dry_run and new != text:
            f.write_text(new)
    rep["learnsets_matched"] = len(wanted)
    return _finish(rep)


# ---- egg moves ---------------------------------------------------------------------------------------------------
def export_egg_moves(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, _ = _maps(rom, tree)
    rep: dict = {"unmapped": []}
    eggs = {}
    rom_eggs = fd.read_egg_moves(rom)
    never: set[int] = set()              # without egg moves in the original as well: the expansion's stay
    if BASE is not None:
        old = fd.read_egg_moves(BASE)
        never = {sid for sid in range(1, firered.NUM_SPECIES) if sid not in rom_eggs and (b := species_names.before("species", sid)) is not None and b not in old}
    same = _same_as_base(fd.read_egg_moves, rom_eggs, lambda v: {"moves": v})
    for sid in same:
        rom_eggs.pop(sid)
    ids = species_names.data_ids(rom, tree, sp, rom_eggs)
    # clear added species' egg moves only when the list read is one that covers added species
    longer = any(i >= firered.NUM_SPECIES for i in rom_eggs)
    covered = {n for i, n in ids.items() if (i < firered.NUM_SPECIES or longer) and i not in never and (BASE is None or i in rom_eggs or i not in same)}
    for sid, lst in rom_eggs.items():
        n = ids.get(sid)
        if n:
            eggs[n] = [mv(m) or rep["unmapped"].append(f"{n} move {m}") for m in lst]
            eggs[n] = [m for m in eggs[n] if m]
    path = tree / "src/data/pokemon/egg_moves.h"
    text = path.read_text()
    arrays = {m[1]: [x for x in re.findall(r"MOVE_\w+", m[2]) if x != "MOVE_UNAVAILABLE"]
              for m in re.finditer(r"static const u16 (\w+)\[\] = \{\n(.*?)\};", text, re.S)}
    to_add, edits = [], {}
    fam_files: dict[Path, str] = {}
    species_to_array = {}
    for f, name, body in _species_blocks(tree):
        m = re.search(r"\.eggMoveLearnset\s*=\s*(\w+)", body)
        species_to_array.setdefault(name, (f, m[1] if m else None, re.search(r"\.levelUpLearnset\s*=\s*(\w+)", body)))
    for name, want in eggs.items():
        if name not in species_to_array:
            rep.setdefault("not_in_tree", []).append(name)
            continue
        f, arr, lu = species_to_array[name]
        if arr and arr != "sNoneEggMoveLearnset":
            if arrays.get(arr) != want:
                _diff(rep, "egg_moves", name)
                edits[arr] = want
        elif want and lu:
            _diff(rep, "egg_moves", name)
            new = lu[1].replace("LevelUp", "EggMove")
            to_add.append((name, f, new, want))
    # species the ROM knows without egg moves but whose tree array has some
    for name, (f, arr, lu) in species_to_array.items():
        if arr and arr != "sNoneEggMoveLearnset" and name not in eggs and name in covered:
            if arrays.get(arr):
                _diff(rep, "egg_moves", name)
                edits[arr] = []
    if not dry_run:
        def fix(m):
            return m[1] + "".join(f"    {x},\n" for x in edits[m[2]] + ["MOVE_UNAVAILABLE"]) + "};" if m[2] in edits else m[0]
        new = re.sub(r"(static const u16 (\w+)\[\] = \{\n)(.*?)\};", fix, text, flags=re.S)
        for name, f, arr, want in to_add:
            new += f"\nstatic const u16 {arr}[] = {{\n" + "".join(f"    {x},\n" for x in want + ["MOVE_UNAVAILABLE"]) + "};\n"
            ft = fam_files.get(f) or f.read_text()
            ft = re.sub(r"(\[" + name + r"\]\s*=\s*\n    \{\n(?:(?!\n    \},).)*?\.levelUpLearnset\s*=\s*\w+,\n)",
                        lambda m: m[1] + f"        .eggMoveLearnset = {arr},\n", ft, count=1, flags=re.S)
            fam_files[f] = ft
        if new != text:
            path.write_text(new)
        for f, ft in fam_files.items():
            f.write_text(ft)
    return _finish(rep)


# ---- evolutions ---------------------------------------------------------------------------------------------------
TIMES = {"night": "{IF_TIME, TIME_NIGHT}", "day": "{IF_NOT_TIME, TIME_NIGHT}"}


def _cfru_evolution(e: dict, T: str, mv, it) -> list[str] | None:
    """The methods CFRU adds after FireRed's fifteen (its include/pokemon.h); `extra` is the entry's fourth number."""
    from .export_maps import T as MT
    from .export_species import ST
    from .export_tilesets import BEHAVIORS
    m, p, x = e["method"], e["param"], e.get("extra", 0)
    level = lambda *c, at=p: [f"{{EVO_LEVEL, {at}, {T}, CONDITIONS({', '.join(c)})}}"]
    use = lambda *c: [f"{{EVO_ITEM, {it(p)}, {T}, CONDITIONS({', '.join(c)})}}"] if it(p) else None
    types = lambda i: ST["types"].get(str(i))
    if m == 16:
        return level("{IF_WEATHER, WEATHER_RAIN}") + level("{IF_WEATHER, WEATHER_FOG}")
    if m == 17 and types(p):
        return level(*([EVO_FRIENDSHIP] if x else []), f"{{IF_KNOWS_MOVE_TYPE, {types(p)}}}", at=0)
    if m == 18 and types(x):
        return level(f"{{IF_TYPE_IN_PARTY, {types(x)}}}")
    if m == 19 and MT["mapsec"].get(str(p)):
        return level(f"{{IF_IN_MAPSEC, {MT['mapsec'][str(p)]}}}", at=0)
    if m in (20, 21):
        return level(f"{{IF_GENDER, {'MON_MALE' if m == 20 else 'MON_FEMALE'}}}")
    if m in (22, 23):
        return level(TIMES["night" if m == 22 else "day"])
    if m in (24, 25) and it(p):
        return level(TIMES["night" if m == 24 else "day"], f"{{IF_HOLD_ITEM, {it(p)}}}", at=0)
    if m in (26, 37, 38) and mv(p):
        return level(f"{{IF_KNOWS_MOVE, {mv(p)}}}", *([] if m == 26 else [f"{{IF_GENDER, {'MON_MALE' if m == 37 else 'MON_FEMALE'}}}"]), at=0)
    if m == 27 and e.get("party"):
        return level(f"{{IF_SPECIES_IN_PARTY, {e['party']}}}", at=0)
    if m == 28:
        return level(f"{{IF_UPC_HOURS, {x >> 8}, {x & 0xFF}}}")
    if m == 30:
        return [f"{{EVO_BATTLE_END, 0, {T}, CONDITIONS({{IF_CRITICAL_HITS_GE, 3}})}}"]
    if m in (31, 32):
        return level("{IF_AMPED_NATURE}" if m == 31 else "{IF_LOW_KEY_NATURE}")
    if m == 34:
        return use(f"{{IF_UPC_ON_TILE, {BEHAVIORS['map'].get(str(x), x)}}}")
    if m == 35 and it(x):
        return level(f"{{IF_HOLD_ITEM, {it(x)}}}")
    if m == 36 and it(x):
        return use(f"{{IF_HOLD_ITEM, {it(x)}}}")
    if m == 39:
        return use(TIMES["night"])
    return None


# Two conditions the expansion has no word for: a range of hours, and the kind of tile the player stands on
OWN_CONDITIONS = """        case IF_UPC_HOURS: // UPC: from arg1 o'clock until arg2
            GetTimeOfDay();
            currentCondition = gLocalTime.hours >= params[i].arg1 && gLocalTime.hours < params[i].arg2;
            break;
        case IF_UPC_ON_TILE: // UPC: the metatile behavior under the player
            {
                s16 x, y;

                PlayerGetDestCoords(&x, &y);
                currentCondition = MapGridGetMetatileBehaviorAt(x, y) == params[i].arg1;
            }
            break;
"""


DEX_WORDS = """                case IF_UPC_HOURS:
                    ConvertIntToDecimalStringN(gStringVar2, evolutions[i].params[j].arg1, STR_CONV_MODE_LEFT_ALIGN, 2);
                    StringAppend(gStringVar4, COMPOUND_STRING("from "));
                    StringAppend(gStringVar4, gStringVar2);
                    ConvertIntToDecimalStringN(gStringVar2, evolutions[i].params[j].arg2, STR_CONV_MODE_LEFT_ALIGN, 2);
                    StringAppend(gStringVar4, COMPOUND_STRING(" to "));
                    StringAppend(gStringVar4, gStringVar2);
                    StringAppend(gStringVar4, COMPOUND_STRING(" o'clock"));
                    break;
                case IF_UPC_ON_TILE:
                    StringAppend(gStringVar4, COMPOUND_STRING("in a special spot"));
                    break;
"""


def _own_conditions(tree: Path) -> bool:
    hdr, src = tree / "include/constants/pokemon.h", tree / "src/pokemon.c"
    h, c = (f.read_text() if f.exists() else "" for f in (hdr, src))
    if "IF_UPC_HOURS" in h:
        return "IF_UPC_HOURS" in c
    if not h or not c:
        return False
    enum, case = "    IF_NOT_REGION,", "        case CONDITIONS_END:\n            break;\n        }\n\n        // check if an evolution"
    if enum not in h or case not in c:
        return False
    line = next(l for l in h.splitlines(True) if l.startswith(enum))
    hdr.write_text(h.replace(line, line + "    IF_UPC_HOURS,\n    IF_UPC_ON_TILE,\n", 1))
    c = c.replace(case, OWN_CONDITIONS + case, 1)
    for inc in ("rtc.h", "fieldmap.h", "field_player_avatar.h"):
        if f'#include "{inc}"' not in c:
            c = c.replace('#include "global.h"\n', f'#include "global.h"\n#include "{inc}"\n', 1)
    src.write_text(c)
    dex = tree / "src/pokedex_plus_hgss.c"          # it words every condition
    if dex.exists() and "IF_UPC_HOURS" not in (d := dex.read_text()):
        at = "                case IF_REGION:\n"
        if at not in d:
            return False
        dex.write_text(d.replace(at, DEX_WORDS + at, 1))
    return True


def _usable_items(tree: Path, items: set[str]) -> list[str]:
    """An item the hack evolves Pokemon with by using it works from the bag, also where the expansion lets it only be held (Metal Coat,
    Protector) or the item is the hack's own."""
    p, done = tree / "src/data/items.h", []
    if not items or not p.exists():
        return done
    t = p.read_text()
    out, pos = [], 0
    for name, a, b in _blocks(t, "ITEM_"):
        body = t[a:b]
        f = re.search(r"^(        \.fieldUseFunc = )(\w+)(,[^\n]*)", body, re.M)
        if name not in items or not f or f[2] == "ItemUseOutOfBattle_EvolutionStone":
            continue
        body = body[:f.start()] + f"{f[1]}ItemUseOutOfBattle_EvolutionStone{f[3]}" + ("" if ".effect = " in body else "\n        .effect = gItemEffect_EvoItem,") + body[f.end():]
        body = re.sub(r"^        \.type = \w+,", "        .type = ITEM_USE_PARTY_MENU,", body, count=1, flags=re.M)
        out.append(t[pos:a] + body)
        pos = b
        done.append(name)
    if done:
        p.write_text("".join(out) + t[pos:])
    return done


def evolution_entries(sid: int, evos: list[dict], sp, it, rep: dict, mv=lambda i: None) -> list[str]:
    """The expansion's `{EVO_..., ...}` entries for one ROM species."""
    out = []
    ninjask = {e["species"] for e in evos if e["method"] == 13}
    for e in evos:
        m, p, t = e["method"], e["param"], sp(e["species"])
        if t is None:
            rep.setdefault("unmapped", []).append(f"species {sid}: target {e['species']}")
            continue
        T = t
        if m == 4 or m == 13:
            s = f"{{EVO_LEVEL, {p}, {T}}}"
        elif m in (1, 2, 3):
            extra = {1: "", 2: ", {IF_NOT_TIME, TIME_NIGHT}", 3: ", {IF_TIME, TIME_NIGHT}"}[m]
            s = f"{{EVO_LEVEL, 0, {T}, CONDITIONS({EVO_FRIENDSHIP}{extra})}}"
        elif m == 5:
            s = f"{{EVO_TRADE, 0, {T}}}"
        elif m == 6:
            i = it(p)
            if i is None:
                rep.setdefault("unmapped", []).append(f"species {sid}: item {p}")
                continue
            s = f"{{EVO_TRADE, 0, {T}, CONDITIONS({{IF_HOLD_ITEM, {i}}})}}"
        elif m == 7:
            i = it(p)
            if i is None:
                rep.setdefault("unmapped", []).append(f"species {sid}: item {p}")
                continue
            who = {0: "MON_MALE", 0xFE: "MON_FEMALE"}.get(e.get("extra", 0)) if i == "ITEM_DAWN_STONE" else None
            s = f"{{EVO_ITEM, {i}, {T}, CONDITIONS({{IF_GENDER, {who}}})}}" if who else f"{{EVO_ITEM, {i}, {T}}}"
        elif m in (8, 9, 10):
            c = {8: "IF_ATK_GT_DEF", 9: "IF_ATK_EQ_DEF", 10: "IF_ATK_LT_DEF"}[m]
            s = f"{{EVO_LEVEL, {p}, {T}, CONDITIONS({{{c}}})}}"
        elif m == 11:
            s = f"{{EVO_LEVEL, {p}, {T}, CONDITIONS({{IF_PID_UPPER_MODULO_10_GT, 4}})}}"
        elif m == 12:
            s = f"{{EVO_LEVEL, {p}, {T}, CONDITIONS({{IF_PID_UPPER_MODULO_10_LT, 5}})}}"
        elif m == 14:
            nj = sp(next(iter(ninjask))) if ninjask else None
            if nj is None:
                rep.setdefault("unmapped", []).append(f"species {sid}: Shedinja split without Ninjask")
                continue
            s = f"{{EVO_SPLIT_FROM_EVO, {nj}, {T}}}"
        elif m == 15:
            s = f"{{EVO_LEVEL, 0, {T}, CONDITIONS({{IF_MIN_BEAUTY, {p}}})}}"
        else:
            more = _cfru_evolution({**e, "party": sp(p) if m == 27 else None}, T, mv, it)
            if more is None:
                rep.setdefault("unmapped", []).append(f"species {sid}: evolution method {m} ({p}, {e.get('extra', 0)})")
            out += more or []
            continue
        out.append(s)
    return out


def _evo_span(body: str):
    """(start, end) of each `.evolutions = EVOLUTION(...)` expression: parentheses balanced, preprocessor lines skipped,
    and a following `#else ... #endif` branch (the expansion writes the closing parenthesis once per branch) included."""
    for m in re.finditer(r"\.evolutions\s*=\s*EVOLUTION\(", body):
        d, i = 1, m.end()
        while i < len(body) and d:
            if body[i] == "#" and body[:i].rstrip(" \t").endswith("\n"):
                i = body.find("\n", i)
                if i < 0:
                    break
                continue
            d += (body[i] == "(") - (body[i] == ")")
            i += 1
        tail = re.match(r"\s*,?\s*#else\b.*?#endif[^\n]*", body[i:], re.S)
        yield m.start(), i + (tail.end() if tail else 0), bool(tail)


def export_evolutions(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {"unmapped": []}
    want = {}
    rom_evos = fd.read_evolutions(rom)
    for sid in _same_as_base(fd.read_evolutions, rom_evos, lambda v: {"species": [e["species"] for e in v]}):
        rom_evos.pop(sid)
    ids = species_names.data_ids(rom, tree, sp, rom_evos)
    expanded = max(rom_evos, default=0) >= firered.NUM_SPECIES

    def target(i):
        return ids.get(i) if i >= firered.NUM_SPECIES else sp(i)
    for sid, evos in rom_evos.items():
        n = ids.get(sid)
        if not n:
            continue
        real = [e for e in evos if e["method"] not in fd.FORM_CHANGE_METHODS] if expanded else evos
        missed = len(rep["unmapped"])
        ents = evolution_entries(sid, real, target, it, rep, mv)
        if expanded and len(rep["unmapped"]) > missed:  # writing part of a list would lose evolutions: keep the expansion's
            rep.setdefault("kept_from_expansion", []).append(n)
            continue
        if expanded:        # CFRU lets the last match win, the expansion the first: what asks for more goes first
            ents.sort(key=lambda x: "CONDITIONS(" not in x)
        want[n] = ents
    seen = set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            ents = want.get(name)
            if ents is None:
                continue
            seen.add(name)
            body = text[a:b]
            spans = list(_evo_span(body))
            exp = ",".join(ents)
            nb, last = [], 0
            macro = re.match(r"\s*([A-Z][A-Z0-9_]+)\(", body)
            if not spans and macro and re.search(rf"#define {macro[1]}\(.*?[^\\]\n", text, re.S) and ".evolutions" in re.search(rf"#define {macro[1]}\((?:.*\\\n)*.*\n", text)[0]:
                rep.setdefault("in_a_macro", []).append(name)       # a family's shared text holds them: they stay the expansion's
                continue
            if not spans and ents:
                _diff(rep, "evolutions", name)
                if not dry_run:  # no evolutions line yet: add one at the end of the block
                    body = body.rstrip("\n") + "\n        .evolutions = EVOLUTION(" + (",\n" + " " * 32).join(ents) + "),\n"
            for s, e, tail in spans:
                cur = re.sub(r"\s+", "", body[s:e])
                if cur != re.sub(r"\s+", "", f".evolutions=EVOLUTION({exp})") or not ents:
                    _diff(rep, "evolutions", name)
                    nb.append(body[last:s])
                    if ents:
                        nb.append(".evolutions = EVOLUTION(" + (",\n" + " " * 32).join(ents) + ")" + ("," if tail else ""))
                        last = e
                    else:  # the ROM species does not evolve: drop the field (and its comma and line)
                        nb[-1] = nb[-1].rstrip(" ")
                        last = e + (1 if body[e:e + 1] == "," and not tail else 0)
                        last += 1 if body[last:last + 1] == "\n" else 0
            if nb:
                nb.append(body[last:])
                body = "".join(nb)
            out.append(text[pos:a] + body)
            pos = b
        out.append(text[pos:])
        if not dry_run and "".join(out) != text:
            f.write_text("".join(out))
    written = [x for n in seen for x in want[n]]
    if not dry_run:
        rep["usable_items"] = _usable_items(tree, {m[1] for x in written if (m := re.match(r"\{EVO_ITEM, (ITEM_\w+)", x))})
        if any("IF_UPC_" in x for x in written) and not _own_conditions(tree):
            rep["failed"] = ["src/pokemon.c: evolution conditions"]
    rep["not_in_tree"] = sorted(set(want) - seen)
    rep["evolutions_matched"] = len(seen)
    if "kept_from_expansion" in rep:
        rep["kept_from_expansion_count"] = len(rep["kept_from_expansion"])
        rep["kept_from_expansion"] = rep["kept_from_expansion"][:40]
    return _finish(rep)


# ---- TM/HM and tutor compatibility, through all_learnables.json ----------------------------------------------------
def export_teachables(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, _ = _maps(rom, tree)
    rep: dict = {"unmapped": []}
    lu = fd.read_level_up(rom)
    wide = fd.machines(rom)
    if max(lu, default=0) >= firered.NUM_SPECIES and not wide:
        rep["skipped"] = ("this hack has more species than retail, and its TM, HM and tutor compatibility tables are not in "
                          "a format upc reads: the expansion's lists are kept")
        return _finish(rep)
    tm, (_, tut) = fd.read_tmhm_learnsets(rom), fd.read_tutors(rom)
    same = set()
    if BASE is not None:
        blu, btm, (_, btut) = fd.read_level_up(BASE), fd.read_tmhm_learnsets(BASE), fd.read_tutors(BASE)
        same = {sid for sid in range(1, firered.NUM_SPECIES) if not wide and (b := species_names.before("species", sid)) is not None
                and (lu.get(sid), tm[sid], tut[sid]) == (blu.get(b), btm.get(b), btut.get(b))}
    path = tree / "src/data/pokemon/all_learnables.json"
    data = json.loads(path.read_text())
    changed = False
    for sid, n in sorted(species_names.data_ids(rom, tree, sp, tm).items()):
        if not n or sid in same or sid not in tm:
            continue
        ids = {m for _, m in lu.get(sid, [])} | set(tm[sid]) | set(tut.get(sid, []))
        names = set()
        for i in ids:
            x = mv(i)
            if x:
                names.add(x)
            else:
                rep["unmapped"].append(f"{n} move {i}")
        key = n[len("SPECIES_"):]
        if key not in data:
            rep.setdefault("not_in_tree", []).append(n)
            continue
        if sorted(names) != data[key]:
            _diff(rep, "learnables", n)
            data[key] = sorted(names)
            changed = True
    if changed and not dry_run:
        path.write_text(json.dumps(data, indent=2) + "\n")
    return _finish(rep)


# ---- the TM and HM move lists ------------------------------------------------------------------------------------
def _unique_tmhm(names: list[str], old: list[str], rep: dict) -> list[str]:
    """Each F(MOVE) makes an enumerator, so a move can only appear once. A slot the hack leaves empty or repeats keeps a move the
    expansion had in the list that nothing else uses."""
    out, seen = list(names), set()
    spare = [o for o in old if o not in names and o != "NONE"]
    for i, n in enumerate(out):
        if n == "NONE" or n in seen:
            pick = old[i] if i < len(old) and old[i] not in seen and old[i] not in out else (spare.pop(0) if spare else None)
            if pick is None:
                continue
            rep.setdefault("duplicate_slots", []).append(f"slot {i}")
            out[i] = pick
            if pick in spare:
                spare.remove(pick)
        seen.add(out[i])
    return out


def export_tmhm_moves(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Which move each TM and HM teaches: the F(MOVE) entries of FOREACH_TM and FOREACH_HM in tms_hms.h (the item
    constants and names are generated from them)."""
    tree = Path(tree)
    _, mv, _ = _maps(rom, tree)
    rep: dict = {"unmapped": []}
    moves = fd.read_tmhm_moves(rom)
    if BASE is not None and fd.read_tmhm_moves(BASE) == moves:
        return {"skipped": "--modernise: the TM and HM moves are vanilla FireRed's"}
    names = []
    for m in moves:
        n = mv(m)
        if n is None:
            rep["unmapped"].append(f"move {m}")
            n = "MOVE_NONE"
        names.append(n[len("MOVE_"):])
    path = tree / "include/constants/tms_hms.h"
    text = path.read_text()
    n_tm = fd.num_tm(rom)
    names = _unique_tmhm(names, [x for mac in ("FOREACH_TM", "FOREACH_HM")
                                 for mm in [re.search(r"(#define " + mac + r"\(F\) \\\n)((?:\s*F\(\w+\)(?: \\)?\n?)+)", text)] if mm
                                 for x in re.findall(r"F\((\w+)\)", mm[2])], rep)
    out = text
    for macro, want in (("FOREACH_TM", names[:n_tm]), ("FOREACH_HM", names[n_tm:])):
        m = re.search(r"(#define " + macro + r"\(F\) \\\n)((?:\s*F\(\w+\)(?: \\)?\n?)+)", out)
        if not m:
            rep["unmapped"].append(f"{macro} not found")
            continue
        cur = re.findall(r"F\((\w+)\)", m[2])
        if cur != want:
            _diff(rep, macro.lower(), f"{sum(a != b for a, b in zip(cur, want)) + abs(len(cur) - len(want))} entries")
            body = " \\\n".join(f"    F({x})" for x in want) + "\n"
            out = out[:m.start(2)] + body + out[m.end(2):]
    if not dry_run and out != text:
        path.write_text(out)
    old_all = re.findall(r"F\((\w+)\)", "".join(m[2] for m in (re.search(r"(#define " + mac + r"\(F\) \\\n)((?:\s*F\(\w+\)(?: \\)?\n?)+)", text) for mac in ("FOREACH_TM", "FOREACH_HM")) if m))
    if old_all and old_all != names:
        rep["items"] = sync_tm_items(tree, old_all, names[:fd.NUM_TM] + names[n_tm:], dry_run, names)
        if n_tm > fd.NUM_TM and not dry_run:
            rep["items"]["described"] = describe_tms(tree, names[fd.NUM_TM:n_tm])
    return _finish(rep)


def tm_items(tree: Path) -> dict[str, str]:
    """FireRed's name of a TM or HM item (ITEM_TM21) -> the tree's, which names it by the move it teaches (ITEM_TM_ICY_WIND)."""
    f, out = Path(tree) / "include/constants/tms_hms.h", {}
    if f.exists():
        for kind, body in re.findall(r"#define FOREACH_(TM|HM)\(F\)((?:.*\\\n)*.*)", f.read_text()):
            moves = re.findall(r"F\((\w+)\)", body)
            out |= {f"ITEM_{kind}{k + 1:02d}": f"ITEM_{kind}_{m}" for k, m in enumerate(moves)}
    return out


def export_tm_prices(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """What each TM and HM costs, by the hack's own item of that number (after export_tmhm_moves: the items are named by their moves)."""
    from . import firered
    path, tms, rep = Path(tree) / "src/data/items.h", tm_items(tree), {}
    text = path.read_text()
    for it in firered.read_items(rom, firered.item_count(rom)):
        name = tms.get(TABLES["items"].get(str(it["id"])))
        span = name and _block_span(text, name)
        if not span:
            continue
        body = text[span[0]:span[1]]
        new = re.sub(r"(?m)^(        \.price = )[^\n]*(,)$", lambda m: f"{m[1]}{it['price']}{m[2]}", body, count=1)
        if new != body:
            _diff(rep, "price", name)
            text = text[:span[0]] + new + text[span[1]:]
    if not dry_run:
        path.write_text(text)
    return _finish(rep)


def _block_span(text: str, header: str):
    """(start, end) of the `    [HEADER] =\\n    {...},\\n` entry, or None. Braces are counted, so nested initialisers are fine."""
    m = re.search(r"^    \[" + re.escape(header) + r"\] =\s*\n    \{", text, re.M)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(text):
        c = text[i]
        depth += c == "{"
        depth -= c == "}"
        i += 1
        if depth == 0:
            break
    j = text.find("\n", i)
    return m.start(), (j + 1 if j >= 0 else i)


# a description runs to the next field, because it can hold #if branches that each end in "),"
_DESC = re.compile(r"        \.description = COMPOUND_STRING\(.*?\n(?=        \.\w+ =)", re.S)


def _move_description(moves_info: str, move: str) -> str | None:
    span = _block_span(moves_info, f"MOVE_{move}")
    if not span:
        return None
    m = _DESC.search(moves_info[span[0]:span[1]])
    if not m:
        return None
    text = m.group(0)
    while len(re.findall(r"^\s*#if", text, re.M)) > len(re.findall(r"^\s*#endif", text, re.M)):       # an #if that belongs to the next field
        text = re.sub(r"^\s*#if[^\n]*\n(?![\s\S]*^\s*#if)", "", text, count=1, flags=re.M)

    def words(m):                                 # `"for "BINDING_TURNS" turns."`: a text macro only moves_info.h has
        d = re.search(rf"#define\s+{m[1]}\s+\"([^\"]*)\"", moves_info)
        return d[1] if d else m[0]
    return re.sub(r'"[ \t]*\b([A-Z][A-Z_0-9]+)\b[ \t]*"', words, text)


def describe_tms(tree: Path, moves: list[str]) -> int:
    """TM51 and up have an entry each in items.h; it gets the text of the move the hack's TM teaches."""
    path = tree / "src/data/items.h"
    text, info, n = path.read_text(), (tree / "src/data/moves_info.h").read_text(), 0
    for k, move in enumerate(moves):
        span = _block_span(text, f"ITEM_TM{fd.NUM_TM + 1 + k:02d}")
        desc = _move_description(info, move)
        if span and desc:
            text = text[:span[0]] + _DESC.sub(lambda _: desc, text[span[0]:span[1]], count=1) + text[span[1]:]
            n += 1
    path.write_text(text)
    return n


def sync_tm_items(tree: Path, old: list[str], new: list[str], dry_run: bool = False, everything: list[str] | None = None) -> dict:
    """items.h has one explicit block per TM move. When a hack changes which moves are TMs and HMs, blocks for moves that left
    the list no longer compile (their constant is gone) and moves that joined have no block. The block of the move that
    left from the same slot is reused (name TMnn, price) with the new move's description."""
    rep = {"removed": [], "added": []}
    path = tree / "src/data/items.h"
    if not path.exists() or old == new:
        return rep
    text = path.read_text()
    info = (tree / "src/data/moves_info.h").read_text() if (tree / "src/data/moves_info.h").exists() else ""
    n_tm = fd.NUM_TM
    template: dict[str, str] = {}
    for slot, (o, n) in enumerate(zip(old, new)):
        if o != n:
            span = _block_span(text, f"ITEM_{'TM' if slot < n_tm else 'HM'}_{o}")
            if span:
                template[n] = text[span[0]:span[1]]
    for slot, (o, n) in enumerate(zip(old, new)):
        if o == n:
            continue
        kind = "TM" if slot < n_tm else "HM"
        if o not in new:
            span = _block_span(text, f"ITEM_{kind}_{o}")
            if span:
                text = text[:span[0]] + text[span[1]:]
                rep["removed"].append(o)
        if _block_span(text, f"ITEM_{kind}_{n}") is None and n in template and n != "NONE":
            blk = template[n].replace(f"ITEM_{kind}_{o}]", f"ITEM_{kind}_{n}]", 1)
            blk = re.sub(r'\.name = ITEM_NAME\("[^"]*"\)', f'.name = ITEM_NAME("{kind}{slot + 1 if slot < n_tm else slot - n_tm + 1:02d}")', blk, count=1)
            desc = _move_description(info, n)
            if desc:
                blk = _DESC.sub(lambda _: desc, blk, count=1)
            m = re.search(r"^    \[ITEM_TM_CASE\]|^    \[ITEM_HM_CUT\]", text, re.M)
            at = m.start() if m else len(text)
            text = text[:at] + blk + "\n" + text[at:]
            rep["added"].append(n)
    if not dry_run and (rep["removed"] or rep["added"]):
        path.write_text(text)
        hms = set(new[fd.NUM_TM:])
        tms = (set(new) | set(everything or ())) - hms       # Flash as a TM leaves no ITEM_HM_FLASH: the kind has to match too
        _alias_removed_tms(tree, [(o, slot) for slot, (o, n) in enumerate(zip(old, new)) if o != n and o not in (tms if slot < fd.NUM_TM else hms)])
    return rep


def _alias_removed_tms(tree: Path, gone: list[tuple[str, int]]) -> None:
    """The expansion's own (Hoenn) maps still give ITEM_TM_<old move>. Point those names at the item that took the slot."""
    hdr = tree / "include/constants/items.h"
    if not hdr.exists() or not gone:
        return
    text = hdr.read_text()
    lines = []
    for move, slot in gone:
        name = f"ITEM_TM_{move}" if slot < fd.NUM_TM else f"ITEM_HM_{move}"
        item = f"ITEM_TM{slot + 1:02d}" if slot < fd.NUM_TM else f"ITEM_HM{slot - fd.NUM_TM + 1:02d}"
        if f"#define {name} " not in text:
            lines.append(f"#define {name} {item}  // the hack's TM list no longer has this move")
    if lines:
        i = text.rfind("#endif")
        hdr.write_text(text[:i] + "\n".join(lines) + "\n\n" + text[i:])
