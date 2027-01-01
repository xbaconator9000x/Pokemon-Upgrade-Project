"""Heart and Soul's play rules for a game that was compiled from pokeemerald-expansion.

Such a game has the engine already, with whatever its author changed in it, so moving it to another engine would lose his work. Its header says which
version it was made from. That version is built here, lined up with the game (graft_names) to know where everything is, and the rules are compiled against
it, put into empty space of the ROM and hung in front of the game's own routines. Nothing else in the ROM changes, and its saves go on working."""
from __future__ import annotations

import hashlib
import itertools
import json
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

from . import envsetup as es
from . import graft_emerald, text

from .graft_names import MIRROR, ROM, Names, symbols
from .lineup import _array

DATA = Path(__file__).parent / "data"
VERSIONS = {(1, n) for n in range(7, 19)}             # the versions the code in data/graft is written for
RAM = 0x0203F800                                      # the rules; what the code keeps while it runs follows at +0x100
RAM_NEEDS = 0x800
OLD_RESULT = 0x0203FFF0

# hook -> the rows of the rules screen that need it. None: without it there is nothing to add
F, R, N, D, C = "TAB_FEATURES", "TAB_RANDOMIZER", "TAB_NUZLOCKE", "TAB_DIFFICULTY", "TAB_CHALLENGES"
SHINY, WILD, STARTER, STATIC = (F, "ITEM_FEATURES_SHINY_CHANCE"), (R, "ITEM_RANDOM_WILD_PKMN"), (R, "ITEM_RANDOM_STARTER"), (R, "ITEM_RANDOM_STATIC")
NUZLOCKE, LIMIT, ONE_TYPE = (N, "ITEM_NUZLOCKE_NUZLOCKE"), (D, "ITEM_DIFFICULTY_PARTY_LIMIT"), (C, "ITEM_CHALLENGES_ONE_TYPE")
HOOKS: dict[str, list | None] = {
    "ReadFlash": None, "ProgramFlashSectorAndVerify": None, "CB2_NewGame": None, "CB2_InitOptionMenu": None,
    "CreateWildMon": [WILD, SHINY], "CreateScriptedWildMon": [STATIC], "CreateScriptedDoubleWildMon": [STATIC],
    "ScrCmd_createmon": [STARTER, LIMIT, ONE_TYPE],
    "CreateNPCTrainerPartyFromTrainer": [(R, "ITEM_RANDOM_TRAINER"), (D, "ITEM_DIFFICULTY_SCALING_IVS"), (D, "ITEM_DIFFICULTY_SCALING_EVS"), (C, "ITEM_CHALLENGES_MIRROR")],
    "GiveBoxMonInitialMoveset": [(R, "ITEM_RANDOM_MOVES")], "MonTryLearningNewMoveAtLevel": [(R, "ITEM_RANDOM_MOVES")],
    "GetAbilityBySpecies": [(R, "ITEM_RANDOM_ABILITIES")], "GetSpeciesType": [(R, "ITEM_RANDOM_TYPE")],
    "CalcTypeEffectivenessMultiplier": [(R, "ITEM_RANDOM_TYPE_EFFEC")],
    "GetSpeciesBaseHP": [(C, "ITEM_CHALLENGES_BST_EQUALIZER")], "GetSpeciesBaseStat": [(C, "ITEM_CHALLENGES_BST_EQUALIZER")],
    "GetEvolutionTargetSpecies": [(R, "ITEM_RANDOM_EVOLUTIONS"), (C, "ITEM_CHALLENGES_EVO_LIMIT")],
    "ItemMenu_UseInBattle": [NUZLOCKE, ONE_TYPE, (D, "ITEM_DIFFICULTY_ITEM_PLAYER")], "BattleAI_SetupItems": [(D, "ITEM_DIFFICULTY_ITEM_TRAINER")],
    "CanThrowLastUsedBall": [NUZLOCKE, ONE_TYPE], "TryRunFromBattle": [(D, "ITEM_DIFFICULTY_LESS_ESCAPES")],
    "MonGainEVs": [(D, "ITEM_DIFFICULTY_NO_EVS")], "ApplyExperienceMultipliers": [(D, "ITEM_DIFFICULTY_EXP_MULTIPLIER")],
    "ExecuteTableBasedItemEffect": [NUZLOCKE, (D, "ITEM_DIFFICULTY_NO_EVS")],
    "GiveMonToPlayer": [LIMIT, ONE_TYPE, (D, "ITEM_DIFFICULTY_MAX_PARTY_IVS")], "GetItemPrice": [(C, "ITEM_CHALLENGES_EXPENSIVE")],
    "GetItemImportance": [(F, "ITEM_FEATURES_INFINITE_TMS")], "CanUseDigOrEscapeRopeOnCurMap": [(D, "ITEM_DIFFICULTY_ESCAPE_ROPE_DIG")],
    "DoPoisonFieldEffect": [(F, "ITEM_FEATURES_POISON")], "ShouldEggHatch": [NUZLOCKE], "PartyHasMonWithSurf": [LIMIT, ONE_TYPE, (R, "ITEM_RANDOM_MOVES")],
}
BEFORE: dict[str, list | None] = {
    "CB2_ChooseStarter": [], "GetSpeciesName": [], "CopyMonCategoryText": [], "PlayCry_Normal": [], "CreateMonPicSprite_Affine": [],      # what Emerald's starter screen shows
    "ScriptGiveMon": [STARTER], "CB2_InitBattle": [NUZLOCKE], "ReturnFromBattleToOverworld": [NUZLOCKE], "CB2_WhiteOut": [NUZLOCKE],
    "FieldTask_ReturnToPcMenu": [NUZLOCKE, LIMIT, ONE_TYPE],
}
FOUR = {"CreateMonWithNature", "ScriptGiveMon", "CalcTypeEffectivenessMultiplier", "CreateMonPicSprite_Affine", "ReadFlash", "CreateNPCTrainerPartyFromTrainer", "GetEvolutionTargetSpecies", "ExecuteTableBasedItemEffect", "CreateScriptedDoubleWildMon"}   # take four arguments
INSTEAD = {"CreateWildMon": "CreateMonWithNature"}    # where the first has become part of its callers
FORMER = {                                            # what a version before that called it: (up to this version, name)
    "GiveMonToPlayer": ((99, 0), (1, 14), "GiveCapturedMonToPlayer"),          # the other way round: its name since
    "GetItemPrice": ((1, 10), None, "ItemId_GetPrice"), "GetItemImportance": ((1, 10), None, "ItemId_GetImportance"),
}


def hooks(v: tuple[int, ...]) -> tuple[dict, dict, set]:
    """(HOOKS, BEFORE, rows without a place) of a version"""
    on, before, off = dict(HOOKS), dict(BEFORE), set(NEVER)
    if v[:2] < (1, 7):
        on, before, gone = graft_emerald.hooks(on, before)
        return on, before, off | set(gone)
    if v[:2] < (1, 13):                                # types and stats are read straight from the table, by everybody
        for n in ("GetSpeciesType", "GetSpeciesBaseHP", "GetSpeciesBaseStat"):
            off |= set(on.pop(n))
        before["CalcTypeEffectivenessMultiplier"] = on.pop("CalcTypeEffectivenessMultiplier")
    if v[:2] < (1, 12):
        on["MonTryLearningNewMove"] = on.pop("MonTryLearningNewMoveAtLevel")
    if v[:2] < (1, 8):
        off |= {SHINY}
        on.pop("ScrCmd_createmon")                     # givemon goes through ScriptGiveMon
    return on, before, off


def then(n: str, v: tuple[int, ...]) -> str:
    """What this version calls a routine"""
    if n in FORMER:
        upto, since, other = FORMER[n]
        if v[:2] <= upto and (since is None or v[:2] > since):
            return other
    return n


COMMANDS = {0x75: "Graft_showmonpic", 0x7D: "Graft_bufferspeciesname", 0xA1: "Graft_playmoncry", 0x7C: "Graft_checkfieldmove"}
COMMAND_NAMES = {0x75: "ScrCmd_showmonpic", 0x7D: "ScrCmd_bufferspeciesname", 0xA1: "ScrCmd_playmoncry"}       # 0x7C is told by the table alone
SPECIALS = {"HealPlayerParty": "Graft_ScriptHealPlayerParty", "CalculatePlayerPartyCount": "Graft_ScriptPartyCount"}
NEVER = [(F, "ITEM_FEATURES_ITEM_DROP"), (R, "ITEM_RANDOM_ITEMS"), (R, "ITEM_RANDOM_EVO_METHODS"), (N, "ITEM_NUZLOCKE_NICKNAMING"), (D, "ITEM_DIFFICULTY_LEVEL_CAP")]
ROWS = {"ITEM_FEATURES_ITEM_DROP": "item drop", "ITEM_RANDOM_ITEMS": "random items", "ITEM_RANDOM_EVO_METHODS": "random ways to evolve", "ITEM_NUZLOCKE_NICKNAMING": "forced nicknames",
        "ITEM_DIFFICULTY_LEVEL_CAP": "level cap", "ITEM_FEATURES_POISON": "field poison",
        "ITEM_RANDOM_TYPE": "random types", "ITEM_RANDOM_TYPE_EFFEC": "random type chart", "ITEM_CHALLENGES_EXPENSIVE": "shop prices", "ITEM_DIFFICULTY_EXP_MULTIPLIER": "more or less experience",
        "ITEM_DIFFICULTY_ITEM_TRAINER": "trainers without items", "ITEM_FEATURES_INFINITE_TMS": "reusable TMs", "ITEM_CHALLENGES_BST_EQUALIZER": "equal stats", "ITEM_FEATURES_SHINY_CHANCE": "shiny odds"}
SOURCES = ("graft", "upc_play_rules", "upc_randomizer", "upc_play_rules_menu")
CONFIG = {                                            # what a game may have turned off and that changes the shape of its tables
    "P_FOOTPRINTS": "include/config/pokemon.h", "OW_POKEMON_OBJECT_EVENTS": "include/config/overworld.h", "P_GENDER_DIFFERENCES": "include/config/pokemon.h",
}


class GraftError(Exception):
    """What stands in the way, in words for the player."""


# ---------------------------------------------------------------------------------------------------------------- the ROM

def version(rom: bytes) -> tuple[int, int, int] | None:
    """Which pokeemerald-expansion a ROM was compiled from: its header says so."""
    i = rom.find(b"RHHEXP", 0, 0x1000)
    if i > 0:
        return tuple(rom[i + 6:i + 9])
    # 1.11 lost its headers: the linker threw them out. It still has the abilities' names of that time, and its names of species stand in the table
    if rom[0xAC:0xAF] == b"BPE" and rom.find(text.encode("Poison Puppeteer")) > 0 and _stride(rom, NAMED[0][1]) and _stride(rom, ITEM_NAMES):
        return 1, 11, 4
    return None


def takes(rom: bytes) -> str | None:
    """The name of the engine of a game that keeps it and gets the rules, if it is one of those"""
    v = version(rom)
    if v:
        return "pokeemerald-expansion %d.%d.%d" % v if v[:2] in VERSIONS else None
    own = graft_emerald.profile(rom)
    return own and "an engine of its own"


NAMED = ((1, ("Bulbasaur", "Ivysaur", "Venusaur")), (25, ("Pikachu", "Raichu", "Sandshrew")), (129, ("Magikarp", "Gyarados", "Lapras")), (252, ("Treecko", "Grovyle", "Sceptile")))
ITEM_NAMES = ("Poké Ball", "Great Ball", "Ultra Ball")


def _stride(rom: bytes, names: tuple[str, ...]) -> tuple[int, int] | None:
    """(place of the first, how far the next) of three names that stand in a table equally far from each other"""
    a, b, c = (text.encode(n) for n in names)
    i = rom.find(a)
    while i >= 0:
        j = rom.find(b, i, i + 0x400)
        if j > 0 and rom[2 * j - i:2 * j - i + len(c)] == c:
            return i, j - i
        i = rom.find(a, i + 1)
    return None


def _header(rom: bytes) -> dict:
    i = rom.find(b"RHHEXP", 0, 0x1000)
    if i < 0:                                          # 1.11: found by the names in them, as soon as their shape is known
        return dict.fromkeys(("moves", "species", "abilities", "items", "species_table", "item_table"), 0)
    counts = {"moves": 0, "species": 0, "abilities": 0, "items": 0}            # 1.7 doesn't say: then the engine's own
    if rom[i + 6:i + 8] >= b"\x01\x08":
        counts = dict(zip(counts, (*struct.unpack_from("<3H", rom, i + 10), *struct.unpack_from("<H", rom, i + 20))))
    return {**counts, "species_table": struct.unpack_from("<I", rom, 0x1BC)[0],
            "item_table": struct.unpack_from("<I", rom, 0x1C8)[0]}


def _name(rom: bytes, o: int, longest: int) -> str | None:
    end = rom.find(b"\xff", o, o + longest)
    return text.decode(rom[o:end + 1]) if end > o else None


def empty(rom: bytes, need: int) -> int | None:
    """Room at the end of the ROM, or the largest hole of 0xFF: where the code goes (an address). A margin stays on both sides"""
    best = (0, 0)
    for m in re.finditer(rb"\xff{4096,}", rom):
        if m.end() - m.start() > best[0]:
            best = (m.end() - m.start(), m.start())
    if best[0] >= need + 0x400:
        return ROM + (best[1] + 0x2FF & ~0xFF)
    return ROM + (len(rom) + 0xFF & ~0xFF) if len(rom) + need + 0x100 <= 0x2000000 else None


KEPT = 80                                             # bytes: the mark, the settings, a bit for each of 512 places, and what makes it add up to 0


def save_place(rom: bytes, boxes: bool = False) -> tuple[int, int] | None:
    """(id of a sector, offset in it) where nothing of the save is and no checksum looks. The table of what goes into each sector tells: a block's offset and size"""
    for n in (2, 4):                                   # numbers of 16 bits, or of 32 where an author needed more boxes
        zero = rb"\x00" * (n - 2)
        for m in re.finditer(rb"(?s)(?=" + rb"\x00" * n + rb".." + zero + rb"\x00" * n + rb"(.[\x0d-\x0f])" + zero + rb"\1" + zero + rb"\1" + zero + rb")", rom):
            if m.start() % n:
                continue
            part = [struct.unpack_from("<2H" if n == 2 else "<2I", rom, m.start() + 2 * n * i) for i in range(min(14, (len(rom) - m.start()) // (2 * n)))]
            full = part[1][1]
            last = next((i for i in range(1, len(part)) if part[i][1] < full or boxes and part[i + 1:] and part[i + 1][0] == 0), None)       # the end of the second block
            if full % 4 or not 0xD00 <= full <= 0xFF4 or not 0x800 <= part[0][1] <= full or last is None or any(part[i][0] != (i - 1) * full for i in range(1, last + 1)):
                continue
            for i in (0, last, *(range(last + 1, len(part)) if boxes else ())):       # the first two are in every save; the end of the boxes in all but those of a link
                if part[i][1] + KEPT <= full:
                    return i, full - KEPT & ~3
            return None
    return None


# ---------------------------------------------------------------------------------------------------------------- the engine of that version

def engine(v: tuple[int, int, int], source: Path | None, say) -> Path:
    if source:
        return source
    tag = "expansion/%d.%d.%d" % v
    d = es.cache_dir() / ("graft-engine-%d.%d.%d" % v)      # a name no search for the converter's own engine finds
    if (d / ".upc-complete").is_file():
        return d
    say(f"      fetching pokeemerald-expansion {tag.split('/')[1]}, the version the game was made with (once)")
    shutil.rmtree(d, ignore_errors=True)
    es.git(["clone", "-q", "--depth", "1", "--branch", tag, es.EXPANSION_URL, str(d)], None, es.cache_dir() / "logs" / "graft-clone.log", "fetching the expansion")
    (d / ".upc-complete").write_text(tag)
    return d


GCC = ["-mthumb", "-mthumb-interwork", "-O2", "-mabi=apcs-gnu", "-mtune=arm7tdmi", "-march=armv4t", "-std=gnu17", "-ffunction-sections", "-fdata-sections", "-mlong-calls"]


def _run(cmd: list[str], cwd: Path, what: str, **k) -> bytes:
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, **k)
    if p.returncode:
        raise GraftError(f"{what} did not work: {p.stderr.decode(errors='replace').strip()[-600:]}")
    return p.stdout


def shape(tree: Path) -> dict:
    """Sizes, places and numbers of the engine's own types, asked of the compiler."""
    asks = {"species": "sizeof(struct SpeciesInfo)", "species_name": "offsetof(struct SpeciesInfo, speciesName)", "item": "sizeof(struct Item)", "item_name": "offsetof(struct Item, name)",
            "item_name_size": "sizeof(((struct Item *)0)->name)", "species_count": "NUM_SPECIES", "items_count": "ITEMS_COUNT", "moves_count": "MOVES_COUNT"}
    header = (tree / "include/pokemon.h").read_text(errors="replace")
    m = re.search(r"\nenum\b[^{;]*\{([^}]*?\bMON_DATA_SPECIES\b.*?)\n?\};", header, re.S)            # has no name before 1.12
    names = re.findall(r"^\s*(MON_DATA_\w+)", m[1], re.M) if m else []
    item = (tree / "include/item.h").read_text(errors="replace")
    if not re.search(r"\bstruct Item\s*\{", item):   # its name from 1.15 on
        asks = {k: x.replace("struct Item,", "struct ItemInfo,").replace("struct Item)", "struct ItemInfo)").replace("struct Item *)", "struct ItemInfo *)") for k, x in asks.items()}
    src = '#include "global.h"\n#include "sprite.h"\n#include "main.h"\n#include "pokemon.h"\n#include "item.h"\n#include "constants/items.h"\n#include "constants/moves.h"\n'
    src += "const int gAsks[] __attribute__((section(\".asks\"))) = {" + ", ".join([*asks.values(), *names]) + "};\n"
    src += ("const struct Item gPocket" if re.search(r"\bstruct Item\s*\{", item) else "const struct ItemInfo gPocket") + " __attribute__((section(\".pocket\"))) = { .pocket = ~0 };\n"
    work = Path(os.environ.get("TMPDIR", "/tmp")) / f"upc-shape-{os.getpid()}"
    work.mkdir(parents=True, exist_ok=True)
    try:
        (work / "s.c").write_text(src)
        while True:                                    # headers the build writes are empty here: no shape depends on them
            p = subprocess.run(["arm-none-eabi-gcc", "-c", *GCC, "-w", "-iquote", "include", "-iquote", "src", "-iquote", "gflib", "-iquote", str(work), "-DMODERN=1", "-DTESTING=0", "-o", str(work / "s.o"), str(work / "s.c")],
                               cwd=tree, capture_output=True, text=True)
            if p.returncode == 0:
                break
            m = re.search(r"fatal error: ([\w./]+\.h): No such file", p.stderr)
            if not m or m[1].startswith(("/", "..")) or (work / m[1]).exists():
                raise GraftError(f"Asking the engine for its shapes did not work: {p.stderr.strip()[-600:]}")
            (work / m[1]).parent.mkdir(parents=True, exist_ok=True)
            (work / m[1]).write_text("")
        got = {}
        for sec in (".asks", ".pocket"):
            _run(["arm-none-eabi-objcopy", "-O", "binary", "-j", sec, "--set-section-flags", f"{sec}=alloc,load,contents", str(work / "s.o"), str(work / "o.bin")], tree, "Reading the shapes")
            got[sec] = (work / "o.bin").read_bytes()
    finally:
        shutil.rmtree(work, ignore_errors=True)
    n = struct.unpack(f"<{len(got['.asks']) // 4}i", got[".asks"])
    out = dict(zip(asks, n))
    out["fields"] = dict(zip(names, n[len(asks):]))
    out["pocket"] = int.from_bytes(got[".pocket"], "little")
    return out


def _set(tree: Path, wanted: dict[str, bool]) -> None:
    for name, on in wanted.items():
        f = tree / CONFIG[name]
        f.write_text(re.sub(rf"(?m)^(#define {name}\s+)\w+", rf"\g<1>{'TRUE' if on else 'FALSE'}", f.read_text()))
        if name == "OW_POKEMON_OBJECT_EVENTS" and not on:
            f.write_text(re.sub(r"(?m)^(#define OW_BATTLE_ONLY_FORMS\s+)\w+", r"\g<1>FALSE", f.read_text()))


def configure(tree: Path, rom: bytes, head: dict) -> dict:
    """The settings of the game that shape its table of species: the ones with which the names in it can be read."""
    def reads(s: dict) -> bool:
        if not head["species_table"]:
            for i, names in NAMED:
                if (got := _stride(rom, names)) and got[1] == s["species"]:
                    head["species_table"] = ROM + got[0] - i * got[1] - s["species_name"]
                    break
            else:
                return False
            if (got := _stride(rom, ITEM_NAMES)) and got[1] == s["item"]:
                head["item_table"] = ROM + got[0] - got[1] - s["item_name"]
            else:
                raise GraftError("its table of items could not be found")
        at = head["species_table"] - ROM + s["species_name"]
        for k in ("species", "items", "moves"):
            head[k] = head[k] or s[k + "_count"]
        n = min(400, head["species"])
        return at + n * s["species"] < len(rom) and sum(_name(rom, at + i * s["species"], 24) is not None for i in range(1, n)) > 0.98 * (n - 1)
    kept = {f: (tree / f).read_text() for f in set(CONFIG.values())}
    for off in itertools.chain.from_iterable(itertools.combinations(CONFIG, k) for k in range(len(CONFIG) + 1)):
        for f, t in kept.items():
            (tree / f).write_text(t)
        _set(tree, {n: False for n in off})
        s = shape(tree)
        if reads(s):
            return s
    raise GraftError("its table of species does not have a shape this version of the engine can give it, so the author changed the engine too deeply to line it up")


def built(v: tuple[int, int, int], rom: bytes, head: dict, source: Path | None, jobs: int, say) -> tuple[Path, dict]:
    """A build of the engine with the game's settings"""
    clean = engine(v, source, say)
    probe = es.cache_dir() / ("graft-%d.%d.%d-probe" % v)
    shutil.rmtree(probe, ignore_errors=True)
    es.git(["clone", "-q", str(clean), str(probe)], None, es.cache_dir() / "logs" / "graft-copy.log", "copying the expansion")
    s = configure(probe, rom, head)
    key = hashlib.sha1(b"".join((probe / f).read_bytes() for f in sorted(set(CONFIG.values())))).hexdigest()[:8]
    tree = es.cache_dir() / ("graft-%d.%d.%d-%s" % (*v, key))
    if (tree / ".upc-built").is_file():
        shutil.rmtree(probe)
        return tree, s
    shutil.rmtree(tree, ignore_errors=True)
    probe.rename(tree)
    es.steady_build(tree)
    say("      building that version (10 minutes or so, once)")
    if es.run_logged(["make", f"-j{jobs}"], tree, es.cache_dir() / "logs" / "graft-build.log", "building the engine"):
        raise GraftError(f"the engine could not be built: see {es.cache_dir() / 'logs' / 'graft-build.log'}")
    (tree / ".upc-built").write_text("")
    return tree, s


# ---------------------------------------------------------------------------------------------------------------- facts of the game

def pockets(rom: bytes, head: dict, s: dict) -> dict[str, int]:
    """Numbers a game may have given its items and pockets anew, by the items' names"""
    mask, size = s["pocket"], s["item"]
    low = (mask & -mask).bit_length() - 1 if mask else 0
    seen: dict[str, tuple[int, int]] = {}
    for i in range(1, head["items"]):
        o = head["item_table"] - ROM + i * size
        p = struct.unpack_from("<I", rom, o + s["item_name"])[0] - ROM if s["item_name_size"] == 4 else o + s["item_name"]      # in the table itself before 1.13
        if 0 < p < len(rom):
            seen.setdefault((_name(rom, p, 32) or "").lower().replace("é", "e"), (i, (int.from_bytes(rom[o:o + size], "little") & mask) >> low))
    want = {"POCKET_ITEMS": "repel", "POCKET_POKE_BALLS": "poke ball", "POCKET_TM_HM": "tm01", "POCKET_BERRIES": "cheri berry"}
    out = {k: seen[n][1] for k, n in want.items() if n in seen}
    if "rare candy" in seen:
        out["ITEM_RARE_CANDY"] = seen["rare candy"][0]
    return out


def starters(rom: bytes, routine: int | None, species: int) -> list[int]:
    """The three GetStarterPokemon chooses from: a table that it loads the address of, or of something shortly before"""
    code = [struct.unpack_from("<H", rom, routine - ROM + i)[0] for i in range(0, 40, 2)] if routine else []
    steps = {0} | {(x >> 6 & 31) * 2 for x in code if x & 0xF800 == 0x8800}           # ldrh r, [r, #n]
    for i, x in enumerate(code):
        if x == 0x4770:
            break
        if x & 0xF800 == 0x4800:
            v = struct.unpack_from("<I", rom, (routine + 2 * i + 4 & ~3) + 4 * (x & 255) - ROM)[0]
            for k in sorted(steps, reverse=True):
                if v >> 24 in (8, 9) and v + k + 6 - ROM <= len(rom):
                    three = struct.unpack_from("<3H", rom, v + k - ROM)
                    if len(set(three)) == 3 and all(0 < x < species for x in three):
                        return list(three)
    return []


def gifts(rom: bytes, native: int | None, species: int, first: list[int] | None = None, v: tuple[int, ...] = (1, 14), scripts: int = 0) -> list[int]:
    """The three of the starter screen, and whoever the scripts give away"""
    out: list[int] = list(first or ())
    if v[:2] < (1, 8):                                 # givemon species level item, and three numbers nobody uses
        form = rb"(?s)\x79(..)([\x01-\x64])(?=..\x00{9})"
        rom = rom[scripts:scripts + 0x500000]
    else:                                              # 1.8 doesn't say for whom
        form = rb"(?s)\x23" + re.escape(struct.pack("<I", native | 1)[:3]) + rb"[\x08-\x0b]" + (rb"\x00[\x00-\x06]" if v[:2] >= (1, 9) else b"") + rb"(..)(..)" if native else None
    if form:
        for m in re.finditer(form, rom):
            s, lv = int.from_bytes(m[1], "little"), int.from_bytes(m[2], "little")
            if 0 < s < species and (0 < lv <= 200 or lv >= 0x4000) and s not in out:
                out.append(s)
    return out


# ---------------------------------------------------------------------------------------------------------------- hanging it in

class Patch:
    def __init__(self, rom: bytes, names: Names):
        self.rom, self.names = bytearray(rom), names
        self.asm = [".syntax unified", ".thumb", '.section .stubs,"ax",%progbits']
        self.entry: dict[str, int] = {}
        self.told: dict[str, list[int]] = {}

    def h(self, a: int) -> int:
        return struct.unpack_from("<H", self.rom, a - ROM)[0]

    def _jumps_back(self, name: str, a: int, k: int) -> bool:
        """Does the routine jump into what will be overwritten?"""
        size = self.names.table[name][1] if name in self.names.table else 200
        for o in range(a + k, a + max(k, min(size, 2600)), 2):
            x = self.h(o)
            if x & 0xF000 == 0xD000 and x >> 8 & 15 < 14 or x & 0xF800 == 0xE000:
                if a < o + 4 + _branch(x) < a + k:
                    return True
        return False

    @staticmethod
    def _go(label: str, to: str) -> list[str]:           # a jump that leaves every register as it is
        return [" push {r0, r1}", f" ldr r0, {label}", " str r0, [sp, #4]", " pop {r0, pc}", " .align 2", f"{label}: .word {to}"]

    def _whole(self, a: int, k: int) -> int:
        """k bytes, or two more where that would cut a call in half"""
        i = 0
        while i < k:
            i += 4 if self.h(a + i) & 0xF800 == 0xF000 and self.h(a + i + 2) & 0xF800 == 0xF800 else 2
        return i

    def _moved(self, n: str, a: int, k: int) -> tuple[list[str], list[str]] | None:
        """The first bytes of a routine, somewhere else (`_whole` instructions)"""
        out: list[str] = []
        lit: list[str] = []
        i = 0
        while i < k:
            x = self.h(a + i)
            if x in (0x4700, 0x4708, 0x4770):         # it ends already: then what follows must be filling and not the next routine
                rest = bytes(self.rom[a + i + 2 - ROM:a + k - ROM])
                if any(rest[j:j + 2] not in (b"\0\0", b"\xc0\x46") for j in range(0, len(rest), 2)):
                    return None
                out.append(f" .hword 0x{x:04x}")
                return out, lit
            far = None
            if x & 0xF800 == 0x4800:
                v = struct.unpack_from("<I", self.rom, (a + i + 4 & ~3) + 4 * (x & 255) - ROM)[0]
                out.append(f" ldr r{x >> 8 & 7}, L_{n}_{i}")
                lit.append(f" .align 2\nL_{n}_{i}: .word 0x{v:08x}")
            elif x & 0xF800 == 0xF000 and self.h(a + i + 2) & 0xF800 == 0xF800:
                t = x & 0x7FF
                far = ("bl", a + i + 4 + ((t - 0x800 if t & 0x400 else t) << 12) + ((self.h(a + i + 2) & 0x7FF) << 1))
            elif x & 0xF000 == 0xD000 and x >> 8 & 15 < 14 or x & 0xF800 == 0xE000:
                far = ("b" if x & 0xF800 == 0xE000 else "b" + "eq ne cs cc mi pl vs vc hi ls ge lt gt le".split()[x >> 8 & 15], a + i + 4 + _branch(x))
                if a <= far[1] < a + k:
                    return None
            elif x & 0xF800 == 0xA000 or x & 0xFF00 == 0x4700 or x & 0xFF87 == 0x4487 or x & 0xFF78 == 0x4478 or x >> 8 in (0xBD,):
                return None                            # tied to where it stands
            else:
                out.append(f" .hword 0x{x:04x}")
            if far:
                out.append(f" {far[0]} V_{n}_{i}")
                lit.append("\n".join([" .align 2", " .thumb_func", f"V_{n}_{i}:", *self._go(f"V_{n}_{i}w", f"0x{far[1] | 1:08x}")]))
                i += 2 if far[0] == "bl" else 0
            i += 2
        return out, lit

    def hook(self, n: str, a: int | None, before: bool) -> bool:
        if a is None or a % 2:
            return False
        k = len(_entry(n, a, 0))
        k = self._whole(a, k)
        moved = None if self._jumps_back(n, a, k) else self._moved(n, a, k)
        if moved is None:
            return not before and n not in FOUR and self._named_only(n, a)
        self.asm += [" .align 2", f" .global Orig_{n}", " .thumb_func", f"Orig_{n}:", *moved[0], *self._go(f"B_{n}", f"0x{a + k | 1:08x}"), *moved[1]]
        self.asm += [" .align 2", f" .global In_{n}", " .thumb_func", f"In_{n}:"] + ([" mov r3, ip"] if n in FOUR else [])
        if before:
            self.asm += [" push {r0-r3, lr}", " mov r0, sp", f" ldr r1, P_{n}", f" bl X_{n}", " pop {r0-r3}", " push {r3}", " ldr r3, [sp, #4]", " mov lr, r3", " pop {r3}", " add sp, #4",
                         *self._go(f"Q_{n}", f"Orig_{n}"), " .align 2", f"P_{n}: .word Pre_{n}", " .thumb_func", f"X_{n}: bx r1"]
        else:
            self.asm += self._go(f"T_{n}", f"Hook_{n}")
        self.entry[n] = a
        return True

    def _named_only(self, n: str, a: int) -> bool:
        """One whose beginning can't be moved, but nobody calls it: others only write its address down, and can write the other one down instead"""
        words = [4 * i for i, x in enumerate(self.names.words) if x == a | 1]
        if not words or len(words) > 8 or any(t == a - ROM for _, t in self.names.calls):
            return False
        self.asm += [f" .global Orig_{n}", f" .thumb_set Orig_{n}, 0x{a | 1:08x}", " .align 2", f" .global In_{n}", " .thumb_func", f"In_{n}:", *self._go(f"T_{n}", f"Hook_{n}")]
        self.told[n] = words
        return True

    def write(self, at: dict[str, int]) -> None:
        for n, words in self.told.items():
            for o in words:
                struct.pack_into("<I", self.rom, o, at[f"In_{n}"] | 1)
        for n, a in self.entry.items():
            code = _entry(n, a, at[f"In_{n}"] | 1)
            self.rom[a - ROM:a - ROM + len(code)] = code


def _entry(n: str, a: int, to: int) -> bytes:
    """What a routine begins with instead: a jump through r3, which waits in ip where it is an argument"""
    if n in FOUR:
        return struct.pack("<HHHHI", 0x469C, 0x4B01, 0x4718, 0x46C0, to) if a % 4 == 0 else struct.pack("<HHHI", 0x469C, 0x4B00, 0x4718, to)
    return struct.pack("<HHI", 0x4B00, 0x4718, to) if a % 4 == 0 else struct.pack("<HHHI", 0x4B01, 0x4718, 0x46C0, to)


def _branch(x: int) -> int:
    if x & 0xF800 == 0xE000:
        d = x & 0x7FF
        return (d - 0x800 if d & 0x400 else d) * 2
    d = x & 255
    return (d - 256 if d & 128 else d) * 2


def _nm(objs: list[Path], *flags: str) -> list[list[str]]:
    return [x.split() for x in subprocess.run(["arm-none-eabi-nm", *flags, *map(str, objs)], capture_output=True, text=True, check=True).stdout.splitlines()]


def compile_rules(tree: Path, work: Path, header: str, caps: str, given: list[int], v: tuple[int, ...] = (1, 14), lists: str = "", tables: str = "") -> list[Path]:
    shutil.rmtree(work, ignore_errors=True)
    (work / "data").mkdir(parents=True)
    known = {k: set(re.findall(rf"\b{k}_\w+", (tree / f"include/constants/{f}.h").read_text(errors="replace"))) for k, f in (("SPECIES", "species"), ("ABILITY", "abilities"), ("ITEM", "items"))}
    old = {new: o for new, o in json.loads((DATA / "graft/old_names.json").read_text()).items() if new not in known["SPECIES"] and o in known["SPECIES"]}

    def named_then(t: str) -> str:
        return re.sub(r"\bSPECIES_\w+", lambda m: old.get(m[0], m[0]), t) if old else t
    headers = "\n".join(p.read_text(errors="replace") for p in (tree / "include").rglob("*.h"))
    named = set(re.findall(r"\benum\s+(?:__attribute__\s*\(\(\w+\)\)\s*)?(\w+)\s*\{", headers))

    def plain(t: str) -> str:                          # a type that this version doesn't have yet is a number in it
        return re.sub(r"\benum (Item|Ability|Type|Species|Move|EvolutionMode|EvoState|BattlerId)\b", lambda m: m[0] if m[1] in named else "u16" if m[1] in ("Item", "Species", "Move", "Ability") else "u32", t)
    for f in (DATA / "play_rules").iterdir():
        if f.name.startswith("upc_randomizer_") and f.suffix == ".h":      # lists: without whom this version doesn't have
            (work / "data" / f.name).write_text("".join(x for x in named_then(f.read_text()).splitlines(True) if x.startswith("#") or all(n in known[n.split("_")[0]] for n in re.findall(r"\b(?:SPECIES|ABILITY|ITEM)_\w+", x))))
        elif f.suffix in (".c", ".h"):
            (work / f.name).write_text(plain(named_then(f.read_text())))
    if v < (1, 7):                                     # lists of an older game: upc/graft_emerald.py writes them from its own names
        (work / "data/upc_randomizer_forms.h").write_text("static const u8 sRandomizerModes[UPC_NUM_SPECIES] = {0};\n")
        (work / "data/upc_randomizer_items.h").write_text("static const u16 sRandomizerItemWhitelist[] = {1};\n#define ITEM_WHITELIST_SIZE 1\n")
        (work / "data/upc_randomizer_abilities.h").write_text(lists)
        (work / "tables.c").write_text(tables)
    (work / "graft.c").write_text(plain((DATA / "graft/graft.c").read_text()))
    shutil.copy(DATA / "graft/compat.h", work)
    (work / "challenge_settings.h").write_text((DATA / "play_rules/challenge_settings.h.txt").read_text().replace("nuzlockeEncounterFlags[32]", "nuzlockeEncounterFlags[64]"))
    (work / "upc_rom.h").write_text(header)
    (work / "data/upc_level_caps.h").write_text(caps)
    (work / "data/upc_randomizer_game.h").write_text("static const u16 sGiftMons[] = {" + ", ".join(map(str, given or [1])) + "};\nstatic const u16 sItemsAskedFor[] = { ITEM_NONE };\n")
    paths = [p for p in ("include", "src", "gflib") if (tree / p).is_dir()]
    for t in [f.read_text() for f in work.glob("*.[ch]")]:                       # a header this version doesn't have yet has nothing it could tell
        for h in re.findall(r'^#include "([\w./]+)"', t, re.M):
            if (h in ("move.h", "field_move.h", "upc_rom.h") or v < (1, 7)) and not any((d / h).exists() for d in (work, *(tree / p for p in paths))):
                (work / h).parent.mkdir(parents=True, exist_ok=True)
                (work / h).write_text("")
    objs = []
    for n in (*SOURCES, "tables") if tables else SOURCES:
        c, i, o = work / f"{n}.c", work / f"{n}.i", work / f"{n}.o"
        t = _run(["arm-none-eabi-cpp", "-include", str(work / "compat.h"), "-iquote", str(work), *sum((["-iquote", p] for p in paths), []), "-Wno-trigraphs", "-DMODERN=1", "-DTESTING=0", "-DUPC_GRAFT=1",
                  f"-DUPC_VERSION={v[0] * 100 + v[1]}", "-DUPC_SPARE_BIT=" + ("unused_13" if v >= (1, 8) else "unused"),
                  "-std=gnu17", str(c)], tree, f"Reading {n}.c")
        t = _run(["tools/preproc/preproc", *(["-i", str(c), "charmap.txt"] if v >= (1, 8) else [str(c), "charmap.txt", "-i"])], tree, f"Reading {n}.c", input=t)
        i.write_bytes(t)
        _run(["arm-none-eabi-gcc", "-x", "cpp-output", "-c", *GCC, "-Werror=implicit-function-declaration", "-o", str(o), str(i)], tree, f"Compiling {n}.c against this version of the engine")
        objs.append(o)
    return objs


LIBGCC = ("__divsi3", "__udivsi3", "__umodsi3", "__modsi3", "__aeabi_idiv", "__aeabi_uidiv", "__aeabi_idivmod", "__aeabi_uidivmod")
CAPS = "static const u8 sLevelCaps[2][9] = {{11,16,21,25,31,36,38,45,56},{8,15,20,23,29,33,37,42,54}};\n"       # not used: the row is off


def ram_end(names: Names) -> int:
    """How far the game uses the large RAM, by what its code loads: addresses in literal pools, and the sizes of what has a name"""
    top = 0x02000000
    for i, x in enumerate(_array("H", names.hack[:names.end])):
        if x & 0xF800 == 0x4800:
            v = names.words[((2 * i + 4) & ~3) // 4 + (x & 255)]
            if 0x02000000 <= v < 0x02040000 and v > top:
                top = v
    for a, size, t in names.table.values():
        c = names.line.points.get(a) if t == "OBJECT" and a >> 24 == 2 else None
        if c:
            (there, n), = c.most_common(1)
            if n >= 2 and there >> 24 == 2:
                top = max(top, there + size)
    return top


def graft(rom: bytes, source: Path | None = None, jobs: int = 0, say=print, work: Path | None = None, known: tuple | None = None) -> tuple[bytes, dict]:
    """The game with the rules in it, and what there is to tell about it. known: (folder with the headers of that version, its engine_print.Print), where nothing
    can be built"""
    v, own = version(rom), None
    if v is None and (own := graft_emerald.profile(rom)):
        v, known = graft_emerald.VERSION, known or graft_emerald.engine(own, say)
    if v is None:
        raise GraftError("it does not say that it was made with pokeemerald-expansion")
    name = "%d.%d.%d" % v
    if v[:2] not in VERSIONS and not own:
        raise GraftError(f"it was made with pokeemerald-expansion {name}, and the rules can so far only go into games made with " + ", ".join("%d.%d" % x for x in sorted(VERSIONS)))
    if rom.find(b"RUPC") >= 0 or any(x in rom for x in (text.encode("Mirror Thief"),)):
        raise GraftError("it already has the play rules")
    if own:
        say(f"[1/4] {own['title']} has an engine of its own, made from Emerald's source. Reading its tables")
        mine = graft_emerald.read(rom)
        head = {"species": mine["count"], "items": max(mine["items"]) + 1, "moves": max(mine["moves"]) + 1}
    else:
        head = _header(rom)
    say(f"      {head['species']} species, {head['items']} items, {head['moves']} moves" if own else f"[1/4] made with pokeemerald-expansion {name}: {head['species']} species, {head['items']} items, {head['moves']} moves")
    if own:
        tree, s = known[0], graft_emerald.shape(known[0])
    elif known:
        tree, s = known[0], configure(known[0], rom, head)
    else:
        tree, s = built(v, rom, head, source, jobs or os.cpu_count() or 2, say)
    say("[2/4] finding the engine's routines in the game")
    names = Names(known[1], rom, known[1].table) if known else Names((tree / "pokeemerald.gba").read_bytes(), rom, symbols(tree / "pokeemerald.elf"))
    ram = RAM
    if own:
        heap = graft_emerald.heap(names)
        if heap is None:
            raise GraftError("its heap could not be found, and there is no other memory for the rules")
        ram = sum(heap) - graft_emerald.NEEDS + 0xFF & ~0xFF
    elif (top := ram_end(names)) > RAM:
        raise GraftError(f"it uses its memory up to {top:#x}, which leaves no room for the rules")
    kept = save_place(rom, bool(own))
    if kept is None:
        raise GraftError("its save has no room for the rules, or is laid out in a way this doesn't know")
    native = None if own else names.script_native("ScriptGiveMonParameterized") or names.at("ScrCmd_createmon" if v[:2] > (1, 8) else "ScrCmd_givemon")
    numbers, unsure = names.field_numbers(s["fields"])
    needed = set(re.findall(r"\bMON_DATA_\w+", "".join((DATA / d / f"{n}.c").read_text() for d in ("graft", "play_rules") for n in SOURCES if (DATA / d / f"{n}.c").is_file())))
    if needed & unsure:
        raise GraftError("its Pokemon data is numbered differently and could not be read: " + ", ".join(sorted(needed & unsure)))

    # which rules find their place
    on, first, off = hooks(v)
    patch, missing = Patch(rom, names), []
    def hang(n: str, before: bool) -> bool:
        a = (native & ~(MIRROR | 1) if native else None) if n == "ScrCmd_createmon" else names.at(then(n, v))
        return a is not None and (n == "ScrCmd_createmon" or names.callers(a) > 0) and patch.hook(n, a, before)       # one that nobody calls has become part of its callers
    for table, before in ((on, False), (first, True)):
        for n, rows in table.items():
            if hang(n, before) or n in INSTEAD and hang(INSTEAD[n], before):
                continue
            if rows is None:
                raise GraftError(f"the engine's {n} could not be found in it, and nothing works without that")
            off |= set(rows)
            if rows and n != "DoPoisonFieldEffect":    # that one: the game has no poison outside battles to change
                missing.append(n)
    used = set(re.findall(r"\b(?:ITEM|MOVE|ABILITY)_\w+", "".join((DATA / d / f"{n}.c").read_text() for d in ("graft", "play_rules") for n in SOURCES if (DATA / d / f"{n}.c").is_file()))) if own else set()
    found = {} if own else pockets(rom, head, s)
    header = ["// Read from this ROM by upc/graft.py", f"#define UPC_RAM {ram:#x}", f"#define UPC_NUM_SPECIES {head['species']}", f"#define UPC_NUM_ITEMS {head['items']}", f"#define UPC_KEPT_SIZE {KEPT}", f"#define UPC_KEPT_IN {kept[0]}",
              f"#define UPC_KEPT_AT {kept[1]}", '#include "constants/items.h"', '#include "constants/item.h"']
    for k, x in [*found.items(), *((k, x) for k, x in numbers.items() if x != s["fields"][k])]:
        header += [f"#undef {k}", f"#define {k} {x}"]
    if own:
        header += [f"#define UPC_HEAP {heap[0]:#x}", f"#define UPC_HEAP_SIZE {heap[1]:#x}", *graft_emerald.numbers(rom, mine, used, names.at("GetItemPocket"))]
    header.append("#define UPC_NOT_HERE " + ", ".join("{%s, %s}" % x for x in sorted(off)))
    say(f"[3/4] compiling the rules ({names.same} of {names.all} routines are the engine's own, {len(patch.entry) + len(patch.told)} are hooked)")
    work = work or es.cache_dir() / f"graft-work-{hashlib.sha1(rom).hexdigest()[:10]}"
    given = gifts(rom, native, head["species"], starters(rom, names.at("GetStarterPokemon"), head["species"]), v, 0x100000)
    more = (graft_emerald.lists(mine, (DATA / "play_rules/upc_randomizer_abilities.h").read_text()), graft_emerald.tables(mine)) if own else ("", "")
    objs = compile_rules(tree, work, "\n".join(header) + "\n", CAPS, given, v, *more)
    (work / "stubs.s").write_text("\n".join(patch.asm) + "\n")
    _run(["arm-none-eabi-as", "-mcpu=arm7tdmi", "-mthumb-interwork", "-o", str(work / "stubs.o"), str(work / "stubs.s")], work, "Writing the hooks")
    objs.append(work / "stubs.o")

    commands, specials = names.at("gScriptCmdTable"), names.at("gSpecials")
    if not commands or not specials:
        raise GraftError("its table of script commands could not be found")
    table = commands - ROM
    was = {op: struct.unpack_from("<I", rom, table + 4 * op)[0] for op in COMMANDS}
    for op, n in COMMAND_NAMES.items():
        if (names.at(n) or 0) != was[op] & ~(MIRROR | 1):
            raise GraftError(f"its script command {op:#x} is not the engine's {n}")
    own = {"Orig_checkfieldmove": was[0x7C], "gLeveledUpInBattle": names.at("gLeveledUpInBattle") or OLD_RESULT}
    own |= {f"Orig_{n}": names.at(n) | 1 for n in SPECIALS if names.at(n)}
    defined = {p[2] for p in _nm(objs, "-g", "--defined-only") if len(p) == 3}
    lines, lost = [], []
    for n in sorted({p[1] for p in _nm(objs, "-g") if len(p) == 2 and p[0] == "U"} - defined - set(LIBGCC)):
        a = own.get(n) or names.at(n)
        if a is None:
            lost.append(n)
        else:
            lines.append(f"{n} = 0x{a | (1 if names.table.get(n, (0, 0, ''))[2] == 'FUNC' else 0):08x};")
    roots = [f"In_{n}" for n in (*patch.entry, *patch.told)] + list(COMMANDS.values()) + list(SPECIALS.values())
    lib = subprocess.run(["arm-none-eabi-gcc", "-mthumb", "-mthumb-interwork", "-print-libgcc-file-name"], capture_output=True, text=True).stdout.strip()

    def link(at: int) -> bytes:
        (work / "g.ld").write_text("ENTRY(In_CB2_NewGame)\n" + "\n".join(lines) + f"""
SECTIONS {{ . = 0x{at:08x}; .text : {{ KEEP(*(.stubs)) *(.text*) *(.rodata*) }}
 .data : {{ *(.data*) }}
 . = 0x{ram + 0x100:08x}; .bss (NOLOAD) : {{ *(.bss*) *(ewram_data*) *(.sbss*) *(COMMON) }}
 ASSERT(. < 0x{ram + 0x7F0:08x}, "too much RAM")
 /DISCARD/ : {{ *(.ARM*) *(.comment) *(.eh_frame) }} }}""")
        _run(["arm-none-eabi-ld", "--gc-sections", "--no-warn-mismatch", *sum((["-u", r] for r in roots), []), "-T", str(work / "g.ld"), "-o", str(work / "graft.elf"), *map(str, objs), lib], work,
             "Linking the rules" + (f" (not found in the game: {', '.join(lost)})" if lost else ""))
        _run(["arm-none-eabi-objcopy", "-O", "binary", "-j", ".text", "-j", ".data", str(work / "graft.elf"), str(work / "graft.bin")], work, "Linking the rules")
        return (work / "graft.bin").read_bytes()

    code = link(ROM + 0x1F00000)
    at = empty(rom, len(code) + 0x100)
    if at is None:
        raise GraftError(f"there is no room in its ROM for the {len(code) // 1024 + 1} KB of the rules")
    code = link(at)
    o = at - ROM
    if o + len(code) > len(patch.rom):
        patch.rom += b"\xff" * ((o + len(code) + 0xFFFF & ~0xFFFF) - len(patch.rom))
    assert set(patch.rom[o:o + len(code)]) == {255}
    patch.rom[o:o + len(code)] = code
    sym = {p[2]: int(p[0], 16) for p in _nm([work / "graft.elf"]) if len(p) == 3}
    patch.write(sym)
    for op, n in COMMANDS.items():                     # one that says what it does to a script says so by its address
        struct.pack_into("<I", patch.rom, table + 4 * op, sym[n] | 1 | (was[op] & MIRROR if op == 0x7C else 0))
    replaced = 0
    new = {names.at(n): sym[to] for n, to in SPECIALS.items()}
    for q in range(specials - ROM, specials - ROM + 4 * 2000, 4):
        x = struct.unpack_from("<I", rom, q)[0]
        if x >> 24 not in (8, 9, 10, 11):
            break
        if new.get(x & ~(MIRROR | 1)):
            struct.pack_into("<I", patch.rom, q, new[x & ~(MIRROR | 1)] | 1)
            replaced += 1
    fix_checksum(patch.rom)
    say(f"[4/4] {len(code) // 1024 + 1} KB of rules at {at:#x}, {len(patch.entry)} routines hooked")
    return bytes(patch.rom), {"version": name, "at": at, "size": len(code), "hooks": sorted([*patch.entry, *patch.told]), "missing": missing, "off": sorted(x[1] for x in off), "gifts": len(given),
                              "same": names.same, "routines": names.all, "specials": replaced, "symbols": sym,
                              "asked": {x.split(" = ")[0] for x in lines} | set(patch.entry) | set(patch.told) | set(COMMAND_NAMES.values()) | set(SPECIALS) | {"gScriptCmdTable", "gSpecials"}}


def fix_checksum(rom: bytearray) -> None:
    rom[0xBD] = -(sum(rom[0xA0:0xBD]) + 0x19) & 0xFF
