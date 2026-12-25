"""Small things of the game's daily life that FireRed keeps apart from its scripts, as the hack has them: the words for finding and getting an
item, what waits in the PC at a new game, and the Pokemon people trade in their houses."""
from __future__ import annotations

import re
import struct
from pathlib import Path

# the expansion's text: FireRed's
TEXTS = {"gText_ObtainedTheItem": "Text_ObtainedTheX", "gText_TheBagIsFull": "Text_BagIsFull", "gText_PutItemInPocket": "Text_PutItemAway",
         "gText_PlayerFoundOneItem": "Text_FoundOneItem", "gText_TooBadBagIsFull": "Text_TooBadBagFull", "gText_ObtainedTheDecor": "Text_ObtainedTheDecor",
         "gText_PutCoinsAwayInCoinCase": "Text_PutCoinsAwayInCoinCase", "gText_FoundXCoins": "Text_FoundXCoins", "gText_FoundXItems": "Text_FoundXItems",
         "gText_CoinCaseIsFull": "Text_CoinCaseIsFull", "gText_NothingToPutThemIn": "Text_NothingToPutThemIn", "gText_PlayerFoundOneTMHM": "Text_FoundTMHMContainsMove"}
POCKETS = {"STDSTRING_ITEMS": "gText_ItemsPocket", "STDSTRING_KEYITEMS": "gText_KeyItemsPocket", "STDSTRING_POKEBALLS": "gText_PokeBallsPocket",
           "STDSTRING_TMHMS": "gText_TMCase", "STDSTRING_BERRIES": "gText_BerryPouch_2"}
TRADES = "MR_MIME JYNX NIDORAN FARFETCHD NIDORINOA LICKITUNG ELECTRODE TANGELA SEEL".split()


def _said(o, label: str) -> str | None:
    from .own_menus import decode
    for a in o.symbols.get(label, []):
        at = o.follow(a)
        e = o.hack.find(b"\xff", at)
        if 0 <= e - at < 200:
            return decode(o.hack[at:e + 1])
    return None


def words(o, tree: Path, dry_run: bool = False) -> str | None:
    from .own_menus import _esc
    tree = Path(tree)
    files = [f for f in (tree / "data/text/obtain_item.inc", tree / "data/event_scripts.s") if f.exists()]
    menu = tree / "src/data/script_menu.h"
    pockets = {k: _said(o, v) for k, v in POCKETS.items()}
    if not files or not menu.exists() or not all(pockets.values()):
        return None
    n = 0
    for f in files:
        t = u = f.read_text()
        for ours, theirs in TEXTS.items():
            w = _said(o, theirs)
            if not w:
                continue
            if theirs == "Text_FoundTMHMContainsMove":       # the expansion's routine puts the move and the machine the other way round
                w = w.replace("{STR_VAR_1}", "{?}").replace("{STR_VAR_2}", "{STR_VAR_1}").replace("{?}", "{STR_VAR_2}")
            u, k = re.subn(rf'^({ours}::?\n)(?:[ \t]*\.string "[^\n]*"\n)+', lambda m: f'{m[1]}\t.string "{_esc(w)}$"\n', u, count=1, flags=re.M)
            n += k
        if u != t and not dry_run:
            f.write_text(u)
    m = menu.read_text()
    for k, w in pockets.items():
        m = re.sub(rf"(\[{k}\]\s*=\s*)COMPOUND_STRING\(\"[^\"]*\"\)", lambda x: f'{x[1]}COMPOUND_STRING("{_esc(w)}")', m, count=1)
    if not dry_run:
        menu.write_text(m)
    return f"finding and getting items: the game's own words ({n} texts)" if n else None


def pc_items(o, tree: Path, item, dry_run: bool = False) -> str | None:
    """`item` maps the hack's item ids to constants."""
    f = Path(tree) / "src/player_pc.c"
    if not f.exists() or "gNewGamePCItems" not in o.symbols:
        return None
    at, rows = o.follow(o.symbols["gNewGamePCItems"][0]), []
    for i in range(30):
        i_, n = struct.unpack_from("<2H", o.hack, at + 4 * i)
        if not i_ or not n:
            break
        c = item(i_)
        if not c or n > 999:
            return None
        rows.append((c, n))
    t = f.read_text()
    body = "".join(f"    {{ {c}, {n} }},\n" for c, n in rows) + "    { ITEM_NONE, 0 }\n"
    u = re.sub(r"(static const u16 sNewGamePCItems\[\]\[2\] =\n\{\n).*?(\};)", lambda m: m[1] + body + m[2], t, count=1, flags=re.S)
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "in the PC at the start: " + (", ".join(f"{n} {c[5:]}" for c, n in rows) or "nothing")


def trade_order(tree: Path, dry_run: bool = False) -> bool:
    """FireRed's trades keep FireRed's numbers (0-8) and Emerald's go after them, so a hack's script that names a trade by its bare number and one
    that was recognised and names it by constant both mean the same trade."""
    f = Path(tree) / "include/constants/trade.h"
    if not f.exists():
        return False
    t = f.read_text()
    m = re.search(r"(enum InGameTradeID\n\{\n)((?:    INGAME_TRADE_\w+,\n)+)    // FRLG\n((?:    INGAME_TRADE_\w+,\n)+)(\};)", t)
    if m and not dry_run:
        f.write_text(t[:m.start()] + m[1] + "    // FRLG, first: scripts carried from a game give these numbers\n" + m[3] + "    // Emerald\n" + m[2] + m[4] + t[m.end():])
    return bool(m)


def trades(o, tree: Path, species, item, dry_run: bool = False) -> str | None:
    """The nine Pokemon people trade, by the hack's own table (a hack that trades more keeps its rows after them)."""
    from .own_menus import _esc, decode
    f = Path(tree) / "src/data/trade.h"
    if not f.exists() or "sInGameTrades" not in o.symbols:
        return None
    h, at = o.hack, o.follow(o.symbols["sInGameTrades"][0])
    t = u = f.read_text()
    changed = []
    for i, name in enumerate(TRADES):
        r = h[at + 60 * i:at + 60 * i + 60]
        m = re.search(rf"    \[INGAME_TRADE_{name}\] = ?\n    \{{\n.*?^    \}},?\n", u, re.M | re.S)
        if not m or len(r) < 60:
            return None
        sp, held, want = (struct.unpack_from("<H", r, k)[0] for k in (0x0C, 0x28, 0x38))
        a, b, c = species(sp), species(want), item(held) if held else "ITEM_NONE"
        nick, ot = decode(r[:11][:r[:11].find(b"\xff") + 1]), decode(r[0x2B:0x36][:r[0x2B:0x36].find(b"\xff") + 1])
        if not a or not b or not c or nick is None or ot is None or a == "SPECIES_NONE" or b == "SPECIES_NONE":
            continue
        mail = re.search(r"\.mailNum = ([^,]+),", m[0])[1]
        row = (f"    [INGAME_TRADE_{name}] =\n    {{\n        .nickname = _(\"{_esc(nick)}\"),\n        .species = {a},\n        .ivs = {{{', '.join(map(str, r[0x0E:0x14]))}}},\n"
               f"        .abilityNum = {min(r[0x14], 1)},\n        .otId = {struct.unpack_from('<I', r, 0x18)[0]},\n        .conditions = {{{', '.join(map(str, r[0x1C:0x21]))}}},\n"
               f"        .personality = 0x{struct.unpack_from('<I', r, 0x24)[0]:08x},\n        .heldItem = {c},\n        .mailNum = {mail},\n        .otName = _(\"{_esc(ot[:7] if '{' not in ot else ot)}\"),\n"
               f"        .otGender = {'FEMALE' if r[0x36] else 'MALE'},\n        .sheen = {r[0x37]},\n        .requestedSpecies = {b}\n    }},\n")
        flat = lambda s: re.sub(r"\s+", "", s)
        if flat(row) != flat(m[0]):
            u = u.replace(m[0], row, 1)
            changed.append(f"{a[8:]} for {b[8:]}")
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return f"trades in people's houses: {len(changed)} are the hack's ({', '.join(changed[:9])})"


def apply(o, rom, tree: Path, dry_run: bool = False) -> list[str]:
    from .export_learnsets import _maps
    species, _, item = _maps(rom, Path(tree))
    trade_order(tree, dry_run)
    return [s for s in (pc_items(o, tree, item, dry_run), trades(o, tree, species, item, dry_run)) if s]


def easy_chat(o, tree: Path, dry_run: bool = False) -> str | None:
    """The words of the easy chat (Trainer Tower, the questionnaire, letters) spelled as the hack spells them. The expansion puts them all in
    capitals, as its own table is; a hack that writes its names in small letters has changed the words too."""
    from .own_menus import _esc, decode
    d, c = Path(tree) / "src/data/easy_chat", Path(tree) / "src/easy_chat.c"
    if "sEasyChatGroups" not in o.symbols or not d.is_dir() or not c.exists():
        return None
    s = lambda rom, a: decode(rom[a:rom.find(b"\xff", a) + 1]) if 0 <= rom.find(b"\xff", a) - a < 30 else None
    old, new = {}, {}
    for rom, out, at in ((o.base, old, o.symbols["sEasyChatGroups"][0] - 0x8000000), (o.hack, new, o.follow(o.symbols["sEasyChatGroups"][0]))):
        for g in range(1, 21):
            words_, n = struct.unpack_from("<IH", rom, at + 8 * g)
            if g in (18, 19) or not 0x8000000 <= words_ < 0x8000000 + len(rom) or n > 200:
                continue
            for i in range(n):
                p = struct.unpack_from("<I", rom, words_ - 0x8000000 + 12 * i)[0] - 0x8000000
                if 0 <= p < len(rom) and (w := s(rom, p)):
                    out[g, i] = w
    small = sum(w != w.upper().replace("É", "é") for w in new.values())
    n, lower = 0, small * 2 > len(new)
    if small and not lower:      # a tool that put names in small letters all over the ROM caught some words in passing ("NIce", "PlayED"):
        return None              # the capitals are what the hack's author had there
    change: dict[str, set] = {}
    for k, w in new.items():
        if k in old and old[k] != w:
            change.setdefault(old[k], set()).add(w)
    change = {k: v.pop() for k, v in change.items() if len(v) == 1}
    if not lower and not change:
        return None
    for f in d.glob("easy_chat_group_*.h"):
        t = f.read_text()

        def one(m):
            nonlocal n
            w = change.get(m[1])
            n += w is not None
            return m[0] if w is None else f'.text = COMPOUND_STRING("{_esc(w)}")'
        u = re.sub(r'\.text = COMPOUND_STRING\("([^"]*)"\)', one, t)
        if u != t and not dry_run:
            f.write_text(u)
    if lower:
        t = c.read_text()
        u = t.replace("resultStr = StringCopyUppercase(dest, GetEasyChatWord(groupId, index));", "resultStr = StringCopy(dest, GetEasyChatWord(groupId, index));")
        if u != t and not dry_run:
            c.write_text(u)
    return f"easy chat: {n} words as the game spells them"
