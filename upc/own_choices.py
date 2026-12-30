"""The game's own choice boxes (the `multichoice` command).

The command names its box by number, and the numbers differ: FireRed's 49 (Pokémon Jump or Dodrio Berry-Picking) is a price list for coins
in the expansion. A box that is FireRed's own, unchanged, becomes the expansion's box of the same content (script_values.json has the pairs).
Every other one, reworded by the hack, added by it, or without a counterpart, is carried: its words are read from the ROM and go behind the
expansion's own boxes as MULTI_UPC_<the game's number>."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .rom import is_fr10

RETAIL = json.loads((Path(__file__).parent / "data" / "frlg_choices.json").read_text())    # FireRed's boxes, in source form
TABLE_REF = 0x9CB58          # FireRed 1.0: where DrawMultichoiceMenu keeps the table's address
MOST = 20                    # lines a box can have
USED: dict[int, list[str]] = {}
_tables: dict[int, int | None] = {}


def begin() -> None:
    USED.clear()
    INSTEAD.clear()
    _held.clear()
    CHANGED.clear()
    _tables.clear()


def table(rom) -> int | None:
    """Where the boxes are: one {address, number of lines} for each."""
    if id(rom) not in _tables:
        _tables[id(rom)] = _find(rom)
    return _tables[id(rom)]


def _find(rom) -> int | None:
    if rom.game_code not in ("BPRE", "BPGE"):
        return None
    if is_fr10(rom) and not rom.code_moved and TABLE_REF + 4 <= rom.size:
        at = rom.ptr_at(TABLE_REF)
        return at if at and at % 4 == 0 and at + 8 * 60 <= rom.size else None
    counts, best = [len(x) for x in RETAIL], []
    for m in re.finditer(rb"(?=((?:[\x00-\xff]{3}[\x08\x09][\x01-\x14]\x00\x00\x00){60}))", rom.data):
        if m.start() % 4 == 0:
            same = sum(m[1][8 * i + 4] == counts[i] for i in range(60))
            if same >= 50:
                best.append((same, m.start()))
    return max(best)[1] if best else None


def words(rom, n: int, at_table: int | None = None) -> list[str] | None:
    """The lines of box n as this game has them, or None when there is no such box."""
    from .own_menus import decode
    t = at_table if at_table is not None else table(rom)
    if t is None or t + 8 * n + 8 > rom.size:
        return None
    at, count = rom.ptr_at(t + 8 * n), rom.u32(t + 8 * n + 4) & 0xFF
    if at is None or not 1 <= count <= MOST or at + 8 * count > rom.size:
        return None
    out = []
    for i in range(count):
        o = rom.ptr_at(at + 8 * i)
        raw = rom.raw(o, min(80, rom.size - o)) if o is not None else b""
        s = decode(raw) if 0xFF in raw else None
        if s is None or "\\" in s or "\n" in s:
            return None
        out.append(s)
    return out


def constant(rom, n: int, stock: str | None) -> str | None:
    """What a script writes for box n: the expansion's own (`stock`) for an unchanged one, else the game's."""
    if n == 0xFF:
        return stock
    said = words(rom, n)
    if said is None or stock and n < len(RETAIL) and said == RETAIL[n]:
        return stock
    USED[n] = said
    return f"MULTI_UPC_{n}"


INSTEAD: dict[str, int] = {}     # an Emerald hack's reworded boxes: the expansion's name -> the game's number


def emerald(ref, name) -> None:
    """Emerald's numbers are the expansion's, so a reworded box takes the place of the expansion's and only added ones are new."""
    begin()
    if "sMultichoiceLists" not in ref.at:
        return
    was, now = ref.at["sMultichoiceLists"], ref.symbol("sMultichoiceLists")
    count = ref.size(was) // 8
    for n in range(256):
        a, b = words(ref.base, n, was) if n < count else None, words(ref.hack, n, now) if n < count or now != was else None
        if n >= count and b is None:
            break
        stock = name("multi", n) if n < count else None
        if b is not None and (b != a or ref.full and not stock):
            _held[n] = b
            if ref.full:
                CHANGED.add(n)
            elif stock:
                USED[n], INSTEAD[stock] = b, n


_held: dict[int, list[str]] = {}
CHANGED: set[int] = set()        # Ruby and Sapphire: the boxes that are not Emerald's


def emerald_constant(n: int, stock: str | None) -> str | None:
    if stock and n not in CHANGED or n not in _held:
        return stock
    USED[n] = _held[n]
    return f"MULTI_UPC_{n}"


_BLOCK = "// UPC: the game's own choice boxes"


def install(tree: Path) -> dict:
    """Put the boxes the scripts use into the tree. Safe to run again."""
    from .own_menus import _esc
    if not USED:
        return {"boxes": []}
    h, c = Path(tree) / "include/constants/script_menu.h", Path(tree) / "src/data/script_menu.h"
    ht, ct = h.read_text(), c.read_text()
    have = {int(n) for n in re.findall(r"^    MULTI_UPC_(\d+),", ht, re.M)}
    new = sorted(set(USED) - have - set(INSTEAD.values()))
    e = re.search(r"enum[^{;]*\{[^}]*?\bMULTI_[^}]*\}", ht, re.S)
    marks = re.search(r"^struct MultichoiceListStruct\b", ct, re.M), re.search(r"^static const struct MultichoiceListStruct sMultichoiceLists\[\] =\n\{\n", ct, re.M)
    if not e or not all(marks):
        raise ValueError("the expansion's choice boxes are not where this expects them")
    number = len(re.findall(r"^\s*MULTI_\w+\s*(?:=[^,\n]*)?,", e[0], re.M))
    if number + len(new) > 254:
        raise ValueError(f"{len(new)} boxes do not fit behind the expansion's {number}")
    if new:
        end = e.end() - 1
        while ht[end - 1] in " \t\n":
            end -= 1
        comma = "" if ht[end - 1] == "," or ht[:end].rstrip().split("\n")[-1].split("//")[0].rstrip().endswith(",") else ","
        ht = ht[:end] + comma + ("" if have else f"\n    {_BLOCK}, by its numbers") + "".join(f"\n    MULTI_UPC_{n}," for n in new) + "\n" + ht[e.end() - 1:]
        h.write_text(ht)
    lists = "".join(f"static const struct MenuAction MultichoiceList_Upc{n}[] =\n{{\n" + "".join(f'    {{COMPOUND_STRING("{_esc(w)}")}},\n' for w in said) + "};\n\n"
                    for n, said in sorted(USED.items()))
    rows = "".join(f"    [MULTI_UPC_{n}] = MULTICHOICE(MultichoiceList_Upc{n}),\n" for n in sorted(USED) if n not in INSTEAD.values())
    for stock, n in INSTEAD.items():
        ct = re.sub(r"^(    \[" + stock + r"\]\s*=\s*)MULTICHOICE\(\w+\)", rf"\1MULTICHOICE(MultichoiceList_Upc{n})", ct, count=1, flags=re.M)
    ct = re.sub(re.escape(_BLOCK) + r"\n.*?// UPC: end\n\n?", "", ct, flags=re.S)
    ct = re.sub(r"^    \[MULTI_UPC_\d+\] = .*\n", "", ct, flags=re.M)
    ct = re.sub(r"^struct MultichoiceListStruct\b", lambda m: f"{_BLOCK}\n{lists}// UPC: end\n\n" + m[0], ct, count=1, flags=re.M)
    ct = re.sub(r"^static const struct MultichoiceListStruct sMultichoiceLists\[\] =\n\{\n", lambda m: m[0] + rows, ct, count=1, flags=re.M)
    c.write_text(ct)
    return {"boxes": sorted(USED), "in place of the expansion's": sorted(INSTEAD)}
