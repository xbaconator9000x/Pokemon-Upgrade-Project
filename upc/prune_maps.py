"""Shrink the maps of the game the converted hack is not.

The expansion links the Hoenn game next to Kanto. A FireRed or LeafGreen hack never enters it, but its maps, layouts and
scripts still take several megabytes of the 32 MB. Each Hoenn map is kept as a stub, so every MAP_ constant and group slot
stays valid for code that names it: a one block layout, no events or connections, an empty map script. A Hoenn map stays
whole when something outside the Hoenn maps names one of its script labels, and so does anything that map names in turn.

Hoenn maps are the ones the FRLG pack did not rename with the _Frlg suffix; the hack's own maps live in their own group."""
from __future__ import annotations

import json
import re
from pathlib import Path

STUB_LAYOUT = "LAYOUT_UNUSED_CONTEST_ROOM1"   # 1 x 1 block, in the pristine expansion
KEEP_KEYS = ("id", "name", "layout", "music", "region", "region_map_section", "requires_flash", "weather", "map_type",
             "allow_cycling", "allow_escaping", "allow_running", "show_map_name", "battle_scene", "floor_number")
HACK_GROUP = "gMapGroup_UpcHack_Frlg"
_TOK = re.compile(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)+")
_INCL = re.compile(r'^[ \t]*\.(?:include|incbin)[ \t]+"[^"\n]*"[^\n]*$', re.M)   # a path names a folder, not a label
_LABEL = re.compile(r"^(\w+)::?", re.M)
_SRC = (".c", ".h", ".s", ".inc", ".json", ".pory", ".txt")


def hoenn_maps(tree: Path) -> list[str]:
    g = json.loads((tree / "data/maps/map_groups.json").read_text())
    return [m for k in g.get("group_order", []) if not k.startswith(HACK_GROUP.removesuffix("_Frlg")) for m in g.get(k, [])
            if not m.endswith("_Frlg") and (tree / "data/maps" / m / "map.json").exists()]


def _text(p: Path) -> str:
    """A file's text with the parts that name no label left out: include paths and comments."""
    t = _INCL.sub("", p.read_text(errors="ignore"))
    if p.suffix in (".c", ".h"):
        t = re.sub(r"//[^\n]*|/\*.*?\*/", "", t, flags=re.S)
    elif p.suffix in (".s", ".inc"):
        t = re.sub(r"@[^\n]*", "", t)
    return t


def _prefixes(text: str, full: set[str] | None = None) -> set[str]:
    out: set[str] = set()
    for tok in _TOK.findall(text):
        if full is not None:
            full.add(tok)
        parts = tok.split("_")
        for i in range(1, len(parts)):
            out.add("_".join(parts[:i]))
    return out


def pinned(tree: Path, hoenn: list[str]) -> tuple[set[str], set[str]]:
    """(Hoenn maps that stay whole, every name used outside them): a map stays when something outside the stubbed maps names one
    of its script labels or a local id its objects define."""
    hs = set(hoenn)
    outside: set[str] = set()
    full: set[str] = set()
    for sub in ("src", "include", "data", "asm", "test"):
        base = tree / sub
        if not base.is_dir():
            continue
        for p in base.rglob("*"):
            if not p.is_file() or p.suffix not in _SRC:
                continue
            if sub == "data" and p.parts[len(tree.parts):][:2] == ("data", "maps"):
                m = p.parts[len(tree.parts) + 2] if len(p.parts) > len(tree.parts) + 2 else ""
                if m in hs or p.name in ("map_groups.json", "events.inc", "header.inc", "connections.inc") or p.name == "events.inc":
                    continue
            if p.name in ("map_groups.h", "layouts.h") or p.parts[len(tree.parts):][:2] == ("data", "layouts"):
                continue
            outside |= _prefixes(_text(p), full)
    labels = {m: set(_LABEL.findall(_text(tree / "data/maps" / m / "scripts.inc"))) for m in hoenn
              if (tree / "data/maps" / m / "scripts.inc").exists()}
    keep = {m for m, ls in labels.items() if ls & full}
    for m in hoenn:   # code that names a LOCALID_ constant the map's own objects define needs that map's events
        if m not in keep:
            j = json.loads((tree / "data/maps" / m / "map.json").read_text())
            if any(o.get("local_id") in full for o in (j.get("object_events") or [])):
                keep.add(m)
    todo = list(keep)
    while todo:
        m = todo.pop()
        sc = tree / "data/maps" / m / "scripts.inc"
        if not sc.exists():
            continue
        used = set(_TOK.findall(_text(sc)))
        full |= used   # layouts and the like that a kept map's scripts name stay too
        for n in hoenn:
            if n not in keep and labels.get(n, set()) & used:
                keep.add(n)
                todo.append(n)
    return keep, full


def apply(tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    hoenn = hoenn_maps(tree)
    keep, named = pinned(tree, hoenn)
    stub = [m for m in hoenn if m not in keep]
    rep = {"hoenn_maps": len(hoenn), "kept_whole": len(keep), "stubbed": len(stub), "kept_names": sorted(keep)[:40]}
    if dry_run:
        return rep
    lay_keep: set[str] = set()
    for m in hoenn:
        if m in keep:
            lay_keep.add(json.loads((tree / "data/maps" / m / "map.json").read_text()).get("layout"))
    for m in stub:
        d = tree / "data/maps" / m
        j = json.loads((d / "map.json").read_text())
        out = {k: j[k] for k in KEEP_KEYS if k in j}
        out["layout"] = STUB_LAYOUT
        out.update({"connections": None, "object_events": [], "warp_events": [], "coord_events": [], "bg_events": []})
        (d / "map.json").write_text(json.dumps(out, indent=2) + "\n")
        (d / "scripts.inc").write_text(f"{m}_MapScripts::\n\t.byte 0\n")
        (d / "text.inc").unlink(missing_ok=True)
    # layouts only stubbed Hoenn maps used leave the table; their blockdata files go with them
    lj = tree / "data/layouts/layouts.json"
    L = json.loads(lj.read_text())
    used = {json.loads(p.read_text()).get("layout") for p in (tree / "data/maps").glob("*/map.json")} | {STUB_LAYOUT}
    gone = [l for l in L["layouts"] if l.get("layout_version") == "emerald" and l["id"] not in used and l["id"] not in named]
    L["layouts"] = [l for l in L["layouts"] if l not in gone]
    lj.write_text(json.dumps(L, indent=2) + "\n")
    freed = 0
    for l in gone:
        for k in ("blockdata_filepath", "border_filepath"):
            f = tree / l.get(k, "")
            if f.is_file():
                freed += f.stat().st_size
                f.unlink()
    rep["layouts_removed"] = len(gone)
    rep["layout_bytes_freed"] = freed
    return rep
