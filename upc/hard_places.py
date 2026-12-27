"""Where trainers stand and where wild Pokemon live, for the generated Hard teams: a new member comes from around the trainer first.

  * how far it is from a trainer's map to the nearest place a species is met: a connection is one step, a door or a stair a third of one
  * the other trainers of the same map (a gym says what its leader is about)
  * fights the script only lets start with a party of one, two or three: such a trainer gets nobody added"""

from __future__ import annotations

import heapq
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

FAR = 6.0                   # steps: beyond this a place is not "around"
DOOR = 0.34
_BATTLE = re.compile(r"\btrainerbattle\w*\s+(?:TRAINER_BATTLE_\w+,\s*)?(TRAINER_\w+)")
_LABEL = re.compile(r"^(\w+)::?\s*$", re.M)
_LIMIT = re.compile(r"\bgetpartysize\s+compare(?:_var_to_value)?\s+VAR_RESULT,\s*(\w+)\s+(?:goto_if|call_if)\s+(EQUAL|LESS_THAN_OR_EQUAL),\s*(\w+)([^:]*?)(?=\n\w+::|\Z)")


@dataclass
class Places:
    at: dict = field(default_factory=dict)          # TRAINER_X -> set of map names (folders)
    wild: dict = field(default_factory=dict)        # map name -> {species: lowest level}
    roads: dict = field(default_factory=dict)       # map name -> {map name: steps}
    party: dict = field(default_factory=dict)       # TRAINER_X -> the most Pokemon the player may bring
    near: dict = field(default_factory=dict)        # frozenset of maps -> {species: steps}, filled as asked for

    def around(self, trainer: str) -> dict:
        """{species: steps to the nearest place it is met}, within FAR."""
        start = frozenset(self.at.get(trainer, ()))
        if start not in self.near:
            best, todo, out = {m: 0.0 for m in start}, [(0.0, m) for m in sorted(start)], {}
            heapq.heapify(todo)
            while todo:
                d, m = heapq.heappop(todo)
                if d > best.get(m, FAR):
                    continue
                for s in self.wild.get(m, ()):
                    out[s] = min(d, out.get(s, FAR))
                for to, step in self.roads.get(m, {}).items():
                    if d + step <= FAR and d + step < best.get(to, FAR + 1):
                        best[to] = d + step
                        heapq.heappush(todo, (d + step, to))
            self.near[start] = out
        return self.near[start]


def _party_limits(text: str) -> dict:
    """Trainers behind a "come back with one Pokemon" check that opens the PC when it fails."""
    out, spots = {}, [(m.start(), m.group(1)) for m in _LABEL.finditer(text)]
    body = {n: text[a:(spots[i + 1][0] if i + 1 < len(spots) else len(text))] for i, (a, n) in enumerate(spots)}
    for m in _LIMIT.finditer(text):
        n = int(m.group(1), 0) if re.fullmatch(r"\d+|0x[0-9A-Fa-f]+", m.group(1)) else 9
        rest, passed = m.group(4), set()
        more = re.search(r"\bgoto\s+(\w+)", rest)
        if n > 3 or not ("ShowPokemonStorageSystemPC" in rest or more and "ShowPokemonStorageSystemPC" in body.get(more.group(1), "")):
            continue
        todo = [m.group(3)]
        while todo:
            x = todo.pop()
            if x in passed or x not in body:
                continue
            passed.add(x)
            for t in _BATTLE.findall(body[x]):
                out[t] = min(n, out.get(t, 6))
            if not _BATTLE.search(body[x]):                      # what comes after the fight is another matter
                todo += re.findall(r"\b(?:goto|call)(?:_if)?\s+(?:\w+,\s*)?(\w+)", body[x])
    return out


def read(tree: Path) -> Places:
    """The hack's own maps only: the engine also carries the other game's, and nobody can walk there."""
    tree, p = Path(tree), Places()
    maps = tree / "data" / "maps"
    if not maps.is_dir():
        return p
    kanto = not (tree / ".upc-emerald").exists()
    ids = {}
    for f in sorted(maps.glob("*/map.json")):
        if f.parent.name.endswith("_Frlg") != kanto:
            continue
        try:
            d = json.loads(f.read_text())
        except ValueError:
            continue
        ids[d.get("id")] = f.parent.name
        r = p.roads.setdefault(f.parent.name, {})
        for c in d.get("connections") or []:
            r[c.get("map")] = 1.0
        for w in d.get("warp_events") or []:
            r.setdefault(w.get("dest_map"), DOOR)
    for m, r in p.roads.items():
        p.roads[m] = {ids[k]: v for k, v in r.items() if k in ids}
    for m, r in list(p.roads.items()):                           # a road goes both ways
        for to, v in r.items():
            p.roads[to].setdefault(m, v)
    f = tree / "src/data/wild_encounters.json"
    if f.is_file():
        for g in json.loads(f.read_text()).get("wild_encounter_groups", []):
            for e in g.get("encounters", []):
                here = p.wild.setdefault(ids[e["map"]], {}) if e.get("map") in ids else None
                for k, v in e.items():
                    if here is not None and isinstance(v, dict):
                        for mon in v.get("mons", []):
                            here[mon["species"]] = min(mon["max_level"], here.get(mon["species"], 101))
    for name in p.roads:
        f = maps / name / "scripts.inc"
        if f.is_file():
            text = f.read_text(errors="replace")
            for t in _BATTLE.findall(text):
                p.at.setdefault(t, set()).add(name)
            p.party.update(_party_limits(text) if "getpartysize" in text else {})
    return p


def lowest_levels(p: Places) -> dict:
    out: dict = {}
    for here in p.wild.values():
        for s, lv in here.items():
            out[s] = min(lv, out.get(s, 101))
    return out


def crowd(p: Places, trainers: list) -> dict:
    """TRAINER_X -> Counter of the species the other trainers of his maps use."""
    team = {t.const: [m.species for m in t.mons] for t in trainers}
    here: dict = {}
    for t, maps in p.at.items():
        for m in maps:
            here.setdefault(m, []).append(t)
    return {t: Counter(s for o in {x for m in maps for x in here[m]} - {t} for s in team.get(o, ())) for t, maps in p.at.items()}
