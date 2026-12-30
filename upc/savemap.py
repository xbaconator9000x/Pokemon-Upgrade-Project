"""Save layouts, read from a pokefirered / pokeemerald-expansion source tree.

The save converter (`upc/savecv.py`) needs to know where every field of SaveBlock2, SaveBlock1 and the PC storage sits in the
old engine and in the new one. Hand-written offsets rot, so they are read from the headers: the struct is run through the C
preprocessor (which settles every #if), its top-level fields are listed, and a tiny C file asks the compiler for `offsetof` and
`sizeof` of each. The result is a plain dict that is stored next to the port (`save_layout.json`), so the converter itself
needs no compiler.
"""
from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

CC = "arm-none-eabi-gcc"
def flags(game: str = "FIRERED") -> list[str]:
    """Compiler flags for a tree of `game` ("FIRERED" or "EMERALD"): the define that picks which game's structs get compiled."""
    own = ["-DRUBY", "-DENGLISH", "-DREVISION=0", "-DDEBUG=0"] if game == "RUBY" else [f"-D{game}"]                # Sapphire saves as Ruby does
    return ["-mthumb", "-mabi=apcs-gnu", "-march=armv4t", "-mcpu=arm7tdmi", "-DMODERN=1", *own, "-DTESTING=0", "-std=gnu17"]


FLAGS = flags()
STRUCTS = ("SaveBlock2", "SaveBlock1", "PokemonStorage", "SaveBlock3")
PRELUDE = '#include "global.h"\n#include "pokemon_storage_system.h"\n#include <stddef.h>\n'


def _run(args: list[str], tree: Path, src: str, game: str = "FIRERED") -> str:
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "x.c"
        f.write_text(src)
        r = subprocess.run([CC, *args, *flags(game), "-iquote", str(Path(tree) / "include"), str(f), "-o", "-"],
                           capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "compiler failed")
    return r.stdout


def _body(preprocessed: str, name: str) -> str:
    m = re.search(r"struct\s+" + name + r"\s*\{", preprocessed)
    if not m:
        raise RuntimeError(f"struct {name} not found")
    depth, i = 1, m.end()
    while depth and i < len(preprocessed):
        c = preprocessed[i]
        depth += (c == "{") - (c == "}")
        i += 1
    return preprocessed[m.end():i - 1]


def _fields(body: str) -> list[str]:
    """Names of the declarations at depth 1 of a struct body. An anonymous union or struct is named by its first member
    (offsetof works on that), so its bytes are not lumped into the field before it."""
    out: list[str] = []
    depth, cur, inner = 0, "", ""
    for c in body:
        if c == "{":
            depth += 1
            if depth == 1:
                inner = ""
                continue
        elif c == "}":
            depth -= 1
            if depth == 0:
                cur += "{}"
                continue
        if depth > 0:
            inner += c
            continue
        cur += c
        if c == ";":
            s = re.sub(r"__attribute__\s*\(\(.*?\)\)", "", cur, flags=re.S).strip()
            s = re.sub(r"\s+", " ", s)
            cur = ""
            if re.fullmatch(r"(?:union|struct)\s*\{\}\s*;", s):  # anonymous
                sub = _fields(inner)
                if sub:
                    out.append(sub[0])
                continue
            m = re.search(r"(\w+)\s*(?:\[[^\]]*\]\s*)*;$", s)
            if m and not re.search(r":\s*\d+\s*;$", s) and not s.startswith("#"):
                out.append(m.group(1))
    return out


def layout(tree: Path, game: str = "FIRERED") -> dict:
    """{struct: {"size": n, "fields": {name: [offset, size]}}} for the save structs of `tree`."""
    pre = _run(["-E", "-P"], tree, PRELUDE, game)
    lay: dict = {}
    for st in STRUCTS:
        try:
            names = _fields(_body(pre, st))
        except RuntimeError:
            continue
        src = PRELUDE
        src += f"const unsigned size_{st} = sizeof(struct {st}) + 1;\n"
        for n in names:
            src += f"const unsigned off_{n} = offsetof(struct {st}, {n}) + 1;\nconst unsigned sz_{n} = sizeof(((struct {st} *)0)->{n}) + 1;\n"
        asm = _run(["-S"], tree, src, game)
        vals = {m.group(1): int(m.group(2)) for m in re.finditer(r"^(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)}
        fields = {n: [vals[f"off_{n}"] - 1, vals[f"sz_{n}"] - 1] for n in names if f"off_{n}" in vals}
        lay[st] = {"size": vals[f"size_{st}"] - 1, "fields": fields}
    return lay


RUBYS_COUNTS = {"pc_items": "pcItems", "bag_items": "bagPocket_Items", "bag_key": "bagPocket_KeyItems", "bag_balls": "bagPocket_PokeBalls", "bag_tm": "bagPocket_TMHM", "bag_berries": "bagPocket_Berries"}
COUNTS = {"pc_items": "PC_ITEMS_COUNT", "bag_items": "BAG_ITEMS_COUNT", "bag_key": "BAG_KEYITEMS_COUNT",
          "bag_balls": "BAG_POKEBALLS_COUNT", "bag_tm": "BAG_TMHM_COUNT", "bag_berries": "BAG_BERRIES_COUNT"}


def _consts(tree: Path, names: dict[str, str], game: str = "FIRERED") -> dict[str, int]:
    """Numeric values of C constants: {key: expression} -> {key: value}. Constants the tree does not define are left out."""
    names = dict(names)
    for _ in range(12):
        src = PRELUDE + '#include "constants/species.h"\n#include "constants/items.h"\n#include "constants/moves.h"\n'
        src += "".join(f"const unsigned c_{k} = ({e}) + 1;\n" for k, e in names.items())
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "x.c"
            f.write_text(src)
            r = subprocess.run([CC, "-S", *flags(game), "-iquote", str(Path(tree) / "include"), str(f), "-o", "-"], capture_output=True, text=True)
        if r.returncode == 0:
            vals = {m.group(1): int(m.group(2)) for m in re.finditer(r"^c_(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", r.stdout, re.M)}
            return {k: vals[k] - 1 for k in names if k in vals}
        bad = set(re.findall(r"'(\w+)' undeclared", r.stderr))
        if not bad:
            raise RuntimeError(r.stderr.strip().splitlines()[-1])
        names = {k: e for k, e in names.items() if e not in bad}
    raise RuntimeError("too many undefined constants")


def id_maps(rom, tree: Path, game: str = "FIRERED") -> dict:
    """{"species": {hack id: port id}, "items": ..., "moves": ...}: the hack's numbering to the port's, by name."""
    import copy

    from . import species_names

    saved = copy.deepcopy(species_names.TABLES)
    try:
        if game == "EMERALD":
            species_names.TABLES["items"].clear()  # FireRed's item numbering is not Emerald's: items are matched by name only
        species_names.apply(rom, tree)
        species_names.apply_moves(rom, tree)
        tables = {k: dict(species_names.TABLES[k]) for k in ("species", "items", "moves")}
    finally:
        species_names.TABLES.clear()
        species_names.TABLES.update(saved)
    out: dict = {}
    for kind, table in tables.items():
        want = {f"{kind}_{i}": c for i, c in table.items() if re.fullmatch(r"(SPECIES|ITEM|MOVE)_\w+", c)}
        vals = _consts(tree, want, game)
        out[kind] = {i[len(kind) + 1:]: v for i, v in vals.items() if str(v) != i[len(kind) + 1:]}
    return out


def trainer_ids(tree: Path) -> dict:
    """{FireRed's trainer number: the port's}: the flags that say who is beaten go by these."""
    from .export import TABLES

    text = (Path(tree) / "include/constants/opponents_frlg.h").read_text(errors="ignore")
    new = {m[1]: int(m[2]) for m in re.finditer(r"#define (TRAINER_\w+)\s+(\d+)\s*$", text, re.M)}
    return {i: new[c] for i, c in TABLES["trainers"].items() if c in new and i != "0"}


def map_layouts(tree: Path) -> dict:
    """{MAP_X: number of its layout}. The game finds the map a save stands on by this number, so a save without it makes the
    port read a map from nowhere and write over its own memory (the flash routines among it, which then cannot save)."""
    tree = Path(tree)
    text = (tree / "include/constants/layouts.h").read_text(errors="ignore")
    ids = {m.group(1): int(m.group(2)) for m in re.finditer(r"#define\s+(LAYOUT_\w+)\s+(\d+)", text)}
    out = {}
    for f in (tree / "data/maps").glob("*/map.json"):
        j = json.loads(f.read_text(errors="ignore"))
        if j.get("layout") in ids:
            out[j.get("id")] = ids[j["layout"]]
    return out


def map_ids(tree: Path, game: str = "FIRERED", rubys: bool = False) -> dict:
    """{"g.n": [group, num, layout]}: where each of the hack's maps (by its group and number there) is in the port. A FireRed map keeps
    FireRed's constant (the expansion may rename it); a hack's own map is MAP_UPC_MAP_<group>_<num>. In an Emerald port the
    expansion numbers Emerald's maps the same way Emerald does, so every map the port has maps to itself."""
    text = (Path(tree) / "include/constants/map_groups.h").read_text(errors="ignore")
    lay = map_layouts(tree)
    ports = {m.group(1): (int(m.group(3)), int(m.group(2)), lay.get(m.group(1), 0)) for m in
             re.finditer(r"\b(MAP_\w+)\s*=\s*\((\d+)\s*\|\s*\((\d+)\s*<<\s*8\)\)", text)}
    out = {}
    if rubys:
        from .emerald_base import NAMES
        for key, n in NAMES["map_names"].items():
            for folder in (f"{n[1:]}_RS", n[1:]) if n[0] == "?" else (n,):
                f = Path(tree) / "data/maps" / folder / "map.json"
                if f.is_file() and (p := ports.get(json.loads(f.read_text())["id"])):
                    out[key] = list(p)
                    break
    elif game == "EMERALD":
        return {f"{g}.{n}": [g, n, k] for g, n, k in ports.values()}
    from .export_maps import T

    for key, ent in ({} if rubys else T["maps"]).items():
        for c in (ent.get("exp_const"), ent.get("const")):
            if c in ports:
                out[key] = list(ports[c])
                break
    for name, gn in ports.items():
        m = re.fullmatch(r"MAP_UPC_MAP_(\d+)_(\d+)", name)
        if m:
            out[f"{m.group(1)}.{m.group(2)}"] = list(gn)
    return out


DAYCARE = ("#include <stddef.h>\nconst unsigned dc_mon = sizeof(struct DaycareMon) + 1;\n"
           "const unsigned dc_pers_off = offsetof(struct DayCare, offspringPersonality) + 1;\n"
           "const unsigned dc_pers_sz = sizeof(((struct DayCare *)0)->offspringPersonality) + 1;\n"
           "const unsigned dc_step_off = offsetof(struct DayCare, stepCounter) + 1;\n"
           "const unsigned dc_step_sz = sizeof(((struct DayCare *)0)->stepCounter) + 1;\n")


def daycare_layout(tree: Path, game: str = "FIRERED") -> dict:
    """Sizes inside the day care block: the converter walks it by these, so Emerald's (a u32 personality and a u8 step counter)
    and FireRed's (a u16 and a u8) both convert."""
    if game == "RUBY":            # both Pokemon, then both letters, then both step counts
        return {"mon": 80, "mail": 160, "mail_sz": 56, "steps": 272, "pers_off": 280, "pers_sz": 2, "step_off": 282, "step_sz": 1}
    asm = _run(["-S"], tree, PRELUDE + DAYCARE, game)
    return {m.group(1): int(m.group(2)) - 1 for m in re.finditer(r"^dc_(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)}


# Places inside the save structs that hold a species, item or move number. They are renumbered when the port numbers things
# differently from the hack. Each entry: key -> (struct, member expression, C header to include besides global.h).
PROBES = {
    "roamer_species": ("struct Roamer", "species"),
    "mail_size": ("struct Mail", None),
    "mail_species": ("struct Mail", "species"),
    "mail_item": ("struct Mail", "itemId"),
    "secret_size": ("struct SecretBase", None),
    "secret_species": ("struct SecretBase", "party.species"),
    "secret_moves": ("struct SecretBase", "party.moves"),
    "secret_items": ("struct SecretBase", "party.heldItems"),
    "winner_size": ("struct ContestWinner", None),
    "winner_species": ("struct ContestWinner", "species"),
    "gabby_mon1": ("struct GabbyAndTyData", "mon1"),
    "gabby_mon2": ("struct GabbyAndTyData", "mon2"),
    "gabby_move": ("struct GabbyAndTyData", "lastMove"),
    "daycare_mail_species": ("struct DaycareMon", "mail.message.species"),
    "daycare_mail_item": ("struct DaycareMon", "mail.message.itemId"),
    "hof_size": ("struct HallofFameMon", None, "hall_of_fame.h"),
    "hof_lvl": ("struct HallofFameMon", "lvl", "hall_of_fame.h"),
    "hof_nick": ("struct HallofFameMon", "nickname", "hall_of_fame.h"),
}


def probe(tree: Path, game: str) -> dict:
    """{key: offset or size} for the PROBES this tree's headers can answer (a struct the game does not have is left out)."""
    out = {}
    for key, ent in PROBES.items():
        st, mem = ent[0], ent[1]
        inc = f'#include "{ent[2]}"\n' if len(ent) > 2 else ""
        e = f"sizeof({st})" if mem is None else f"offsetof({st}, {mem})"
        try:
            asm = _run(["-S"], tree, PRELUDE + inc + f"const unsigned v = {e} + 1;\n", game)
        except RuntimeError:
            continue
        m = re.search(r"^v:\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)
        if m:
            out[key] = int(m.group(1)) - 1
    return out


BAG_TAIL_CODE = bytes.fromhex("3120010117480268521800231649cc5cd4545b1ca82bfad1")


def detect_bag_tail(rom, shape: dict | None = None) -> dict | None:
    """The first J&J item pack's (before it was built on the English v1.2) 250 slot Items pocket: 42 slots where FireRed has them, the other 208 behind the PC's last piece, in a
    sector saved longer than usual (0xF7C bytes)."""
    if shape and shape["tucked"]:
        return None              # its bag stands in memory that is saved as it is
    return {"sector": 13, "size": 0xF7C, "at": 0x7D0, "slots": 208} if BAG_TAIL_CODE in rom.data else None


def detect_modes(rom, tree: Path, game: str) -> dict | None:
    """The J&J QoL pack's New Game answers: Modern is a mark at SaveBlock1 + 0x11FA, Hard a bit at + 0xF7E. In the port they are a flag
    (set for Classic) and the difficulty variable."""
    menu, mark = Path(tree) / "src/upc_battle_mode_menu.c", (0x4A31).to_bytes(4, "little")
    if not menu.exists() or not any(rom.data.startswith(mark, i) for i in _aligned(rom.data, mark)):
        return None
    m = re.search(r"#define UPC_FLAG_CLASSIC_MODE (\w+)", menu.read_text())
    if not m:
        return None
    src = PRELUDE + '#include "constants/flags.h"\n#include "constants/vars.h"\n#include "constants/difficulty.h"\n#include "config/battle.h"\n'
    src += "".join(f"const unsigned c_{n} = ({v}) + 1;\n" for n, v in (("flag", m[1]), ("var", "B_VAR_DIFFICULTY"), ("hard", "DIFFICULTY_HARD")))
    asm = _run(["-S"], tree, src, game)
    got = {x[1]: int(x[2]) - 1 for x in re.finditer(r"^c_(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)}
    return {"modern_at": 0x11FA, "modern_mark": 0x4A31, "hard_at": 0xF7E, "hard_bit": 1, "classic_flag": got["flag"], "difficulty_var": got["var"], "hard": got["hard"]}


def _aligned(data: bytes, word: bytes):
    i = data.find(word)
    while i >= 0:
        if i % 4 == 0:
            yield i
        i = data.find(word, i + 1)


def _numbers(tree: Path, game: str, src: str, exprs: dict[str, str]) -> dict[str, int]:
    """What the port's compiler makes of these expressions."""
    asm = _run(["-S"], tree, src + "".join(f"const unsigned c_{k} = ({v}) + 1;\n" for k, v in exprs.items()), game)
    return {x[1]: int(x[2]) - 1 for x in re.finditer(r"^c_(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)}


def sections(tree: Path, game: str) -> dict[str, int]:
    """The port's number of each of the hack's map sections: where a Pokemon was met."""
    from .export_maps import T, _mapsec_ids
    have = _mapsec_ids(Path(tree))
    return _numbers(tree, game, PRELUDE + '#include "constants/region_map_sections.h"\n', {k: c for k, c in T["mapsec"].items() if c in have})


def port_pp(tree: Path, game: str) -> dict[str, int]:
    """{the port's number of a move: its PP}. A move that has fewer in the port than in the hack must not keep more than it can have."""
    text = (Path(tree) / "src/data/moves_info.h").read_text()
    rows = {m[1]: m[2] for m in re.finditer(r"^    \[MOVE_(\w+)\] =\n    \{\n(?:(?!^    \}).*\n)*?\s+\.pp = ([^,\n]+),", text, re.M)}
    src = PRELUDE + '#include "constants/moves.h"\n#include "config/battle.h"\n'
    n, pp = _numbers(tree, game, src, {k: f"MOVE_{k}" for k in rows}), _numbers(tree, game, src, rows)
    return {str(n[k]): pp[k] for k in rows if k in n and k in pp}


def move_pp(rom) -> dict[str, int]:
    from .firered import move_count, read_moves
    return {str(x["id"]): x["pp"] for x in read_moves(rom, move_count(rom))}


def routines(base_tree: Path, map_file: Path | None = None) -> dict[str, int]:
    """The original's routines by name, from the linker map of the built pokefirered checkout."""
    out = {}
    for m in re.finditer(r"^\s+0x0*(8[0-9a-f]{6})\s+(\w+)$", (map_file or Path(base_tree) / "pokefirered.map").read_text(errors="replace"), re.M):
        out.setdefault(m[2], int(m[1], 16))
    return out


def build(rom, tree: Path, base_tree: Path, src_game: str = "FIRERED", dst_game: str | None = None, map_file: Path | None = None) -> dict:
    """Everything the save converter needs for one port. `base_tree` is the vanilla source of the game the hack was built on
    (pokefirered or pokeemerald); `tree` is the expansion it is ported into."""
    from . import hack_save_ids

    dst_game = dst_game or src_game
    tree, base_tree = Path(tree), Path(base_tree)
    lay = {"src": layout(base_tree, src_game), "dst": layout(tree, dst_game)}
    counts = {}
    for k, t, g in (("src", base_tree, src_game), ("dst", tree, dst_game)):
        src = PRELUDE + "".join(f"const unsigned c_{n} = ({m}) + 1;\n" for n, m in COUNTS.items())
        if g == "RUBY":
            counts[k] = {n: lay[k]["SaveBlock1"]["fields"][f][1] // 4 for n, f in RUBYS_COUNTS.items()}
            continue
        asm = _run(["-S"], t, src, g)
        counts[k] = {m.group(1): int(m.group(2)) - 1 for m in re.finditer(r"^c_(\w+):\n(?:\s*\.(?:align|global|type|size|section)[^\n]*\n)*\s*\.word\s+(\d+)", asm, re.M)}
    if src_game == "FIRERED":
        vars_, flag_bytes = hack_save_ids.installed(tree)
    else:
        vars_, flag_bytes = [], []  # an Emerald hack's flags and variables fit Emerald's arrays; nothing lives past them
    sb3 = lay["dst"].get("SaveBlock3", {})
    f3 = sb3.get("fields", {})
    maps = id_maps(rom, tree, dst_game)
    shape = None
    if src_game == "FIRERED":
        from . import saveshape
        try:
            shape = saveshape.read(rom, routines(base_tree, map_file), vars_, flag_bytes)
        except (ValueError, OSError) as e:
            print(f"      save converter: read as FireRed's own save ({e})")
    more = {}
    if src_game == "FIRERED":
        for key, ask in (("sections", sections), ("port_pp", port_pp)):
            try:
                more[key] = ask(tree, dst_game)
            except (RuntimeError, OSError, KeyError) as e:
                print(f"      save converter: {key} left as they are ({str(e)[:200]})")
    if src_game == "RUBY":
        got = by_name(tree, ("flags", "vars", "trainers", "mapsec"))
        more = {"flag_numbers": {k: v for k, v in got["flags"].items() if int(k) >= 0x20} | {str(0x500 + int(k)): 0x500 + v for k, v in got["trainers"].items()},
                "var_numbers": {k: v for k, v in got["vars"].items() if 0x4010 <= int(k) < 0x8000}, "sections": got["mapsec"]}
    return {**more, "version": 4, "game": src_game, "target": dst_game, "maps": map_ids(tree, dst_game, src_game == "RUBY"), "layout": lay, "counts": counts,
            "daycare": {"src": daycare_layout(base_tree, src_game), "dst": daycare_layout(tree, dst_game)},
            "probe": {"src": probe(base_tree, src_game), "dst": probe(tree, dst_game)},
            "move_pp": move_pp(rom) if shape and "boxes" in shape else {}, "species": maps["species"], "items": maps["items"], "moves": maps["moves"],
            "trainers": trainer_ids(tree) if src_game == dst_game == "FIRERED" else {},
            "sb3": {"size": sb3.get("size", 0)},
            "hack": {"vars": vars_, "flag_bytes": flag_bytes, "shape": shape,
                     "bag_tail": detect_bag_tail(rom, shape), "modes": detect_modes(rom, tree, dst_game),
                     "sb3_vars_offset": f3.get("upcHackVars", [0])[0], "sb3_flags_offset": f3.get("upcHackFlags", [0])[0]}}


def by_name(tree: Path, kinds: tuple[str, ...]) -> dict[str, dict[str, int]]:
    """Ruby's numbers of these -> the port's."""
    from .emerald_base import NAMES
    src = PRELUDE + "".join(f'#include "constants/{h}.h"\n' for h in ("flags", "vars", "opponents", "region_map_sections"))
    return {k: _numbers(tree, "EMERALD", src, {i: n for i, n in NAMES[k].items() if n[0] != "?"}) for k in kinds}


README = """Save converter
==============

This folder moves a save from the original game (or the hack this port came from) into the ported game.

    python3 convert_save.py OLD.sav NEW.sav

Keep map.json next to convert_save.py. Python 3 is all it needs. Use a 128 KB battery save (.sav), not a save state.

Then load NEW.sav in the ported game (same file name as the ROM, with .sav) and choose CONTINUE. The game starts from where
you saved, with a fresh copy of the map around you.

Carried: trainer name, id, play time, options, Pokedex, party, every PC box, bag, PC items, money, coins, flags, variables, the
hack's own variables and flags, rival name, easy chat phrases and extra phrases, day care Pokemon (and their mail), the Hall of
Fame (every champion team, with new species numbers), the registered item, mail, the roamer, secret bases, contest winners
and the other places a species, item or move number is kept (all renumbered to the port's), the map snapshot.
Not carried: only what the port's engine has no place for (the Quest Log, Mystery Gift, Enigma Berry, RAM scripts,
Battle Tower records, registered texts). The converter prints exactly which of those your save held. People's positions on the
map are not copied: the map and its people load fresh from the port, and the story flags decide who is where.
Save in a normal place (not in the middle of a cutscene or a battle) before converting. Keep your old save: nothing here changes it.
"""
