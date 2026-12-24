"""Known bad edits in community-fixed hack ROMs, undone in the exported tree.

A fix is found by what the layout holds (a hash of map.bin with the cell blanked), not by its name, since layout names
change between exports. Add an entry here when a playtest finds a change that is not in the game's own base version."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path

FIXES = [
    {"hack": "Ash Gray", "why": "bug-fixed ROM puts a bush on the sand beside the house door in Pallet Town (base game: sand)",
     "width": 40, "height": 40, "x": 25, "y": 16, "was": 0x0405, "now": 0x30DD,
     "sha1_without_cell": "c63e45383447cb54682c140589a5771f0e17a9e4"},
]


def apply_layout_fixes(tree: Path, dry_run: bool = False) -> list[str]:
    done = []
    for d in sorted((Path(tree) / "data/layouts").glob("*")):
        f = d / "map.bin"
        if not f.exists():
            continue
        data = bytearray(f.read_bytes())
        for fx in FIXES:
            if len(data) != fx["width"] * fx["height"] * 2:
                continue
            o = (fx["y"] * fx["width"] + fx["x"]) * 2
            if struct.unpack_from("<H", data, o)[0] != fx["was"]:
                continue
            probe = bytearray(data)
            probe[o:o + 2] = b"\0\0"
            if hashlib.sha1(probe).hexdigest() != fx["sha1_without_cell"]:
                continue
            struct.pack_into("<H", data, o, fx["now"])
            if not dry_run:
                f.write_bytes(bytes(data))
            done.append(f"{fx['hack']}: {d.name} ({fx['x']},{fx['y']}): {fx['why']}")
    return done


# Faults of the expansion itself, in FireRed mode, that every port would carry
ENGINE = [
    # FireRed's nurse asks for the name of a Union Room visitor. Before anyone has been in the Union Room the buffer is all zeros and has
    # no end, so the copy runs on through memory until it meets an FF byte: healing at a Pokemon Center wiped the heap and crashed
    # (found in Ghost Grey's Six Island). A name never starts with a space, so a zero there is an empty buffer.
    ("src/union_room.c", "    if (sUnionRoomPlayerName[0] != EOS)\n    {\n        StringCopy(gStringVar1, sUnionRoomPlayerName);",
     "    if (sUnionRoomPlayerName[0] != EOS && sUnionRoomPlayerName[0] != 0) // UPC: nobody yet\n    {\n        StringCopy(gStringVar1, sUnionRoomPlayerName);",
     "healing before anyone has used the Union Room no longer writes over memory"),
]


def apply_engine_fixes(tree: Path, dry_run: bool = False) -> list[str]:
    done = []
    for name, old, new, why in ENGINE:
        f = Path(tree) / name
        t = f.read_text() if f.exists() else ""
        if old in t:
            if not dry_run:
                f.write_text(t.replace(old, new, 1))
            done.append(why)
    return done
