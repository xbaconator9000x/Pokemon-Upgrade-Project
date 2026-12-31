"""Find tables through the code that uses them.

Every table the exporter reads is also referenced from the game's code through a literal pool word (the table's address
sits in the ROM and a `ldr rN, [pc, #x]` loads it). Hacks that rewrite the first entries of a table, or rebuild it,
defeat the signature anchors, but they still have to update those code words to use the new table. So for each anchor
we record, from the vanilla ROM of each version, which ROM words hold the table's address. On a hack, those same words
give the table's new address.

`install()` wraps every anchor so that when the signature search fails, the code words are tried."""
from __future__ import annotations

import json
from collections import Counter
from functools import wraps
from pathlib import Path

from .rom import Rom, RomError, is_fr10

DATA = Path(__file__).parent / "data" / "table_literals.json"
ROM_BASE = 0x08000000
MODULES = ("firered", "firered_data", "firered_gfx", "export_encounters")


def version_key(rom: Rom) -> str:
    return "BPRE0" if is_fr10(rom) else f"{rom.game_code[:4]}{rom.revision}"


def _anchors():
    import importlib
    for m in MODULES:
        mod = importlib.import_module(f"upc.{m}")
        for name in dir(mod):
            if name.startswith("anchor_") and name not in ("anchor_vote", "anchor_names") and callable(getattr(mod, name)) \
                    and getattr(getattr(mod, name), "__module__", "") == mod.__name__:
                yield mod, name


def slots_of(data: bytes, addr: int) -> list[int]:
    word = (ROM_BASE + addr).to_bytes(4, "little")
    out, i = [], data.find(word)
    while i >= 0:
        if i % 4 == 0:
            out.append(i)
        i = data.find(word, i + 1)
    return out


def build(vanilla: Rom, extra_args: dict | None = None) -> dict:
    """{anchor key: [slot offsets]} for one vanilla ROM, using the (unwrapped) anchors and the tracked finders."""
    global RECORD
    from . import firered_data, firered_gfx
    RECORD = {}
    for mod, names in ((firered_data, ("read_level_up", "read_tmhm_moves", "read_tmhm_learnsets", "read_tutors", "read_egg_moves",
                                       "read_evolutions", "read_move_descriptions", "read_item_descriptions", "read_species_to_dex",
                                       "read_dex_entries", "read_trainer_classes", "read_mapsec_names", "read_abilities")),
                       (firered_gfx, ("read_trainer_graphics", "trainer_pic_count"))):
        for n in names:
            try:
                getattr(mod, n)(vanilla)
            except Exception:
                pass
    tracked = {k: slots_of(vanilla.data, v) for k, v in RECORD.items()}
    RECORD = None
    out: dict[str, list[int]] = {k: v for k, v in tracked.items() if v}
    for mod, name in _anchors():
        fn = getattr(getattr(mod, name), "_original", getattr(mod, name))
        calls = [()] if name != "anchor_pic_coords" else [("front",), ("back",)]
        for args in calls:
            try:
                res = fn(vanilla, *args)
            except RomError:
                continue
            vals = res if isinstance(res, tuple) else (res,)
            for i, v in enumerate(vals):
                key = name + ("".join(":" + a for a in args)) + (f"#{i}" if isinstance(res, tuple) else "")
                s = slots_of(vanilla.data, v)
                if s:
                    out[key] = s
    return out


RECORD: dict | None = None     # filled while building the data from a vanilla ROM
_cache: dict | None = None


def _data() -> dict:
    global _cache
    if _cache is None:
        _cache = json.loads(DATA.read_text()) if DATA.exists() else {}
    return _cache


def slots(rom: Rom, key: str) -> list[int]:
    """The retail places of the code words for `key` in this game and revision."""
    return _data().get(version_key(rom), {}).get(key, [])


def lookup(rom: Rom, key: str) -> int | None:
    """The address the code words for `key` agree on (the most common valid pointer), or None."""
    slots = _data().get(version_key(rom), {}).get(key)
    if not slots:
        return None
    votes = Counter()
    for s in slots:
        if s + 4 <= rom.size:
            v = rom.u32(s)
            if ROM_BASE <= v < ROM_BASE + rom.size and (v - ROM_BASE) % 2 == 0:
                votes[v - ROM_BASE] += 1
    if not votes:
        return None
    (addr, n), = votes.most_common(1)
    return addr


# what the retail games leave free, where a hack puts its things: FireRed and LeafGreen use the ROM up to about 0x71A000
FREE = {"BPR": [(0x71A000, 1 << 25)], "BPG": [(0x71A000, 1 << 25)], "BPE": [(0x9C0C00, 0xB00000), (0xB98C00, 0xC00000), (0xDE4100, 0xE38000), (0xE3D000, 1 << 25)],
        "AXV": [(0x6B1000, 0xD00000), (0xEAF000, 1 << 25)], "AXP": [(0x6B1000, 0xD00000), (0xEAF000, 1 << 25)]}


def past_retail(rom: Rom, o: int) -> bool:
    """Is this a place the retail game leaves empty?"""
    return any(a <= o < b for a, b in FREE.get(rom.game_code[:3], FREE["BPR"]))


def track(rom: Rom, key: str, finder):
    """Run `finder()`; if its signature search fails, use the code words recorded for `key`. While building, note the result."""
    try:
        v = finder()
    except RomError:
        v = lookup(rom, key)
        if v is None:
            raise
    else:
        # the old copy of a moved table still matches the signature: when the code reads a place past the retail game, that is the live one
        if RECORD is None and isinstance(v, int) and not past_retail(rom, v) and (w := lookup(rom, key)) is not None and w != v and _better(rom, w, v):
            v = w
    if RECORD is not None:
        RECORD[key] = v
    return v


def _better(rom: Rom, said: int, found: int) -> bool:
    """`said` is what the code reads, `found` what looks right. The code wins when it reads a place past the retail game, or when nothing
    points at the other: FireRed keeps a second list of TM moves nobody reads, still the old one in a hack with new TMs."""
    return past_retail(rom, said) or found not in rom.referenced()


def _live(rom: Rom, key: str, v):
    """The same preference as in `track` for an anchor's result (an address or a pair of them)."""
    def one(k, x):
        w = lookup(rom, k) if isinstance(x, int) and not past_retail(rom, x) else None
        return w if w is not None and w != x and _better(rom, w, x) else x
    return tuple(one(f"{key}#{i}", x) for i, x in enumerate(v)) if isinstance(v, tuple) else one(key, v)


def _wrap(fn, name):
    @wraps(fn)
    def inner(rom, *args):
        try:
            v = fn(rom, *args)
            return v if RECORD is not None else _live(rom, name + "".join(":" + str(a) for a in args), v)
        except RomError as e:
            key = name + "".join(":" + str(a) for a in args)
            vals = [lookup(rom, key)] if f"{key}#0" not in _data().get(version_key(rom), {}) else \
                [lookup(rom, f"{key}#{i}") for i in range(2)]
            if None in vals:
                raise e
            return tuple(vals) if len(vals) > 1 else vals[0]
    inner._original = fn
    return inner


def install() -> None:
    for mod, name in _anchors():
        fn = getattr(mod, name)
        if not hasattr(fn, "_original"):
            setattr(mod, name, _wrap(fn, name))
