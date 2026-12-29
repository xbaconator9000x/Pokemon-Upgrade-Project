"""Reads a Ruby, Sapphire, FireRed, LeafGreen or Emerald game or hack: the readers upc has for them, put into the team rules' terms."""

from __future__ import annotations

import json
import re
import struct
from collections import Counter

from .. import emerald, firered as fr, firered_data as fd, species_names
from .. import hard_moves as hm
from ..export_encounters import read_wild
from ..hard_teams import Mon, level_moves
from ..rom import Rom, RomError
from .common import DATA, NATURES, SPECIAL3, TYPES3, Fight, Game, NotRead, Reference, add_rom_places, name_at, name_species, name_things, ptr, u16, u32

TITLES = {"BPRE": "FireRed", "BPGE": "LeafGreen", "BPEE": "Emerald", "AXVE": "Ruby", "AXPE": "Sapphire"}


def _try(fn, *a, default=None):
    try:
        return fn(*a)
    except (RomError, IndexError, struct.error, KeyError, ValueError, TypeError):
        return default


def _table(rom, o, size, most):
    return read_rows(rom.data, o, size, most)


def read_rows(d, o, size, most, gap=12):
    out, bad = {}, 0
    for i in range(1, most):
        if o + (i + 1) * size > len(d):
            break
        n = name_at(d, o + i * size, size)
        if n:
            out[i], bad = n, 0
        else:
            bad += 1
            if bad > gap:
                break
    return out


def _chart(d, ref):
    """The type chart: attacker, defender, tenths; FE FE between the two halves, FF FF at the end. Else the newest one."""
    i = d.find(bytes([0, 5, 5, 0, 8, 5]))
    if i < 0:
        return dict(ref.chart)
    out, i = {}, max(0, i)
    for _ in range(400):
        a, b, x = d[i:i + 3]
        if a == 0xFF:
            break
        if a != 0xFE and a < 18 and b < 18:
            out[TYPES3[a], TYPES3[b]] = x / 10
        i += 3
    return {k: v for k, v in out.items() if v != 1}


def read(d: bytes, say=lambda s: None) -> Game:
    rom, ref = Rom(bytes(d)), Reference()
    built = rom.source_built
    if built:                                            # a game with a code of its own, compiled from the decompilation
        rom.game_code = {"Emerald": "BPEE", "FireRed": "BPRE"}[built]
    if rom.game_code not in TITLES:
        raise NotRead("it isn't a Ruby, Sapphire, FireRed, LeafGreen or Emerald game, or a hack of one")
    kanto = rom.is_firered_family
    say("moves")
    try:
        species_n = fr.species_count(rom)
        names_at, moves_at, move_names_at, stats_at = fr.anchor_species_names(rom), fr.anchor_moves(rom), fr.anchor_move_names(rom), fr.anchor_base_stats(rom)
        items_at = fr.anchor_items(rom)
    except RomError:
        if built:                                        # its makers changed the tables themselves
            from . import shape
            return shape.read(d, rom, f"{built} hack", say)
        raise NotRead("its Pokémon, moves and items aren't where they can be found")
    lists = _levels(d, rom, species_n)
    top = max([m for v in lists.values() for _, m in v if m < 1200], default=354)
    move_names = {i: n for i, n in read_rows(d, move_names_at, fr.MOVE_NAME_LEN, max(355, top + 1)).items()}
    moves = name_things(ref, "moves", move_names)
    # hacks with the later games' split of attacks into physical and special keep it in the entry's spare bytes
    known = [i for i, c in moves.items() if c in ref.moves and i < 355]
    split, order = None, {}
    for spare in (9, 10, 11):
        seen: dict = {}
        for i in known:
            seen.setdefault(d[moves_at + i * 12 + spare], Counter())[ref.moves[moves[i]][2]] += 1
        good = {v: c.most_common(1)[0][0] for v, c in seen.items()}
        if len(set(good.values())) == 3 and sum(c.most_common(1)[0][1] for c in seen.values()) > 0.9 * len(known):
            split, order = spare, good
            break
    types = {i: t for i, t in enumerate(TYPES3)}
    for i, c in moves.items():                                    # a Fairy type, where the hack added one
        if c in ref.moves and ref.moves[c][1] == "FAIRY" and d[moves_at + i * 12 + 2] not in types:
            types[d[moves_at + i * 12 + 2]] = "FAIRY"
    effects: dict = {}
    for i in known:
        effects.setdefault(d[moves_at + i * 12], Counter())[ref.moves[moves[i]][5]] += 1
    move_data = {}
    for i, c in moves.items():
        e = d[moves_at + i * 12:moves_at + i * 12 + 12]
        if len(e) < 12:
            continue
        ty, r = types.get(e[2], "NORMAL"), ref.moves.get(c)
        cat = "STATUS" if e[1] == 0 else order.get(e[split], "PHYSICAL") if split else "SPECIAL" if ty in SPECIAL3 else "PHYSICAL"
        eff = r[5] if r and (i >= 355 or e[0] in effects) else effects[e[0]].most_common(1)[0][0] if e[0] in effects else "OWN"
        move_data[c] = hm.Move(power=e[1], type=ty, category=cat, accuracy=e[3] or 100, effect=eff, priority=(e[7] ^ 128) - 128, hits=r[7] if r else 1,
                               drawback=r[8] if r else False, recoil=r[9] if r else False)
    say("items")
    item_names = {}
    for i in range(1, 1200):
        o = items_at + i * fr.ITEM_STRUCT
        if o + 44 > len(d) or i > 340 and u16(d, o + 14) not in (i, 0):
            break
        n = fr.long_name(rom, o) or name_at(d, o, 14)
        if n and u16(d, o + 14) == i:
            item_names[i] = n
    items = name_things(ref, "items", item_names)
    ab_at = _try(emerald.ability_name_table, rom)
    size = 13
    if ab_at and kanto:
        size = _try(fd.ability_name_size, rom, ab_at["offset"], default=13) or 13
    ability_names = read_rows(d, ab_at["offset"], size, 256) if ab_at else {}
    abilities = name_things(ref, "abilities", ability_names)
    say("species")
    names = {i: n for i, n in read_rows(d, names_at, fr.SPECIES_NAME_LEN, max(species_n, 412), gap=60).items() if lists.get(i)}
    stats = {i: list(d[stats_at + i * 28:stats_at + i * 28 + 6]) for i in names}
    tys = {i: tuple(dict.fromkeys(types.get(x, "NORMAL") for x in d[stats_at + i * 28 + 6:stats_at + i * 28 + 8])) for i in names}
    names = {i: n for i, n in names.items() if all(stats[i])}
    species = name_species(ref, {i: (n, stats[i], tys[i]) for i, n in names.items()})
    taught = _try(fd.read_tmhm_learnsets, rom, default={}) or {}
    tutors = (_try(fd.read_tutors, rom, default=None) or ([], {}))[1] if kanto else {}
    evolutions = _try(fd.read_evolutions, rom, default={}) or {}
    data = {}
    for i, c in species.items():
        s, o = stats[i], stats_at + i * 28
        tm = {moves[m] for m in taught.get(i, ()) if m in moves}
        evo = [(e["param"] if e["method"] in (4, 8, 9, 10, 11, 12, 13) and e["param"] <= 100 else 0, species[e["species"]]) for e in evolutions.get(i, ())
               if e["species"] in species and e["method"] < 200]
        ab = tuple(dict.fromkeys(abilities[a] for a in (d[o + 22], d[o + 23]) if a in abilities))
        data[c] = hm.Species(hp=s[0], atk=s[1], defence=s[2], spe=s[3], spa=s[4], spd=s[5], types=tys[i], level_up=[(lv, moves[m]) for lv, m in lists[i] if m in moves],
                             taught=tm, learnable=tm | {moves[m] for m in tutors.get(i, ()) if m in moves}, abilities=ab, evolves=evo, rare=ref.species[c][3] if c in ref.species else False)
    pre = {to: (n, lv) for n, sp in data.items() for lv, to in sp.evolves if to in data}
    world = hm.Data(data, move_data, _chart(d, ref), pre)
    say("trainers")
    fights, lay, skipped = _trainers(d, rom, species, moves, items, world, kanto)
    shown = {c: n for t, k in ((species, names), (moves, move_names), (items, item_names), (abilities, ability_names)) for x, c in t.items() for n in (k[x],)}
    title = TITLES[rom.game_code]
    game = Game("gen3", title if rom.known_name else f"{title} hack", world, species, moves, items, abilities, shown, fights,
                {**lay, "split": split, "species": len(species), "moves": len(moves)}, skipped=skipped)
    say("maps")
    _try(_places, game, d, rom, species)
    return game


def _levels(d, rom, n):
    lists = _try(fd.read_level_up, rom, n)
    if not lists:
        raise NotRead("the Pokémon's level-up moves could not be read")
    return lists


def _constants(rom, kanto):
    if rom.game_code in ("AXVE", "AXPE"):
        return {}
    f = json.loads((DATA / ("frlg_tables.json" if kanto else "emerald_names.json")).read_text())["trainers"]
    return {int(k): v for k, v in f.items()} if isinstance(f, dict) and all(str(k).isdigit() for k in f) else {v: k for k, v in f.items() if isinstance(v, int)}


def _trainers(d, rom, species, moves, items, world, kanto):
    try:
        at = fr.anchor_trainers(rom)
    except RomError:
        raise NotRead("the trainers could not be found")
    n, gap = 1, 0
    while at + (n + gap + 1) * 40 <= len(d) and gap < 4:           # a hack may have a longer table
        e = at + (n + gap) * 40
        if d[e] < 4 and 0 < u32(d, e + 32) <= 6 and u32(d, e + 24) <= 1 and ptr(d, e + 36) is not None:
            n, gap = n + gap + 1, 0
        else:
            gap += 1
    consts, classes = _constants(rom, kanto), _class_names(d)
    fights, skipped, builds = [], Counter(), False
    teams = fr.read_trainers(rom, n)
    for i, t in enumerate(teams):
        o = at + 40 * i
        party = t["party"]
        if not i or not party:
            continue
        if t["party_flags"] & ~3 or any(not 0 < m["level"] <= 100 or m["species"] not in species or any(x and x not in moves for x in m.get("moves", ())) for m in party):
            skipped["unreadable"] += 1
            continue
        size = 16 if t["party_flags"] & 1 else 8
        mons, raw = [], []
        for k, m in enumerate(party):
            c = species[m["species"]]
            ms = [moves[x] for x in m.get("moves", ()) if x]
            mon = Mon(species=c, level=m["level"], moves=ms, item=items.get(m.get("held_item", 0)), head=c)
            mon.own_item = bool(mon.item)
            iv = min(255, m["iv"]) * 31 // 255
            mon.ivs = " / ".join(f"{iv} {s}" for s in ("HP", "Atk", "Def", "SpA", "SpD", "Spe"))
            mon.chosen = bool(ms) and not set(ms) <= set(level_moves(world, c, mon.level))
            builds |= "build" in m or "nature" in m
            mons.append(mon)
            raw.append(bytes(d[t["party_offset"] + k * size:t["party_offset"] + (k + 1) * size]))
        name = name_at(d, o + 4, 12) or ""
        const = consts.get(i) or f"TRAINER_{i}_{re.sub(r'[^A-Z0-9]+', '_', name.upper()).strip('_')}"
        fights.append(Fight(i, o, const, name, classes.get(t["trainer_class"], ""), t["party_offset"], mons, raw, double=bool(t["double_battle"])))
    if not fights:
        raise NotRead("no trainer could be read")
    return fights, {"first": at, "step": 40, "entries": n, "builds": builds}, skipped


def _class_names(d):
    """gTrainerClassNames: 13 letters each."""
    from .. import text
    votes = Counter()
    for known in (("YOUNGSTER", "LASS", "SAILOR", "HIKER", "BEAUTY", "FISHERMAN", "LEADER", "CHAMPION", "SWIMMER♂", "PSYCHIC", "GENTLEMAN"),):
        for word in [w for k in known for w in (k, k.title())]:
            e, i = text.encode(word), 0
            while (i := d.find(e, i)) >= 0:
                votes[i // 1300, i % 13] += 1
                votes[i // 1300 + 1, i % 13] += 1
                i += 1
    for (block, off), n in votes.most_common(5):
        if n < 5:
            break
        spots = [p for p in range(block * 1300 - 1300, block * 1300 + 1300) if p > 0 and p % 13 == off and name_at(d, p, 13) and name_at(d, p + 13, 13) and name_at(d, p + 26, 13)]
        if not spots:
            continue
        p = spots[len(spots) // 2]
        while any(name_at(d, p - k * 13, 13) for k in (1, 2, 3)):
            p -= 13
        for k in range(-3, 7):
            w = struct.pack("<I", 0x08000000 + p - k * 13)
            i = d.find(w)
            while i >= 0 and i & 3:
                i = d.find(w, i + 1)
            if i >= 0:
                p -= k * 13
                break
        return {i: nm for i in range(255) if (nm := name_at(d, p + 13 * i, 13))}
    return {}


def _places(game, d, rom, species):
    from .expansion import _battles
    maps = fr.read_maps(rom)["maps"]
    game.heads = {(m["group"], m["num"]): m["header_offset"] for m in maps}
    ids, roads, at = {f.id: f.const for f in game.fights}, {}, {}
    for m in maps:
        me = m["group"], m["num"]
        r = roads.setdefault(me, {})
        for c in m.get("connections", ()):
            r[c["group"], c["map"]] = 1.0
        ev = m.get("events_offset")
        if ev is None:
            continue
        nobj, nwarp, objs, warps = d[ev], d[ev + 1], ptr(d, ev + 4), ptr(d, ev + 8)
        for k in range(nwarp if warps is not None and nwarp < 80 and warps + 8 * nwarp < len(d) else 0):
            r.setdefault((d[warps + 8 * k + 7], d[warps + 8 * k + 6]), 0.34)
        for k in range(nobj if objs is not None and nobj <= 64 and objs + 24 * nobj < len(d) else 0):
            for t in _battles(d, ptr(d, objs + 24 * k + 16), True):
                if t in ids:
                    at.setdefault(ids[t], set()).add(me)
    wild: dict = {}
    for e in _try(read_wild, rom, default=[]) or []:
        here = wild.setdefault((e["group"], e["num"]), {})
        for v in e.values():
            for mon in v["mons"] if isinstance(v, dict) else ():
                if mon["species"] in species and 0 < mon["max_level"] <= 100:
                    here[species[mon["species"]]] = min(mon["max_level"], here.get(species[mon["species"]], 101))
    add_rom_places(game, wild, roads, at)
    game.layout["maps"] = (len(maps), len(at), len(wild))
