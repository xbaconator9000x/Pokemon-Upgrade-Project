"""Pokemon that evolve by trading, without a trade (the option trade_evos). The trade itself keeps working, and a hack that already changed them has none left to touch.

The engine has half of this: the Linking Cord, which nothing sells, and I_USE_EVO_HELD_ITEMS_FROM_BAG for the Metal Coat and its kind. It has nothing by level."""
from __future__ import annotations

import re
from pathlib import Path

LEVEL = 37
TRADE = re.compile(r"\{EVO_TRADE, \w+, (SPECIES_\w+)(?:, CONDITIONS\(((?:\{[^{}]*\}(?:,\s*)?)+)\))?\}")
STONES = {"ITEM_FIRE_STONE", "ITEM_WATER_STONE", "ITEM_THUNDER_STONE", "ITEM_LEAF_STONE"}


def _entries(tree: Path, how: str) -> tuple[int, set[str]]:
    from .export_learnsets import _evo_span
    n, items = 0, set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("*.h")):
        t = f.read_text()
        out, last = [], 0
        for a, b, _ in _evo_span(t):
            span, first = t[a:b], []

            def one(m):
                nonlocal n
                to, more = m[1], [c for c in re.findall(r"\{[^{}]*\}", m[2] or "") if "IF_TRADE_PARTNER" not in c]
                held = next((h[1] for c in more if (h := re.match(r"\{IF_HOLD_ITEM, (\w+)", c))), None)
                rest = [c for c in more if "IF_HOLD_ITEM" not in c]
                if how == "level":
                    if re.search(rf"\{{EVO_LEVEL, \w+, {to}" + (rf", CONDITIONS\(\{{IF_HOLD_ITEM, {held}\b" if held else r"\}"), span):   # Feebas's beauty doesn't count
                        return m[0]
                    n += 1
                    if held:            # ahead of the others: the first that fits wins, and Slowpoke would always be Slowbro at 37
                        first.append(f"{{EVO_LEVEL, 0, {to}, CONDITIONS({', '.join(more)})}}, ")
                        return m[0]
                    new = f"{{EVO_LEVEL, {LEVEL}, {to}"
                else:
                    item = held or "ITEM_LINKING_CORD"
                    items.add(item)
                    if re.search(rf"\{{EVO_ITEM, {item}, {to}\b", span):
                        n += 1
                        return m[0]
                    n += 1
                    new = f"{{EVO_ITEM, {item}, {to}"
                return m[0] + ", " + new + (f", CONDITIONS({', '.join(rest)})" if rest else "") + "}"
            done = TRADE.sub(one, span)
            out += [t[last:a], done.replace("EVOLUTION(", "EVOLUTION(" + "".join(first), 1)]
            last = b
        new = "".join(out) + t[last:]
        if new != t:
            f.write_text(new)
    return n, items


def _sell_cord(tree: Path) -> list[str]:
    """Puts the cord where stones are sold, or else in the shops with the best balls. Returns the shops."""
    from .build_plan import Game
    kanto = Game(tree).name == "firered"
    lists = {}
    for f in [*sorted((tree / "data/maps").glob("*/scripts.inc")), *sorted((tree / "data/scripts").glob("*.inc"))]:
        where = f.parent.name if f.name == "scripts.inc" else f.stem
        if where.lower().endswith("_frlg") != kanto:
            continue
        t = f.read_text()
        for label in dict.fromkeys(re.findall(r"^\s*pokemart (\w+)", t, re.M)):
            lists.setdefault(label, None)
        for m in re.finditer(r"^(\w+)::?[^\n]*\n((?:\s*\.2byte ITEM_\w+[^\n]*\n)+)", t, re.M):
            lists[m[1]] = (f, m[1], set(re.findall(r"ITEM_\w+", m[2]))) if m[1] in lists or "Mart" in m[1] or "_Items" in m[1] or "Pokemart" in m[1] else None
    shops = [x for x in lists.values() if x]
    for wanted in (STONES, {"ITEM_ULTRA_BALL"}, {"ITEM_GREAT_BALL"}, {"ITEM_POKE_BALL"}, {"ITEM_POTION"}):
        some = [x for x in shops if x[2] & wanted]
        if some:
            break
    else:
        return []
    for f, label, has in some:
        if "ITEM_LINKING_CORD" not in has:
            t = f.read_text()
            f.write_text(re.sub(rf"(^{label}::?[^\n]*\n(?:\s*\.2byte (?!ITEM_NONE\b)ITEM_\w+[^\n]*\n)+)", r"\1	.2byte ITEM_LINKING_CORD\n", t, count=1, flags=re.M))
    return [label for _, label, _ in some]


def apply(tree: Path, how: str) -> str:
    from .export_learnsets import _usable_items
    tree = Path(tree)
    n, items = _entries(tree, how)
    if not n:
        return "trade evolutions: this game has none"
    if how == "level":
        return f"trade evolutions: {n} also by level"
    f = tree / "include/config/item.h"
    f.write_text(re.sub(r"^(#define I_USE_EVO_HELD_ITEMS_FROM_BAG\s+)\w+", r"\1TRUE", f.read_text(), flags=re.M))
    _usable_items(tree, items)
    shops = _sell_cord(tree) if "ITEM_LINKING_CORD" in items else None
    if shops is None:
        return f"trade evolutions: {n} also with the item they hold"
    return f"trade evolutions: {n} also with an item; the Linking Cord is " + (f"sold at {', '.join(shops[:6])}" if shops else "in no shop: none was found that sells things like it")
