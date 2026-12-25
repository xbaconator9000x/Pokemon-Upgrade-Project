"""How big the built ROM will be, estimated from the tree before it is built.

The pinned expansion with both packs links to a known size. What an export adds is estimated from the files it grows:
block data and other binaries byte for byte, generated music and cries exactly, and scripts, text, map events and tile
pictures roughly. The margin below the 32 MB limit covers the rough part."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from . import tree_sound

LIMIT = 32 * 1024 * 1024
BUDGET = LIMIT - 64 * 1024
PRISTINE_ROM = 27_018_896   # `make firered` at packs/*/expansion/BASE_COMMIT with both packs applied
PRISTINE_CONTENT = 12_574_914     # content_bytes() of that tree


def _asm_bytes(text: str) -> int:
    n = 0
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("@") or s.endswith(":"):
            continue
        if s.startswith(".byte"):
            n += s.count(",") + 1
        elif s.startswith(".4byte"):
            n += 4 * (s.count(",") + 1)
        elif s.startswith(".2byte"):
            n += 2 * (s.count(",") + 1)
        elif s.startswith(".string"):
            n += max(0, len(s) - 10)
        elif not s.startswith("."):
            n += 5   # a script or movement command
    return n


def _png_bytes(p: Path) -> int:
    with p.open("rb") as f:
        head = f.read(24)
    if len(head) < 24 or head[:4] != b"\x89PNG":
        return 0
    w, h = struct.unpack(">II", head[16:24])
    return w * h // 4   # 4 bits a pixel, about halved by compression


def content_bytes(tree: Path) -> int:
    """Estimated linked size of the parts of a tree that an export grows."""
    tree = Path(tree)
    n = 0
    for sub in ("data/layouts", "data/tilesets"):
        for p in (tree / sub).rglob("*"):
            if p.suffix == ".bin":
                n += p.stat().st_size
            elif p.suffix == ".png":
                n += _png_bytes(p)
    for pattern in ("data/maps/*/scripts.inc", "data/maps/*/text.inc", "data/scripts/*.inc", "data/upc_*.s", "asm/upc_relinked.s"):
        for p in tree.glob(pattern):
            n += _asm_bytes(p.read_text(errors="ignore"))
    for p in tree.glob("data/maps/*/map.json"):
        m = json.loads(p.read_text())
        n += 48 + sum(size * len(m.get(k) or []) for k, size in
                      (("object_events", 24), ("warp_events", 8), ("coord_events", 16), ("bg_events", 12), ("connections", 12)))
    n += sum(tree_sound.compressed_cry_size(f) for f in tree_sound.labelled_files(tree).values() if "cries" in f.parts)
    return n


SPECIES_BYTES = 8000   # a switched off species gives back 9 to 10 KB measured on Ash Gray and Unbound; this undershoots


def switched_off_species(tree: Path) -> int:
    """Species in families that include/config/species_enabled.h turns off outright (`P_FAMILY_X FALSE`)."""
    from . import prune_species
    cfg = Path(tree) / prune_species.CONFIG
    if not cfg.exists():
        return 0
    off = set(re.findall(r"^#define\s+(P_FAMILY_\w+)\s+FALSE\b", cfg.read_text(), re.M))
    fam = prune_species.families(Path(tree))
    gone = {x for f, m in fam.items() if f in off for x in m}
    # kinds of form switched off inside families that stay: mostly new Mega Evolutions, whose cries are long (about 20 KB each)
    text = cfg.read_text()
    no = {k for k in prune_species.KINDS if re.search(rf"^#define\s+{k}\s+FALSE\b", text, re.M)}
    kinds = {x for k, m in prune_species.kinds(Path(tree)).items() if k in no for x in m} - gone
    return len(gone) + 2 * len(kinds)


def estimate(tree: Path) -> int:
    return PRISTINE_ROM + content_bytes(tree) - PRISTINE_CONTENT - SPECIES_BYTES * switched_off_species(tree)


def overflow_warning(total: int) -> str:
    return (f"the built ROM is estimated at {total / 1048576:.1f} MB and the GBA limit is 32 MB, so the link may fail. "
            "Export fewer maps, or leave out --music (use the single flags in place of --all).")
