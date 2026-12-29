"""Which numbers in a script's variables are items, species or moves.

`additem 13` names its item, and the exporter writes the port's constant. `setvar 0x4001, 13` does not say what the 13 is, but a
few commands later, perhaps after a jump or in a shared routine, `additem 0x4001` does. The expansion numbers items its own way
(and species past Celebi), so a plain number left there gives the wrong prize. This follows each variable from the command that
sets it to the commands that use it, and back out to the comparisons on it.

`families(rom, scripts)` returns {offset of a setvar / setorcopyvar / compare_var_to_value command: "item" | "species" | "move"}.
A number that reaches two kinds of use, or none, is left out.
"""

from __future__ import annotations

from .translate import specials

RESULT, ITEM_ID = 0x800D, 0x800E

# command -> [(argument that may be a variable, what it names)]
USES = {
    **{c: [("itemId", "item")] for c in ("additem", "removeitem", "checkitemspace", "checkitem", "checkitemtype", "addpcitem", "checkpcitem")},
    "bufferitemname": [("item", "item")], "bufferitemnameplural": [("item", "item")],
    "givemon": [("species", "species"), ("item", "item")], "setwildbattle": [("species", "species"), ("item", "item")],
    **{c: [("species", "species")] for c in ("giveegg", "bufferspeciesname", "showmonpic", "playmoncry")},
    "buffermovename": [("move", "move")], "checkpartymove": [("move", "move")], "setmonmove": [("move", "move")],
}
# FireRed's specials that take one from a variable, or leave one there
SPECIAL_USES = {n: [(0x8004, "species")] for n in ("SetSeenMon", "DoesPlayerPartyContainSpecies", "PlayerPartyContainsSpeciesWithPlayerID",
                                                   "OpenMuseumFossilPic", "CloseMuseumFossilPic")}
SPECIAL_USES["CreateEnemyEventMon"] = [(0x8004, "species"), (0x8006, "item")]                 # Deoxys on Birth Island, Lugia and Ho-Oh
SPECIAL_GIVES = {"GetPartyMonSpecies": "species"}
NUMBER = "number"               # a use that says the value names nothing
OBTAIN_STDS = (0, 1, 8, 9)      # callstd: obtain, find, put away, receive: the item is in VAR_0x8000

# commands that leave VAR_RESULT as it was; anything else may write it
KEEPS_RESULT = {"nop", "nop1", "goto", "goto_if", "call", "call_if", "setvar", "addvar", "subvar", "copyvar", "setorcopyvar", "compare_var_to_value",
                "compare_var_to_var", "setflag", "clearflag", "checkflag", "playse", "waitse", "playfanfare", "waitfanfare", "playbgm", "savebgm",
                "fadedefaultbgm", "fadenewbgm", "message", "waitmessage", "closemessage", "lock", "lockall", "release", "releaseall", "faceplayer",
                "applymovement", "waitmovement", "removeobject", "addobject", "turnobject", "setobjectxy", "delay", "loadword", "loadbyte",
                "bufferspeciesname", "bufferitemname", "buffermovename", "buffernumberstring", "bufferstring", "bufferstdstring", "bufferpartymonnick",
                "bufferleadmonspeciesname", "bufferdecorationname", "bufferboxname", "bufferitemnameplural", "showmonpic", "hidemonpic", "playmoncry",
                "waitmoncry", "textcolor", "signmsg", "normalmsg", "waitbuttonpress", "showmoneybox", "hidemoneybox", "updatemoneybox", "showcoinsbox",
                "hidecoinsbox", "updatecoinsbox", "fadescreen", "fadescreenspeed", "waitstate", "return", "setwildbattle", "setobjectxyperm",
                "setobjectmovementtype", "removemoney", "addmoney", "drawboxtext", "erasebox", "drawbox", "setmetatile", "opendoor", "closedoor",
                "waitdooranim", "setmonmove", "setmonmetlocation", "setmonmodernfatefulencounter", "incrementgamestat", "loadhelp", "unloadhelp"}
SCRATCH_TOP = 0x4010            # 0x4000 to 0x400F are cleared on every map; the rest are saved


def _is_var(v: int) -> bool:
    return 0x4000 <= v < 0x5200 or 0x8000 <= v < 0x8020


class Flow:
    def __init__(self, rom, scripts: dict[int, list[dict]], limit: int = 600):
        self.rom, self.limit = rom, limit
        self.cmd: dict[int, dict] = {}
        self.next: dict[int, int] = {}
        for cmds in scripts.values():
            for k, c in enumerate(cmds):
                self.cmd[c["offset"]] = c
                if k + 1 < len(cmds):
                    self.next[c["offset"]] = cmds[k + 1]["offset"]
        self.back = self._returns()

    def _dest(self, c: dict) -> int | None:
        p = c["args"].get("destination", 0)
        o = self.rom.off(p) if self.rom.is_ptr(p) else None
        return o if o in self.cmd else None

    def _returns(self) -> dict[int, set[int]]:
        """{offset of a `return`: where it goes back to}."""
        callers: dict[int, set[int]] = {}
        for o, c in self.cmd.items():
            if c["name"] in ("call", "call_if") and o in self.next and (d := self._dest(c)) is not None:
                callers.setdefault(d, set()).add(self.next[o])
        out: dict[int, set[int]] = {}
        for entry, after in callers.items():
            todo, seen = [entry], set()
            while todo and len(seen) < self.limit:
                o = todo.pop()
                if o in seen:
                    continue
                seen.add(o)
                n = self.cmd[o]["name"]
                if n == "return":
                    out.setdefault(o, set()).update(after)
                    continue
                if n in ("goto", "goto_if") and (d := self._dest(self.cmd[o])) is not None:
                    todo.append(d)
                if n != "goto" and o in self.next:
                    todo.append(self.next[o])
        return out

    def successors(self, o: int, stack: tuple = ()) -> list[tuple[int, tuple]]:
        """Where control goes after the command at `o`, with the calls to come back from."""
        c, n = self.cmd[o], self.cmd[o]["name"]
        if n == "return":
            return [(stack[-1], stack[:-1])] if stack else [(b, ()) for b in sorted(self.back.get(o, ()))]
        out, after = [], self.next.get(o)
        d = self._dest(c) if n in ("goto", "goto_if", "call", "call_if") else None
        if d is not None:
            out.append((d, stack if n.startswith("goto") or after is None else (stack + (after,))[-6:]))
        if after is not None and n != "goto" and not (n == "call" and d is not None):   # a call comes back through `return`
            out.append((after, stack))
        return out

    def reach(self, start: int, var: int, stop=None):
        """Every (command, variable) that sees the value `var` holds after the command at `start`, copies included.
        `stop(command, variable)`: the value may be another one after this command."""
        todo = [(s, k, var) for s, k in self.successors(start)]
        seen = set()
        while todo and len(seen) < self.limit:
            o, stack, v = at = todo.pop()
            if at in seen:
                continue
            seen.add(at)
            c = self.cmd[o]
            yield c, v
            n, a = c["name"], c["args"]
            if n in ("copyvar", "setorcopyvar") and a["source"] == v:
                todo += [(s, k, a["destination"]) for s, k in self.successors(o, stack)]
            if not self.kills(c, v) and not (stop and stop(c, v)):
                todo += [(s, k, v) for s, k in self.successors(o, stack)]

    @staticmethod
    def kills(c: dict, v: int) -> bool:
        n, a = c["name"], c["args"]
        if n in ("setvar", "addvar", "subvar", "copyvar", "setorcopyvar") and a["destination"] == v:
            return True
        if n == "specialvar" and a.get("output") == v:
            return True
        if n in ("getplayerxy",) and v in a.values() or n == "checkcoins" and a.get("out") == v:
            return True
        return v == RESULT and n not in KEEPS_RESULT and n != "specialvar"


def uses(c: dict, v: int) -> list[str]:
    """What the command takes the value in variable `v` for."""
    n, a = c["name"], c["args"]
    out = [fam for arg, fam in USES.get(n, ()) if a.get(arg) == v]
    if n in ("special", "specialvar"):
        out += [fam for var, fam in SPECIAL_USES.get(specials.fr_name(a.get("special_id", -1)) or "", ()) if var == v]
        if v == 0x8000 and specials.fr_name(a.get("special_id", -1)) == "ListMenu":      # the public engine's list menu: which list
            out.append(NUMBER)
    if n == "callstd" and a.get("function") in OBTAIN_STDS and v == 0x8000:
        out.append("item")
    return out


def _compares_equal(flow: Flow, o: int) -> bool:
    """Is the comparison at `o` only asked "the same?" (the port's numbers are in another order, so "more than" says nothing)."""
    n, asked = flow.next.get(o), False
    while n is not None and flow.cmd[n]["name"] in ("goto_if", "call_if", "callstd_if", "gotostd_if"):
        if flow.cmd[n]["args"]["condition"] not in (1, 5):
            return False
        asked, n = True, flow.next.get(n)
    return asked


def families(rom, scripts: dict[int, list[dict]], touched=None, crossing: dict | None = None, unread=None) -> dict[int, str]:
    """`touched(command)` gives the variables that one of the hack's own routines, run by this command, may read or write. With it,
    `crossing` is filled in: {offset of such a command: ((variable, family), ...)} for the variables that hold one of the numbers there.
    `unread(command)`: the command runs a routine of the hack's that nothing is known about."""
    from .translate import _cfru_lists
    flow, own_lists = Flow(rom, scripts), _cfru_lists(rom)

    def used_for(c, v):
        return [f for f in uses(c, v) if f != NUMBER or own_lists]    # FireRed's list menu is picked by VAR_0x8004

    found: dict[int, set[str]] = {}
    saved: dict[int, set[str]] = {}         # a saved variable -> what any script uses it for
    sets, compares, starts = {}, {}, []
    for o, c in flow.cmd.items():
        n, a = c["name"], c["args"]
        for arg, fam in USES.get(n, ()):
            v = a.get(arg, 0)
            if _is_var(v):
                starts.append((o, v, fam))
                if SCRATCH_TOP <= v < 0x8000:
                    saved.setdefault(v, set()).add(fam)
        if n in ("special", "specialvar") and (fam := SPECIAL_GIVES.get(specials.fr_name(a.get("special_id", -1)) or "")):
            starts.append((o, a.get("output", RESULT), fam))
        if n == "setvar" or n == "setorcopyvar" and not _is_var(a["source"]):
            sets[o] = (a["destination"], a.get("value", a.get("source")))
        elif n == "compare_var_to_value" and _compares_equal(flow, o):
            compares[o] = (a.get("var", a.get("var1")), a["value"])
    # A comparison only borrows its kind from a later use of the very same value. "Which menu line?" (VAR_0x8000 is 1) followed by a
    # routine that leaves an item in VAR_0x8000 says nothing about the 1.
    writes = {o: (touched(c) if touched else set(), bool(unread and unread(c))) for o, c in flow.cmd.items()
              if c["name"] in ("callnative", "special", "specialvar")}

    def stop(c, v):
        t, u = writes.get(c["offset"], ((), False))
        return v in t or u and v >= 0x8000
    for o, (var, _) in {**sets, **compares}.items():
        got = {f for c, v in flow.reach(o, var, stop if o in compares else None) for f in used_for(c, v)}
        if got:
            found[o] = got
            if o in sets:
                starts += [(o, var, f) for f in got]
    for o, (var, _) in sets.items():
        if o not in found and var in saved:
            found[o] = set(saved[var])
            starts += [(o, var, f) for f in saved[var]]
    at: dict[int, dict[int, set]] = {}
    if touched:
        own = {o: t for o, c in flow.cmd.items() if (t := touched(c))}
        for o, vars_ in own.items():                # what the routine leaves there and the script then uses
            for var in vars_:
                for c, v in flow.reach(o, var):
                    for fam in used_for(c, v):
                        at.setdefault(o, {}).setdefault(var, set()).add(fam)
                        starts.append((o, var, fam))
        for o, var, fam in list(starts):            # what the script put there and the routine then reads
            for c, v in flow.reach(o, var):
                if v in own.get(c["offset"], ()):
                    at.setdefault(c["offset"], {}).setdefault(v, set()).add(fam)
    if crossing is not None:
        crossing.update({o: tuple((v, next(iter(f))) for v, f in sorted(vs.items()) if len(f) == 1 and NUMBER not in f) for o, vs in at.items()})
    for o, var, fam in dict.fromkeys(starts):
        for c, v in flow.reach(o, var):
            k = c["offset"]
            if k in compares and compares[k][0] == v:
                found.setdefault(k, set()).add(fam)
    for o, (var, _) in compares.items():
        if o not in found and len(saved.get(var, ())) == 1:
            found[o] = set(saved[var])
    values = {**sets, **compares}
    return {o: next(iter(f)) for o, f in found.items() if len(f) == 1 and NUMBER not in f and 0 < values[o][1] < 0x4000}
