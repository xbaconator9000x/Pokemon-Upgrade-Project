"""The game data of an Emerald hack that is neither a map nor a script: wild Pokemon, Pokedex texts, names, trainer classes, starters, trades, places to
wake up, the region map and where a new game begins. Everything is compared with the clean ROM first; what is the same is not touched."""
from __future__ import annotations

import json
import re
import struct
from pathlib import Path

from . import text as textmod
from .emerald_base import NAMES, Ref, name
from .export_heal import read_after_groups
from .export_learnsets import _diff, _finish, tm_items
from .export_species import _blocks, _set, config_values
from .export_text import _table_text, text_field, title

KINDS = (("land_mons", 12), ("water_mons", 5), ("rock_smash_mons", 5), ("fishing_mons", 10))


def _text(rom, p: int | None) -> str | None:
    if p is None:
        return None
    end = rom.data.find(b"\xff", p, p + 600)
    return None if end < 0 else textmod.to_source(rom.data[p:end + 1])[0]


def _row(rom, at: int, size: int) -> str:
    return textmod.decode(rom.raw(at, size))


def _both(ref: Ref, symbol: str, stride: int, count: int | None = None):
    """(index, bytes of the original, bytes of the hack, where in the original, where in the hack) of the rows of a table that differ."""
    a, b = ref.at[symbol], ref.symbol(symbol)
    for i in range(ref.size(a) // stride if count is None else min(count, ref.size(a) // stride) if ref.full else count):
        yield i, a + i * stride, b + i * stride


# ---- wild Pokemon ------------------------------------------------------------------------------------------------------------------------------
def _wild(rom, o: int) -> list[dict]:
    out = []
    while rom.u8(o) != 0xFF and len(out) < 600:
        e = {"map": (rom.u8(o), rom.u8(o + 1))}
        for k, (kind, n) in enumerate(KINDS):
            info = rom.ptr_at(o + 4 + 4 * k)
            mons = rom.ptr_at(info + 4) if info is not None else None
            if mons is not None:
                e[kind] = {"rate": rom.u8(info), "mons": [(rom.u8(mons + 4 * i), rom.u8(mons + 4 * i + 1), rom.u16(mons + 4 * i + 2)) for i in range(n)]}
        out.append(e)
        o += 20
    return out


def encounters(ref: Ref, tree: Path, species, map_name, dry: bool = False) -> dict:
    rep: dict = {"unmapped": []}
    now, was = _wild(ref.hack, ref.symbol("gWildMonHeaders")), [] if ref.full else _wild(ref.base, ref.at["gWildMonHeaders"])
    f = tree / "src/data/wild_encounters.json"
    data = json.loads(f.read_text())
    group = next(g for g in data["wild_encounter_groups"] if g.get("for_maps"))
    turn = lambda rows: {id(e): (e["map"], sum(x["map"] == e["map"] for x in rows[:i])) for i, e in enumerate(rows)}   # a map can have several (Altering Cave)
    a, b = turn(now), turn(was)
    old = {b[id(e)]: e for e in was}
    mine: dict[str, list] = {}
    for e in group["encounters"]:
        mine.setdefault(e["map"], []).append(e)
    changed = False
    if ref.full:                                                    # what only the other game has goes
        here: dict[str, int] = {}
        for e in now:
            if const := map_name(*e["map"]):
                here[const] = here.get(const, 0) + 1
        ours = {map_name(g, n) for g in range(64) for n in range(128)}
        for const, rows in mine.items():
            for e in rows[here.get(const, 0):] if const in ours else []:
                group["encounters"].remove(e)
            mine[const] = rows[:here.get(const, 0)] if const in ours else rows
    for e in now:
        key = a[id(e)]
        before = old.get(key)
        if before == e:
            continue
        const = map_name(*e["map"])
        if not const:
            rep["unmapped"].append(f"map {e['map']}")
            continue
        have = mine.setdefault(const, [])
        while len(have) <= key[1]:
            have.append({"map": const, "base_label": "gUpc" + const[4:].title().replace("_", "") + (str(key[1]) if key[1] else "")})
            group["encounters"].append(have[-1])
        entry = have[key[1]]
        for kind, _ in KINDS:
            if before and before.get(kind) == e.get(kind):
                continue
            _diff(rep, kind, const)
            changed = True
            if kind not in e:
                entry.pop(kind, None)
                continue
            mons, stock = [], (entry.get(kind) or {}).get("mons") or []
            for i, (lo, hi, s) in enumerate(e[kind]["mons"]):
                n = species(s)
                if n is None:
                    rep["unmapped"].append(f"{const}: species {s}")
                    n = stock[i]["species"] if i < len(stock) else "SPECIES_ZIGZAGOON"
                mons.append({"min_level": min(lo, hi), "max_level": max(lo, hi), "species": n})
            entry[kind] = {"encounter_rate": e[kind]["rate"], "mons": mons}
    for key, e in old.items():
        if key not in a.values() and (const := map_name(*e["map"])) and key[1] < len(mine.get(const, [])):
            _diff(rep, "removed", const)
            group["encounters"].remove(mine[const][key[1]])
            changed = True
    if changed and not dry:
        f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return _finish(rep)


# ---- names and descriptions --------------------------------------------------------------------------------------------------------------------
def species_text(ref: Ref, tree: Path, species, dry: bool = False) -> dict:
    rep: dict = {}
    names, dex = {}, {}
    for i, a, b in _both(ref, "gSpeciesNames", 11):
        if i and ((x := _row(ref.hack, b, 11)) != _row(ref.base, a, 11) or ref.faithful and not x.startswith("?")) and (n := species(i)):
            names[n] = x
    two = 4 if ref.full else 0                                      # Ruby's entries have a second page
    def entry(rom, o):
        said = _text(rom, rom.ptr_at(o + 16))
        if two and said and (more := _text(rom, rom.ptr_at(o + 20))):
            said = said.removesuffix("$") + "\\n" + more
        return {"category": _row(rom, o, 12), "height": rom.u16(o + 12), "weight": rom.u16(o + 14), "description": said, "pokemonScale": rom.u16(o + two + 22),
                "pokemonOffset": rom.s16(o + two + 24), "trainerScale": rom.u16(o + two + 26), "trainerOffset": rom.s16(o + two + 28)}
    size = 32 + two
    old_nat, new_nat = ref.at["sSpeciesToNationalPokedexNum"], ref.symbol("sSpeciesToNationalPokedexNum")
    da, db = ref.at["gPokedexEntries"], ref.symbol("gPokedexEntries")
    for s in range(1, 412):
        k0, k1 = ref.base.u16(old_nat + 2 * (s - 1)), ref.hack.u16(new_nat + 2 * (s - 1))
        n = species(s)
        if not n or not 0 < k0 < 387 or not 0 < k1 < 1200 or db + size * k1 + size > ref.hack.size:
            continue
        x, y = entry(ref.base, da + size * k0), entry(ref.hack, db + size * k1)
        if d := {k: v for k, v in y.items() if (v != x[k] or ref.faithful) and v is not None}:
            dex[n] = d
    if not names and not dex:
        return _finish(rep)
    env = config_values(tree)
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        t, out, pos = f.read_text(), [], 0
        for n, a, b in _blocks(t, "SPECIES_"):
            if n not in names and n not in dex:
                continue
            body, d = t[a:b], dex.get(n, {})
            if n in names:
                body = text_field(body, "speciesName", "_", title(names[n]), rep, n, dry, False)
            if "category" in d:
                body = text_field(body, "categoryName", "_", title(d["category"]), rep, n, dry, False)
            if "description" in d:
                body = text_field(body, "description", "COMPOUND_STRING", d["description"], rep, n, dry, True)
            for k in ("height", "weight", "pokemonScale", "pokemonOffset", "trainerScale", "trainerOffset"):
                if k in d:
                    body = _set(body, k, str(d[k]), rep, "species", n, d[k], env, dry)
            out.append(t[pos:a] + body)
            pos = b
        out.append(t[pos:])
        if not dry and "".join(out) != t:
            f.write_text("".join(out))
    return _finish(rep)


def moves_text(ref: Ref, tree: Path, move, dry: bool = False) -> dict:
    rep, rows = {}, {}
    da, db = ref.at["gMoveDescriptionPointers"], ref.symbol("gMoveDescriptionPointers")
    for i, a, b in _both(ref, "gMoveNames", 13, 355):
        if not i or not (n := move(i)):
            continue
        x, y = _row(ref.base, a, 13), _row(ref.hack, b, 13)
        p, q = _text(ref.base, ref.base.ptr_at(da + 4 * (i - 1))), _text(ref.hack, ref.hack.ptr_at(db + 4 * (i - 1)))
        if ref.faithful or x != y or q is not None and p != q:
            rows[n] = (y if ref.faithful or x != y else None, q if ref.faithful or p != q else None)
    if rows:
        _table_text(ref.hack, tree, "moves.h", "MOVE_", tree / "src/data/moves_info.h", rows, rep, dry, "COMPOUND_STRING")
    return _finish(rep)


def items_text(ref: Ref, tree: Path, item, dry: bool = False) -> dict:
    rep, rows, tms = {}, {}, tm_items(tree)
    for i, a, b in _both(ref, "gItems", 44, 377):
        x, y = _row(ref.base, a, 14), _row(ref.hack, b, 14)
        p, q = _text(ref.base, ref.base.ptr_at(a + 20)), _text(ref.hack, ref.hack.ptr_at(b + 20))
        if not i or not ref.faithful and x == y and p == q or y.startswith("?"):
            continue
        if not (n := item(i)):
            continue
        tm = tms.get(n) or (n if n.startswith(("ITEM_TM", "ITEM_HM")) else None)
        rows[tm or n] = (y if (ref.faithful or x != y) and not tm else None, q if ref.faithful or p != q else None)
    if rows:
        _table_text(ref.hack, tree, "items.h", "ITEM_", tree / "src/data/items.h", rows, rep, dry, "ITEM_NAME")
    return _finish(rep)


def abilities_text(ref: Ref, tree: Path, dry: bool = False) -> dict:
    rep, rows = {}, {}
    da, db = ref.at["gAbilityDescriptionPointers"], ref.symbol("gAbilityDescriptionPointers")
    for i, a, b in _both(ref, "gAbilityNames", 13, 78):
        x, y = _row(ref.base, a, 13), _row(ref.hack, b, 13)
        p, q = _text(ref.base, ref.base.ptr_at(da + 4 * i)), _text(ref.hack, ref.hack.ptr_at(db + 4 * i))
        if i and (n := name("abilities", i)) and (ref.faithful or x != y or q is not None and p != q):
            rows[n] = (y if ref.faithful or x != y else None, q if ref.faithful or p != q else None)
    if rows:
        _table_text(ref.hack, tree, "abilities.h", "ABILITY_", tree / "src/data/abilities.h", rows, rep, dry, "_")
    return _finish(rep)


def classes(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """Trainer class names and what they pay."""
    rep: dict = {}
    f = tree / "src/battle_main.c"
    t = new = f.read_text()
    def money(rom, o):
        out = {}
        while rom.u8(o) != 0xFF and len(out) < 120:
            out[rom.u8(o)] = rom.u8(o + 1)
            o += 4
        return out
    pays0, pays1 = money(ref.base, ref.at["gTrainerMoneyTable"]), money(ref.hack, ref.symbol("gTrainerMoneyTable"))
    done: set[str] = set()
    for i, a, b in _both(ref, "gTrainerClassNames", 13, 66):
        n = name("class", i)
        x, y = ref.base.raw(a, 13).split(b"\xff")[0], ref.hack.raw(b, 13).split(b"\xff")[0]
        m = n and re.search(r"\[" + n + r"\]\s*=\s*\{\s*_\(\"([^\"]*)\"\)(?:,\s*(\d+))?", new)
        if not m or n in done or not ref.full and x == y and pays0.get(i) == pays1.get(i):
            continue
        done.add(n)
        said = textmod.to_source(y + b"\xff")[0] if x != y or ref.full else m[1]
        pay = str(pays1[i]) if (ref.full or pays0.get(i) != pays1.get(i)) and i in pays1 else m[2]
        if (said, pay) != (m[1], m[2]):
            _diff(rep, "class", n)
            new = new[:m.start()] + f'[{n}] = {{ _("{said}")' + (f", {pay}" if pay else "") + new[m.end():]
    if new != t and not dry:
        f.write_text(new)
    return _finish(rep)


# ---- places ------------------------------------------------------------------------------------------------------------------------------------
def region_map(ref: Ref, tree: Path, dry: bool = False) -> dict:
    """What the places are called, where they lie on the region map and which square is which place."""
    rep: dict = {}
    f = tree / "src/data/region_map/region_map_sections.json"
    data = json.loads(f.read_text())
    by_id = {e["id"]: e for e in data["map_sections"]}
    done: set[str] = set()
    for i, a, b in _both(ref, "gRegionMapEntries", 8, 213):
        n = name("mapsec", i)
        x, y = tuple(ref.base.raw(a, 4)), tuple(ref.hack.raw(b, 4))
        s, t = _text(ref.base, ref.base.ptr_at(a + 4)), _text(ref.hack, ref.hack.ptr_at(b + 4))
        e = by_id.get(n)
        if not e or not ref.full and (x, s) == (y, t) or n in done:
            continue
        done.add(n)
        _diff(rep, "place", n)
        if x != y or ref.full:
            e.update(dict(zip(("x", "y", "width", "height"), y)))
        if t is not None and (s != t or ref.full):
            e["name"] = t
    if rep.get("differences") and not dry:
        f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    if ref.full or not ref.same("sRegionMap_MapSectionLayout"):
        at = ref.symbol("sRegionMap_MapSectionLayout")
        rows = [[name("mapsec", v) or "MAPSEC_NONE" for v in ref.hack.raw(at + 28 * y, 28)] for y in range(15)]
        g = tree / "src/data/region_map/region_map_layout.h"
        t = g.read_text()
        body = "".join("    {" + ", ".join(r) + "},\n" for r in rows)
        new = re.sub(r"(sRegionMap_MapSectionLayout\[MAP_HEIGHT\]\[MAP_WIDTH\] = \{\n).*?(\};)", lambda m: m[1] + body + m[2], t, count=1, flags=re.S)
        if new != t:
            _diff(rep, "layout", "region map")
            if not dry:
                g.write_text(new)
    return _finish(rep)


def heal_locations(ref: Ref, tree: Path, map_name, dry: bool = False) -> dict:
    rep: dict = {}
    if not dry:
        read_after_groups(tree)
    f = tree / "src/data/heal_locations.json"
    data = json.loads(f.read_text())
    by_id = {e["id"]: e for e in data["heal_locations"]}
    for i, a, b in _both(ref, "sHealLocations", 8, 22):
        n = name("heal", i + 1)
        if not ref.full and ref.base.raw(a, 8) == ref.hack.raw(b, 8) or n not in by_id:
            continue
        const = map_name(ref.hack.u8(b), ref.hack.u8(b + 1))
        if const:
            _diff(rep, "heal_location", n)
            by_id[n].update({"map": const, "x": ref.hack.s16(b + 2), "y": ref.hack.s16(b + 4)})
    if rep.get("differences") and not dry:
        f.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return _finish(rep)


# ---- the beginning -----------------------------------------------------------------------------------------------------------------------------
def _arguments(rom, at: int, size: int) -> list[int] | None:
    """What a small Thumb routine has in r0 to r3 (and on the stack) at its first call."""
    r, stack, o, lit = [0] * 16, 0, at, lambda o, v: rom.u32(((o + 4) & ~3) + 4 * (v & 0xFF))
    while o < at + size - 1:
        v = rom.u16(o)
        op = v >> 11
        if op == 0b00100:
            r[v >> 8 & 7] = v & 0xFF
        elif op == 0b01001:
            r[v >> 8 & 7] = lit(o, v)
        elif op == 0b00110:
            r[v >> 8 & 7] += v & 0xFF
        elif op == 0b00111:
            r[v >> 8 & 7] -= v & 0xFF
        elif op == 0:
            r[v & 7] = r[v >> 3 & 7] << (v >> 6 & 31)
        elif op == 1:
            r[v & 7] = (r[v >> 3 & 7] & 0xFFFFFFFF) >> (v >> 6 & 31 or 32)
        elif op == 2:
            x = r[v >> 3 & 7] & 0xFFFFFFFF
            r[v & 7] = (x - (1 << 32) if x >> 31 else x) >> (v >> 6 & 31 or 32)
        elif v >> 6 == 0b0100001001:
            r[v & 7] = -r[v >> 3 & 7]
        elif v >> 9 == 0b0001110:
            r[v & 7] = r[v >> 3 & 7] + (v >> 6 & 7)
        elif op == 0b10010:
            stack = r[v >> 8 & 7] if v & 0xFF == 0 else stack
        elif op == 0b11110:
            return [*r[:4], stack]
        elif v >> 8 not in (0xB5, 0xB0) and not v >> 8 == 0x46:
            return None
        o += 2
    return None


def beginning(ref: Ref, tree: Path, map_name, species, dry: bool = False) -> dict:
    """Where a new game starts, with which money, and which three Pokemon Professor Birch has."""
    rep: dict = {}
    w = ref.at["WarpToTruck"]
    f = tree / "src/new_game.c"
    t = new = f.read_text()
    if ref.base.raw(w, ref.size(w)) != ref.hack.raw(w, ref.size(w)):
        a = _arguments(ref.hack, w, ref.size(w))
        const = a and map_name(a[0] & 0xFF, a[1] & 0xFF)
        if const:
            s = lambda v: (v & 0xFFFF) - (0x10000 if v & 0x8000 else 0)
            wid = "WARP_ID_NONE" if a[2] & 0xFF == 0xFF else str(a[2] & 0xFF)
            new = re.sub(r"SetWarpDestination\(MAP_GROUP\(MAP_INSIDE_OF_TRUCK\), MAP_NUM\(MAP_INSIDE_OF_TRUCK\), WARP_ID_NONE, -1, -1\)",
                         f"SetWarpDestination(MAP_GROUP({const}), MAP_NUM({const}), {wid}, {s(a[3])}, {s(a[4])})", new)
            _diff(rep, "start", f"{const} ({s(a[3])}, {s(a[4])})")
        else:
            rep["unmapped"] = ["the start of a new game goes through the hack's own routine"]
    n0 = ref.at["NewGameInitData"]
    size = ref.size(n0)
    def money(rom):                                                 # ldr r1, =3000 just before the call of SetMoney
        if ref.full:                                                # Ruby writes it by itself
            at = next((o for o in range(n0 & ~3, n0 + size, 4) if ref.base.u32(o) == 3000), None)
            return rom.u32(at) if at else None
        d, target = rom.raw(n0, size), ref.at["SetMoney"]
        for o in range(0, size - 4, 2):
            hi, lo = struct.unpack_from("<HH", d, o)
            if hi >> 11 == 30 and lo >> 11 == 31:
                off = (hi & 0x7FF) << 12 | (lo & 0x7FF) << 1
                if n0 + o + 4 + (off - (1 << 23) if off >> 22 else off) == target:
                    for k in range(o - 2, max(0, o - 16), -2):
                        v = struct.unpack_from("<H", d, k)[0]
                        if v >> 8 == 0x49:
                            return rom.u32(((n0 + k + 4) & ~3) + 4 * (v & 0xFF))
                        if v >> 8 == 0x21:
                            more = struct.unpack_from("<H", d, k + 2)[0]
                            return (v & 0xFF) << (more >> 6 & 31) if more >> 11 == 0 and more & 63 == 0o11 else v & 0xFF
        return None
    m0, m1 = money(ref.base), money(ref.hack)
    if m1 is not None and m0 is not None and m0 != m1:
        new = new.replace("SetMoney(&gSaveBlock1Ptr->money, 3000);", f"SetMoney(&gSaveBlock1Ptr->money, {m1});")
        _diff(rep, "money", str(m1))
    if new != t and not dry:
        f.write_text(new)
    c = ref.at["CB2_NewGame"]                                      # what plays while the first map comes up: the ride in the truck, unless the hack named another
    for o in range(c, c + ref.size(c) - 3, 2):
        if ref.base.u32(o) == 0x08000001 + ref.at["ExecuteTruckSequence"] and not o & 3 and ref.hack.u32(o) != ref.base.u32(o):
            to = next((n for n in ref.names.get((ref.hack.u32(o) & ~1) - 0x08000000, []) if n.startswith("FieldCB_")), None) if ref.hack.u32(o) >> 24 == 8 else None
            g = tree / "src/overworld.c"
            t = g.read_text()
            if to and re.search(rf"\b{to}\b", t + (tree / "include/field_screen_effect.h").read_text()):
                _diff(rep, "start", f"no ride in the truck ({to})")
                if not dry:
                    g.write_text(t.replace("        gFieldCallback = ExecuteTruckSequence;", f"        gFieldCallback = {to};", 1))
            else:
                rep.setdefault("unmapped", []).append("a new game begins with a scene of the hack's own code")
    a, b = ref.at["sStarterMon"], ref.symbol("sStarterMon")
    if ref.base.raw(a, 6) != ref.hack.raw(b, 6):
        three = [species(ref.hack.u16(b + 2 * i)) for i in range(3)]
        g = tree / "src/starter_choose.c"
        t = new = g.read_text()
        for macro, s in zip(("GRASS_STARTER", "FIRE_STARTER", "WATER_STARTER"), three):
            if s:
                new = re.sub(r"(#define " + macro + r"\s+\(IS_FRLG \? \w+\s*: )\w+\)", lambda m: m[1] + s + ")", new)
        if new != t:
            _diff(rep, "starters", ", ".join(map(str, three)))
            if not dry:
                g.write_text(new)
    return _finish(rep)


TRADES = ("INGAME_TRADE_SEEDOT", "INGAME_TRADE_PLUSLE", "INGAME_TRADE_HORSEA", "INGAME_TRADE_MEOWTH")


def trades(ref: Ref, tree: Path, species, item, dry: bool = False) -> dict:
    rep: dict = {}
    f = tree / "src/data/trade.h"
    t = new = f.read_text()
    def read(rom, o):
        return {"nickname": f'_("{textmod.to_source(rom.raw(o, 11).split(bytes([255]))[0] + bytes([255]))[0]}")', "species": species(rom.u16(o + 12)), "ivs": "{" + ", ".join(map(str, rom.raw(o + 14, 6))) + "}",
                "abilityNum": str(rom.u8(o + 20)), "otId": str(rom.u32(o + 24)), "conditions": "{" + ", ".join(map(str, rom.raw(o + 28, 5))) + "}", "personality": hex(rom.u32(o + 36)),
                "heldItem": item(rom.u16(o + 40)) or "ITEM_NONE", "otName": f'_("{textmod.to_source(rom.raw(o + 43, 11).split(bytes([255]))[0] + bytes([255]))[0]}")', "sheen": str(rom.u8(o + 55)), "requestedSpecies": species(rom.u16(o + 56))}
    for i, a, b in _both(ref, "sIngameTrades", 60, 4):
        x, y = read(ref.base, a), read(ref.hack, b)
        m = re.search(r"\[" + TRADES[i] + r"\]\s*=\s*\{.*?\n    \}", new, re.S)
        if x == y and not ref.full or not m:
            continue
        body = m[0]
        for k, v in y.items():
            if (v != x[k] or ref.full) and v is not None:
                body = re.sub(rf"(\.{k} = )[^\n]*?(,?)$", lambda z: z[1] + v + z[2], body, count=1, flags=re.M)
        if body != m[0]:
            _diff(rep, "trade", TRADES[i])
            new = new.replace(m[0], body)
    if new != t and not dry:
        f.write_text(new)
    return _finish(rep)


# ---- moves of the tutors -----------------------------------------------------------------------------------------------------------------------
def tutors(ref: Ref, which: str) -> tuple[list[int], dict[int, list[int]]]:
    """(the 30 moves, species -> what it can learn) of the hack ("hack") or the original ("base"), as firered_data.read_tutors gives FireRed's."""
    rom, at = (ref.hack, ref.symbol) if which == "hack" else (ref.base, ref.at.__getitem__)
    m, l = at("gTutorMoves"), at("sTutorLearnsets")
    moves = [rom.u16(m + 2 * i) for i in range(30)]
    return moves, {s: [moves[i] for i in range(30) if rom.u32(l + 4 * s) >> i & 1] for s in range(1, 412)}


NOT_CARRIED = {"gBattleFrontierMons": "the Battle Frontier's Pokemon", "gBattleFrontierTrainers": "the Battle Frontier's trainers", "gContestMoves": "contest moves", "gBerries": "the berries",
               "gDecorations": "decorations", "gRematchTable": "who can be fought again, and with which team", "sMatchCallTrainers": "match call", "sPickupItems": "what Pickup finds",
               "sLotteryPrizes": "the lottery's prizes", "gBattleAnims_Moves": "move animations", "gBattleScriptsForMoveEffects": "battle scripts of moves", "gExperienceTables": "how fast Pokemon grow",
               "gNatureStatTable": "what natures do", "gFieldEffectScriptPointers": "field effects"}


def left_behind(ref: Ref) -> list[str]:
    """Tables the hack changed that nothing here carries, by name."""
    return sorted(f"{words} ({n})" for n, words in NOT_CARRIED.items() if words and n in ref.at and not ref.same(n))
