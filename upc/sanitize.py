"""A last pass over the exported scripts and map data: a name the tree does not define is replaced by a neutral value.

A hack can use ids FireRed does not have (items in unused slots, trainers past the vanilla table, a new movement type). The
exporter writes names for the ids it knows; a name the expansion has no constant for would stop the build at the link step.
Each such name is replaced by a value that builds (and listed in the report, so nothing is silently dropped):

    TRAINER_*  -> TRAINER_NONE        ITEM_* -> ITEM_NONE            LOCALID_* -> 0
    MOVEMENT_TYPE_WALK_IN_PLACE_FAST_<dir> -> MOVEMENT_TYPE_FACE_<dir>
    OBJ_EVENT_GFX_*  -> OBJ_EVENT_GFX_BOY (any person graphic)
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path

PREFIXES = r"(?:TRAINER|ITEM|MOVEMENT_TYPE|LOCALID|OBJ_EVENT_GFX)_[A-Z0-9_]+"
TOKEN = re.compile(r"\b" + PREFIXES + r"\b")
WORD = re.compile(r"\b[A-Z][A-Z0-9_]{3,}\b")
PARTY_HEADER = re.compile(r"^=== (\w+) ===", re.M)


# An event of a person, sign or trigger that opens with a message box and never gave it a text. Printing whatever is left in the script's
# memory crashed the port (a sign out of reach in Unbound).
NO_TEXT = re.compile(r"^(\w+_EventScript_(?:Obj|Sign|Coord)[\d_]+::?\n(?:\t@.*\n)*)\tgotostd MSGBOX_\w+\n", re.M)


def defined_names(tree: Path) -> set[str]:
    """Every name that appears in a constants header, an assembler `.set`, a `#define`, or as a trainer in a party file."""
    tree = Path(tree)
    d: set[str] = set()
    for f in (tree / "include").rglob("*.h"):
        d.update(WORD.findall(f.read_text(errors="ignore")))
    for f in list((tree / "data").rglob("*.inc")) + list((tree / "data").glob("*.s")):
        d.update(re.findall(r"^\s*(?:\.set\s+)?(" + PREFIXES + r")\s*(?:,|=)", f.read_text(errors="ignore"), re.M))
    for f in (tree / "data/maps").rglob("map.json"):  # mapjson turns every object's local_id into a LOCALID constant at build time
        d.update(re.findall(r'"local_id"\s*:\s*"(' + PREFIXES + ')"', f.read_text(errors="ignore")))
    for f in (tree / "src/data").glob("trainers*.party"):
        d.update(PARTY_HEADER.findall(f.read_text(errors="ignore")))
    return d


def _fallback(name: str) -> str:
    if name.startswith("TRAINER_"):
        return "TRAINER_NONE"
    if name.startswith("ITEM_"):
        return "ITEM_NONE"
    if name.startswith("LOCALID_"):
        return "0"
    if name.startswith("MOVEMENT_TYPE_WALK_IN_PLACE_FAST_"):
        return "MOVEMENT_TYPE_FACE_" + name.rsplit("_", 1)[1]
    if name.startswith("OBJ_EVENT_GFX_"):
        return "OBJ_EVENT_GFX_BOY"
    return name


def sanitize(tree: Path, dry_run: bool = False, only: set[str] | None = None) -> dict:
    """`only`: names of the exported map directories (None = every FRLG map directory in the tree)."""
    tree = Path(tree)
    if not dry_run:
        from .export_newobjects import define_varied
        define_varied(tree)          # looks the maps already name; the code behind them comes with the new sprites
    defined = defined_names(tree)
    # the exported maps and generated files, and (local ids only) the stock script files, which can name a local id the exported
    # map of a hack no longer has
    exported = [f for f in list((tree / "data").rglob("*.inc")) + list((tree / "data/maps").rglob("map.json"))
                if (f.name.startswith("upc_") or (f.parent.name.endswith("_Frlg") and (only is None or f.parent.name in only)))]
    stock = [f for f in (tree / "data/scripts").glob("*.inc") if f not in exported]
    files = exported + stock
    replaced: dict[str, dict] = defaultdict(lambda: {"count": 0, "files": set()})
    for f in files:
        text = f.read_bytes().decode("utf-8", "surrogateescape")  # byte for byte: only the replaced names change

        only_local_ids = f in stock

        def sub(m: re.Match) -> str:
            n = m[0]
            if n in defined or (only_local_ids and not n.startswith("LOCALID_")):
                return n
            r = replaced[n]
            r["count"] += 1
            r["files"].add(f.parent.name)
            return _fallback(n)

        new = TOKEN.sub(sub, text)
        if not only_local_ids:
            new = NO_TEXT.sub(r"\1\tend @ UPC: a message box without a text: the event leads to data, not to a script\n", new)
        if new != text and not dry_run:
            f.write_bytes(new.encode("utf-8", "surrogateescape"))
    out = {n: {"replaced_by": _fallback(n), "count": v["count"], "in": sorted(v["files"])[:5]} for n, v in sorted(replaced.items())}
    return {"names_replaced": len(out), "details": out}
