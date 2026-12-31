"""Battle messages in the hack's own words.

The expansion rewrote nearly every battle message in the style of the newer games ("You encountered a wild X!", "The opposing X"). A
FireRed hack keeps its messages in one table (gBattleStringsTable) and a set of loose strings next to it, so what the player reads in the
hack can be looked up message by message and put in the expansion's place.

The two engines do not always fill a message's blanks the same way: the Pokemon the original calls the target may be the "scripting"
one here. `_blanks` works out what each blank is called in the expansion from the two unmodified wordings, `ROLES` lists the messages
where that takes knowing the battle script. A message whose blanks cannot be matched keeps the expansion's words and is reported.
Messages only the expansion has (newer moves and abilities) keep theirs; they pick up the hack's "Foe" and "Wild" and stat names.
"""
from __future__ import annotations

import difflib
import json
import re
import struct
import zlib
from pathlib import Path

from . import text
from .resolve_strings import _KANA, _esc, _followed, _references

RETAIL_END = 0x71A000        # FireRed uses the ROM up to about here
DATA = Path(__file__).parent / "data" / "fr_battle_text.json"
FILE = "src/battle_message.c"
MARK = "UpcRewrapWideLines"

_FD = ("BUFF1 BUFF2 COPY_VAR_1 COPY_VAR_2 COPY_VAR_3 PLAYER_MON1_NAME OPPONENT_MON1_NAME PLAYER_MON2_NAME OPPONENT_MON2_NAME "
       "LINK_PLAYER_MON1_NAME LINK_OPPONENT_MON1_NAME LINK_PLAYER_MON2_NAME LINK_OPPONENT_MON2_NAME ATK_NAME_WITH_PREFIX_MON1 ATK_PARTNER_NAME "
       "ATK_NAME_WITH_PREFIX DEF_NAME_WITH_PREFIX EFF_NAME_WITH_PREFIX ACTIVE_NAME_WITH_PREFIX SCR_NAME_WITH_PREFIX CURRENT_MOVE LAST_MOVE "
       "LAST_ITEM LAST_ABILITY ATK_ABILITY DEF_ABILITY SCR_ABILITY EFF_ABILITY TRAINER1_CLASS TRAINER1_NAME LINK_PLAYER_NAME LINK_PARTNER_NAME "
       "LINK_OPPONENT1_NAME LINK_OPPONENT2_NAME LINK_SCR_TRAINER_NAME PLAYER_NAME TRAINER1_LOSE_TEXT TRAINER1_WIN_TEXT 26 PC_CREATOR_NAME "
       "ATK_PREFIX1 DEF_PREFIX1 ATK_PREFIX2 DEF_PREFIX2 ATK_PREFIX3 DEF_PREFIX3 TRAINER2_LOSE_TEXT TRAINER2_WIN_TEXT BUFF3").split()
# Ruby and Sapphire have other numbers
RUBYS = [x for x in _FD[:37] if not x.startswith("COPY_VAR") and x != "TRAINER1_WIN_TEXT"] + ("26 PC_CREATOR_NAME ATK_PREFIX1 DEF_PREFIX1 ATK_PREFIX2 DEF_PREFIX2 ATK_PREFIX3 DEF_PREFIX3 BUFF3").split()
_MORE = {0x34: "BUFF3", 0x37: "ATK_TEAM1", 0x38: "ATK_TEAM2", 0x3A: "DEF_NAME"}     # blanks the Complete FireRed Upgrade added

# messages the expansion uses for something else, or whose blanks it fills with something else
SKIP = {"PKMNSXMADEYINEFFECTIVE", "DONTLEAVEBIRCH", "STATROSE", "STATFELL", "STATSHARPLY", "STATHARSHLY", "USINGITEMSTATOFPKMNROSE", "TRAINER1LOSETEXT",
        "PKMNGOTFREE", "PLAYERWHITEOUT2", "PLAYERPAIDPRIZEMONEY"}
# expansion message -> the hack's message that says the same under another name
ALSO = {"BATTLERFAINTED": "TARGETFAINTED", "BATTLERAVOIDEDATTACK": "ATTACKMISSED", "GOTCHAPKMNCAUGHTPLAYER": "GOTCHAPKMNCAUGHT",
        "GOTCHAPKMNCAUGHTWALLY": "GOTCHAPKMNCAUGHT2", "PKMNGOTFREE": "PKMNFREEDFROM", "ITDOESNTAFFECTSCR": "ITDOESNTAFFECT"}
OURS = {"sText_WildPkmnAppeared2": "sText_LegendaryPkmnAppeared"}      # a loose string's name in the expansion, where it is another one
# who is who, where both engines name two Pokemon: role in FireRed -> role in the expansion (or the blank that holds the name)
_HOLD = {"DEF": "EFF", "ATK": "SCR"}
ROLES = {"PKMNSQUEEZEDBYBIND": _HOLD, "PKMNWRAPPEDBY": _HOLD, "PKMNCLAMPED": _HOLD, "PKMNCOPIEDSTATCHANGES": {"ATK": "SCR", "DEF": "EFF"},
         "PKMNSTOLEITEM": {"ATK": "ATK", "DEF": "BUFF2"}, "PKMNKNOCKEDOFF": {"ATK": "ATK", "DEF": "EFF"}, "PKMNSNATCHEDMOVE": {"DEF": "ATK", "SCR": "SCR"},
         "PKMNTOOKFOE": {"ATK": "ATK", "DEF": "DEF"}, "PKMNIDENTIFIED": {"ATK": "ATK", "DEF": "DEF"}, "PKMNWASMADEDROWSY": {"ATK": "ATK", "DEF": "DEF"},
         "PKMNSXINFATUATEDY": {"ATK": "ATK", "DEF": "DEF"}, "PKMNTRACED": {"SCR": "SCR"}, "BATTLERAVOIDEDATTACK": {"ATK": "ATK"}}
_ROLE = re.compile(r"^(ATK|DEF|EFF|SCR|ACTIVE)_(NAME_WITH_PREFIX2?|ABILITY|PREFIX\d|TEAM\d|NAME)$")
_BLANK = re.compile(r"\{B_(\w+)\}")
# always filled from the state of the battle, whatever the message
_ALWAYS = {"PLAYER_NAME", "TRAINER1_CLASS", "TRAINER1_NAME", "CURRENT_MOVE", "PLAYER_MON1_NAME", "PLAYER_MON2_NAME", "OPPONENT_MON1_NAME", "OPPONENT_MON2_NAME"}


def _bytes(rom: bytes, off: int) -> bytes | None:
    e = rom.find(b"\xff", off, off + 600) if 0 <= off < len(rom) else -1
    return rom[off:e + 1] if e >= 0 else None


def decode(data: bytes, sounds: dict, codes: list[str] | None = None) -> str | None:
    """A battle message as the expansion writes it; None when it holds a code FireRed does not have."""
    out, i, run = [], 0, b""

    def flush():
        nonlocal run
        s, bad = text.to_source(run + b"\xff", song=lambda n: sounds.get(str(n)))
        out.append(s)
        run = b""
        return not bad
    while i < len(data) and data[i] != 0xFF:
        if data[i] == 0xFD:
            if not flush() or i + 1 >= len(data) or data[i + 1] >= len(codes or _FD) and (codes or data[i + 1] not in _MORE):
                return None
            c = data[i + 1]
            name = codes[c] if codes else _MORE[c] if c in _MORE else _FD[c]
            out.append("{" + name.replace("COPY_VAR", "STR_VAR") + "}" if name.startswith("COPY_VAR") else "{B_" + name + "}")
            i += 2
            continue
        n = 1
        if data[i] == 0xFC and i + 1 < len(data):
            n = 2 + text._FC_ARGS.get(data[i + 1], 0)
        run += data[i:i + n]
        i += n
    return "".join(out) if flush() else None


def _blanks(name: str, was: str, ours: str) -> dict | None:
    """FireRed's blanks in the unmodified message -> what the expansion's version of the message calls them."""
    fr, ex = set(_BLANK.findall(was)), set(_BLANK.findall(ours))
    role = _role
    a, b = {role(x) for x in fr} - {None}, {role(x) for x in ex} - {None}
    who = ROLES.get(name)
    if who is None:
        if a <= b:
            who = {x: x for x in a}
        elif len(a) == 1 and len(b) == 1:
            who = {next(iter(a)): next(iter(b))}
        elif a <= {"ATK"} and b and any(x.startswith("ATK_") for x in ex):
            who = {"ATK": "ATK"}
        else:
            return None
    out = {}
    for x in fr:
        m = _ROLE.match(x)
        if m:
            to = who.get(m.group(1))
            if to is None:
                return None
            if m.group(2) == "ABILITY" and "BUFF1" in ex and "BUFF1" not in fr and not any(y.endswith("_ABILITY") for y in ex):
                out[x] = "BUFF1"          # the ability's name is handed over instead of looked up
            else:
                out[x] = to if to.startswith("BUFF") else f"{to}_{m.group(2)}"
        elif x == "OPPONENT_MON1_NAME" and "DEF_NAME" in ex:
            out[x] = "DEF_NAME"           # the one that was caught
        elif x in ("TRAINER1_CLASS", "TRAINER1_NAME") and "ATK_TRAINER_NAME_WITH_CLASS" in ex:
            out[x] = "ATK_" + x.replace("1", "")
        elif x in ex or x in _ALWAYS:
            out[x] = x
        else:
            return None
    return out


def _role(b: str) -> str | None:
    m = _ROLE.match(b)
    return m.group(1) if m else None


def _put(words: str, blanks: dict | None, ours: str) -> str | None:
    used, ex = set(_BLANK.findall(words)), set(_BLANK.findall(ours))
    blanks = {**{x: x for x in _ALWAYS}, **(blanks or {})}
    if used - set(blanks):
        one = {_role(v) for k, v in blanks.items() if _role(k)}
        if len(one) == 1 and len({_role(x) for x in used} - {None}) == 1 and all(x in blanks or _role(x) for x in used):
            to = one.pop()                # the hack's script fills it from the other side; it is still the only one named
            return _BLANK.sub(lambda m: "{B_" + (blanks.get(m.group(1)) or f"{to}_{_ROLE.match(m.group(1)).group(2)}") + "}", words)
        if any(x not in ex and x not in _ALWAYS and (_role(x) is None or _role(x) not in {_role(y) for y in ex}) for x in used):
            return None
        blanks = {x: x for x in used}     # a hack with the newer engines' battle scripts fills them the expansion's way already
    return _BLANK.sub(lambda m: "{B_" + blanks[m.group(1)] + "}", words)


def collect(hack: bytes, base: bytes, map_text: str) -> dict:
    """{"table": {name: (original words, hack's words)}, "texts": {...}}; words are None where the hack's cannot be read."""
    d = json.loads(DATA.read_text())
    m = re.search(r"^\s+0x0*([0-9a-f]{8})\s+gBattleStringsTable\s*$", map_text, re.M)
    if not m:
        return {}
    at = int(m.group(1), 16) - 0x08000000
    key = struct.pack("<I", at + 0x08000000)
    spots, i = [], base.find(key)
    while i >= 0:
        if not i & 3:
            spots.append(i)
        i = base.find(key, i + 1)
    n = max(v[0] for v in d["table"].values()) + 1

    def table(t: int) -> bool:
        return not t & 3 and 0 <= t < len(hack) - 4 * n and all(0 <= p - 0x08000000 < len(hack) for p in struct.unpack_from(f"<{n}I", hack, t))
    tables = [t for i in spots if i + 4 <= len(hack) and table(t := int.from_bytes(hack[i:i + 4], "little") - 0x08000000)]
    where = max(tables, key=tables.count) if tables else at
    snd = d["sounds"]

    def pair(b, h, gone=False):
        was, new = decode(b, snd), h and decode(h, snd)
        if gone and new == "":
            return was, ""
        if was is None or new is None or _KANA.search(new) and not _KANA.search(was) or re.search("[A-Za-z]", was) and not re.search("[A-Za-z]", new):
            return was, None
        return was, new
    out = {"table": {}, "texts": {}}
    for name, (idx, crc) in d["table"].items():
        b = _bytes(base, struct.unpack_from("<I", base, at + 4 * idx)[0] - 0x08000000)
        if b is None or zlib.crc32(b) != crc:
            continue
        out["table"][name] = pair(b, _bytes(hack, struct.unpack_from("<I", hack, where + 4 * idx)[0] - 0x08000000) if table(where) else None, gone=True)
    offs = {name: at + rel for name, (rel, crc) in d["texts"].items() if (b := _bytes(base, at + rel)) and zlib.crc32(b) == crc}
    refs = _references(base, set(offs.values()))
    for name, off in offs.items():
        h = _followed(base, hack, off, refs.get(off, []), name) or _bytes(hack, off)
        to = [int.from_bytes(hack[i:i + 4], "little") - 0x08000000 for i in refs.get(off, [])]
        empty = "Prefix" in name and to and all(v == to[0] for v in to) and hack[to[0]:to[0] + 1] == b"\xff"
        if empty:
            h = b"\xff"
        out["texts"][name] = pair(_bytes(base, off), h, gone=empty)     # some hacks blank "Foe " and "Wild "
    _own_loader(hack, base, offs, out["texts"])
    return out


# the expansion says "rose sharply", FireRed "sharply rose!": the adverb is a string of its own in both
def _own_loader(hack: bytes, base: bytes, offs: dict[str, int], texts: dict) -> None:
    """A hack that wrote its own version of the routine for the start of a battle (the Complete FireRed Upgrade does) keeps its messages
    beside that routine, and FireRed's lie there unused. Its pool of addresses still names some of FireRed's, which is how it is found."""
    pool: dict[int, bytes] = {}
    for off in offs.values():
        key = struct.pack("<I", off + 0x08000000)
        i = hack.find(key, RETAIL_END)
        while i >= 0:
            if not i & 3:
                pool.update((v, b"") for v in struct.unpack_from("<128I", hack, max(i - 256, 0)) if i + 256 <= len(hack) and 0x08000000 < v < 0x08000000 + len(hack))
            i = hack.find(key, i + 1)
    used = {v - 0x08000000 for v in pool}
    if sum(o in used for o in offs.values()) < 4:
        return
    snd = json.loads(DATA.read_text())["sounds"]
    there = {w for v in used if v >= RETAIL_END and (b := _bytes(hack, v)) and 6 < len(b) < 200 and (w := decode(b, snd))}
    tail = lambda w: re.search(r"(?:\\p|\{PAUSE \d+\})?$", w).group(0)
    plain = lambda w: _BLANK.sub("#", w)
    for name, off in offs.items():
        was, words = texts[name]
        if off in used or was != words or not was or not _BLANK.search(was):
            continue
        near = [(difflib.SequenceMatcher(None, plain(was).lower(), plain(w).lower()).ratio(), w) for w in there
                if _BLANK.findall(w) == _BLANK.findall(was) and tail(w) == tail(was)]
        if near and max(near)[0] > (0.2 if len(near) == 1 else 0.45):
            texts[name] = (was, max(near)[1])


_STATS = [("[STRINGID_STATROSE]", "ATTACKERSSTATROSE", "STATROSE"), ("[STRINGID_STATFELL]", "ATTACKERSSTATFELL", "STATFELL")]

REWRAP = """// A message in the game's own words keeps its own line breaks, unless a longer name than the old games had pushes a line out of the box.
static void UpcRewrapWideLines(u8 *str, u32 fontId)
{
    u8 *page = str, *line = str, *p = str;
    bool32 wide = FALSE;

    while (TRUE)
    {
        u8 c = *p;

        if (c == EXT_CTRL_CODE_BEGIN)
        {
            p += 1 + GetExtCtrlCodeLength(p[1]);
            continue;
        }
        if (c == EOS || c == CHAR_NEWLINE || c == CHAR_PROMPT_SCROLL || c == CHAR_PROMPT_CLEAR)
        {
            *p = EOS;
            if (GetStringWidth(fontId, line, 0) > BATTLE_MSG_MAX_WIDTH + 4)
                wide = TRUE;
            if (c == EOS || c == CHAR_PROMPT_CLEAR)
            {
                if (wide)
                    StripLineBreaks(page);
                wide = FALSE;
                page = p + 1;
            }
            *p = c;
            line = p + 1;
            if (c == EOS)
                return;
        }
        p++;
    }
}

"""


def _set(t: str, head: str, new: str) -> tuple[str, bool]:
    """Replace the literal of `[STRINGID_X] = COMPOUND_STRING("...")` or `name[] = _("...")`. A table entry that names a string
    changes that string, or gets its own when several entries share it."""
    if head.startswith("["):
        m = re.search(re.escape(head) + r"\s*=\s*(\w+)\s*,", t)
        if m and len(re.findall(r"=\s*" + m.group(1) + r"\s*,", t)) == 1:
            return _set(t, m.group(1), new)      # other files may use the string by its name
        n, k = re.subn(re.escape(head) + r"(\s*=\s*)(?:COMPOUND_STRING\(\"(?:[^\"\\]|\\.)*\"\)|\w+)(?=\s*,)", lambda m: head + m.group(1) + 'COMPOUND_STRING("' + _esc(new) + '")', t, count=1)
    else:
        n, k = re.subn(r"(\b" + head + r"\[\]\s*=\s*_\(\s*)\"(?:[^\"\\]|\\.)*\"", lambda m: m.group(1) + '"' + _esc(new) + '"', t, count=1)
    return n, bool(k)


def _get(t: str, head: str) -> str | None:
    m = re.search((re.escape(head) if head.startswith("[") else r"\b" + head + r"\[\]") + r"\s*=\s*(?:(?:COMPOUND_STRING|_)\(\"((?:[^\"\\]|\\.)*)\"\)|(\w+)\s*,)", t)
    if not m:
        return None
    return m.group(1) if m.group(1) is not None else _get(t, m.group(2))


def collect_ruby(ref, songs: dict) -> dict:
    """The same of a Ruby or Sapphire game (ref: emerald_base.Ref); `songs`: its numbers -> the expansion's names."""
    d = json.loads((DATA.parent / "rs_battle_text.json").read_text())
    snd = {k: v for k, v in songs.items() if v[0] != "?"}
    out: dict = {"table": {}, "texts": {}}
    a, b = ref.at["gBattleStringsTable"], ref.symbol("gBattleStringsTable")

    def pair(o: int | None, h: int | None):
        x, y = (o is not None and _bytes(ref.base.data, o)), (h is not None and _bytes(ref.hack.data, h))
        was, new = decode(x, snd, RUBYS) if x else None, decode(y, snd, RUBYS) if y else None
        if was is None or new is None or _KANA.search(new) or re.search("[A-Za-z]", was) and not re.search("[A-Za-z]", new):
            return was, None
        return was, new
    for name, i in d["table"].items():
        out["table"][name] = pair(ref.base.ptr_at(a + 4 * i), ref.hack.ptr_at(b + 4 * i))
    for name, sym in d["texts"].items():
        if sym in ref.at:
            out["texts"][name] = pair(ref.at[sym], ref.symbol(sym))
    return out


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False, found: dict | None = None) -> dict:
    """Rewrite the tree's battle messages. Returns {"written": [...], "kept": [...]} (kept: the expansion's words stay)."""
    f = Path(tree) / FILE
    rep = {"written": [], "kept": []}
    if not f.exists():
        return rep
    t, found = f.read_text(), found or collect(hack, base, map_text)
    if not found or MARK in t:
        return rep
    plain = t                             # the expansion's own wording, to read the blanks from

    def write(head: str, name: str, words: str | None, was: str | None) -> None:
        nonlocal t
        ours = _get(plain, head)
        if ours is None or was is None or not re.search("[A-Za-z]", was):
            return
        new = _put(words, _blanks(name, was, ours), ours) if words is not None else None
        if new is None:
            rep["kept"].append(name)
            return
        t, ok = _set(t, head, new)
        rep["written" if ok else "kept"].append(name)

    table, texts = found["table"], found["texts"]
    for name, (was, words) in table.items():
        if name not in SKIP:
            write(f"[STRINGID_{name}]", name, words, was)
    for name, src in ALSO.items():
        if src in table:
            write(f"[STRINGID_{name}]", name, table[src][1], table[src][0])

    # stat changes: "X's ATTACK / sharply rose!"
    word = lambda k: (table.get(k) or (None, None))[1]
    up, down = word("STATSHARPLY"), word("STATHARSHLY")
    if all(word(k) for _, a, b in _STATS for k in (a, b)) and up and down and "{" not in up + down:
        for head, whole, verb in _STATS:
            w = word(whole)
            if set(_BLANK.findall(w)) <= {"ATK_NAME_WITH_PREFIX", "BUFF1", "BUFF2"} and "{B_BUFF2}" in w and "{" not in word(verb):
                w = w.replace("{B_ATK_NAME_WITH_PREFIX}", "{B_SCR_NAME_WITH_PREFIX}").replace("{B_BUFF2}", "{B_BUFF2}" + word(verb))
                t, ok = _set(t, head, w)
                rep["written" if ok else "kept"].append(verb)
                if verb == "STATROSE" and _get(plain, "gText_DefendersStatRose"):
                    t, _ = _set(t, "gText_DefendersStatRose", w.replace("{B_SCR_", "{B_DEF_"))
        # the adverb now ends in the space instead of starting with it; put it right in the messages only the expansion has
        t, _ = _set(t, "gText_StatSharply", up)
        t, _ = _set(t, "gText_drastically", "drastically ")
        t, _ = _set(t, "[STRINGID_STATHARSHLY]", down)
        t = re.sub(r"\{B_LAST_ITEM\}\{B_BUFF2\} (boosted|lowered)", r"{B_LAST_ITEM} {B_BUFF2}\1", t)
        w = word("USINGITEMSTATOFPKMNROSE")
        if w and w.endswith("{B_BUFF2}") and set(_BLANK.findall(w)) <= {"LAST_ITEM", "BUFF1", "SCR_NAME_WITH_PREFIX", "BUFF2"}:
            t, ok = _set(t, "[STRINGID_USINGITEMSTATOFPKMNROSE]", w + word("STATROSE"))
            rep["written"].append("USINGITEMSTATOFPKMNROSE")

    # losing: the expansion splits the message in two ("dropped so much", then the black screen)
    for name, src in (("PLAYERWHITEOUT2_WILD", "PLAYERWHITEOUT2"), ("PLAYERWHITEOUT2_TRAINER", "PLAYERPAIDPRIZEMONEY")):
        w = word(src)
        if w and w.count(r"\p") and "{B_BUFF1}" in w and _get(plain, f"[STRINGID_{name}]") is not None:
            first, last = w.rsplit(r"\p", 1)
            if "{B_BUFF1}" in first and "{B_BUFF1}" not in last:
                t, _ = _set(t, f"[STRINGID_{name}]", first + r"\p")
                t, _ = _set(t, "[STRINGID_PLAYERWHITEOUT3]", last.replace("{PAUSE_UNTIL_PRESS}", ""))
                rep["written"].append(name)

    for name, (was, words) in texts.items():
        ours = _get(plain, OURS.get(name, name))
        if ours is None or was is None or words is None or name == "gText_BattleWallyName" or not re.search("[A-Za-z!]", was):
            continue
        if name == "sText_AttackerUsedX":
            end = (texts.get("sText_ExclamationMark") or ("!", "!"))[1] or "!"
            if set(_BLANK.findall(words)) == {"ATK_NAME_WITH_PREFIX", "BUFF2"}:
                t, _ = _set(t, name, words.replace("{B_BUFF2}", "{B_BUFF3}") + end)
                rep["written"].append(name)
            continue
        if name.startswith("gText_") and "{B_" not in was:
            lead = re.match(r"(?:\{[^}]*\})*", ours).group(0)      # colours are the port's
            words = lead + re.sub(r"^(?:\{[^}]*\})*", "", words)
            if name == "gText_BattleMenu":
                words = re.sub(r"\{CLEAR_TO \d+\}", "{CLEAR_TO 56}", words)
            if lead == words:
                continue
        elif name == "gText_WhatWillPkmnDo":
            if "{B_BUFF1}" not in ours or _BLANK.findall(words) != ["ACTIVE_NAME_WITH_PREFIX"]:
                rep["kept"].append(name)
                continue
            words = words.replace("ACTIVE_NAME_WITH_PREFIX", "BUFF1")
        else:
            fr, ex = set(_BLANK.findall(was)), set(_BLANK.findall(ours))
            ex |= {y for x in ("TRAINER1", "TRAINER2") if x + "_NAME_WITH_CLASS" in ex for y in (x + "_CLASS", x + "_NAME")}
            if fr - ex or set(_BLANK.findall(words)) - fr:
                rep["kept"].append(name)
                continue
        t, ok = _set(t, OURS.get(name, name), words)
        rep["written" if ok else "kept"].append(name)
        # the sentence start and the middle of a sentence have a string each here
        if name in ("sText_WildPkmnPrefix", "sText_FoePkmnPrefix"):
            t, _ = _set(t, name + "Lower", words)
        if name == "gText_SafariZoneMenu":
            lead = re.match(r"(?:\{[^}]*\})*", _get(plain, "gText_SafariZoneMenuFrlg") or "").group(0)
            t, _ = _set(t, "gText_SafariZoneMenuFrlg", lead + words)
        # a second trainer, which FireRed never has, speaks like the first
        if (other := {"sText_Trainer1SentOutPkmn2": "sText_Trainer2SentOutPkmn", "sText_Trainer1WithdrewPkmn": "sText_Trainer2WithdrewPkmn"}.get(name)):
            t, _ = _set(t, other, words.replace("TRAINER1", "TRAINER2"))

    brk = "    BreakStringAutomatic(dst, BATTLE_MSG_MAX_WIDTH, BATTLE_MSG_MAX_LINES, fontId, SHOW_SCROLL_PROMPT);"
    fn = re.search(r"^u32 BattleStringExpandPlaceholders\([^;{]*\)\s*\{", t, re.M)
    if brk in t and fn:
        t = t.replace(brk, "    UpcRewrapWideLines(dst, fontId);\n" + brk, 1)
        t = t[:fn.start()] + REWRAP + t[fn.start():]
    else:
        rep["kept"].append("(line breaks)")
    if not dry_run:
        f.write_text(t)
    return rep


MENU = bytes.fromhex("fc0505fc040d0e0f")                                 # {PALETTE 5}{COLOR_HIGHLIGHT_SHADOW ...}: how the menu's text starts


def _asked_anew(hack: bytes, base: bytes, at: int) -> bool:
    """Whether code of the hack's own names this address."""
    word, i = struct.pack("<I", at + 0x08000000), -1
    while (i := hack.find(word, i + 1)) >= 0:
        if i % 4 == 0 and base[i:i + 4] != word:
            return True
    return False


def menu_words(hack: bytes, base: bytes) -> list[str] | None:
    """Fight, Bag, Pokemon, Run in a menu text the hack added (CFRU keeps its own, so the original's place still has the old words)."""
    from . import text
    at = hack.find(MENU)
    while at >= 0:
        end = hack.find(b"\xff", at, at + 80)
        raw = hack[at:end] if end > 0 else b""
        if raw.count(b"\xfc\x13") == 2 and raw.count(b"\xfe") == 1 and _asked_anew(hack, base, at):
            words = re.split(rb"\xfc\x13.|\xfe", raw[len(MENU):], flags=re.S)
            if len(words) == 4 and not any(b"\xfc" in w for w in words):
                return [text.decode(w + b"\xff") for w in words]
        at = hack.find(MENU, at + 1)
    return None


def menu(hack: bytes, base: bytes, tree: Path, dry_run: bool = False) -> str | None:
    words, f = menu_words(hack, base), Path(tree) / FILE
    if not words or not f.exists() or not all(re.fullmatch(r"[A-Za-z\u00e9.' -]{1,9}", w) for w in words):
        return None
    t = f.read_text()
    new = 'const u8 gText_BattleMenu[] = _("%s{CLEAR_TO 56}%s\\n%s{CLEAR_TO 56}%s");' % tuple(words)
    u, n = re.subn(r'const u8 gText_BattleMenu\[\] = _\("[^"]*"\);', lambda m: new, t, count=1)
    if not n or u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "the battle menu says " + ", ".join(words)
