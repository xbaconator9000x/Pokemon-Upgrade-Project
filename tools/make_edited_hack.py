#!/usr/bin/env python3
"""Turn a pret/pokefirered checkout into a small 'data hack': a handful of edits to species, learnsets, evolutions,
wild encounters, move and item data. CI builds the edited ROM, exports it and checks (tools/check_edited_export.py)
that every edit arrived in the expansion tree, which proves the exporter carries a hack's values and not only the
vanilla ones.

usage: make_edited_hack.py POKEFIRED_DIR
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc.export_tilesets import png_to_tiles, tiles_to_png  # noqa: E402


def sub(path: Path, pattern: str, repl: str, count: int = 1, flags: int = re.S) -> None:
    text = path.read_text()
    new, n = re.subn(pattern, repl, text, count=count, flags=flags)
    if n != count:
        raise SystemExit(f"edit did not apply ({n} of {count}): {path} {pattern!r}")
    path.write_text(new)


def main(root: Path) -> None:
    d = root / "src/data"
    sub(d / "pokemon/species_info.h", r"(\[SPECIES_BULBASAUR\] =\s*\{\s*\.baseHP = )45", r"\g<1>99")
    sub(d / "pokemon/level_up_learnsets.h", r"(sBulbasaurLevelUpLearnset\[\] = \{.*?LEVEL_UP_MOVE\(7, )MOVE_LEECH_SEED", r"\g<1>MOVE_EMBER")
    sub(d / "pokemon/evolution.h", r"(\[SPECIES_BULBASAUR\]\s*= \{\{EVO_LEVEL, )16", r"\g<1>17")
    wild = d / "wild_encounters.json"  # wild_encounters.h is generated from it at build time
    w = json.loads(wild.read_text())
    ent = next(e for g in w["wild_encounter_groups"] for e in g["encounters"] if e["map"] == "MAP_ROUTE1" and e["base_label"].endswith("FireRed"))
    ent["land_mons"]["mons"][0].update(min_level=4, max_level=5)
    wild.write_text(json.dumps(w, indent=2) + "\n")
    sub(d / "text/move_names.h", r'\[MOVE_POUND\](\s*)= _\("POUND"\)', r'[MOVE_POUND]\1= _("BASH")')
    sub(root / "src/move_descriptions.c", r'(gMoveDescription_Pound\[\] = _\()"[^"]*"', r'\g<1>"Hits the foe\\nwith a big bash."')
    sub(d / "text/species_names.h", r'\[SPECIES_IVYSAUR\](\s*)= _\("IVYSAUR"\)', r'[SPECIES_IVYSAUR]\1= _("IVYSAURUS")')
    sub(d / "text/abilities.h", r'(sStenchDescription\[\] = _\()"[^"]*"', r'\g<1>"Keeps the weak away."')
    items = d / "items.json"
    j = json.loads(items.read_text())
    for it in j["items"]:
        if it.get("itemId") == "ITEM_POTION":
            it["price"] = 123
    items.write_text(json.dumps(j, indent=2) + "\n")
    moves = d / "battle_moves.h"  # effects: Fire Punch paralyses (35 %), Ember's chance is 25 %, Tackle gets a high critical hit ratio
    sub(moves, r"(\[MOVE_FIRE_PUNCH\] =\s*\{\s*\.effect = )EFFECT_BURN_HIT(.*?\.secondaryEffectChance = )10", r"\g<1>EFFECT_PARALYZE_HIT\g<2>35")
    sub(moves, r"(\[MOVE_EMBER\] =\s*\{.*?\.secondaryEffectChance = )10", r"\g<1>25")
    sub(moves, r"(\[MOVE_TACKLE\] =\s*\{\s*\.effect = )EFFECT_HIT", r"\g<1>EFFECT_HIGH_CRITICAL")
    # graphics: Bulbasaur's front picture gets a block of colour 5 in its middle, its normal palette a bright red colour 3
    gfx = root / "graphics/pokemon/bulbasaur"
    tiles = bytearray(png_to_tiles((gfx / "front.png").read_bytes()))
    for i in range(27 * 32, 29 * 32):
        tiles[i] = 0x55
    (gfx / "front.png").write_bytes(tiles_to_png(bytes(tiles), None, 8))
    sub(gfx / "normal.pal", r"((?:[^\n]*\n){6})[^\n]*\n", r"\g<1>255 0 0\n", flags=re.S)
    # an item icon palette: the Master Ball's colour 4 turns bright green
    sub(root / "graphics/items/icon_palettes/master_ball.pal", r"((?:[^\n]*\n){7})[^\n]*\n", r"\g<1>0 255 0\n", flags=re.S)
    # an overworld sprite: the first tile of the player's first walking frame turns solid colour 5
    red = root / "graphics/object_events/pics/people/red_normal.png"
    tiles = bytearray(png_to_tiles(red.read_bytes()))
    tiles[0:32] = bytes([0x55]) * 32
    red.write_bytes(tiles_to_png(bytes(tiles), None, 18))
    # where Bulbasaur's front picture sits: y offset 16 becomes 20
    sub(root / "src/data/pokemon_graphics/front_pic_coordinates.h", r"(\[SPECIES_BULBASAUR\] =\s*\{\s*\.size = MON_COORDS_SIZE\(\d+, \d+\),\s*\.y_offset = )16", r"\g<1>20", flags=re.S)
    print("applied 17 edits")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
