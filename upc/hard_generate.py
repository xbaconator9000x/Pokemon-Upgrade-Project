"""Generated Hard mode for a hack that has no Hard roster of its own.

Reads the trainer blocks already written to src/data/trainers_frlg.party and adds a `Difficulty: Hard` copy of each. The normal ones are not
touched. The teams, their sets, items and AI are upc.hard_teams' work; this file has the scales (levels, IVs, battle items) and the writing.
No level caps. Use upc.export_hard instead when the hack ships a Hard roster."""

from __future__ import annotations

import copy
import re
from collections import Counter
from pathlib import Path

from . import hard_moves

LEVEL_PCT = 12
BOSS_PCT = 15
BOSS_CLASSES = {"Aqua Leader", "Magma Leader", "Aqua Admin", "Magma Admin", "Leader", "Leader Frlg", "Elite Four", "Elite Four Frlg", "Champion", "Champion Frlg", "Boss Frlg",
                "Aqua Leader", "Magma Leader", "Aqua Admin", "Magma Admin", "Rival Late Frlg"}
# the rival is a boss for movesets from the first fight; levels, items and AI treat the early rival as before
MOVESET_BOSS_CLASSES = BOSS_CLASSES | {"Rival", "Rival Early Frlg"}
STAT_ORDER = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")


def new_level(level: int, boss: bool) -> int:
    return min(100, max(level + 1, level * (100 + (BOSS_PCT if boss else LEVEL_PCT)) // 100))


def tier_iv(level: int, boss: bool) -> int:
    """IV (0 to 31) by level tier; the same tiers as the 0 to 255 scale Jessie & James uses, scaled to 31."""
    raw = 255 if boss else 40 if level < 12 else 80 if level < 20 else 120 if level < 30 else 160 if level < 40 else 200 if level < 50 else 240
    return raw * 31 // 255


def heal_item(level: int, boss: bool) -> str:
    if level < 16:
        return "ITEM_POTION"
    if level < 26:
        return "ITEM_SUPER_POTION"
    if level < 41:
        return "ITEM_SUPER_POTION" if level < 33 and not boss else "ITEM_HYPER_POTION"
    if level < 61:
        return "ITEM_HYPER_POTION"
    return "ITEM_FULL_RESTORE"


_BLOCK = re.compile(r"^=== (TRAINER_\w+) ===\n.*?(?=^=== |\Z)", re.M | re.S)


def species_constant(first_line: str) -> str:
    """SPECIES_X from a party member's first line (`SPECIES_X @ ITEM`, `Mr. Mime`, `Nick (Pikachu) (F)`)."""
    name = first_line.split(" @ ")[0].strip()
    name = re.sub(r"\s*\((?:M|F)\)$", "", name)
    nick = re.search(r"\(([^()]+)\)$", name)
    name = (nick[1] if nick else name).upper().replace("♀", "_F").replace("♂", "_M").replace("’", "").replace("'", "")
    return name if name.startswith("SPECIES_") else "SPECIES_" + re.sub(r"[^A-Z0-9]+", "_", name).strip("_")


def move_constant(line: str) -> str:
    name = line[1:].strip().upper().replace("'", "")
    return name if name.startswith("MOVE_") else "MOVE_" + re.sub(r"[^A-Z0-9]+", "_", name).strip("_")


def apply(tree: Path, members: bool = True) -> dict:
    """members=False keeps every line-up as the hack has it."""
    from . import hard_curated, hard_teams
    from .export import expansion_constants
    from .build_plan import party_file
    path = party_file(tree)
    text = path.read_text()
    if "Difficulty: Hard" in text:
        return {"hard_trainers": 0, "note": "already has Hard trainers"}
    data = hard_moves.load(tree)
    if not data:
        return {"hard_trainers": 0, "note": "the tree has no species or move data to build teams from"}
    blocks = [m.group(0) for m in _BLOCK.finditer(text) if m.group(1) != "TRAINER_NONE" and "\nParty" not in m.group(0)]
    trainers = [hard_teams.parse(b, BOSS_CLASSES, MOVESET_BOSS_CLASSES, data) for b in blocks]
    trainers = [t for t in trainers if t.mons]
    world = hard_teams.world_of(data, trainers, expansion_constants(Path(tree), "items.h", "ITEM_") or None, tree)
    out, wrong, plans, added, by_hand = [], [], Counter(), 0, 0
    curated = hard_curated.load()
    for t in trainers:
        was = copy.deepcopy(t)
        by_hand += members and hard_curated.apply(world, t, curated)
        way = hard_teams.build(world, t, members)
        wrong += hard_teams.lint(world, was, t, way)
        plans[way] += t.boss or t.early_boss
        added += sum(m.added for m in t.mons)
        out.append(hard_teams.write(world, t))
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(out))
    return {"hard_trainers": len(out), "major_trainers": sum(t.boss or t.early_boss for t in trainers), "added_members": added, "teams_by_hand": by_hand, "plans_of_major_trainers": dict(plans), "lint": wrong}
