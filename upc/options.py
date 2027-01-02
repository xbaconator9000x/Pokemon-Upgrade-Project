"""What can be chosen for an upgrade. One list for the command line (`upc options`, `upc port --option day_night=on`) and for the app (options.json).

A choice either gives `upc port` one of its arguments ("port") or sets switches of the engine's include/config ("set") once everything else is written. The first
choice of an option is what happens without it, and sets nothing. "screens" marks options that belong to the engine's own screens, which a port only has with
another look than the game's own."""
from __future__ import annotations

import re
from pathlib import Path

from . import follower_twin, trade_evos


def _o(key: str, label: str, *choices: tuple, **more) -> dict:
    return {"key": key, "label": label, "choices": [{"value": c[0], "label": c[1], "help": c[2], **({"set": c[3]} if len(c) > 3 and c[3] else {}), **({"port": c[4]} if len(c) > 4 else {})} for c in choices], **more}


def _port(key: str, label: str, *choices: tuple) -> dict:
    return _o(key, label, *[(v, l, h, None, p) for v, l, h, p in choices])


NEVER_SEEN_ALWAYS = ("NEVER", "SEEN", "ALWAYS")
# what Heart and Soul 2.0.6 sets in include/config/battle.h and the newest engine does not, without what belongs to its own story (obedience, badges)
HEART_RULES = {**{f"B_{x}": "GEN_3" for x in ("BADGE_BOOST BURN_DAMAGE CONFUSE_BERRIES_HEAL CONFUSION_SELF_DMG_CHANCE CRIT_MULTIPLIER DUSK_BALL_MODIFIER FRIEND_BALL_MODIFIER "
               "HEAVY_BALL_MODIFIER LURE_BALL_MODIFIER MULTIPLE_TARGETS_DMG NEST_BALL_MODIFIER PARALYSIS_SPEED PARALYZE_ELECTRIC QUICK_BALL_MODIFIER SAFARI_BALL_MODIFIER SLEEP_TURNS "
               "SPORT_BALL_MODIFIER TIMER_BALL_MODIFIER TOXIC_NEVER_MISS OVERWORLD_FOG TRAINER_EXP_MULTIPLIER UNEVOLVED_EXP_MULTIPLIER").split()}, "B_THUNDERSTORM_TERRAIN": "FALSE"}
SECTIONS = [
    {"key": "game", "label": "The game", "help": "Menus, stats, Hard mode and the start-up.", "options": [
        _port("look", "Look", ("auto", "The game’s own", "Keeps the game’s own menus, battle screens and wording.", {}),
              ("words", "Its words only", "Keeps the game’s wording on the new engine’s screens.", {"look": "words"}),
              ("expansion", "New engine", "Uses the new engine’s menus and wording.", {"look": "expansion"})),
        _port("modernise", "Stats", ("modern", "Modern", "Moves and Pokémon follow the newest games, except where the hack changed them.", {"modernise": True}),
              ("original", "Original", "Every stat, move and price stays as it is in the game you picked.", {"modernise": False})),
        _port("hard_generate", "Hard mode", ("off", "Off", "Trainers stay as they are.", {}),
              ("on", "On", "New games ask for a difficulty. On Hard, trainers play smarter, have stronger sets and items, and fill up their teams.", {"hard_generate": "full"}),
              ("own", "Same teams", "Like On, but no trainer gets a Pokémon the game didn’t give them.", {"hard_generate": "own"})),
        _o("play_rules", "Play rules", ("off", "Off", "The game plays by its own rules."),
           ("on", "In the game", "New games ask how you want to play, on Heart & Soul’s own screen: randomiser, Nuzlocke, level caps, challenges. SELECT in the game’s options opens it again.",
            {"@play_rules": "on"})),
        _port("keep_intro", "Start-up", ("own", "The game’s own", "Starts up like the original game.", {}),
              ("engine", "New engine", "Shows the engine makers’ splash screen first.", {"keep_intro": True})),
    ]},
    {"key": "world", "label": "The world", "help": "Day and night, followers, items and getting around.", "options": [
        _o("day_night", "Day and night", ("auto", "Auto", "The world darkens at night if your hack has a day and night. Other games stay as they were drawn."),
           ("off", "Off", "The same light all day.", {"OW_ENABLE_DNS": "FALSE"}),
           ("clock", "Real time", "Follows the real clock. Your emulator has to have its clock (RTC) turned on.", {"OW_ENABLE_DNS": "TRUE", "OW_USE_FAKE_RTC": "FALSE"}),
           ("played", "Play time", "A day goes by in 72 minutes of play. Works in any emulator.", {"OW_ENABLE_DNS": "TRUE", "OW_USE_FAKE_RTC": "TRUE"})),
        _o("followers", "Followers", ("off", "Off", "You walk alone, like in your game."),
           ("on", "On", "Your first Pokémon walks behind you. It goes back in its ball for story scenes, and while the same Pokémon is on the screen.",
            {"OW_FOLLOWERS_ENABLED": "TRUE", "OW_FOLLOWERS_SCRIPT_MOVEMENT": "FALSE"})),
        _o("place_names", "Place names", ("own", "The game’s own", "The sign that drops down when you enter a place stays as it is."),
           ("bw", "Black and White", "Shows places on a bar across the screen, like in Black 2 and White 2.", {"OW_POPUP_GENERATION": "GEN_5"})),
        _o("item_info", "Found items", ("off", "Name only", "Tells you what you picked up, like in your game."),
           ("first", "New ones", "Explains an item the first time you find one.", {"OW_SHOW_ITEM_DESCRIPTIONS": "OW_ITEM_DESCRIPTIONS_FIRST_TIME"}),
           ("always", "Always", "Explains every item you find.", {"OW_SHOW_ITEM_DESCRIPTIONS": "OW_ITEM_DESCRIPTIONS_ALWAYS"})),
        _o("field_poison", "Poison", ("none", "Battles only", "Poison doesn’t hurt while you walk, like in newer games."),
           ("one", "Stops at 1 HP", "Poison hurts while you walk, but nobody faints from it.", {"OW_POISON_DAMAGE": "GEN_4"}),
           ("faint", "Can faint", "Poison hurts while you walk until they faint, like in the GBA games.", {"OW_POISON_DAMAGE": "GEN_3"})),
        _o("run_indoors", "Run indoors", ("on", "Yes", "You can run inside buildings."),
           ("off", "No", "You can only run where the map lets you, like in the GBA games.", {"OW_RUNNING_INDOORS": "GEN_3"})),
        _o("tms", "TMs", ("auto", "The game’s way", "TMs work the way they do in your game."),
           ("keep", "Never used up", "Use a TM as often as you like.", {"I_REUSABLE_TMS": "TRUE"}),
           ("once", "Used up", "A TM is gone once you’ve used it.", {"I_REUSABLE_TMS": "FALSE"})),
        _o("hms", "Forget HMs", ("no", "Move Deleter", "HM moves only go at the Move Deleter."),
           ("yes", "Any time", "HM moves can be replaced like any other move.", {"P_CAN_FORGET_HIDDEN_MOVE": "TRUE"})),
        _o("shadows", "Shadows", ("off", "Off", "People have no shadow, like in your game."),
           ("on", "On", "Everybody has a shadow. Very busy maps may flicker.", {"OW_OBJECT_VANILLA_SHADOWS": "FALSE"})),
    ]},
    {"key": "battle", "label": "Battles", "help": "Rules, hints and shortcuts in battle.", "options": [
        _o("rules", "Rules", ("new", "Newest games", "Critical hits, status, weather and the like work as in the newest games."),
           ("gba", "GBA games", "Those rules work as they did in the GBA games. Moves keep their own stats.", {"@rules": "GEN_3"}),
           ("heart", "Heart & Soul", "The mix in Pokémon Heart & Soul: burns, sleep, critical hits and balls from the GBA games, the rest from the newest.", HEART_RULES)),
        _o("split", "Move category", ("move", "By move", "Every move is physical or special by itself, like since Diamond and Pearl."),
           ("type", "By type", "The type decides, like in the GBA games. All Fire moves are special.", {"B_PHYSICAL_SPECIAL_SPLIT": "GEN_3"})),
        _o("effect_hint", "Effect hint", ("seen", "Seen before", "Shows if a move is super effective against Pokémon you’ve seen before."),
           ("always", "Always", "Shows if a move is super effective against any Pokémon.", {"B_SHOW_EFFECTIVENESS": "SHOW_EFFECTIVENESS_ALWAYS"}),
           ("never", "Never", "You have to know it yourself.", {"B_SHOW_EFFECTIVENESS": "SHOW_EFFECTIVENESS_NEVER"})),
        _o("type_hint", "Type icons", ("seen", "Seen before", "Shows the types of Pokémon you’ve seen before beside their HP."),
           ("always", "Always", "Shows the types of every Pokémon beside its HP.", {"B_SHOW_TYPES": "SHOW_TYPES_ALWAYS"}),
           ("never", "Never", "No types beside the HP.", {"B_SHOW_TYPES": "SHOW_TYPES_NEVER"})),
        _o("move_info", "Move info", ("on", "On", "Press L while picking a move to read about it."),
           ("off", "Off", "No button for move info.", {"B_SHOW_MOVE_DESCRIPTION": "FALSE"})),
        _o("last_ball", "Quick ball", ("on", "On", "One button throws the ball you used last."),
           ("off", "Off", "Balls only come out of the bag.", {"B_LAST_USED_BALL": "FALSE"})),
        _o("run_shortcut", "B to Run", ("off", "Off", "B does nothing in the battle menu."),
           ("on", "On", "B jumps to Run against wild Pokémon.", {"B_QUICK_MOVE_CURSOR_TO_RUN": "TRUE"})),
        _o("pace", "Pace", ("normal", "Normal", "Battles start and talk at the usual speed."),
           ("fast", "Fast", "Skips the slide at the start and shortens the pauses.", {"B_FAST_INTRO_NO_SLIDE": "TRUE", "B_WAIT_TIME_MULTIPLIER": "8"})),
        _o("critical_catch", "Critical catch", ("on", "On", "Now and then a ball needs only one shake."),
           ("off", "Off", "Every catch takes the usual shakes.", {"B_CRITICAL_CAPTURE": "FALSE"})),
        _o("friendship", "Friendship perks", ("on", "On", "Pokémon that love you sometimes dodge or hang on, like in newer games."),
           ("off", "Off", "Friendship does nothing in battle.", {"B_AFFECTION_MECHANICS": "FALSE"})),
        _o("flee_trainers", "Leave trainers", ("yes", "Allowed", "You can give up on a trainer battle. It counts as a loss."),
           ("no", "Not allowed", "There’s no running from a trainer.", {"B_RUN_TRAINER_BATTLE": "FALSE"})),
    ]},
    {"key": "exp", "label": "Experience", "help": "Who gets Exp. and how much. Hacks with their own Exp. sums, like Unbound, keep those.", "options": [
        _o("exp_share", "Exp. Share", ("team", "Whole team", "Everybody gets Exp. Those who didn’t battle get half."),
           ("held", "Held item", "Only a Pokémon holding the Exp. Share gets some, like in the GBA games.", {"@exp_share": "held"})),
        _o("exp_catch", "Exp. for catching", ("on", "Yes", "Catching a Pokémon gives Exp. too."),
           ("off", "No", "Only winning gives Exp.", {"B_EXP_CATCH": "GEN_5"})),
        _o("exp_scaled", "Exp. by level", ("on", "Yes", "You get less from weaker Pokémon and more from stronger ones."),
           ("off", "No", "A Pokémon gives the same whatever your level is.", {"B_SCALED_EXP": "GEN_6"})),
    ]},
    {"key": "mons", "label": "Pokémon", "help": "Which Pokémon are in, shinies and the summary screen.", "options": [
        _port("species", "Pokémon", ("own", "The game’s", "Only the families your game has. Leaves the most room.", {}),
              ("all", "All of them", "Every Pokémon the engine knows. Big hacks may not fit.", {"keep_all_species": True})),
        {"key": "add_gens", "label": "Also add", "many": [[str(n), f"Gen {n}"] for n in range(1, 10)] + [["regional", "Regional forms"], ["mega", "Mega forms"], ["gmax", "Gigantamax"]],
         "help": "Adds whole generations or forms to the game’s own Pokémon. They won’t turn up in the wild by themselves."},
        {"key": "add_species", "label": "Add by name", "text": True, "help": "English names with commas, like Persian, Lucario. Their whole family comes along."},
        _port("keep_cries", "Cries", ("own", "The game’s", "Pokémon sound like they do in your game.", {}),
              ("engine", "New engine", "Uses the new engine’s cries and saves room.", {"keep_cries": True})),
        _o("mon_names", "Names", ("own", "The game’s", "Written like in your game, so mostly PIKACHU."),
           ("modern", "Pikachu", "Pikachu instead of PIKACHU. The companion app PokeDaisy can then read the game by itself. What people say stays the same.", {"@mon_names": "modern"})),
        _o("trade_evos", "Trade evolutions", ("own", "The game’s", "Pokémon that evolve by trading still need a trade."),
           ("level", "By level", "Kadabra and the like evolve at level 37. If a trade needs a held item, they evolve when they level up holding it. Trading still works too.", {"@trade_evos": "level"}),
           ("item", "Linking Cord", "Use a Linking Cord from the shop on them. Metal Coat and the like work from the bag too. Trading still works.", {"@trade_evos": "item"})),
        _o("shiny_odds", "Shinies", ("auto", "The game’s", "1 in 4096 like newer games, unless your game has its own odds."), ("8", "1 in 8192", "The odds in the GBA games.", {"@shiny": "8"}),
           ("16", "1 in 4096", "The odds in newer games.", {"@shiny": "16"}), ("32", "1 in 2048", "Twice the newer odds.", {"@shiny": "32"}),
           ("128", "1 in 512", "Very common. Good for shiny hunters in a hurry.", {"@shiny": "128"})),
        _o("legend_ivs", "Legendary IVs", ("three", "3 perfect", "Legendary Pokémon have at least three perfect IVs, like in newer games."),
           ("random", "Random", "Legendary Pokémon are up to luck, like in the GBA games.", {"P_LEGENDARY_PERFECT_IVS": "GEN_3"})),
        _o("nature_colours", "Nature colours", ("on", "On", "The summary colours the stats a nature raises and lowers."),
           ("off", "Off", "All stats have the same colour.", {"P_SUMMARY_SCREEN_NATURE_COLORS": "FALSE"}), screens=True),
        _o("ivs_evs", "IVs and EVs", ("off", "Hidden", "The summary shows stats only."),
           ("on", "In the summary", "A button in the summary goes through stats, IVs and EVs.", {"P_SUMMARY_SCREEN_IV_EV_INFO": "TRUE", "P_SUMMARY_SCREEN_IV_EV_VALUES": "TRUE"}), screens=True),
        _o("relearn", "Relearn moves", ("off", "Move tutor", "Old moves come back at the person your game has for it."),
           ("on", "In the summary", "Old moves come back right in the summary, for free.", {"P_SUMMARY_SCREEN_MOVE_RELEARNER": "TRUE"}), screens=True),
        _o("rename", "Rename", ("on", "In the summary", "Give a Pokémon a new name right in the summary."),
           ("off", "Name Rater", "New names only at the Name Rater.", {"P_SUMMARY_SCREEN_RENAME": "FALSE"}), screens=True),
    ]},
]
OPTIONS = {o["key"]: o for s in SECTIONS for o in s["options"]}
# many choices at once. `--option style=heart_soul`, and the first row of the app's options
STYLES = [{"value": "heart_soul", "label": "Heart & Soul", "help": "Plays like Pokémon Heart & Soul: its rules screen with the randomiser and Nuzlocke, followers, day and night by the clock and its mix of battle rules. Your game keeps its own story and look.",
           "choices": {"play_rules": "on", "day_night": "clock", "followers": "on", "field_poison": "one", "tms": "keep", "hms": "yes", "shadows": "on", "rules": "heart", "effect_hint": "always",
                       "critical_catch": "off", "friendship": "off", "exp_scaled": "off", "trade_evos": "item", "shiny_odds": "8"}}]
FORMS = ("regional", "mega", "gmax", "tera")
# what "the rules of the GBA games" leaves to the options and the stats that have their own place
NOT_RULES = {"B_PHYSICAL_SPECIAL_SPLIT", "B_EXP_CATCH", "B_SCALED_EXP", "B_SPLIT_EXP", "B_TRAINER_EXP_MULTIPLIER", "B_UNEVOLVED_EXP_MULTIPLIER", "B_LEVEL_UP_NOTIFICATION", "B_UPDATED_MOVE_DATA",
             "B_UPDATED_MOVE_TYPES", "B_UPDATED_MOVE_FLAGS", "B_UPDATED_ABILITY_DATA", "B_UPDATED_TYPE_MATCHUPS", "B_OBEDIENCE_MECHANICS", "B_WHITEOUT_MONEY"}


# switches the app's list of everything leaves out: the converter relies on them, or they do nothing in a FireRed game
LEFT_OUT = {"P_GENDER_DIFFERENCES", "P_CUSTOM_GENDER_DIFF_ICONS", "OW_PKMN_OBJECTS_SHARE_PALETTES", "OW_POKEMON_OBJECT_EVENTS", "OW_GFX_COMPRESS", "OW_LARGE_OW_SUPPORT", "OW_SUBSTITUTE_PLACEHOLDER", "OW_TIME_OF_DAY_ENCOUNTERS", "P_LEARNSET_HELPER_TEACHABLE", "OW_BERRY_MUTATIONS"}


class OptionError(ValueError):
    pass


def check(chosen: dict) -> dict:
    """The choices, tidied up. Values may come as text from the command line. A style stands for its choices; those named beside it win."""
    out, style = {}, chosen.get("style")
    if style is not None:
        hit = next((s for s in STYLES if s["value"] == style), None)
        if hit is None:
            raise OptionError(f"style: {style} is not one of {', '.join(s['value'] for s in STYLES)}")
        chosen = {**hit["choices"], **{k: v for k, v in chosen.items() if k != "style"}}
    for k, v in chosen.items():
        o = OPTIONS.get(k)
        if o is None:
            raise OptionError(f"there is no option {k!r}. `upc options` lists them")
        if "many" in o:
            v = [x.strip() for x in v.split(",")] if isinstance(v, str) else list(v)
            wrong = [x for x in v if x and x not in {m[0] for m in o["many"]}]
            if wrong:
                raise OptionError(f"{k}: {', '.join(wrong)} is not one of {', '.join(m[0] for m in o['many'])}")
            out[k] = [x for x in v if x]
        elif o.get("text"):
            out[k] = str(v)
        else:
            hit = next((c["value"] for c in o["choices"] if str(c["value"]) == str(v)), None)
            if hit is None:
                raise OptionError(f"{k}: {v} is not one of {', '.join(str(c['value']) for c in o['choices'])}")
            out[k] = hit
    return out


def port_arguments(chosen: dict) -> dict:
    """The arguments of port.run_easy these choices stand for."""
    out: dict = {}
    for k, v in check(chosen).items():
        o = OPTIONS[k]
        if "choices" in o:
            out.update(next(c for c in o["choices"] if c["value"] == v).get("port", {}))
        elif k == "add_gens":
            out["include_gens"] = ",".join(x for x in v if x not in FORMS)
            out["include_forms"] = ",".join(x for x in v if x in FORMS)
        elif k == "add_species":
            out["include_species"] = ",".join(x.strip() for x in re.split(r"[,;\n]", v) if x.strip())
    return out


def switches(chosen: dict) -> dict:
    """The switches of the engine these choices set. Names with @ are more than one switch, see apply."""
    out: dict = {}
    for k, v in check(chosen).items():
        if "choices" in OPTIONS[k]:
            out.update(next(c for c in OPTIONS[k]["choices"] if c["value"] == v).get("set", {}))
    return out


def rule_names(tree: Path) -> list[str]:
    t = (Path(tree) / "include/config/battle.h").read_text()
    t = t[:t.index("// Interface settings")]
    return [n for n in re.findall(r"^#define\s+(B_\w+)\s+GEN_LATEST\b", t, re.M) if n not in NOT_RULES]


def _set(tree: Path, name: str, value: str) -> bool:
    """One switch of include/config. False when the engine has no such switch."""
    hit = False
    for f in sorted((Path(tree) / "include/config").glob("*.h")):
        if f.name.startswith("upc_"):
            continue
        t = f.read_text()
        n, k = re.subn(rf"^(#define[ \t]+{re.escape(name)}[ \t]+)(\([^)\n]*\)|\S+)", lambda m: m[1] + value, t, flags=re.M)
        if k:
            hit = True
            if n != t:
                f.write_text(n)
    return hit


VALUE = re.compile(r"[A-Za-z_]\w*|-?\d+|0x[0-9A-Fa-f]+")


def apply(tree: Path, chosen: dict, more: dict | None = None) -> list[str]:
    """Sets what was chosen, after everything the converter decides by itself. `more`: switches of the engine by name, straight from the player."""
    tree, said = Path(tree), []
    want = {**switches(chosen), **(more or {})}
    rules = want.pop("@play_rules", None)
    for name, value in want.items():
        value = str(value)
        if name == "@rules":
            names = rule_names(tree)
            for n in names:
                _set(tree, n, value)
            said.append(f"{len(names)} battle rules as in the GBA games")
        elif name == "@shiny":
            f = tree / "include/constants/pokemon.h"
            f.write_text(re.sub(r"^(#define SHINY_ODDS\s+)\d+", lambda m: m[1] + value, f.read_text(), count=1, flags=re.M))
            said.append(f"shiny odds {value} of 65536")
        elif name == "@mon_names":
            said.append(f"{_modern_names(tree)} Pokemon names in small letters")
        elif name == "@trade_evos":
            said.append(trade_evos.apply(tree, value))
        elif name == "@exp_share":
            said.append(_held_exp_share(tree))
        elif not re.fullmatch(r"[A-Z]\w*", name) or not VALUE.fullmatch(value):
            raise OptionError(f"{name}={value} is not a switch and a value")
        elif _set(tree, name, value):
            said.append(f"{name} {value}")
            if name == "OW_FOLLOWERS_ENABLED" and value == "TRUE" and (n := follower_twin.apply(tree)):
                said.append(f"followers: {n} sprites on the map are Pokemon; the follower steps aside for its own kind")
        else:
            raise OptionError(f"the engine has no switch {name}")
    if rules:                   # last: it hangs into what all the others left behind
        from . import play_rules
        r = play_rules.apply(tree)
        said += [f"play rules: {x}" for x in r["applied"]] + [f"play rules: FAILED: {x}" for x in r["failed"]]
    return said


def _modern_names(tree: Path) -> int:
    """BULBASAUR to Bulbasaur. PokeDaisy knows a game on this engine by exactly those letters (its ExpansionAuto.kt) and then reads all the names from the game."""
    n = 0

    def one(m):
        nonlocal n
        name = m[2]
        if name != name.upper() or not re.search("[A-Z]{2}", name):
            return m[0]
        n += 1
        return m[1] + "".join(c if i == 0 or name[i - 1] in " -" else c.lower() for i, c in enumerate(name)) + m[3]
    for f in sorted((tree / "src/data/pokemon").rglob("*.h")):
        t = f.read_text()
        if (new := re.sub(r'(\.speciesName\s*=\s*_\(")([^"]*)("\))', one, t)) != t:
            f.write_text(new)
    return n


def _held_exp_share(tree: Path) -> str:
    """Back from the whole team (resolve.resolve_modern_defaults) to the engine's held Exp. Share."""
    f = tree / "src/battle_util.c"
    t = f.read_text()
    n = t.replace("    return TRUE; // upc: Exp. Share on the whole party, always", "    return FALSE; // upc: only the held Exp. Share", 1)
    if n == t:
        return "Exp. Share: this game has its own setting for it, left alone"
    f.write_text(n)
    f = tree / "src/battle_script_commands.c"
    f.write_text(re.sub(r"^ *if \(holdEffect == HOLD_EFFECT_EXP_SHARE\) // upc: held Exp\. Share bonus[^\n]*\n[^\n]*\n", "", f.read_text(), count=1, flags=re.M))
    return "Exp. Share: only the Pokemon that holds it"


def listing() -> str:
    out = ["Styles (many choices at once)"] + [f"  style={s['value']}: {s['help']}\n      {', '.join(f'{k}={v}' for k, v in s['choices'].items())}" for s in STYLES]
    for s in SECTIONS:
        out.append(f"\n{s['label']}")
        for o in s["options"]:
            if "choices" in o:
                out.append(f"  {o['key']}: {o['label']}" + (" (needs look=words or look=expansion)" if o.get("screens") else ""))
                out += [f"      {str(c['value']):10} {c['help']}" + (" [default]" if c is o["choices"][0] else "") for c in o["choices"]]
            else:
                out.append(f"  {o['key']}: {o['label']}. {o['help']}" + (f" ({', '.join(m[0] for m in o['many'])})" if "many" in o else ""))
    return "\n".join(out).lstrip("\n")
