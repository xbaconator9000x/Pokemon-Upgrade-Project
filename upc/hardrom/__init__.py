"""Hard mode for a finished ROM: reads its trainers, builds harder teams with the rules of upc.hard_teams, and writes them back.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams]

It takes Ruby, Sapphire, FireRed, LeafGreen and Emerald, hacks of them, and games built on pokeemerald-expansion (1.7 and later)."""

from __future__ import annotations

from collections import Counter

from . import expansion, gen3, write
from .common import NotRead


def read(d: bytes, say=lambda s: None):
    if len(d) < 0x100000 or d[0xB2] != 0x96:
        raise NotRead("This isn't a GBA game.")
    if write.MARK in d:
        raise NotRead("This is already a Hard copy made with this app. Pick the normal game instead.")
    game = (expansion if expansion.version(d) else gen3).read(d, say)
    placeholders(game)
    return game


def placeholders(game) -> None:
    """Leaves out the entries nobody ever filled in: the same trainer with the same team, over and over (FireRed has dozens with one Ekans)."""
    key = lambda f: tuple((m.species, m.level, tuple(m.moves)) for m in f.mons)     # noqa: E731
    n = Counter(key(f) for f in game.fights)
    keep = [f for f in game.fights if n[key(f)] < 12 or f.const in game.places.at]
    if len(keep) < len(game.fights):
        game.skipped["placeholder"] += len(game.fights) - len(keep)
        game.fights = keep


def make(d: bytes, members: bool = True, say=lambda s: None, tick=lambda a, b: None) -> tuple[bytes, dict]:
    """(the Hard ROM, a report)"""
    game = read(d, say)
    say("teams")
    trainers, rep = write.build(game, members, tick)
    say("writing")
    out = write.put(game, d, trainers)
    rep.update(title=game.title, kind=game.kind, skipped=dict(game.skipped), maps=bool(game.places.at), scaled=bool(game.layout.get("builds")), table=write.table(game, trainers))
    return out, rep
