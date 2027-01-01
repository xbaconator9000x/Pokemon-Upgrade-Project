"""The play rules (upc/graft.py) for a game made from pret's Emerald by an author who rewrote so much of it that there is nothing left to line up with
the original: Pokemon Monomyth. Moving it to another engine would throw his engine away, so it keeps it and gets the rules the way expansion games do.

There is no build of such an engine to compare with. data/graft/games/NAME.json says where its author's own routines stand in the version that was read, and
which of pret's types he changed; tools/gen_game_print.py makes a print of that version with it (engine_print.py), and a later version of the game is lined up
with the print. What the rules ask about species and moves is read from the game's own tables (hardrom/shape.py) and written out in one plain form here."""
from __future__ import annotations

import json
import re
import struct
from collections import Counter
from pathlib import Path

from .hardrom.common import name_at
from .lineup import ROM

GAMES = Path(__file__).parent / "data" / "graft" / "games"
VERSION = (1, 0, 0)                                   # what the C code knows it as
NEEDS = 0x900                                         # of the heap's end: 0x100 before the rules' memory make it start evenly

# as in graft.py. Instead of a routine: only what comes before it, where the author may have given it more to be told
F, R, N, D, C = "TAB_FEATURES", "TAB_RANDOMIZER", "TAB_NUZLOCKE", "TAB_DIFFICULTY", "TAB_CHALLENGES"
GONE = [(F, "ITEM_FEATURES_SHINY_CHANCE"), (F, "ITEM_FEATURES_INFINITE_TMS"), (R, "ITEM_RANDOM_TYPE"), (R, "ITEM_RANDOM_TYPE_EFFEC"), (C, "ITEM_CHALLENGES_BST_EQUALIZER"),
        (D, "ITEM_DIFFICULTY_ITEM_TRAINER"), (D, "ITEM_DIFFICULTY_EXP_MULTIPLIER"), (C, "ITEM_CHALLENGES_EXPENSIVE")]
SWAP = {"CreateNPCTrainerPartyFromTrainer": "CreateNPCTrainerParty", "MonTryLearningNewMoveAtLevel": "MonTryLearningNewMove"}
FIRST = ("CreateWildMon", "CreateScriptedWildMon")
DROP = {"CreateScriptedDoubleWildMon", "ScrCmd_createmon", "GetSpeciesType", "CalcTypeEffectivenessMultiplier", "GetSpeciesBaseHP", "GetSpeciesBaseStat", "BattleAI_SetupItems", "CanThrowLastUsedBall",
        "ApplyExperienceMultipliers", "GetItemPrice", "GetItemImportance"}
DROP_FIRST = {"CB2_ChooseStarter", "GetSpeciesName", "CopyMonCategoryText", "PlayCry_Normal", "CreateMonPicSprite_Affine", "FieldTask_ReturnToPcMenu"}


def profile(rom: bytes) -> dict | None:
    """What is known about a game with an engine of its own, by the code in its header"""
    code = bytes(rom[0xAC:0xB0]).decode("latin1")
    for f in sorted(GAMES.glob("*.json")):
        p = json.loads(f.read_text("utf-8"))
        if p["code"] == code and rom[0x108:0x11F] == b"pokemon emerald version":
            return p | {"key": f.stem}
    return None


def engine(own: dict, say) -> tuple:
    """(pret's source with what its author changed in the types, the print of the game), for a computer"""
    import shutil
    import subprocess

    from . import envsetup as es
    from .engine_print import Print
    p = Print.load(es.engine_print(f"{own['key']}.gz", say))
    tree = es.cache_dir() / f"graft-{own['key']}"
    if not (tree / ".upc-complete").is_file():
        shutil.rmtree(tree, ignore_errors=True)
        es.git(["clone", "-q", es.POKEEMERALD_URL, str(tree)], None, es.cache_dir() / "logs" / "graft-clone.log", "cloning pret/pokeemerald")
        es.git(["checkout", "-q", p.more["commit"]], tree, es.cache_dir() / "logs" / "graft-clone.log", "finding the version the game was made from")
        subprocess.run(["make", "-C", str(tree / "tools/preproc")], check=True, capture_output=True)
        (tree / ".upc-complete").write_text("")
    for f, t in p.more["made"].items():
        (tree / f).parent.mkdir(parents=True, exist_ok=True)
        (tree / f).write_text(t)
    return tree, p


def hooks(on: dict, before: dict) -> tuple[dict, dict, list]:
    a = {SWAP.get(n, n): rows for n, rows in on.items() if n not in DROP and n not in FIRST}
    b = {n: rows for n, rows in before.items() if n not in DROP_FIRST} | {n: on[n] for n in FIRST}
    b["CreateWildMon"] = [x for x in b["CreateWildMon"] if x not in GONE]
    b |= {"InitHeap": None, "ScriptGiveMonMore": [], "CB2_ExitPokeStorage": before["FieldTask_ReturnToPcMenu"]}
    a["CB2_NewGameMore"] = []
    return a, b, GONE


def shape(tree: Path) -> dict:
    t = (tree / "include/pokemon.h").read_text(errors="replace")
    m = re.search(r"\nenum\b[^{;]*\{([^}]*?\bMON_DATA_SPECIES\b.*?)\n?\};", t, re.S)
    return {"fields": {n: i for i, n in enumerate(re.findall(r"^\s*(MON_DATA_\w+)", m[1], re.M))}}


def heap(names) -> tuple[int, int] | None:
    """(start, size) of the heap: what InitHeap is told wherever it is called with the start of the large RAM"""
    at, seen = names.at("InitHeap"), Counter()
    for a, t in names.calls:
        if at is None or t != at - ROM:
            continue
        r: dict[int, int] = {}
        for o in range(a - 40, a, 2):
            x = struct.unpack_from("<H", names.hack, o)[0]
            d = x >> 8 & 7
            if x & 0xF800 == 0x2000:
                r[d] = x & 255
            elif x & 0xF800 == 0x4800:
                r[d] = struct.unpack_from("<I", names.hack, (o + 4 & ~3) + 4 * (x & 255))[0]
            elif x & 0xF800 == 0 and x:                # lsls
                r[x & 7] = r.get(x >> 3 & 7, 0) << (x >> 6 & 31)
            elif x & 0xFE00 == 0x1C00:                 # adds rd, rs, #0..7
                r[x & 7] = r.get(x >> 3 & 7, 0) + (x >> 6 & 7)
        if r.get(0) == 0x02000000 and 0x10000 <= r.get(1, 0) <= 0x30000:
            seen[r[1]] += 1
    return (0x02000000, seen.most_common(1)[0][0]) if seen else None


# ---------------------------------------------------------------------------------------------------------------- the game's tables

def read(rom: bytes, say=lambda s: None) -> dict:
    """The tables in one form: {"species": {id: {...}}, "moves": {id: (power, pp)}, "abilities": {id: constant}, "items": {id: constant}, "names": (address, width)}"""
    from .hardrom import shape as sh
    from .rom import Rom
    game = sh.read(bytes(rom), Rom(bytes(rom)), "", say, tables=True)
    base, width, off = game.layout["names"]
    s_at, s_w, s_off = game.layout["species"]
    m_at, m_w, place = game.layout["moves"]
    ids = {c: i for i, c in game.species.items()}
    moves = {c: i for i, c in game.moves.items()}
    abilities = {c: i for i, c in game.abilities.items()}
    known = (("MOVE_POUND", 35), ("MOVE_SURF", 15), ("MOVE_TACKLE", 35), ("MOVE_FLAMETHROWER", 15), ("MOVE_FIRE_BLAST", 5), ("MOVE_RECOVER", 10), ("MOVE_GROWL", 40), ("MOVE_CUT", 30))
    pp = max((k for k in range(m_w) if k not in (place["power"], place["type"])), key=lambda k: sum(rom[m_at + moves[m] * m_w + k] == v for m, v in known if m in moves))
    out: dict = {"species": {}, "moves": {i: (rom[m_at + i * m_w + place["power"]], rom[m_at + i * m_w + pp]) for i in game.moves}, "abilities": game.abilities, "items": game.items,
                 "count": game.layout["count"], "names": (ROM + base + off, width), "game": game}
    seen: set[str] = set()
    for i, c in sorted(game.species.items()):
        sp, o = game.data.species[c], s_at + i * s_w
        shown = game.names[c]
        out["species"][i] = {"const": c, "hp": sp.hp, "types": [rom[o + s_off + 6], rom[o + s_off + 7]], "abilities": [abilities.get(a, 0) for a in sp.abilities][:3],
                             "learns": [(moves[m], lv) for lv, m in sp.level_up if m in moves], "to": [ids[t] for _, t in sp.evolves if t in ids], "rare": sp.rare, "form": shown in seen}
        seen.add(shown)
    return out


def _old(species: dict) -> set[int]:
    """Who belongs to the first three generations: pret's own list of names"""
    first = set((GAMES.parent / "old_species.txt").read_text().split())
    return {i for i, s in species.items() if s["const"].removeprefix("SPECIES_") in first}


def tables(t: dict) -> str:
    """C source of what compat.h declares"""
    n, old, c = t["count"], _old(t["species"]), ["#include \"global.h\"\n#include \"pokemon.h\"\n"]
    before = {to: i for i, s in t["species"].items() for to in s["to"]}
    for i, s in t["species"].items():
        c.append(f"static const struct UpcLevelUpMove sL{i}[] = {{" + "".join("{%d,%d}," % x for x in s["learns"]) + "{0xFFFF,0}};\n")
        if s["to"]:
            c.append(f"static const struct Evolution sE{i}[] = {{" + "".join("{1,0,%d}," % x for x in s["to"]) + "{0xFFFF,0,0}};\n")
    c.append(f"const struct UpcSpecies gUpcSpecies[{n}] = {{\n")
    for i, s in t["species"].items():
        c.append(f"[{i}] = {{.natDexNum = {1 if i in old else 999}, .preEvolution = {before.get(i, 0)}, .abilities = {{{','.join(map(str, s['abilities'] or [0]))}}}, .baseHP = {s['hp']}, "
                 f".types = {{{s['types'][0]},{s['types'][1]}}}, .enabled = 1, .isRestrictedLegendary = {int(s['rare'])}, .isOtherLook = {int(s['form'])}, .levelUpLearnset = sL{i}"
                 + (f", .evolutions = sE{i}" if s["to"] else "") + "},\n")
    c.append("};\n")
    m = max(t["moves"]) + 1
    c.append(f"const struct UpcMove gUpcMoves[{m}] = {{" + "".join(f"[{i}]={{{p},{q}}}," for i, (p, q) in t["moves"].items()) + "};\n")
    return "".join(c)


VITAMINS = "HP_UP PROTEIN IRON CARBOS CALCIUM ZINC HEALTH_FEATHER MUSCLE_FEATHER RESIST_FEATHER GENIUS_FEATHER CLEVER_FEATHER SWIFT_FEATHER POMEG_BERRY KELPSY_BERRY QUALOT_BERRY HONDEW_BERRY GREPA_BERRY TAMATO_BERRY".split()


def numbers(rom: bytes, t: dict, used: set[str], at: int) -> list[str]:
    """#defines: what this game numbers its own way"""
    items = {c: i for i, c in t["items"].items()}
    moves = {c: i for i, c in t["game"].moves.items()}
    out = [f"#define UPC_NUM_MOVES {max(t['moves']) + 1}", f"#define UPC_NAMES {t['names'][0]:#x}", f"#define UPC_NAME_SIZE {t['names'][1]}",
           "#define UPC_VITAMINS " + (", ".join(str(items["ITEM_" + v]) for v in VITAMINS if "ITEM_" + v in items) or "0")]
    for kind, table in (("ITEM", items), ("MOVE", moves), ("ABILITY", {c: i for i, c in t["abilities"].items()})):
        for c in sorted(used):
            if c.startswith(kind + "_") and c in table:
                out += [f"#undef {c}", f"#define {c} {table[c]}"]
    # the pocket: some bits of an item that are the same for those who lie together and others for the rest
    base, w, off = t["game"].layout["items"]
    shown = {i: t["game"].names.get(c, "") for i, c in t["items"].items()} | {i: n for i in range(1, max(t["items"]) + 1) if re.fullmatch(r"TM\d\d", n := (name_at(rom, base + i * w + off, 20) or ""))}
    groups = {"POCKET_POKE_BALLS": r"(Poké|POKé|Great|GREAT|Ultra|ULTRA) ?(Ball|BALL)", "POCKET_TM_HM": r"TM\d\d", "POCKET_BERRIES": r"(?i)(Oran|Lum|Sitrus|Cheri) Berry"}
    there = {g: ids for g, x in groups.items() if (ids := [i for i, n in shown.items() if re.fullmatch(x, n)])}
    ways = []
    for o in range(at - ROM, at - ROM + 64, 2):        # how the game's own GetItemPocket takes it out: ldrb r, [r, #k] and perhaps shifts
        x = struct.unpack_from("<H", rom, o)[0]
        if x & 0xF800 == 0x7800:
            up = down = 0
            for y in struct.unpack_from("<2H", rom, o + 2):
                if y & 0xF800 == 0 and y:
                    up = y >> 6 & 31
                elif y & 0xF800 == 0x0800:
                    down = y >> 6 & 31
                else:
                    break
            ways.append((x >> 6 & 31, lambda b, up=up, down=down: (b << up & 0xFFFFFFFF) >> down))
    for k, pocket in ways:
        v = {g: {pocket(rom[base + i * w + k]) for i in ids} for g, ids in there.items()}
        if len(v) > 2 and all(len(x) == 1 for x in v.values()) and len({min(x) for x in v.values()}) == len(v):
            return out + [x for g, n in v.items() for x in (f"#undef {g}", f"#define {g} {min(n)}")]
    raise LookupError("its items' pockets")


def lists(t: dict, whitelist: str) -> str:
    """The abilities the randomiser may give, by this game's numbers"""
    ids = {c: i for i, c in t["abilities"].items()}
    ok = [ids[a] for a in re.findall(r"\bABILITY_\w+", whitelist) if a in ids]
    babies = [i for i, s in t["species"].items() if s["const"].removeprefix("SPECIES_") in "PICHU CLEFFA IGGLYBUFF TYROGUE SMOOCHUM ELEKID MAGBY AZURILL WYNAUT BUDEW CHINGLING BONSLY MIME_JR HAPPINY MUNCHLAX MANTYKE".split()]
    return (f"static const u16 sPreevolutionBabyMons[] = {{{', '.join(map(str, babies or [0]))}}};\nstatic const u16 sRandomizerAbilityWhitelist[] = {{{', '.join(map(str, ok))}}};\n"
            f"#define ABILITY_WHITELIST_SIZE {len(ok)}\n")
