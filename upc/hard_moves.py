"""Movesets, natures and EVs for generated Hard parties (phase 2 of upc.hard_generate).

Species stats, types, learnsets, move data and the type chart are read from the expansion tree being converted, so a hack
that changed them is followed. A Pokemon whose data cannot be read is left as it was.

Tiers (see tier_of):
  basic    ordinary trainers below level 25: nothing changes
  trained  ordinary trainers 25 to 39: moves from the level-up list, and a nature
  veteran  ordinary trainers 40 and up: TMs as well, and light EVs
  boss     full movesets (STAB, set-up or status, coverage), nature and EVs

Every choice is seeded by the trainer constant and the party slot, so the same tree always gives the same output."""

from __future__ import annotations

import json
import random
import re
from dataclasses import dataclass, field
from pathlib import Path

PHYSICAL, SPECIAL, STATUS = "PHYSICAL", "SPECIAL", "STATUS"

# attacks an AI trainer uses badly: charging turns, strict conditions, power that depends on something else, self KO
BAD_EFFECTS = {"TWO_TURNS_ATTACK", "SEMI_INVULNERABLE", "SOLAR_BEAM", "SKY_DROP", "FOCUS_PUNCH", "DREAM_EATER", "SNORE",
               "LAST_RESORT", "OHKO", "FUTURE_SIGHT", "BIDE", "BELCH", "SYNCHRONOISE", "STEEL_ROLLER", "POLTERGEIST",
               "FIRST_TURN_ONLY", "SUCKER_PUNCH", "UPPER_HAND", "FALSE_SWIPE", "RETURN", "FRUSTRATION", "SPIT_UP",
               "FINAL_GAMBIT", "NATURAL_GIFT", "FLING", "SHELL_TRAP", "BEAK_BLAST", "ROLLOUT", "MAX_MOVE", "PRESENT",
               "FAIL_IF_NOT_ARG_TYPE", "HIDDEN_POWER", "STORED_POWER", "STEAL_ITEM"}

PHYSICAL_SETUP = ("SWORDS_DANCE", "DRAGON_DANCE", "SHIFT_GEAR", "COIL", "BULK_UP", "HONE_CLAWS", "CURSE")
SPECIAL_SETUP = ("QUIVER_DANCE", "NASTY_PLOT", "TAIL_GLOW", "CALM_MIND")
EITHER_SETUP = ("SHELL_SMASH", "GROWTH", "WORK_UP")
STATUS_MOVES = ("SPORE", "SLEEP_POWDER", "THUNDER_WAVE", "WILL_O_WISP", "GLARE", "TOXIC", "LEECH_SEED", "YAWN",
                "STUN_SPORE", "HYPNOSIS", "LOVELY_KISS", "SING", "STEALTH_ROCK", "SPIKES", "CONFUSE_RAY", "POISON_POWDER",
                "REFLECT", "LIGHT_SCREEN", "TAUNT", "ENCORE")
# never used to fill a spare slot
NO_FILL = {"MOVE_DOUBLE_TEAM", "MOVE_MINIMIZE", "MOVE_TELEPORT", "MOVE_SPLASH", "MOVE_CELEBRATE", "MOVE_HOLD_HANDS"}
RECOVERY = ("RECOVER", "ROOST", "SOFT_BOILED", "SLACK_OFF", "MILK_DRINK", "SYNTHESIS", "MOONLIGHT", "MORNING_SUN")


@dataclass
class Species:
    hp: int
    atk: int
    defence: int
    spa: int
    spd: int
    spe: int
    types: tuple
    level_up: list = field(default_factory=list)  # (level, MOVE_X)
    taught: set = field(default_factory=set)      # TM and HM moves
    learnable: set = field(default_factory=set)   # everything it can learn at all: tutors and later games too
    abilities: tuple = ()
    evolves: list = field(default_factory=list)   # (level it evolves at, or 0 for another way, SPECIES_X)
    rare: bool = False                            # legendary, mythical and the like

    @property
    def total(self) -> int:
        return self.hp + self.atk + self.defence + self.spa + self.spd + self.spe


@dataclass
class Move:
    power: int
    type: str
    category: str
    accuracy: int
    effect: str
    priority: int = 0
    hits: int = 1
    drawback: bool = False  # recharge or self KO
    recoil: bool = False


@dataclass
class Data:
    species: dict
    moves: dict
    chart: dict  # (attacking type, defending type) -> multiplier, only where it is not 1
    pre: dict = field(default_factory=dict)  # SPECIES_X -> (what it comes from, the level it did so)


# ------------------------------------------------------------------------------------------------------------- reading

def _value(raw: str, defines: dict, depth: int = 0) -> str:
    """The newest-generation reading of a C value: macros followed, the first arm of a `?:` taken."""
    v = raw.strip().rstrip(",").strip()
    while v.startswith("(") and v.endswith(")"):
        v = v[1:-1].strip()
    if "?" in v:
        return _value(v.split("?", 1)[1].rsplit(":", 1)[0], defines, depth + 1)
    if v in defines and depth < 5:
        return _value(defines[v], defines, depth + 1)
    return v


def _field(block: str, name: str, defines: dict) -> str | None:
    m = re.search(r"^\s*\." + name + r"\s*=\s*([^\n]+?),?\s*(?://.*)?$", block, re.M)
    return _value(m[1], defines) if m else None


def _int(block: str, name: str, defines: dict, default: int | None = None) -> int | None:
    v = _field(block, name, defines)
    return int(v) if v and re.fullmatch(r"-?\d+", v) else default


def _defines(text: str) -> dict:
    out: dict = {}
    for m in re.finditer(r"^[ \t]*#define[ \t]+(\w+)[ \t]+([^\n]+?)[ \t]*(?://.*)?$", text, re.M):
        out.setdefault(m[1], m[2])  # the first definition is the newest generation's
    return out


def read_moves(text: str) -> dict:
    defines = _defines(text)
    out = {}
    for m in re.finditer(r"^    \[(MOVE_\w+)\] =\s*\{(.*?)^    \},", text, re.M | re.S):
        b = m[2]
        effect, type_, cat = _field(b, "effect", defines), _field(b, "type", defines), _field(b, "category", defines)
        if not (effect and type_ and cat):
            continue
        out[m[1]] = Move(power=_int(b, "power", defines, 0), type=type_.removeprefix("TYPE_"),
                         category=cat.removeprefix("DAMAGE_CATEGORY_"), accuracy=_int(b, "accuracy", defines, 100),
                         effect=effect.removeprefix("EFFECT_"), priority=_int(b, "priority", defines, 0),
                         hits=_int(b, "strikeCount", defines, 1) or 1,
                         drawback="MOVE_EFFECT_RECHARGE" in b or ".explosion" in b, recoil="recoilPercentage" in b)
    return out


def read_chart(text: str) -> dict:
    start = text.find("gTypeEffectivenessTable")
    if start < 0:
        return {}
    table = text[start:text.find("};", start)]
    rows = [(m[1], [c.strip() for c in m[2].split(",") if c.strip()])
            for m in re.finditer(r"\[TYPE_(\w+)\]\s*=\s*\{([^}]*)\}", table)]
    order = [name for name, _ in rows]
    defines = _defines(text[:start])
    out = {}
    for atk, cells in rows:
        for dfn, cell in zip(order, cells):
            m = re.search(r"X\((\d+(?:\.\d+)?)\)", _value(cell, defines))
            if m and float(m[1]) != 1.0:
                out[atk, dfn] = float(m[1])
    return out


def _learnset_gen(tree: Path) -> Path | None:
    folder = tree / "src/data/pokemon/level_up_learnsets"
    files = sorted(folder.glob("gen_*.h"), key=lambda p: int(p.stem.split("_")[1]))
    if not files:
        return None
    cfg = tree / "include/config/pokemon.h"
    m = re.search(r"#define P_LVL_UP_LEARNSETS\s+GEN_(\d+)", cfg.read_text()) if cfg.exists() else None
    return folder / f"gen_{m[1]}.h" if m and (folder / f"gen_{m[1]}.h").exists() else files[-1]


def _tm_moves(tree: Path) -> set:
    p = tree / "include/constants/tms_hms.h"
    return {"MOVE_" + n for n in re.findall(r"\bF\((\w+)\)", p.read_text())} if p.exists() else set()


def load(tree: Path) -> Data | None:
    """The tree's species, moves and type chart, or None when the tree does not have them."""
    tree = Path(tree)
    moves_h, types_h, gen = tree / "src/data/moves_info.h", tree / "src/data/types_info.h", _learnset_gen(tree)
    if not (moves_h.exists() and gen):
        return None
    arrays = {m[1]: [(int(a), b) for a, b in re.findall(r"LEVEL_UP_MOVE\(\s*(\d+),\s*(MOVE_\w+)\)", m[2])]
              for m in re.finditer(r"\b(s\w+LevelUpLearnset)\[\]\s*=\s*\{(.*?)\};", gen.read_text(), re.S)}
    learnables_json = tree / "src/data/pokemon/all_learnables.json"
    learnables = json.loads(learnables_json.read_text()) if learnables_json.exists() else {}
    tms = _tm_moves(tree)
    species = {}
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        defines = _defines(text)
        starts = list(re.finditer(r"^\s*\[(SPECIES_\w+)\]\s*=", text, re.M))
        for i, m in enumerate(starts):
            b = text[m.end():starts[i + 1].start() if i + 1 < len(starts) else len(text)]
            stats = [_int(b, n, defines) for n in
                     ("baseHP", "baseAttack", "baseDefense", "baseSpAttack", "baseSpDefense", "baseSpeed")]
            types = re.findall(r"TYPE_(\w+)", _field(b, "types", defines) or "")
            if None in stats or not types:
                continue  # built by a macro: leave this species alone
            lu = _field(b, "levelUpLearnset", defines)
            name = m[1].removeprefix("SPECIES_")
            species[m[1]] = Species(*stats, types=tuple(dict.fromkeys(types)), level_up=arrays.get(lu, []),
                                    taught=tms & set(learnables.get(name, [])), learnable=set(learnables.get(name, [])),
                                    abilities=tuple(a for a in re.findall(r"ABILITY_\w+", _field(b, "abilities", defines) or "") if a != "ABILITY_NONE"),
                                    evolves=[(int(lv) if kind == "LEVEL" else 0, to) for kind, lv, to in
                                             re.findall(r"\{\s*EVO_(\w+),\s*(\w+),\s*(SPECIES_\w+)", (re.search(r"\.evolutions\s*=\s*EVOLUTION\((.*?)\),\s*\n", b, re.S) or [0, ""])[1]) if lv.isdigit() or kind != "LEVEL"],
                                    rare=bool(re.search(r"\.is(?:Restricted|Sub)?Legendary\s*=|\.is(?:Mythical|UltraBeast|Paradox)\s*=", b)))
    chart = read_chart(types_h.read_text()) if types_h.exists() else {}
    pre = {to: (name, lv) for name, sp in species.items() for lv, to in sp.evolves if to in species}
    return Data(species, read_moves(moves_h.read_text()), chart, pre)


# ------------------------------------------------------------------------------------------------------------ choosing

def tier_of(level: int, boss: bool) -> str:
    if boss:
        return "boss"
    return "basic" if level < 25 else "trained" if level < 40 else "veteran"


def power_cap(level: int) -> int:
    """The strongest attack a Pokemon of this level may be taught by TM."""
    return 65 if level < 20 else 80 if level < 30 else 95 if level < 40 else 250


def _usable(mv: Move) -> bool:
    return mv.category != STATUS and mv.power > 1 and not mv.drawback and mv.effect not in BAD_EFFECTS


def _score(sp: Species, mv: Move) -> float:
    stat = sp.atk if mv.category == PHYSICAL else sp.spa
    hits = 3 if mv.effect == "MULTI_HIT" else mv.hits
    acc = (mv.accuracy or 100) / 100
    return (mv.power * hits * acc * acc * (1.5 if mv.type in sp.types else 1.0) * (stat / max(sp.atk, sp.spa, 1)) ** 2
            * (1.1 if mv.priority > 0 else 1.0))


def _pick(rng: random.Random, scored: list) -> str | None:
    """One of the moves within 10 percent of the best score."""
    if not scored:
        return None
    best = max(s for s, _ in scored)
    return rng.choice(sorted(m for s, m in scored if s >= best * 0.9))


def _utility(rng: random.Random, sp: Species, pool: set, chosen_cats: set,
             used: set) -> str | None:
    """A set-up move when the species hits hard enough to use it, otherwise a status or recovery move."""
    def have(names):
        return [f"MOVE_{n}" for n in names if f"MOVE_{n}" in pool]

    setup = []
    if sp.atk >= 75 and sp.atk >= sp.spa and PHYSICAL in chosen_cats:
        setup = have(PHYSICAL_SETUP)
        if "GHOST" in sp.types:  # Curse means something else for a Ghost
            setup = [m for m in setup if m != "MOVE_CURSE"]
    elif sp.spa >= 75 and sp.spa > sp.atk and SPECIAL in chosen_cats:
        setup = have(SPECIAL_SETUP)
    if not setup and max(sp.atk, sp.spa) >= 75:
        setup = have(EITHER_SETUP)
    # the lists are in order of preference, so choose among the first two
    if setup and rng.random() < 0.7:
        return rng.choice(setup[:2])
    status = [m for m in have(STATUS_MOVES) if m not in used]  # not the same one all through a team
    if status:
        return rng.choice(status[:2])
    if setup:
        return setup[0]
    other = have(RECOVERY) or have(STATUS_MOVES)
    return other[0] if other else None


def _coverage(rng: random.Random, data: Data, sp: Species, attacks: list, chosen: list) -> str | None:
    """The attack that adds the most types hit for super effective damage."""
    def beats(t):
        return {d for (a, d), x in data.chart.items() if a == t and x > 1}

    done = {data.moves[m].type for m in chosen if _usable(data.moves[m])}
    covered = set().union(*(beats(t) for t in done)) if done else set()
    scored = [(_score(sp, data.moves[m]) * (1 + len(beats(data.moves[m].type) - covered)), m)
              for m in attacks if m not in chosen and data.moves[m].type not in done]
    return _pick(rng, scored)


def moveset(data: Data, name: str, level: int, tier: str, current: list, rng: random.Random,
            used: set | None = None) -> list | None:
    """Up to four moves, or None to leave the Pokemon's moves as they are."""
    sp = data.species.get(name)
    if tier == "basic" or sp is None or not sp.level_up:
        return None
    if current and tier != "boss":
        return None  # the hack chose these on purpose
    # moves listed at level 0 or 1 of an evolved species come from relearning, so strong attacks wait for the level
    known = [m for lv, m in sp.level_up if lv <= level and m in data.moves
             and (lv > 1 or data.moves[m].power <= power_cap(level))]
    pool = set(known) | {m for m in current if m in data.moves}
    if tier in ("boss", "veteran") and level >= 15:
        pool |= {m for m in sp.taught if m in data.moves and data.moves[m].power <= power_cap(level)}
    attacks = sorted(m for m in pool if _usable(data.moves[m]))
    # a lopsided species does not attack with its weak side while it has anything on the strong one
    if min(sp.atk, sp.spa) < max(sp.atk, sp.spa) * 0.8:
        strong = PHYSICAL if sp.atk > sp.spa else SPECIAL
        attacks = [m for m in attacks if data.moves[m].category == strong] or attacks
    if not attacks:
        return None  # Ditto, Wobbuffet and the like
    chosen: list = []
    used = set() if used is None else used

    def score(m):  # the hack's own attacks count for more, so a leader keeps a signature move
        return _score(sp, data.moves[m]) * (1.6 if m in current else 1.0)

    def add(m):
        if m and m not in chosen and len(chosen) < 4:
            chosen.append(m)

    for t in sorted(sp.types, key=lambda t: -max((score(m) for m in attacks
                                                  if data.moves[m].type == t), default=0)):
        add(_pick(rng, [(score(m), m) for m in attacks if data.moves[m].type == t]))
    if not chosen:
        add(_pick(rng, [(score(m), m) for m in attacks]))
    if tier == "boss" or rng.random() < 0.5:
        utility = _utility(rng, sp, pool, {data.moves[m].category for m in chosen}, used)
        add(utility)
        if utility:
            used.add(utility)
    while len(chosen) < 4:
        m = _coverage(rng, data, sp, attacks, chosen)
        if not m:
            break
        add(m)
    for m in list(reversed(known)) + current:  # fill with the newest level-up moves
        if m in data.moves and m not in NO_FILL and (data.moves[m].category == STATUS or m in attacks):
            add(m)
    return chosen or None


def _role(data: Data, sp: Species, moves: list) -> str:
    cats = [data.moves[m].category for m in moves if m in data.moves and _usable(data.moves[m])]
    if max(sp.atk, sp.spa) < 70 and sp.hp + sp.defence + sp.spd >= 220:
        return "wall"
    physical, special = cats.count(PHYSICAL), cats.count(SPECIAL)
    if physical and special:
        if physical > special:
            return "physical-mixed"
        if special > physical:
            return "special-mixed"
        return "physical-mixed" if sp.atk >= sp.spa else "special-mixed"
    if cats:
        return "physical" if physical else "special"
    return "physical" if sp.atk >= sp.spa else "special"


def nature(data: Data, name: str, moves: list, rng: random.Random) -> str | None:
    """A nature that never lowers a stat the moveset relies on."""
    sp = data.species.get(name)
    if sp is None:
        return None
    role = _role(data, sp, moves)
    fast = sp.spe >= 90 or (sp.spe >= 65 and rng.random() < 0.5)
    if role == "wall":
        raise_def = sp.defence >= sp.spd
        if sp.atk >= sp.spa:
            return "Impish" if raise_def else "Careful"
        return "Bold" if raise_def else "Calm"
    if role == "physical":
        return "Jolly" if fast else "Adamant"
    if role == "special":
        return "Timid" if fast else "Modest"
    # both kinds of attack: lower a defence, never an attacking stat
    if fast:
        return "Naive" if sp.defence >= sp.spd else "Hasty"
    if role == "special-mixed":
        return "Mild" if sp.spd >= sp.defence else "Rash"
    return "Lonely" if sp.spd >= sp.defence else "Naughty"


def evs(data: Data, name: str, moves: list, level: int, tier: str) -> dict:
    """EVs by stat label; empty when the tier gives none. Never above 252 a stat or 510 in total."""
    sp = data.species.get(name)
    if sp is None or tier in ("basic", "trained"):
        return {}
    if tier == "veteran":
        big, rest = 128, 0
    else:
        big = 0 if level < 20 else 84 if level < 30 else 168 if level < 40 else 252
        rest = 4 if big == 252 else 0
    if not big:
        return {}
    role = _role(data, sp, moves)
    if role == "wall":
        main, second = "HP", "Def" if sp.defence >= sp.spd else "SpD"
        third = "SpD" if second == "Def" else "Def"
    else:
        main = "Atk" if role.startswith("physical") else "SpA"
        second = "Spe" if sp.spe >= 70 else "HP"
        third = "HP" if second == "Spe" else "SpD"
    out = {main: big, second: big}
    if rest:
        out[third] = rest
    return out
