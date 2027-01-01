"""Reads a game compiled from Emerald's or FireRed's decompilation whose makers changed the tables: other Pokemon in another order, other moves,
and entries of another width. Nothing sits where the original has it and Bulbasaur may not be in it, so every table is found by what it looks
like: names that many games share show how wide an entry is, and what everybody knows about those (Tangela's stats, what Ice Beam does) shows
where each value sits. Pokemon Monomyth is one."""

from __future__ import annotations

import re
import struct
from collections import Counter, defaultdict

from .. import firered as fr
from .. import hard_moves as hm
from .. import text
from ..hard_teams import Mon, level_moves
from ..rom import RomError
from .common import TYPES3, Fight, Game, NotRead, Reference, name_at, name_species, name_things, plain, ptr, u16, u32

KNOWN = {"items": ("Master Ball", "Ultra Ball", "Great Ball", "Potion", "Antidote", "Awakening", "Full Restore", "Max Potion", "Revive", "Repel", "Nugget", "Leftovers", "Oran Berry", "Lum Berry",
                   "Choice Band", "Protein", "Escape Rope", "Fresh Water", "Quick Claw", "Rare Candy"),
         "abilities": ("Stench", "Drizzle", "Speed Boost", "Sturdy", "Damp", "Limber", "Intimidate", "Levitate", "Overgrow", "Blaze", "Torrent", "Swarm", "Guts", "Keen Eye", "Static", "Chlorophyll")}
CATEGORY = ("PHYSICAL", "SPECIAL", "STATUS")


class _Rom:
    def __init__(self, d: bytes):
        self.d, self.n = d, len(d)
        self.refs = Counter(v - 0x08000000 for v in memoryview(d)[:len(d) & ~3].cast("I") if 0x08000200 <= v < 0x08000000 + len(d))
        self.ref = Reference()

    def said(self, lo: int, hi: int) -> int:
        """The most pointed-at place from lo to hi."""
        got = [(self.refs[o], -o) for o in range(max(lo, 0), hi + 1) if self.refs.get(o)]
        if not got:
            raise NotRead("one of its tables couldn't be found")
        return -max(got)[1]


def _spots(d, words, near, most=60):
    lo, hi = (0, len(d)) if near is None else (max(0, near - 0x100000), near + 0x100000)
    for w in words:
        for v in {w, w.upper()}:
            try:
                e, i, n = text.encode(v), lo - 1, 0
            except ValueError:                           # a letter the games don't have
                continue
            while (i := d.find(e, i + 1, hi)) >= 0 and n < most:
                n += 1
                yield w, i


def _names(r: _Rom, words, widths, near=None, most=2000) -> tuple[int, int, int]:
    """(where the table starts, how wide an entry is, where the name is in it): the width at which most of the words line up close together."""
    d, spots, best = r.d, sorted({(i, w) for w, i in _spots(r.d, words, near)}), (0,)
    for width in widths:
        lanes = defaultdict(list)
        for i, w in spots:
            lanes[i % width].append((i, w))
        for lane in lanes.values():
            for k, (i, _) in enumerate(lane):
                here = {w for j, w in lane[k:] if j - i < width * most}
                if len(here) > best[0]:
                    best = (len(here), width, i)
    if best[0] < max(5, min(40, len(words) // 4)):
        raise NotRead("one of its lists of names couldn't be found")
    _, width, i = best
    if width in (11, 13, 17):                            # names and nothing else: from the most used address that names lead on from
        starts = [o for o in range(i - (i // width if i < width * most else most) * width, i + 1, width) if r.refs.get(o)]
        starts = [o for o in starts if sum(bool(name_at(d, k, width)) for k in range(o, i + 1, width)) >= 0.7 * ((i - o) // width)]
        if not starts:
            raise NotRead("one of its lists of names couldn't be found")
        return max(starts, key=lambda o: r.refs[o]), width, 0
    base = r.said(i - width - 2 * width, i)              # an entry with more in it: the first known name is that of the first few
    return base, width, (i - base) % width


def _list(d, base, width, at, most=2400, gap=6) -> dict:
    out, bad = {}, 0
    for i in range(1, most):
        n = name_at(d, base + i * width + at, min(width - at, 20))
        if n:
            out[i], bad = n, 0
        else:
            bad += 1
            if bad > gap:
                break
    return out


def _vote(d, wanted: dict, widths, lo: int, hi: int) -> tuple[int, int, int]:
    """wanted: {id: bytes}. (how many agree, width, where id 0's bytes would be)"""
    hits = []
    for i, b in wanted.items():
        k = lo - 1
        while (k := d.find(b, k + 1, hi)) >= 0:
            hits.append((i, k))
    votes = Counter((w, k - i * w) for i, k in hits for w in widths)
    if not votes:
        return 0, 0, 0
    (w, base), n = votes.most_common(1)[0]
    return n, w, base


def _share(rows, known, at, make=lambda v: v) -> float:
    return sum(make(rows[i][at]) == known[i] for i in known) / max(1, len(known))


def _species(r: _Rom, names: dict, near: int):
    d, ref = r.d, r.ref
    known = {i: ref.species[c[0]] for i, n in names.items() if (c := ref.const("species", n))}
    n, w, at = _vote(d, {i: bytes(min(255, x) for x in v[1]) for i, v in known.items()}, range(20, 49, 2), max(0, near - 0x200000), near + 0x200000)
    if n < max(8, len(known) // 4):
        raise NotRead("its Pokémon's stats couldn't be found")
    base = r.said(at - w + 1, at)
    return base, w, at - base, known


def _levels(r: _Rom, count: int, moves: dict) -> dict:
    """The table of level-up lists: `count` pointers, to pairs of level and move in one, one and a half, or two halfwords."""
    d = r.d

    def packed(o):
        while u16(d, o) != 0xFFFF:
            yield u16(d, o) >> 9, u16(d, o) & 0x1FF
            o += 2

    def pairs(o, turned):
        while u16(d, o) != 0xFFFF:
            a, b = u16(d, o), u16(d, o + 2)
            yield (a, b) if turned else (b, a)
            o += 4

    def threes(o):
        while u16(d, o) != 0xFFFF:
            yield d[o + 2], u16(d, o)
            o += 3
    best = (0, None)
    for t in r.refs:
        if t & 3 or t + 4 * count > r.n or ptr(d, t) is None or ptr(d, t + 4 * (count // 2)) is None or ptr(d, t + 4 * (count - 1)) is None:
            continue
        lists = [ptr(d, t + 4 * i) for i in range(count)]
        if sum(p is None for p in lists) > count // 20:
            continue
        for how in (packed, lambda o: pairs(o, False), lambda o: pairs(o, True), threes):
            out, good = {}, 0
            for i, p in enumerate(lists):
                if p is None or not i:
                    continue
                got = []
                try:
                    for lv, m in how(p):
                        got.append((lv, m))
                        if len(got) > 80 or lv > 100 or m not in moves:
                            got = None
                            break
                except (IndexError, struct.error):
                    got = None
                if got and [x[0] for x in got] == sorted(x[0] for x in got):
                    out[i] = got
                    good += len(got) > 1
                elif i >= 40 and good < i // 2:
                    break
            if good > best[0]:
                best = (good, out)
    if best[0] < 0.7 * count:
        raise NotRead("the Pokémon's level-up moves could not be read")
    return best[1]


def _moves(r: _Rom, names: dict, near: int):
    """(base, width, {what: place}) of the table of moves."""
    d, ref = r.d, r.ref
    known = {i: ref.moves[c[0]] for i, n in names.items() if (c := ref.const("moves", n))}
    types = {t: k for k, t in enumerate(TYPES3)} | {"FAIRY": 18}
    want = {i: bytes((m[3], types[m[1]], m[4])) for i, m in known.items() if m[3] > 1 and m[3] < 256 and m[1] in types}
    n, w, at = _vote(d, want, range(12, 49), max(0, near - 0x100000), near + 0x100000)
    if n < max(20, len(want) // 4):
        raise NotRead("its moves couldn't be found")
    base = r.said(at - w + 1, at)
    row = lambda i: d[base + i * w:base + i * w + w]                                                      # noqa: E731
    rows = {i: row(i) for i in names}
    place = {"power": at - base, "type": at - base + 1, "accuracy": at - base + 2}
    free = [k for k in range(w) if k not in (at - base, at - base + 1, at - base + 2)]
    order, best = None, 0.85
    for k in free:                                       # the split of physical and special, where the game has one
        seen = defaultdict(Counter)
        for i, m in known.items():
            seen[rows[i][k] & 3][m[2]] += 1
        good = {v: c.most_common(1)[0][0] for v, c in seen.items()}
        share = sum(c.most_common(1)[0][1] for c in seen.values()) / len(known)
        if len(set(good.values())) == 3 and share > best:
            best, order, place["split"] = share, good, k
    fast = {i: m[6] & 0xFF for i, m in known.items()}
    k = max(free, key=lambda k: sum(rows[i][k] == v for i, v in fast.items() if v) - sum(rows[i][k] != 0 for i, v in fast.items() if not v))
    place["priority"] = k
    # the effect: the number that tells most about what a known move does
    def tells(k):
        seen = defaultdict(Counter)
        for i, m in known.items():
            seen[u16(rows[i], k)][m[5]] += 1
        return sum(c.most_common(1)[0][1] - 1 for c in seen.values() if c.most_common(1)[0][0] != "HIT")
    place["effect"] = max((k for k in free[:-1] if k % 2 == base % 2 and k + 1 in free), key=tells)
    return base, w, place, order, known


def _evolutions(r: _Rom, count: int, species: dict, known: dict, near: int) -> dict:
    """{id: [(level or 0, id)]}: the width at which the known ones (Larvitar at 30 to Pupitar) line up."""
    d = r.d
    by = defaultdict(list)
    for i, c in species.items():
        by[c].append(i)
    want = {i: struct.pack("<3H", 4, lv, by[to][0]) for i, k in known.items() for lv, to in k[5] if lv and len(by.get(to, ())) == 1}
    n, w, at = _vote(d, want, (30, 40, 48, 50, 60, 64, 80, 100, 120, 128, 160), max(0, near - 0x200000), near + 0x200000)
    if n < max(4, len(want) // 5):
        return {}
    base = r.said(at - w, at + 2)
    size, out = next(s for s in (8, 6, 12) if w % s == 0), {}
    for i in range(1, count):
        for k in range(w // size):
            how, what, to = struct.unpack_from("<3H", d, base + i * w + k * size)
            if how and to in species:
                out.setdefault(i, []).append((what if how in (4, 8, 9, 10, 11, 12, 13, 14) and what <= 100 else 0, to))
    return out


def _chart(r: _Rom, names: list) -> dict:
    """The type chart as a square of numbers, 1 = 1.0 = 4096 or 10; a list of three bytes each is the older games' way."""
    d, n = r.d, len(names)
    sure = (("NORMAL", "GHOST", 0), ("FIRE", "GRASS", 2), ("WATER", "FIRE", 2), ("GRASS", "WATER", 2), ("ELECTRIC", "GROUND", 0), ("FIGHTING", "NORMAL", 2), ("NORMAL", "ROCK", 0.5),
            ("FIRE", "WATER", 0.5), ("GROUND", "FLYING", 0), ("PSYCHIC", "DARK", 0), ("ICE", "DRAGON", 2))
    for size, one in ((2, 4096), (1, 10), (1, 20), (4, 4096), (2, 1000)):
        get = lambda t, a, b: int.from_bytes(d[t + size * (names.index(a) * n + names.index(b)):][:size], "little")          # noqa: E731, B023
        for t in r.refs:
            if t + size * n * n < r.n and get(t, "NORMAL", "NORMAL") == one and all(get(t, a, b) == x * one for a, b, x in sure):
                return {(a, b): get(t, a, b) / one for a in names for b in names if get(t, a, b) != one and "MYSTERY" not in (a, b)}
    i = d.find(bytes([0, 5, 5, 0, 8, 5]))
    out = {}
    while i >= 0 and d[i] != 0xFF and len(out) < 400:
        if d[i] < n and d[i + 1] < n:
            out[names[d[i]], names[d[i + 1]]] = d[i + 2] / 10
        i += 3
    return out or dict(r.ref.chart)


def _machines(r: _Rom, count: int, moves: dict, items: dict) -> dict:
    """{id: moves it learns from machines}. The list of the machines' moves ends with Cut, Fly, Surf, Strength; the table has 8 or 16 bytes for each Pokemon."""
    d, by = r.d, {}
    for i, c in moves.items():
        by.setdefault(c, i)
    if not all(f"MOVE_{x}" in by for x in ("CUT", "FLY", "SURF", "STRENGTH")):
        return {}
    tms = sum(bool(re.fullmatch(r"TM\d+", n)) for n in items.values()) or 50
    hms = sum(bool(re.fullmatch(r"HM\d+", n)) for n in items.values()) or 8
    sig, i, best = struct.pack("<4H", *(by[f"MOVE_{x}"] for x in ("CUT", "FLY", "SURF", "STRENGTH"))), -1, (0, {})
    while (i := d.find(sig, i + 1)) >= 0:
        base = i - 2 * tms
        if i & 1 or not r.refs.get(base):
            continue
        teach = [moves.get(u16(d, base + 2 * k)) for k in range(tms + hms)]
        n = (tms + hms + 31) // 32
        for t in r.refs:
            if t & 3 or t + count * 4 * n > r.n or any(d[t:t + 4 * n]):
                continue
            rows = [int.from_bytes(d[t + 4 * n * k:t + 4 * n * (k + 1)], "little") for k in range(1, 60)]
            if any(x >> tms + hms for x in rows) or not 5 < sum(x.bit_count() for x in rows) / 59 < 0.7 * (tms + hms):
                continue
            rows = [int.from_bytes(d[t + 4 * n * k:t + 4 * n * (k + 1)], "little") for k in range(count)]
            # what learns a move by level mostly learns it from the machine as well; count the pairs that a wrong table wouldn't have
            fits = yield_fit(r, rows, teach)
            if fits > best[0]:
                best = (fits, {k: {teach[b] for b in range(tms + hms) if x >> b & 1 and teach[b]} for k, x in enumerate(rows)})
    return best[1]


def yield_fit(r: _Rom, rows: list, teach: list) -> float:
    own = r.stab
    good = bad = 0
    for i, x in enumerate(rows):
        for b, m in enumerate(teach):
            if m in own.get(i, ()):
                good, bad = good + (x >> b & 1), bad + (not x >> b & 1)
    return good / max(1, good + bad) * (good >= 20)


def _party(d, entries, species: dict, moves: dict, items: dict) -> dict:
    """{flags: {"size", "iv", "level", "species", "item", "moves"}} from the teams themselves."""
    ends, by = sorted({p for _, _, p in entries}), defaultdict(list)
    after = dict(zip(ends, ends[1:]))
    for flags, n, p in entries:
        if p in after:
            by[flags].append((n, p, after[p] - p))
    out = {}
    for flags, rows in by.items():
        size = Counter(gap / n for n, _, gap in rows).most_common(1)[0][0]
        if size != int(size) or not 8 <= size <= 64 or flags & ~3:
            continue
        size = int(size)
        mons = [p + k * size for n, p, _ in rows for k in range(n)]
        col = {o: [u16(d, m + o) for m in mons] for o in range(0, size, 2)}
        near = lambda v, test: sum(map(test, v)) >= 0.985 * len(v)                                         # noqa: E731
        who = [o for o, v in col.items() if near(v, lambda x: x in species) and max(v) > 100]
        for s in who:
            level = [o for o in range(s - 2, -1, -2) if near(col[o], lambda x: 0 < x <= 100)]
            if not level or level[0] < 2 or not near(col[level[0] - 2], lambda x: x <= 255):
                continue
            one = {"size": size, "iv": level[0] - 2, "level": level[0], "species": s, "item": None, "moves": None}
            o = s + 2
            if flags & 2:
                one["item"], o = o, o + 2
            if flags & 1:
                one["moves"] = o
                o += 8
            if o <= size and (not flags & 2 or near(col[one["item"]], lambda x: not x or x in items)) and (
                    not flags & 1 or all(near(col[one["moves"] + k], lambda x: not x or x in moves) for k in (0, 2, 4, 6)) and near(col[one["moves"]], bool)):
                out[flags] = one
                break
    return out


def _trainers(r: _Rom, species, moves, items) -> tuple[int, int, list, dict]:
    """(where the table is, its length, [(id, place)], the teams' layout). There may be a long empty stretch in it."""
    d = r.d

    def entry(o):
        return o + 40 <= r.n and d[o] < 4 and 0 < d[o + 32] <= 6 and u32(d, o + 24) <= 1 and ptr(d, o + 36) is not None and d.find(b"\xff", o + 4, o + 16) >= 0
    best = (0, 0)
    for t in r.refs:
        if not t & 3 and entry(t + 40) and entry(t + 80) and entry(t + 40 * 30):
            n = sum(entry(t + 40 * k) for k in range(1, 300))
            best = max(best, (n, -t))
    if best[0] < 150:
        raise NotRead("the trainers could not be found")
    at, spots, gap, i = -best[1], [], 0, 0
    while at + 40 * (i + 1) <= r.n:
        o = at + 40 * i
        if entry(o):
            spots.append((i, o))
            gap = 0
        elif any(d[o:o + 40]) and i:
            gap += 1
            if gap > 3:
                break
        i += 1
        if i - (spots[-1][0] if spots else 0) > 8192:
            break
    ways = _party(d, [(d[o], d[o + 32], ptr(d, o + 36)) for _, o in spots], species, moves, items)
    if 0 not in ways or len({w["level"] for w in ways.values()}) != 1:
        raise NotRead("the trainers' teams could not be read")
    return at, spots[-1][0] + 1, spots, ways


# ------------------------------------------------------------------------------------------------------------- all of it

def read(d: bytes, rom, title: str, say=lambda s: None, tables: bool = False) -> Game:
    """tables: only who and what there is, no trainers; layout then says where each table stands"""
    own = d[0xA0:0xAC].split(b"\0")[0].decode("ascii", "ignore").strip()
    if own and not re.search(r"EMER|FIRE|LEAF|RUBY|SAPP", own):
        title = own.title()
    from .gen3 import _class_names, _places, _try
    r = _Rom(d)
    ref = r.ref
    say("moves")
    try:
        at = fr.anchor_move_names(rom)
    except RomError:
        raise NotRead("its moves couldn't be found")
    move_names = _list(d, at, fr.MOVE_NAME_LEN, 0)
    moves = name_things(ref, "moves", move_names)
    m_at, m_w, place, order, _ = _moves(r, move_names, at)
    types = [*TYPES3, "FAIRY"]
    effects = defaultdict(Counter)
    cell = lambda i, k: d[m_at + i * m_w + place[k]]                                                      # noqa: E731
    for i, c in moves.items():
        if c in ref.moves:
            effects[u16(d, m_at + i * m_w + place["effect"])][ref.moves[c][5]] += 1
    move_data = {}
    for i, c in moves.items():
        x, power = ref.moves.get(c), cell(i, "power")
        ty = types[cell(i, "type")] if cell(i, "type") < len(types) else "NORMAL"
        cat = "STATUS" if not power else order.get(cell(i, "split") & 3, "PHYSICAL") if order else "PHYSICAL"
        e = effects.get(u16(d, m_at + i * m_w + place["effect"]))
        move_data[c] = hm.Move(power=power, type=ty, category=cat, accuracy=cell(i, "accuracy") or 100, effect=x[5] if x else e.most_common(1)[0][0] if e else "OWN",
                               priority=(cell(i, "priority") ^ 128) - 128, hits=x[7] if x else 1, drawback=x[8] if x else False, recoil=x[9] if x else False)
    say("items")
    base, w, off = items_at = _names(r, KNOWN["items"], range(24, 61, 4))
    item_names = _list(d, base, w, off)
    items = name_things(ref, "items", item_names)
    base, w, off = _names(r, KNOWN["abilities"], (13, 17), at)
    ability_names = _list(d, base, w, off)
    abilities = name_things(ref, "abilities", ability_names)
    say("species")
    common = [n[0] for n in ref.species.values() if len(n[0]) > 5]
    base, w, off = names_at = _names(r, tuple(dict.fromkeys(common)), (11, 13), at)
    names = _list(d, base, w, off, most=(at - base) // w + 1 if base < at < base + 3000 * w else 2400, gap=60)
    s_at, s_w, s_off, known = _species(r, names, at)
    count = max(names) + 1
    lists = _levels(r, count, moves)
    stats = {i: list(d[s_at + i * s_w + s_off:][:6]) for i in names}
    names = {i: n for i, n in names.items() if all(stats[i]) and lists.get(i)}
    tys = {i: tuple(dict.fromkeys(types[x] if x < len(types) else "NORMAL" for x in d[s_at + i * s_w + s_off + 6:][:2])) for i in names}
    species = name_species(ref, {i: (n, stats[i], tys[i]) for i, n in names.items()})
    known = {i: k for i, k in known.items() if i in names}
    # the abilities: the bytes that hold what a known Pokemon has
    says = lambda k: sum(abilities.get(d[s_at + i * s_w + k]) in v[4] for i, v in known.items()) / len(known)       # noqa: E731
    slots = sorted(sorted(range(s_off + 8, s_w), key=says)[-3:])
    slots = [k for k in slots if says(k) > 0.25 or says(k) > 0.1 and says(k - 1) > 0.25]
    r.stab = {i: {moves[m] for lv, m in lists[i]} for i in names}
    taught = _try(_machines, r, count, moves, item_names, default={}) or {}
    evolutions = _try(_evolutions, r, count, species, known, at, default={}) or {}
    data = {}
    for i, c in species.items():
        s, o = stats[i], s_at + i * s_w
        tm = taught.get(i, set())
        data[c] = hm.Species(hp=s[0], atk=s[1], defence=s[2], spe=s[3], spa=s[4], spd=s[5], types=tys[i], level_up=[(lv, moves[m]) for lv, m in lists[i]], taught=tm, learnable=set(tm),
                             abilities=tuple(dict.fromkeys(abilities[d[o + k]] for k in slots if d[o + k] in abilities)), evolves=[(lv, species[to]) for lv, to in evolutions.get(i, ())],
                             rare=ref.species[c][3] if c in ref.species else False)
    world = hm.Data(data, move_data, {} if tables else _chart(r, types), {to: (n, lv) for n, sp in data.items() for lv, to in sp.evolves if to in data})
    for i, c in species.items():                         # legendaries of the game's own: strong, all but impossible to catch, no evolution
        sp = data[c]
        if c not in ref.species and sp.total >= 560 and d[s_at + i * s_w + s_off + 8] <= 5 and not sp.evolves and c not in world.pre:
            sp.rare = True
    if tables:
        shown = {c: names_[i] for table, names_ in ((species, names), (moves, move_names), (items, item_names), (abilities, ability_names)) for i, c in table.items()}
        return Game("gen3", title, world, species, moves, items, abilities, shown, [], {"names": names_at, "species": (s_at, s_w, s_off), "moves": (m_at, m_w, place), "items": items_at, "count": count})
    say("trainers")
    t_at, n, spots, ways = _trainers(r, species, moves, items)
    classes, fights, skipped = _class_names(d), [], Counter()
    for i, o in spots:
        way, team = ways.get(d[o]), ptr(d, o + 36)
        if not i:
            continue
        raw = [bytes(d[team + k * way["size"]:][:way["size"]]) for k in range(d[o + 32])] if way else []
        mons = []
        for b in raw:
            ms = [u16(b, way["moves"] + 2 * k) for k in range(4)] if way["moves"] is not None else []
            lv, sp, it = u16(b, way["level"]), u16(b, way["species"]), u16(b, way["item"]) if way["item"] is not None else 0
            if not 0 < lv <= 100 or sp not in species or any(x and x not in moves for x in ms):
                break
            iv = min(255, u16(b, way["iv"])) * 31 // 255
            m = Mon(species=species[sp], level=lv, moves=[moves[x] for x in ms if x], item=items.get(it), head=species[sp])
            m.own_item, m.ivs = bool(m.item), " / ".join(f"{iv} {s}" for s in ("HP", "Atk", "Def", "SpA", "SpD", "Spe"))
            m.chosen = bool(m.moves) and not set(m.moves) <= set(level_moves(world, m.species, lv))
            mons.append(m)
        if not mons or len(mons) < len(raw):
            skipped["unreadable"] += 1
            continue
        name = name_at(d, o + 4, 12) or ""
        fights.append(Fight(i, o, f"TRAINER_{i}_{plain(name)}", name, classes.get(d[o + 1], ""), team, mons, raw, double=bool(u32(d, o + 24)), flags=d[o]))
    if not fights:
        raise NotRead("no trainer could be read")
    shown = {c: names_[i] for table, names_ in ((species, names), (moves, move_names), (items, item_names), (abilities, ability_names)) for i, c in table.items()}
    game = Game("gen3", title, world, species, moves, items, abilities, shown, fights,
                {"first": t_at, "step": 40, "entries": n, "builds": False, "ways": ways, "mon": max(w["size"] for w in ways.values()), "species": len(species), "moves": len(moves),
                 "items": len(items), "abilities": len(abilities), "evolve": len(evolutions), "machines": len(taught), "slots": slots, "move": place}, skipped=skipped)
    say("maps")
    _try(_places, game, d, rom, species)
    return game
