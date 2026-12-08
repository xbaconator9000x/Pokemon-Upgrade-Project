"""Generated Hard mode for a hack that has no Hard roster of its own.

Reads the trainer blocks already written to src/data/trainers_frlg.party and adds a `Difficulty: Hard` copy of each, with:
  * levels raised by 12 percent (15 for bosses), at least one level
  * IVs by level tier (bosses at the maximum)
  * held items by level: berries early, then Sitrus; bosses get Leftovers, Lum and similar, never the same item twice
  * battle items by level (potions up to Full Restore, Full Heal, X items) in place of the trainer's own
  * AI: Check Bad Move, Try To Faint, Check Viability, Smart Switching; bosses add Force Setup First Turn, HP Aware and
    Powerful Status
  * movesets, natures and EVs by tier (upc.hard_moves), seeded by the trainer constant
No level caps. Use upc.export_hard instead when the hack ships a Hard roster."""

from __future__ import annotations

import random
import re
from pathlib import Path

from . import hard_moves

LEVEL_PCT = 12
BOSS_PCT = 15
BOSS_CLASSES = {"Leader", "Leader Frlg", "Elite Four", "Elite Four Frlg", "Champion", "Champion Frlg", "Boss Frlg",
                "Aqua Leader", "Magma Leader", "Aqua Admin", "Magma Admin", "Rival Late Frlg"}
# the rival is a boss for movesets from the first fight; levels, items and AI treat the early rival as before
MOVESET_BOSS_CLASSES = BOSS_CLASSES | {"Rival", "Rival Early Frlg"}
STAT_ORDER = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")
BASE_AI = ["Check Bad Move", "Try To Faint", "Check Viability", "Smart Switching"]
BOSS_AI = BASE_AI + ["Force Setup First Turn", "Hp Aware", "Powerful Status"]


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


def battle_items(level: int, boss: bool, index: int) -> list[str]:
    if level < 10:
        return []
    heal = heal_item(level, boss)
    out = [heal]
    if boss and level >= 16:
        out.append("ITEM_FULL_RESTORE" if level >= 61 else "ITEM_HYPER_POTION" if level >= 41 else heal)
    if level >= 20:
        out.append("ITEM_FULL_HEAL")
        out.append("ITEM_X_ATTACK" if index % 2 else ("ITEM_X_SPEED" if level >= 30 else "ITEM_X_DEFEND"))
    return out[:4]


def held_choices(level: int, boss: bool) -> list[str]:
    if level < 15:
        return ["ITEM_ORAN_BERRY"]
    if level < 25:
        return ["ITEM_ORAN_BERRY", "ITEM_SITRUS_BERRY"]
    if boss:
        return ["ITEM_LEFTOVERS", "ITEM_SITRUS_BERRY", "ITEM_LUM_BERRY", "ITEM_SCOPE_LENS", "ITEM_SHELL_BELL", "ITEM_QUICK_CLAW"]
    return ["ITEM_SITRUS_BERRY", "ITEM_ORAN_BERRY"]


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


def tune(mon: str, level: int, boss: bool, data: "hard_moves.Data", seed: str, used: set | None = None) -> str:
    """Phase 2 for one party member: moves, nature and EVs for its tier."""
    tier = hard_moves.tier_of(level, boss)
    if tier == "basic":
        return mon
    lines = mon.splitlines()
    name = species_constant(lines[0])
    if name not in data.species:
        return mon
    rng = random.Random(seed)
    current = [move_constant(l) for l in lines if l.startswith("-")]
    chosen = hard_moves.moveset(data, name, level, tier, current, rng, used)
    moves = chosen or current
    nature = hard_moves.nature(data, name, moves, rng)
    spread = hard_moves.evs(data, name, moves, level, tier)
    drop = ["Nature:"] + (["-"] if chosen else []) + (["EVs:"] if spread else [])
    out = [l for l in lines if not l.startswith(tuple(drop)) and not l.endswith(" Nature")]
    first_move = next((i for i, l in enumerate(out) if l.startswith("-")), len(out))
    extra = []
    if spread:
        extra.append("EVs: " + " / ".join(f"{spread[s]} {s}" for s in STAT_ORDER if s in spread))
    if nature:
        extra.append(f"{nature} Nature")
    out[first_move:first_move] = extra
    if chosen:
        out += ["- " + m for m in chosen]
    return "\n".join(out)


def hard_copy(block: str, valid_items: set[str] | None = None, data: "hard_moves.Data | None" = None) -> str:
    """The Hard version of one normal trainer block."""
    head, _, rest = block.partition("\n\n")
    boss = any(l == f"Class: {c}" for l in head.splitlines() for c in BOSS_CLASSES)
    moveset_boss = any(l == f"Class: {c}" for l in head.splitlines() for c in MOVESET_BOSS_CLASSES)
    trainer = head.splitlines()[0].strip("= ")
    lines = [l for l in head.splitlines() if not l.startswith(("Items:", "AI:", "Difficulty:"))]
    mons = [m for m in re.split(r"\n\n+", rest.strip("\n")) if m.strip()] if rest.strip() else []
    levels = [int(re.search(r"^Level: (\d+)", m, re.M).group(1)) for m in mons if re.search(r"^Level: (\d+)", m, re.M)]
    top = max(levels) if levels else 1
    tid = sum(map(ord, lines[0])) % 2
    out_head = lines[:]
    out_head.insert(next((i for i, l in enumerate(out_head) if l.startswith("Double Battle:")), len(out_head)), "Difficulty: Hard")
    items = [i for i in battle_items(new_level(top, boss), boss, tid) if not valid_items or i in valid_items]
    if items:
        out_head.insert(out_head.index("Difficulty: Hard") + 1, "Items: " + " / ".join(items))
    out_head.append("AI: " + " / ".join(BOSS_AI if boss else BASE_AI))
    used: set[str] = set()
    out_mons = []
    utilities: set[str] = set()  # set-up and status moves already given to this team
    for n, m in enumerate(mons):
        lv = re.search(r"^Level: (\d+)", m, re.M)
        if not lv:
            out_mons.append(m)
            continue
        level = new_level(int(lv.group(1)), boss)
        m = re.sub(r"^Level: \d+", f"Level: {level}", m, count=1, flags=re.M)
        iv = tier_iv(level, boss)
        m = re.sub(r"^IVs: .*$", "IVs: " + " / ".join(f"{iv} {s}" for s in ("HP", "Atk", "Def", "SpA", "SpD", "Spe")), m, count=1, flags=re.M)
        first = m.splitlines()[0]
        if " @ " not in first:
            for c in held_choices(level, boss):
                if c not in used and (not valid_items or c in valid_items):
                    used.add(c)
                    m = first + " @ " + c + m[len(first):]
                    break
        else:
            used.add(first.split(" @ ")[1].strip())
        if data:
            m = tune(m, level, moveset_boss, data, f"{trainer}:{n}", utilities)
        out_mons.append(m)
    return "\n".join(out_head) + "\n\n" + "\n\n".join(out_mons) + "\n"


def apply(tree: Path) -> dict:
    tree = Path(tree)
    path = tree / "src/data/trainers_frlg.party"
    text = path.read_text()
    if "Difficulty: Hard" in text:
        return {"hard_trainers": 0, "note": "already has Hard trainers"}
    from .export import expansion_constants
    valid = expansion_constants(tree, "items.h", "ITEM_") or None
    blocks = [m.group(0) for m in _BLOCK.finditer(text) if m.group(1) != "TRAINER_NONE" and "\nParty" not in m.group(0)]
    data = hard_moves.load(tree)
    extra = [hard_copy(b, valid, data) for b in blocks if re.search(r"^Level: \d+", b, re.M)]
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(extra))
    report = {"hard_trainers": len(extra), "boss_classes": sorted(MOVESET_BOSS_CLASSES),
              "movesets": "tuned" if data else "kept: the tree has no species or move data"}
    return report
