"""Unbound's Mission Log: the list of missions with what each one says now, the pages of things to find, and the hint of the main story that the
START menu shows. The words, pictures, variables and flags are read from the hack; the screen is `missions.c.txt`."""
from __future__ import annotations

import struct
from pathlib import Path

FOLDER = "graphics/upc_own/missions"
# places in the hack, all counted from the routine that opens the log
_OPEN = bytes.fromhex("0e4bdb7910b500207f2b16d8")
HEADER = """#ifndef GUARD_UPC_MISSIONS_H
#define GUARD_UPC_MISSIONS_H

void UpcMissions_Open(void);
const u8 *UpcMissions_Hint(void);      // what to do next in the main story, or NULL
void UpcMissions_Notice(u32 kind);     // a mission begins (0), is done (1), moves on (2)
u32 UpcMissions_Count(void);

#endif
"""
COUNT = 84


def _w(d: bytes, a: int) -> int:
    return int.from_bytes(d[a:a + 4], "little")


def find(o) -> dict | None:
    d = o.hack
    c = 0x1EC0EB4                                           # the routine, its table of missions and the two that stand apart
    table, apart, own_list, art = 0x1FB41B4, 0x1EAF4E8, 0x1EAF534, 0x1FC9E08
    if len(d) < 0x1FCB000 or d[c:c + 12] != _OPEN or _w(d, table + 4 * 69) != 0x08000000 + apart or d[art] != 0x10:
        return None
    return {"table": table, "apart": apart, "list": own_list, "tiles": art, "map": 0x1FC9F04, "pal": 0x1FC9FEC, "order": 0x1FB40F0}


def _consts(tree: Path):
    """hack id -> this game's constant, for items, species and moves; None when there is none."""
    from .export import TABLES, expansion_constants
    have = {k: expansion_constants(tree, h, p) for k, h, p in (("items", "items.h", "ITEM_"), ("species", "species.h", "SPECIES_"), ("moves", "moves.h", "MOVE_"))}

    def get(kind: str, i: int) -> str | None:
        n = TABLES[kind].get(str(i))
        return n if n and n in have[kind] else None
    return get


def _names(o):
    from .firered_data import read_mapsec_names
    from .rom import Rom
    rom = Rom(o.hack)
    return rom, read_mapsec_names(rom)


def _pictures(rom, ids: set[int]) -> dict[int, tuple[bytes, bytes, int, int]]:
    from . import firered_gfx as g
    base, extra = g.anchor_object_graphics(rom), dict(g.paged_object_graphics(rom))
    for i in ids:                                           # the first page may be longer than FireRed's table
        if 0 < i < 256 and i not in extra and g._plausible_obj_info(rom, q := rom.ptr_at(base + 4 * i)):
            extra[i] = q
    all_ = g.read_object_graphics(rom, extra=extra)
    out = {}
    for i in ids:
        s = all_.get(i)
        if s and s["pics"] and s.get("pal") and (s["w"], s["h"]) in ((16, 16), (16, 32), (32, 32), (64, 64)):
            out[i] = (rom.raw(s["pics"][0], s["w"] * s["h"] // 2), s["pal"], s["w"], s["h"])
    return out


def _found_word(m: int, item: bool, mon: bool) -> str:
    if item or m in (7, 68, 69, 74, 76):
        return "FOUND"
    if m == 9:
        return "READ"
    return "CAUGHT" if mon and m != 79 else "DONE"


def _everyone(d: bytes, const) -> tuple[list[str], list[str]]:
    """What the two missions about all of something count: the trainers of the 33 areas (their flags), and the Pokemon of the regional Pokedex."""
    from .export_scripts import trainer_flag
    areas, dex, trainers = 0x1FB78D0, 0x1A3F396, []
    for k in range(33):
        p = _w(d, areas + 12 * k + 8) - 0x08000000
        while 0 < p < len(d) - 8 and (n := int.from_bytes(d[p:p + 2], "little")) != 0xFFFF:
            if (f := trainer_flag(0x500 + n)) and f not in trainers:
                trainers.append(f)
            p += 8
    ids = struct.unpack_from(f"<{int.from_bytes(d[dex:dex + 2], 'little')}H", d, dex + 2)
    return trainers, [c for i in ids if (c := const("species", i)) and c != "SPECIES_NONE"]


def apply(o, tree: Path, dry_run: bool = False) -> bool:
    import re
    from .export_maps import T
    from .export_rules import flag_const
    from .own_start_menu import _words
    from .resolve_strings import _esc
    g = find(o)
    if g is None:
        return False
    d, tree = o.hack, Path(tree)
    const, (rom, places) = _consts(tree), _names(o)
    say = lambda a: _words(o, a - 0x08000000) if 0x08000000 < a < 0x08000000 + len(d) else None
    text = lambda a: f'COMPOUND_STRING("{_esc(say(a) or "")}")'
    place = lambda s: places.get(s) or "Borrius"
    flags, vars_, pics = set(), set(), {}
    lists = missions = ""
    longest = COUNT

    def picture(i: int) -> int:
        return pics.setdefault(i, len(pics))
    for n in range(COUNT):
        a = _w(d, g["table"] + 4 * n) - 0x08000000
        if a == -0x08000000:
            missions += "    {},\n"
            continue
        var, start, ready, done, gfx, sec, kind = struct.unpack_from("<HBBBBBB", d, a + 4)
        vars_.add(var)
        p = _w(d, a + 12) - 0x08000000
        states = max(done - start, 0) + 1 if done != 255 else 1
        secs = [d[_w(d, a + 16) - 0x08000000 + i] for i in range(states)] if sec == 0xFF and gfx | kind != 0 and _w(d, a + 16) >> 27 == 1 else [sec]
        gfxs = [int.from_bytes(d[_w(d, a + 20) - 0x08000000 + 2 * i:][:2], "little") for i in range(states)] if gfx == 0xFF and _w(d, a + 20) >> 27 == 1 else [gfx]
        stat, goal, least, entries, count, words = 0, 0, 0, "NULL", 0, []
        if kind == 0:
            words = [_w(d, a + 12)]
        elif kind == 1:
            words = [_w(d, p + 4 * i) for i in range(states)]
        elif kind == 2:
            stat, goal, words = d[p], _w(d, p + 4), [_w(d, p + 8)]
        elif kind == 3:
            stat, least, goal = struct.unpack_from("<3H", d, p)
            words = [_w(d, p + 8)]
            vars_.add(stat)
        if kind == 4:
            words = [_w(d, p)]
        if kind == 4 or a == g["apart"]:
            e = g["list"] if a == g["apart"] else p + 4
            rows = ""
            while (ident := int.from_bytes(d[e + 8:e + 10], "little")):
                where, about, _, pic, s, item, mon, other = struct.unpack_from("<IIHHBBBB", d, e)
                how, key = "THING_FLAG", None
                if other:
                    how, key = ("THING_CAUGHT", const("species", ident)) if mon else ("THING_ITEM", const("items", ident))
                    if key is None:
                        how, key = "THING_FLAG", "0"
                else:
                    flags.add(ident)
                    key = flag_const(tree, ident)
                look, what = ("PICTURE_ITEM", const("items", pic)) if item else ("PICTURE_MON", const("species", pic)) if mon else ("PICTURE_PERSON", str(picture(pic)))
                if what is None:
                    look, what = "PICTURE_NONE", "0"
                name = "NULL" if not say(where) else text(where)
                rows += (f"    {{ {name}, {text(about)}, COMPOUND_STRING(\"{_esc(place(s))}\"), {key}, {what}, {how}, {look}, WORD_{_found_word(n, bool(item), bool(mon))} }},\n")
                e += 16
                count += 1
            longest = max(longest, count)
            entries = f"sThings{n}"
            lists += f"static const struct Thing {entries}[] =\n{{\n{rows}}};\n\n"
        pic_rows = ", ".join(str(picture(i)) for i in gfxs)
        lists += f"static const u8 *const sWords{n}[] = {{ {', '.join(text(x) for x in words) or 'NULL'} }};\nstatic const u8 *const sPlaces{n}[] = {{ " + \
                 ", ".join(f'COMPOUND_STRING("{_esc(place(s))}")' for s in secs) + f" }};\nstatic const u8 sPeople{n}[] = {{ {pic_rows} }};\n\n"
        missions += (f"    {{ {text(_w(d, a))}, sWords{n}, sPlaces{n}, sPeople{n}, {entries}, {goal}, {var:#x}, {stat:#x}, {least}, {count}, {start}, {ready}, {done}, {kind}, "
                     f"ARRAY_COUNT(sWords{n}), ARRAY_COUNT(sPlaces{n}) }},\n")
    trainers, west = _everyone(d, const)
    src = (Path(__file__).parent / "missions.c.txt").read_text().replace("@COUNT@", str(COUNT)).replace("@TRAINERS@", ", ".join(trainers)).replace("@WEST@", ", ".join(west))
    # the hints of the main story: @H:text,person,place@
    src = re.sub(r"@H:([0-9A-F]+),(\w+),(\d+)@", lambda m: f'{{ {text(0x08000000 + int(m[1], 16))}, COMPOUND_STRING("{_esc(place(int(m[3])) if int(m[3]) else "Borrius")}"), {picture(int(m[2], 0))} }}', src)
    src = re.sub(r"@T:([0-9A-F]+)@", lambda m: text(0x08000000 + int(m[1], 16)), src)

    def flag(m) -> str:
        flags.add(int(m[1], 16))
        return f"FlagGet({flag_const(tree, int(m[1], 16))})"
    src = re.sub(r"@F:([0-9A-F]+)@", flag, src)
    src = re.sub(r"@V:([0-9A-F]+)@", lambda m: vars_.add(int(m[1], 16)) or f"0x{m[1]}", src)
    src = re.sub(r"@I:(\d+)@", lambda m: const("items", int(m[1])) or "ITEM_NONE", src)
    src = re.sub(r"@S:(\d+)@", lambda m: T["mapsec"].get(m[1]) or "MAPSEC_NONE", src)
    got = _pictures(rom, set(pics))
    files, arts, rows = {"bg.4bpp.lz": _lz(d, g["tiles"]), "bg.bin.lz": _lz(d, g["map"]), "bg.gbapal": d[g["pal"]:g["pal"] + 32], "text.gbapal": d[0x1FB4154:0x1FB4174]}, "", ""
    for i, k in sorted(pics.items(), key=lambda x: x[1]):
        if i not in got:
            rows += "    { NULL, NULL, 0 },\n"
            continue
        gfx, pal, w, h = got[i]
        files[f"p{i}.4bpp"], files[f"p{i}.gbapal"] = gfx, pal
        arts += f'static const u32 sPerson{i}_Gfx[] = INCBIN_U32("{FOLDER}/p{i}.4bpp");\nstatic const u16 sPerson{i}_Pal[] = INCBIN_U16("{FOLDER}/p{i}.gbapal");\n'
        rows += f"    {{ sPerson{i}_Gfx, sPerson{i}_Pal, SIZE_{w}x{h} }},\n"
    order = d[g["order"]:g["order"] + COUNT]
    for k, v in (("ART", arts), ("PEOPLE", rows), ("LISTS", lists), ("MISSIONS", missions), ("ORDER", ", ".join(map(str, order))), ("DIR", FOLDER), ("LINES", str(longest)),
                 ("IDS", " ".join(f"{x:#x}" for x in sorted(flags | vars_)))):
        src = src.replace(f"@{k}@", v)
    if not dry_run:
        (tree / FOLDER).mkdir(parents=True, exist_ok=True)
        for n, raw in files.items():
            (tree / FOLDER / n).write_bytes(raw)
        (tree / "src/upc_missions.c").write_text(src)
        (tree / "include/upc_missions.h").write_text(HEADER)
    return True


def _lz(d: bytes, a: int) -> bytes:
    from .battle_look import lz77_length
    return d[a:a + lz77_length(d, a)]
