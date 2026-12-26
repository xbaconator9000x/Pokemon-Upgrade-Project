"""Exporter: write game content derived from a FireRed ROM into a pokeemerald-expansion tree.

Slice A: trainers (src/data/trainers_frlg.party). Names come from upc/data/frlg_tables.json, which
tools/gen_frlg_tables.py builds from the two decomps' own sources. Anything that cannot be mapped is
collected in the returned report instead of being guessed.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

TABLES = json.loads((Path(__file__).parent / "data" / "frlg_tables.json").read_text())
ITEMS0 = dict(TABLES["items"])          # as FireRed numbers them; the hack's names change the other one


def second_item(i: int) -> bool:
    """Is there another item with the same name that is meant first: FireRed's own number, else the lowest? (Unbound has a second Poke Ball
    that costs nothing, and its price went to the real one.)"""
    from .species_names import BLANK
    plain = lambda c: (c or "").replace("_", "")          # ITEM_UP_GRADE is ITEM_UPGRADE  # noqa: E731
    c = plain(TABLES["items"].get(str(i)))
    same = [int(k) for k, v in TABLES["items"].items() if plain(v) == c]
    return bool(c) and len(same) > 1 and i != min(same, key=lambda k: (k in BLANK, plain(ITEMS0.get(str(k))) != c, k))
# The expansion enables battle-transition mugshots for the Elite Four and the Champion; FireRed has no such data.
MUGSHOTS = {"Elite Four Lorelei Frlg": "Purple", "Elite Four Bruno Frlg": "Green",
            "Elite Four Agatha Frlg": "Pink", "Elite Four Lance Frlg": "Blue"}
STOCK_NONE = """=== TRAINER_NONE ===
Name: PH
Class: Pkmn Trainer 1
Pic: Hiker Frlg
Gender: Male
Music: Serious
Double Battle: No
"""


def expansion_constants(tree: Path, header: str, prefix: str) -> set[str]:
    p = tree / "include" / "constants" / header
    return set(re.findall(r"\b(" + prefix + r"\w+)", p.read_text())) if p.exists() else set()


def trainer_order(tree: Path) -> list[str]:
    """TRAINER_* names in the expansion's FRLG constants, in id order."""
    p = tree / "include/constants/opponents_frlg.h"
    pairs = [(int(m[2]), m[1]) for m in re.finditer(r"#define (TRAINER_\w+)\s+(\d+)\s*$", p.read_text(), re.M)]
    return [n for _, n in sorted(pairs)]


def _title(ids: dict, k: int, kind: str, report: dict, default: str) -> str:
    v = ids.get(str(k))
    if v is None:
        report.setdefault("unmapped_" + kind, set()).add(k)
        return default
    return v


TRAINER_NAME_LENGTH = 10  # include/constants/global.h


def trainer_block(t: dict, const: str, valid: dict, report: dict) -> str:
    T = TABLES
    name = t["name"]
    if len(name) > TRAINER_NAME_LENGTH:  # a hack can use a longer name than the expansion's array holds
        report.setdefault("names_truncated", []).append(f"{const}: {name}")
        name = name[:TRAINER_NAME_LENGTH]
    lines = [f"=== {const} ===", f"Name: {name}"]
    lines.append("Class: " + _title(T["trainer_class"], t["trainer_class"], "class", report, "Pkmn Trainer 1"))
    if str(t["pic"]) not in T["trainer_pic"]:
        lines.append(f"Pic: Upc {t['pic']}")  # a picture the hack added; export_graphics registers TRAINER_PIC_UPC_<id>
    else:
        lines.append("Pic: " + _title(T["trainer_pic"], t["pic"], "pic", report, "Hiker Frlg"))
    gm = t["gender_music"]
    lines.append("Gender: " + ("Female" if gm & 0x80 else "Male"))
    lines.append("Music: " + _title(T["trainer_music"], gm & 0x7F, "music", report, "Serious"))
    items = [c for c in (_const("items", i, valid, report) for i in t["items"] if i) if c]
    if items:
        lines.append("Items: " + " / ".join(items))
    lines.append("Double Battle: " + ("Yes" if t["double_battle"] else "No"))
    ai = [T["ai_flag_names"][str(b)] for b in range(32) if t["ai_flags"] >> b & 1 and str(b) in T["ai_flag_names"]]
    if t.get("cfru") and t["ai_flags"] & 6:      # CFRU's flags: 2 plays well and switches, 4 does all it can
        ai = ["Smart Trainer", "Prediction"] if t["ai_flags"] & 4 else ["Basic Trainer", "Smart Switching", "Smart Mon Choices"]
    if ai:
        lines.append("AI: " + " / ".join(ai))
    pic = next(l[5:] for l in lines if l.startswith("Pic: "))
    klass = next(l[7:] for l in lines if l.startswith("Class: "))
    mug = MUGSHOTS.get(pic) if klass == "Elite Four Frlg" else ("Yellow" if klass == "Champion Frlg" else None)
    if mug:
        lines.append("Mugshot: " + mug)
    for mon in t["party"]:
        if not (1 <= mon["level"] <= 100 and mon["iv"] <= 255 and mon["species"] != 0):
            # not a party member: the hack's trainer table points at other data here
            report.setdefault("bad_party_entries", []).append(const)
            continue
        lines.append("")
        sp = _const("species", mon["species"], valid, report)
        held = _const("items", mon["held_item"], valid, report) if mon.get("held_item") else None
        lines.append(sp + (" @ " + held if held else ""))
        lines.append(f"Level: {mon['level']}")
        if mon.get("build"):
            from . import trainer_builds
            from .export_species import ST
            ability = ST["abilities"].get(str(mon["build"].get("ability_id")))
            lines += trainer_builds.lines(mon["build"], ability if not valid.get("abilities") or ability in valid["abilities"] else None)
        else:
            iv = mon["iv"] * 31 // 255
            lines.append("IVs: " + " / ".join(f"{iv} {s}" for s in ("HP", "Atk", "Def", "SpA", "SpD", "Spe")))
        for m in mon.get("moves", []):
            mv = _const("moves", m, valid, report) if m else None
            if mv:
                lines.append("- " + mv)
    if not any(l.startswith("SPECIES_") for l in lines):  # the format needs at least one member
        lines += ["", STAND_IN_SPECIES, "Level: 1"]
    return "\n".join(lines) + "\n"


STAND_IN_SPECIES = "SPECIES_RATTATA"


def _const(kind: str, i: int, valid: dict, report: dict) -> str | None:
    """The tree's constant for an id, or None when the tree has none (reported). A species the tree does not have is
    replaced by a stand-in so the party still compiles; unknown moves and items are left out."""
    name = TABLES[kind].get(str(i))
    if name is None or (valid.get(kind) and name not in valid[kind]):
        report.setdefault("unknown_" + kind, set()).add(name or i)
        return STAND_IN_SPECIES if kind == "species" else None
    return name


def add_trainer_slots(trainers: list[dict], tree: Path) -> list[str]:
    """FireRed has 119 trainers no script of its own uses (the Ruby and Sapphire leftovers, ids 1 to 88 among them), and the
    expansion leaves them out. They are the first ones a hack fills in, so each with a party gets a constant and a number here;
    without one, the battle would be against nobody."""
    p = Path(tree) / "include/constants/opponents_frlg.h"
    text = p.read_text()
    m = re.search(r"(#define TRAINERS_COUNT_FRLG\s+)(\d+)", text)
    most = re.search(r"#define MAX_TRAINERS_COUNT_FRLG\s+(\d+)", text)
    if not m or not most:
        return []
    have, n, new = set(trainer_order(tree)), int(m[2]), []
    for t in trainers:
        c = TABLES["trainers"].get(str(t["id"]))
        if c and c not in have and t["party"] and n + len(new) < int(most[1]):
            new.append(c)
    if new:
        at = text.rindex("\n", 0, text.index("// NOTE: Because each Trainer")) if "// NOTE: Because each Trainer" in text else m.start()
        text = text[:at] + "".join(f"#define {c:<42} {n + k}\n" for k, c in enumerate(new)) + text[at:]
        p.write_text(re.sub(r"(#define TRAINERS_COUNT_FRLG\s+)\d+", rf"\g<1>{n + len(new)}", text))
    return new


def export_trainers(trainers: list[dict], tree: Path) -> dict:
    """Write src/data/trainers_frlg.party in `tree`. Returns a report dict."""
    tree = Path(tree)
    added = add_trainer_slots(trainers, tree)
    valid = {"species": expansion_constants(tree, "species.h", "SPECIES_"),
             "moves": expansion_constants(tree, "moves.h", "MOVE_"),
             "items": expansion_constants(tree, "items.h", "ITEM_"),
             "abilities": expansion_constants(tree, "abilities.h", "ABILITY_")}
    order = trainer_order(tree)
    wanted = set(order)
    by_const = {TABLES["trainers"].get(str(t["id"])): t for t in trainers}
    report: dict = {}
    blocks, missing, skipped = [], [], []
    for const in order:
        if const == "TRAINER_NONE":
            blocks.append(STOCK_NONE)
        elif const in by_const:
            blocks.append(trainer_block(by_const[const], const, valid, report))
        else:
            missing.append(const)
    for c in by_const:
        if c not in wanted:
            skipped.append(c)
    out = tree / "src/data/trainers_frlg.party"
    stock = out.read_text() if out.exists() else ""
    for const in missing:  # keep the expansion's own block for trainers the ROM does not define
        m = re.search(r"^=== " + const + r" ===\n.*?(?=^=== |\Z)", stock, re.M | re.S)
        if m:
            blocks.append(m[0].rstrip("\n") + "\n")
    out.write_text("\n".join(blocks))
    rep = {k: sorted(map(str, v)) for k, v in report.items()}
    rep.update({"trainers_written": len(blocks) - len(missing), "kept_from_expansion": missing,
                "skipped_not_in_expansion": len(skipped), "slots_added": len(added)})
    return rep
