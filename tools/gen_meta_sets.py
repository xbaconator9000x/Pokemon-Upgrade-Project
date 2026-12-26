"""Write upc/data/meta_sets.json: the competitive sets the generated Hard mode chooses from.

They come from Pokemon Showdown's random battle sets (npm package pokemon-showdown, MIT licence): for every species a few roles, each with
the moves and abilities that go with it. Smogon's own analyses are not used: their licence does not allow it.
usage: gen_meta_sets.py PACKAGE_DIR   (the unpacked npm package)"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROLES = {"Setup Sweeper": "setup", "Fast Bulky Setup": "setup", "Bulky Setup": "bulkysetup", "Berry Sweeper": "setup", "Fast Attacker": "attacker",
         "Wallbreaker": "breaker", "Bulky Attacker": "bulky", "AV Pivot": "bulky", "Generalist": "bulky", "Bulky Support": "support",
         "Fast Support": "faststatus", "Staller": "stall", "Doubles Wallbreaker": None}
GENS = ("gen9", "gen8", "gen7", "gen6", "gen5", "gen4", "gen3", "gen9baby")
key = lambda s: re.sub(r"[^A-Z0-9]", "", s.upper())  # noqa: E731


def main(root: Path) -> None:
    js = f"const d=require({json.dumps(str((root / 'dist/data/pokedex.js').resolve()))}).Pokedex;const o={{}};for(const k in d)o[k]=d[k].types;console.log(JSON.stringify(o))"
    types = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
    out: dict = {}
    for gen in GENS:
        sets = json.loads((root / f"dist/data/random-battles/{gen}/sets.json").read_text())
        for species, entry in sets.items():
            sp = out.setdefault(key(species), {"t": [t.upper() for t in types.get(species, [])], "s": []})
            for s in entry["sets"]:
                role = ROLES.get(s["role"])
                moves = sorted({key(m) for m in s["movepool"] if not key(m).startswith(("HIDDENPOWER", "TERABLAST"))})
                if not role or len(moves) < 3 or any(set(moves) <= set(x[1]) and x[0] == role for x in sp["s"]) or len(sp["s"]) >= 7:
                    continue
                sp["s"].append([role, moves, [key(a) for a in s.get("abilities", [])]])
    out = {k: v for k, v in sorted(out.items()) if v["s"] and v["t"]}
    note = "Role sets from Pokemon Showdown's random battles, Copyright (c) 2011-2026 Guangcong Luo and other contributors, MIT licence"
    f = Path(__file__).resolve().parent.parent / "upc/data/meta_sets.json"
    f.write_text(json.dumps({"_": note, "sets": out}, separators=(",", ":")) + "\n")
    print(len(out), "species,", sum(len(v["s"]) for v in out.values()), "sets,", f.stat().st_size, "bytes")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
