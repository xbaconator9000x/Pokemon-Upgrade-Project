"""A line of its own for Hard Mode on the options screen, above CANCEL.

The game's own routines for that screen are copied to free space, all of them, and the copy differs in three ways: the lines are drawn a
little closer together, so that eight fit where seven were; the last one goes one place down; and the keys go through a routine of ours first,
which looks after the new line. The setting is a bit of the save block that the games leave empty."""
from __future__ import annotations

import json
import struct
from collections import Counter
from pathlib import Path

from .. import text
from .switch import BASE, NoSwitch, Routine, _copy, _loads, _starts, _whole, u16, u32

NEAR = 0x1800                                          # how far apart the routines of this screen are, at most


def _owner(d: bytes, load: int, word: int, known: dict) -> Routine | None:
    for s in _starts(d, load):
        if s not in known:
            try:
                known[s] = Routine(d, s)
            except (ValueError, IndexError, struct.error):
                known[s] = None
        r = known[s]
        if r and any(load in p.code and word in p.words for p in r.parts):
            return r
    return None


def _calls_of(d: bytes, lo: int, hi: int) -> dict:
    """target -> the calls to it from code between lo and hi"""
    out = {}
    for o in range(lo & ~1, hi - 4, 2):
        h, g = u16(d, o), u16(d, o + 2)
        if h >> 11 == 0x1E and g >> 11 == 0x1F:
            out.setdefault(o + 4 + (((h & 0x7FF) - 2 * (h & 0x400)) << 12) + 2 * (g & 0x7FF), []).append(o)
    return out


def _screens(d: bytes) -> list:
    """The options screens there are: where its lines' names are listed, the routine that writes them, {start: Routine} for all of its
    routines, and where it begins."""
    tables = [r - 16 for title in ("BUTTON MODE", "Button Mode", "Button mode") for _, _, refs in _whole(d, title) for r in refs]
    tables = [t for t in tables if all(u32(d, t + 4 * i) >> 24 in (8, 9) for i in range(7))]
    known, best = {}, []
    for t in tables:
        w = struct.pack("<I", BASE + t)
        i = -1
        while (i := d.find(w, i + 1)) >= 0:
            if i & 3:
                continue
            for q in _loads(d, i):
                r = _owner(d, q, i, known)
                if r:
                    best.append((t, r))
    out = []
    for t, r in {(t, r.start): (t, r) for t, r in best}.values():
        writer = r
        lo, hi = max(0, r.start - NEAR), r.start + NEAR
        calls, up, down, first = _calls_of(d, lo, hi), [r], {}, []

        def at(s):
            if s not in known:
                try:
                    known[s] = Routine(d, s)
                except (ValueError, IndexError, struct.error):
                    known[s] = None
            return known[s]
        # up: who uses the one that writes the names, and who uses that, to where it all starts
        seen = set()
        while up:
            r = up.pop()
            if r.start in seen:
                continue
            seen.add(r.start)
            users = [next((x for s in _starts(d, o) if (x := at(s)) and o in {c for p in x.parts for c in p.calls}), None) for o in calls.get(r.start, ())]
            w, i = struct.pack("<I", BASE + r.start + 1), lo - 1
            while (i := d.find(w, i + 1, hi + 1024)) >= 0:
                users += [_owner(d, q, i, known) for q in _loads(d, i)] if not i & 3 else []
            users = [x for x in users if x and x.start != r.start]
            up += users
            if not users:
                first.append(r)
        # and down again
        todo = list(first)
        while todo:
            r = todo.pop()
            if r.start in down:
                continue
            down[r.start] = r
            for p in r.parts:
                for x in [*p.calls.values()] + [u32(d, w) - BASE - 1 for w in p.words if u32(d, w) & 1]:
                    if lo <= x < hi and not x & 1:
                        if at(x):
                            todo.append(at(x))
                        elif d[x + 1] == 0xB5:
                            raise NoSwitch("its options screen can't be copied")
        out.append({"names": t, "writer": writer, "all": down, "tops": [r.start for r in first]})
    return out


# ---- what those routines use ---------------------------------------------------------------------------------------------------------------

def _before(d: bytes, r: Routine):
    """(target, the instructions between it and the call or jump before it) of every call in a routine"""
    for p in r.parts:
        for o, t in p.calls.items():
            halves, k = [], o - 2
            while k in p.code and len(halves) < 14:
                h = u16(d, k)
                if h >> 11 in (0x1C, 0x1F) or h >> 12 == 0xD or h & 0xFF00 == 0x4700:
                    break
                halves.append(h)
                k -= 2
            yield t, halves[::-1]


def _args(halves: list) -> dict:
    """What is in the registers and on the stack as far as it's a plain number: {0..7: value, "s0", "s4", "s8": True}"""
    out = {}
    for h in halves:
        if h >> 11 == 4:                                 # movs rd, #n
            out[h >> 8 & 7] = h & 255
        elif h >> 11 == 0x12:                            # str rd, [sp, #n]
            out[f"s{(h & 255) * 4}"] = True
        elif h >> 11 == 9 or h >> 13 == 1 and h >> 11 != 5:
            out.pop(h >> 8 & 7, None)
        elif h >> 13 == 0 or h >> 10 == 0x10:
            out.pop(h & 7, None)
    return out


def _one(found, what: str) -> int:
    found = set(found)
    if len(found) != 1:
        raise NoSwitch(f"its options screen isn't built the usual way ({what})")
    return found.pop()


def _reads_keys(d: bytes, r: Routine, field: int) -> set:
    """The words W for which the routine does ldrh .., [W, #field]"""
    out = set()
    for p in r.parts:
        for o in p.code:
            h = u16(d, o)
            if h >> 11 == 0x11 and (h >> 6 & 31) * 2 == field:
                for k in range(o - 2, max(o - 24, p.start), -2):
                    g = u16(d, k)
                    if g >> 11 == 9 and g >> 8 & 7 == h >> 3 & 7:
                        v = u32(d, (k + 4 & ~3) + 4 * (g & 255))
                        if v >> 24 in (2, 3):
                            out.add(v)
                        break
    return out


def _words(d, r):
    return [u32(d, w) for p in r.parts for w in p.words]


def line(d: bytes) -> dict:
    """Everything that's needed to give Hard Mode its own line, or NoSwitch."""
    found = [s for s in _screens(d) if len(s["tops"]) == 1]
    ours = {r for title in ("BUTTON MODE", "Button Mode", "Button mode") for _, _, q in _whole(d, title) for r in q}
    style = {r for title in ("BATTLE STYLE", "Battle Style", "Battle style") for _, _, q in _whole(d, title) for r in q}
    if len(found) != 1 or len(style) > len(ours):        # a menu of the hack's own
        raise NoSwitch("its options screen is the hack's own")
    s = found[0]
    everything = s["all"]
    calls = {r.start: [(t, _args(h)) for t, h in _before(d, r)] for r in everything.values()}
    every = [x for c in calls.values() for x in c]
    prints = {t for t, a in calls[s["writer"].start] if "s8" in a and t not in everything}
    if len(prints) > 1:                                  # the choices are written with it as well
        prints &= {t for r, c in calls.items() if r != s["writer"].start for t, a in c if "s8" in a}
    use = {"print": _one(prints, "print"),
           "setreg": _one([t for t, a in every if a.get(0) == 0x44 and t not in everything], "window")}
    firered = any(_reads_keys(d, r, 0x30) for r in everything.values())                                    # Emerald's goes by new presses only
    if firered:
        keys = _one([r.start for r in everything.values() if _reads_keys(d, r, 0x30)], "keys")
        use["keys"] = _one(_reads_keys(d, everything[keys], 0x30), "keys")
        near = {v for v in _words(d, everything[keys]) if v >> 24 in (2, 3)} - {use["keys"]}
        use["state"] = _one(near & set(_words(d, everything[s["tops"][0]])), "state")
        draw = _one([r for r, c in calls.items() if any(t == use["print"] for t, _ in c) is False and any("s8" in a for _, a in c) and any("s4" in a and "s8" not in a and a.get(0) == 1 for _, a in c)], "choices")
        use["print3"] = _one([t for t, a in calls[draw] if "s8" in a], "choices")
        use["fill"] = _one([t for t, a in calls[draw] if "s4" in a and "s8" not in a and a.get(0) == 1], "choices")
        use["copy"] = _one([t for t, a in calls[draw] if a.get(0) == 1 and a.get(1) == 3 and "s4" not in a], "copy")
        colours = [v - BASE for v in _words(d, everything[draw]) if v >> 24 in (8, 9) and all(c < 16 for c in d[v - BASE:v - BASE + 3]) and d[v - BASE] == 0]
        use["colour"] = BASE + _one(colours, "colours")
    else:
        # the first routine hands a small one to the game as a task, and that one hands over to the one with the keys
        within = lambda r: {v - BASE - 1 for v in _words(d, r) if v & 1 and v - BASE - 1 in everything}          # noqa: E731
        fade, keys = _one([(a, b) for a in within(everything[s["tops"][0]]) for b in within(everything[a]) if _reads_keys(d, everything[b], 0x2E)], "keys")
        use["keys"] = _one(_reads_keys(d, everything[keys], 0x2E), "keys")
        use["state"] = _one([v for v in _words(d, everything[fade]) if v >> 24 in (2, 3) and {v, v + 8} & set(_words(d, everything[keys]))], "tasks")
        use["copy"] = _one([t for t, a in calls[keys] if a.get(0) == 1 and a.get(1) == 2], "copy")
    title = d[u32(d, s["names"] + 16) - BASE:][:16]
    lower = any(0xD5 <= c <= 0xEE for c in title[:title.index(0xFF)])
    return {"kind": "firered" if firered else "emerald", "use": use, "keys": keys, "all": everything, "top": s["tops"][0], "lower": lower}


_CODE = json.loads((Path(__file__).parents[1] / "data" / "hard_menu.json").read_text())
_ORDER = (None, "block", "keys", "print", "setreg", "copy", "theirs", "name", "off", "on", "state", "print3", "fill", "colour")     # AT(n) in menu.c


def size_of(p: dict) -> int:
    if p["kind"] == "page":
        return len(_CODE["page"]["code"]) // 2 + 8
    return sum(r.size + 16 for r in p["all"].values()) + len(_CODE[p["kind"]]["code"]) // 2 + 64


def install(out: bytearray, d: bytes, p: dict, at: int, block: int) -> bytes:
    """The screen's routines and ours for `at` (a multiple of 4), with the jump to them put in `out`."""
    if p["kind"] == "page":
        return _install_page(out, p, at, block)
    ours, use = _CODE[p["kind"]], p["use"]
    b, starts = bytearray(bytes.fromhex(ours["code"])), {}
    # where everything goes
    o = at + len(b)
    for s, r in sorted(p["all"].items()):
        o += -(o - s) % 4
        starts[s] = o
        o += len(_copy(d, r, o, lambda v: v))
    o = o + 3 & ~3
    words = [text.encode(w if p["lower"] else w.upper()) for w in ("Hard Mode", "Off", "On")]
    use |= {"block": block, "theirs": BASE + starts[p["keys"]] + 1, "name": BASE + o, "off": BASE + o + len(words[0]), "on": BASE + o + len(words[0] + words[1])}
    code = {k: use[k] | 1 if k in ("theirs",) else BASE + use[k] + 1 if k in ("print", "setreg", "copy", "print3", "fill") else use[k] for k in _ORDER if k in use}
    for k, (n, more) in ours["words"].items():
        struct.pack_into("<I", b, int(k), (code[_ORDER[n]] if n else BASE + at) + more)
    mine = {use[k]: at + ours["starts"]["my_" + k] for k in ("print", "setreg", "print3", "fill") if k in use}
    mine[p["keys"]] = at + ours["starts"]["my_keys"]
    go = lambda t: BASE + mine.get(t, starts.get(t, t)) + 1                                             # noqa: E731
    moved = lambda v: go(v - BASE - 1) if v & 1 and v - BASE - 1 in starts else v                         # noqa: E731
    for s, r in sorted(p["all"].items()):
        b += bytes(starts[s] - at - len(b)) + _copy(d, r, starts[s], moved, go)
    b += bytes(o - at - len(b)) + b"".join(words)
    s = p["top"]
    if s % 4:
        struct.pack_into("<H", out, s, 0x46C0)
        s += 2
    struct.pack_into("<2HI", out, s, 0x4B00, 0x4718, BASE + starts[p["top"]] + 1)                        # ldr r3, =there; bx r3
    return bytes(b)


# ---- a page in front of it, for the games that have an options screen of their own ----------------------------------------------------------

SPARE = (0x1B, 0x80)                                   # a byte in the Pokédex's part of the save that no game reads; hacks use the bits by the options


def page(d: bytes) -> dict:
    """What a page before the options needs, or NoSwitch. Every game has a list for its START menu, a text and a routine for each line, and
    OPTION's routine names the screen it opens and the way back, which it shares with the others."""
    found = {}
    for word in ("OPTION", "Option", "OPTIONS", "Options"):
        for _, _, refs in _whole(d, word):
            for r in refs:
                row = lambda k: 0 <= k < len(d) - 8 and u32(d, k) >> 24 in (8, 9) and u32(d, k + 4) >> 24 in (8, 9) and u32(d, k + 4) & 1 and u32(d, k + 4) - BASE < len(d)          # noqa: E731
                step = next((n for n in (8, 12, 16, 20, 24) if row(r) and row(r - n) and row(r + n)), 0)               # some keep more than those two
                if not step:
                    continue
                first, last = r, r
                while row(first - step) and r - first < 25 * step:
                    first -= step
                while row(last + step) and last - r < 25 * step:
                    last += step
                others = set()
                for k in range(first, last + step, step):
                    if u32(d, k + 4) != u32(d, r + 4):
                        try:
                            others |= set(_words(d, Routine(d, u32(d, k + 4) - BASE - 1)))
                        except (ValueError, IndexError, struct.error):
                            continue
                try:
                    opens = Routine(d, u32(d, r + 4) - BASE - 1)
                except (ValueError, IndexError, struct.error):
                    continue
                code = {v for v in _words(d, opens) if v & 1 and v >> 24 in (8, 9) and v - BASE < len(d)}
                back, screen = code & others, code - others
                # gMain: where it puts the way back, 8 bytes in; or further in, where a game has it in another order
                main = {(v, n) for v in _words(d, opens) if v >> 24 in (2, 3) for n in (8, *range(12, 64, 4)) if _puts(d, opens, v, n)}
                if len(back) == len(screen) == len(main) == 1:
                    found[opens.start] = (screen.pop(), back.pop(), main.pop(), opens)
    if len(found) != 1:
        raise NoSwitch("the way from its START menu to the options couldn't be found")
    screen, back, (main, at), opens = found.popitem()[1]
    keys, state = (0x2E, 0x438) if at == 8 else _fields(d, main)
    places = [w for p in opens.parts for w in p.words if u32(d, w) == screen]
    return {"kind": "page", "options": screen, "back": back, "main": main + at - 4, "keys": main + keys, "state": main + state, "places": places}


def _fields(d: bytes, main: int) -> tuple[int, int]:
    """Where gMain has the keys just pressed and the number of the step a screen is at: what the code reads most as a halfword, and as a byte."""
    half, byte, i, w = Counter(), Counter(), -1, struct.pack("<I", main)
    while (i := d.find(w, i + 1)) >= 0:
        for q in _loads(d, i) if not i & 3 else ():
            for o in range(q + 2, q + 14, 2):
                h = u16(d, o)
                if h >> 11 == 9 and h >> 8 & 7 == d[q + 1] & 7:
                    break
                if h >> 3 & 7 == d[q + 1] & 7:
                    if h >> 11 == 0x11:
                        half[(h >> 6 & 31) * 2] += 1
                    elif h >> 11 == 0x0F:
                        byte[h >> 6 & 31] += 1
    if not half or not byte or half.most_common(1)[0][1] < 50 or byte.most_common(1)[0][1] < 30:
        raise NoSwitch("what its screens keep in common couldn't be found")
    return half.most_common(1)[0][0], byte.most_common(1)[0][0]


def _puts(d: bytes, r: Routine, base: int, field: int) -> bool:
    """Whether the routine does str .., [base, #field]"""
    for p in r.parts:
        for o in p.code:
            h = u16(d, o)
            if h >> 11 == 12 and (h >> 6 & 31) * 4 == field:
                for k in range(o - 2, max(o - 40, p.start - 2), -2):
                    g = u16(d, k)
                    if g >> 11 == 9 and g >> 8 & 7 == h >> 3 & 7:
                        if u32(d, (k + 4 & ~3) + 4 * (g & 255)) == base:
                            return True
                        break
    return False


def _install_page(out: bytearray, p: dict, at: int, block: int) -> bytes:
    ours = _CODE["page"]
    b = bytearray(bytes.fromhex(ours["code"]))
    code = (BASE + at, block, p["main"], p["options"], p["back"], *SPARE, p["keys"], p["state"])                                # AT(n) in page.c
    for k, (n, more) in ours["words"].items():
        struct.pack_into("<I", b, int(k), code[n] + more)
    for w in p["places"]:
        struct.pack_into("<I", out, w, BASE + at + ours["starts"]["my_page"] + 1)
    return bytes(b)
