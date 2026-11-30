#!/usr/bin/env python3
"""Generate upc/data/species_tables.json: FireRed numbers -> expansion constant names for the fields of a species.

usage: gen_species_tables.py <pokefirered checkout> <pokeemerald-expansion checkout> upc/data/species_tables.json

Types, abilities, egg groups and growth rates are named by pokefirered's headers; a name is kept only if the
expansion defines the same constant (after the renames below), otherwise it is listed under "unresolved".
"""
import json
import re
import sys
from pathlib import Path

fr, ex, out = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
RENAMES = {"EGG_GROUP_UNDISCOVERED": "EGG_GROUP_NO_EGGS_DISCOVERED"}


def fr_defs(header: str, prefix: str) -> dict[int, str]:
    t = (fr / "include/constants" / header).read_text()
    return {int(m[2]): m[1] for m in re.finditer(r"#define (" + prefix + r"\w+)\s+(\d+)\b", t)}


def ex_names(headers: list[str], prefix: str) -> set[str]:
    names = set()
    for h in headers:
        names |= set(re.findall(r"\b(" + prefix + r"\w+)\b", (ex / "include/constants" / h).read_text()))
    return names


spec = {"types": ("pokemon.h", "TYPE_", ["pokemon.h"]), "abilities": ("abilities.h", "ABILITY_", ["abilities.h"]),
        "egg_groups": ("pokemon.h", "EGG_GROUP_", ["pokemon.h"]), "growth_rates": ("pokemon.h", "GROWTH_", ["pokemon.h"])}
res, unresolved = {}, {}
for key, (h, prefix, eh) in spec.items():
    have = ex_names(eh, prefix)
    res[key], unresolved[key] = {}, []
    for i, n in sorted(fr_defs(h, prefix).items()):
        n2 = RENAMES.get(n, n)
        if n2 in have:
            res[key][str(i)] = n2
        else:
            unresolved[key].append(f"{n}={i}")
res["types"].pop("255", None)
json.dump({**res, "unresolved": unresolved, "source": "pokefirered include/constants checked against the expansion's"},
          open(out, "w"), indent=1)
print({k: len(v) for k, v in res.items()}, {k: v for k, v in unresolved.items() if v})
