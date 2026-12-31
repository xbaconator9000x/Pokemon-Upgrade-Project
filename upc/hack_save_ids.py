"""Storage for the hack's own saved variables and flags.

Hacks such as Unbound use variables past the expansion's last one (0x40FF, so 0x4100 to 0x7FFF) and flags past its
flag array (0x900 in FRLG mode, up to the special flags at 0x4000). The expansion does not check the range, so those
ids read and write whatever follows `vars` and `flags` in the save. This gives each id the scripts use its own slot in
SaveBlock3 (a sorted id table in ROM, looked up by binary search), so the numbers in the scripts stay as they are.

Flags are stored by byte: FlagSet works on `GetFlagPointer(id)` with bit `id & 7`, so every byte of flags in use gets
its own byte.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from .build_plan import EMERALD

VAR_LO, VAR_HI = 0x4100, 0x7FFF
FLAG_LO, FLAG_HI = 0x900, 0x3FFF   # FRLG FLAGS_COUNT is 0x900; special flags start at 0x4000
SPECIAL = range(0x4080, 0x10000)   # past the special flags. The original keeps nothing there: the hack works until something else uses that memory


def _own_flag(n: int, emerald: bool) -> bool:
    return FLAG_LO <= n <= FLAG_HI or emerald and n in SPECIAL

_NUM = re.compile(r"\b(?:0x[0-9A-Fa-f]+|\d+)\b")


def _nums(text: str):
    for t in _NUM.findall(text):
        yield int(t, 0)


def _native(code: Path) -> tuple[set[int], set[int]]:
    """The numbers in the hack's own routines (relink): the literals of a routine that asks for a variable or a flag, those it puts together from a
    byte and a shift, and what lies between two close ones (a loop from 0x5110 to 0x511F)."""
    vars_: set[int] = set()
    flag_bytes: set[int] = set()
    for block in re.split(r"\n(?=\t\.global )", code.read_text()) if code.exists() else ():
        asks_var = re.search(r"\.4byte \w*(?:VarGet|VarSet|GetVarPointer)\b", block)
        asks_flag = re.search(r"\.4byte \w*(?:FlagGet|FlagSet|FlagClear|GetFlagPointer)\b", block)
        if not asks_var and not asks_flag:
            continue
        lits = [int(x, 16) for x in re.findall(r"\.4byte\s+(0x[0-9A-Fa-f]+)\b", block)]
        byte: dict[int, int] = {}
        for x in re.findall(r"\.2byte (0x\w+)", block):
            w = int(x, 16)
            if w >> 11 == 4:                                                   # movs rX, #n
                byte[w >> 8 & 7] = w & 0xFF
            elif w >> 11 == 0 and w >> 6 and (w >> 3 & 7) in byte:             # lsls rY, rX, #n
                lits.append(byte[w >> 3 & 7] << (w >> 6 & 31))
        for asks, lo, hi, add in ((asks_var, VAR_LO, VAR_HI, vars_.add), (asks_flag, FLAG_LO, FLAG_HI, lambda n: flag_bytes.add(n >> 3))):
            ids = sorted({n for n in lits if lo <= n <= hi}) if asks else []
            for n, after in zip(ids, ids[1:] + [None]):
                for k in range(n, after if after and after - n <= 64 else n + 1):
                    add(k)
    return vars_, flag_bytes


OWN_VARS, OWN_FLAG_BYTES = range(0x5000, 0x5200), range(0x900 >> 3, 0x1900 >> 3)   # what the public engine (CFRU) keeps for hacks
SB3_MAX, SB3_OTHERS = 1624, 200                                        # the clock, the follower, the seen items, the DexNav


def is_public_engine(vars_) -> bool:
    return sum(v in OWN_VARS for v in vars_) >= 16


def _filled(tree: Path, vars_: list[int], flag_bytes: list[int]) -> tuple[list[int], list[int]]:
    """Native code also works numbers out (a base and an index). So as far as the save has room, everything the public engine keeps for hacks gets a
    place: all its variables, then the flags next to the ones in use."""
    if not is_public_engine(vars_):
        return vars_, flag_bytes
    g = (tree / "include/global.h").read_text()
    m = re.search(r"upcEngineVars\[(\d+)\]", g)
    room = SB3_MAX - SB3_OTHERS - 2 * (int(m[1]) if m else 70) - 2 * len(vars_) - len(flag_bytes)
    ev = tree / "src/event_data.c"
    m = re.search(r"#define UPC_ENGINE_VARS_START\s+(0x\w+)", g + "".join(f.read_text() for f in (tree / "include/constants/vars.h", tree / "include/constants/vars_frlg.h", ev) if f.exists()))
    engine = range(int(m[1], 16), int(m[1], 16) + 128) if m else ()
    more = [v for v in OWN_VARS if v not in set(vars_) and v not in engine]
    if 2 * len(more) <= room:
        vars_, room = sorted([*vars_, *more]), room - 2 * len(more)
    have = set(flag_bytes)
    near = sorted((b for b in OWN_FLAG_BYTES if b not in have), key=lambda b: min((abs(b - h) for h in have), default=0))
    return vars_, sorted(have | set(near[:max(room, 0)]))


def installed(tree: Path) -> tuple[list[int], list[int]]:
    """What has a place in this tree's save, in order (the save converter)."""
    f = Path(tree) / "src/upc_hack_save.c"
    t = f.read_text() if f.exists() else ""
    ids = [re.search(rf"{n}\[\] = \{{(.*?)\}}", t) for n in ("sVarIds", "sFlagBytes")]
    if not all(ids):
        return collect(tree)
    return tuple([int(x, 16) for x in re.findall(r"0x(\w+)", m[1])] for m in ids)


def collect(tree: Path) -> tuple[list[int], list[int]]:
    """Hack variable ids and hack flag bytes (id >> 3) that the exported scripts and maps use."""
    tree = Path(tree)
    emerald = (tree / EMERALD).exists()
    vars_, flag_bytes = set(), set()
    files = list((tree / "data/maps").rglob("scripts.inc")) + list((tree / "data/scripts").glob("upc_*.inc"))
    for f in files:
        for line in f.read_text(errors="ignore").splitlines():
            s = line.strip()
            if not s or s.startswith((".", "@")) or s.endswith("::"):
                continue
            cmd = s.split(None, 1)[0]
            body = s.split("@", 1)[0]
            if "flag" in cmd:
                flag_bytes.update(n >> 3 for n in _nums(body) if _own_flag(n, emerald))
            vars_.update(n for n in _nums(body) if VAR_LO <= n <= VAR_HI)
    for f in (tree / "data/maps").rglob("map.json"):
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        for key in ("object_events", "coord_events", "bg_events"):
            for ev in m.get(key) or []:
                for k in ("flag", "var"):
                    v = ev.get(k)
                    if isinstance(v, str) and re.fullmatch(r"0x[0-9A-Fa-f]+|\d+", v):
                        n = int(v, 0)
                        if k == "flag" and _own_flag(n, emerald):
                            flag_bytes.add(n >> 3)
                        elif k == "var" and VAR_LO <= n <= VAR_HI:
                            vars_.add(n)
    v, b = _native(tree / "asm/upc_relinked.s")
    vars_ |= v
    flag_bytes |= b
    for f in sorted((tree / "src").glob("upc_*.c")):        # and the port's own C that stands in for some of them
        if f.name != "upc_hack_save.c":
            t = f.read_text(errors="ignore")
            for n in _nums(" ".join(re.findall(r"^// UPC ids: (.+)$", t, re.M))):      # the ones its tables name
                if VAR_LO <= n <= VAR_HI:
                    vars_.add(n)
                elif FLAG_LO <= n <= FLAG_HI:
                    flag_bytes.add(n >> 3)
            vars_.update(n for n in (int(x, 16) for x in re.findall(r"\b(?:VarGet|VarSet|GetVarPointer)\((0x[0-9A-Fa-f]+)\b", t)) if VAR_LO <= n <= VAR_HI)
            flag_bytes.update(n >> 3 for n in (int(x, 16) for x in re.findall(r"\bFlag(?:Get|Set|Clear)\((0x[0-9A-Fa-f]+)\b", t)) if FLAG_LO <= n <= FLAG_HI)
    raids = tree / "src/upc_raids.c"         # one flag for each raid den (upc.raids)
    m = re.search(r"UPCFLAGS|^// flags kept with the hack's own: (0x\w+) to (0x\w+)", raids.read_text(), re.M) if raids.exists() else None
    if m and m[1]:
        flag_bytes.update(range(int(m[1], 16) >> 3, (int(m[2], 16) >> 3) + 1))
    nav = tree / "include/config/dexnav.h"    # and the DexNav (own_tools)
    for k, v in re.findall(r"^#define DN_(FLAG|VAR)_\w+\s+(0x[0-9A-Fa-f]+)", nav.read_text(), re.M) if nav.exists() else ():
        n = int(v, 16)
        if k == "VAR" and VAR_LO <= n <= VAR_HI:
            vars_.add(n)
        elif k == "FLAG" and FLAG_LO <= n <= FLAG_HI:
            flag_bytes.add(n >> 3)
    cfg = tree / "include/config/item.h"     # a variable the port itself needs a place for (export_rules.set_repel_prompt)
    m = re.search(r"^#define VAR_LAST_REPEL_LURE_USED\s+(0x7E\w+)", cfg.read_text(), re.M) if cfg.exists() else None
    if m:
        vars_.add(int(m[1], 16))
    return sorted(vars_), sorted(flag_bytes)


def _table(name: str, values: list[int]) -> str:
    body = ",".join(f"0x{v:X}" for v in values) or "0"
    return f"static const u16 {name}[] = {{{body}}};\n"


def install(tree: Path) -> tuple[int, int]:
    """Add the storage and route GetVarPointer/GetFlagPointer to it. Returns (variables, flag bytes)."""
    tree = Path(tree)
    vars_, flag_bytes = collect(tree)
    if (tree / "asm/upc_relinked.s").exists():
        vars_, flag_bytes = _filled(tree, vars_, flag_bytes)
    if not vars_ and not flag_bytes:
        return 0, 0
    g = tree / "include/global.h"
    t = g.read_text()
    if "upcHackVars" not in t:
        anchor = "}; /* max size 1624 bytes */"
        if anchor not in t:
            return 0, 0
        t = t.replace(anchor, f"    u16 upcHackVars[{max(len(vars_), 1)}]; // the hack's own variables (upc)\n"
                              f"    u8 upcHackFlags[{max(len(flag_bytes), 1)}]; // the hack's own flags, by byte (upc)\n"
                      + anchor, 1)
        g.write_text(t)
    else:                                                   # run again on the same tree: there may be more by now
        u = re.sub(r"(upcHackVars\[)\d+", rf"\g<1>{max(len(vars_), 1)}", t)
        u = re.sub(r"(upcHackFlags\[)\d+", rf"\g<1>{max(len(flag_bytes), 1)}", u)
        if u != t:
            g.write_text(u)
    (tree / "src/upc_hack_save.c").write_text(
        '#include "global.h"\n\n/* generated by upc.hack_save_ids: the hack\'s own variables and flags, stored in SaveBlock3 */\n\n'
        + _table("sVarIds", vars_) + _table("sFlagBytes", flag_bytes) + """
static s32 Find(const u16 *ids, s32 count, u16 id)
{
    s32 lo = 0, hi = count - 1;

    while (lo <= hi)
    {
        s32 mid = (lo + hi) / 2;
        if (ids[mid] == id)
            return mid;
        if (ids[mid] < id)
            lo = mid + 1;
        else
            hi = mid - 1;
    }
    return -1;
}

static EWRAM_DATA u16 sNowhere = 0;

u16 *UpcHackVarPointer(u16 id)
"""
        + f"{{\n    s32 i = Find(sVarIds, {len(vars_)}, id);\n\n    if (i < 0) // no place in the save: it reads as 0, as an untouched one does\n    {{\n        sNowhere = 0;\n        return &sNowhere;\n    }}\n    return &gSaveBlock3Ptr->upcHackVars[i];\n}}\n\n"
        + "u8 *UpcHackFlagPointer(u16 id)\n"
        + f"{{\n    s32 i = Find(sFlagBytes, {len(flag_bytes)}, id >> 3);\n    return i < 0 ? NULL : &gSaveBlock3Ptr->upcHackFlags[i];\n}}\n")
    ev = tree / "src/event_data.c"
    t = ev.read_text()
    if "UpcHackVarPointer" not in t:
        ours = "    if (id > VARS_END && id < SPECIAL_VARS_START)\n        return UpcHackVarPointer(id);\n"
        t = t.replace("u16 *GetVarPointer(u16 id)\n{\n",
                      "u16 *UpcHackVarPointer(u16 id);\nu8 *UpcHackFlagPointer(u16 id);\n\nu16 *GetVarPointer(u16 id)\n{\n", 1)
        first = "u16 *GetVarPointer(u16 id)\n{\n"               # the engine's own variables (engine_vars) are asked for first: they lie in the same range
        at = t.find(first) + len(first)
        engine = re.compile(r"#if IS_FRLG\n    if \(id >= UPC_ENGINE_VARS_START.*?#endif\n", re.S).match(t, at)
        at = engine.end() if engine else at
        t = t[:at] + ours + t[at:]
        t = t.replace("u8 *GetFlagPointer(u16 id)\n{\n",
                      "u8 *GetFlagPointer(u16 id)\n{\n"
                      f"    if ({'(id >= FLAGS_COUNT && id < SPECIAL_FLAGS_START) || id > SPECIAL_FLAGS_END' if (tree / EMERALD).exists() else 'id >= FLAGS_COUNT && id < SPECIAL_FLAGS_START'})\n        return UpcHackFlagPointer(id);\n", 1)
        ev.write_text(t)
    return len(vars_), len(flag_bytes)


# FireRed's save layout (pokefirered): SaveBlock1 is followed by the PC boxes. Flags start at 0xEE0 and variables at
# 0x1000 of SaveBlock1, so a hack id past their ends lands further into SaveBlock1 or in the boxes (Ash Gray's story
# variables 0x6000 to 0x70xx sit in Boxes 2, 3 and 6: the cause of its Bad Eggs).
FR_SB1, FR_STORAGE = 0x0202552C, 0x02029314
BOX_MON, BOX_SLOTS = 80, 30


def _where(addr: int) -> str:
    if addr < FR_STORAGE:
        return "other save data"
    o = addr - (FR_STORAGE + 4)
    box, slot = divmod(o // BOX_MON, BOX_SLOTS)
    return f"Box {box + 1} slot {slot + 1}" if 0 <= box < 14 else "past the PC boxes"


def bad_egg_report(tree: Path) -> dict:
    """Where the hack's own variables and flags were stored in the original game. Those landing in the PC boxes
    overwrite Pokemon there (Bad Eggs) and are overwritten by them; the port gives them their own storage."""
    vars_, flag_bytes = collect(tree)
    rows = {}
    for v in vars_:
        rows[f"var 0x{v:04X}"] = _where(FR_SB1 + 0x1000 + 2 * (v - 0x4000))
    for b in flag_bytes:
        rows[f"flags 0x{b << 3:04X}-0x{(b << 3) + 7:04X}"] = _where(FR_SB1 + 0xEE0 + b)
    boxes = sorted({w for w in rows.values() if w.startswith("Box")})
    return {"in_pc_boxes": sum(1 for w in rows.values() if w.startswith("Box")),
            "in_other_save_data": sum(1 for w in rows.values() if w == "other save data"),
            "boxes": sorted({w.split(" slot")[0] for w in boxes}), "ids": rows}
