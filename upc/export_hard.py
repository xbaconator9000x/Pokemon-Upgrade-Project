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


NATURES = ["Hardy", "Lonely", "Brave", "Adamant", "Naughty", "Bold", "Docile", "Relaxed", "Impish", "Lax", "Timid", "Hasty",
           "Serious", "Jolly", "Naive", "Modest", "Mild", "Quiet", "Bashful", "Rash", "Calm", "Gentle", "Sassy", "Careful", "Quirky"]
CREATE_PARTY = 0x112E0        # FireRed 1.0 CreateNPCTrainerParty
MODERN_MARK = 0x4A31          # the halfword the J&J battle mode writes for Modern
PERSONALITY_AT = 0x8000       # a Hard party entry's personality is stored this far past the entry
EV_KEYS = ("ev_hp", "ev_atk", "ev_def", "ev_spe", "ev_spa", "ev_spd")


def _literals(data: bytes, lo: int, hi: int) -> list[int]:
    """The words `ldr rN,[pc,#]` loads in [lo, hi), in code order."""
    out = []
    for o in range(lo, min(hi, len(data) - 4), 2):
        w = int.from_bytes(data[o:o + 2], "little")
        if (w & 0xF800) == 0x4800:
            lit = ((o + 4) & ~3) + (w & 0xFF) * 4
            if lit + 4 <= len(data):
                out.append(int.from_bytes(data[lit:lit + 4], "little"))
    return out


def _is_trainer_table(data: bytes, t: int, n: int = 60) -> bool:
    """n rows of the FireRed trainer struct from row 1: party flags 0-3, 1-6 members, a party in ROM, a terminated name."""
    if not 0 < t < len(data) - n * 40:
        return False
    for k in range(1, n):
        r = data[t + 40 * k:t + 40 * k + 40]
        ptr = int.from_bytes(r[36:40], "little") - 0x08000000
        if r[0] > 3 or not 1 <= int.from_bytes(r[32:36], "little") <= 6 or not 0 < ptr < len(data) or 0xFF not in r[4:16]:
            return False
    return True


def find_hard_tables(data: bytes) -> dict:
    """{"Modern": table, "Classic": table, "ev_spreads": offset or None} from a hack whose CreateNPCTrainerParty branches, on a save
    flag, to copies of the routine that read another trainer table (Jessie & James QoL). {} for any other ROM.

    The branch taken when the battle mode mark matches is the Modern one; with a single table both modes share it."""
    w = data[CREATE_PARTY:CREATE_PARTY + 8]
    if w[:4] != b"\x00\x4b\x18\x47":                   # ldr r3,[pc]; bx r3
        return {}
    stub = (int.from_bytes(w[4:8], "little") & ~1) - 0x08000000
    if not 0 < stub < len(data) - 0x60:
        return {}
    lits = _literals(data, stub, stub + 0x30)
    tables, ev = [], None
    for v in lits:
        t = (v & ~1) - 0x08000000
        if not v & 1 or not 0 < t < len(data) or CREATE_PARTY <= t < CREATE_PARTY + 0x40:
            continue
        found = next((x - 0x08000000 for x in _literals(data, t, t + 0x400) if _is_trainer_table(data, x - 0x08000000)), None)
        if found is None or found in tables:
            continue
        tables.append(found)
        ev = ev if ev is not None else _ev_table(data, t)
    if not tables:
        return {}
    if len(tables) > 1 and MODERN_MARK in lits:
        return {"Modern": tables[0], "Classic": tables[1], "ev_spreads": ev}
    return {"Modern": tables[0], "Classic": tables[0], "ev_spreads": ev}


def _bl(data: bytes, o: int) -> int | None:
    a, b = (int.from_bytes(data[o + k:o + k + 2], "little") for k in (0, 2))
    if (a & 0xF800) != 0xF000 or (b & 0xF800) != 0xF800:
        return None
    d = ((a & 0x7FF) << 11 | (b & 0x7FF)) << 1
    return o + 4 + (d - (1 << 23) if d & (1 << 22) else d)


def _ev_table(data: bytes, code: int) -> int | None:
    """The EV spread table: a helper called from the party code reads the entry's byte 3, then loads six bytes a spread."""
    for o in range(code, code + 0x400, 2):
        t = _bl(data, o)
        if t is None or not 0 < t < len(data) - 0x60:
            continue
        body = data[t:t + 0x50]
        if b"\xc0\x78" in body and b"\x1a\x21" in body:   # ldrb r0,[r0,#3]; movs r1,#MON_DATA_HP_EV
            for v in _literals(data, t, t + 0x50):
                x = v - 0x08000000
                if v >> 24 in (8, 9) and not v & 1 and 0 < x < len(data) - 60:
                    return x
    return None


def rom_roster(data: bytes, base: int, evs: int | None, count: int = 743) -> "OrderedDict[int, list[dict]]":
    """The same rows read_roster gives, straight from a Hard trainer table."""
    u16 = lambda o: int.from_bytes(data[o:o + 2], "little")
    u32 = lambda o: int.from_bytes(data[o:o + 4], "little")
    out: OrderedDict = OrderedDict()
    for t in range(1, count):
        o = base + 40 * t
        flags, n, ptr = data[o], u32(o + 32), u32(o + 36) - 0x08000000
        if flags > 3 or not 1 <= n <= 6 or not 0 < ptr < len(data) - 96:
            continue
        size = 16 if flags & 1 else 8
        for k in range(n):
            e = ptr + size * k
            row = {"trainer_id": t, "slot": k + 1, "ai_flags": hex(u32(o + 28)), "double_battle": "yes" if u32(o + 24) else "no",
                   "battle_item_ids": [u16(o + 16 + 2 * i) for i in range(4)], "iv": u16(e) & 0xFF, "level": data[e + 2],
                   "species_id": u16(e + 4), "species": "", "held_item_id": u16(e + 6) if flags & 2 else 0, "nature": "random"}
            mv = e + (8 if flags & 2 else 6)
            for i in range(4):
                row[f"move{i + 1}_id"] = u16(mv + 2 * i) if flags & 1 else 0
            for key in EV_KEYS:
                row[key] = 0
            if evs is not None:
                if u32(e + PERSONALITY_AT):
                    row["nature"] = NATURES[u32(e + PERSONALITY_AT) % 25]
                if data[e + 3]:
                    for i, key in enumerate(EV_KEYS):
                        row[key] = data[evs + 6 * (data[e + 3] - 1) + i]
            out.setdefault(t, []).append(row)
    return out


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
    if int(row["level"] or 0) <= 0:
        return True
    return not row["species_id"] if "species_id" in row else not row["species"].strip("? ")


def ai_names(flags: int) -> list[str]:
    if flags >> 10 & 1:                 # the pack's own small Radical Red style scripts: the expansion plays that way by itself (docs/difficulty/TEAMS.md)
        boss = flags & 0x308
        return (["Smart Trainer", "Prediction"] if boss else ["Basic Trainer", "Move Omniscience", "Smart Mon Choices", "Smart Switching"]) + ([AI_BITS[6]] if flags >> 6 & 1 else [])
    return [n for b, n in AI_BITS.items() if flags >> b & 1]


def hard_block(const: str, rows: list[dict], base_block: str, valid: dict, report: dict, label: str = "Hard") -> str:
    """Copy the normal block's header (name, class, pic, music, items), then swap in the Hard AI and party."""
    head = []
    for line in base_block.splitlines():
        if line == "":
            break
        if line.startswith(("Items:", "AI:", "Double Battle:")):
            continue
        head.append(line)
    r0 = rows[0]
    head.append("Difficulty: " + label)
    if "battle_item_ids" in r0:
        items = [c for c in (ex._const("items", i, valid, report) for i in r0["battle_item_ids"] if i) if c]
    else:
        items = [c for c in (BATTLE_ITEMS.get(n.strip()) for n in r0["battle_items"].split(" / ")) if c and c in valid["items"]][:4]
    if items:
        head.append("Items: " + " / ".join(items))
    head.append("Double Battle: " + ("Yes" if r0["double_battle"].lower().startswith("y") else "No"))
    ai = ai_names(int(r0["ai_flags"], 16))
    if ai:
        head.append("AI: " + " / ".join(ai))
    lines = head
    for r in sorted(rows, key=lambda r: int(r["slot"])):
        sp = ex._const("species", int(r["species_id"]), valid, report) if "species_id" in r else _species(r["species"])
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
    return apply_rosters(tree, OrderedDict([("Hard", read_roster(roster_csv, mode))]))


def apply_from_rom(rom, tree: Path) -> dict:
    """Hard trainers from the hack's own Hard tables: `Hard` holds the Modern teams, `Hard Classic` the Classic ones where they differ."""
    found = find_hard_tables(rom.data)
    if not found:
        return {}
    sets = OrderedDict([("Hard", rom_roster(rom.data, found["Modern"], found["ev_spreads"]))])
    if found["Classic"] != found["Modern"]:
        sets["Hard Classic"] = rom_roster(rom.data, found["Classic"], found["ev_spreads"])
        _add_level(Path(tree))
    rep = apply_rosters(tree, sets)
    rep["tables"] = {k: hex(v) for k, v in found.items() if v is not None}
    return rep


def _add_level(tree: Path) -> None:
    p = tree / "include/constants/difficulty.h"
    t = p.read_text()
    if "DIFFICULTY_HARD_CLASSIC" not in t:
        p.write_text(t.replace("    DIFFICULTY_HARD,\n", "    DIFFICULTY_HARD,\n    DIFFICULTY_HARD_CLASSIC, // UPC: the Hard teams a Classic mode game uses\n", 1))


def apply_rosters(tree: Path, sets: "OrderedDict[str, dict]") -> dict:
    tree = Path(tree)
    path = tree / "src/data/trainers_frlg.party"
    text = path.read_text()
    valid = {"species": ex.expansion_constants(tree, "species.h", "SPECIES_"),
             "moves": ex.expansion_constants(tree, "moves.h", "MOVE_"),
             "items": ex.expansion_constants(tree, "items.h", "ITEM_")}
    if "Difficulty: Hard" in text:
        return {"hard_trainers": 0, "note": "already applied"}
    report: dict = {}
    base = {m.group(1): m.group(0) for m in re.finditer(r"^=== (TRAINER_\w+) ===\n.*?(?=^=== |\Z)", text, re.M | re.S)}
    extra, missing, empty, counts = [], [], [], {}
    for label, roster in sets.items():
        for tid, rows in roster.items():
            rows = [r for r in rows if not is_placeholder(r)]
            const = ex.TABLES["trainers"].get(str(tid))
            if not rows:  # no real Hard party: Hard keeps the normal trainer
                empty.append(tid)
            elif const not in base:
                missing.append(tid)
            else:
                extra.append(hard_block(const, rows, base[const], valid, report, label))
                counts[label] = counts.get(label, 0) + 1
    path.write_text(text.rstrip("\n") + "\n\n" + "\n".join(extra))
    rep = {k: sorted(map(str, v)) for k, v in report.items()}
    rep.update({"hard_trainers": counts.get("Hard", 0), "not_in_tree": sorted(set(missing)), "empty_in_roster": sorted(set(empty))})
    if len(sets) > 1:
        rep["hard_classic_trainers"] = counts.get("Hard Classic", 0)
    return rep
