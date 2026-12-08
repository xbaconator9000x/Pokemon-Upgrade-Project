"""Hard mode trainers for the Jessie & James style difficulty pack.

Reads the Hard roster (one row per party member, from the hack's Hard tables) and appends a second block per trainer
with `Difficulty: Hard` to src/data/trainers_frlg.party. The expansion then holds [DIFFICULTY_HARD][TRAINER_X] next to
the normal entry and picks one with B_VAR_DIFFICULTY. No level caps are involved."""
import csv
import re
from collections import OrderedDict
from pathlib import Path

from . import export as ex

# hack AI bits -> expansion AI flag names (trainerproc spelling)
AI_BITS = {0: "Check Bad Move", 1: "Try To Faint", 2: "Check Viability", 3: "Force Setup First Turn",
           6: "Prefer Baton Pass", 8: "Hp Aware", 9: "Powerful Status", 10: "Smart Switching"}
BATTLE_ITEMS = {"Poción": "ITEM_POTION", "Súper Poción": "ITEM_SUPER_POTION", "Híper Poción": "ITEM_HYPER_POTION",
                "Restau. Todo": "ITEM_FULL_RESTORE", "Cura Total": "ITEM_FULL_HEAL", "Ataque X": "ITEM_X_ATTACK",
                "Especial X": "ITEM_X_SP_ATK"}
STATS = (("ev_hp", "HP"), ("ev_atk", "Atk"), ("ev_def", "Def"), ("ev_spa", "SpA"), ("ev_spd", "SpD"), ("ev_spe", "Spe"))


def read_roster(path: Path, mode: str = "Modern") -> "OrderedDict[int, list[dict]]":
    out: OrderedDict = OrderedDict()
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["mode"].lower() == mode.lower():
                out.setdefault(int(r["trainer_id"]), []).append(r)
    return out


def _species(name: str) -> str:
    n = name.upper().replace("♀", "_F").replace("♂", "_M").replace("’", "").replace("'", "")
    return "SPECIES_" + re.sub(r"[^A-Z0-9]+", "_", n).strip("_")


def is_placeholder(row: dict) -> bool:
    """An empty slot in the hack's table: level 0 or a "??????????" species."""
    return int(row["level"] or 0) <= 0 or not row["species"].strip("? ")


def ai_names(flags: int) -> list[str]:
    return [n for b, n in AI_BITS.items() if flags >> b & 1]


def hard_block(const: str, rows: list[dict], base_block: str, valid: dict, report: dict) -> str:
    """Copy the normal block's header (name, class, pic, music, items), then swap in the Hard AI and party."""
    head = []
    for line in base_block.splitlines():
        if line == "":
            break
        if line.startswith(("Items:", "AI:", "Double Battle:")):
            continue
        head.append(line)
    r0 = rows[0]
    head.append("Difficulty: Hard")
    items = [c for c in (BATTLE_ITEMS.get(n.strip()) for n in r0["battle_items"].split(" / ")) if c and c in valid["items"]][:4]
    if items:
        head.append("Items: " + " / ".join(items))
    head.append("Double Battle: " + ("Yes" if r0["double_battle"].lower().startswith("y") else "No"))
    ai = ai_names(int(r0["ai_flags"], 16))
    if ai:
        head.append("AI: " + " / ".join(ai))
    lines = head
    for r in sorted(rows, key=lambda r: int(r["slot"])):
        sp = _species(r["species"])
        if sp not in valid["species"]:
            report.setdefault("unknown_species", set()).add(sp)
            sp = ex.STAND_IN_SPECIES
        held = ex._const("items", int(r["held_item_id"]), valid, report) if int(r["held_item_id"] or 0) else None
        lines += ["", sp + (" @ " + held if held else ""), f"Level: {int(r['level'])}"]
        evs = [f"{r[k]} {n}" for k, n in STATS if int(r[k] or 0)]
        if evs:
            lines.append("EVs: " + " / ".join(evs))
        iv = int(r["iv"]) * 31 // 255
        lines.append("IVs: " + " / ".join(f"{iv} {n}" for _, n in STATS))
        if r["nature"] and r["nature"].lower() != "random":
            lines.append(f"{r['nature']} Nature")
        for k in ("move1_id", "move2_id", "move3_id", "move4_id"):
            if int(r[k] or 0):
                mv = ex._const("moves", int(r[k]), valid, report)
                if mv:
                    lines.append("- " + mv)
    return "\n".join(lines) + "\n"


def apply(tree: Path, roster_csv: Path, mode: str = "Modern") -> dict:
    tree = Path(tree)
    path = tree / "src/data/trainers_frlg.party"
    text = path.read_text()
    valid = {"species": ex.expansion_constants(tree, "species.h", "SPECIES_"),
             "moves": ex.expansion_constants(tree, "moves.h", "MOVE_"),
             "items": ex.expansion_constants(tree, "items.h", "ITEM_")}
    if "Difficulty: Hard" in text:
        return {"hard_trainers": 0, "note": "already applied"}
    roster = read_roster(roster_csv, mode)
    report: dict = {}
    base = {m[1]: m[0] for m in ((m.group(0), m.group(1)) for m in re.finditer(
        r"^=== (TRAINER_\w+) ===\n.*?(?=^=== |\Z)", text, re.M | re.S))}
    extra, missing, empty = [], [], []
    for tid, rows in roster.items():
        rows = [r for r in rows if not is_placeholder(r)]
        if not rows:  # no real Hard party: Hard keeps the normal trainer
            empty.append(tid)
            continue
        const = ex.TABLES["trainers"].get(str(tid))
        if const not in base:
            missing.append(tid)
            continue
        extra.append(hard_block(const, rows, base[const], valid, report))
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(extra))
    rep = {k: sorted(map(str, v)) for k, v in report.items()}
    rep.update({"hard_trainers": len(extra), "not_in_tree": missing, "empty_in_roster": empty})
    return rep
