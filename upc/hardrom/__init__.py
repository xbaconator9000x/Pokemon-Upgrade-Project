"""Hard mode for a finished ROM: reads its trainers, builds harder teams with the rules of upc.hard_teams, and writes them back.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams] [--always-hard]

It takes Ruby, Sapphire, FireRed, LeafGreen and Emerald, hacks of them, and games built on pokeemerald-expansion (1.7 and later)."""

from __future__ import annotations

from collections import Counter

from . import expansion, gen3, switch, write
from .common import NotRead


def read(d: bytes, say=lambda s: None):
    if len(d) < 0x100000 or d[0xB2] != 0x96:
        raise NotRead("This isn't a GBA game.")
    if write.MARK in d:
        raise NotRead("This one already has a Hard mode from this app. Pick the normal game instead.")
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


def make(d: bytes, members: bool = True, option: bool = True, say=lambda s: None, tick=lambda a, b: None) -> tuple[bytes, dict]:
    """(the new ROM, a report). option: Normal and Hard in one game, on its options screen, where that can be done; else a game that is always Hard."""
    game = read(d, say)
    say("teams")
    trainers, rep = write.build(game, members, tick)
    say("writing")
    plan, why = None, ""
    if option and game.kind == "expansion" and switch.own_setting(d, game.layout):
        out = write.fill(game, d, trainers)
        rep.update(option=True, line="difficulty", asks=False, not_own="", no_option="", title=game.title, kind=game.kind, skipped=dict(game.skipped), maps=bool(game.places.at), scaled=False, table=write.table(game, trainers))
        return out, rep
    if option:
        try:
            plan = switch.plan(d, *write.table_of(game, d), game.heads)
        except switch.NoSwitch as e:
            why = str(e)
    out = write.put(game, d, trainers, plan)
    rep.update(option=bool(plan), line=plan["line"] if plan else "", asks=bool(plan and plan["first"]), not_own=plan["not_own"] if plan else "", no_option=why, title=game.title, kind=game.kind, skipped=dict(game.skipped), maps=bool(game.places.at), scaled=bool(game.layout.get("builds")), table=write.table(game, trainers))
    return out, rep
