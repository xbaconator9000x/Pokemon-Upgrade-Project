"""Builds the Hard teams and puts them in the ROM.

What changes: each trainer's pointer to his team, how many Pokemon he has, his battle items and his AI, and one block of new teams in free
space. Nothing else, so saves, scripts and maps are as they were."""

from __future__ import annotations

import copy
import re
import struct
from collections import Counter

from .. import hard_curated, hard_places, hard_teams
from . import switch
from .common import NATURES, Game, NotRead, plain, u16, u32

MARK = b"UPC HARD MODE 1\0"
BOSS = re.compile(r"LEADER|ELITEFOUR|ELITE4|CHAMPION|^BOSS|ADMIN|EXECUTIVE")
RIVAL = re.compile(r"RIVAL")
STATS = hard_teams.STATS


def trainers_of(game: Game) -> list:
    out = []
    for f in game.fights:
        k, top = plain(f.klass), max(m.level for m in f.mons)
        boss = bool(BOSS.search(k)) or bool(RIVAL.search(k)) and top >= 45
        head = [f"=== {f.const} ==="] + (["AI: Smart Trainer"] if f.smart else []) + (["Double Battle: Yes"] if f.double else [])
        t = hard_teams.Trainer(const=f.const, head=head, boss=boss, early_boss=bool(RIVAL.search(k)) and not boss, mons=copy.deepcopy(f.mons), klass=f.klass, name=f.name)
        t.boss = t.boss or not t.early_boss and hard_teams.stands_out(t)
        out.append(t)
    return out


def build(game: Game, members: bool = True, tick=lambda done, of: None) -> tuple[list, dict]:
    if game.layout.get("rows"):
        raise NotRead("This game already has its own Hard teams. Pick Hard when you start a new game in it.")
    trainers = trainers_of(game)
    w = hard_teams.world_of(game.data, trainers, set(game.items.values()))
    if game.places.at:
        w.places = game.places
        w.beside = hard_places.crowd(w.places, trainers)
    for x, lv in hard_places.lowest_levels(game.places).items():
        w.seen[x] = min(lv, w.seen.get(x, 101))
    curated, wrong, by_hand, added = hard_curated.load(), [], 0, 0
    for i, t in enumerate(trainers):
        was = copy.deepcopy(t)
        by_hand += members and hard_curated.apply(w, t, curated)
        way = hard_teams.build(w, t, members)
        wrong += hard_teams.lint(w, was, t, way)
        t.items = hard_teams.battle_items(w, t)
        added += sum(m.added for m in t.mons)
        if i % 20 == 0:
            tick(i, len(trainers))
    return trainers, {"trainers": len(trainers), "added": added, "by_hand": by_hand, "major": sum(t.boss or t.early_boss for t in trainers), "lint": wrong,
                      "bigger": sum(len(t.mons) > len(f.mons) for t, f in zip(trainers, game.fights))}


# ------------------------------------------------------------------------------------------------------------- bytes

def _ids(table: dict) -> dict:
    out: dict = {}
    for i, c in table.items():
        out.setdefault(c, i)
    return out


def _iv(m, stat: str) -> int:
    x = re.search(r"(\d+) " + stat + r"\b", m.ivs or "")
    return int(x[1]) if x else 0


def _pair(t, f) -> list:
    """Each new Pokemon with the bytes of the one it was, or None."""
    left = list(zip(f.mons, f.raw))
    out = []
    for m in t.mons:
        i = next((i for i, (o, _) in enumerate(left) if o.species == m.species), None)
        if i is None and not m.added:                    # grown up: the first that is left, in order
            i = next((i for i, (o, _) in enumerate(left) if o.species not in {x.species for x in t.mons}), None)
        out.append((m, left.pop(i)[1] if i is not None else None))
    return out


def shaped_team(game, t, f, no) -> tuple[bytes, int]:
    """The same for a game with a layout of its own (shape.py). What isn't known about a Pokemon's bytes stays, and is 0 for a new one."""
    moves, out = any(m.moves for m in t.mons), b""
    items = any(m.item for m in t.mons)
    flags = next(k for k in ((3,) if moves and items else (1, 3) if moves else (2, 3) if items else (0, 2, 1, 3)) if k in game.layout["ways"])
    way, was = game.layout["ways"][flags], game.layout["ways"][min(f.flags, 3)]
    for m, raw in _pair(t, f):
        b = bytearray(way["size"])
        if raw:
            b[:was["iv"]] = raw[:was["iv"]]
            tail = min(way["size"] - end_of(way), was["size"] - end_of(was))
            b[end_of(way):end_of(way) + tail] = raw[end_of(was):end_of(was) + tail]
        for what, v in (("iv", max(_iv(m, s) for s in STATS) * 255 // 31), ("level", m.level), ("species", no["species"][m.species]), ("item", no["items"].get(m.item, 0))):
            if way[what] is not None:
                struct.pack_into("<H", b, way[what], v)
        if way["moves"] is not None:
            ids = [no["moves"][x] for x in m.moves or hard_teams.level_moves(game.data, m.species, m.level) if x in no["moves"]][:4]
            struct.pack_into("<4H", b, way["moves"], *(ids + [0] * 4)[:4])
        out += b
    return out, flags


def end_of(way: dict) -> int:
    return max(way["species"] + 2, (way["item"] or 0) + 2, (way["moves"] or -8) + 8)


def gen3_team(game, t, f, no) -> tuple[bytes, int]:
    """(the team, the entry's flags: 1 with moves, 2 with items). FireRed's trainers have no nature, EVs or ability of their own."""
    moves, out = any(m.moves for m in t.mons), b""
    ace = f.raw[-1]
    for m, raw in _pair(t, f):
        iv = u16(raw or ace, 0) if game.layout["builds"] else max(_iv(m, s) for s in STATS) * 255 // 31
        out += struct.pack("<4H", iv, m.level, no["species"][m.species], no["items"].get(m.item, 0))
        if moves:
            ms = m.moves or hard_teams.level_moves(game.data, m.species, m.level)
            ids = [no["moves"][x] for x in ms if x in no["moves"]][:4]
            out += struct.pack("<4H", *(ids + [0] * 4)[:4])
    return out, 3 if moves else 2


def usual(game) -> bytes:
    """What the game's own trainer Pokemon mostly have in the bytes that are not theirs alone: friendship, gender ("not said" is a number of
    its own in newer versions, and 0 stops the game), Tera type and what a version adds. A new member starts from these."""
    raws = [r for f in game.fights for r in f.raw]
    out = bytearray(game.layout["mon"])
    for i in range(27, len(out)):
        out[i] = Counter(r[i] & (0xE0 if i == 29 else 0xFF) for r in raws).most_common(1)[0][0]
    out[29] &= 0x7F                                      # never shiny
    return bytes(out)


def expansion_team(game, t, f, no, evs, blank) -> bytes:
    size, out = game.layout["mon"], b""
    ace = f.raw[-1]
    for m, raw in _pair(t, f):
        b = bytearray(raw or blank)
        if raw is None:
            b[27] = ace[27]                              # the ace's ball
        iv = sum(_iv(m, s) << k for s, k in zip(("HP", "Atk", "Def", "Spe", "SpA", "SpD"), range(0, 30, 5)))
        ids = [no["moves"][x] for x in m.moves if x in no["moves"]][:4]
        struct.pack_into("<I4H", b, 8, iv | u32(b, 8) & 0xC0000000, *(ids + [0] * 4)[:4])
        struct.pack_into("<3H", b, 20, no["species"][m.species], no["items"].get(m.item, 0), no["abilities"].get(m.ability, 0))
        b[26] = m.level
        if m.nature in NATURES:
            b[29] = b[29] & 0xE0 | NATURES.index(m.nature)
        if any(m.evs.values()):
            struct.pack_into("<I", b, 4, evs(bytes(m.evs.get(s, 0) for s in STATS)))
        out += bytes(b)
    return out


def _space(d: bytes, need: int) -> tuple[int, int]:
    """(where the new block goes, the ROM's new length). First the empty end of the ROM, then an empty stretch so long that it can only be
    spare room, then new room behind the end, and last a smaller empty stretch. A little distance is kept from what comes before."""
    room = need + 0x400
    for fill in (b"\xff", b"\0"):
        end = len(d.rstrip(fill))
        if len(d) - end >= room:
            return (end + 0x1FF) & ~0xFF, len(d)
    size, at = max(((m.end() - m.start(), m.start()) for m in re.finditer(rb"\xff{%d,}" % room, d)), default=(0, 0))
    if size >= max(0x20000, 2 * need):
        return (at + 0x1FF) & ~0xFF, len(d)
    if len(d) + room <= 0x2000000:
        at = (len(d) + 0xFF) & ~0xFF
        return at, min(0x2000000, (at + need + 0xFFFFF) & ~0xFFFFF)
    if size >= max(0x4000, 2 * need):
        return (at + 0x1FF) & ~0xFF, len(d)
    raise NotRead("There's no room left in this ROM for the new teams.")


SMART = {"old": (15, 16, 17, 18), "new": (14, 15, 16, 17)}


def _ai(game, t) -> int:
    major = t.boss or t.early_boss
    if game.kind == "gen3":
        return 7 if major or max(m.level for m in t.mons) >= 25 else 3
    minor = int(game.layout["version"].split(".")[1])
    switch, ace, knows, choices = SMART["old" if minor < 9 else "new"]
    if not major:
        return 7 | 1 << choices | (1 << switch if max(m.level for m in t.mons) >= 40 else 0)
    return 7 | 1 << switch | 1 << knows | 1 << choices | (1 << ace if len(t.mons) >= 3 else 0) | (3 << 23 if minor >= 11 else 0)


def table_of(game: Game, d: bytes) -> tuple[int, int, int]:
    """(start and end of the table of trainers, where an entry has the pointer to its team)"""
    lay = game.layout
    if game.kind == "gen3":
        return lay["first"], lay["first"] + lay["step"] * lay["entries"], 36
    zero, step = lay["zero"], lay["step"]
    if lay.get("base") is not None:
        return lay["base"], lay["end"], lay["lead"]
    # from 1.11 on there is a row for Easy in front, mostly empty: the table starts where the code says it does
    empty, most = 0, 2000
    while empty < most and zero - (empty + 1) * step > 0 and not any(d[zero - (empty + 1) * step:zero - empty * step]):
        empty += 1
    base = 0x08000000 + zero
    near = {base - n * step for n in (0, *range(200, empty + 1))}
    said = Counter(v for v in memoryview(d)[:len(d) & ~3].cast("I") if v in near) if empty >= 200 else Counter()
    best = max(((switch.pointed(d, v - 0x08000000), v - 0x08000000) for v in said), default=(0, zero))
    return best[1] if best[0] else zero, lay["end"], lay["lead"]


def put(game: Game, d: bytes, trainers: list, plan: dict | None = None) -> bytes:
    """plan: from switch.plan, for a game that keeps its Normal teams and gets an option; without it the Hard teams take their place."""
    no = {"species": _ids(game.species), "moves": _ids(game.moves), "items": _ids(game.items), "abilities": _ids(game.abilities)}
    block, spreads, size = bytearray(MARK), {}, 0
    if game.kind == "expansion":                         # the EV spreads first, each once: the teams point at them
        for t in trainers:
            for m in t.mons:
                if any(m.evs.values()):
                    spreads.setdefault(bytes(m.evs.get(s, 0) for s in STATS), 0)
    need = len(MARK) + 8 * len(spreads) + sum(len(t.mons) for t in trainers) * game.layout.get("mon", 16) + 64
    lo, hi, _ = table_of(game, d)
    if plan:
        need += hi - lo + switch.size_of(plan) + 64
    at, length = _space(d, need)
    out = bytearray(d) + b"\xff" * (length - len(d))
    for s in spreads:
        spreads[s] = 0x08000000 + at + len(block)
        block += s + b"\0\0"
    while (at + len(block)) % 4:
        block += b"\0"
    shift = 0                                            # from a trainer's entry to the one that gets the Hard team
    if plan:
        shift = at + len(block) - lo
        block += d[lo:hi]
        while (at + len(block)) % 4:
            block += b"\0"
        out[at:at + len(block)] = block
    lay, blank = game.layout, usual(game) if game.kind == "expansion" else b""
    for t, f in zip(trainers, game.fights):
        e, old, spot = f.at + shift, f.at, 0x08000000 + at + len(block)
        items = [no["items"][i] for i in t.items if i in no["items"]]
        if game.kind == "gen3":
            team, flags = (shaped_team if game.layout.get("ways") else gen3_team)(game, t, f, no)
            out[e] = flags
            if items:
                struct.pack_into("<4H", out, e + 16, *(items + [0] * 4)[:4])
            # some games keep something of their own behind the number of Pokemon
            struct.pack_into("<3I", out, e + 28, u32(d, old + 28) | _ai(game, t), u32(d, old + 32) & ~0xFF | len(t.mons), spot)
        else:
            team = expansion_team(game, t, f, no, spreads.__getitem__, blank)
            b, left, mask = lay["count"]
            out[e + b] = out[e + b] & ~(mask << left) & 0xFF | len(t.mons) << left
            if items:
                struct.pack_into("<4H", out, e + 4, *(items + [0] * 4)[:4])
            struct.pack_into("<I", out, e - lay["lead"], u32(d, old - lay["lead"]) | _ai(game, t))
            struct.pack_into("<I", out, e, spot)
        block += team
    if plan:                                             # the entries written above are in `out`; the rest of the block goes in behind them
        head = lo + shift - at, hi + shift - at
        block[head[0]:head[1]] = out[lo + shift:hi + shift]
        block += switch.install(out, d, plan, at + len(block), lo + shift)
    if len(block) > need:
        raise AssertionError("the block grew")
    out[at:at + len(block)] = block
    game.layout["block"] = (at, len(block))
    return bytes(out)


class _Gaps:
    """The empty stretches of a full ROM, for things that needn't be together."""

    def __init__(self, d: bytes):
        self.free = [[(m.start() + 0x103) & ~3, m.end() - 0x40] for m in re.finditer(rb"\xff{8192,}", d)]
        self.free.sort(key=lambda g: g[0] - g[1])        # the long ones first

    def take(self, n: int) -> int:
        for g in self.free:
            if g[1] - g[0] >= n:
                g[0] += n + 3 & ~3
                return g[0] - (n + 3 & ~3)
        raise NotRead("There's no room left in this ROM for the new teams.")


def fill(game: Game, d: bytes, trainers: list) -> bytes:
    """For a game with a difficulty of its own and hardly any Hard teams: ours go in the places it has for them. The ones it has stay."""
    lay, out, gaps, spreads = game.layout, bytearray(d), _Gaps(d), {}
    if len(d) < 0x1F00000:                               # room behind the end
        out += b"\xff" * (min(0x2000000, len(d) + 0x200000) - len(d))
        gaps.free.append([len(d) + 0x100, len(out) - 0x100])
    no = {"species": _ids(game.species), "moves": _ids(game.moves), "items": _ids(game.items), "abilities": _ids(game.abilities)}
    step, lead, far, blank = lay["step"], lay["lead"], lay["step"] * lay["few"], usual(game)
    b, left, mask = lay["count"]

    def put_in(x: bytes) -> int:
        o = gaps.take(len(x))
        out[o:o + len(x)] = x
        return 0x08000000 + o

    def spread(x: bytes) -> int:
        if x not in spreads:
            spreads[x] = put_in(x + b"\0\0")
        return spreads[x]
    game.layout["block"], own = (0, 0), 0
    for t, f in zip(trainers, game.fights):
        e = f.at + far
        if any(d[e - lead:e - lead + step]):
            own += 1
            continue
        out[e - lead:e - lead + step] = d[f.at - lead:f.at - lead + step]
        items = [no["items"][i] for i in t.items if i in no["items"]]
        out[e + b] = out[e + b] & ~(mask << left) & 0xFF | len(t.mons) << left
        if items:
            struct.pack_into("<4H", out, e + 4, *(items + [0] * 4)[:4])
        struct.pack_into("<I", out, e - lead, u32(d, f.at - lead) | _ai(game, t))
        struct.pack_into("<I", out, e, put_in(expansion_team(game, t, f, no, spread, blank)))
    game.skipped["Hard already"] += own
    return bytes(out)


def table(game: Game, trainers: list) -> dict:
    """The teams for the page: names as the game shows them, in order of level."""
    show = lambda c: game.names.get(c, "") if c else ""          # noqa: E731
    rows = []
    for t, f in zip(trainers, game.fights):
        left, mons = list(f.mons), []
        for m, raw in _pair(t, f):
            old = f.mons[f.raw.index(raw)] if raw is not None else None
            i = next((i for i, o in enumerate(left) if raw is not None and f.raw[f.mons.index(o)] == raw), None)
            old = left.pop(i) if i is not None else None
            extra = game.kind == "expansion"
            mons.append([show(m.species), m.level, show(m.item), [show(x) for x in m.moves or hard_teams.level_moves(game.data, m.species, m.level)],
                         show(m.ability) if extra else "", (m.nature or "") if extra else "", old.level if old else None,
                         [show(x) for x in (old.moves or hard_teams.level_moves(game.data, old.species, old.level))] if old else [], show(old.item) if old else "",
                         " / ".join(f"{v} {s}" for s, v in m.evs.items() if v) if extra else ""])
        rows.append({"n": f.name, "c": f.klass, "k": int(t.boss or t.early_boss), "b": [show(i) for i in t.items], "N": [[show(m.species), m.level] for m in f.mons], "H": mons})
    rows.sort(key=lambda r: max(x[1] for x in r["N"]))
    types = {show(c): [x.title() for x in game.data.species[c].types] for t in trainers for m in t.mons for c in (m.species,) if c in game.data.species}
    for f in game.fights:
        types.update({show(m.species): [x.title() for x in game.data.species[m.species].types] for m in f.mons if m.species in game.data.species})
    moves = {show(c): m.type.title() for c, m in game.data.moves.items()}
    used = {x for r in rows for m in r["H"] for x in m[3]}
    return {"types": types, "moves": {k: v for k, v in moves.items() if k in used}, "trainers": rows}
