"""A hack's list of quests, opened from its START menu (Odyssey): the quests with their two flags each (given, done), their words, the small pictures beside
them and the page itself, all read from the hack."""
from __future__ import annotations

import struct
from pathlib import Path

FOLDER = "graphics/upc_own/quests"
_CODE = bytes.fromhex("f0b546465646 4f46".replace(" ", ""))
_LOOK = bytes.fromhex("8ab007aa1100")
HEADER = """#ifndef GUARD_UPC_QUESTS_H
#define GUARD_UPC_QUESTS_H

void UpcQuests_Open(void);

#endif
"""


def _w(d: bytes, a: int) -> int:
    return int.from_bytes(d[a:a + 4], "little")


def find(o, script: int) -> dict | None:
    """script: what the START menu's entry runs (delay, callnative, waitstate)."""
    from .own_start_menu import _words
    from .resolve import lz77_decompress
    d = o.hack
    at = d.find(b"\x23", script, script + 8)
    if not 0 < script < len(d) or at < 0:
        return None
    c = _w(d, at + 1) - 0x08000001
    if d[at + 1] & 1 == 0:
        c += 1
    ptr = lambda a: _w(d, a) - 0x08000000
    if not 0 < c < len(d) - 0x2000 or _LOOK not in d[c:c + 0x20]:
        return None
    a = {"open": c + 0x1634, "map": c + 0x1650, "tiles": c + 0x1794, "done": c + 0x1AD8, "text": c + 0x1AF8}
    if any(d[a[k]] != 0x10 for k in ("open", "map", "tiles", "done")):
        return None
    none = _words(o, ptr(c + 0x1B44))
    table, sprites = ptr(c + 0x1B30), ptr(c + 0x1B2C)
    if not 0 < table < len(d) - 16 or not 0 < sprites < len(d) - 0x2400:
        return None
    quests = []
    while d[table + 12] != 0xFF and len(quests) < 250:
        name, text, given, done, icon = struct.unpack_from("<IIHHB", d, table)
        quests.append((_words(o, name - 0x08000000), _words(o, text - 0x08000000), given, done, icon))
        table += 16
    if not quests or any(q[0] is None or q[1] is None for q in quests):
        return None
    # the hack's list of sprite colours: (pointer, tag) pairs, ended by a null pointer
    pals, p = {}, _literal(d, c)
    while p is not None and 0 < (v := ptr(p)) < len(d) - 32:
        pals.setdefault(_w(d, p + 4) & 0xFFFF, v)
        p += 8
    icons = {}
    for i in sorted({q[4] for q in quests}):
        s = sprites + 36 * i
        tag, _, _, w, h = struct.unpack_from("<5H", d, s + 2)
        frame = ptr(ptr(s + 28))
        if tag not in pals or w != 16 or h not in (16, 32) or not 0 < frame < len(d) - 0x100:
            return None
        icons[i] = (d[frame:frame + 8 * h], d[pals[tag]:pals[tag] + 32], h == 32)
    return {"quests": quests, "icons": icons, "none": none or "------", "color": d[c + 0x152C:c + 0x152F],
            "art": {"open.gbapal": lz77_decompress(d, a["open"]), "done.gbapal": lz77_decompress(d, a["done"]), "text.gbapal": d[a["text"]:a["text"] + 32],
                    "bg.bin.lz": _lz(d, a["map"]), "bg.4bpp.lz": _lz(d, a["tiles"]),
                    "cursor.4bpp": lz77_decompress(d, 0x463328)[:0x80], "cursor.gbapal": d[0x463308:0x463328]}}


def _lz(d: bytes, a: int) -> bytes:
    from .battle_look import lz77_length
    return d[a:a + lz77_length(d, a)]


def _literal(d: bytes, c: int) -> int | None:
    v = _w(d, c + 0xAF0) - 0x08000000                       # the routine that looks a colour tag up
    return v if 0 < v < len(d) else None


def apply(o, tree: Path, script: int, dry_run: bool = False) -> int:
    """How many quests were written; 0 when the hack has none."""
    from .export_rules import flag_const
    from .resolve_strings import _esc
    g = find(o, script)
    if g is None:
        return 0
    tree = Path(tree)
    order = {i: n for n, i in enumerate(g["icons"])}
    files, icons, rows = dict(g["art"]), "", ""
    for i, (gfx, pal, tall) in g["icons"].items():
        files[f"icon_{i}.4bpp"], files[f"icon_{i}.gbapal"] = gfx, pal
        icons += f'static const u32 sQuestIcon{i}_Gfx[] = INCBIN_U32("@DIR@/icon_{i}.4bpp");\nstatic const u16 sQuestIcon{i}_Pal[] = INCBIN_U16("@DIR@/icon_{i}.gbapal");\n'
        rows += f"    {{ sQuestIcon{i}_Gfx, sQuestIcon{i}_Pal, {'TRUE' if tall else 'FALSE'} }},\n"
    quests = "".join(f'    {{ COMPOUND_STRING("{_esc(n)}"), COMPOUND_STRING("{_esc(t)}"), {flag_const(tree, a)}, {flag_const(tree, b)}, {order[i]} }},\n' for n, t, a, b, i in g["quests"])
    src = (Path(__file__).parent / "quest_list.c.txt").read_text()
    for k, v in (("ICONS", icons), ("ICONLIST", rows), ("QUESTS", quests), ("COUNT", str(len(g["quests"]))), ("NONE", _esc(g["none"])),
                 ("IDS", " ".join(f"{x:#x}" for q in g["quests"] for x in q[2:4])), ("COLOR", ", ".join(str(b) for b in g["color"])), ("DIR", FOLDER)):
        src = src.replace(f"@{k}@", v)
    if not dry_run:
        (tree / FOLDER).mkdir(parents=True, exist_ok=True)
        for n, raw in files.items():
            (tree / FOLDER / n).write_bytes(raw)
        (tree / "src/upc_quests.c").write_text(src)
        (tree / "include/upc_quests.h").write_text(HEADER)
    return len(g["quests"])
