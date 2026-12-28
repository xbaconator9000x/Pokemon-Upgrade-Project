"""Reads a game built on pokeemerald-expansion, from the ROM alone.

The engine's structs change from version to version and with the hack's settings, so nothing here goes by a version's layout. The ROM's
header says where the big tables are; inside them, the names and numbers everybody knows (Bulbasaur's stats, what Karate Chop does) show how
wide an entry is and where each value sits."""

from __future__ import annotations

import re
import struct
from collections import Counter

from .. import hard_moves as hm
from .. import text
from ..hard_teams import Mon, level_moves
from .switch import _loads
from .common import NATURES, Fight, Game, NotRead, Reference, add_rom_places, name_at, name_species, name_things, plain, ptr, u16, u32

SPECIES, ABILITY_NAMES, ITEMS, MOVES, MOVE_NAMES = 0x1BC, 0x1C0, 0x1C8, 0x1CC, 0x148
MON = {"nick": 0, "ev": 4, "iv": 8, "moves": 12, "species": 20, "item": 22, "ability": 24, "level": 26, "ball": 27, "friendship": 28, "nature": 29}


def version(d: bytes) -> str | None:
    i = d.find(b"RHHEXP", 0x100, 0x400)
    return ".".join(str(x) for x in d[i + 6:i + 9]) if i > 0 else None


def _finds(d, words, lo, hi):
    """Where each of these names starts, inline."""
    out = {}
    for w in words:
        e, at = text.encode(w), []
        i = d.find(e, lo, hi)
        while i >= 0 and len(at) < 40:
            at.append(i)
            i = d.find(e, i + 1, hi)
        out[w] = at
    return out


def table_of_names(d, base, probes, widest=420, most=1600):
    """(width of an entry, where the name is in it, whether that is a pointer) of the table at base."""
    hi = min(len(d), base + widest * most)
    words = [w for p in probes for w in ((p,) if p.isupper() else (p, p.upper()))]
    inline = _finds(d, words, base, hi)
    best = _spacing(base, inline)
    if best and best[0] >= 0.8 * len(probes):
        return best[1], best[2], False
    refs, whole = {}, _finds(d, words, 0, len(d))
    for w, at in whole.items():
        spots = []
        for a in at:
            p = struct.pack("<I", a + 0x08000000)
            i = d.find(p, base, hi)
            while i >= 0 and len(spots) < 40:
                if i % 4 == base % 4:
                    spots.append(i)
                i = d.find(p, i + 1, hi)
        refs[w] = spots
    far = _spacing(base, refs)
    if far and far[0] >= 4 and (not best or far[0] > best[0]):
        return far[1], far[2], True
    if best and best[0] >= 3:
        return best[1], best[2], False
    raise NotRead("names not found")


def _spacing(base, found):
    """The width and place that explain most of the finds."""
    votes, all_ = Counter(), sorted({p for at in found.values() for p in at})
    for i, a in enumerate(all_[:60]):
        for b in all_[i + 1:i + 6]:
            if b - a <= 420:
                votes[b - a] += 1
    best = None
    steps = {v // k for v, _ in votes.most_common(12) for k in range(1, 9) if v % k == 0}
    for step in sorted(x for x in steps if x >= 8):
        spots = Counter((p - base) % step for at in found.values() for p in at)
        off, _ = spots.most_common(1)[0]
        n = sum(any((p - base) % step == off for p in at) for at in found.values())
        key = (n, step, -off)
        if best is None or key > best[0]:
            best = (key, step, off)
    return (best[0][0], best[1], best[2]) if best else None


def read_names(d, base, step, off, far, most=2400, first=1):
    """id -> name; stops where the table runs out."""
    out, bad = {}, 0
    for i in range(first, most):
        o = base + i * step + off
        if o + 4 > len(d):
            break
        n = name_at(d, ptr(d, o) if far else o)
        if n:
            out[i], bad = n, 0
        else:
            bad += 1
            if bad > 40:
                break
    return out


def _bits(d, o, bit, width):
    v = int.from_bytes(d[o + bit // 8:o + bit // 8 + 4], "little")
    return v >> bit % 8 & (1 << width) - 1


def _where(d, base, step, known, width, aligned=1, limit=40, start=0):
    """The bit at which `width` bits agree with known {id: number} most often: (share, bit)."""
    best = (0.0, None)
    ids = list(known)
    for bit in range(start * 8, min(step, limit) * 8 - width + 1, aligned):
        hit = 0
        for n, i in enumerate(ids):
            hit += _bits(d, base + i * step, bit, width) == known[i]
            if n == 25 and hit < 9:
                break
        if hit / len(ids) > best[0]:
            best = (hit / len(ids), bit)
    return best


def _coded(d, base, step, known, width, limit=40, start=0, skip=()):
    """Like _where when the numbers behind the words are not known: (share, bit, {number: word})."""
    best = (0.0, None, {})
    ids, kinds = list(known), len(set(known.values()))
    for bit in range(start * 8, min(step, limit) * 8 - width + 1):
        if bit in skip:
            continue
        seen: dict = {}
        for i in ids:
            seen.setdefault(_bits(d, base + i * step, bit, width), Counter())[known[i]] += 1
        words = {v: c.most_common(1)[0][0] for v, c in seen.items()}
        if len(set(words.values())) < min(kinds, 0.7 * kinds + 1) or len(set(words.values())) < len(words) - 3:
            continue
        hit = sum(c.most_common(1)[0][1] for c in seen.values()) / len(ids)
        if hit > best[0] + 1e-9:
            best = (hit, bit, words)
    return best


def read_moves(d, ref, base, far_names):
    probes = ["Pound", "Karate Chop", "Fire Punch", "Scratch", "Surf", "Psychic", "Earthquake", "Toxic", "Flamethrower", "Thunderbolt"]
    if far_names is not None:                            # 1.7: the names have a table of their own
        nstep, noff, nfar = table_of_names(d, far_names, probes, 24)
        names = read_names(d, far_names, nstep, noff, nfar)
        step = None
    else:
        step, noff, nfar = table_of_names(d, base, probes, 80)
        names = read_names(d, base, step, noff, nfar)
    consts = name_things(ref, "moves", names)
    known = {i: c for i, c in consts.items() if c in ref.moves and i < 600}
    power = {i: ref.moves[c][3] for i, c in known.items() if ref.moves[c][3] > 1}
    if step is None:
        step = max(range(8, 48, 4), key=lambda s: _where(d, base, s, power, 8, limit=16)[0])
    share, at_power = max((_where(d, base, step, power, w) for w in (9, 8)), key=lambda x: x[0])
    if share < 0.6:
        raise NotRead("the moves could not be read")
    ts, at_type, types = _coded(d, base, step, {i: ref.moves[c][1] for i, c in known.items()}, 5)
    if ts < 0.8:
        ts, at_type, types = _coded(d, base, step, {i: ref.moves[c][1] for i, c in known.items()}, 8)
    if ts < 0.8:
        raise NotRead("the moves' types could not be read")
    cs, at_cat, cats = _coded(d, base, step, {i: ref.moves[c][2] for i, c in known.items()}, 2)
    es, at_eff, effects = _coded(d, base, step, {i: ref.moves[c][5] for i, c in known.items()}, 16, limit=12)
    wide = 9 if _where(d, base, step, power, 9, 1, 40)[0] >= share - 0.02 else 8
    out = {}
    for i, c in consts.items():
        o = base + i * step
        r = ref.moves.get(c)
        ty = types.get(_bits(d, o, at_type, 5), "NORMAL")
        p = _bits(d, o, at_power, wide)
        cat = cats.get(_bits(d, o, at_cat, 2)) if cs > 0.85 else r[2] if r else ("STATUS" if p == 0 else "PHYSICAL")
        eff = r[5] if r else effects.get(_bits(d, o, at_eff, 16), "OWN") if at_eff is not None else "OWN"
        out[c] = hm.Move(power=p, type=ty, category=cat or "STATUS", accuracy=r[4] if r else 100, effect=eff, priority=r[6] if r else 0,
                         hits=r[7] if r else 1, drawback=r[8] if r else False, recoil=r[9] if r else False)
    return names, consts, out, {"step": step, "power": (round(share, 2), at_power), "type": (round(ts, 2), at_type), "category": (round(cs, 2), at_cat)}


def _level_list(d, o, moves):
    """(level, move id) pairs; None when this is no such list."""
    out = []
    for k in range(120):
        m, lv = u16(d, o + 4 * k), u16(d, o + 4 * k + 2)
        if m == 0xFFFF or m == 0 and lv == 0xFFFF:
            return out
        if m not in moves or lv > 254 or out and lv and lv < out[-1][0] - 1:
            return None
        out.append((lv, m))
    return None


def _move_list(d, o, moves):
    out = []
    for k in range(700):
        m = u16(d, o + 2 * k)
        if m == 0xFFFF:
            return out
        if m not in moves:
            return None
        out.append(m)
    return None


def read_species(d, ref, base, moves, abilities):
    step, off, far = table_of_names(d, base, ["Bulbasaur", "Ivysaur", "Venusaur", "Charmander", "Pikachu", "Zubat", "Geodude", "Mewtwo", "Gyarados", "Mudkip", "Zigzagoon", "Rattata",
                                              "Eevee", "Rayquaza", "Abra", "Machop", "Gastly", "Poochyena"])
    names = read_names(d, base, step, off, far)
    stats = {i: list(d[base + i * step:base + i * step + 6]) for i in names}
    named = {i: ref.species[c[0]] for i, n in names.items() if (c := ref.const("species", n))}
    votes: dict = {}
    for i, r in named.items():
        if len(r[2]) == 1 and d[base + i * step + 6] == d[base + i * step + 7]:
            votes.setdefault(d[base + i * step + 6], Counter())[r[2][0]] += 1
    types = {v: c.most_common(1)[0][0] for v, c in votes.items()}
    if len(types) < 10:
        raise NotRead("the Pokémon's types could not be read")
    tys = {i: tuple(dict.fromkeys(types[x] for x in d[base + i * step + 6:base + i * step + 8] if x in types)) or ("NORMAL",) for i in names}
    consts = name_species(ref, {i: (n, stats[i], tys[i]) for i, n in names.items()})
    ids = [i for i in names if i < 300][:120]
    # abilities: three numbers in a row that are this species' abilities
    known = {i: set(ref.species[consts[i]][4]) for i in ids if consts[i] in ref.species}
    def fits(o):
        return sum(abilities.get(u16(d, base + i * step + o)) in a for i, a in known.items())
    ab_at = max(range(8, min(step, 64), 2), key=fits)
    if fits(ab_at) < 0.5 * len(known):
        raise NotRead("the Pokémon's abilities could not be read")
    # pointers: which one leads to level-up moves, which to taught moves, which to evolutions
    words = [o for o in range(8, step - 3, 4) if sum(ptr(d, base + i * step + o) is not None for i in ids) > 0.5 * len(ids)]
    def score(fn, o):
        n = 0
        for i in ids:
            p = ptr(d, base + i * step + o)
            r = fn(d, p, moves) if p is not None and p + 1500 < len(d) else None
            n += bool(r)
        return n / len(ids)
    level_at = max(words, key=lambda o: score(_level_list, o), default=None)
    if level_at is None or score(_level_list, level_at) < 0.7:
        raise NotRead("the Pokémon's level-up moves could not be read")
    lists = [o for o in words if o != level_at and score(_move_list, o) >= 0.6]
    taught_at = max(lists, key=lambda o: sum(len(_move_list(d, ptr(d, base + i * step + o), moves) or ()) for i in ids if ptr(d, base + i * step + o)), default=None)
    evo = _evolutions(d, ref, base, step, consts, [o for o in range(8, step - 3, 4) if o not in (level_at, taught_at)])
    out = {}
    for i, c in consts.items():
        o = base + i * step
        p, q = ptr(d, o + level_at), ptr(d, o + taught_at) if taught_at else None
        lv = (_level_list(d, p, moves) if p is not None and p + 1500 < len(d) else None) or []
        tm = {moves[m] for m in (_move_list(d, q, moves) if q is not None and q + 1500 < len(d) else None) or ()}
        s = stats[i]
        ab = tuple(dict.fromkeys(abilities[a] for k in range(3) if (a := u16(d, o + ab_at + 2 * k)) in abilities))
        out[c] = hm.Species(hp=s[0], atk=s[1], defence=s[2], spa=s[4], spd=s[5], spe=s[3], types=tys[i], level_up=[(l, moves[m]) for l, m in lv], taught=tm, learnable=tm,
                            abilities=ab, evolves=evo.get(i, []), rare=ref.species[c][3] if c in ref.species else False)
    return names, consts, out, {"step": step, "abilities": ab_at, "level_up": level_at, "taught": taught_at}


def _evolutions(d, ref, base, step, consts, words):
    """{id: [(level or 0, SPECIES_X)]}. Known pairs such as Bulbasaur 16 Ivysaur show which pointer it is, how wide an entry is, and the number for "by level"."""
    ids = {c: i for i, c in consts.items()}
    pairs = [(ids[c], lv, ids[to]) for c, r in ref.species.items() if c in ids for lv, to in r[5] if lv and to in ids][:60]
    best = (0, None, None, None)
    for o in words:
        for width in (6, 8, 12):
            how = Counter(u16(d, p) for i, lv, to in pairs if (p := ptr(d, base + i * step + o)) is not None and p + 200 < len(d) and u16(d, p + 2) == lv and u16(d, p + 4) == to)
            ends = sum(u16(d, p + width) == 0xFFFF or 0 < u16(d, p + width) < 80 for i, _, _ in pairs if (p := ptr(d, base + i * step + o)) is not None and p + 200 < len(d))
            if how and (n := how.most_common(1)[0])[1] * 1000 + ends > best[0]:
                best = (n[1] * 1000 + ends, o, width, n[0])
    if best[0] < 10000:
        return {}
    _, o, width, by_level = best
    out = {}
    for i in consts:
        p = ptr(d, base + i * step + o)
        for k in range(12 if p is not None else 0):
            q = p + k * width
            if q + width > len(d) or u16(d, q) == 0xFFFF or u16(d, q + 4) not in consts:
                break
            out.setdefault(i, []).append((u16(d, q + 2) if u16(d, q) == by_level and u16(d, q + 2) <= 100 else 0, consts[u16(d, q + 4)]))
    return out


# ------------------------------------------------------------------------------------------------------------ trainers

def _mon_ok(d, o, species, moves, items):
    lv = d[o + 26]
    return (0 < lv <= 100 and u16(d, o + 20) in species and u32(d, o + 8) < 1 << 30 and all(m == 0 or m in moves for m in (u16(d, o + 12 + 2 * k) for k in range(4)))
            and (u16(d, o + 22) == 0 or u16(d, o + 22) in items) and (d[o + 3] in (0, 8, 9)) and (d[o + 7] in (0, 8, 9)))


def _mon_blank(d, o, species, moves, items):
    """A Pokemon without a level, which somebody never filled in, or one above 100. It can't be used, but the table goes on behind it."""
    return not 0 < d[o + 26] <= 100 and _mon_ok(d[o:o + 26] + b"\1" + d[o + 27:o + 36], 0, species, moves, items)


def find_trainers(d, species, moves, items):
    """The table of trainers: entries of one width whose pointers all lead to Pokemon. Returns (first entry, width, place of the pointer, bytes a Pokemon takes)."""
    n = len(d) // 4
    words = memoryview(d)[:n * 4].cast("I")
    lo, hi = 0x08000200, 0x08000000 + len(d) - 256
    good: dict = {}

    def ok(v):
        if v not in good:
            good[v] = not v & 3 and _mon_ok(d, v - 0x08000000, species, moves, items)
        return good[v]

    def blank(v):
        return lo < v < hi and not v & 3 and _mon_blank(d, v - 0x08000000, species, moves, items)
    best, k, done = (0, None, None), 0, 0
    while k < n - 80:
        v = words[k]
        if lo < v < hi and k >= done and ok(v):
            here = (0, 0, 0)
            for w in range(8, 20):
                a, b, c = words[k + w], words[k + 2 * w], words[k + 3 * w]
                if a != v and lo < a < hi and lo < b < hi and lo < c < hi and ok(a) and ok(b) and ok(c):
                    run, miss, j = 4, 0, k + 4 * w
                    last = k + 3 * w
                    while j < n and miss < 60:
                        if lo < words[j] < hi and ok(words[j]):
                            run, miss, last = run + 1, 0, j
                        elif words[j] == 0 or blank(words[j]):
                            miss += 1
                        else:
                            break
                        j += w
                    here = max(here, (run, -w, last))
            if here[0] > best[0]:
                best = (here[0], k, -here[1])
            if here[0] > 40:
                done = here[2] + 1
        k += 1
    run, k, w = best
    if run < 8:
        raise NotRead("the trainers could not be found")
    for part in (2, 3):                                  # every second trainer fits too
        if w % part == 0 and w // part >= 8 and sum(lo < words[k + j * w + w // part] < hi and ok(words[k + j * w + w // part]) for j in range(1, 40)) >= 25:
            w //= part
            break
    return k * 4, w * 4, run


def read_trainers(d, ref, species, moves, items, abilities, data):
    at, step, run = find_trainers(d, species, moves, items)
    # where the pointer sits in an entry: after 4 bytes of AI flags, or 8
    first, back = at, at
    while (p := ptr(d, back - step)) and ((ok := _mon_ok(d, p, species, moves, items)) or _mon_blank(d, p, species, moves, items)):
        back -= step
        first = back if ok else first
    spots = []
    o, gap = first, 0
    while o + step < len(d) and gap < 1200:
        p = ptr(d, o)
        if p is not None and p + 256 < len(d) and not p & 3 and _mon_ok(d, p, species, moves, items):
            spots.append(o)
            gap = 0
        elif u32(d, o) == 0 or p is not None and p + 256 < len(d) and not p & 3 and _mon_blank(d, p, species, moves, items):
            gap += 1
        else:
            break
        o += step
    # how many Pokemon each has: the count that takes one team to the start of the next, where the teams lie one behind the other
    order = sorted({ptr(d, s) for s in spots})
    after = dict(zip(order, order[1:]))
    best = (0, None)
    for size in (32, 36, 28, 40):
        for b in range(8, step - 4):
            for shift, mask in ((0, 255), (5, 7)):
                hit = same = 0
                for s in spots[:400]:
                    p, n = ptr(d, s), d[s + b] >> shift & mask
                    if 0 < n <= 6 and p in after:
                        ends = p + n * size
                        hit += ends == after[p]
                        same += 1
                key = hit + 0.2 * same
                if key > best[0] and same > 0.5 * min(400, len(spots)):
                    best = (key, (size, b, shift, mask, hit))
    if best[1] is None or best[1][4] < 0.3 * min(400, len(spots)):
        raise NotRead("the trainers' teams could not be read")
    size, count_at, shift, mask, _ = best[1]
    # from 1.12 on the AI flags are 8 bytes, and the upper half is empty
    lead = 8 if sum(u32(d, s - 4) == 0 for s in spots[:300]) > 0.9 * len(spots[:300]) else 4
    # the name: the place that reads as a name nearly everywhere
    def names(o):
        return sum(bool(name_at(d, s + o, 12)) and (o == 0 or d[s + o - 1] in (0, 0xFF) or True) for s in spots[:300])
    name_at_ = max(range(12, step - lead - 8), key=lambda o: (names(o), len({name_at(d, s + o, 12) for s in spots[:300]}), -o))
    # an earlier start of the same text reads as a longer name: take the first of the run that is not preceded by letters
    while name_at_ > 12 and names(name_at_ - 1) >= 0.97 * names(name_at_) and sum(len(name_at(d, s + name_at_ - 1, 12) or "") > len(name_at(d, s + name_at_, 12) or "") for s in spots[:300]) > 0.9 * names(name_at_):
        name_at_ -= 1
    classes, class_at = _classes(d, spots, name_at_)
    rows = _rows(d, spots, step, name_at_)
    fights, skipped = [], Counter()
    pools = count_at + 1 if step >= 40 and mask == 255 else name_at_ + 11 if mask == 7 else None
    # the code points at entry 0, the empty one, which may or may not look like a trainer
    zero = next((k for k in (1, 0, 2, 3) if (w := d.find(struct.pack("<I", 0x08000000 + spots[0] - lead - k * step))) >= 0 and not w & 3), 1)
    # with a row for Easy in front, the code points at that one, and has the length of a row
    base = _easy(d, spots[0] - lead, step)
    if base is not None:
        zero = next((k for k in (1, 0, 2, 3) if _loaded(d, spots[0] - lead - k * step - base)), zero)
    # a few Hard teams behind the Normal ones are not a Hard mode: those stay the game's own, and it gets ours as well
    end, few = spots[-1] - lead + step, None
    if rows:
        first_id = (spots[0] - lead - base) // step - rows if base is not None else zero
        normal = [s for s in spots if (s - spots[0]) // step + first_id < rows]
        if len(spots) - len(normal) < 0.25 * len(normal):
            spots, rows, few = normal, None, rows
    for s in spots:
        idx = (s - spots[0]) // step + zero
        p, n = ptr(d, s), d[s + count_at] >> shift & mask
        if not 0 < n <= 6 or not all(_mon_ok(d, p + k * size, species, moves, items) for k in range(n)):
            skipped["unreadable"] += 1
            continue
        if pools and 0 < d[s + pools] <= 60 and d[s + pools] > n:
            skipped["picks from a pool"] += 1
            continue
        mons, raw = [], []
        for k in range(n):
            q = p + k * size
            c = species[u16(d, q + 20)]
            ms = [moves[m] for m in (u16(d, q + 12 + 2 * j) for j in range(4)) if m in moves]
            iv, ev = u32(d, q + 8), ptr(d, q + 4)
            ivs = [iv >> b & 31 for b in (0, 5, 10, 20, 25, 15)]
            m = Mon(species=c, level=d[q + 26], moves=ms, item=items.get(u16(d, q + 22)), ability=abilities.get(u16(d, q + 24)), head=c)
            m.own_item, m.own_ability = bool(m.item), bool(m.ability)
            m.ivs = " / ".join(f"{v} {x}" for v, x in zip(ivs, ("HP", "Atk", "Def", "SpA", "SpD", "Spe")))
            if ev is not None and sum(d[ev:ev + 6]) and sum(d[ev:ev + 6]) <= 510:
                m.evs, m.own_evs = dict(zip(("HP", "Atk", "Def", "SpA", "SpD", "Spe"), d[ev:ev + 6])), True
            nature = d[q + 29] & 31
            if 0 < nature < 25:
                m.nature, m.own_nature = NATURES[nature], True
            m.chosen = bool(ms) and not set(ms) <= set(level_moves(data, c, m.level))
            mons.append(m)
            raw.append(bytes(d[q:q + size]))
        name = name_at(d, s + name_at_, 12) or ""
        klass = classes.get(d[s + class_at], "") if class_at is not None else ""
        fights.append(Fight(idx, s, f"TRAINER_{idx}_{re.sub(r'[^A-Z0-9]+', '_', name.upper()).strip('_')}", name, klass, p, mons, raw,
                            double=bool(d[s + name_at_ + 11] & 3) if mask == 255 else bool(u16(d, s + count_at - 1) >> 7 & 3), smart=u32(d, s - lead) & 0x10000 > 0))
    return fights, {"first": spots[0], "step": step, "mon": size, "count": (count_at, shift, mask), "lead": lead, "name": name_at_, "class": class_at, "rows": rows, "entries": len(spots), "zero": spots[0] - lead - zero * step, "base": base, "end": end, "few": few}, skipped


def _loaded(d, v):
    """How many instructions load this number."""
    n, w, i = 0, struct.pack("<I", v), -1
    while (i := d.find(w, i + 1)) >= 0:
        n += not i & 3 and bool(_loads(d, i))
    return n


def _easy(d, first, step):
    """Where the table starts when an (all but) empty row for Easy stands before the first trainer: a whole number of entries back, and code loads it."""
    votes = Counter(v - 0x08000000 for v in memoryview(d)[:len(d) & ~3].cast("I") if 200 * step < first - v + 0x08000000 < 6000 * step and (first - v + 0x08000000) % step == 0)
    for at, n in votes.most_common(12):
        if n >= 3 and d.count(0, at, first) > 0.95 * (first - at) and _loaded(d, 0x08000000 + at) >= 3:
            return at
    return None


def _classes(d, spots, name_at_):
    """The class names, and which byte of a trainer picks one."""
    for words in (["YOUNGSTER", "LASS", "SAILOR", "HIKER", "BEAUTY", "FISHERMAN", "LEADER", "CHAMPION"], ["Youngster", "Lass", "Sailor", "Hiker", "Beauty", "Fisherman", "Leader", "Champion"]):
        found = _finds(d, words, 0, len(d))
        votes = Counter()
        flat = sorted((p, w) for w, at in found.items() for p in at)
        for i, (a, x) in enumerate(flat):
            for b, y in flat[i + 1:i + 5]:
                if x != y and b - a < 1600:
                    for step in (13, 14, 15, 16, 17, 18, 20):
                        votes[step, a % step] += (b - a) % step == 0
        for (step, off), n in votes.most_common(4):
            line = [p for p, _ in flat if p % step == off]
            if n < 4 or not line:
                continue
            p = line[len(line) // 2]
            while any(name_at(d, p - k * step, 14) for k in (1, 2, 3)):
                p -= step
            # the first class may not read as a name ({PKMN} TRAINER); the code points at where the table really starts
            for k in range(-3, 7):
                w, at = struct.pack("<I", 0x08000000 + p - k * step), 0
                at = d.find(w)
                while at >= 0 and at & 3:
                    at = d.find(w, at + 1)
                if at >= 0:
                    p -= k * step
                    break
            table = {i: nm for i in range(255) if (nm := name_at(d, p + i * step, 14))}
            if len(table) < 20:
                continue
            best = (0, None)
            for b in range(12, name_at_):
                used = {d[s + b] for s in spots}
                if len(used) >= 8 and all(x < len(table) + 3 for x in used):    # the class stands before the picture
                    best = (len(used), b)
                    break
            if best[1] is not None:
                # the table may start an entry or two before the first name that reads: line it up with trainers called by their class
                return table, best[1]
    return {}, None


def _rows(d, spots, step, name_at_):
    """How far apart the same trainer's Easy, Normal and Hard entries are, when the game has more than one."""
    names = {(s - spots[0]) // step: name_at(d, s + name_at_, 12) for s in spots}
    top = max(names)
    best = (0, None)
    for n in range(50, top):
        both = [i for i in names if i + n in names]
        kinds = len({names[i] for i in both})
        if kinds >= 20 and kinds > best[0] and sum(names[i] == names[i + n] for i in both) > 0.9 * len(both):
            best = (kinds, n)
    return best[1]


# -------------------------------------------------------------------------------------------------------------- places

def read_places(game, d, species):
    """Which Pokemon live where, and which trainers stand on the same map. Only a help: without it, new members come from the whole game."""
    ids = {f.id: f.const for f in game.fights}
    wild = _wild(d, species)
    if not wild:
        return
    maps = _maps(d, wild)
    if not maps:
        return
    game.heads = maps
    roads, at = {}, {}
    old = _old_battles(d, maps, ids)
    for m, h in maps.items():
        ev, con = ptr(d, h + 4), ptr(d, h + 12)
        r = roads.setdefault(m, {})
        if con is not None and 0 < u32(d, con) <= 16 and (q := ptr(d, con + 4)) is not None:
            for k in range(u32(d, con)):
                r[d[q + 12 * k + 8], d[q + 12 * k + 9]] = 1.0
        if ev is None:
            continue
        nobj, nwarp = d[ev], d[ev + 1]
        objs, warps = ptr(d, ev + 4), ptr(d, ev + 8)
        for k in range(nwarp if warps is not None and nwarp < 80 and warps + 8 * nwarp < len(d) else 0):
            q = warps + 8 * k
            r.setdefault((d[q + 7], d[q + 6]), 0.34)
        for k in range(nobj if objs is not None and nobj <= 64 and objs + 24 * nobj < len(d) else 0):
            s = ptr(d, objs + 24 * k + 16)
            for t in _battles(d, s, old):
                if t in ids:
                    at.setdefault(ids[t], set()).add(m)
    add_rom_places(game, wild, roads, at)
    game.layout["maps"] = (len(maps), len(at))


def _battles(d, s, old):
    if s is None:
        return
    end = min(s + 160, len(d) - 24)
    i = d.find(b"\x5c", s, end)
    while i >= 0:
        if old and d[i + 1] < 13 and ptr(d, i + 6) is not None and ptr(d, i + 10) is not None:
            yield u16(d, i + 2)
        elif not old and ptr(d, i + 5) is not None and ptr(d, i + 9) is not None:
            yield u16(d, i + 3)
        i = d.find(b"\x5c", i + 1, end)


def _old_battles(d, maps, ids):
    n = [0, 0]
    for h in maps.values():
        ev = ptr(d, h + 4)
        objs = ptr(d, ev + 4) if ev is not None else None
        for k in range(d[ev] if objs is not None and d[ev] <= 64 else 0):
            for old in (0, 1):
                n[old] += any(t in ids for t in _battles(d, ptr(d, objs + 24 * k + 16), bool(old)))
    return n[1] >= n[0]


def _wild(d, species):
    """{(group, number): {SPECIES_X: lowest level}} from the longest run of entries: group, number, two empty bytes, then 4 to 24 pointers."""
    n = len(d) // 4
    words = memoryview(d)[:n * 4].cast("I")
    lo, hi = 0x08000200, 0x08000000 + len(d)
    fine = bytearray(n)                                  # 1: empty, 2: a pointer, 4: could be a map's number
    for k, v in enumerate(words):
        fine[k] = (1 | 4 if v == 0 else 4) if v < 0x10000 else 2 if lo < v < hi else 0
    first = [m.start() for m in re.finditer(rb"[\x04\x05](?=[\x01\x02\x05]{4})", bytes(fine))]
    best = (0, None, None)
    for width in (5, 6, 21, 26):
        done, row = set(), bytes(fine)
        for k in first:
            if k in done:
                continue
            c, q = 0, k
            while q + width < n and row[q] & 4 and words[q] & 0xFF != 0xFF:
                rest = row[q + 1:q + width]
                if 0 in rest or 4 in rest or 2 not in rest:
                    break
                done.add(q)
                c, q = c + 1, q + width
            if c > max(7, best[0]) and q < n and words[q] & 0xFFFF == 0xFFFF and sum(bool(_wild_mons(d, ptr(d, 4 * (k + x)), species)) for x in range(1, width)):
                best = (c, 4 * k, 4 * width)
    c, o, width = best
    out: dict = {}
    for i in range(c):
        q = o + i * width
        here = out.setdefault((d[q], d[q + 1]), {})
        for k in range(1, width // 4):
            for s, lv in _wild_mons(d, ptr(d, q + 4 * k), species, (12, 5, 5, 10, 3)[(k - 1) % 5]):
                here[s] = min(lv, here.get(s, 101))
    return {k: v for k, v in out.items() if v}


def _wild_mons(d, info, species, n=3):
    p = ptr(d, info + 4) if info is not None and info + 8 < len(d) else None
    if p is None or p + 48 > len(d):
        return []
    out = []
    for k in range(n):
        lo, hi, s = d[p + 4 * k], d[p + 4 * k + 1], u16(d, p + 4 * k + 2)
        if not 0 < lo <= 100 or not hi <= 100 or s not in species:
            return out if k else []
        out.append((species[s], hi))
    return out


def _header(d, h):
    """A map header: layout, events, scripts and connections behind pointers, then small numbers."""
    if h is None or h & 3 or h + 28 > len(d):
        return False
    lay = ptr(d, h)
    if lay is None or lay + 24 > len(d) or not 0 < u32(d, lay) < 512 or not 0 < u32(d, lay + 4) < 512:
        return False
    return all(u32(d, h + 4 * k) == 0 or ptr(d, h + 4 * k) is not None for k in (1, 2, 3))


def _maps(d, wild):
    """{(group, number): header}. The table of groups is the run of pointers to arrays of map headers that has every map the wild Pokemon name."""
    need, groups = {}, max(g for g, _ in wild) + 1
    for g, m in wild:
        need[g] = max(m, need.get(g, 0))
    n = len(d) // 4
    words = memoryview(d)[:n * 4].cast("I")
    lo, hi = 0x08000200, 0x08000000 + len(d)
    head: dict = {}

    def is_head(v):
        if v not in head:
            head[v] = lo < v < hi and _header(d, v - 0x08000000)
        return head[v]
    arrays = {k for k in range(n) if lo < words[k] < hi and not words[k] & 3 and is_head(words[k])}
    base, tail, best = 0x08000000, sorted(wild), []
    busy = max(need, key=lambda g: sum(1 for x, _ in wild if x == g))
    for k in range(n - groups):
        v = words[k + busy]
        if v & 0xFF000003 == base and (v - base) // 4 in arrays:
            hit = sum(words[k + g] & 3 == 0 and lo < words[k + g] < hi and (words[k + g] - base) // 4 + m in arrays for g, m in tail)
            if hit > 0.6 * len(tail):
                best.append((hit, k))
    if not best:
        return {}
    k, out = max(best, key=lambda x: (x[0], -x[1]))[1], {}               # one group further on nearly everything fits as well: the first
    starts = sorted((words[k + g] - base) // 4 for g in range(groups) if lo < words[k + g] < hi)
    for g in range(groups):
        a = (words[k + g] - base) // 4
        end = next((s for s in starts if s > a), a + 256)
        for m in range(min(256, end - a)):
            if a + m in arrays:
                out[g, m] = words[a + m] - base
    return out


# --------------------------------------------------------------------------------------------------------------- whole

def read(d: bytes, say=lambda s: None) -> Game:
    ref, v = Reference(), version(d)
    if v is None:
        raise NotRead("no version of the expansion in the header")
    base = {k: ptr(d, o) for k, o in (("species", SPECIES), ("abilities", ABILITY_NAMES), ("items", ITEMS), ("moves", MOVES), ("move_names", MOVE_NAMES))}
    if None in (base["species"], base["items"], base["moves"]):
        raise NotRead("the header does not say where the Pokémon, moves and items are")
    say("moves")
    move_names, moves, move_data, lay_moves = read_moves(d, ref, base["moves"], base["move_names"])
    say("items")
    step, off, far = table_of_names(d, base["items"], ["Potion", "Antidote", "Oran Berry", "Leftovers", "Great Ball", "Sitrus Berry", "Rare Candy", "Fire Stone", "Lum Berry"], 100)
    item_names = read_names(d, base["items"], step, off, far)
    items = name_things(ref, "items", item_names)
    i = d.find(b"RHHEXP", 0x100, 0x400)
    ab = ptr(d, i + 0x10) if base["abilities"] is None else base["abilities"]
    if ab is None:
        raise NotRead("the header does not say where the abilities are")
    step, off, far = table_of_names(d, ab, ["Stench", "Drizzle", "Speed Boost", "Battle Armor", "Sturdy", "Damp", "Limber", "Static"], 48)
    ability_names = read_names(d, ab, step, off, far, most=700)
    abilities = name_things(ref, "abilities", ability_names)
    say("species")
    species_names, species, species_data, lay_species = read_species(d, ref, base["species"], moves, abilities)
    pre = {to: (name, lv) for name, sp in species_data.items() for lv, to in sp.evolves if to in species_data}
    data = hm.Data(species_data, move_data, dict(ref.chart), pre)
    say("trainers")
    fights, lay, skipped = read_trainers(d, ref, species, moves, items, abilities, data)
    names = {c: n for t, k in ((species, species_names), (moves, move_names), (items, item_names), (abilities, ability_names)) for x, c in t.items() for n in (k[x],)}
    game = Game("expansion", f"pokeemerald-expansion {v}", data, species, moves, items, abilities, names, fights, {**lay, "moves": lay_moves, "species": lay_species, "version": v}, skipped=skipped)
    say("maps")
    try:
        read_places(game, d, species)
    except (IndexError, struct.error):
        game.notes.append("maps not read")
    return game
