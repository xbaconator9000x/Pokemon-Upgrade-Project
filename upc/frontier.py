"""A Complete FireRed Upgrade hack's own battle facilities: its trainers with their names and words, its 3,000 Pokemon sets, its special
trainers and bosses, its partners, and the rules a tier has. Without this the port borrows Emerald's trainers.

All tables are found from the routine of special 0x52 (pick a trainer), the one that names a trainer and the one that builds a team."""

from __future__ import annotations

import re
import struct
from pathlib import Path

from .raids import _calls, _literals, _special

SET, MAN, STAR, MATE = 28, 20, 52, 36
CODE = Path(__file__).parent / "frontier.c.txt"


def _u32(d: bytes, o: int) -> int:
    return struct.unpack_from("<I", d, o)[0]


def _u16(d: bytes, o: int) -> int:
    return struct.unpack_from("<H", d, o)[0]


def _at(d: bytes, v: int) -> int | None:
    return v - 0x08000000 if 0x08000000 < v < 0x08000000 + len(d) - 64 else None


def _set(d: bytes, o: int):
    v = struct.unpack_from("<HBBI6BH4HBB", d, o)
    return v if 0 < v[0] < 1500 and v[1] < 25 and v[2] == 0xFF or 0 < v[0] < 1500 and v[1] < 25 and v[2] < 40 else None


def _is_table(d: bytes, o: int, n: int = 12) -> bool:
    """Sets one after another: a species, a nature, effort values that add up, moves."""
    if o + n * SET > len(d):
        return False
    rows = [_set(d, o + SET * k) for k in range(n)]
    return all(rows) and sum(450 < sum(r[4:10]) <= 512 for r in rows) >= n - 2 and all(0 < r[11] < 1200 and max(r[11:15]) < 1200 for r in rows)


def _text(d: bytes, v: int) -> bytes | None:
    o = _at(d, v)
    e = d.find(b"\xff", o, o + 500) if o else -1
    return d[o:e + 1] if e > 0 else None


def _man(d: bytes, o: int) -> bool:
    return d[o + 4] < 2 and all(_text(d, _u32(d, o + 8 + 4 * k)) for k in range(3))


def _star(d: bytes, o: int) -> bool:
    return bool(d[o + 4] < 2 and (_at(d, _u32(d, o + 8)) and (n := _text(d, _u32(d, o + 8))) and 1 < len(n) < 14))


def read(d: bytes) -> dict | None:
    """The tables, or None when this is not such a hack or something is not where it should be."""
    pick, build = _special(d, 0x52), _special(d, 0xE7)
    if build <= 0:
        build = _special(d, 0x67)             # Radical Red: no Ring Challenge, the same builder
    if pick <= 0 or build <= 0:
        return None
    lits = _literals(d, pick, 0x180)
    tables = [o for v in lits if (o := _at(d, v)) and not v & 1]
    men = next((o for o in tables if all(_man(d, o + MAN * k) for k in range(20))), None)
    stars = [o for o in dict.fromkeys(tables) if o != men and all(_star(d, o + STAR * k) for k in range(5))]
    if men is None or len(stars) != 2:
        return None
    special, brain = max(stars), min(stars)
    counts = [_u16(d, o) for o in tables if o not in (men, special, brain) and 4 < _u16(d, o) < 1000]
    n_men = next((n for n in counts if n > 20 and all(_man(d, men + MAN * k) for k in range(n))), None)
    n_star = 0
    while special + STAR * n_star < men and _star(d, special + STAR * n_star):
        n_star += 1
    n_brain = 0
    while brain + STAR * n_brain < special and _star(d, brain + STAR * n_brain):
        n_brain += 1
    load = _special(d, 0x6D)
    near = [o for v in (_literals(d, load, 0x60) if load > 0 else ()) if (o := _at(d, v))]
    mate = next((o for o in near if sum(_star(d, o + MATE * k) for k in range(6)) >= 4 and _star(d, o)), None)
    n_mate = next((_u16(d, o) for o in near if o != mate and 3 < _u16(d, o) < 100), 0)
    if n_men is None or mate is None or not n_mate:
        return None
    # the names: a routine called right after a trainer is picked has two tables of string pointers, men first
    names: list = []
    for c in _calls(d, pick, 0x120):
        got = [o for v in _literals(d, c, 0x140) if (o := _at(d, v)) and not o & 3 and all((t := _text(d, _u32(d, o + 4 * k))) and 1 < len(t) < 20 for k in range(40))]
        if len(set(got)) == 2:
            names = sorted(set(got))
            break
    if len(names) != 2:
        return None
    n_names = [0, 0]
    for i, o in enumerate(names):
        while n_names[i] < 400 and (t := _text(d, _u32(d, o + 4 * n_names[i])) if _at(d, _u32(d, o + 4 * n_names[i])) else None) and 1 < len(t) < 20 \
                and (i or o + 4 * n_names[i] < names[1]):
            n_names[i] += 1
    # the four tables of sets: young ones, half grown ones, legendary ones, everyone
    seen, todo, found = set(), [build], set()
    while todo and len(seen) < 60:
        a = todo.pop(0)
        if a in seen or not 0x700000 < a < len(d) - 0x1000:
            continue
        seen.add(a)
        found |= {o for v in _literals(d, a, 0x1200 if len(seen) < 6 else 0x300) if (o := _at(d, v)) and not o & 3 and _is_table(d, o)}
        todo += _calls(d, a, 0x200 if len(seen) < 4 else 0x40)
    named = {p for b, n, z in ((special, n_star, STAR), (brain, n_brain, STAR)) for k in range(n) for j in range(4) if (p := _at(d, _u32(d, b + z * k + 24 + 4 * j)))}
    found = sorted(o for o in found if o not in named)
    found = [a for a, b in zip(found, found[1:] + [len(d)]) if b - a >= 40 * SET][-4:]          # the small ones are for single species
    if len(found) != 4 or any((b - a) % SET for a, b in zip(found, found[1:])):
        return None
    ends = found[1:] + [None]
    last = found[3]
    good = lambda o: bool((r := _set(d, o)) and (sum(r[4:10]) > 400 or not sum(r[4:10])) and 0 < r[11] < 1200 and r[10] < 1000)  # noqa: E731
    while last < len(d) - 20 * SET and any(good(last + SET * k) for k in range(16)):
        last += SET
    ends[3] = last
    teams = {k: [s for o in range(a, b, SET) if (s := _set(d, o)) and s[11] and s[10] < 1000] for k, a, b in zip(("little", "middle", "legendary", "all"), found, ends)}
    if not all(len(v) > 40 for v in teams.values()):
        return None
    vars_ = sorted({v for v in _literals(d, _special(d, 0xE9), 0x100) if 0x5000 <= v < 0x5200})[:3] if _special(d, 0xE9) > 0 else []

    def star(o: int) -> dict:
        look, klass, pic, woman, mono = struct.unpack_from("<HBBBB", d, o)
        sets = []
        for j in range(4):
            p, n = _at(d, _u32(d, o + 24 + 4 * j)), _u16(d, o + 40 + 2 * j)
            sets.append([s for k in range(n) if (s := _set(d, p + SET * k))] if p and 0 < n < 400 else [])
        return {"look": look, "class": klass, "pic": pic, "woman": woman, "mono": mono, "name": _text(d, _u32(d, o + 8)),
                "words": [_text(d, v) if _at(d, v := _u32(d, o + 12 + 4 * k)) else None for k in range(3)], "sets": sets}

    def partner(o: int) -> dict:
        look, klass, back, woman = struct.unpack_from("<HBBB", d, o)
        sets = []
        for j in range(3):
            p, n = _at(d, _u32(d, o + 16 + 4 * j)), _u16(d, o + 28 + 2 * j)
            sets.append([s for k in range(n) if (s := _set(d, p + SET * k))] if p and 0 < n < 400 else [])
        return {"look": look, "class": klass, "back": back, "woman": woman & 1, "name": _text(d, v) if _at(d, v := _u32(d, o + 8)) else None, "sets": [sets[0], [], sets[2], sets[1]]}
    men_rows = []
    for k in range(n_men):
        o = men + MAN * k
        look, klass, pic, woman = struct.unpack_from("<HBBB", d, o)
        men_rows.append({"look": look, "class": klass, "pic": pic, "woman": woman, "words": [_text(d, _u32(d, o + 8 + 4 * j)) for j in range(3)]})
    return {"men": men_rows, "special": [star(special + STAR * k) for k in range(n_star)], "brain": [star(brain + STAR * k) for k in range(n_brain)],
            "partners": [partner(mate + MATE * k) for k in range(n_mate)], "names": [[_text(d, _u32(d, o + 4 * k)) for k in range(n)] for o, n in zip(names, n_names)],
            "teams": teams, "banned_vars": vars_ if len(vars_) == 3 else None, "circus": _circus(d)}


def _circus(d: bytes) -> list | None:
    """What the ringmaster says for each of the thirty-two effects of the Battle Circus."""
    o = _special(d, 0x72)
    for v in _literals(d, o, 0x240) if o > 0 else ():
        if (a := _at(d, v)) and not a & 3 and all(_at(d, _u32(d, a + 4 * k)) and (_text(d, _u32(d, a + 4 * k)) or b"")[:1] not in (b"", b"\xff") for k in range(32)):
            words = [_text(d, _u32(d, a + 4 * k)) for k in range(32)]
            if all(len(w) > 8 for w in words):
                return words
    return None


def looks(d: bytes) -> set[int]:
    """The numbers of the overworld sprites those trainers have."""
    t = read(d) if d[0xAC:0xB0] == b"BPRE" and len(d) > 0x1000000 else None
    return {x["look"] for k in ("men", "special", "brain", "partners") for x in t[k]} if t else set()


def _const(title: str, prefix: str) -> str:
    return prefix + re.sub(r"[^A-Z0-9]+", "_", title.upper()).strip("_")


def install(tree: Path, rom) -> dict:
    """Write src/upc_frontier.c with the tables and the rules, and hook it into the engine. {"skipped": why} when there is nothing to carry."""
    from . import text
    from .export import TABLES, expansion_constants
    from .export_species import ST
    tree = Path(tree)
    d = rom.data
    if getattr(rom, "game_code", "") != "BPRE" or len(d) <= 0x1000000 or not (t := read(d)):
        return {"skipped": "no battle facilities of the Complete FireRed Upgrade"}
    known = {k: expansion_constants(tree, h, p) for k, h, p in (("species", "species.h", "SPECIES_"), ("moves", "moves.h", "MOVE_"), ("items", "items.h", "ITEM_"),
                                                                ("class", "trainers.h", "TRAINER_CLASS_"), ("pic", "trainers.h", "TRAINER_PIC_"))}
    name = lambda k, i, none: c if (c := TABLES[k].get(str(i))) in known[k] else none  # noqa: E731
    klass = lambda i: c if (c := _const(TABLES["trainer_class"].get(str(i), "Cooltrainer Frlg"), "TRAINER_CLASS_")) in known["class"] else "TRAINER_CLASS_COOLTRAINER_FRLG"  # noqa: E731

    def pic(i: int, woman: int) -> str:
        c = _const(TABLES["trainer_pic"][str(i)], "TRAINER_PIC_") if str(i) in TABLES["trainer_pic"] else f"TRAINER_PIC_UPC_{i}"
        return c if c in known["pic"] else "TRAINER_PIC_LEAF" if woman and "TRAINER_PIC_LEAF" in known["pic"] else "TRAINER_PIC_RED"
    words: dict[bytes, str] = {}
    lost = 0

    def say(b: bytes | None) -> str:
        if not b or len(b) < 2:
            return "NULL"
        if b not in words:
            words[b] = f"sWords{len(words)}"
        return words[b]

    def cell(s) -> str | None:
        sp = name("species", s[0], None)
        mv = [name("moves", m, None) for m in s[11:15] if m]
        if not sp or None in mv or not mv:
            return None
        iv, ev = [s[3] >> 5 * i & 31 for i in range(6)], s[4:10]
        fl = s[16]
        return ("    {%s, %s, {%s}, {%s}, {%s}, %d, %d, %d, %d, %d},\n" % (
            sp, name("items", s[10], "ITEM_NONE") if s[10] else "ITEM_NONE", ", ".join(mv), ", ".join(map(str, iv)), ", ".join(map(str, ev)), s[1] % 25,
            {0: 2, 1: 0, 2: 1}.get(fl >> 4 & 3, 0), fl & 1, fl >> 1 & 1, fl >> 2 & 1))
    out, tables = [], {}

    def table(rows: list) -> tuple[str, int]:
        nonlocal lost
        cells = [c for s in rows if (c := cell(s))]
        lost += len(rows) - len(cells)
        if not cells:
            return "NULL", 0
        key = tuple(cells)
        if key not in tables:
            tables[key] = f"sSets{len(tables)}"
            out.append(f"static const struct UpcSet {tables[key]}[] =\n{{\n" + "".join(cells) + "};\n")
        return tables[key], len(cells)
    main = [table(t["teams"][k]) for k in ("all", "middle", "little", "legendary")]
    people = {}
    for k in ("special", "brain", "partners"):
        rows = []
        for x in t[k]:
            sets = [table(s) for s in x["sets"]]
            w = x.get("words") or [None] * 3
            rows.append(f"    {{{x['look']}, {pic(x['pic'], x['woman']) if 'pic' in x else ('TRAINER_PIC_LEAF' if x['woman'] else 'TRAINER_PIC_RED')}, {klass(x['class'])}, "
                        f"{x['woman']}, {int(bool(x.get('mono')))}, {say(x['name'])}, {{{', '.join(say(b) for b in w)}}}, {{{', '.join(a for a, _ in sets)}}}, {{{', '.join(str(n) for _, n in sets)}}}}},\n")
        people[k] = rows
    men = [f"    {{{x['look']}, {pic(x['pic'], x['woman'])}, {klass(x['class'])}, {x['woman']}, {{{', '.join(say(b) for b in x['words'])}}}}},\n" for x in t["men"]]
    names = [", ".join(say(b) for b in v) for v in t["names"]]
    circus = [say(b) for b in t["circus"]] if t["circus"] else ["NULL"] * 32
    strings = []
    for b, n in words.items():
        src, bad = text.to_source(b)
        strings.append(f'static const u8 {n}[] = _("{src}");\n' if not bad else f"static const u8 {n}[] = {{{', '.join(map(str, b))}}};\n")
    types = ", ".join(f"[{i}] = {c}" for i, c in sorted((int(i), c) for i, c in ST["types"].items()))
    data = "".join(strings) + "\n" + "\n".join(out)
    data += "\nstatic const struct UpcMan sMen[] =\n{\n" + "".join(men) + "};\n"
    for k, n in (("special", "sSpecials"), ("brain", "sBrains"), ("partners", "sPartners")):
        data += f"\nstatic const struct UpcStar {n}[] =\n{{\n" + "".join(people[k]) + "};\n"
    data += f"\nstatic const u8 *const sNames[2][{max(map(len, t['names']))}] = {{{{{names[0]}}}, {{{names[1]}}}}};\nstatic const u8 sNameCounts[2] = {{{len(t['names'][0])}, {len(t['names'][1])}}};\n"
    data += f"static const struct UpcSet *const sTables[] = {{{', '.join(a for a, _ in main)}}};\nstatic const u16 sTableSizes[] = {{{', '.join(str(n) for _, n in main)}}};\n"
    data += f"static const u8 *const sCircusWords[32] = {{{', '.join(circus)}}};\nstatic const u8 sTypes[] = {{{types}}};\n"
    from .script_code import facility_vars
    base = facility_vars(rom)
    ban = t["banned_vars"] or [0, 0, 0]
    head = "".join(f"#define {n} {v:#x}\n" for n, v in (("VAR_SIZE", base), ("VAR_LEVEL", base + 1), ("VAR_STYLE", base + 2), ("VAR_TIER", base + 3), ("VAR_NAME_A", base + 5),
                                                        ("VAR_ID_A", base + 6), ("VAR_ID_B", base + 7), ("VAR_MATE", base + 8), ("VAR_NAME_B", _second_name(d, base)),
                                                        ("VAR_BAN_1", ban[0]), ("VAR_BAN_2", ban[1]), ("VAR_BAN_3", ban[2])))
    st = tree / "src/string_util.c"
    head += "#define UPC_CIRCUS_TEXT " + ("(GetStringVar(11))" if "UpcTextVar" in st.read_text() and re.search(r"\bu8 ?\*(?: const)? GetStringVar\(", st.read_text()) else "gStringVar4") + "\n"
    from .export_cfru import read_battle_flags as read_flags
    try:
        inverse = read_flags(d).get("INVERSE")
    except Exception:  # noqa: BLE001 - the flag only adds the reversed chart to a circus round
        inverse = None
    head += f"#define UPC_INVERSE_FLAG {'B_FLAG_INVERSE_BATTLE' if inverse else 0}\n"
    code = CODE.read_text()
    (tree / "src/upc_frontier.c").write_text(code.replace("/*NUMBERS*/", head).replace("/*TABLES*/", data))
    (tree / "include/upc_frontier.h").write_text(HEADER)
    rep: dict = {"trainers": len(men), "special": len(people["special"]), "bosses": len(people["brain"]), "partners": len(people["partners"]),
                 "sets": sum(n for _, n in main), "without_a_match": lost}
    _engine(tree, rep)
    return rep


def _second_name(d: bytes, base: int) -> int:
    got = sorted({v for v in _literals(d, _special(d, 0x52), 0x180) if 0x5000 <= v < 0x5200 and not base <= v < base + 8})
    return got[0] if got else base + 6 + 0x12


HEADER = """#ifndef GUARD_UPC_FRONTIER_H
#define GUARD_UPC_FRONTIER_H
#define UPC_OWN_FRONTIER 1
#include "constants/battle.h"
#include "constants/pokemon.h"
struct Pokemon;
u32 UpcFrontierLevel(void);
u32 UpcFrontierSize(void);
u32 UpcFrontierPick(u32 slot, u32 kind, u32 who);
u32 UpcFrontierKey(u32 slot);
void UpcFrontierWords(u32 slot, u32 kind);
void UpcFrontierTeam(struct Pokemon *party, u32 key, u32 count);
void UpcFrontierRandomMon(struct Pokemon *mon);
bool32 UpcFrontierSpecies(struct Pokemon *mon, u32 species);
u32 UpcFrontierPartner(u32 id);
u32 UpcFrontierPartnerKey(u32 id);
const u8 *UpcFrontierName(u32 key);
u32 UpcFrontierPartnerSpecies(u32 id, u32 which);
bool32 UpcFrontierAllows(struct Pokemon *mon);
bool32 UpcFrontierIs(u32 trainerId);
u32 UpcFrontierPic(u32 trainerId);
u32 UpcFrontierClass(u32 trainerId);
bool32 UpcFrontierText(u32 whichText, u32 trainerId);
void UpcFrontierRules(bool32 on);
u32 UpcTierBase(u32 species, u32 stat, u32 base);
u32 UpcBattlerType(u32 battler, u32 slot);
bool32 UpcMoveBanned(u32 battler, u32 move);
void UpcRingChoose(struct Pokemon *team);
bool32 UpcCircusAdd(u32 streak);
void UpcCircusStart(void);
void UpcCircusBefore(void);
void UpcCircusTurn(void);
void UpcCircusMon(u32 battler);
extern bool8 gUpcRing;
extern u32 gUpcCircus;
#endif
"""


def _engine(tree: Path, rep: dict) -> None:
    def patch(rel: str, *pairs) -> None:
        f = tree / rel
        s = f.read_text() if f.is_file() else ""
        if '#include "upc_frontier.h"' in s or "UpcFrontier" in s:
            return
        n = s
        for a, b in pairs:
            many = isinstance(a, re.Pattern)
            if (len(a.findall(n)) == 0) if many else n.count(a) != 1:
                rep.setdefault("not_hooked", []).append(f"{rel}: {(a.pattern if many else a).strip()[:70]}")
                continue
            n = a.sub(b, n) if many else n.replace(a, b)
        if n != s:
            f.write_text(n.replace('#include "global.h"\n', '#include "global.h"\n#include "upc_frontier.h"\n', 1) if rel.startswith("src") else n)
    patch("src/frontier_util.c",
          ("void CopyFrontierTrainerText(u8 whichText, u16 trainerId)\n{\n", "void CopyFrontierTrainerText(u8 whichText, u16 trainerId)\n{\n    if (UpcFrontierText(whichText, trainerId))\n        return;\n"),
          ("u8 GetFrontierTrainerFrontSpriteId(u16 trainerId)\n{\n", "u16 GetFrontierTrainerFrontSpriteId(u16 trainerId)\n{\n    if (UpcFrontierIs(trainerId))\n        return UpcFrontierPic(trainerId);\n"),
          ("enum TrainerClassID GetFrontierOpponentClass(u16 trainerId)\n{\n", "enum TrainerClassID GetFrontierOpponentClass(u16 trainerId)\n{\n    if (UpcFrontierIs(trainerId))\n        return UpcFrontierClass(trainerId);\n"),
          ("void GetFrontierTrainerName(u8 *dst, u16 trainerId)\n{\n", "void GetFrontierTrainerName(u8 *dst, u16 trainerId)\n{\n    if (UpcFrontierIs(trainerId))\n    {\n        StringCopy(dst, UpcFrontierName(trainerId));\n        return;\n    }\n"))
    h = tree / "include/frontier_util.h"
    if h.is_file():
        h.write_text(h.read_text().replace("u8 GetFrontierTrainerFrontSpriteId(u16 trainerId);", "u16 GetFrontierTrainerFrontSpriteId(u16 trainerId);"))
    patch("src/party_menu.c", ("    default: // Battle Frontier\n        species = GetMonData(mon, MON_DATA_SPECIES);\n", "    default: // Battle Frontier\n        return UpcFrontierAllows(mon);\n        species = GetMonData(mon, MON_DATA_SPECIES);\n"))
    patch("src/pokemon.c", ("        u8 baseStat = GetSpeciesBaseStat(species, i);\n        s32 n = (((2", "        u8 baseStat = UpcTierBase(species, i, GetSpeciesBaseStat(species, i));\n        s32 n = (((2"),
          ("        s32 n = 2 * GetSpeciesBaseHP(species) + iv[STAT_HP];", "        s32 n = 2 * UpcTierBase(species, STAT_HP, GetSpeciesBaseHP(species)) + iv[STAT_HP];"))
    kinds = re.compile(r"(gBattleMons\[(\w+)\]\.types\[(\d)\] = )GetSpeciesType\(gBattleMons\[\2\]\.species, \3\);")
    patch("src/battle_script_commands.c", (kinds, r"\1UpcBattlerType(\2, \3);"))
    patch("src/battle_util.c", (kinds, r"\1UpcBattlerType(\2, \3);"),
          ("        else if (check & MOVE_LIMITATION_UNUSABLE)\n        {\n", "        else if (check & MOVE_LIMITATION_UNUSABLE && UpcMoveBanned(battler, move))\n            unusableMoves |= 1u << i;\n        else if (check & MOVE_LIMITATION_UNUSABLE)\n        {\n"),
          ("u32 TrySetCantSelectMoveBattleScript(enum BattlerId battler)\n{\n    u32 limitations = 0;\n", "u32 TrySetCantSelectMoveBattleScript(enum BattlerId battler)\n{\n    u32 limitations = 0;\n\n"
           "    if (UpcMoveBanned(battler, gBattleMons[battler].moves[gBattleResources->bufferB[battler][2] & ~RET_GIMMICK]))\n    {\n        gCurrentMove = gBattleMons[battler].moves[gBattleResources->bufferB[battler][2] & ~RET_GIMMICK];\n"
           "        PREPARE_MOVE_BUFFER(gBattleTextBuff1, gCurrentMove);\n        gSelectionBattleScripts[battler] = BattleScript_SelectingNotAllowedCurrentMove;\n        return 1;\n    }\n"))
    patch("src/battle_main.c", (kinds, r"\1UpcBattlerType(\2, \3);"),
          ("    Ai_UpdateSwitchInData(battler);\n}\n", "    Ai_UpdateSwitchInData(battler);\n    UpcCircusMon(battler);\n}\n"),
          ("    case FIRST_TURN_EVENTS_OVERWORLD_WEATHER:\n", "    case FIRST_TURN_EVENTS_OVERWORLD_WEATHER:\n        UpcCircusStart();\n"),
          ("    gFieldStatuses &= ~STATUS_FIELD_ION_DELUGE;\n\n    BattlePutTextOnWindow(gText_EmptyString3, B_WIN_MSG);\n    AssignUsableGimmicks();\n    SetShellSideArmCategory();\n    SetAiLogicDataForTurn(gAiLogicData); // get assumed abilities, hold effects, etc of all battlers\n    SetBattleCallback(HandleTurnActionSelectionState);\n\n    return FALSE;",
           "    gFieldStatuses &= ~STATUS_FIELD_ION_DELUGE;\n    UpcCircusTurn();\n\n    BattlePutTextOnWindow(gText_EmptyString3, B_WIN_MSG);\n    AssignUsableGimmicks();\n    SetShellSideArmCategory();\n    SetAiLogicDataForTurn(gAiLogicData); // get assumed abilities, hold effects, etc of all battlers\n    SetBattleCallback(HandleTurnActionSelectionState);\n\n    return FALSE;"))
