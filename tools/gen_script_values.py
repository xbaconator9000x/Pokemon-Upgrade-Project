#!/usr/bin/env python3
"""Generate upc/data/script_values.json: how typed script arguments are named in the expansion.

usage: gen_script_values.py <pokefirered checkout> <pokeemerald-expansion checkout> upc/data/script_values.json

A script argument such as the song of `playbgm` is a number in a ROM. FireRed and the expansion number their
constants differently (and rename some, e.g. MUS_X to MUS_RG_X), so the exporter writes names. For each argument
category (item, species, song, ...) this tool builds {FireRed id: expansion constant}:

1. pokefirered's own headers give the FireRed name of every id;
2. the expansion's own FRLG ports of the maps are paired command by command with pokefirered's scripts and every
   argument pair is recorded; that is the evidence (and it overrides any rule);
3. where nothing was seen, a rule is used only if the result exists in the expansion's constants:
   MUS_X -> MUS_RG_X, otherwise the same name.

Disagreements between pairs are listed under "conflicts" rather than hidden.
"""
import difflib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _defs import defines  # noqa

fr, ex = Path(sys.argv[1]), Path(sys.argv[2])
out_path = Path(sys.argv[3])
ROOT = Path(__file__).resolve().parent.parent
MAPS = json.loads((ROOT / "upc/data/frlg_maps.json").read_text())
TABLES = json.loads((ROOT / "upc/data/frlg_tables.json").read_text())

# category -> (header(s) in constants/, prefixes)
HEADERS = {
    "song": (["songs.h"], ("MUS_", "SE_", "PH_")),
    "movement_type": (["event_object_movement.h"], ("MOVEMENT_TYPE_",)),
    "weather": (["weather.h"], ("WEATHER_",)),
    "fldeff": (["field_effects.h"], ("FLDEFF_",)),
    "heal": (["heal_locations.h"], ("HEAL_LOCATION_",)),
    "gamestat": (["game_stat.h"], ("GAME_STAT_",)),
    "multichoice": (["menu.h"], ("MULTICHOICE_",)),
    "stdstring": (["menu.h"], ("STDSTRING_",)),
}
EXP_HEADERS = {"multichoice": (["script_menu.h"], ("MULTI_",)), "stdstring": (["script_menu.h"], ("STDSTRING_",))}
STDSTRING_RENAMES = {"ITEMS_POCKET": "ITEMS", "KEY_ITEMS_POCKET": "KEYITEMS", "POKEBALLS_POCKET": "POKEBALLS",
                     "TM_CASE": "TMHMS", "BERRY_POUCH": "BERRIES"}
RULES = {"multichoice": lambda n: ["MULTI_" + n[len("MULTICHOICE_"):]],
         "stdstring": lambda n: ["STDSTRING_" + STDSTRING_RENAMES[n[len("STDSTRING_"):]]] if n[len("STDSTRING_"):] in STDSTRING_RENAMES else [n]}
# the arguments that carry each category, by macro name in the decomps' source (argument position) and by the
# decoded argument name used by upc (the second table). Both are checked against the decoder's definitions.
SRC_ARGS = {
    "song": {"playbgm": [0], "fadenewbgm": [0], "savebgm": [0], "playfanfare": [0], "playse": [0]},
    "item": {"additem": [0], "checkitem": [0], "removeitem": [0], "checkitemspace": [0], "bufferitemname": [1],
             "givemon": [2], "setwildbattle": [2]},
    "species": {"bufferspeciesname": [1], "giveegg": [0], "givemon": [0], "playmoncry": [0], "setwildbattle": [0],
                "showmonpic": [0]},
    "move": {"buffermovename": [1], "checkpartymove": [0]},
    "movement_type": {"setobjectmovementtype": [1]},
    "weather": {"setweather": [0]},
    "fldeff": {"dofieldeffect": [0], "waitfieldeffect": [0]},
    "heal": {"setrespawn": [0]},
    "gamestat": {"incrementgamestat": [0]},
    "multichoice": {"multichoice": [2], "multichoicedefault": [2], "multichoicegrid": [2]},
    "stdstring": {"bufferstdstring": [1]},
}
DECODED_ARGS = {
    "song": {"playbgm": "song", "fadenewbgm": "song", "savebgm": "song", "playfanfare": "song", "playse": "song"},
    "item": {"additem": "itemId", "checkitem": "itemId", "removeitem": "itemId", "checkitemspace": "itemId",
             "bufferitemname": "item", "givemon": "item", "setwildbattle": "item"},
    "species": {"bufferspeciesname": "species", "giveegg": "species", "givemon": "species", "playmoncry": "species",
                "setwildbattle": "species", "showmonpic": "species"},
    "move": {"buffermovename": "move", "checkpartymove": "move"},
    "movement_type": {"setobjectmovementtype": "movementType"},
    "weather": {"setweather": "type"},
    "fldeff": {"dofieldeffect": "animation", "waitfieldeffect": "animation"},
    "heal": {"setrespawn": "heallocation"},
    "gamestat": {"incrementgamestat": "stat"},
    "multichoice": {"multichoice": "multichoiceId", "multichoicedefault": "multichoiceId", "multichoicegrid": "multichoiceId"},
    "stdstring": {"bufferstdstring": "index"},
}


def enum_values(text: str, prefixes):
    """Members of C enums (the generated heal location header is one) with their implicit values."""
    vals = {}
    for body in re.findall(r"enum\s*\w*\s*\{(.*?)\}", text, re.S):
        v = 0
        for item in body.split(","):
            item = re.sub(r"//.*|/\*.*?\*/", "", item).strip()
            m = re.fullmatch(r"(\w+)(?:\s*=\s*(0x[0-9A-Fa-f]+|\d+))?", item)
            if not m:
                continue
            if m[2] is not None:
                v = int(m[2], 0)
            if m[1].startswith(prefixes):
                vals[m[1]] = v
            v += 1
    return vals


def consts(root: Path, headers, prefixes):
    vals = {}
    for h in headers:
        p = root / "include/constants" / h
        if p.exists():
            for n, v in defines(p).items():
                if n.startswith(prefixes):
                    vals[n] = v
            vals.update(enum_values(p.read_text(), prefixes))
    return vals


def tokens(root: Path, headers, prefixes):
    """Names the expansion defines, as a token scan (many of its constants are enum members, not #defines)."""
    out = set()
    for h in headers:
        p = root / "include/constants" / h
        if p.exists():
            out |= set(re.findall(r"\b((?:%s)\w+)" % "|".join(prefixes), p.read_text()))
    return out


def by_value(vals):
    out = {}
    for n, v in vals.items():
        out.setdefault(v, n)
    return out


# ---- constants of both decomps by category ---------------------------------------------------------------------
fr_vals, exp_names = {}, {}
for cat, (hdrs, pre) in HEADERS.items():
    fr_vals[cat] = by_value(consts(fr, hdrs, pre))
    exp_names[cat] = tokens(ex, *EXP_HEADERS.get(cat, (hdrs, pre)))
fr_vals["item"] = {int(k): v for k, v in TABLES["items"].items()}
fr_vals["species"] = {int(k): v for k, v in TABLES["species"].items()}
fr_vals["move"] = {int(k): v for k, v in TABLES["moves"].items()}
for cat, (h, pre) in {"item": ("items.h", "ITEM_"), "species": ("species.h", "SPECIES_"), "move": ("moves.h", "MOVE_")}.items():
    exp_names[cat] = tokens(ex, [h], (pre,))

# every constant of both decomps (for the numeric value of a token such as INGAME_TRADE_JYNX)
def all_constants(root: Path):
    vals = {}
    for h in sorted((root / "include/constants").glob("*.h")):
        try:
            vals.update({n: v for n, v in defines(h).items() if isinstance(v, int)})
            vals.update(enum_values(h.read_text(errors="ignore"), ("",)))
        except Exception:
            pass
    return vals


ALL_FR, ALL_EXP = all_constants(fr), all_constants(ex)
SETVAR_MACROS = {"setvar": (0, 1), "compare": (0, 1)}
for _c in ("eq", "ne", "lt", "le", "gt", "ge"):
    SETVAR_MACROS["goto_if_" + _c] = (0, 1)
    SETVAR_MACROS["call_if_" + _c] = (0, 1)


def num(tok, table):
    tok = tok.strip()
    if re.fullmatch(r"-?(0x[0-9A-Fa-f]+|\d+)", tok):
        return int(tok, 0)
    return table.get(tok)


var_votes = defaultdict(Counter)  # (FireRed var id, FireRed value) -> Counter(expansion token or "#number")

# ---- pair the decomps' scripts ---------------------------------------------------------------------------------
TOK = re.compile(r"^\t(\w+)\s*(.*?)\s*(?:@.*)?$")


def parse(path: Path):
    """label -> list of (macro, [args])"""
    blocks, cur = {}, None
    for line in path.read_text(errors="ignore").splitlines():
        m = re.match(r"^(\w+)::?\s*$", line)
        if m:
            cur = blocks.setdefault(m[1], [])
            continue
        m = TOK.match(line)
        if m and cur is not None and not m[1].startswith("."):
            cur.append((m[1], [a.strip() for a in m[2].split(",")] if m[2] else []))
    return blocks


votes = defaultdict(Counter)  # (cat, fr_name) -> Counter(exp_name)
special_votes = defaultdict(Counter)  # FireRed special name -> Counter(expansion special name)
pairs_seen = Counter()
for key, ent in MAPS["maps"].items():
    if not ent.get("exp"):
        continue
    fp = fr / "data/maps" / ent["dir"] / "scripts.inc"
    ep = ex / "data/maps" / ent["exp"]["name"] / "scripts.inc"
    if not (fp.exists() and ep.exists()):
        continue
    fb, eb = parse(fp), parse(ep)
    for label, flines in fb.items():
        elines = eb.get(label)
        if elines is None:
            continue
        fm = [m for m, _ in flines]
        em = [m for m, _ in elines]
        sm = difflib.SequenceMatcher(None, fm, em, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                continue
            for k in range(i2 - i1):
                (mac, fa), (_, ea) = flines[i1 + k], elines[j1 + k]
                if len(fa) != len(ea):
                    continue
                if mac in SETVAR_MACROS:
                    vi, xi = SETVAR_MACROS[mac]
                    if xi < len(fa):
                        vid, fv = num(fa[vi], ALL_FR), num(fa[xi], ALL_FR)
                        if vid is not None and fv is not None and vid >= 0x4000:
                            et = ea[xi].strip()
                            ev_ = num(et, ALL_EXP)
                            if re.fullmatch(r"-?(0x[0-9A-Fa-f]+|\d+)", et) or (ev_ is not None and ev_ == fv):
                                var_votes[(vid, fv)]["#same"] += 1
                            elif ev_ is not None and re.fullmatch(r"[A-Za-z_]\w*", et):
                                var_votes[(vid, fv)][et] += 1
                if mac in ("special", "specialvar"):
                    ix = 0 if mac == "special" else 1
                    if ix < len(fa):
                        special_votes[fa[ix]][ea[ix]] += 1
                for cat, spec in SRC_ARGS.items():
                    for idx in spec.get(mac, []):
                        if idx < len(fa):
                            votes[(cat, fa[idx])][ea[idx]] += 1
                            pairs_seen[cat] += 1

# ---- build the tables ------------------------------------------------------------------------------------------
tables, conflicts, rule_used, unresolved = {}, [], Counter(), Counter()
for cat in list(fr_vals):
    tab = {}
    for val, name in sorted(fr_vals[cat].items()):
        v = votes.get((cat, name))
        if v:
            best, n = v.most_common(1)[0]
            if len(v) > 1:
                conflicts.append({"category": cat, "fireRed": name, "votes": dict(v)})
            if best in exp_names[cat] or not exp_names[cat]:
                tab[str(val)] = best
                continue
        cands = RULES[cat](name) if cat in RULES else []
        if name.startswith("MUS_"):
            cands.append("MUS_RG_" + name[4:])
        if name.startswith("SE_"):
            cands.append("SE_RG_" + name[3:])
        cands.append(name)
        for c in cands:
            if c in exp_names[cat]:
                tab[str(val)] = c
                if cat == "song":
                    rule_used[c.startswith(("MUS_RG_", "SE_RG_"))] += 1
                break
        else:
            unresolved[cat] += 1
    tables[cat] = tab

# music names from the map headers are ground truth too (learned by gen_map_tables.py from map.json pairs)
for v, name in MAPS["music"].items():
    tables["song"].setdefault(str(v), name)

renames = {}
for fr_name, v in special_votes.items():
    best, n = v.most_common(1)[0]
    if best != fr_name:
        renames[fr_name] = best
    if len(v) > 1:
        conflicts.append({"category": "special", "fireRed": fr_name, "votes": dict(v)})
var_table, unfixed_setvar = {}, []
for (vid, fv), v in var_votes.items():
    names = {k: n for k, n in v.items() if k != "#same"}
    if not names:
        continue
    if len(names) > 1 or "#same" in v:
        conflicts.append({"category": "setvar", "var": vid, "value": fv, "votes": dict(v)})
        continue
    # Reported only: a scratch variable carries many unrelated numbers, so a (variable, value) table was tried and
    # made things worse; see docs/script_export_gaps.md.
    unfixed_setvar.append({"var": vid, "value": fv, "expansion": next(iter(names))})
out = {"special_renames": dict(sorted(renames.items())), "source": {"pokefirered": "pret/pokefirered", "expansion": "rh-hideout/pokeemerald-expansion"},
       "categories": tables, "decoded_args": DECODED_ARGS, "pairs_seen": dict(pairs_seen),
       "conflicts": conflicts, "setvar_unmapped_families": unfixed_setvar, "unresolved_ids": dict(unresolved),
       "song_rule_rg_prefix": {"used": rule_used.get(True, 0), "plain_name": rule_used.get(False, 0)}}
out_path.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
print({c: len(t) for c, t in tables.items()}, "pairs", dict(pairs_seen), "conflicts", len(conflicts), "unresolved", dict(unresolved))
