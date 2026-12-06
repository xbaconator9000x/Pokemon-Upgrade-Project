"""Switch off the expansion's species the hack does not have.

The expansion links every Pokemon of nine generations: sprites, icons, palettes, cries, data. A FireRed or LeafGreen hack
has far fewer, and the rest are about 10 MB of the 32 MB (the first three generations alone leave 16 MB free). The expansion
can disable a family at build time (P_FAMILY_* in include/config/species_enabled.h), so this turns off every family none of
whose members the hack has, found by the names in the hack's species table."""
from __future__ import annotations

import re
from pathlib import Path

from . import species_names
from .rom import Rom

CONFIG = "include/config/species_enabled.h"


def families(tree: Path) -> dict[str, set[str]]:
    """P_FAMILY_ flag -> the SPECIES_ constants its block declares."""
    out: dict[str, set[str]] = {}
    d = Path(tree) / "src/data/pokemon/species_info"
    for f in sorted(d.glob("gen_*_families.h")) if d.exists() else []:
        t = f.read_text(errors="ignore")
        for m in re.finditer(r"^#if (P_FAMILY_\w+)\s*$(.*?)^#endif\b", t, re.M | re.S):
            out.setdefault(m[1], set()).update(re.findall(r"^    \[(SPECIES_\w+)\]\s*=", m[2], re.M))
    return out


def in_use(rom: Rom, tree: Path) -> set[str]:
    by_name = species_names.tree_species(Path(tree))
    return {by_name[species_names.norm(n)] for n in species_names.hack_names(rom).values() if species_names.norm(n) in by_name}


def apply(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    fam, used = families(tree), in_use(rom, tree)
    cfg = tree / CONFIG
    text = cfg.read_text() if cfg.exists() else ""
    off = sorted(f for f, members in fam.items() if members and not members & used
                 and re.search(rf"^#define\s+{f}\s", text, re.M))
    rep = {"families": len(fam), "kept": len(fam) - len(off), "disabled": len(off),
           "species_disabled": sum(len(fam[f]) for f in off)}
    if not used or len(used) < 50:   # names that would not read as a species table: touch nothing
        return {**rep, "disabled": 0, "species_disabled": 0, "skipped": "the hack's species names did not read"}
    if dry_run:
        return rep
    for f in off:
        text = re.sub(rf"^(#define\s+{f}\s+)\S+", r"\1FALSE", text, flags=re.M)
    cfg.write_text(text)
    return rep
