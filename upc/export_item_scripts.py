"""Items whose use runs one of the hack's own scripts (a lamp, a tent, a story log).

The usual way a hack makes a new usable item: the item's field use function sets sItemUseOnFieldCB to a small routine that hands a
script to ScriptContext_SetupScript. The script is exported with the maps' scripts and the port's item gets the same two steps."""
from __future__ import annotations

import re
import struct
from pathlib import Path

from . import firered
from .rom import Rom

SETUP_SCRIPT = 0x08069AE5          # ScriptContext1_SetupScript, FireRed 1.0
ITEM_CB, SETUP_CB = 0x02039998, 0x080A103D
OWNER = "255.255"                  # the plan's pseudo map that owns these scripts
TYPES = {1: "ITEM_USE_PARTY_MENU", 2: "ITEM_USE_FIELD", 3: "ITEM_USE_PBLOCK_CASE", 4: "ITEM_USE_BAG_MENU"}


def _words(d: bytes, lo: int, hi: int) -> list[int]:
    lo = (lo + 3) & ~3
    return [struct.unpack_from("<I", d, o)[0] for o in range(lo, min(hi, len(d) - 4), 4)]


def _script_of(d: bytes, f: int) -> int | None:
    """The script a routine hands to ScriptContext_SetupScript, or None."""
    end = next((o + 2 for o in range(f, min(f + 0x40, len(d) - 2), 2) if struct.unpack_from("<H", d, o)[0] in (0x4700, 0x4708, 0x4718, 0xBD00, 0xBD10)
                and o > f + 4), f + 0x20)
    code = struct.unpack_from(f"<{(end - f) // 2}H", d, f)
    lits = [struct.unpack_from("<I", d, ((f + 2 * i + 4) & ~3) + 4 * (h & 0xFF))[0] for i, h in enumerate(code)
            if h & 0xF800 == 0x4800 and ((f + 2 * i + 4) & ~3) + 4 * (h & 0xFF) + 4 <= len(d)]
    calls = SETUP_SCRIPT in lits
    for i in range(len(code) - 1):
        if code[i] & 0xF800 == 0xF000 and code[i + 1] & 0xF800 == 0xF800:
            o = (code[i] & 0x7FF) << 12 | (code[i + 1] & 0x7FF) << 1
            calls |= f + 2 * i + 4 + o - (o & 0x400000) * 2 == SETUP_SCRIPT - 0x08000001
    if not calls:
        return None
    # r0's literal: the first ROM word that is not a routine of the original game
    for v in lits:
        if v != SETUP_SCRIPT and v >> 24 in (8, 9) and v - 0x08000000 < len(d) and not (v & 1 and v < 0x08160000):
            return v - 0x08000000
    return None


def read_item_scripts(rom: Rom) -> dict[int, int]:
    """{item id: script offset}"""
    if rom.game_code != "BPRE" or rom.revision != 0:
        return {}
    d, out = rom.data, {}
    for it in firered.read_items(rom):
        f = it["field_use_ptr"]
        if not f & 1 or f < 0x08160000 or f - 0x08000000 >= len(d):
            continue
        f -= 0x08000001
        direct = _script_of(d, f)
        if direct is not None and direct:
            out[it["id"]] = direct
            continue
        near = [0x08000001 + o + 4 + (b & 0xFF) - 1 for o in range(f, f + 0x20, 2)          # mov r0,pc; adds r0,#n
                for a, b in [struct.unpack_from("<HH", d, o)] if a == 0x4678 and b >> 8 == 0x30]
        for v in near + _words(d, f, f + 0x40):
            if v & 1 and v >> 24 in (8, 9) and 0x160000 < v - 0x08000000 < len(d) and v - 0x08000001 != f:
                s = _script_of(d, v - 0x08000001)
                if s is not None:
                    out[it["id"]] = s
                    break
    return out


def pseudo_map(items: dict[int, int]) -> dict:
    """The items' scripts as signs of a map that does not exist, so the script planner names, shares and renders them like any other."""
    return {"group": 255, "num": 255, "scripts_offset": None, "events": {"objects": [], "coords": [], "warps": [],
            "bgs": [{"kind": 0, "x": i, "y": 0, "elevation": 0, "script_offset": s} for i, s in sorted(items.items())]}}


def install(rom: Rom, tree: Path, plan, items: dict[int, int]) -> dict:
    """Point the port's items at their scripts."""
    from .export_text import _blocks, _maps
    tree, rep = Path(tree), {"items": [], "not_in_tree": []}
    it = _maps(rom, tree)[2]
    labels = plan.maps[OWNER]["root_label"] if OWNER in plan.maps else {}
    use, hdr, data = tree / "src/item_use.c", tree / "include/item_use.h", tree / "src/data/items.h"
    if not items or not labels or not (use.exists() and hdr.exists() and data.exists()):
        return rep
    rows = {}
    for k, i in enumerate(sorted(items)):
        n = it(i)
        if n:
            rows[n] = labels[("bg", k)]
        else:
            rep["not_in_tree"].append(i)
    text, out, pos = data.read_text(), [], 0
    for name, a, b in _blocks(text, "ITEM_"):
        body = text[a:b]
        if name in rows:
            body, k = re.subn(r"\.fieldUseFunc = \w+", ".fieldUseFunc = FieldUseFunc_UpcScript", body)
            if not k:
                body = re.sub(r"(\n +)(\.type = )", r"\1.fieldUseFunc = FieldUseFunc_UpcScript,\1\2", body, count=1)
            body = re.sub(r"\.type = \w+", ".type = ITEM_USE_FIELD", body)
            if "FieldUseFunc_UpcScript" in body and ".type = " in body:
                rep["items"].append(name)
        out.append(text[pos:a] + body)
        pos = b
    data.write_text("".join(out) + text[pos:])
    got = [n for n in rows if n in rep["items"]]
    rep["not_in_tree"] += [n for n in rows if n not in rep["items"]]
    mark = "// UPC: items that run a script of the hack\n"
    c = use.read_text().split(mark)[0]
    if got:
        c += mark + "".join(f"extern const u8 {x}[];\n" for x in sorted({rows[n] for n in got})) + (
        "\nstatic const struct { u16 item; const u8 *script; } sUpcItemScripts[] =\n{\n" + "".join(f"    {{{n}, {rows[n]}}},\n" for n in got) + "};\n\n"
        "static void ItemUseOnFieldCB_UpcScript(u8 taskId)\n{\n    u32 i;\n\n    for (i = 0; i < ARRAY_COUNT(sUpcItemScripts); i++)\n    {\n"
        "        if (sUpcItemScripts[i].item == gSpecialVar_ItemId)\n            ScriptContext_SetupScript(sUpcItemScripts[i].script);\n    }\n    DestroyTask(taskId);\n}\n\n"
        "void FieldUseFunc_UpcScript(u8 taskId)\n{\n    sItemUseOnFieldCB = ItemUseOnFieldCB_UpcScript;\n    SetUpItemUseOnFieldCallback(taskId);\n}\n")
    use.write_text(c)
    h = hdr.read_text()
    if got and "FieldUseFunc_UpcScript" not in h:
        i = h.rindex("#endif")
        hdr.write_text(h[:i] + "void FieldUseFunc_UpcScript(u8 taskId);\n\n" + h[i:])
    return rep
