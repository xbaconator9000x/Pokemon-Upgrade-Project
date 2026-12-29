#!/usr/bin/env python3
"""Check that the edits made by tools/make_edited_hack.py arrived in an expansion tree after `upc export --data`.

usage: check_edited_export.py TREE [POKEFIRED_DIR]  (with the decomp, the edited Bulbasaur picture and palette are compared too)
"""
import json
import re
import sys
from pathlib import Path


def main(tree: Path, decomp: Path | None = None) -> int:
    fam = (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    checks = {}
    m = re.search(r"\[SPECIES_BULBASAUR\] =.*?\.baseHP\s*=\s*(\d+)", fam, re.S)
    checks["Bulbasaur base HP 99"] = bool(m) and m[1] == "99"
    checks["Bulbasaur evolves at 17"] = bool(re.search(r"\.evolutions = EVOLUTION\(\{EVO_LEVEL, 17, SPECIES_IVYSAUR\}\)", fam))
    checks["Ivysaur renamed, spelt as in the hack"] = '.speciesName = _("IVYSAURUS")' in fam
    for f in (tree / "src/data/pokemon/level_up_learnsets").glob("gen_*.h"):
        t = f.read_text()
        m = re.search(r"sBulbasaurLevelUpLearnset\[\] = \{(.*?)\};", t, re.S)
        checks[f"{f.name} Bulbasaur learns Ember at 7"] = bool(m) and "LEVEL_UP_MOVE( 7, MOVE_EMBER)" in m[1] and "LEECH_SEED),\n    LEVEL_UP_MOVE(10" not in m[1]
    wild = json.loads((tree / "src/data/wild_encounters.json").read_text())["wild_encounter_groups"][0]["encounters"]
    e = next(x for x in wild if x["map"] == "MAP_ROUTE1" and x["base_label"].endswith("FireRed"))
    checks["Route 1 slot 0 is 4-5 Pidgey"] = e["land_mons"]["mons"][0] == {"min_level": 4, "max_level": 5, "species": "SPECIES_PIDGEY"}
    moves = (tree / "src/data/moves_info.h").read_text()
    m = re.search(r"\[MOVE_POUND\] =.*?\.name = COMPOUND_STRING\(\"([^\"]*)\"\),\s*\.description = COMPOUND_STRING\((.*?)\),\n\s*\.effect", moves, re.S)
    checks["Pound is BASH, spelt as in the hack"] = bool(m) and m[1] == "BASH"
    checks["Pound description edited"] = bool(m) and "big bash" in m[2]
    def block(name):
        m = re.search(r"\[" + name + r"\] =\n    \{\n(.*?)\n    \},", moves, re.S)
        return m[1] if m else ""
    fp = block("MOVE_FIRE_PUNCH")
    checks["Fire Punch paralyses at 35 %"] = "MOVE_EFFECT_PARALYSIS" in fp and ".chance = 35," in fp and "MOVE_EFFECT_BURN" not in fp
    checks["Ember chance 25 %"] = bool(re.search(r"MOVE_EFFECT_BURN,\s*\.chance = 25,", block("MOVE_EMBER")))
    checks["Tackle has a high critical hit ratio"] = bool(re.search(r"\.criticalHitStage = 1,", block("MOVE_TACKLE")))
    sp = (tree / "src/data/pokemon/species_info/gen_1_families.h").read_text()
    m = re.search(r"\[SPECIES_BULBASAUR\] =.*?\.frontPicYOffset = ([^,]*),", sp, re.S)
    checks["Bulbasaur front picture offset is 20"] = bool(m) and m[1].strip() == "20"
    items = (tree / "src/data/items.h").read_text()
    m = re.search(r"\[ITEM_POTION\] =.*?\.price = ([^,]*),", items, re.S)
    checks["Potion costs 123"] = bool(m) and m[1].strip() == "123"
    ab = (tree / "src/data/abilities.h").read_text()
    m = re.search(r"\[ABILITY_STENCH\] =.*?\.description = COMPOUND_STRING\((.*?)\),", ab, re.S)
    checks["Stench description edited"] = bool(m) and "Keeps the weak away." in m[1]
    if decomp is not None:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        from upc.export_tilesets import jasc_to_gba_pal, png_to_tiles
        src = decomp / "graphics/pokemon/bulbasaur"
        want = png_to_tiles((src / "front.png").read_bytes())
        for name in ("anim_front.png", "anim_front_gba.png"):
            got = png_to_tiles((tree / "graphics/pokemon/bulbasaur" / name).read_bytes())[:0x800]
            checks[f"Bulbasaur {name} carries the edited picture"] = got == want and want[27 * 32] == 0x55
        for name in ("normal.pal", "normal_gba.pal"):
            pal = jasc_to_gba_pal((tree / "graphics/pokemon/bulbasaur" / name).read_text())
            checks[f"Bulbasaur {name} carries the edited palette"] = pal == jasc_to_gba_pal((src / "normal.pal").read_text()) and pal[6:8] == (31).to_bytes(2, "little")
        mb = "graphics/items/icon_palettes/master_ball.pal"
        checks["Master Ball icon palette carries the edit"] = (jasc_to_gba_pal((tree / mb).read_text()) == jasc_to_gba_pal((decomp / mb).read_text())
                                                              and jasc_to_gba_pal((tree / mb).read_text())[8:10] == (0x3E0).to_bytes(2, "little"))
        sp = "graphics/object_events/pics/people/red/red_normal.png"
        got = png_to_tiles((tree / sp).read_bytes())[:32]
        checks["Red's overworld sprite carries the edited tile"] = got == bytes([0x55]) * 32 == png_to_tiles((decomp / "graphics/object_events/pics/people/red_normal.png").read_bytes())[:32]
    for k, v in checks.items():
        print(("ok   " if v else "FAIL ") + k)
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None))
