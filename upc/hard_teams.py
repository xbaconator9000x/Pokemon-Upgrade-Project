"""The teams of the generated Hard mode (docs/difficulty/TEAMS.md has the rules and where they come from).

First who the trainer is, then what the team wants to do, then what each Pokemon does for it:

  1. identity: the types and species lines the trainer uses, the moves the hack's author chose, the ace. Nothing below may break it
  2. plan: rain, sun, sand, snow, trick room, hazards, offence, stall or balance, whichever the team is already closest to
  3. members: a boss's second Pokemon of a line makes way or grows up; then a boss's team, and to a lesser degree a strong trainer's, is
     filled up with Pokemon that fit the identity, live around the trainer or where the player has been, are of no line the team has, and
     mend what the team is weak to
  4. sets: moves the author chose stay (filler such as Growl makes way on a boss); a Pokemon with only its level-up moves gets a set for
     its role, from competitive role sets it can legally learn by now, else built from its own moves
  5. nature, EVs, ability and held item follow the set
  6. lint: the same rules again as checks on the finished team

A hack's file in upc/data/hard_curated has teams written by hand (upc.hard_curated); those replace steps 1 to 3.

Every choice is seeded by the trainer, so the same tree always gives the same teams."""

from __future__ import annotations

import itertools
import json
import random
import re
import zlib
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from . import hard_moves as hm
from . import hard_places as hp
from .hard_moves import PHYSICAL, SPECIAL, STATUS

STATS = ("HP", "Atk", "Def", "SpA", "SpD", "Spe")
META = Path(__file__).parent / "data" / "meta_sets.json"

SETUP_P = {f"MOVE_{m}" for m in hm.PHYSICAL_SETUP + ("BELLY_DRUM", "VICTORY_DANCE")}
SETUP_S = {f"MOVE_{m}" for m in hm.SPECIAL_SETUP + ("TAKE_HEART",)}
SETUP_ANY = {"MOVE_SHELL_SMASH", "MOVE_GROWTH", "MOVE_WORK_UP", "MOVE_AGILITY", "MOVE_ROCK_POLISH", "MOVE_AUTOTOMIZE", "MOVE_CLANGOROUS_SOUL", "MOVE_NO_RETREAT"}
SETUP = SETUP_P | SETUP_S | SETUP_ANY
RECOVER = {f"MOVE_{m}" for m in hm.RECOVERY + ("SHORE_UP", "STRENGTH_SAP", "WISH", "HEAL_ORDER", "LIFE_DEW")}
HAZARDS = {"MOVE_STEALTH_ROCK", "MOVE_SPIKES", "MOVE_TOXIC_SPIKES", "MOVE_STICKY_WEB"}
SLEEP = {"MOVE_SPORE", "MOVE_SLEEP_POWDER", "MOVE_HYPNOSIS", "MOVE_LOVELY_KISS", "MOVE_YAWN", "MOVE_SING"}
AILMENT = {"MOVE_THUNDER_WAVE", "MOVE_WILL_O_WISP", "MOVE_TOXIC", "MOVE_GLARE", "MOVE_LEECH_SEED", "MOVE_STUN_SPORE", "MOVE_CONFUSE_RAY", "MOVE_POISON_POWDER"}
SCREENS = {"MOVE_REFLECT", "MOVE_LIGHT_SCREEN", "MOVE_AURORA_VEIL"}
PHAZE = {"MOVE_ROAR", "MOVE_WHIRLWIND", "MOVE_HAZE"}
SUPPORT = SLEEP | AILMENT | SCREENS | PHAZE | {"MOVE_TAUNT", "MOVE_ENCORE", "MOVE_HEAL_BELL", "MOVE_AROMATHERAPY", "MOVE_DEFOG", "MOVE_DESTINY_BOND",
                                              "MOVE_PARTING_SHOT", "MOVE_PAIN_SPLIT", "MOVE_SUBSTITUTE", "MOVE_PROTECT", "MOVE_MEMENTO", "MOVE_TAILWIND"}
STALLING = {"MOVE_MINIMIZE", "MOVE_DOUBLE_TEAM"}
KNOWN_STATUS = SETUP | RECOVER | HAZARDS | SUPPORT | {"MOVE_REST", "MOVE_SLEEP_TALK", "MOVE_BATON_PASS", "MOVE_TRICK_ROOM", "MOVE_RAIN_DANCE", "MOVE_SUNNY_DAY",
                                                      "MOVE_SANDSTORM", "MOVE_HAIL", "MOVE_SNOWSCAPE"} | STALLING
# status moves that waste a boss's turn
FILLER = {f"MOVE_{m}" for m in ("GROWL TAIL_WHIP LEER HARDEN WITHDRAW DEFENSE_CURL STRING_SHOT SPLASH FORESIGHT ODOR_SLEUTH MUD_SPORT WATER_SPORT TELEPORT "
                                "SUPERSONIC SAND_ATTACK SMOKESCREEN KINESIS FLASH SHARPEN MEDITATE FOCUS_ENERGY MIST SAFEGUARD CAMOUFLAGE CONVERSION CHARM "
                                "FEATHER_DANCE SCARY_FACE COTTON_SPORE SWEET_SCENT TICKLE HELPING_HAND GRUDGE SPITE CHARGE FAKE_TEARS METAL_SOUND SCREECH "
                                "PLAY_NICE BABY_DOLL_EYES NOBLE_ROAR CONFIDE SKETCH MIMIC").split()}
NO_ITEM = {"MOVE_THIEF", "MOVE_COVET", "MOVE_ACROBATICS"}
COMMON = {f"MOVE_{m}" for m in ("THUNDERBOLT ICE_BEAM EARTHQUAKE FLAMETHROWER SURF PSYCHIC SHADOW_BALL ROCK_SLIDE STONE_EDGE KNOCK_OFF BRICK_BREAK "
                                "SCALD U_TURN ENERGY_BALL SLUDGE_BOMB DAZZLING_GLEAM ICE_PUNCH FACADE RETURN BODY_SLAM").split()}
CLUB = {"SPECIES_MAROWAK", "SPECIES_MAROWAK_ALOLA"}
LOCKED = {f"MOVE_{m}" for m in ("THRASH", "OUTRAGE", "PETAL_DANCE", "RAGING_FURY", "UPROAR", "ROLLOUT", "ICE_BALL")}
STARTERS = {f"SPECIES_{m}" for m in ("BULBASAUR CHARMANDER SQUIRTLE CHIKORITA CYNDAQUIL TOTODILE TREECKO TORCHIC MUDKIP TURTWIG CHIMCHAR PIPLUP SNIVY TEPIG OSHAWOTT "
                                  "CHESPIN FENNEKIN FROAKIE ROWLET LITTEN POPPLIO GROOKEY SCORBUNNY SOBBLE SPRIGATITO FUECOCO QUAXLY").split()}
LIGHT_BALL = {"SPECIES_PICHU", "SPECIES_PIKACHU", "SPECIES_RAICHU"}
TRAPS = {"ABILITY_ARENA_TRAP", "ABILITY_SHADOW_TAG", "ABILITY_MAGNET_PULL"}
WEATHER = {
    "rain": {"move": ("MOVE_RAIN_DANCE",), "sets": {"ABILITY_DRIZZLE"}, "likes": {"ABILITY_SWIFT_SWIM", "ABILITY_RAIN_DISH", "ABILITY_HYDRATION", "ABILITY_DRY_SKIN"},
             "types": {"WATER"}, "rock": "ITEM_DAMP_ROCK"},
    "sun": {"move": ("MOVE_SUNNY_DAY",), "sets": {"ABILITY_DROUGHT"}, "likes": {"ABILITY_CHLOROPHYLL", "ABILITY_SOLAR_POWER", "ABILITY_LEAF_GUARD", "ABILITY_FLOWER_GIFT", "ABILITY_PROTOSYNTHESIS"},
            "types": {"FIRE"}, "rock": "ITEM_HEAT_ROCK"},
    "sand": {"move": ("MOVE_SANDSTORM",), "sets": {"ABILITY_SAND_STREAM"}, "likes": {"ABILITY_SAND_RUSH", "ABILITY_SAND_FORCE", "ABILITY_SAND_VEIL"},
             "types": {"ROCK"}, "rock": "ITEM_SMOOTH_ROCK"},
    "snow": {"move": ("MOVE_SNOWSCAPE", "MOVE_HAIL"), "sets": {"ABILITY_SNOW_WARNING"}, "likes": {"ABILITY_SLUSH_RUSH", "ABILITY_ICE_BODY", "ABILITY_SNOW_CLOAK"},
             "types": {"ICE"}, "rock": "ITEM_ICY_ROCK"},
}
BOOSTERS = {"NORMAL": "ITEM_SILK_SCARF", "FIRE": "ITEM_CHARCOAL", "WATER": "ITEM_MYSTIC_WATER", "ELECTRIC": "ITEM_MAGNET", "GRASS": "ITEM_MIRACLE_SEED",
            "ICE": "ITEM_NEVER_MELT_ICE", "FIGHTING": "ITEM_BLACK_BELT", "POISON": "ITEM_POISON_BARB", "GROUND": "ITEM_SOFT_SAND", "FLYING": "ITEM_SHARP_BEAK",
            "PSYCHIC": "ITEM_TWISTED_SPOON", "BUG": "ITEM_SILVER_POWDER", "ROCK": "ITEM_HARD_STONE", "GHOST": "ITEM_SPELL_TAG", "DRAGON": "ITEM_DRAGON_FANG",
            "DARK": "ITEM_BLACK_GLASSES", "STEEL": "ITEM_METAL_COAT", "FAIRY": "ITEM_FAIRY_FEATHER"}
ABSORBS = {"ABILITY_LEVITATE": "GROUND", "ABILITY_FLASH_FIRE": "FIRE", "ABILITY_WATER_ABSORB": "WATER", "ABILITY_STORM_DRAIN": "WATER", "ABILITY_VOLT_ABSORB": "ELECTRIC",
           "ABILITY_LIGHTNING_ROD": "ELECTRIC", "ABILITY_SAP_SIPPER": "GRASS", "ABILITY_MOTOR_DRIVE": "ELECTRIC", "ABILITY_DRY_SKIN": "WATER", "ABILITY_EARTH_EATER": "GROUND"}
POOR_ABILITIES = {"ABILITY_TRUANT", "ABILITY_SLOW_START", "ABILITY_DEFEATIST", "ABILITY_RUN_AWAY", "ABILITY_HONEY_GATHER", "ABILITY_BALL_FETCH", "ABILITY_KLUTZ",
                  "ABILITY_STALL", "ABILITY_LIGHT_METAL", "ABILITY_HEAVY_METAL", "ABILITY_ILLUMINATE", "ABILITY_ANTICIPATION", "ABILITY_FOREWARN", "ABILITY_FRISK",
                  "ABILITY_HEALER", "ABILITY_TELEPATHY", "ABILITY_SYMBIOSIS", "ABILITY_STENCH", "ABILITY_PICKUP"}
SLEEPER_TOTAL = 480         # a lone Pokemon this strong makes an ordinary trainer worth a real set now and then


@dataclass
class Mon:
    species: str
    level: int
    moves: list = field(default_factory=list)
    item: str | None = None
    ability: str | None = None
    head: str = ""              # its first line without the item, as the file had it
    other: list = field(default_factory=list)   # lines that are carried as they are (Ball, Shiny, Nature the author gave, ...)
    chosen: bool = False        # the author gave it moves that are not just its level-up moves
    added: bool = False
    nature: str | None = None
    evs: dict = field(default_factory=dict)
    ivs: str | None = None
    role: str = ""
    own_item: bool = False
    own_ability: bool = False
    own_nature: bool = False
    own_evs: bool = False
    fixed: bool = False         # its moves were written by hand for Hard mode


@dataclass
class Trainer:
    const: str
    head: list
    boss: bool
    early_boss: bool            # the first rival: a boss for its sets, not for levels and items
    mons: list
    klass: str = ""
    name: str = ""
    curated: bool = False


@dataclass
class World:
    """What the hack has: which species are met or used, by which class of trainer, from which level on."""
    data: hm.Data
    items: set | None
    seen: dict = field(default_factory=dict)          # SPECIES_X -> lowest level met
    by_class: dict = field(default_factory=dict)      # class -> Counter of species
    by_name: dict = field(default_factory=dict)       # (class, name) -> Counter of species
    meta: dict = field(default_factory=dict)          # SPECIES_X -> [(role, moves, abilities)]
    used: Counter = field(default_factory=Counter)    # how often a move was given, over all trainers
    places: hp.Places = field(default_factory=hp.Places)
    beside: dict = field(default_factory=dict)        # TRAINER_X -> Counter of the species the other trainers of his maps use
    reach: dict = field(default_factory=dict)         # attacking type -> (types it hurts, types that shrug it off), a bit each

    def __post_init__(self):
        kinds = all_types(self.data)
        kinds += sorted({m.type for m in self.data.moves.values()} - set(kinds))
        for a in kinds:
            x = [self.data.chart.get((a, d), 1.0) for d in kinds]
            self.reach[a] = (sum(1 << i for i, v in enumerate(x) if v > 1), sum(1 << i for i, v in enumerate(x) if v < 1))


# ----------------------------------------------------------------------------------------------------------- reading

def _plain(c: str) -> str:
    return re.sub(r"[^A-Z0-9]", "", c.split("_", 1)[1])


def load_meta(data: hm.Data) -> dict:
    """The competitive role sets, by this tree's names. A species whose types the hack changed is another Pokemon: no sets for it."""
    raw = json.loads(META.read_text())["sets"]
    moves = {_plain(m): m for m in data.moves}
    out = {}
    for c, sp in data.species.items():
        e = raw.get(_plain(c))
        if e and set(e["t"]) == set(sp.types):
            out[c] = [(role, [moves[m] for m in ms if m in moves], ["ABILITY_" + a for a in ab]) for role, ms, ab in e["s"]]
            names = {_plain(a): a for a in sp.abilities}
            out[c] = [(r, m, [names[a[8:]] for a in ab if a[8:] in names]) for r, m, ab in out[c]]
    return out


def parse(block: str, boss_classes: set, moveset_bosses: set, data: hm.Data) -> Trainer:
    from .hard_generate import move_constant, species_constant
    head, _, rest = block.partition("\n\n")
    klass = next((l[7:] for l in head.splitlines() if l.startswith("Class: ")), "")
    t = Trainer(const=head.splitlines()[0].strip("= "), head=head.splitlines(), boss=klass in boss_classes, early_boss=klass in moveset_bosses - boss_classes,
                mons=[], klass=klass, name=next((l[6:] for l in head.splitlines() if l.startswith("Name: ")), ""))
    for m in re.split(r"\n\n+", rest.strip("\n")) if rest.strip() else []:
        lines = m.splitlines()
        first, _, item = lines[0].partition(" @ ")
        mon = Mon(species=species_constant(lines[0]), level=0, head=first.strip(), item=item.strip() or None, own_item=bool(item.strip()))
        for l in lines[1:]:
            if l.startswith("Level: "):
                mon.level = int(l[7:])
            elif l.startswith("- "):
                mon.moves.append(move_constant(l))
            elif l.startswith("Ability: "):
                mon.ability, mon.own_ability = l[9:].strip(), True
            elif l.startswith("IVs: "):
                mon.ivs = l[5:]
            elif l.startswith("EVs: "):
                mon.evs, mon.own_evs = {p.split()[1]: int(p.split()[0]) for p in l[5:].split(" / ")}, True
            elif l.endswith(" Nature"):
                mon.nature, mon.own_nature = l.split()[0], True
            elif l.strip():
                mon.other.append(l)
        if mon.level:
            mon.chosen = bool(mon.moves) and not set(mon.moves) <= set(level_moves(data, mon.species, mon.level))
            t.mons.append(mon)
    t.boss = t.boss or not t.early_boss and stands_out(t)
    return t


def stands_out(t: Trainer) -> bool:
    """A major trainer by how the author built the team, whatever class it was given: the engine's cleverest AI, or a full team with moves of
    its own. Many hacks fight their champion as a plain "Trainer"."""
    if not t.mons:
        return False
    if any(l.startswith("AI:") and "Smart Trainer" in l for l in t.head):
        return True
    if re.search(r"_(LEADER|ELITE_FOUR|CHAMPION|BOSS)_", t.const + "_") and len(t.mons) > 1:
        return True
    own = sum(m.chosen for m in t.mons) / len(t.mons)
    return len(t.mons) >= 5 and own >= 0.6 or len(t.mons) >= 3 and own >= 0.6 and all(m.own_item for m in t.mons)


def level_moves(data: hm.Data, species: str, level: int) -> list:
    """The last four moves it has learnt by that level: what a trainer's Pokemon has when nobody chose its moves."""
    sp, out = data.species.get(species), []
    for lv, m in sp.level_up if sp else []:
        if lv <= level and m not in out:
            out.append(m)
    return out[-4:]


def world_of(data: hm.Data, trainers: list, items: set | None, tree: Path | None = None) -> World:
    w = World(data, items, meta=load_meta(data))
    for t in trainers:
        for m in t.mons:
            w.seen[m.species] = min(m.level, w.seen.get(m.species, 101))
            w.by_class.setdefault(t.klass, Counter())[m.species] += 1
            w.by_name.setdefault((t.klass, t.name), Counter())[m.species] += 1
    if tree:
        w.places = hp.read(tree)
        w.beside = hp.crowd(w.places, trainers)
        for x, lv in hp.lowest_levels(w.places).items():
            w.seen[x] = min(lv, w.seen.get(x, 101))
    return w


# ---------------------------------------------------------------------------------------------------------- matchups

def against(data: hm.Data, attack: str, types: tuple, ability: str | None = None) -> float:
    if ability and ABSORBS.get(ability) == attack:
        return 0.0
    x = 1.0
    for t in types:
        x *= data.chart.get((attack, t), 1.0)
    return x


def all_types(data: hm.Data) -> list:
    return sorted({a for a, _ in data.chart} | {d for _, d in data.chart})


def weak_spots(data: hm.Data, mons: list) -> Counter:
    """Attacking type -> how many of the team it hurts, less the ones that take it well."""
    out: Counter = Counter()
    for t in all_types(data):
        for m in mons:
            sp = data.species.get(m.species)
            if sp:
                x = against(data, t, sp.types, m.ability)
                out[t] += 1 if x > 1 else -1 if x < 1 else 0
    return out


# ------------------------------------------------------------------------------------------------- identity and plan

@dataclass
class Identity:
    types: dict          # type -> share of the team that has it
    theme: set           # the types an extra member has to have one of; empty: a mixed team
    lines: set           # the species lines it uses
    signature: set       # moves the author chose
    main: str = ""       # of a major trainer: the one type the team is about


def family(data: hm.Data, species: str) -> str:
    seen = set()
    while species in data.pre and species not in seen:
        seen.add(species)
        species = data.pre[species][0]
    return species


def identity(w: World, t: Trainer) -> Identity:
    data, own = w.data, Counter()
    for m in t.mons:
        sp = data.species.get(m.species)
        for ty in sp.types if sp else ():
            own[ty] += 1
    n = max(1, len(t.mons))
    types = {k: v / n for k, v in own.items()}
    theme = {k for k, v in types.items() if v >= (0.6 if n > 1 else 1)}
    if not t.boss and not t.early_boss:
        # one or two Pokemon say little about an ordinary trainer; what others of the same class use says the rest
        crowd, total = Counter(), 0
        for s, c in w.by_class.get(t.klass, {}).items():
            sp = data.species.get(s)
            total += c
            for ty in sp.types if sp else ():
                crowd[ty] += c
        shared = {k for k, v in crowd.items() if total >= 6 and v / total >= 0.3}
        theme = (theme & shared) or (theme if n > 1 else set()) or shared or theme
    if "NORMAL" in theme and len(theme) > 1 and "FLYING" in theme:
        theme.discard("NORMAL")              # birds
    if not theme and t.boss and t.name:
        # met several times, each time with other Pokemon: what he is about shows over all of them
        crowd = sum((c for (_, name), c in w.by_name.items() if name == t.name), Counter())
        votes = Counter()
        for s, c in crowd.items():
            for ty in data.species[s].types if s in data.species else ():
                votes[ty] += c
        theme = {ty for ty, v in votes.items() if v >= 0.6 * sum(crowd.values())} & set(types)
    main = ""
    if theme and (t.boss or t.early_boss):
        # Geodude and Onix are Rock and Ground alike; the first type and the rest of the gym say which one it is about
        votes = Counter()
        for m in t.mons:
            for i, ty in enumerate(data.species[m.species].types if m.species in data.species else ()):
                votes[ty] += 1 - 0.2 * i
        near = w.beside.get(t.const, Counter())
        for s, c in near.items():
            for ty in data.species[s].types if s in data.species else ():
                votes[ty] += c / max(1, sum(near.values()))
        main = max(sorted(theme), key=lambda ty: votes[ty])
    return Identity(types, theme, {family(data, m.species) for m in t.mons}, {x for m in t.mons if m.chosen for x in m.moves}, main)


def legal(w: World, m: Mon, tier: str) -> set:
    """What it can know by now: level-up moves; taught ones by trainers who would; strong ones only when the game is far enough along."""
    data, sp, cap = w.data, w.data.species.get(m.species), hm.power_cap(m.level)
    if sp is None:
        return set()
    ok = lambda x: x in data.moves and data.moves[x].power <= cap  # noqa: E731
    pool = {x for lv, x in sp.level_up if lv <= m.level and x in data.moves and (lv > 1 or ok(x))}
    if tier == "boss" and m.level >= 15:
        pool |= {x for x in sp.learnable | sp.taught if ok(x)}
    elif tier == "veteran":
        pool |= {x for x in sp.taught if ok(x)}
    if m.level < 20:
        pool -= SETUP - {x for lv, x in sp.level_up if lv <= m.level}
        pool -= SLEEP - {x for lv, x in sp.level_up if lv <= m.level}
    return pool | {x for x in m.moves if x in data.moves}


def abilities_of(w: World, m: Mon) -> tuple:
    sp = w.data.species.get(m.species)
    return (m.ability,) if m.ability else sp.abilities if sp else ()


def plan(w: World, t: Trainer, tier: str) -> str:
    """What the team is closest to already. It guides the sets; it never replaces a Pokemon."""
    data, score = w.data, Counter()
    mons = [m for m in t.mons if m.species in data.species]
    if not mons or tier != "boss":
        return "balance"
    n, moves = len(mons), {x for m in mons for x in m.moves}
    pools = [legal(w, m, tier) for m in mons]
    stats = [data.species[m.species] for m in mons]
    for name, k in WEATHER.items():
        can = any(set(k["move"]) & p for p in pools) or any(set(abilities_of(w, m)) & k["sets"] for m in mons)
        likes = sum(1 for m, s in zip(mons, stats) if set(abilities_of(w, m)) & k["likes"] or name in ("rain", "sun") and k["types"] & set(s.types))
        if can:
            score[name] = (2.5 if set(k["move"]) & moves else 0) + (3 if any(set(abilities_of(w, m)) & k["sets"] for m in mons) else 0) + (2.2 * likes / n if likes > 1 else 0)
    speed = sum(s.spe for s in stats) / n
    bulk = sum(s.hp + s.defence + s.spd for s in stats) / n
    hits = sum(max(s.atk, s.spa) for s in stats) / n
    if any("MOVE_TRICK_ROOM" in p for p in pools) and speed < 55 and n >= 2:
        score["trick room"] = 1.5 + (55 - speed) / 20 + (2 if "MOVE_TRICK_ROOM" in moves else 0)
    if any(HAZARDS & p for p in pools):
        score["hazards"] = 1.2 + (1.2 if HAZARDS & moves else 0) + 0.5 * (bulk > 250)
    score["offence"] = 1.0 + (speed - 75) / 30 + (hits - 90) / 40
    score["stall"] = 0.4 + (bulk - 255) / 35 + 0.8 * len({"MOVE_TOXIC", "MOVE_LEECH_SEED", "MOVE_PROTECT", "MOVE_MINIMIZE"} & moves)
    score["balance"] = 1.4
    return max(sorted(score), key=lambda k: score[k])


# -------------------------------------------------------------------------------------------------------- new members

def stage(w: World, species: str, level: int) -> str | None:
    """The form of this species' line a trainer has at that level, or None when it cannot be had yet."""
    data, passed = w.data, set()
    while species in data.pre and data.pre[species][1] > level and species not in passed:
        passed.add(species)
        species = data.pre[species][0]
    if species in data.pre and data.pre[species][1] == 0 and level < 28:
        return None                                    # a stone, a trade: not that early
    passed = {species}
    while True:
        up = [(lv, to) for lv, to in data.species[species].evolves if to in data.species and (to in w.seen or to in w.meta) and to not in passed]
        if not up:
            return species
        lv, to = up[zlib.crc32(species.encode()) % len(up)]
        if not (lv and lv + 2 <= level or not lv and level >= 38):
            return species
        species = to
        passed.add(to)


def wanted_size(t: Trainer, level: int) -> int:
    n = len(t.mons)
    if t.boss:
        want = 3 if level < 18 else 4 if level < 28 else 5 if level < 38 else 6
    elif t.early_boss:
        want = n + (1 if 8 < level else 0) + (1 if level >= 25 else 0)
    else:
        want = n + (0 if level < 16 else 1 if level < 40 else 2)
        want = min(want, 5) if n < 5 else want
    return min(6, max(n, want))


def grown(w: World, species: str, level: int) -> str:
    """What it has become by that level, by level alone and only into something this hack uses."""
    passed = {species}
    while True:
        up = [to for lv, to in w.data.species[species].evolves if 0 < lv <= level and to in w.seen and to not in passed]
        if not up:
            return species
        species = up[0]
        passed.add(species)


def no_twins(w: World, t: Trainer) -> list:
    """A major trainer does not bring two of a line. The last one stays, grown up when its level allows it; the others leave, and fill()
    finds something else for their places. A team that is all one line is meant to be, and
    so is one the author filled to six. Returns those that left."""
    data = w.data
    if not 2 <= len(t.mons) < 6 or not (t.boss or t.early_boss) or any(m.species not in data.species for m in t.mons):
        return []
    lines = Counter(family(data, m.species) for m in t.mons)
    if len(lines) < 2:
        return []
    stay, left, had = [], [], set()
    for m in reversed(t.mons):
        line = family(data, m.species)
        if line in had:
            left.insert(0, m)
            continue
        had.add(line)
        if lines[line] > 1 and grown(w, m.species, m.level) != m.species:
            new = grown(w, m.species, m.level)
            m.head, m.species = re.sub(r"\S+(?=\s*(?:\((?:M|F)\))?\s*$)", new, m.head) if m.species in m.head else new, new
            m.ability, m.own_ability = None, False
        stay.append(m)
    t.mons[:] = reversed(stay)
    return left


def fill(w: World, t: Trainer, who: Identity, way: str, places: int = 0) -> None:
    """More members, before the ace: of the trainer's own kind, from the hack's own world, of the strength of the rest, and best at what
    the team cannot take yet."""
    data = w.data
    mons = [m for m in t.mons if m.species in data.species]
    if len(mons) != len(t.mons) or not mons or any(re.search(r"\bYes\b", l) for l in t.head if l.startswith("Double Battle:")) and len(mons) == 1:
        return
    top = max(m.level for m in mons)
    ace = mons[-1]
    lower = sorted(m.level for m in mons)[: max(1, len(mons) - 1)]
    level = max(2, min(top - 1 if len(mons) > 1 or top > 5 else top, round(sum(lower) / len(lower)) if len(mons) > 1 else top - 2))
    average = sum(data.species[m.species].total for m in mons) / len(mons)
    strongest = max(data.species[m.species].total for m in mons)
    crowd = w.by_class.get(t.klass, Counter())
    named = w.by_name.get((t.klass, t.name), Counter())
    want = max(wanted_size(t, top), len(t.mons) + places)
    want = min(want, max(len(t.mons) + places, w.places.party.get(t.const, 6)))        # a one on one stays one
    near, beside = w.places.around(t.const), w.beside.get(t.const, Counter())
    home: dict = {}                                     # line -> steps to where it lives
    for s, d in near.items():
        if s in data.species:
            f = family(data, s)
            home[f] = min(d, home.get(f, hp.FAR))
    local = {family(data, s) for s in beside if s in data.species}
    tried, less = set(), 110
    while len(t.mons) < want:
        spots, best = weak_spots(data, t.mons), []
        have = {family(data, m.species) for m in t.mons}
        if have & STARTERS:                              # a professor gives one
            have |= STARTERS
        for s in w.seen:
            s = stage(w, s, level) if s in data.species else None
            if not s or s in tried or data.species[s].rare or family(data, s) in have or not data.species[s].level_up:
                continue
            sp = data.species[s]
            if who.theme and not who.theme & set(sp.types) or sp.total > max(strongest, average + 60) or sp.total < average - less:
                continue
            if max(sp.atk, sp.spa) < 40 or w.seen.get(s, 101) > level + 12 and s not in named:
                continue
            line = family(data, s)
            score = 1.1 * (1 - home[line] / hp.FAR) if line in home else 0.0
            score += 0.5 * (line in local)
            if who.main and who.main not in sp.types:   # Numel is no Pokemon for Brock: only when there is nobody else
                score -= 100
            if level < 20 and not any(usable(data, x, way) and data.moves[x].type in sp.types for x in legal(w, Mon(s, level), "boss")):
                score -= 2.0                            # too young to have an attack of its own type
            if s in CLUB and (not w.items or "ITEM_THICK_CLUB" in w.items):
                score += 0.6
            score += 1.2 * (named[s] > 0) + 0.9 * min(1.0, crowd[s] / 3) + 0.4 * len(set(sp.types) & who.theme) + max(-0.3 if level < 20 else -1.0, min(0.5, (sp.total - average) / 150))
            for ty, k in spots.items():
                x = against(data, ty, sp.types)
                if k > 0:
                    score += 0.35 * k * (1 if x < 1 else -0.8 if x > 1 else 0) / len(t.mons)
            hits = {d for (a, d), x in data.chart.items() if a in sp.types and x > 1}
            score += 0.12 * len([ty for ty, k in spots.items() if k > 0 and ty in hits])
            if way in WEATHER and set(sp.abilities) & (WEATHER[way]["likes"] | WEATHER[way]["sets"]):
                score += 1.0
            if way == "trick room":
                score += (60 - sp.spe) / 60
            if s in w.meta:
                score += 0.25
            # the same trainer met again leans to the same line; two trainers of a kind do not
            score += 0.5 * (zlib.crc32(f"{t.klass}{t.name}{family(data, s)}".encode()) % 1000) / 1000
            best.append((round(score, 4), s))
        if not best and less == 110:                    # early on nobody else is as strong as a gift from a stone
            less = 200
            continue
        if not best:
            return
        s = max(best)[1]
        tried.add(s)
        t.mons.insert(len(t.mons) - 1, Mon(species=s, level=level, head=s, added=True, other=[l for l in ace.other if l.startswith("Ball:")]))


# --------------------------------------------------------------------------------------------------------------- sets

def usable(data: hm.Data, x: str, way: str) -> bool:
    mv = data.moves[x]
    if mv.effect == "SOLAR_BEAM":
        return way == "sun"
    return hm._usable(mv) and mv.effect not in ("TERA_BLAST", "TERA_STARSTORM", "POWER_BASED_ON_USER_HP", "FLAIL", "ENDEAVOR", "PSYWAVE")


def _strength(sp: hm.Species, mv: hm.Move, lean: str | None) -> float:
    s = hm._score(sp, mv) * (0.8 if mv.recoil else 1.0) * (0.9 if mv.accuracy and mv.accuracy < 85 else 1.0)
    s *= 0.6 if mv.effect in ("DOUBLE_POWER_ON_ARG_STATUS", "BRINE", "PAYBACK", "ASSURANCE", "ROUND", "RETALIATE", "LASH_OUT") else 1.0
    return s * (0.35 if lean and mv.category != lean else 1.0)


def lean_of(m: Mon, sp: hm.Species) -> str | None:
    """The side it attacks from, or None when both will do. Pikachu's line is special, for the Light Ball."""
    if m.species in LIGHT_BALL:
        return SPECIAL
    return PHYSICAL if sp.atk > sp.spa * 1.18 else SPECIAL if sp.spa > sp.atk * 1.18 else None


def _pool(w: World, sp: hm.Species, known: set, way: str, lean: str | None, role_moves: list | None, extra: set) -> tuple[list, dict]:
    """The moves worth looking at (a dozen at most) and what its attacks are worth, best = 1."""
    data = w.data
    worth = {x: _strength(sp, data.moves[x], lean) for x in known if usable(data, x, way)}
    if lean and len({data.moves[x].type for x in worth if data.moves[x].category == lean}) >= 3:
        worth = {x: v for x, v in worth.items() if data.moves[x].category == lean}        # never with its weak side while the strong one has enough
    best = max(worth.values(), default=1) or 1
    worth = {x: v / best for x, v in worth.items()}
    pool = {x for x in role_moves or () if x in known and (x in worth or data.moves[x].category == STATUS)}
    by_type: dict = {}
    for x, v in sorted(worth.items(), key=lambda p: (-p[1], p[0])):
        by_type.setdefault(data.moves[x].type, []).append(x)
    ranked = sorted(by_type.items(), key=lambda p: (p[0] not in sp.types, -worth[p[1][0]]))
    if len([x for x in pool if x in worth]) < 3:
        for ty, xs in ranked[:5]:
            pool.update(xs[:2] if ty in sp.types else xs[:1])
    quick = [x for x in worth if data.moves[x].priority > 0 and data.moves[x].type in sp.types]
    pool.update(sorted(quick)[:1])
    pool |= extra & known
    if not role_moves:
        for group in (SETUP_P if sp.atk >= sp.spa else SETUP_S, RECOVER, SLEEP | AILMENT):
            pool.update(sorted(known & group, key=lambda x: (zlib.crc32(x.encode()), x))[:2])
    keep = sorted(pool, key=lambda x: (x not in extra, x not in (role_moves or ()), -worth.get(x, 0.5), x))[:11]
    return keep, worth


def rate(w: World, sp: hm.Species, moves: tuple, worth: dict, role: str, way: str, need: dict, team: Counter, foes: dict, tier: str) -> float:
    """How good four moves are together, for this role on this team."""
    data, total = w.data, 0.0
    hits = [x for x in moves if x in worth]
    if not hits:
        return -9
    seen: dict = {}
    for x in sorted(hits, key=lambda x: -worth[x]):
        ty = data.moves[x].type
        if ty in seen and not data.moves[x].priority > 0:
            total -= 1.2
        total += worth[x] * (1.3 if ty in sp.types else 0.8) * (0.4 if ty in seen else 1)
        seen[ty] = True
    # what it can hit: every type it hurts, and above all what walls its own
    strong, walls, walls_own = 0, -1, -1
    for t in seen:
        a, b = foes[t]
        strong, walls = strong | a, walls & b
        if t in sp.types:
            walls_own &= b
    total += 0.05 * strong.bit_count() - 0.09 * walls.bit_count() + (0.12 * (walls_own & strong).bit_count() if walls_own != -1 else 0)
    cats = Counter(data.moves[x].category for x in hits)
    side = PHYSICAL if cats[PHYSICAL] > cats[SPECIAL] else SPECIAL if cats[SPECIAL] > cats[PHYSICAL] else None
    total -= 0.4 * min(cats[PHYSICAL], cats[SPECIAL])                   # one side is trained, the other is not
    ups = [x for x in moves if x in SETUP]
    if ups:
        fits = len(ups) == 1 and len(hits) >= 2 and (ups[0] in SETUP_ANY or side == (PHYSICAL if ups[0] in SETUP_P else SPECIAL))
        good = {"setup": 1.6, "bulkysetup": 1.5, "attacker": 0.7, "breaker": 0.7, "bulky": 0.4}.get(role, 0)
        total += good if fits and max(sp.atk, sp.spa) >= 60 else -4
        if "MOVE_CURSE" in ups and "GHOST" in sp.types:
            total -= 4
    want = {"attacker": 4, "breaker": 4, "setup": 3, "bulkysetup": 2, "bulky": 3, "support": 2, "faststatus": 2, "stall": 1}.get(role, 3)
    total -= 0.45 * abs(len(hits) - want)
    total -= 1.5 * max(0, sum(x in LOCKED for x in moves) - 1)
    status = [x for x in moves if data.moves[x].category == STATUS]
    heals = [x for x in moves if x in RECOVER or x == "MOVE_REST"]
    if heals:
        total += {"bulky": 0.7, "support": 0.9, "stall": 1.1, "bulkysetup": 0.8}.get(role, 0.1) if len(heals) == 1 else -1.5
    lay = [x for x in moves if x in HAZARDS]
    if lay:
        total += 1.1 if need.get("hazards") and len(lay) == 1 else -1.2
    harm = [x for x in moves if x in SLEEP | AILMENT]
    if harm:
        total += {"support": 0.8, "stall": 0.9, "faststatus": 0.9, "bulky": 0.5}.get(role, 0.2) if len(harm) == 1 else -0.3
        total += 0.3 * ("MOVE_TOXIC" in harm and (way == "stall" or "POISON" in sp.types))
    if way in WEATHER and set(WEATHER[way]["move"]) & set(moves):
        total += 1.8 if need.get("weather") else -2
    elif any(set(k["move"]) & set(moves) for k in WEATHER.values()):
        total -= 2
    if "MOVE_TRICK_ROOM" in moves:
        total += 1.8 if way == "trick room" and need.get("room") else -2
    for x in status:
        if x not in KNOWN_STATUS:
            total -= 1.0
        if x in STALLING:
            total += 0.6 if role == "stall" and tier == "boss" else -1.5
        if x == "MOVE_SLEEP_TALK" and "MOVE_REST" not in moves or x == "MOVE_BATON_PASS" and not ups or x in ("MOVE_PROTECT", "MOVE_SUBSTITUTE") and role not in ("stall", "setup"):
            total -= 0.8
    for x in moves:
        total -= 0.35 * team[sp.types, sp.total, x]                     # a second one of the same species does something else
        total -= 0.3 * team[x] * (x not in own_type(data, sp, x)) + (min(0.3, w.used[x] / 400) if x in COMMON else 0)
    return total


def own_type(data: hm.Data, sp: hm.Species, x: str) -> tuple:
    return (x,) if data.moves[x].type in sp.types and data.moves[x].category != STATUS else ()


def keepers(w: World, sp: hm.Species, m: Mon, known: set, way: str, tier: str) -> list:
    """The moves the author chose that stay. An ordinary trainer keeps all of them. A boss gives up filler and an attack that the same
    Pokemon has a much better one of, but never everything."""
    if tier != "boss":
        return [x for x in m.moves if x in w.data.moves]
    data, out = w.data, []
    worth = {x: _strength(sp, data.moves[x], SPECIAL if m.species in LIGHT_BALL else None) for x in known if usable(data, x, way)}
    best = max(worth.values(), default=1) or 1
    for x in m.moves:
        mv = data.moves.get(x)
        if mv is None or x in FILLER or mv.category != STATUS and (mv.power > 1 or mv.effect == "OHKO") and not usable(data, x, way) and mv.effect not in ("SUCKER_PUNCH", "FUTURE_SIGHT", "FIRST_TURN_ONLY"):
            continue
        if x in worth and mv.priority <= 0 and mv.effect == "HIT":
            rival = max((v for y, v in worth.items() if data.moves[y].type == mv.type), default=0)
            if worth[x] < 0.6 * rival or worth[x] < 0.3 * best and mv.type not in sp.types:
                continue
        out.append(x)
    same: dict = {}                                                   # Fire Blast, Flamethrower and Fire Punch are one move too many, twice
    for x in sorted((x for x in out if x in worth and data.moves[x].priority <= 0), key=lambda x: -worth[x]):
        same.setdefault(data.moves[x].type, []).append(x)
    out = [x for x in out if not any(x in xs[1:] for xs in same.values()) or data.moves[x].effect != "HIT"]
    held = sorted((x for x in out if x in LOCKED), key=lambda x: -worth.get(x, 0))
    out = [x for x in out if x not in held[1:]]                       # one rampage is enough
    return out or m.moves[-1:]


def choose_set(w: World, m: Mon, tier: str, way: str, need: dict, team: Counter, rng: random.Random) -> None:
    data, sp = w.data, w.data.species.get(m.species)
    if sp is None or not sp.level_up or tier == "basic" and m.moves:
        return
    if m.fixed:
        m.role = guess_role(sp, m.moves, data)
        return
    known = legal(w, m, tier)
    known -= {x for x in known if data.moves[x].effect in ("TRANSFORM",)} if len(known) > 4 else set()
    if tier == "basic":
        return
    if m.chosen and tier != "boss" and len(m.moves) >= 4:
        m.role = guess_role(sp, m.moves, data)
        return
    fixed = keepers(w, sp, m, known, way, tier) if m.chosen else []
    if len(fixed) >= 4:
        m.moves, m.role = fixed[:4], guess_role(sp, fixed, data)
        return
    lean = lean_of(m, sp)
    foes = w.reach
    ideas = [(r, ms, ab) for r, ms, ab in w.meta.get(m.species, []) if len([x for x in ms if x in known]) >= 3 and any(x in known and usable(data, x, way) for x in ms)]
    if not ideas:
        for up, _ in _later(data, m.species):         # not grown up yet: what the grown one does, as far as it can
            ideas += [(r, ms, []) for r, ms, _ in w.meta.get(up, []) if len([x for x in ms if x in known]) >= 3]
    if tier != "boss":
        ideas = ideas[:3]
    ideas.append((guess_role(sp, [], data), None, []))
    extra = set()
    if need.get("weather") and way in WEATHER:
        extra |= set(WEATHER[way]["move"])
    if need.get("room"):
        extra.add("MOVE_TRICK_ROOM")
    if need.get("hazards"):
        extra |= HAZARDS
    best = None
    for role, ms, ab in ideas:
        pool, worth = _pool(w, sp, known, way, lean, ms, extra)
        rest = [x for x in pool if x not in fixed]
        fit = {"offence": {"attacker": 0.3, "setup": 0.35, "breaker": 0.2}, "stall": {"stall": 0.5, "support": 0.4, "bulky": 0.2},
               "trick room": {"breaker": 0.3, "bulky": 0.2}, "hazards": {"support": 0.25, "bulky": 0.1, "setup": 0.1}}.get(way, {}).get(role, 0)
        for pick in itertools.combinations(rest, max(0, min(4 - len(fixed), len(rest)))):
            four = tuple(fixed) + pick
            s = rate(w, sp, four, worth, role, way, need, team, foes, tier) + fit + (0.35 if ms else 0) + 0.12 * rng.random()
            if best is None or s > best[0]:
                best = (s, four, role, ab, worth)
    if best is None or best[0] < -6:
        if not m.moves:
            m.moves = level_moves(data, m.species, m.level)
        m.role = guess_role(sp, m.moves, data)
        return
    _, four, role, ab, worth = best
    four = list(four)
    kinds = [x for x in four if x in worth and data.moves[x].priority <= 0]
    for x in sorted(kinds, key=lambda x: worth[x]):                            # a second attack of a type goes when there is anything else
        if x not in fixed and [data.moves[y].type for y in four if y in worth and data.moves[y].priority <= 0].count(data.moves[x].type) > 1:
            four.remove(x)
    for x in sorted(worth, key=lambda x: (-worth[x], x)):
        if len(four) < 4 and worth[x] >= 0.3 and not (x in LOCKED and LOCKED & set(four)) and not (SETUP & set(four) and data.moves[x].category != max(_sides(data, four) or {None: 0}, key=_sides(data, four).get, default=None)) and all(data.moves[y].type != data.moves[x].type for y in four if y in worth):
            four.append(x)
    for x in reversed([x for lv, x in sp.level_up if lv <= m.level]):          # still room: the newest things it learnt
        if len(four) < 4 and x in data.moves and x not in four and x not in FILLER and (x in worth and all(data.moves[y].type != data.moves[x].type for y in four) or x in SUPPORT):
            four.append(x)
    for x in reversed(level_moves(data, m.species, m.level)):                  # a young Pokemon has little to choose from
        if len(four) < min(4, 3 if m.level >= 20 else 4) and x not in four and x in data.moves:
            if m.level < 20 or data.moves[x].category == STATUS or all(data.moves[y].type != data.moves[x].type or data.moves[y].category == STATUS for y in four):
                four.append(x)
    n = _sides(data, four)
    for x in [x for x in four if x not in fixed and (x in SETUP_P and n[SPECIAL] > n[PHYSICAL] or x in SETUP_S and n[PHYSICAL] > n[SPECIAL])]:
        four.remove(x)                                                         # what came in last turned the set round
    m.moves, m.role = sorted(four, key=lambda x: (data.moves[x].category == STATUS, -worth.get(x, 0))), role
    if not m.ability:
        m.ability = choose_ability(sp, ab, way)
    for x in four:
        team[x] += 1
        team[sp.types, sp.total, x] += 1
        w.used[x] += 1
    if way in WEATHER and set(WEATHER[way]["move"]) & set(four):
        need["weather"] = False
    if HAZARDS & set(four):
        need["hazards"] = False
    if "MOVE_TRICK_ROOM" in four:
        need["room"] = False


def _later(data: hm.Data, species: str) -> list:
    out, todo = [], [species]
    while todo and len(out) < 6:
        for lv, to in data.species[todo.pop(0)].evolves:
            if to in data.species and to not in [o for o, _ in out]:
                out.append((to, lv))
                todo.append(to)
    return list(reversed(out))


def choose_ability(sp: hm.Species, liked: list, way: str) -> str | None:
    """The weather's own first, then the one its set goes with, then any that does something. Nothing when it has only one."""
    if len(set(sp.abilities)) < 2:
        return None
    if way in WEATHER:
        for a in sp.abilities:
            if a in WEATHER[way]["sets"] or a in WEATHER[way]["likes"]:
                return a
    for a in liked:
        if a in sp.abilities and not any(a in k["sets"] for k in WEATHER.values()):
            return a
    good = [a for a in sp.abilities if a not in POOR_ABILITIES and not any(a in k["likes"] | k["sets"] for k in WEATHER.values())]
    return good[0] if good else None


def guess_role(sp: hm.Species, moves: list, data: hm.Data) -> str:
    if any(x in SETUP for x in moves):
        return "setup" if sp.spe >= 70 else "bulkysetup"
    bulk, hit = sp.hp + sp.defence + sp.spd, max(sp.atk, sp.spa)
    if hit < 70 and bulk >= 210 or hit < 0.33 * bulk and bulk >= 270:
        return "support"
    if hit >= 85 and sp.spe >= 85:
        return "attacker"
    return "breaker" if hit >= 100 else "bulky" if bulk >= 220 else "attacker"


# ------------------------------------------------------------------------------------------- nature, EVs, IVs and items

def _sides(data: hm.Data, moves: list) -> Counter:
    return Counter(data.moves[x].category for x in moves if x in data.moves and data.moves[x].category != STATUS and data.moves[x].power > 0
                   and data.moves[x].effect not in ("LEVEL_DAMAGE", "FIXED_HP_DAMAGE", "FIXED_PERCENT_DAMAGE", "BODY_PRESS", "FOUL_PLAY"))


def finish(w: World, m: Mon, tier: str, boss: bool, way: str) -> None:
    """Nature and EVs for the set. Never lowers what it uses, never trains what the nature lowers."""
    from .hard_generate import tier_iv
    data, sp = w.data, w.data.species.get(m.species)
    iv = tier_iv(m.level, boss)
    was = [int(x) for x in re.findall(r"(\d+) \w+", m.ivs or "")]
    slow = way == "trick room" and sp is not None and sp.spe < 60
    m.ivs = " / ".join(f"{0 if slow and s == 'Spe' and boss else max(iv, was[i] if i < len(was) else 0)} {s}" for i, s in enumerate(STATS))
    if sp is None or tier == "basic":
        return
    n = _sides(data, m.moves)
    physical, special = n[PHYSICAL], n[SPECIAL]
    defends = m.role in ("support", "stall") or not physical and not special
    main = "Atk" if physical > special or physical == special and sp.atk >= sp.spa else "SpA"
    fast = not slow and (sp.spe >= 80 or sp.spe >= 60 and m.role in ("attacker", "setup"))
    weaker = "Def" if sp.defence <= sp.spd else "SpD"
    spare = "SpA" if not special else "Atk" if not physical else None         # the stat it can do without
    if m.nature is None:
        table = {("Atk", "SpA"): "Adamant", ("SpA", "Atk"): "Modest", ("Spe", "SpA"): "Jolly", ("Spe", "Atk"): "Timid", ("Def", "SpA"): "Impish", ("Def", "Atk"): "Bold",
                 ("SpD", "SpA"): "Careful", ("SpD", "Atk"): "Calm", ("Atk", "Spe"): "Brave", ("SpA", "Spe"): "Quiet", ("Atk", "Def"): "Lonely", ("Atk", "SpD"): "Naughty",
                 ("SpA", "Def"): "Mild", ("SpA", "SpD"): "Rash", ("Spe", "Def"): "Hasty", ("Spe", "SpD"): "Naive", ("Def", "Spe"): "Relaxed", ("SpD", "Spe"): "Sassy", ("Def", "SpD"): "Lax", ("SpD", "Def"): "Gentle"}
        up = weaker if defends else "Spe" if fast and max(sp.atk, sp.spa) >= 75 else main
        down = "Spe" if slow else spare or next(s for s in (("SpD", "Def") if sp.defence >= sp.spd else ("Def", "SpD")) if s != up)
        m.nature = table[up, down]
    lowered = {"Adamant": "SpA", "Modest": "Atk", "Jolly": "SpA", "Timid": "Atk", "Impish": "SpA", "Bold": "Atk", "Careful": "SpA", "Calm": "Atk", "Brave": "Spe", "Quiet": "Spe",
               "Lonely": "Def", "Naughty": "SpD", "Mild": "Def", "Rash": "SpD", "Hasty": "Def", "Naive": "SpD", "Relaxed": "Spe", "Sassy": "Spe", "Lax": "SpD", "Gentle": "Def"}.get(m.nature)
    if any(m.evs.values()) or tier == "trained":
        return
    big = 128 if tier == "veteran" else 0 if m.level < 20 else 84 if m.level < 30 else 168 if m.level < 40 else 252
    if not big:
        return
    order = ["HP", weaker, "SpD" if weaker == "Def" else "Def"] if defends else [main, "Spe", "HP"] if fast else ["HP", main, weaker]
    order = [s for s in order + ["HP", "Def", "SpD", "Spe"] if s != lowered]
    order = list(dict.fromkeys(order))
    m.evs = {order[0]: big, order[1]: big}
    if big == 252:
        m.evs[order[2]] = 6


def choose_item(w: World, m: Mon, boss: bool, way: str, taken: set, lead: bool, index: int) -> None:
    data, sp = w.data, w.data.species.get(m.species)
    if m.item or sp is None or NO_ITEM & set(m.moves):
        return
    lv, moves = m.level, set(m.moves)
    hits = [x for x in m.moves if x in data.moves and hm._usable(data.moves[x])]
    best = max(hits, key=lambda x: _strength(sp, data.moves[x], None), default=None)
    boost = BOOSTERS.get(data.moves[best].type) if best else None
    side = _sides(data, m.moves).most_common(1)
    out: list = []
    if m.species == "SPECIES_PIKACHU":
        out.append("ITEM_LIGHT_BALL")
    if m.species in ("SPECIES_CUBONE", "SPECIES_MAROWAK", "SPECIES_MAROWAK_ALOLA"):
        out.append("ITEM_THICK_CLUB")
    if "MOVE_REST" in moves and "MOVE_SLEEP_TALK" not in moves:
        out += ["ITEM_CHESTO_BERRY", "ITEM_LUM_BERRY"]
    if boss and lv >= 30:
        if way in WEATHER and (set(WEATHER[way]["move"]) & moves or m.ability in WEATHER[way]["sets"]):
            out.append(WEATHER[way]["rock"])
        if len(SCREENS & moves) > 1:
            out.append("ITEM_LIGHT_CLAY")
        if any(lvl >= 0 for lvl, to in sp.evolves if to in data.species) and sp.hp + sp.defence + sp.spd >= 180:
            out.append("ITEM_EVIOLITE")
        frail = sp.hp + sp.defence + sp.spd < 215
        if lead and (HAZARDS & moves or frail):
            out.append("ITEM_FOCUS_SASH")
        if lv >= 42 and len(hits) == 4 and len(m.moves) == 4 and side and not any(i.startswith("ITEM_CHOICE") for i in taken):
            out.append("ITEM_CHOICE_SCARF" if 70 <= sp.spe <= 100 else "ITEM_CHOICE_BAND" if side[0][0] == PHYSICAL else "ITEM_CHOICE_SPECS")
        if SETUP & moves:
            out += ["ITEM_LUM_BERRY", "ITEM_SITRUS_BERRY"] if frail else ["ITEM_LEFTOVERS", "ITEM_LUM_BERRY"]
        if m.role in ("support", "stall", "bulky", "bulkysetup"):
            out += (["ITEM_BLACK_SLUDGE"] if "POISON" in sp.types else []) + ["ITEM_LEFTOVERS", "ITEM_ROCKY_HELMET"] + (["ITEM_ASSAULT_VEST"] if len(hits) == len(m.moves) else [])
        if lv >= 42 and m.role in ("attacker", "breaker", "setup"):
            out += ["ITEM_LIFE_ORB", "ITEM_EXPERT_BELT"]
        out += [boost] * bool(boost) + ["ITEM_SITRUS_BERRY", "ITEM_LUM_BERRY", "ITEM_SHELL_BELL", "ITEM_SCOPE_LENS", "ITEM_FOCUS_BAND", "ITEM_QUICK_CLAW"]
    elif lv >= 30:
        out += [boost] * bool(boost and index % 2 == 0) + ["ITEM_SITRUS_BERRY"] + [boost] * bool(boost) + ["ITEM_ORAN_BERRY"]
    elif lv >= 15:
        out += (["ITEM_SITRUS_BERRY"] + [boost] * bool(boost) if boss else ["ITEM_SITRUS_BERRY"] * (lv >= 22)) + ["ITEM_ORAN_BERRY"]
    else:
        out.append("ITEM_ORAN_BERRY")
    for i in out:
        if i not in taken and (not w.items or i in w.items):
            m.item = i
            taken.add(i)
            return


# -------------------------------------------------------------------------------------------------------- putting together

def order_lead(t: Trainer) -> None:
    """Whoever lays hazards, brings the weather or the trick room goes first; the ace stays last; the author's order otherwise stands."""
    first = next((i for i, m in enumerate(t.mons[:-1]) if m.added and (HAZARDS | {"MOVE_TRICK_ROOM"} | {x for k in WEATHER.values() for x in k["move"]}) & set(m.moves)), None)
    if first:
        t.mons.insert(0, t.mons.pop(first))


def build(w: World, t: Trainer, members: bool = True) -> str:
    """The Hard team, in place. Returns the plan."""
    from .hard_generate import new_level
    rng = random.Random(t.const)
    top = max((m.level for m in t.mons), default=1)
    if t.curated:
        members = False
    tier = hm.tier_of(top if t.curated else new_level(top, t.boss), t.boss or t.early_boss)
    sp = w.data.species.get(t.mons[0].species) if t.mons else None
    if tier in ("trained", "veteran") and len(t.mons) == 1 and sp and sp.total >= SLEEPER_TOTAL and rng.random() < 0.35:
        tier = "boss"                          # a sleeper: one strong Pokemon, played well
    for m in t.mons:
        m.level = m.level if t.curated else new_level(m.level, t.boss)
    who, size = identity(w, t), len(t.mons)
    left = no_twins(w, t) if members else []
    way = plan(w, t, tier)
    if members:
        fill(w, t, who, way, len(left))
        while left and len(t.mons) < size:                 # nobody else would do: the twin is back
            t.mons.insert(len(t.mons) - 1, left.pop())
    if tier == "boss":
        way = plan(w, t, tier)
    sets_weather = way in WEATHER and any(set(abilities_of(w, m)) & WEATHER[way]["sets"] for m in t.mons)
    traps = any(m.ability in TRAPS for m in t.mons)
    need = {"weather": way in WEATHER and not sets_weather, "room": way == "trick room",
            "hazards": tier == "boss" and not t.curated and len(t.mons) >= 3 and top >= 14 and not traps and not any(HAZARDS & set(m.moves) for m in t.mons if m.chosen)}
    team, taken = Counter(), {m.item for m in t.mons if m.item}
    for m in t.mons:
        if m.chosen:
            team.update(m.moves)
    # the ace is served last, so the jobs (weather, hazards) go to the others
    for m in t.mons:
        choose_set(w, m, tier if not (m.added and tier == "basic") else "trained", way, need, team, rng)
    if any(HAZARDS & set(m.moves) for m in t.mons):          # what cannot leave does not walk over spikes twice
        for m in t.mons:
            if m.ability in TRAPS and not m.own_ability:
                m.ability = next((a for a in w.data.species[m.species].abilities if a not in TRAPS), None)
    if not t.curated:
        order_lead(t)
    for i, m in enumerate(t.mons):
        if not m.moves and m.added:
            m.moves = level_moves(w.data, m.species, m.level)
        finish(w, m, tier, t.boss, way)
        choose_item(w, m, t.boss, way, taken, i == 0, i)
    return way


def ai(t: Trainer) -> str:
    """Radical Red's two kinds of trainer (its engine's flags 1 and 7) in the expansion's words; see docs/difficulty/TEAMS.md."""
    moves = {x for m in t.mons for x in m.moves}
    top = max((m.level for m in t.mons), default=1)
    if t.boss or t.early_boss:
        out = ["Smart Trainer", "Prediction"] + (["Ace Pokemon"] if len(t.mons) >= 3 else [])
    else:
        out = ["Basic Trainer", "Move Omniscience", "Smart Mon Choices"] + (["Smart Switching"] if top >= 40 else [])
    return "AI: " + " / ".join(out + (["Prefer Baton Pass"] if "MOVE_BATON_PASS" in moves and SETUP & moves else []))


def battle_items(w: World, t: Trainer) -> list:
    from .hard_generate import heal_item
    lv = max((m.level for m in t.mons), default=1)
    if lv < 10:
        return []
    heal = heal_item(lv, t.boss)
    out = [heal] + (["ITEM_FULL_RESTORE" if lv >= 61 else "ITEM_HYPER_POTION" if lv >= 41 else heal] if t.boss and lv >= 16 else [])
    if lv >= 20:
        n = Counter()
        for m in t.mons:                                              # by what each one really hits with
            sp, hits = w.data.species.get(m.species), [x for x in m.moves if x in w.data.moves and hm._usable(w.data.moves[x])]
            if sp and hits:
                best = max(hits, key=lambda x: _strength(sp, w.data.moves[x], None))
                n[w.data.moves[best].category] += sp.atk if w.data.moves[best].category == PHYSICAL else sp.spa
        out += ["ITEM_FULL_HEAL", "ITEM_X_ATTACK" if n[PHYSICAL] >= n[SPECIAL] else "ITEM_X_SP_ATK"]
    return [i for i in out[:4] if not w.items or i in w.items]


def write(w: World, t: Trainer) -> str:
    head = [l for l in t.head if not l.startswith(("Items:", "AI:", "Difficulty:"))]
    at = next((i for i, l in enumerate(head) if l.startswith("Double Battle:")), len(head))
    items = battle_items(w, t)
    head[at:at] = ["Difficulty: Hard"] + (["Items: " + " / ".join(items)] if items else [])
    out = ["\n".join(head + [ai(t)])]
    for m in t.mons:
        lines = [m.head + (f" @ {m.item}" if m.item else ""), f"Level: {m.level}"]
        if m.ability:
            lines.append(f"Ability: {m.ability}")
        lines.append(f"IVs: {m.ivs}")
        if any(m.evs.values()):
            lines.append("EVs: " + " / ".join(f"{m.evs[s]} {s}" for s in STATS if m.evs.get(s)))
        if m.nature:
            lines.append(f"{m.nature} Nature")
        out.append("\n".join(lines + m.other + ["- " + x for x in m.moves]))
    return "\n\n".join(out) + "\n"


# --------------------------------------------------------------------------------------------------------------- lint

def lint(w: World, before: Trainer, t: Trainer, way: str) -> list:
    """What is wrong with a finished team. The author's own choices are not judged."""
    data, bad = w.data, []
    say = lambda m, s: bad.append(f"{t.const} {m.species if m else ''}: {s}")  # noqa: E731
    line = lambda m: family(data, m.species) if m.species in data.species else m.species  # noqa: E731
    lines = Counter(line(m) for m in t.mons)
    if not t.curated and set(map(line, before.mons)) - set(lines):
        say(None, "lost a Pokemon the hack gave it")
    if not t.curated and len(t.mons) < len(before.mons) and (t.boss or t.early_boss):
        say(None, "a place left empty")
    if not t.curated and any(m.added and lines[line(m)] > 1 for m in t.mons):
        say(None, "added a Pokemon of a line it has")
    if len(t.mons) > 6:
        say(None, "more than six")
    if not t.curated and before.mons and line(t.mons[-1]) != line(before.mons[-1]):
        say(None, "another ace")
    items = [m.item for m in t.mons if m.item and not m.own_item]
    if len(items) != len(set(items)):
        say(None, "the same held item twice")
    hazards = [x for m in t.mons if not m.chosen for x in m.moves if x in HAZARDS]
    if len(hazards) > 1:
        say(None, "hazards laid twice")
    if hazards and any(m.ability in TRAPS and not m.own_ability for m in t.mons):
        say(None, "hazards beside a trapper")
    for m in t.mons:
        sp = data.species.get(m.species)
        if sp is None:
            continue
        if not m.own_evs and (sum(m.evs.values()) > 510 or any(v > 252 for v in m.evs.values())):
            say(m, "too many EVs")
        if m.fixed:
            if not m.moves or len(m.moves) > 4 or len(set(m.moves)) != len(m.moves):
                say(m, "no moves, moves twice or more than four")
        if m.fixed or m.chosen or not m.role:
            continue
        if len(m.moves) > 4 or len(set(m.moves)) != len(m.moves):
            say(m, "moves twice or more than four")
        for x in m.moves:
            if x not in {y for _, y in sp.level_up} | sp.taught | sp.learnable:
                say(m, f"cannot learn {x}")
            if data.moves[x].category != STATUS and data.moves[x].effect in hm.BAD_EFFECTS and data.moves[x].effect not in ("SOLAR_BEAM", "FIRST_TURN_ONLY", "SUCKER_PUNCH", "STEAL_ITEM") and x not in level_moves(data, m.species, m.level):
                say(m, f"uses {x}")
        if sum(x in LOCKED for x in m.moves) > 1:
            say(m, "two moves it cannot stop")
        n = _sides(data, [x for x in m.moves if data.moves[x].power > 1])         # Mirror Coat and Counter don't go by its own stats
        ups = [x for x in m.moves if x in SETUP]
        if any(x in SETUP_P for x in ups) and n[SPECIAL] > n[PHYSICAL] or any(x in SETUP_S for x in ups) and n[PHYSICAL] > n[SPECIAL]:
            say(m, "sets up the wrong side")
        if not m.own_nature and (m.nature in ("Adamant", "Jolly", "Impish", "Careful") and n[SPECIAL] or m.nature in ("Modest", "Timid", "Bold", "Calm") and n[PHYSICAL]):
            say(m, f"{m.nature} lowers a stat it uses")
        same = Counter(data.moves[x].type for x in m.moves if data.moves[x].category != STATUS and data.moves[x].priority <= 0 and data.moves[x].power > 1)
        worth = {x: _strength(sp, data.moves[x], None) for x in legal(w, m, "boss" if t.boss else "trained") if usable(data, x, way)}
        others = [x for x, v in worth.items() if data.moves[x].type not in same and v >= 0.5 * max(worth.values()) and lean_of(m, sp) in (None, data.moves[x].category)]
        if any(v > 1 for v in same.values()) and others and m.level >= 20:              # younger ones have what they have
            say(m, "two attacks of a type")
        if (m.item or "").startswith("ITEM_CHOICE") and not m.own_item and any(data.moves[x].category == STATUS for x in m.moves):
            say(m, "a choice item with a status move")
    return bad
