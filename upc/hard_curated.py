"""Hard teams written by hand for one hack: upc/data/hard_curated/*.txt.

    == LEADER_BROCK BROCK: Geodude 12
    Zubat -1 @ Oran Berry (Inner Focus): Astonish, Absorb
    Geodude 0: Rock Tomb, Tackle

The first line says which trainer it is: the constant without TRAINER_, the name in the game, and the team the hack gave him. All three have to
match, so a file never touches another hack. Several of these lines may stand above one team. Then a Pokemon a line, the ace last: its level
against the trainer's Hard top level, and if wanted an item, an ability and its moves. Without moves it keeps the hack's own set, or gets
one like any other. "* keep" instead of Pokemon: the hack's line-up, nobody added. Behind the team in the first line, "plain" keeps the
trainer an ordinary one, "boss" is what the others are."""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path

FILES = Path(__file__).parent / "data" / "hard_curated"
_HEAD = re.compile(r"^== (\w+) (.*?): (.+?)(?: \[(plain|boss)\])?$")
_MON = re.compile(r"^([A-Z][\w.'-]*(?: [A-Z][\w.'-]*)*) (0|-\d+)(?: @ ([^(:]+?))?(?: \(([^)]+)\))?(?:: (.+))?$")


@dataclass
class Team:
    keep: bool = False
    plain: bool = False
    mons: list = field(default_factory=list)        # (species, offset, item, ability, [moves])
    where: str = ""


def _const(prefix: str, words: str | None) -> str | None:
    return prefix + re.sub(r"[^A-Z0-9]+", "_", words.upper().replace("'", "")).strip("_") if words else None


def _key(const: str, name: str, team: str) -> tuple:
    return const, name.strip().upper(), re.sub(r"[^A-Z0-9,]", "", team.upper())


def read(text: str, name: str = "") -> dict:
    out, heads, team = {}, [], None
    for n, line in enumerate(text.splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        m = _HEAD.match(line)
        if m:
            if team is None or team.keep or team.mons:
                team = Team(where=f"{name}:{n}")
            key = _key(m[1], m[2], m[3])
            if key in out:
                raise ValueError(f"{name}:{n}: {m[1]} twice")
            team.plain = m[4] == "plain"
            out[key] = team
        elif line == "* keep" and team:
            team.keep = True
        elif team and (m := _MON.match(line)):
            team.mons.append((_const("SPECIES_", m[1]), int(m[2]), _const("ITEM_", m[3]), _const("ABILITY_", m[4]), [_const("MOVE_", x.strip()) for x in (m[5] or "").split(",") if x.strip()]))
        else:
            raise ValueError(f"{name}:{n}: not a team line: {line}")
    return out


def load() -> dict:
    out = {}
    for f in sorted(FILES.glob("*.txt")):
        out.update(read(f.read_text(), f.name))
    return out


def key_of(t) -> tuple:
    return _key(t.const.removeprefix("TRAINER_"), t.name, ", ".join(f"{m.species.removeprefix('SPECIES_')} {m.level}" for m in t.mons))


def apply(w, t, teams: dict) -> bool:
    """Puts the hand-made team in the trainer's place. False when there is none for him."""
    from .hard_generate import new_level
    from .hard_teams import Mon
    team = teams.get(key_of(t))
    if team is None:
        return False
    boss = not team.plain
    top = new_level(max(m.level for m in t.mons), boss)
    if team.keep:
        for m in t.mons:
            m.level = new_level(m.level, boss)
        t.curated, t.boss, t.early_boss = True, boss, False
        return True
    had, ball = {m.species: m for m in t.mons}, [l for l in t.mons[-1].other if l.startswith("Ball:")]
    mons = []
    for species, off, item, ability, moves in team.mons:
        moves = [x for x in moves if x in w.data.moves]
        if species not in w.data.species:            # a build that leaves out the newer Pokemon does without it
            continue
        m = copy.deepcopy(had[species]) if species in had else Mon(species=species, level=0, head=species, added=True, other=list(ball))
        m.level = max(2, top + off)
        if item and (not w.items or item in w.items):
            m.item, m.own_item = item, True
        if ability:
            m.ability, m.own_ability = ability, True
        if moves:
            m.moves, m.fixed, m.chosen = moves, True, True
        mons.append(m)
    if not mons:
        return False
    t.mons[:] = mons
    t.curated, t.boss, t.early_boss = True, boss, False
    return True
