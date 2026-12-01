#!/usr/bin/env python3
"""Generate upc/data/move_effects.json: FireRed move effect ids -> the expansion's representation.

usage: gen_move_effects.py <pokefirered checkout> <pokeemerald-expansion checkout> upc/data/move_effects.json

For every FireRed effect that a move of the vanilla game uses, the expansion's own entry for the same move (found by
name, expansion config evaluated as Generation 3) is the model: `.effect`, the effect-linked fields (critical hit stage,
multi hit, strike count, healing and thaw flags, explosion, a few `.argument` forms) and the `.additionalEffects` list.
A `.chance` equal to the move's secondaryEffectChance is stored as "$CHANCE", so a hack that changes the chance in the
ROM changes it in the export. The few effects whose expansion form is not a function of the effect alone are curated
below (OVERRIDES). Effects no vanilla move uses are listed under "no_vanilla_move" and reported by `upc doctor`.
"""
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc.export_effects import config_gen3, parse_additional, parse_argument, parse_scalar_fields, resolve_text  # noqa: E402
from upc.export_species import config_values  # noqa: E402

fr_tree, ex_tree, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
SCALARS = ("criticalHitStage", "multiHit", "strikeCount", "explosion", "thawsUser", "healingMove")
env = config_gen3(config_values(ex_tree))


def blocks(t, pre):
    return {m[1]: m[2] for m in re.finditer(r"^    \[(%s\w+)\] =\n    \{\n(.*?)^    \}," % pre, t, re.M | re.S)}


fr_moves = blocks((fr_tree / "src/data/battle_moves.h").read_text(), "MOVE_")
ex_moves = blocks((ex_tree / "src/data/moves_info.h").read_text(), "MOVE_")
ex_alias = dict(re.findall(r"^\s*(MOVE_\w+)\s*=\s*(MOVE_\w+)\s*,", (ex_tree / "include/constants/moves.h").read_text(), re.M))
norm = {k.replace("_", ""): k for k in ex_moves}
norm.update({a.replace("_", ""): b for a, b in ex_alias.items() if b in ex_moves})
fr_ids = {m[1]: int(m[2]) for m in re.finditer(r"#define (EFFECT_\w+)\s+(\d+)", (fr_tree / "include/constants/battle_move_effects.h").read_text())}

models: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
sample: dict[str, dict] = {}
for n, b in fr_moves.items():
    eff = re.search(r"\.effect = (\w+)", b)[1]
    sc = re.search(r"secondaryEffectChance = (\d+)", b)
    sc = int(sc[1]) if sc else 0
    k = ex_alias.get(n, n)
    k = k if k in ex_moves else norm.get(k.replace("_", ""))
    if not k:
        continue
    e = ex_moves[k]
    xe = resolve_text(re.search(r"^ {8}\.effect = (.*?),$", e, re.M)[1], env)
    fields = {f: v for f, v in parse_scalar_fields(e, env).items() if f in SCALARS and v not in ("0", "FALSE")}
    arg = re.search(r"^ {8}\.argument = (\{.*?\}),$", e, re.M)
    add = parse_additional(e, env)
    for a in add:
        if sc and "chance" in a and "$CHANCE" not in json.dumps(add):
            a["chance"] = "$CHANCE"
    BOOLS = {"self", "preAttackEffect", "onChargeTurnOnly", "sheerForceOverride", "explosion", "thawsUser", "healingMove", "multiHit"}
    add = [{k: ("TRUE" if k in BOOLS and v == "1" else v) for k, v in a.items() if v != "0"} for a in add]
    fields = {k: ("TRUE" if k in BOOLS and v == "1" else v) for k, v in fields.items()}
    spec = {"effect": xe, "fields": fields, "additional": add}
    if arg:
        spec["argument"] = parse_argument(arg[1], env)
    key = json.dumps(spec, sort_keys=True)
    models[eff][key] += 1
    sample.setdefault(eff + key, {"move": n})

# curation: pick the model that describes the Generation 3 behaviour
PREFER = {
    "EFFECT_HIT": {"additional": []},
    "EFFECT_DOUBLE_EDGE": {"additional": []},
    "EFFECT_RECOIL": {"additional": []},
    "EFFECT_TRAP": None,
}
table: dict[str, dict] = {}
for eff, cnt in models.items():
    cands = [(json.loads(k), v) for k, v in cnt.most_common()]
    pick = cands[0][0]
    want = PREFER.get(eff)
    if want:
        for c, _ in cands:
            if all(c.get(a) == b for a, b in want.items()):
                pick = c
                break
    if eff == "EFFECT_TRAP":
        pick = dict(pick, additional=[{"moveEffect": "MOVE_EFFECT_WRAP", "argument.wrapped": "$WRAPPED"}])
    if eff == "EFFECT_SEMI_INVULNERABLE":
        pick = dict(cands[0][0], additional=[], optional_additional=[{"moveEffect": "MOVE_EFFECT_PARALYSIS", "chance": "$CHANCE"}])
    if eff == "EFFECT_LOW_KICK":
        pick["effect"] = "EFFECT_LOW_KICK"
        pick["additional"] = []
    pick["name"] = eff
    pick["models_seen"] = len(cands)
    table[str(fr_ids[eff])] = pick

# effects no vanilla move uses but that are plain stat changes in the expansion's own vocabulary
STATS = {"ACCURACY": "accuracy", "EVASION": "evasion", "SPECIAL_ATTACK": "spAtk", "SPECIAL_DEFENSE": "spDef", "SPEED": "speed"}
for eff in fr_ids:
    m = re.fullmatch(r"EFFECT_(ACCURACY|EVASION|SPECIAL_ATTACK|SPECIAL_DEFENSE|SPEED)_(UP|DOWN)(_2)?", eff)
    if m and str(fr_ids[eff]) not in table:
        table[str(fr_ids[eff])] = {"effect": "EFFECT_STAT_CHANGE", "fields": {}, "name": eff, "models_seen": 0, "manual": True,
                                   "additional": [{"moveEffect": "STAT_CHANGE_EFFECT_" + ("PLUS" if m[2] == "UP" else "MINUS"),
                                                   STATS[m[1]]: "2" if m[3] else "1"}]}
if str(fr_ids["EFFECT_EVASION_DOWN_HIT"]) not in table:
    table[str(fr_ids["EFFECT_EVASION_DOWN_HIT"])] = {"effect": "EFFECT_HIT", "fields": {}, "name": "EFFECT_EVASION_DOWN_HIT", "models_seen": 0, "manual": True,
                                                    "additional": [{"moveEffect": "MOVE_EFFECT_STAT_MINUS", "evasion": "1", "chance": "$CHANCE"}]}

# the argument of two-turn attacks and a few more carries a move-specific message id: left as the expansion has it
for eff in ("EFFECT_RAZOR_WIND", "EFFECT_SKULL_BASH", "EFFECT_SKY_ATTACK", "EFFECT_SOLAR_BEAM", "EFFECT_SEMI_INVULNERABLE"):
    if str(fr_ids[eff]) in table:
        table[str(fr_ids[eff])]["keep_argument"] = True

WRAPPED = {"MOVE_BIND": "B_MSG_WRAPPED_BIND", "MOVE_WRAP": "B_MSG_WRAPPED_WRAP", "MOVE_FIRE_SPIN": "B_MSG_WRAPPED_FIRE_SPIN",
           "MOVE_CLAMP": "B_MSG_WRAPPED_CLAMP", "MOVE_WHIRLPOOL": "B_MSG_WRAPPED_WHIRLPOOL", "MOVE_SAND_TOMB": "B_MSG_WRAPPED_SAND_TOMB"}
unused = sorted(n for n in fr_ids if str(fr_ids[n]) not in table)
json.dump({"source": "pokefirered battle_moves.h and the expansion's moves_info.h, expansion config evaluated as Gen 3",
           "effects": table, "wrapped_by_move": WRAPPED, "no_vanilla_move": {str(fr_ids[n]): n for n in unused}},
          open(out, "w"), indent=1, sort_keys=True)
print(len(table), "effects mapped,", len(unused), "without a vanilla move:", unused)
