"""The Dynamic Pokemon Expansion's species numbers -> the expansion's constants (upc/data/dpe_species.json). CFRU hacks keep these numbers, and
their names tables call every form by the name of its species, so the number is what tells an Alolan Rattata from the other.

    python3 tools/gen_dpe_forms.py DPE_SOURCE EXPANSION_TREE OUT.json"""
import json
import re
import sys
from pathlib import Path

dpe, tree, out = map(Path, sys.argv[1:4])
flat = lambda s: s.replace("_", "")
ours = set(re.findall(r"\bSPECIES_\w+", (tree / "include/constants/species.h").read_text()))
by = {flat(n): n for n in ours}
END = {"_A": "_ALOLA", "_G": "_GALAR", "_H": "_HISUI", "_GIGA": "_GMAX", "_F": "_F", "_FEMALE": "_F", "_FIGHT": "_FIGHTING", "_XL": "_SUPER", "_L": "_LARGE", "_M": "_AVERAGE",
       "_SUN": "_SUNSHINE", "_PRIMAL": "_ORIGIN", "_Y": "_POM_POM", "_P": "_PAU", "_S": "_SENSU", "_N": "_MIDNIGHT", "_G_ZEN": "_GALAR_ZEN", "_RED": "_RED_STRIPED", "_BLUE": "_BLUE_STRIPED"}
FIXED = {"SPECIES_FARFETCHED": "SPECIES_FARFETCHD", "SPECIES_FARFETCHD_G": "SPECIES_FARFETCHD_GALAR", "SPECIES_WISHIWASHI_S": "SPECIES_WISHIWASHI_SCHOOL", "SPECIES_MAGEARNA_P": "SPECIES_MAGEARNA_ORIGINAL",
         "SPECIES_ASHGRENINJA": "SPECIES_GRENINJA_ASH", "SPECIES_FURFROU_PHAROAH": "SPECIES_FURFROU_PHARAOH", "SPECIES_PICHU_SPIKY": "SPECIES_PICHU_SPIKY_EARED",
         "SPECIES_XERNEAS_NATURAL": "SPECIES_XERNEAS_NEUTRAL", "SPECIES_URSHIFU_SINGLE": "SPECIES_URSHIFU_SINGLE_STRIKE", "SPECIES_URSHIFU_RAPID": "SPECIES_URSHIFU_RAPID_STRIKE",
         "SPECIES_SINISTEA_CHIPPED": "SPECIES_SINISTEA_ANTIQUE", "SPECIES_POLTEAGEIST_CHIPPED": "SPECIES_POLTEAGEIST_ANTIQUE", "SPECIES_CALYREX_ICE_RIDER": "SPECIES_CALYREX_ICE",
         "SPECIES_CALYREX_SHADOW_RIDER": "SPECIES_CALYREX_SHADOW", "SPECIES_MINIOR_SHIELD": "SPECIES_MINIOR_METEOR_RED", "SPECIES_DARMANITAN_G": "SPECIES_DARMANITAN_GALAR_STANDARD",
         "SPECIES_URSHIFU_SINGLE_GIGA": "SPECIES_URSHIFU_SINGLE_STRIKE_GMAX", "SPECIES_URSHIFU_RAPID_GIGA": "SPECIES_URSHIFU_RAPID_STRIKE_GMAX", "SPECIES_TOXTRICITY_GIGA": "SPECIES_TOXTRICITY_AMPED_GMAX"}
rows, left = {}, []
for n, v in re.findall(r"#define (SPECIES_\w+)\s+(0x\w+)", (dpe / "include/species.h").read_text()):
    c = FIXED.get(n) or by.get(flat(n))
    if c is None and n.startswith("SPECIES_PIKACHU_CAP_"):
        c = n.replace("_CAP", "")
    for a, b in END.items():
        if c not in ours and n.endswith(a):
            c = n[:-len(a)] + b
    if c in ours:
        rows[int(v, 0)] = c
    elif int(v, 0) > 411:
        left.append((n, c))
out.write_text(json.dumps({str(k): v for k, v in sorted(rows.items())}, indent=0) + "\n")
print(len(rows), "left:", left)
