"""Switch off the expansion's species the hack does not have.

The expansion links every Pokemon of nine generations: sprites, icons, palettes, cries, data. A FireRed or LeafGreen hack
has far fewer, and the rest are about 10 MB of the 32 MB (the first three generations alone leave 16 MB free). The expansion
can disable a family at build time (P_FAMILY_* in include/config/species_enabled.h), so this turns off every family none of
whose members the hack has, found by the names in the hack's species table."""
from __future__ import annotations

import re
from pathlib import Path

from . import species_names
from .export_species import TABLES
from .rom import Rom

CONFIG = "include/config/species_enabled.h"


def _family_blocks(text: str):
    """(flag, what stands between its #if and the #endif that closes it)"""
    for m in re.finditer(r"^#if (P_FAMILY_\w+)\s*$", text, re.M):
        depth, end = 1, len(text)
        for d in re.finditer(r"^\s*#\s*(if|endif)", text[m.end():], re.M):
            depth += 1 if d[1] == "if" else -1
            if not depth:
                end = m.end() + d.start()
                break
        yield m[1], text[m.end():end]


def families(tree: Path) -> dict[str, set[str]]:
    """P_FAMILY_ flag -> the SPECIES_ constants its block declares."""
    out: dict[str, set[str]] = {}
    d = Path(tree) / "src/data/pokemon/species_info"
    for f in sorted(d.glob("gen_*_families.h")) if d.exists() else []:
        for flag, body in _family_blocks(f.read_text(errors="ignore")):
            out.setdefault(flag, set()).update(re.findall(r"^    \[(SPECIES_\w+)\]\s*=", body, re.M))
    return out


KINDS = {  # flag for a kind of form -> the option that keeps it
    "P_GEN_9_MEGA_EVOLUTIONS": "mega", "P_MEGA_EVOLUTIONS": "mega", "P_PRIMAL_REVERSIONS": "mega", "P_ULTRA_BURST_FORMS": "mega", "P_GIGANTAMAX_FORMS": "gmax",
    "P_TERA_FORMS": "tera", "P_ALOLAN_FORMS": "regional", "P_GALARIAN_FORMS": "regional", "P_HISUIAN_FORMS": "regional", "P_PALDEAN_FORMS": "regional",
    "P_COSPLAY_PIKACHU_FORMS": "", "P_CAP_PIKACHU_FORMS": ""}


def kinds(tree: Path) -> dict[str, set[str]]:
    """Flag for a kind of form -> the species its blocks declare, inside families that are on or off."""
    out: dict[str, set[str]] = {}
    d = Path(tree) / "src/data/pokemon/species_info"
    for f in sorted(d.glob("gen_*_families.h")) if d.exists() else []:
        text = f.read_text(errors="ignore")
        for m in re.finditer(r"^#if (P_\w+)\s*$", text, re.M):
            if m[1] not in KINDS:
                continue
            depth, end = 1, len(text)
            for e in re.finditer(r"^\s*#\s*(if|endif)", text[m.end():], re.M):
                depth += 1 if e[1] == "if" else -1
                if not depth:
                    end = m.end() + e.start()
                    break
            out.setdefault(m[1], set()).update(re.findall(r"^    \[(SPECIES_\w+)\]\s*=", text[m.end():end], re.M))
    return out


def in_use(rom: Rom, tree: Path) -> set[str]:
    """The constants of the hack's species, by name and by what the exporter made of each id. SPECIES_PUMPKABOO is another
    name of SPECIES_PUMPKABOO_AVERAGE, which is the one the family's block has."""
    from .export_species import aliases
    by_name = species_names.tree_species(Path(tree))
    names = species_names.hack_names(rom)
    out = {by_name[species_names.norm(n)] for n in names.values() if species_names.norm(n) in by_name}
    out |= {c for i in names if (c := TABLES["species"].get(str(i)))}
    try:
        al = aliases(Path(tree), "species.h", "SPECIES_")
    except OSError:
        al = {}
    return out | {al[c] for c in out if c in al}


FORMS = {  # option -> species-name pattern of that kind of form (they sit inside their base species' family block)
    "regional": r"_(ALOLAN|GALARIAN|HISUIAN|PALDEAN)(_|$)",
    "mega": r"_MEGA(_|$)",
    "gmax": r"_GMAX$",
    "tera": r"_TERAPAGOS|_TERASTAL",
}


def family_gens(tree: Path) -> dict[str, int]:
    """P_FAMILY_ flag -> the generation file (gen_N_families.h) its block sits in."""
    out: dict[str, int] = {}
    d = Path(tree) / "src/data/pokemon/species_info"
    for f in sorted(d.glob("gen_*_families.h")) if d.exists() else []:
        n = int(re.search(r"gen_(\d+)_", f.name)[1])
        for m in re.finditer(r"^#if (P_FAMILY_\w+)\s*$", f.read_text(errors="ignore"), re.M):
            out.setdefault(m[1], n)
    return out


def parse_gens(text: str) -> set[int]:
    """'4,5' or '4-6' or 'all' -> {4, 5} ..."""
    out: set[int] = set()
    for part in (text or "").replace(" ", "").split(","):
        if part.lower() == "all":
            out |= set(range(1, 10))
        elif "-" in part:
            a, b = part.split("-", 1)
            out |= set(range(int(a), int(b) + 1))
        elif part:
            out.add(int(part))
    return out


def apply(rom: Rom, tree: Path, dry_run: bool = False, include_gens=(), include_forms=(), include_species=()) -> dict:
    """Switch off families the hack has no member of, except those the user asked to keep:
    include_gens: generations to keep whole; include_forms: kinds of form in FORMS (keeps every family that has one);
    include_species: species names (any spelling) whose family is kept."""
    tree = Path(tree)
    fam, used = families(tree), in_use(rom, tree)
    gens, fgen = set(include_gens), family_gens(tree)
    by_name = species_names.tree_species(tree)
    want = {by_name[species_names.norm(n)] for n in include_species if species_names.norm(n) in by_name}
    unknown = sorted(n for n in include_species if species_names.norm(n) not in by_name)
    pats = [re.compile(FORMS[k]) for k in include_forms if k in FORMS]
    cfg = tree / CONFIG
    text = cfg.read_text() if cfg.exists() else ""

    def keep(f: str, members: set[str]) -> bool:
        return bool(members & used or members & want or fgen.get(f) in gens or any(p.search(m) for p in pats for m in members))

    off = sorted(f for f, members in fam.items() if members and not keep(f, members)
                 and re.search(rf"^#define\s+{f}\s", text, re.M))
    rep = {"families": len(fam), "kept": len(fam) - len(off), "disabled": len(off),
           "species_disabled": sum(len(fam[f]) for f in off)}
    if unknown:
        rep["unknown_species"] = unknown
    if not used or len(used) < 50:   # names that would not read as a species table: touch nothing
        return {**rep, "disabled": 0, "species_disabled": 0, "skipped": "the hack's species names did not read"}
    if dry_run:
        return rep
    for f in off:
        text = re.sub(rf"^(#define\s+{f}\s+)\S+", r"\1FALSE", text, flags=re.M)
    # the same for kinds of form (the newest Mega Evolutions alone are 3 MB of cries and pictures)
    unused = sorted(k for k, members in kinds(tree).items() if members and not members & (used | want) and KINDS[k] not in set(include_forms) and not gens)
    for k in unused:
        text = re.sub(rf"^(#define\s+{k}\s+)\S+", r"\1FALSE", text, flags=re.M)
    rep["kinds_disabled"] = unused
    cfg.write_text(text)
    return rep
