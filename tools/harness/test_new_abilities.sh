#!/bin/bash
# test_new_abilities.sh ENGINE WORK: puts every ability of upc/new_abilities.py and every move of upc/new_moves.py into a copy of the engine and runs its battle tests on them (about 15 minutes)
set -e
here=$(cd "$(dirname "$0")/../.." && pwd); rm -rf "$2"; cp -a "$1" "$2"; cd "$2"
PYTHONPATH=$here python3 - <<'P'
from pathlib import Path
from upc import new_abilities as n
names = {k: f"ABILITY_UPC_{k}" for k in n.WHAT}
h, i = Path("include/constants/abilities.h"), Path("src/data/abilities.h")
h.write_text(h.read_text().replace("    ABILITIES_COUNT_GEN9,", "".join(f"    {c},\n" for c in names.values()) + "    ABILITIES_COUNT_GEN9,", 1))
t = i.read_text(); k = t.rfind("};\n")
i.write_text(t[:k] + "".join(f'    [{c}] = {{ .name = _("{a[:14].title()}"), .description = COMPOUND_STRING("-"), .aiRating = 1, }},\n' for a, c in names.items()) + t[k:])
print(n.apply(Path("."), names))
from upc import new_moves as w
moves = {**{k: ("EFFECT_HIT", "") for k in w.FIX}, **{k: ("EFFECT_STAT_CHANGE", "") for k in w.MORE}}
plus = lambda s: f"        .additionalEffects = ADDITIONAL_EFFECTS({{ .moveEffect = STAT_CHANGE_EFFECT_PLUS, {s} }}),\n"
moves.update({"DRACO_BARRAGE": ("EFFECT_RECOIL", "        .argument = { .recoilPercentage = 25 },\n"), "LIFE_BALLAD": ("EFFECT_HEAL_BELL", ""), "LIFE_CONTROL": ("EFFECT_RESTORE_HP", ""),
              "WAKING_CHAKRA": ("EFFECT_INGRAIN", ""), "WARDING_MIST": ("EFFECT_SAFEGUARD", ""), "SUMMER_TANGO": ("EFFECT_STAT_CHANGE", plus(".evasion = 1")),
              "SPRING_TANGO": ("EFFECT_STAT_CHANGE", plus(".speed = 1")), "BRIGHT_SONG": ("EFFECT_STAT_CHANGE", plus(".accuracy = 2")), "CHIME_BOOST": ("EFFECT_STAT_CHANGE", plus(".speed = 2")),
              "KUMOGAKURE": ("EFFECT_STAT_CHANGE", plus(".evasion = 2")), "SHOGUN_DECOY": ("EFFECT_STAT_CHANGE", plus(".attack = 1, .defense = 1"))})
types = {"DRACO_BARRAGE": "TYPE_DRAGON", "SUMMER_TANGO": "TYPE_FIRE"}
h, i = Path("include/constants/moves.h"), Path("src/data/moves_info.h")
h.write_text(h.read_text().replace("    MOVES_COUNT_GEN9,", "".join(f"    MOVE_UPC_{c},\n" for c in moves) + "    MOVES_COUNT_GEN9,", 1))
t = i.read_text(); k = t.rfind("};\n")
def block(c):
    e, more = moves[c]; hit = e in ("EFFECT_HIT", "EFFECT_RECOIL")
    return (f"    [MOVE_UPC_{c}] =\n    {{\n        .name = COMPOUND_STRING(\"{c[:12].title().replace('_', ' ')}\"),\n        .description = COMPOUND_STRING(\"-\"),\n        .effect = {e},\n        .power = {60 if hit else 0},\n"
            f"        .type = {types.get(c, 'TYPE_NORMAL')},\n        .accuracy = {100 if hit else 0},\n        .pp = 10,\n        .target = {'TARGET_SELECTED' if hit else 'TARGET_USER'},\n"
            f"        .ignoresProtect = {'FALSE' if hit else 'TRUE'},\n        .category = DAMAGE_CATEGORY_{'PHYSICAL' if hit else 'STATUS'},\n{more}        .battleAnimScript = gBattleAnimMove_Pound,\n    }},\n")
i.write_text(t[:k] + "".join(map(block, moves)) + t[k:])
got = w.apply(None, Path("."))["moves"]
assert set(got) == set(moves), set(moves) - set(got)
P
find test -name '*.c' ! -name 'test_*' -delete
cp "$here/tools/harness/new_abilities_test.c" "$here/tools/harness/new_moves_test.c" test/battle/ability/
make check -j"$(nproc)" TESTS=UPC
