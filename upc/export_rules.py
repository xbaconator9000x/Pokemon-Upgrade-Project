"""Game rules a hack changes in the engine's data and constants: the type chart, type names and shiny odds.

Every hack tested changes the type chart (`gTypeEffectiveness`), and two change the shiny threshold in `IsMonShiny`. Neither is
a picture or a text, so none of the other exporters touch them.

Where the data is. The decomp's linker map names each table, and retail code reaches it through literal pool words. A hack that
moves the table (Rocket Edition, Odyssey and Unbound all do) has to update those words, so `upc/data/code_slots.json`, built
from the four vanilla builds by `tools/gen_code_slots.py`, says where the words are and the same words in the hack give the
table's new home.

What gets written. Only what differs from retail FireRed. The expansion keeps its own chart and names where the hack agrees
with retail, so a clean ROM changes nothing, and the expansion's version-dependent cells (`STL_RS`, `FIR_RS`...) survive unless
the hack changed that very matchup.

Limits. Types are matched by id with the same table the species exporter uses (ids 0 to 17). A matchup that names a type id the
table lacks (a hack's added Fairy at 23) is reported, not written. The Foresight marker is ignored: the expansion handles
Ghost immunity in code.
"""

from __future__ import annotations

import json
import re
import struct
from collections import Counter
from pathlib import Path

from . import literals
from .export_species import ST
from .rom import ROM_BASE, Rom, RomError

SLOTS = json.loads((Path(__file__).parent / "data" / "code_slots.json").read_text())
VANILLA = SLOTS["vanilla"]
NORMAL_MULT = 10
MAX_ENTRIES = 600
NAME_LEN = 7  # TYPE_NAME_LENGTH + 1


def _entry(rom: Rom, table: str) -> dict:
    e = SLOTS.get(literals.version_key(rom), {}).get("tables", {}).get(table)
    if not e:
        raise RomError(f"no known code words for {table} in {literals.version_key(rom)}")
    return e


def table_offset(rom: Rom, table: str) -> int:
    """Where the table is in this ROM: the address the code's literal words agree on, else the retail place."""
    e = _entry(rom, table)
    if rom.code_moved:
        return _table_by_content(rom, table)
    votes: Counter = Counter()
    for s in e["slots"]:
        if s + 4 <= rom.size:
            v = rom.u32(s)
            if ROM_BASE <= v < ROM_BASE + rom.size - 3:
                votes[v - ROM_BASE] += 1
    if votes:
        return votes.most_common(1)[0][0]
    return e["offset"]


class MovedTable(RomError):
    """The game was built again from source and this table could not be told apart; the rest of the export goes on without it."""


def _type_name_tables(data: bytes) -> list[int]:
    """Where 18 names of 7 bytes each sit in a row, most of them FireRed's own (a hack may rename a few)."""
    from . import text
    names = [text.encode(n) for n in VANILLA["type_names"]]
    names = [n.rstrip(b"\xff") + b"\xff" for n in names]
    votes: Counter = Counter()
    for i, n in enumerate(names):
        k = data.find(n)
        while k >= 0:
            votes[k - NAME_LEN * i] += 1
            k = data.find(n, k + 1)
    return [o for o, v in votes.items() if v >= 9 and o >= 0]


def _near_copies(data: bytes, retail: bytes, window: int = 24, alike: float = 0.8) -> list[int]:
    """Where a table that is `retail` but for a few values sits: every stretch of it that is still whole votes for a place."""
    votes: Counter = Counter()
    for i in range(0, len(retail) - window):
        w = retail[i:i + window]
        if sum(map(bool, w)) < 3:
            continue
        k = data.find(w)
        while k >= 0:
            votes[k - i] += 1
            k = data.find(w, k + 1)
    set_ = [i for i, v in enumerate(retail) if v]
    return [o for o in votes if o >= 0 and sum(data[o + i:o + i + 1] == retail[i:i + 1] for i in set_) >= alike * len(set_)]


def _table_by_content(rom: Rom, table: str) -> int:
    """The table in a game whose code words are not where retail has them, found by what is in it."""
    d, hits = rom.data, []
    if table == "gTypeEffectiveness":            # attacker, defender, x0/x0.5/x2; the Foresight marker; the end
        row = rb"(?:[\x00-\x1f][\x00-\x1f][\x00\x05\x14])"
        hits = [m.start() for m in re.finditer(row + rb"{60,}\xfe\xfe\x00" + row + rb"*\xff\xff\x00", d, re.S)]
        hits = [h + 3 * next((k for k in range(20) if any(d[h + 3 * k:h + 3 * k + 3])), 0) for h in hits]    # not the zeros before it
    elif table == "gTypeNames":
        hits = _type_name_tables(d)
    elif table == "gEnemyMonElevation":
        hits = _near_copies(d, bytes(VANILLA["elevation"]))
    elif table in ("gTrainerBackPicTable", "gTrainerBackPicPaletteTable"):       # {pointer, size, number}, then {pointer, number}
        pics = b"".join(rb"(?:..[\x00-\xff][\x08\x09].[\x20\x28]" + re.escape(bytes([i])) + rb"\x00)" for i in range(6))
        pals = b"".join(rb"(?:..[\x00-\xff][\x08\x09]" + re.escape(bytes([i])) + rb"\x00\x00\x00)" for i in range(6))
        hits = [m.start() + (48 if table.endswith("PaletteTable") else 0) for m in re.finditer(pics + pals, d, re.S) if m.start() % 4 == 0]
    if len(hits) != 1:
        raise MovedTable(f"{table} was not found: the game was built from source, so its code is not where FireRed has it")
    return hits[0]


# ---- type chart ---------------------------------------------------------------------------------------------------
def read_chart(rom: Rom) -> list[tuple[int, int, int]]:
    """(attacking type, defending type, multiplier x10) in ROM order. The 0xFE foresight marker is skipped."""
    o = table_offset(rom, "gTypeEffectiveness")
    out = []
    for i in range(MAX_ENTRIES):
        p = o + 3 * i
        if p + 3 > rom.size or rom.u8(p) == 0xFF:
            break
        a, d, m = rom.u8(p), rom.u8(p + 1), rom.u8(p + 2)
        if a == 0xFE:
            continue
        out.append((a, d, m))
    return out


def _matrix(entries) -> dict[tuple[int, int], int]:
    out: dict[tuple[int, int], int] = {}
    for a, d, m in entries:
        out.setdefault((a, d), m)
    return out


def chart_changes(rom: Rom) -> tuple[dict[tuple[int, int], tuple[int, int]], list[str]]:
    """{(atk, def): (retail multiplier, hack multiplier)} for every matchup the hack changed, and the problems found."""
    hack = read_chart(rom)
    problems = []
    if not hack:
        raise RomError("the type chart is empty")
    if len(hack) >= MAX_ENTRIES:
        problems.append("the type chart did not end (no 0xFF terminator within 600 entries); left alone")
        return {}, problems
    van = _matrix(VANILLA["type_chart"] and [t for t in VANILLA["type_chart"] if t[0] != 0xFE])
    now = _matrix(hack)
    ch = {}
    for k in sorted(set(van) | set(now)):
        a, b = van.get(k, NORMAL_MULT), now.get(k, NORMAL_MULT)
        if a != b:
            ch[k] = (a, b)
    return ch, problems


def _cell(m: int) -> str:
    return "______" if m == NORMAL_MULT else f"X({m / 10:.1f})"


def _type_values(tree: Path) -> dict[str, int]:
    h = (tree / "include/constants/pokemon.h").read_text()
    return {m[1]: int(m[2]) for m in re.finditer(r"\b(TYPE_[A-Z_]+)\s*=\s*(\d+)", h)}


def export_type_chart(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    rep: dict = {"changed": [], "unmapped_types": [], "difference_counts": {}}
    ch, problems = chart_changes(rom)
    if problems:
        rep["problems"] = problems
    path = tree / "src/data/types_info.h"
    src = path.read_text()
    vals = _type_values(tree)
    rows = {m[2]: m for m in re.finditer(r"^(\s*\[(TYPE_\w+)\]\s*=\s*\{)(.*?)(\},?)[ \t]*$", src, re.M)
            if m[2] in vals}
    edits: dict[str, dict[int, str]] = {}
    for (a, d), (old, new) in ch.items():
        an, dn = ST["types"].get(str(a)), ST["types"].get(str(d))
        if an is None or dn is None or an not in rows or dn not in vals:
            rep["unmapped_types"].append(f"{a}->{d}")
            continue
        edits.setdefault(an, {})[vals[dn]] = _cell(new)
        rep["changed"].append(f"{an} -> {dn}: x{old / 10:g} to x{new / 10:g}")
    if rep["changed"]:
        rep["difference_counts"]["type_chart"] = len(rep["changed"])
    if edits and not dry_run:
        for an, cells in edits.items():
            m = rows[an]
            parts = m[3].split(",")
            for col, txt in cells.items():
                if col >= len(parts):
                    continue
                pad = re.match(r"\s*", parts[col])[0]
                parts[col] = pad + txt
            line = m[1] + ",".join(parts) + m[4]
            src = src.replace(m[0], line)
        path.write_text(src)
    return rep


# ---- type names ---------------------------------------------------------------------------------------------------
def export_type_names(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """A type the hack renamed (not just re-cased: the retail names are upper case) gets the new name in `gTypesInfo`."""
    from . import export_text, text
    tree = Path(tree)
    rep: dict = {"changed": [], "difference_counts": {}}
    o = table_offset(rom, "gTypeNames")
    path = tree / "src/data/types_info.h"
    src = path.read_text()
    for t in range(18):
        p = o + NAME_LEN * t
        if p + NAME_LEN > rom.size:
            break
        nm = text.decode(rom.raw(p, NAME_LEN).split(b"\xff")[0]).strip()
        old = VANILLA["type_names"][t]
        const = ST["types"].get(str(t))
        if not nm or (nm.lower() == old.lower() and not export_text.OWN_SPELLING) or const is None or any(c in nm for c in '"\\'):
            continue
        # a hack's abbreviation of the expansion's own word (Fight, Electr) is not a rename
        m = re.search(r"(\[" + const + r"\]\s*=\s*\{\s*\.name\s*=\s*_\(\")([^\"]*)(\"\))", src)
        if not m or m[2] == nm or (m[2].lower().startswith(nm.lower()) and not export_text.OWN_SPELLING):
            continue
        rep["changed"].append(f"{const}: {m[2]} to {nm}")
        src = src[:m.start(2)] + nm + src[m.end(2):]
    if rep["changed"]:
        rep["difference_counts"]["type_names"] = len(rep["changed"])
        if not dry_run:
            path.write_text(src)
    return rep


# ---- shiny odds ---------------------------------------------------------------------------------------------------
def read_shiny_threshold(rom: Rom) -> int | None:
    """The hack's `shinyValue < N` limit, read from the `cmp r2, #N-1` retail code has in IsMonShiny; None when the code there
    is not that instruction any more (the hack rewrote the function)."""
    off = SLOTS.get(literals.version_key(rom), {}).get("shiny_cmp")
    if off is None or off + 2 > rom.size:
        return None
    if rom.u8(off + 1) != 0x2A:
        return None
    return rom.u8(off) + 1


def export_shiny_odds(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """SHINY_ODDS in include/constants/pokemon.h (the chance is SHINY_ODDS / 65536)."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    n = read_shiny_threshold(rom)
    if n is None:
        rep["skipped"] = "IsMonShiny no longer has the retail comparison"
        return rep
    path = tree / "include/constants/pokemon.h"
    src = path.read_text()
    m = re.search(r"(#define SHINY_ODDS )(\d+)", src)
    if not m:
        rep["skipped"] = "SHINY_ODDS not found in the tree"
        return rep
    rep["odds"] = f"{n}/65536"
    if n != 8 and n != int(m[2]):
        rep["difference_counts"]["shiny_odds"] = 1
        rep["changed"] = f"SHINY_ODDS {m[2]} to {n}"
        if not dry_run:
            path.write_text(src[:m.start(2)] + str(n) + src[m.end(2):])
    return rep


# ---- enemy sprite elevation ---------------------------------------------------------------------------------------
SPECIES_COUNT = 412        # FireRed's own species ids; later ids are the hack's own and have no fixed name


def export_enemy_elevation(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """How high above the ground each species' enemy sprite floats in battle (`gEnemyMonElevation`) into the species'
    `.enemyMonElevation`. Only species whose value differs from retail are written, and the whole expression is replaced (the
    expansion picks a value by P_GBA_STYLE_SPECIES_GFX; the ROM's value is written for both)."""
    from .export_species import TABLES, _blocks, aliases
    tree = Path(tree)
    o = table_offset(rom, "gEnemyMonElevation")
    van = VANILLA["elevation"]
    al = aliases(tree, "species.h", "SPECIES_")
    want: dict[str, int] = {}
    for sid in range(1, SPECIES_COUNT):
        if 252 <= sid <= 276 or o + sid >= rom.size:  # the unused slots between Celebi and Treecko
            continue
        n = TABLES["species"].get(str(sid))
        v = rom.u8(o + sid)
        if n and n != "SPECIES_NONE" and v != van[sid]:
            want[al.get(n, n)] = v
    diff: list[str] = []
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        parts, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            if name not in want:
                continue
            body = text[a:b]
            pat = re.compile(r"^( {1,8}\.enemyMonElevation\s*=\s*)(.*?)(,[ \t]*)$", re.M)
            if pat.search(body):
                if any(m[2].strip() != str(want[name]) for m in pat.finditer(body)):
                    diff.append(name)
                    parts.append(text[pos:a] + pat.sub(lambda m: m[1] + str(want[name]) + m[3], body))
                    pos = b
            elif want[name] != 0:  # the expansion leaves the field out when it is 0
                diff.append(name)
                at = re.search(r"^ {8}\.frontPicYOffset\s*=.*$", body, re.M)
                ins = f"        .enemyMonElevation = {want[name]},"
                body = body[:at.end()] + "\n" + ins + body[at.end():] if at else body + "\n" + ins
                parts.append(text[pos:a] + body)
                pos = b
        parts.append(text[pos:])
        if not dry_run and "".join(parts) != text:
            f.write_text("".join(parts))
    rep = {"differences": {"enemy_elevation": diff} if diff else {}, "species_wanted": len(want)}
    rep["difference_counts"] = {k: len(v) for k, v in rep["differences"].items()}
    return rep


# ---- battle music (J&J style: music by trainer class and by a music-set variable) --------------------------------
HOOK_BGM = 0x43FF2          # inside FireRed 1.0's GetBattleBGM: `ldr r0, [pc]; bx r0` in a hack that replaces the choice
_BGM_CLASS_CODE = bytes.fromhex("5428" "1dd0" "5728" "1bd0" "5a28" "1bd0")   # cmp r0,#84 / beq / cmp r0,#87 / beq / cmp r0,#90 / beq


def read_battle_music(data: bytes) -> dict | None:
    """The hack's battle music choice, or None if its code is not the shape this reads.

    The code (J&J, found by the hook in GetBattleBGM) returns a vanilla song for link and legendary battles. For a trainer it
    looks the trainer's class up in {class, song} pairs ending 0xFEFE; classes Leader/Elite Four/Champion (FRLG) and any class
    not in the pairs pick a column (3, 3, 4 and 2) of a row of five songs chosen by a variable. Wild battles use column 0, or 1
    for a double battle. A song of 0 means no override."""
    if len(data) < HOOK_BGM + 12 or data[HOOK_BGM:HOOK_BGM + 4] != bytes.fromhex("0148" "0047"):
        return None
    tgt = int.from_bytes(data[HOOK_BGM + 6:HOOK_BGM + 10], "little") - 0x08000001
    if not (0 < tgt < len(data) - 0x100) or _BGM_CLASS_CODE not in data[tgt:tgt + 0x80]:
        return None
    pool = [(tgt + o, int.from_bytes(data[tgt + o:tgt + o + 4], "little")) for o in range(0, 0xE0, 4)]
    words = [w for _, w in pool]
    try:
        i = words.index(0xFEFE)
        cls_ptr, row_ptr = words[i + 1], words[i + 2]
        var = next(w for w in words if 0x4000 <= w < 0x8000)
    except (ValueError, StopIteration):
        return None
    if not (cls_ptr >> 24 in (8, 9) and row_ptr >> 24 in (8, 9)):
        return None
    pairs, o = [], cls_ptr & 0x1FFFFFF
    while o + 4 <= len(data):
        c, s = int.from_bytes(data[o:o + 2], "little"), int.from_bytes(data[o + 2:o + 4], "little")
        if c == 0xFEFE:
            break
        pairs.append((c, s))
        o += 4
    rows, o = [], row_ptr & 0x1FFFFFF
    while o + 10 <= len(data) and int.from_bytes(data[o:o + 2], "little") != 0xFEFE:
        row = [int.from_bytes(data[o + 2 * k:o + 2 * k + 2], "little") for k in range(5)]
        if any(0x400 <= s < 0xFFFF for s in row) or all(s == 0xFFFF for s in row):          # no end mark in some: what follows is something else
            break
        rows.append(row)
        o += 10
    return {"pairs": pairs, "rows": rows, "var": var}


GET_BATTLE_BGM = 0x43FD4    # FireRed 1.0


def read_played_music(data: bytes) -> dict | None:
    """What a hack with a GetBattleBGM of its own answers for every trainer and every wild species: the routine is run on the ROM itself.
    {"trainers": {id: (class, song)}, "wild": {species: song}, "trainer": song, "species": song}, the last two being what most of them get."""
    from collections import Counter

    from .export import TABLES
    from .thumb import Gave, Thumb
    if data[0xAC:0xB0] != b"BPRE" or data[0xBC] or data[GET_BATTLE_BGM + 1:GET_BATTLE_BGM + 4] != b"\x48\x00\x47":
        return None

    def play(flags: int, trainer: int = 0, species: int = 0) -> int:
        cpu = Thumb(data)
        cpu.write(0x02022B4C, 4, flags)
        cpu.write(0x020386AE, 2, trainer)
        cpu.write(0x0202402C + 32, 2, species)
        return cpu.call(0x08000000 + GET_BATTLE_BGM, limit=20000) & 0xFFFF
    table = struct.unpack_from("<I", data, 0xFC00)[0] - 0x08000000
    trainers, wild = {}, {}
    try:
        for i in sorted(int(k) for k in TABLES["trainers"]):
            if i and table + 40 * i + 40 <= len(data):
                trainers[i] = (data[table + 40 * i + 1], play(8, trainer=i))
        for s in sorted(int(k) for k in TABLES["species"]):
            if 0 < s < 0x800:
                wild[s] = play(0, species=s)
    except Gave:
        return None
    if not trainers or not wild or any(not 0 < s < 0x400 for s in [*wild.values(), *(x for _, x in trainers.values())]):
        return None
    return {"trainers": trainers, "wild": wild, "species": Counter(wild.values()).most_common(1)[0][0],
            "trainer": Counter({c: s for c, s in trainers.values()}.values()).most_common(1)[0][0]}


def _played_music(tree: Path, heard: dict) -> tuple[str, dict]:
    """GetBattleBGM's C code for read_played_music's answers."""
    from collections import Counter

    from .export import TABLES
    songs: dict[int, list[str]] = {}

    def song(sid: int) -> str:
        n, songs[sid] = _song_expr(sid)
        return n
    heads = "".join((tree / "include/constants" / f).read_text() for f in ("opponents_frlg.h", "species.h"))
    known = set(re.findall(r"\b((?:TRAINER|SPECIES)_\w+)", heads))
    by_class: dict[str, Counter] = {}
    for c, s in heard["trainers"].values():
        if n := _trainer_class(tree, c):
            by_class.setdefault(n, Counter())[s] += 1
    usual = {n: k.most_common(1)[0][0] for n, k in by_class.items()}

    def cases(rows: dict[str, int]) -> str:
        by: dict[int, list[str]] = {}
        for n, s in rows.items():
            by.setdefault(s, []).append(n)
        return "".join("".join(f"    case {n}:\n" for n in names) + f"        return {song(s)};\n" for s, names in sorted(by.items()))
    own = {n: s for i, (c, s) in heard["trainers"].items() if (n := TABLES["trainers"].get(str(i))) in known and s != usual.get(_trainer_class(tree, c), heard["trainer"])}
    from .export_species import aliases
    same = aliases(tree, "species.h", "SPECIES_")
    species = {same.get(n, n): s for i, s in heard["wild"].items() if (n := TABLES["species"].get(str(i))) in known and n != "SPECIES_NONE" and s != heard["species"]}
    code = f"""
// Battle music as the hack's own routine answers it (upc export_battle_music): by trainer, by class, by wild species.
@GUARDS@

static u32 UpcSongOfTrainer(u32 trainerId)
{{
    switch (trainerId)
    {{
{cases(own)}    default:
        break;
    }}
    switch (GetTrainerClassFromId(trainerId))
    {{
{cases({n: s for n, s in usual.items() if s != heard["trainer"]})}    default:
        return 0;
    }}
}}

static u32 UpcSongOfSpecies(u32 species)
{{
    switch (species)
    {{
{cases(species)}    default:
        return 0;
    }}
}}

u16 GetBattleBGM(void)
{{
    u32 song = 0;

    if (gBattleTypeFlags & (BATTLE_TYPE_LINK | BATTLE_TYPE_RECORDED_LINK | BATTLE_TYPE_LEGENDARY | BATTLE_TYPE_FRONTIER | BATTLE_TYPE_TRAINER_HILL))
        return UpcVanillaGetBattleBGM();
    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)
    {{
        song = UpcSongOfTrainer(TRAINER_BATTLE_PARAM.opponentA);
        if (song == 0 && gBattleTypeFlags & BATTLE_TYPE_TWO_OPPONENTS)
            song = UpcSongOfTrainer(TRAINER_BATTLE_PARAM.opponentB);
        if (song == 0)
            song = {song(heard["trainer"])}; // any other trainer's
    }}
    else
    {{
        song = UpcSongOfSpecies(GetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_SPECIES));
        if (song == 0 && gBattleTypeFlags & BATTLE_TYPE_DOUBLE)
            song = UpcSongOfSpecies(GetMonData(&gParties[B_TRAINER_OPPONENT_A][1], MON_DATA_SPECIES));
        if (song == 0)
            song = {song(heard["species"])}; // any other wild one's
    }}
    return song != 0 ? song : UpcVanillaGetBattleBGM();
}}
"""
    return code.replace("@GUARDS@", _song_guards(songs)), {"classes": sum(s != heard["trainer"] for s in usual.values()), "trainers": len(own), "species": len(species)}


def _song_expr(sid: int) -> tuple[str, list[str]]:
    """(macro name, candidate constants) for the hack's song id; the macro is 0 if the tree has none of them."""
    from . import export_music
    cats = json.loads((Path(__file__).parent / "data" / "script_values.json").read_text())["categories"]["song"]
    name = cats.get(str(sid)) or export_music.NEW_SONGS.get(sid) or f"MUS_UPC_{sid}"
    cands = [name] if name.startswith("MUS_UPC_") else list(dict.fromkeys([name, (name if name.startswith("MUS_RG_") else name.replace("MUS_", "MUS_RG_", 1)), name.replace("MUS_RS_", "MUS_", 1), f"MUS_UPC_{sid}"]))
    return f"UPC_SONG_{sid}", cands


def _trainer_class(tree: Path, cid: int) -> str | None:
    """The tree's constant for the hack's trainer class."""
    from .export import TABLES
    label = TABLES["trainer_class"].get(str(cid))
    if not label:
        return None
    consts = (Path(tree) / "include/constants/trainers.h").read_text()
    n = "TRAINER_CLASS_" + label.upper().replace(" ", "_")
    return next((c for c in (n, n + "_FRLG") if re.search(rf"\b{c}\b", consts)), None)


def _song_guards(songs: dict[int, list[str]]) -> str:
    return "\n".join(
        f"#ifndef UPC_SONG_{sid}\n" + "".join(
            f"#ifdef {c}\n#define UPC_SONG_{sid} {c}\n#else\n" for c in cands) + f"#define UPC_SONG_{sid} 0\n" + "#endif\n" * len(cands) + "#endif"
        for sid, cands in sorted(songs.items()))


EYE_MUSIC_HOOK = 0x80628            # FireRed 1.0: SetUpTrainerEncounterMusic


def read_eye_music(d: bytes) -> list[int] | None:
    """CFRU with ENCOUNTER_MUSIC_BY_CLASS: the song that plays when a trainer sees the player, by trainer class (0: the boys' one).
    Without it the song goes by a number in the trainer's data, as in FireRed, which such a hack need not have kept in order."""
    if d[0xAC:0xB0] != b"BPRE" or len(d) < 0x1000000 or d[EYE_MUSIC_HOOK + 1:EYE_MUSIC_HOOK + 4] != b"\x48\x00\x47":
        return None
    at = struct.unpack_from("<I", d, ((EYE_MUSIC_HOOK + 4) & ~3) + 4 * d[EYE_MUSIC_HOOK])[0] - 0x08000001
    if not 0 < at < len(d) - 0x80:
        return None
    for o in range(at, at + 0x60, 2):
        a, b, c, e = struct.unpack_from("<4H", d, o)
        if (a, c, e) == (0x7843, 0x005B, 0x5A98) and b >> 8 == 0x4A:       # ldrb r3, [trainer, #1]; ldr r2, =table; lsls r3, #1; ldrh r0, [r3, r2]
            t = struct.unpack_from("<I", d, ((o + 6) & ~3) + 4 * (b & 0xFF))[0] - 0x08000000
            return list(struct.unpack_from("<256H", d, t)) if 0 < t < len(d) - 512 else None
    return None


def export_eye_music(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree, rep = Path(tree), {"difference_counts": {}}
    table = read_eye_music(rom.data)
    p = tree / "src/battle_setup.c"
    src = p.read_text()
    old = "    music = gTrainerApproachMusicStyles[musicStyle];\n"
    head = "void PlayTrainerEncounterMusic(void)\n{\n"
    if table is None or "UpcEyeMusic" in src:
        return {**rep, "skipped": "by each trainer's own number, as in FireRed"}
    if src.count(old) != 1 or src.count(head) != 1:
        return {**rep, "failed": ["src/battle_setup.c"]}
    songs, lines, seen = {}, [], set()
    for cid in range(107):
        c, sid = _trainer_class(tree, cid), table[cid]
        if c is None or c in seen or not 0 < sid < 0x400:
            continue
        seen.add(c)
        n, songs[sid] = _song_expr(sid)
        lines.append(f"    case {c}: return {n};")
    first, songs[0x11D] = _song_expr(0x11D)
    code = (f"// UPC: the song a trainer of this class comes with\n{_song_guards(songs)}\n\nstatic u32 UpcEyeMusic(u32 trainerClass)\n{{\n    switch (trainerClass)\n    {{\n"
            + "\n".join(lines) + f"\n    }}\n    return {first};\n}}\n\n")
    src = src.replace(old, old + "    if (UpcEyeMusic(GetTrainerClassFromId(trainerId)) != 0)\n        music = UpcEyeMusic(GetTrainerClassFromId(trainerId));\n").replace(head, code + head)
    if not dry_run:
        p.write_text(src)
    rep["classes"], rep["difference_counts"]["eye_music"] = len(lines), 1
    return rep


def export_battle_music(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """GetBattleBGM follows the hack's class and variable music tables (see read_battle_music)."""
    from .export import TABLES
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    path = tree / "src/pokemon.c"
    src = path.read_text()
    if "UpcVanillaGetBattleBGM" in src:
        rep["skipped"] = "already carried"
        return rep
    head = "u16 GetBattleBGM(void)\n{"
    if heard := read_played_music(rom.data):
        code, found = _played_music(tree, heard)
        if src.count(head) != 1:
            return {**rep, "failed": ["src/pokemon.c: GetBattleBGM"]}
        if not dry_run:
            path.write_text(src.replace(head, "static u16 UpcVanillaGetBattleBGM(void)\n{", 1) + code)
        return {**rep, **found, "difference_counts": {"battle_music": 1}}
    bgm = read_battle_music(rom.data)
    if bgm is None:
        rep["skipped"] = "no custom battle music choice in GetBattleBGM"
        return rep
    consts = (tree / "include/constants/trainers.h").read_text()

    def cls(cid):
        label = TABLES["trainer_class"].get(str(cid))
        if not label:
            return None
        n = "TRAINER_CLASS_" + label.upper().replace(" ", "_")
        for c in (n, n + "_FRLG"):
            if re.search(rf"\b{c}\b", consts):
                return c
        return None

    songs: dict[int, list[str]] = {}

    def song(sid):
        if sid in (0, 0xFFFF):
            return "0"
        n, cands = _song_expr(sid)
        songs[sid] = cands
        return n

    skipped = []
    case_lines = []
    seen = set()
    for c, s in bgm["pairs"]:
        if s in (0, 0xFFFF) or c in seen:   # padding, and the first pair for a class is the one the hack finds
            continue
        seen.add(c)
        name = cls(c)
        if name is None:
            skipped.append(f"class {c}")
            continue
        case_lines.append(f"    case {name}: return {song(s)};")
    special = {}
    for cid, col in ((84, 3), (87, 3), (90, 4)):
        n = cls(cid)
        if n:
            special[n] = col
    col_lines = "\n".join(f"    case {n}: return {c};" for n, c in special.items())
    rows = "\n".join("    {" + ", ".join(song(s) for s in r) + "}," for r in bgm["rows"])
    guards = "\n".join(
        f"#ifndef UPC_SONG_{sid}\n" + "".join(
            f"#ifdef {c}\n#define UPC_SONG_{sid} {c}\n#else\n" for c in cands) + f"#define UPC_SONG_{sid} 0\n" + "#endif\n" * len(cands) + "#endif"
        for sid, cands in sorted(songs.items()))
    code = f"""
// Battle music the way the hack chooses it (upc export_battle_music): by trainer class, then by a music set held in a variable.
{guards}

static const u16 sUpcBattleMusicSets[][5] =
{{
{rows}
}};

static u8 UpcBattleMusicColumn(u8 trainerClass)
{{
    switch (trainerClass)
    {{
{col_lines}
    }}
    return 2;
}}

static u16 UpcBattleMusicByClass(u8 trainerClass)
{{
    switch (trainerClass)
    {{
{chr(10).join(case_lines)}
    }}
    return 0;
}}

static u16 UpcBattleBGMOverride(void)
{{
    u8 column;
    u16 set, song;

    if (gBattleTypeFlags & (BATTLE_TYPE_LINK | BATTLE_TYPE_RECORDED_LINK | BATTLE_TYPE_LEGENDARY))
        return 0;
    if (gBattleTypeFlags & BATTLE_TYPE_TRAINER)
    {{
        u8 trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);

        song = UpcBattleMusicByClass(trainerClass);
        if (song != 0)
            return song;
        column = UpcBattleMusicColumn(trainerClass);
    }}
    else
    {{
        column = (gBattleTypeFlags & BATTLE_TYPE_DOUBLE) ? 1 : 0;
    }}
    set = VarGet({bgm['var']:#x});
    if (set >= ARRAY_COUNT(sUpcBattleMusicSets))
        return 0;
    return sUpcBattleMusicSets[set][column];
}}

u16 GetBattleBGM(void)
{{
    u16 song = UpcBattleBGMOverride();

    return song != 0 ? song : UpcVanillaGetBattleBGM();
}}
"""
    rep["classes"] = len(case_lines)
    rep["music_sets"] = len(bgm["rows"])
    if skipped:
        rep["unmapped_classes"] = skipped
    rep["difference_counts"]["battle_music"] = 1
    if not dry_run:
        out = src.replace("u16 GetBattleBGM(void)\n{", "u16 UpcVanillaGetBattleBGM(void)\n{", 1)
        if out == src:
            rep["skipped"] = "GetBattleBGM not found in the tree"
            return rep
        out = out.replace("u16 UpcVanillaGetBattleBGM(void)\n{", "static u16 UpcVanillaGetBattleBGM(void)\n{", 1)
        path.write_text(out + code)
    return rep


def flag_const(tree: Path, v: int) -> str:
    """What the exported scripts call the hack's flag v: FireRed's name where the tree has it (the number behind a name can differ
    between the two games), otherwise the number."""
    from .export_maps import T
    heads = "".join(p.read_text(errors="ignore") for p in sorted((Path(tree) / "include/constants").glob("flags*.h")))
    for n in [T["flags"].get(str(v)), *T["flag_aliases"].get(str(v), [])]:
        if n and re.search(rf"#define\s+{n}\b", heads):
            return n
    return f"{v:#x}"


# ---- player avatar override (J&J: a flag makes InitPlayerAvatar take the avatar's gender from a script variable) ----
HOOK_AVATAR = 0x5CA4C       # inside FireRed 1.0's InitPlayerAvatar: `ldr r0, [pc]; bx r0`
VAR_0X8000_RAM = 0x020370B8


def read_avatar_override(data: bytes) -> int | None:
    """The flag that switches the override on, or None. The code is `movs r0,#a; lsls r0,#b; adds r0,#c` (the flag),
    FlagGet, then VAR_0x8000 replaces the gender unless it is 0xFF."""
    if len(data) < HOOK_AVATAR + 8 or data[HOOK_AVATAR:HOOK_AVATAR + 4] != bytes.fromhex("0048" "0047"):
        return None
    tgt = int.from_bytes(data[HOOK_AVATAR + 4:HOOK_AVATAR + 8], "little") - 0x08000001
    if not (0 < tgt < len(data) - 0x80):
        return None
    code = data[tgt:tgt + 0x40]
    a, lsl, c = code[0:2], code[2:4], code[4:6]
    if a[1] != 0x20 or lsl[1] != 0x00 or c[1] != 0x30 or (lsl[0] & 0x3F) != 0:
        return None
    flag = (a[0] << ((int.from_bytes(lsl, "little") >> 6) & 0x1F)) + c[0]
    if VAR_0X8000_RAM.to_bytes(4, "little") not in data[tgt:tgt + 0x40]:
        return None
    return flag


def export_avatar_override(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """InitPlayerAvatar: while the hack's flag is set, the avatar's gender comes from VAR_0x8000 (0xFF leaves it alone)."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    flag = read_avatar_override(rom.data)
    if flag is None:
        rep["skipped"] = "no avatar override in InitPlayerAvatar"
        return rep
    path = tree / "src/field_player_avatar.c"
    src = path.read_text()
    marker = "    struct ObjectEventTemplate playerObjEventTemplate;\n    u8 objectEventId;\n    struct ObjectEvent *objectEvent;\n"
    head = "void InitPlayerAvatar(s16 x, s16 y, enum Direction direction, enum Gender gender)\n{\n"
    if "UPC avatar override" in src:
        rep["skipped"] = "already carried"
        return rep
    i = src.find(head)
    if i < 0 or marker not in src[i:i + len(head) + len(marker) + 4]:
        rep["skipped"] = "InitPlayerAvatar is not in the shape this edits"
        return rep
    j = i + len(head) + len(marker)
    patch = (f"\n    // UPC avatar override: while flag {flag:#x} is set the hack takes the avatar from VAR_0x8000 (0 or 1; 0xFF leaves it alone)\n"
             f"    if (FlagGet({flag_const(tree, flag)}) && gSpecialVar_0x8000 <= 1)\n        gender = gSpecialVar_0x8000;\n")
    rep["flag"] = f"{flag:#x}"
    rep["difference_counts"]["avatar_override"] = 1
    if not dry_run:
        path.write_text(src[:j] + patch + src[j:])
    return rep


# ---- scripted initial moveset (J&J: while a variable is set, a new Pokemon gets the moves held in VAR_0x8003 onward) ----
HOOK_MOVESET = 0x3EA46      # inside FireRed 1.0's GiveBoxMonInitialMoveset, the call that gives each level up move
VAR_0X8003_RAM = 0x020370BE


def read_scripted_moveset(data: bytes) -> int | None:
    """The variable that switches the override on, or None. The code starts `push {r2,r3}; ldr r0,[pc,#n]` (the variable),
    calls VarGet, and reads the four moves from gSpecialVar_0x8003."""
    if len(data) < HOOK_MOVESET + 10 or data[HOOK_MOVESET:HOOK_MOVESET + 4] != bytes.fromhex("0148" "0047"):
        return None
    tgt = int.from_bytes(data[HOOK_MOVESET + 6:HOOK_MOVESET + 10], "little") - 0x08000001
    if not (0 < tgt < len(data) - 0x100) or data[tgt:tgt + 2] != bytes.fromhex("0cb4") or data[tgt + 3] != 0x48:
        return None
    lit = ((tgt + 2 + 4) & ~3) + data[tgt + 2] * 4
    var = int.from_bytes(data[lit:lit + 4], "little")
    if not 0x4000 <= var < 0x8000 or VAR_0X8003_RAM.to_bytes(4, "little") not in data[tgt:tgt + 0x80]:
        return None
    return var


def read_flag_moveset(data: bytes) -> int | None:
    """Odyssey's form: `movs r0,#a; lsls r0,#b; adds r0,#c` (a flag), FlagGet, then the four moves from gSpecialVar_0x8000."""
    for t in _hook_near(data, HOOK_MOVESET - 0x30, 0x50):
        c = data[t:t + 8]
        if c[:2] == b"\x0f\xb4" and c[3] == 0x20 and c[5] == 0 and c[7] == 0x30 and {0x0806E6D1, 0x020370B8, 0x0803E8B1} <= _words(data, t, 0x80):
            return (c[2] << (int.from_bytes(c[4:6], "little") >> 6 & 31)) + c[6]
    return None


def export_scripted_moveset(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """GiveBoxMonInitialMoveset: while the hack's variable is set and VAR_0x8003 holds a move, the new mon gets the moves in
    VAR_0x8003 to VAR_0x8006 (zeros skipped) instead of its level up moves. With 0 in VAR_0x8003 the hack gives no moves at
    all; the port gives the level up moves instead, since a Pokemon with no moves cannot battle."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    var = read_scripted_moveset(rom.data)
    flag = read_flag_moveset(rom.data) if var is None else None
    if var is None and flag is None:
        rep["skipped"] = "no scripted moveset in GiveBoxMonInitialMoveset"
        return rep
    path = tree / "src/pokemon.c"
    src = path.read_text()
    head = "void GiveBoxMonInitialMoveset(struct BoxPokemon *boxMon) //Credit: AsparagusEduardo\n{\n"
    if "UPC scripted moveset" in src:
        rep["skipped"] = "already carried"
        return rep
    i = src.find(head)
    if i < 0:
        rep["skipped"] = "GiveBoxMonInitialMoveset is not in the shape this edits"
        return rep
    first = "0x8003" if flag is None else "0x8000"
    cond = f"VarGet({var:#x}) != 0" if flag is None else f"FlagGet({flag_const(tree, flag)})"
    patch = (f"    // UPC scripted moveset: while this is set the hack gives the four moves held in the variables from {first} on\n"
             f"    if ({cond} && (u8)gSpecialVar_{first} != 0)\n    {{\n"
             f"        const u16 *scripted = &gSpecialVar_{first};\n        s32 slot;\n\n"
             "        for (slot = 0; slot < MAX_MON_MOVES; slot++)\n"
             "            if (scripted[slot] != 0)\n                GiveMoveToBoxMon(boxMon, scripted[slot]);\n        return;\n    }\n\n")
    rep["variable" if flag is None else "flag"] = f"{var if flag is None else flag:#x}"
    rep["difference_counts"]["scripted_moveset"] = 1
    if not dry_run:
        j = i + len(head)
        path.write_text(src[:j] + patch + src[j:])
    return rep


# ---- bag capacity (the Items pocket size the hack's SetBagPocketsPointers sets) ------------------------------------
SET_BAG_POCKETS = 0x99E44   # FireRed 1.0 SetBagPocketsPointers
POCKET_MACROS = ["BAG_ITEMS_COUNT", "BAG_KEYITEMS_COUNT", "BAG_POKEBALLS_COUNT", "BAG_TMHM_COUNT", "BAG_BERRIES_COUNT"]
FR_POCKETS = {"BAG_ITEMS_COUNT": 42, "BAG_KEYITEMS_COUNT": 30, "BAG_POKEBALLS_COUNT": 13, "BAG_TMHM_COUNT": 58, "BAG_BERRIES_COUNT": 43}   # vanilla FireRed


def read_items_capacity(data: bytes) -> int | None:
    """The Items pocket size the hack stores in gBagPockets[0].capacity, or None if the code is not a plain immediate.

    Follows a `ldr rN,[pc]; bx rN` or `ldr r3,[pc]; bx r3` hook, then tracks `movs rN,#imm` and `lsls rN,#n` until the first
    `strb/strh rN,[rM,#4]`, the capacity field of the first pocket."""
    pos = _follow_hook(data, SET_BAG_POCKETS)
    hw = lambda o: int.from_bytes(data[o:o + 2], "little")
    regs: dict[int, int] = {}
    for o in range(pos, pos + 0x40, 2):
        w = hw(o)
        if (w & 0xF800) == 0x2000:                       # movs rd,#imm
            regs[(w >> 8) & 7] = w & 0xFF
        elif (w & 0xF800) == 0x0000 and (w >> 6) & 0x1F and ((w >> 3) & 7) in regs:   # lsls rd,rm,#n
            regs[w & 7] = regs[(w >> 3) & 7] << ((w >> 6) & 0x1F)
        elif (w & 0xF800) in (0x7000, 0x8000) and ((w >> 6) & 0x1F) == (4 if (w & 0xF800) == 0x7000 else 2):   # strb/strh [rn,#4]
            v = regs.get(w & 7)
            return v if v and 8 <= v <= 1000 else None
    return None


def _follow_hook(data: bytes, pos: int) -> int:
    hw = lambda o: int.from_bytes(data[o:o + 2], "little")
    for _ in range(2):
        w = hw(pos)
        if (w & 0xF800) == 0x4800 and hw(pos + 2) & 0xFF80 == 0x4700:   # ldr rN,[pc,#]; bx rM
            lit = ((pos + 4) & ~3) + (w & 0xFF) * 4
            pos = (int.from_bytes(data[lit:lit + 4], "little") & ~1) - 0x08000000
        elif w == 0x4B00 and hw(pos + 2) == 0x4718:                       # ldr r3,[pc]; bx r3
            pos = (int.from_bytes(data[pos + 4:pos + 8], "little") & ~1) - 0x08000000
        else:
            break
    return pos


def read_pocket_table(data: bytes) -> list[int] | None:
    """The five pocket sizes (Items, Key Items, Balls, TM/HM, Berries) from a hack whose SetBagPocketsPointers copies a table of
    {pointer, capacity} entries (Unbound), or None."""
    pos = _follow_hook(data, SET_BAG_POCKETS)
    for o in range(pos, pos + 0x20, 2):
        w = int.from_bytes(data[o:o + 2], "little")
        if (w & 0xFF00) == 0x4B00:                      # ldr r3,[pc,#]
            lit = ((o + 4) & ~3) + (w & 0xFF) * 4
            tbl = int.from_bytes(data[lit:lit + 4], "little") - 0x08000000
            if not 0 < tbl < len(data) - 0x30:
                continue
            caps = []
            for k in range(5):
                ptr, cap = (int.from_bytes(data[tbl + 8 + 8 * k + a:tbl + 12 + 8 * k + a], "little") for a in (0, 4))
                if ptr >> 24 != 2 or not 8 <= cap <= 2000:
                    break
                caps.append(cap)
            if len(caps) == 5:
                return caps
    return None


BAG_SLOT_BUDGET = 240   # pocket slots SaveBlock1 can hold in a port: the expansion assert fails past 246 (measured with the real compiler flags on a QoL port)
POCKET_MAX = 250        # the bag menu counts a pocket's stacks in a byte
# what the expansion can leave out of the save (include/config/save.h), in the order a bigger bag takes it, and the slots each frees
FREEABLE = [("FREE_MYSTERY_EVENT_BUFFERS", 1104 // 4 - 4), ("FREE_MYSTERY_GIFT", 876 // 4 - 4)]


def export_bag_capacity(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Each pocket holds at least what FireRed's and the expansion's do, and as many as the hack's, as far as SaveBlock1 has room.

    SaveBlock1 has a fixed number of sectors and a static assert (SaveBlock1FreeSpace) fails past 246 pocket slots in total,
    so a hack with a bigger bag than that (QoL 250 Items, Odyssey 400, Unbound 778 slots) is clamped, Items first."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    table = read_pocket_table(rom.data)
    wish = dict(zip(POCKET_MACROS, table)) if table else {"BAG_ITEMS_COUNT": read_items_capacity(rom.data) or 0}
    path = tree / "include/constants/global.h"
    src = path.read_text()
    have = {}
    for name in POCKET_MACROS:
        m = re.search(rf"#define {name} (\d+)", src)
        if not m:
            rep["skipped"] = f"{name} not found"
            return rep
        have[name] = int(m.group(1))
    floor = {n: max(have[n], FR_POCKETS[n]) for n in POCKET_MACROS}
    from . import firered_data
    tms = firered_data.num_tm(rom) + firered_data.NUM_HM      # each different TM needs a slot
    want = {n: min(POCKET_MAX, max(floor[n], wish.get(n, 0), tms if n == "BAG_TMHM_COUNT" else 0)) for n in POCKET_MACROS}
    spare = max(0, BAG_SLOT_BUDGET - sum(floor.values()))
    cfg = tree / "include/config/save.h"
    text = cfg.read_text() if cfg.exists() else ""
    for flag, slots in FREEABLE:       # e-Reader and Mystery Gift need Nintendo's servers and cards; the hack's bag is worth more
        if sum(want.values()) - sum(floor.values()) <= spare:
            break
        text, k = re.subn(rf"(#define {flag}\s+)FALSE", r"\1TRUE", text)
        if k:
            spare += slots
            rep.setdefault("left_out_of_the_save", []).append(flag)
    out = dict(floor)
    for n in ["BAG_TMHM_COUNT", "BAG_ITEMS_COUNT", "BAG_BERRIES_COUNT", "BAG_POKEBALLS_COUNT", "BAG_KEYITEMS_COUNT"]:
        add = min(spare, want[n] - floor[n])
        out[n] += add
        spare -= add
    clamped = {n: (want[n], out[n]) for n in POCKET_MACROS if want[n] != out[n]}
    changed = {}
    for n in POCKET_MACROS:
        if out[n] != have[n]:
            src = re.sub(rf"#define {n} \d+", f"#define {n} {out[n]}", src, count=1)
            changed[n] = out[n]
    rep["pockets"] = changed or "unchanged"
    if clamped:
        rep["clamped_to_fit_saveblock1"] = {n: {"hack": w, "port": g} for n, (w, g) in clamped.items()}
    if changed:
        rep["difference_counts"]["bag_capacity"] = len(changed)
        if not dry_run:
            path.write_text(src)
            if text:
                cfg.write_text(text)
    return rep


# ---- Modern-mode TM prices (J&J QoL: a 50 entry price table used instead of the items' own price) -------------------
ITEM_GET_PRICE = 0x9A900     # FireRed 1.0 ItemId_GetPrice
TM_MOVES_TABLE = 0x45A5A4    # FireRed 1.0 sTMHMMoves: TM01-TM50 then HM01-HM08


def read_tm_prices(data: bytes) -> list[int] | None:
    """The 50 prices a hack's ItemId_GetPrice takes for TM01-TM50 from a table, or None.

    Follows the hook, requires `cmp r1,#0x31` on (item - 0x121), then takes the first literal pointing at 50 plausible prices."""
    pos = _follow_hook(data, ITEM_GET_PRICE)
    if pos == ITEM_GET_PRICE:
        return None
    window = data[pos:pos + 0x140]
    if b"\x31\x29" not in window:                      # cmp r1, #0x31
        return None
    for o in range(pos, pos + 0x140, 4):
        v = int.from_bytes(data[o:o + 4], "little")
        t = v - 0x08000000
        if 0 < t < len(data) - 100 and t % 2 == 0 and v >> 24 == 8:
            prices = [int.from_bytes(data[t + 2 * k:t + 2 * k + 2], "little") for k in range(50)]
            if all(100 <= p <= 60000 and p % 100 == 0 for p in prices):
                return prices
    return None


def export_modern_tm_prices(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """In Modern mode a TM costs what the hack's table says (Classic keeps the item's own price)."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    prices = read_tm_prices(rom.data)
    if not prices:
        return rep
    menu = tree / "src/upc_battle_mode_menu.c"
    item_c = tree / "src/item.c"
    if not menu.exists() or not item_c.exists():
        rep["skipped"] = "no Battle Mode menu to key the prices on"
        return rep
    flag = re.search(r"#define UPC_FLAG_CLASSIC_MODE (\w+)", menu.read_text())
    from .export import TABLES
    moves = TABLES["moves"]
    tms_h = (tree / "include/constants/tms_hms.h").read_text() if (tree / "include/constants/tms_hms.h").exists() else ""
    known = set(re.findall(r"\bF\((\w+)\)", tms_h))
    rows = []
    for i, p in enumerate(prices):
        mv = int.from_bytes(rom.data[TM_MOVES_TABLE + 2 * i:TM_MOVES_TABLE + 2 * i + 2], "little")
        name = moves.get(str(mv), "")[5:]
        if name in known:
            rows.append((f"ITEM_TM_{name}", p))
    src = item_c.read_text()
    if not flag or "UpcModernTmPrice" in src or not rows:
        rep["skipped"] = "already applied" if "UpcModernTmPrice" in src else "no TM items matched"
        return rep
    table = "".join(f"    {{ {n}, {p} }},\n" for n, p in rows)
    helper = (
        "// UPC: Modern mode TM prices from the hack price table (Classic keeps the base item price)\n"
        "static const struct { u16 item; u16 price; } sUpcModernTmPrices[] =\n{\n" + table + "};\n\n"
        "static u32 UpcModernTmPrice(enum Item itemId, u32 price)\n{\n    u32 i;\n\n"
        f"    if (FlagGet({flag.group(1)}))\n        return price;\n"
        "    for (i = 0; i < ARRAY_COUNT(sUpcModernTmPrices); i++)\n"
        "        if (sUpcModernTmPrices[i].item == itemId)\n            return sUpcModernTmPrices[i].price;\n    return price;\n}\n\n")
    new, n = re.subn(r"u32 GetItemPrice\(enum Item itemId\)\n\{\n    return gItemsInfo\[SanitizeItemId\(itemId\)\]\.price;\n\}",
                     lambda m: helper + "u32 GetItemPrice(enum Item itemId)\n{\n    return UpcModernTmPrice(itemId, gItemsInfo[SanitizeItemId(itemId)].price);\n}", src, count=1)
    if not n:
        rep["skipped"] = "GetItemPrice not in the expected form"
        return rep
    rep["tm_prices"] = len(rows)
    rep["difference_counts"]["modern_tm_prices"] = len(rows)
    if "event_data.h" not in new:
        new = new.replace('#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n', 1)
    if not dry_run:
        item_c.write_text(new)
    return rep


# ---- map music by story variable (Rocket Edition: a table checked before the map header's own music) ----------------
LOCATION_MUSIC = 0x55D70     # FireRed 1.0 GetLocationMusic area: where the hack keeps the pointer to its replacement


def read_map_music(data: bytes) -> list[tuple[int, int, int, int, int]] | None:
    """[(map group, map num, song, var, value)] from a routine that looks a map up in an 0xFFFF ended table, compares a variable
    (GetVarPointer) and otherwise returns the map header's music."""
    for v in {int.from_bytes(data[o:o + 4], "little") for o in range(LOCATION_MUSIC - 0x40, LOCATION_MUSIC + 0x40, 4)}:
        t = (v & ~1) - 0x08000000
        if not v & 1 or not 0x760000 <= t < len(data) - 0x60:
            continue
        code = data[t:t + 0x60]
        lits = {int.from_bytes(code[k:k + 4], "little") for k in range(0, 0x60, 4)}
        if not {0x0806E455, 0x08055239, 0xFFFF} <= lits or b"\x00\x8a" not in code:   # GetVarPointer, the map header, ldrh r0,[r0,#16]
            continue
        lit = ((t + 2 + 4) & ~3) + (data[t + 2]) * 4
        table = int.from_bytes(data[lit:lit + 4], "little") - 0x08000000
        rows = []
        while 0 < table < len(data) - 8 and len(rows) < 256:
            g, n = data[table], data[table + 1]
            if (g, n) == (0xFF, 0xFF):
                return rows
            rows.append((g, n, *(int.from_bytes(data[table + k:table + k + 2], "little") for k in (2, 4, 6))))
            table += 8
    return None


def read_seconds_counter(rom: Rom) -> tuple[int, int] | None:
    """(flag, variable) of the public hook in PlayTimeCounter_Update that counts seconds in a variable while the flag is set and
    the player is free to move, for scenes that wait on the player's time (Ghost Grey: 0x4C8, 0x40D5)."""
    import struct
    d = rom.data
    if rom.game_code != "BPRE" or rom.revision != 0:
        return None
    for o in range(0x5486C, 0x548B0, 4):
        f = struct.unpack_from("<I", d, o)[0]
        if not f & 1 or f >> 24 not in (8, 9) or (f & 0x1FFFFFF) < 0x700000 or (f & 0x1FFFFFF) + 0x80 > len(d):
            continue
        a = (f & 0x1FFFFFF) - 1
        lits = [struct.unpack_from("<I", d, x)[0] for x in range((a + 3) & ~3, a + 0x70, 4)]
        if {0x0806E6D1, 0x08069959, 0x0806E569, 0x0806E585} <= set(lits):       # FlagGet, ArePlayerFieldControlsLocked, VarGet, VarSet
            tail = lits[lits.index(0x0806E6D1):]                                 # the pool, past the code
            var = next((v for v in tail if 0x4000 <= v < 0x4700), None)
            flag = next((v for v in tail if 0 < v < 0x4000), None)
            if var and flag:
                return flag, var
    return None


def export_seconds_counter(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    p = Path(tree) / "src/play_time.c"
    got = read_seconds_counter(rom)
    at = "    gSaveBlock2Ptr->playTimeSeconds++;\n"
    if not got or not p.exists():
        return {}
    c = p.read_text()
    if at not in c or "UPC: the hack counts" in c:
        return {"skipped": "already carried" if "UPC: the hack counts" in c else "PlayTimeCounter_Update not in the expected form"}
    flag, var = got
    c = c.replace(at, at + f"    // UPC: the hack counts the player's free seconds in a variable while a flag is set\n    if (FlagGet({flag:#x}) && !ArePlayerFieldControlsLocked() && VarGet({var:#x}) != 0xFFFF)\n"
                  f"        VarSet({var:#x}, VarGet({var:#x}) + 1);\n", 1)
    c = c.replace('#include "play_time.h"\n', '#include "play_time.h"\n#include "event_data.h"\n#include "script.h"\n', 1)
    if not dry_run:
        p.write_text(c)
    return {"flag": hex(flag), "variable": hex(var)}


def export_map_music(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Maps whose music follows a story variable (see read_map_music)."""
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    rows = read_map_music(rom.data)
    if not rows:
        return rep
    from .export_maps import T
    path = tree / "src/overworld.c"
    src = path.read_text()
    sig = "u16 GetLocationMusic(struct WarpData *warp)\n{\n"
    if "sUpcMapMusic" in src or sig not in src:
        rep["skipped"] = "already carried" if "sUpcMapMusic" in src else "GetLocationMusic not in the expected form"
        return rep
    songs, lines, missing = {}, [], []
    for g, n, song, var, value in rows:
        ent = T["maps"].get(f"{g}.{n}") or {}
        name = ent.get("exp_const") or ent.get("const")
        if not name:
            missing.append(f"{g}.{n}")
            continue
        expr = "MUS_NONE"
        if song:
            expr, songs[song] = _song_expr(song)
        lines.append(f"    {{ {name}, {expr}, {var:#x}, {value} }},")
    guards = "\n".join(f"#ifndef UPC_SONG_{s}\n" + "".join(f"#ifdef {c}\n#define UPC_SONG_{s} {c}\n#else\n" for c in cands)
                       + f"#define UPC_SONG_{s} 0\n" + "#endif\n" * len(cands) + "#endif" for s, cands in sorted(songs.items()))
    code = ("// UPC: maps whose music depends on the story, from the hack's own table\n" + guards
            + "\nstatic const struct { u16 map; u16 song; u16 var; u16 value; } sUpcMapMusic[] =\n{\n" + "\n".join(lines) + "\n};\n\n")
    use = ("    u32 i;\n\n    for (i = 0; i < ARRAY_COUNT(sUpcMapMusic); i++)\n    {\n"
           "        if (sUpcMapMusic[i].map == ((warp->mapGroup << 8) | (u8)warp->mapNum) && VarGet(sUpcMapMusic[i].var) == sUpcMapMusic[i].value)\n"
           "            return sUpcMapMusic[i].song;\n    }\n")
    rep["maps"] = len(lines)
    if missing:
        rep["maps_not_in_tree"] = missing
    rep["difference_counts"]["map_music"] = len(lines)
    if not dry_run:
        path.write_text(src.replace(sig, code + sig + use, 1))
    return rep


# ---- small rules a hack changes in place: running, national dex, text speed, key waits, forced shiny, no escape ----
RUN_CHECK = 0x5BA30          # FireRed 1.0 MovePlayerNotOnBike: B held, then FlagGet(FLAG_SYS_B_DASH)
RUN_ALWAYS = bytes.fromhex("02200540002d29d00c480120c046")            # the flag check replaced by TRUE
RUN_AUTO = bytes.fromhex("0e4812f04dfe0006002803d102200540002d23d0")   # flag set: run without B; clear: hold B
NATIONAL_DEX = 0x6E25C       # IsNationalPokedexEnabled
TEXT_SPEED = 0xF78A8         # GetTextSpeedSetting
RUN_TEXT_PRINTERS = 0x2DE8
HELP_KEYS = 0x13B8C3         # RunHelpSystemCallback: the jump when neither L nor R is pressed
WAIT_KEYS = 0x6B898          # the A or B wait after ScrCmd_closemessage
TRY_RUN = 0x16748
CREATE_BOX_MON = 0x3DAC4
SEVII_AREAS = 0xCC204


def _hook_near(data: bytes, lo: int, size: int) -> list[int]:
    """Where the `ldr rN,[pc]; bx rN` jumps in [lo, lo+size) go."""
    out = []
    for o in range(lo, lo + size, 2):
        w, w2 = (int.from_bytes(data[o + k:o + k + 2], "little") for k in (0, 2))
        if (w & 0xF800) == 0x4800 and w2 == 0x4700 | (w >> 8 & 7) << 3:
            lit = (o + 4 & ~3) + (w & 0xFF) * 4
            v = int.from_bytes(data[lit:lit + 4], "little")
            if v & 1 and v >> 24 in (8, 9) and v - 0x08000000 < len(data):
                out.append((v & ~1) - 0x08000000)
    return out


def _words(data: bytes, t: int, n: int) -> set[int]:
    return {int.from_bytes(data[o:o + 4], "little") for o in range(t & ~3, min(t + n, len(data) - 4), 4)}


def read_run_rule(data: bytes) -> str | None:
    """"always": hold B from the start of the game; "auto": the shoes flag means running without B; "auto_b_walks": the same, and B
    walks. None: FireRed's rule."""
    code = data[RUN_CHECK:RUN_CHECK + 20]
    if code.startswith(RUN_ALWAYS):
        return "always"
    if code == RUN_AUTO:
        return "auto"
    if code[:4] == b"\x00\x48\x00\x47":                                   # CFRU's ShouldPlayerRun
        t = (int.from_bytes(code[4:8], "little") & ~1) - 0x08000000
        seen = [t] + [x for o in range(t, t + 0x30, 2) if (x := _branch(data, o)) is not None]
        flags = set()
        for s in seen:
            if 0 < s < len(data) - 0x60 and 0x0806E6D1 in _words(data, s, 0x60):
                flags |= {w for w in _words(data, s, 0x60) if 0x800 <= w < 0x1900}
                if 0x82F in flags and b"\x58\x42\x58\x41" in data[s:s + 0x50]:
                    return "auto_b_walks"
        return "auto" if 0x82F in flags else "always"
    return None


def _branch(data: bytes, o: int) -> int | None:
    a, b = (int.from_bytes(data[o + k:o + k + 2], "little") for k in (0, 2))
    if (a & 0xF800) != 0xF000 or (b & 0xF800) != 0xF800:
        return None
    d = ((a & 0x7FF) << 11 | b & 0x7FF) << 1
    return o + 4 + (d - (1 << 23) if d & 1 << 22 else d)


TM_KEPT = 0x124F78                 # bl RemoveBagItem after a TM was taught
REPEL_VAR = 0x7E51
REPEL_BASE = bytes.fromhex("30b598f009f8012820d00d48007802281cd00c4d281cebf74bfa0004000c002814d0441e2404240c281c211cebf74efa002c0bd10448e6f7f9fc012007e0")   # FireRed's UpdateRepelCounter


def read_field_rules(data: bytes) -> dict:
    """The small rules above, by what the code does. Only for FireRed 1.0, where the addresses hold."""
    out: dict = {}
    run = read_run_rule(data)
    if run:
        out["run"] = run
    if data[NATIONAL_DEX:NATIONAL_DEX + 4] == b"\x01\x20\x70\x47":            # movs r0,#1; bx lr
        out["national_dex"] = True
    if data[TEXT_SPEED + 0x28:TEXT_SPEED + 0x2A] == b"\x01\x20":              # the delay read replaced by 1
        out["text_speed"] = 1
    for t in _hook_near(data, RUN_TEXT_PRINTERS, 8):
        if TEXT_SPEED + 0x08000001 in _words(data, t, 0x120) and b"\x01\x28" in data[t:t + 0x40]:
            out["fast_is_instant"] = True                                    # goes on printing until the box is full when the speed is Fast
    for t in _hook_near(data, WAIT_KEYS, 0x10):
        if data[t + 2:t + 8] == b"\xc1\x8d\x00\x29\x03\xd0" and {0x030030F0, 0x020370B8} <= _words(data, t, 0x30):
            out["wait_keys"] = True                                          # any new key ends the wait and lands in VAR_0x8000
    for t in _hook_near(data, TRY_RUN + 0x130, 0x18):
        if data[t + 2:t + 6] == b"\x00\x78\x69\x28" and 0x020370C4 in _words(data, t, 0x30):
            out["no_escape"] = 105                                           # low byte of VAR_0x8006
    for t in _hook_near(data, CREATE_BOX_MON, 0x60):
        if data[t + 2:t + 6] == b"\x00\x78\xff\x28" and 0x020370BC in _words(data, t, 0x80):
            out["force_shiny"] = 255                                         # low byte of VAR_0x8002, once
    if data[HELP_KEYS] == 0xE0:
        out["no_help"] = True                                                # the test for L and R always goes to "not pressed"
    if data[TM_KEPT + 3] & 0xF8 != 0xF8 or data[TM_KEPT - 6:TM_KEPT - 4] != b"\x03\xd8":   # the call that uses the TM up is gone, or the test before it
        out["reusable_tms"] = True
    return out


def set_repel_prompt(rom: Rom, tree: Path) -> bool:
    """A hack whose repel counter was rewritten asks whether to use another one. The expansion does too, once it has a variable to
    remember which repel was last used (kept with the hack's own variables, see hack_save_ids)."""
    p = Path(tree) / "include/config/item.h"
    if rom.game_code != "BPRE" or rom.revision != 0 or rom.code_moved or rom.data[0x830B8:0x830F6] == REPEL_BASE or not p.exists():
        return False
    t, n = re.subn(r"^(#define VAR_LAST_REPEL_LURE_USED\s+)0\b", rf"\g<1>{REPEL_VAR:#x}", p.read_text(), count=1, flags=re.M)
    t = re.sub(r"^(#define I_REPEL_LURE_MENU\s+)TRUE", r"\1FALSE", t, count=1, flags=re.M)
    p.write_text(t)
    return bool(n)


def export_field_rules(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    rep: dict = {"difference_counts": {}}
    if rom.game_code != "BPRE" or rom.revision != 0:
        rep["skipped"] = "only read from FireRed 1.0 hacks"
        return rep
    if rom.code_moved:
        rep["skipped"] = "the game was built from source: its code is not where FireRed has it"
        return rep
    rules = read_field_rules(rom.data)
    if not rules:
        return rep
    edits = []
    if "run" in rules:
        flag = "FlagGet(FLAG_SYS_B_DASH)"
        cond = {"always": "     && (heldKeys & B_BUTTON) // UPC: the hack lets the player run from the start\n",
                "auto": f"     && ((heldKeys & B_BUTTON) || {flag}) // UPC: the shoes make running automatic in this hack\n",
                "auto_b_walks": f"     && (((heldKeys & B_BUTTON) != 0) != ({flag} != 0)) // UPC: automatic with the shoes, and B walks\n"}[rules["run"]]
        edits.append(("run", "src/field_player_avatar.c", "     && (heldKeys & B_BUTTON)\n     && FlagGet(FLAG_SYS_B_DASH)\n", cond))
    if "national_dex" in rules:
        edits.append(("national_dex", "src/event_data.c", "bool32 IsNationalPokedexEnabled(void)\n{\n",
                      "bool32 IsNationalPokedexEnabled(void)\n{\n    if (TRUE) // UPC: always on in this hack\n        return TRUE;\n"))
    if "text_speed" in rules:
        edits.append(("text_speed", "src/text.c", "GetPlayerTextSpeedDelay(void)\n{\n",
                      "GetPlayerTextSpeedDelay(void)\n{\n    if (TRUE) // UPC: the hack prints at one speed\n        return 1;\n"))
    if "fast_is_instant" in rules:
        edits.append(("fast_is_instant", "src/text.c", "    return gSaveBlock2Ptr->optionsTextSpeed;\n",
                      "    if (gSaveBlock2Ptr->optionsTextSpeed == OPTIONS_TEXT_SPEED_FAST) // UPC: Fast fills the box at once in this hack\n"
                      "        return OPTIONS_TEXT_SPEED_INSTANT;\n    return gSaveBlock2Ptr->optionsTextSpeed;\n"))
    if "wait_keys" in rules:
        edits.append(("wait_keys", "src/scrcmd.c", "static bool8 WaitForAorBPress(void)\n{\n",
                      "static bool8 WaitForAorBPress(void)\n{\n    if (gMain.newKeys) // UPC: any key, and the script can read which\n    {\n"
                      "        gSpecialVar_0x8000 = gMain.newKeys;\n        return TRUE;\n    }\n"))
    if "no_escape" in rules:
        edits.append(("no_escape", "src/battle_util.c", "    if (FlagGet(WE_FLAG_NO_RUNNING))\n        return effect;\n",
                      "    if (FlagGet(WE_FLAG_NO_RUNNING))\n        return effect;\n"
                      f"    if ((u8)gSpecialVar_0x8006 == {rules['no_escape']}) // UPC: a scripted battle the hack does not let the player leave\n        return effect;\n"))
    if "force_shiny" in rules:
        edits.append(("force_shiny", "src/pokemon.c", "bool32 ComputePlayerShinyOdds(u32 personality, u32 value)\n{\n",
                      "bool32 ComputePlayerShinyOdds(u32 personality, u32 value)\n{\n"
                      f"    if ((u8)gSpecialVar_0x8002 == {rules['force_shiny']}) // UPC: a script asked for a shiny\n    {{\n"
                      "        gSpecialVar_0x8002 &= 0xFF00;\n        return TRUE;\n    }\n\n"))
    if "no_help" in rules:
        edits.append(("no_help", "src/help_system_util.c", "        if (gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_HELP)\n            return 0;\n",
                      "        if (TRUE) // UPC: L and R open no help in this hack\n            return 0;\n        if (gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_HELP)\n            return 0;\n"))
    if "reusable_tms" in rules:
        edits.append(("reusable_tms", "include/config/item.h", "#define I_REUSABLE_TMS          FALSE ", "#define I_REUSABLE_TMS          TRUE  /* UPC: as in the hack */ "))
    done, failed = {}, []
    for name, rel, old, new in edits:
        p = tree / rel
        t = p.read_text() if p.exists() else ""
        if new in t:                     # exported into this tree before
            continue
        if old not in t:
            failed.append(name)
            continue
        if not dry_run:
            t = t.replace(old, new, 1)
            if "gSpecialVar_" in new and '#include "event_data.h"' not in t:
                t = t.replace('#include "global.h"\n', '#include "global.h"\n#include "event_data.h"\n', 1)
            p.write_text(t)
        done[name] = rules[name]
    rep["rules"] = done
    if failed:
        rep["failed"] = failed
    rep["difference_counts"]["field_rules"] = len(done)
    return rep
