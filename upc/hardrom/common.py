"""What both readers share: names matched to the expansion's constants, and the game as the team rules want it."""

from __future__ import annotations

import gzip
import json
import re
import struct
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .. import hard_moves as hm
from .. import hard_places as hp
from .. import text

DATA = Path(__file__).resolve().parents[1] / "data"
ALIASES = {"moves": {"FAINTATTACK": "FEINTATTACK", "HIJUMPKICK": "HIGHJUMPKICK", "VICEGRIP": "VISEGRIP", "SMELLINGSALT": "SMELLINGSALTS", "ANCIENTPOWER": "ANCIENTPOWER"},
           "items": {"XSPECIAL": "XSPATK", "PARLYZHEAL": "PARALYZEHEAL", "XDEFEND": "XDEFENSE", "NEVERMELTICE": "NEVERMELTICE", "BLACKGLASSES": "BLACKGLASSES"},
           "species": {}, "abilities": {"LIGHTNINGROD": "LIGHTNINGROD", "COMPOUNDEYES": "COMPOUNDEYES"}}
NATURES = ("Hardy Lonely Brave Adamant Naughty Bold Docile Relaxed Impish Lax Timid Hasty Serious Jolly Naive Modest Mild Quiet Bashful Rash Calm "
           "Gentle Sassy Careful Quirky").split()
TYPES3 = "NORMAL FIGHTING FLYING POISON GROUND ROCK BUG GHOST STEEL MYSTERY FIRE WATER GRASS ELECTRIC PSYCHIC ICE DRAGON DARK".split()
SPECIAL3 = {"FIRE", "WATER", "GRASS", "ELECTRIC", "PSYCHIC", "ICE", "DRAGON", "DARK"}


class NotRead(Exception):
    """The game cannot be read; the message is for the person."""


def plain(name: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", name.replace("♀", "F").replace("♂", "M").replace("é", "E").replace("É", "E").upper())


class Reference:
    def __init__(self):
        r = json.loads(gzip.decompress((DATA / "hard_ref.json.gz").read_bytes()))
        self.species, self.moves, self.items, self.abilities = r["species"], r["moves"], r["items"], r["abilities"]
        self.chart = {(a, d): x for a, d, x in r["chart"]}
        self.by_name = {}
        for kind, table in (("species", {k: v[0] for k, v in self.species.items()}), ("moves", {k: v[0] for k, v in self.moves.items()}), ("items", self.items), ("abilities", self.abilities)):
            names: dict = {}
            for const, name in table.items():
                names.setdefault(plain(name), []).append(const)
                own = plain(const.split("_", 1)[1])
                if own not in names:
                    names[own] = [const]
            self.by_name[kind] = names

    def const(self, kind: str, name: str) -> list:
        n = plain(name)
        table = self.by_name[kind]
        return table.get(n) or table.get(ALIASES[kind].get(n, "")) or self._cut(table, n)

    @staticmethod
    def _cut(table: dict, n: str) -> list:
        """A name shortened to fit the table (FAINTATTACK, SELFDESTRUCT are whole; "Dazzlinglea" is not)."""
        if len(n) < 10:
            return []
        hits = [v for k, v in table.items() if k.startswith(n)]
        return hits[0] if len(hits) == 1 else []


@dataclass
class Fight:
    """One trainer in the ROM."""
    id: int
    at: int                     # file offset of the entry
    const: str
    name: str
    klass: str
    party: int                  # file offset of the team
    mons: list                  # hard_teams.Mon
    raw: list                   # each Pokemon's bytes in the ROM
    double: bool = False
    smart: bool = False
    flags: int = 0              # what the entry said a Pokemon has: 1 moves, 2 an item


@dataclass
class Game:
    kind: str                   # "gen3" or "expansion"
    title: str
    data: hm.Data
    species: dict               # id -> SPECIES_X
    moves: dict
    items: dict
    abilities: dict
    names: dict                 # SPECIES_X, MOVE_X ... -> the name the game shows
    fights: list
    layout: dict
    places: hp.Places = field(default_factory=hp.Places)
    heads: dict = field(default_factory=dict)      # (group, number) of a map -> its header
    notes: list = field(default_factory=list)
    skipped: Counter = field(default_factory=Counter)


def u16(d, o):
    return d[o] | d[o + 1] << 8


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def ptr(d, o):
    """The file offset a word points at, or None."""
    if o < 0 or o + 4 > len(d):
        return None
    v = struct.unpack_from("<I", d, o)[0] - 0x08000000
    return v if 0 < v < len(d) else None


PKMN = text.encode("PKMN", False)
_NAME = re.compile(r"[A-Za-z0-9À-ÿ .,'’♀♂:!?&/\-…“”+%()]+")


def name_at(d, o: int | None, most: int = 24) -> str | None:
    if o is None or o < 0:
        return None
    end = d.find(b"\xff", o, o + most)
    if end <= o:
        return None
    s = text.decode(bytes(d[o:end + 1]).replace(b"\x53\x54", PKMN)).strip()
    return s if s and _NAME.fullmatch(s) and set(s) - set("?-") else None


def name_species(ref: Reference, rows: dict, own: str = "SPECIES_OWN_") -> dict:
    """{id: (name, [hp, atk, def, spe, spa, spd], types)} -> {id: SPECIES_X}. Forms share a name, so types and stats decide between them."""
    out, taken = {}, set()
    groups: dict = {}
    for i, (name, stats, types) in rows.items():
        groups.setdefault(tuple(ref.const("species", name)), []).append((i, stats, types))
    for consts, mons in groups.items():
        pairs = sorted((abs(consts.index(c) - k) * 0.5 + (0 if set(types) == set(ref.species[c][2]) else 60) + sum(abs(a - b) for a, b in zip(stats, ref.species[c][1])), i, c)
                       for k, (i, stats, types) in enumerate(mons) for c in consts)
        for _, i, c in pairs:
            if i not in out and c not in taken:
                out[i] = c
                taken.add(c)
        for i, _, _ in mons:
            out.setdefault(i, f"{own}{i}")
    return out


def name_things(ref: Reference, kind: str, names: dict) -> dict:
    head = {"moves": "MOVE_", "items": "ITEM_", "abilities": "ABILITY_"}[kind]
    out, taken = {}, set()
    for i, name in names.items():
        c = next((c for c in ref.const(kind, name) if c not in taken), None)
        out[i] = c or f"{head}OWN_{i}"
        taken.add(out[i])
    return out


def add_rom_places(game: Game, wild: dict, roads: dict, at: dict) -> None:
    """wild: {map: {species: lowest level}}, roads: {map: {map: steps}}, at: {trainer const: set of maps}"""
    p = hp.Places(at=at, wild=wild, roads={m: {t: s for t, s in r.items() if t in roads} for m, r in roads.items()})
    for m, r in list(p.roads.items()):
        for to, v in r.items():
            p.roads[to].setdefault(m, v)
    game.places = p
