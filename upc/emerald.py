"""Minimal Ruby, Sapphire and Emerald (AXVE, AXPE, BPEE) reader: find the main tables and say what was found.

It reuses the name based anchors of upc/firered.py, since the species (11 byte), move and ability (13 byte) names, items
(44 bytes), base stats, move data, trainer and map header layouts are the ones FireRed has. Only the table lengths differ.
Nothing is exported from these games yet.
"""

from __future__ import annotations

from . import firered as fr, species_names, text
from .rom import Rom, RomError

ABILITY_NAME_LEN = 13
NUM_SPECIES = 412
NUM_MOVES = 355
NUM_ABILITIES = 78
NUM_ITEMS = {"BPEE": 377, "AXVE": 349, "AXPE": 349}
NUM_TRAINERS = {"BPEE": 855, "AXVE": 694, "AXPE": 694}
NUM_MAPS = {"BPEE": 518, "AXVE": 394, "AXPE": 394}
NUM_MAP_GROUPS = 34


def _fits(rom: Rom, o: int, size: int, what: str) -> int:
    if o + size > rom.size:
        raise RomError(f"{what}: the table runs past the end of the ROM")
    return o


def _check_data(rom: Rom, o: int, stride: int, first: list[bytes], what: str) -> int:
    """The data anchors accept a single matching entry, which in a rebuilt hack can be chance. Two of the first three
    entries must sit at the retail stride."""
    if sum(rom.raw(o + (k + 1) * stride, len(s)) == s for k, s in enumerate(first)) < 2:
        raise RomError(f"{what}: only a chance match, the first entries are not at the retail spacing (changed layout?)")
    return o


def _names(rom: Rom, o: int, size: int, retail: int, what: str) -> dict:
    """A names table; `entries` runs past the retail count when a title case hack made it longer."""
    _fits(rom, o, retail * size, what)
    names = species_names._read_names(rom, o, size, retail - 12, retail)
    return {"offset": o, "entries": max(retail, max(names, default=0) + 1), "retail": retail,
            "sample": [text.decode(rom.raw(o + k * size, size)) for k in (1, 2, 3)]}


def species_name_table(rom: Rom) -> dict:
    return _names(rom, fr.anchor_species_names(rom), fr.SPECIES_NAME_LEN, NUM_SPECIES, "species names")


def move_name_table(rom: Rom) -> dict:
    return _names(rom, fr.anchor_move_names(rom), fr.MOVE_NAME_LEN, NUM_MOVES, "move names")


def ability_name_table(rom: Rom) -> dict:
    o = fr.anchor_names(rom, ["stench", "drizzle", "speed boost"], ABILITY_NAME_LEN, "ability names")
    return _names(rom, o, ABILITY_NAME_LEN, NUM_ABILITIES, "ability names")


def base_stats_table(rom: Rom) -> dict:
    o = _check_data(rom, fr.anchor_base_stats(rom), fr.BASESTATS_STRUCT,
                    [bytes([45, 49, 49, 45, 65, 65, 12, 3]), bytes([60, 62, 63, 60, 80, 80, 12, 3]),
                     bytes([80, 82, 83, 80, 100, 100, 12, 3])], "base stats")
    _fits(rom, o, NUM_SPECIES * fr.BASESTATS_STRUCT, "base stats")
    return {"offset": o, "entries": NUM_SPECIES, "retail": NUM_SPECIES}


def move_data_table(rom: Rom) -> dict:
    o = _check_data(rom, fr.anchor_moves(rom), fr.MOVE_STRUCT,
                    [bytes([0, 40, 0, 100, 35]), bytes([43, 50, 1, 100, 25]), bytes([0, 15, 0, 85, 10])], "move data")
    _fits(rom, o, NUM_MOVES * fr.MOVE_STRUCT, "move data")
    return {"offset": o, "entries": NUM_MOVES, "retail": NUM_MOVES}


def item_table(rom: Rom) -> dict:
    o, retail = fr.anchor_items(rom), NUM_ITEMS[rom.game_code]
    _fits(rom, o, retail * fr.ITEM_STRUCT, "items")
    n = retail
    while o + (n + 1) * fr.ITEM_STRUCT <= rom.size and rom.u16(o + n * fr.ITEM_STRUCT + 14) == n:
        n += 1
    return {"offset": o, "entries": n, "retail": retail,
            "sample": [text.decode(rom.raw(o + k * fr.ITEM_STRUCT, 14)) for k in (1, 2, 3)]}


def trainer_table(rom: Rom) -> dict:
    o = fr.anchor_trainers(rom)
    n = 1
    while o + (n + 1) * fr.TRAINER_STRUCT <= rom.size:
        e = o + n * fr.TRAINER_STRUCT
        if not (rom.u8(e) < 4 and 0 < rom.u32(e + 32) <= 6 and rom.u32(e + 24) <= 1 and rom.ptr_at(e + 36) is not None):
            break
        n += 1
    return {"offset": o, "entries": n, "retail": NUM_TRAINERS[rom.game_code],
            "sample": [text.decode(rom.raw(o + k * fr.TRAINER_STRUCT + 4, 12)) for k in (1, 2, 3)]}


def map_table(rom: Rom) -> dict:
    m = fr.read_maps(rom)
    return {"offset": m["group_table_offset"], "entries": len(m["maps"]), "retail": NUM_MAPS[rom.game_code],
            "groups": m["groups"]}


TABLES = {
    "species_names": species_name_table,
    "base_stats": base_stats_table,
    "move_names": move_name_table,
    "move_data": move_data_table,
    "ability_names": ability_name_table,
    "items": item_table,
    "trainers": trainer_table,
    "maps": map_table,
}


def report(rom: Rom, rep: dict) -> dict:
    """Fill a doctor report for a Ruby, Sapphire or Emerald ROM."""
    rep["info"] = ["Ruby/Sapphire/Emerald support is a reader only: nothing is exported from this game yet, "
                   "and scripts, learnsets, evolutions, graphics and encounters are not checked"]
    if rom.size > 0x1000000:
        rep["hack_signs"].append(f"ROM is {rom.size // 1024 // 1024} MB, the original is 16 MB (expanded ROM)")
    if not rom.known_name:
        rep["info"].append("hash is not a known clean retail dump (a hack, a decomp build or an unlisted dump)")
    for name, fn in TABLES.items():
        try:
            t = fn(rom)
        except Exception as e:  # one damaged table must not stop the rest of the report
            msg = str(e) if isinstance(e, RomError) else f"{type(e).__name__}: {e}"
            rep["tables"][name] = {"found": False, "error": msg}
            rep["problems"].append(f"{name}: {msg}")
            continue
        rep["tables"][name] = {"found": True, **t}
        if t["entries"] > t["retail"]:
            rep["hack_signs"].append(f"{name}: {t['entries']} entries, retail has {t['retail']}")
        elif t["entries"] < t["retail"]:
            rep["hack_signs"].append(f"{name}: only {t['entries']} entries read, retail has {t['retail']}")
    maps = rep["tables"]["maps"]
    if maps["found"] and maps["groups"] != NUM_MAP_GROUPS:
        rep["hack_signs"].append(f"{maps['groups']} map groups, retail has {NUM_MAP_GROUPS}")
    rep["not_exported"] = []
    found = sum(t["found"] for t in rep["tables"].values())
    if found < len(TABLES):
        rep["verdict"] = f"partly readable: {found} of {len(TABLES)} tables found; nothing can be exported yet"
    elif rep["hack_signs"]:
        rep["verdict"] = "all tables found, with signs of changes; nothing can be exported yet"
    elif rom.known_name:
        rep["verdict"] = "clean retail ROM, all tables found; nothing can be exported yet"
    else:
        rep["verdict"] = "all tables found; nothing can be exported yet"
    return rep


# ---- export (Emerald mode of the expansion) ----------------------------------------------------------------------------

def write_save_converter(rom: Rom, tree, decomp: str | None = None) -> bool:
    """<tree>/save-converter: moves a save of the Emerald hack into the expansion. Reads Emerald's save structs from the vanilla
    pokeemerald source (`decomp`, or a cached clone) and the expansion's from `tree`."""
    import json
    import shutil
    from pathlib import Path
    from . import envsetup, savecv, savemap
    try:
        tree = Path(tree)
        base = Path(decomp) if decomp else envsetup.ensure_pokeemerald(lambda m: print(m))
        envsetup.ensure_generated(tree, lambda m: print(m))
        sc = tree / "save-converter"
        sc.mkdir(exist_ok=True)
        (sc / "map.json").write_text(json.dumps(savemap.build(rom, tree, base, "EMERALD")))
        shutil.copy(savecv.__file__, sc / "convert_save.py")
        (sc / "README.txt").write_text(savemap.README)
        print(f"save converter: {sc} (python3 convert_save.py OLD.sav NEW.sav)")
        return True
    except Exception as e:  # noqa: BLE001 - never stops an export
        print(f"save converter skipped: {e}")
        return False


def cmd_export(a, rom: Rom) -> int:
    """Export an Emerald hack into a plain pokeemerald-expansion tree (no FRLG packs; see tools/harness/mk_tree.sh --emerald).

    Delta mode: the expansion already is an Emerald engine, so only what the hack changed against a vanilla Emerald ROM
    (`--base`) is written, and the vanilla ROM itself writes nothing. Without `--base` every value is written, as for
    FireRed. Species, moves, items and abilities are matched by name first, the way the FireRed path does it.
    """
    import json
    import os
    import sys
    from pathlib import Path
    from . import export_new, export_species
    tree = Path(a.tree)
    if rom.game_code != "BPEE":
        print(f"error: only Emerald (BPEE) is exported so far; {rom.game_code} is read by the doctor only", file=sys.stderr)
        return 2
    if not (tree / "include/constants/species.h").exists():
        print(f"error: {tree} does not look like a pokeemerald-expansion checkout", file=sys.stderr)
        return 2
    base = Rom.load(a.base) if a.base else None
    if base is not None and base.game_code != "BPEE":
        print("error: --base must be a vanilla Emerald ROM", file=sys.stderr)
        return 2
    if a.all or a.data:
        for k in ("species", "moves", "items"):
            setattr(a, k, True)
    report: dict = {}

    def step(name, fn):
        try:
            report[name] = fn()
        except Exception as e:  # noqa: BLE001 - reported, and the exit status says so
            report[name] = {"failed": f"{type(e).__name__}: {e}", "difference_counts": {}}
            print(f"error: {name}: {type(e).__name__}: {e}", file=sys.stderr)
            if os.environ.get("UPC_TRACE"):
                import traceback
                traceback.print_exc()

    dry = a.data_dry_run
    from .export import TABLES
    TABLES["items"] = {}  # the FireRed item numbering is not Emerald's: items are numbered by name only
    from . import unroll
    step("species_written_out", lambda: unroll.apply(tree, dry))
    step("species_names", lambda: species_names.apply(rom, tree))
    step("move_ability_names", lambda: species_names.apply_moves(rom, tree))
    step("new_entries", lambda: export_new.add(rom, tree, dry))
    for k in ("species", "moves", "items"):
        if getattr(a, k):
            step(k, lambda k=k: getattr(export_species, "export_" + k)(rom, tree, dry_run=dry, base=base))
    if True:  # like FireRed, trainers are always exported
        step("trainers", lambda: export_trainers(rom, tree, dry_run=dry, base=base))
    if getattr(a, "save_converter", False) or getattr(a, "decomp", None):
        write_save_converter(rom, tree, getattr(a, "decomp", None))
    text_ = json.dumps(report, indent=1, default=lambda o: sorted(o, key=str) if isinstance(o, (set, frozenset)) else str(o))
    if a.report:
        Path(a.report).write_text(text_)
    print(text_)
    failed = sorted(k for k, v in report.items() if isinstance(v, dict) and "failed" in v)
    return 1 if failed else 0


def export_trainers(rom: Rom, tree, dry_run: bool = False, base: Rom | None = None) -> dict:
    """Trainer names, items, double battle flag, AI flags and parties into src/data/trainers.party. Delta mode as for species:
    a trainer that equals the vanilla ROM's is not touched. Class, picture and music are kept from the tree (not carried yet)."""
    import re
    from pathlib import Path
    from . import export
    tree = Path(tree)
    n = trainer_table(rom)["entries"]
    hack = fr.read_trainers(rom, n)
    ref = {t["id"]: t for t in fr.read_trainers(base, n)} if base else {}
    skip = ("offset", "party_offset")
    order = {int(m[2]): m[1] for m in re.finditer(r"#define (TRAINER_\w+)\s+(\d+)\s*$",
                                                   (tree / "include/constants/opponents.h").read_text(), re.M)}
    path = tree / "src/data/trainers.party"
    text_ = path.read_text()
    valid = {"species": export.expansion_constants(tree, "species.h", "SPECIES_"),
             "moves": export.expansion_constants(tree, "moves.h", "MOVE_"),
             "items": export.expansion_constants(tree, "items.h", "ITEM_")}
    rep: dict = {}
    changed, absent = [], []
    for t in hack:
        b = ref.get(t["id"])
        const = order.get(t["id"])
        if not const or t["id"] == 0 or (b and all(b[k] == t[k] for k in t if k not in skip)):
            continue
        m = re.search(r"^=== " + const + r" ===\n.*?(?=^=== |\Z)", text_, re.M | re.S)
        if not m:
            absent.append(const)
            continue
        new = export.trainer_block(t, const, valid, rep).split("\n\n", 1)
        head_new = {l.split(":")[0]: l for l in new[0].split("\n")[1:] if ":" in l}
        old = m[0].split("\n\n", 1)
        diff = lambda *ks: not b or any(b[k] != t[k] for k in ks)  # noqa: E731 - a field the hack changed
        fields = {"Name": diff("name"), "Items": diff("items"), "Double Battle": diff("double_battle"), "AI": diff("ai_flags")}
        keep = [l for l in old[0].split("\n")[1:] if not (l.split(":")[0] in fields and fields[l.split(":")[0]])]
        head = ([head_new["Name"]] if fields["Name"] else []) + keep
        head += [head_new[k] for k in ("Items", "Double Battle", "AI") if fields[k] and k in head_new]
        party = new[1].rstrip("\n") if len(new) > 1 else ""
        if b and b["party"] == t["party"]:
            party = old[1].rstrip("\n") if len(old) > 1 else ""
        block = f"=== {const} ===\n" + "\n".join(head) + "\n\n" + party + "\n"
        if block.rstrip("\n") != m[0].rstrip("\n"):
            changed.append(const)
            if not dry_run:
                text_ = text_.replace(m[0], block + ("\n" if m[0].endswith("\n\n") else ""), 1)
    if not dry_run and changed:
        path.write_text(text_)
    return {"changed": changed[:200], "changed_count": len(changed), "not_in_tree": absent[:50],
            "difference_counts": {"trainers": len(changed)}, **{k: sorted(map(str, v)) for k, v in rep.items()}}
