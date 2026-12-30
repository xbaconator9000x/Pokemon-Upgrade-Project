"""gen_ruby_tables.py POKERUBY EXPANSION: what Ruby and Sapphire's numbers are called in the expansion -> upc/data/ruby_names.json

EXPANSION has its generated headers. Emerald grew out of these games, so most numbers mean the same (emerald_names.json) and most of the others have the
same name. What only Ruby has gets a flag, variable or trainer that only Emerald had and that nothing in the engine's code looks at."""
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_emerald_tables as g                                             # noqa: E402

DATA = Path(__file__).resolve().parent.parent / "upc/data"
EM = json.loads((DATA / "emerald_names.json").read_text())
SAME_NUMBER = "species items moves gfx movement weather coord_weather fldeff behaviour decor stdstring stat map_type battle_scene types abilities step trainer_type".split()
# (a class or picture only Ruby has takes the place of one of the Battle Frontier's, whose name and picture are written over)
ALIAS = {"TRAINER_CLASS_POKEMON_TRAINER_1": "TRAINER_CLASS_PKMN_TRAINER_1", "TRAINER_CLASS_POKEMON_TRAINER_2": "TRAINER_CLASS_PKMN_TRAINER_2",
         "TRAINER_CLASS_POKEMON_TRAINER_3": "TRAINER_CLASS_RIVAL", "TRAINER_CLASS_POKEMON_BREEDER": "TRAINER_CLASS_PKMN_BREEDER",
         "TRAINER_CLASS_POKEMON_RANGER": "TRAINER_CLASS_PKMN_RANGER", "TRAINER_CLASS_COOL_TRAINER": "TRAINER_CLASS_COOLTRAINER", "TRAINER_CLASS_BOARDER": "TRAINER_CLASS_SALON_MAIDEN",
         "TRAINER_PIC_MAXIE": "TRAINER_PIC_MAGMA_LEADER_MAXIE", "TRAINER_PIC_ARCHIE": "TRAINER_PIC_AQUA_LEADER_ARCHIE", "TRAINER_PIC_MAGMA_ADMIN_M": "TRAINER_PIC_MAGMA_ADMIN",
         "TRAINER_PIC_MAGMA_ADMIN_F": "TRAINER_PIC_SALON_MAIDEN_ANABEL", "TRAINER_PIC_COOL_TRAINER_M": "TRAINER_PIC_COOLTRAINER_M", "TRAINER_PIC_COOL_TRAINER_F": "TRAINER_PIC_COOLTRAINER_F",
         "TRAINER_PIC_UNUSED_AQUA": "TRAINER_PIC_AQUA_GRUNT_M", "TRAINER_PIC_WALLACE": "TRAINER_PIC_CHAMPION_WALLACE",
         **{f"TRAINER_PIC_{n}": f"TRAINER_PIC_LEADER_{n}" for n in "ROXANNE BRAWLY WATTSON FLANNERY NORMAN WINONA TATE_AND_LIZA".split()},
         **{f"TRAINER_PIC_{n}": f"TRAINER_PIC_ELITE_FOUR_{n}" for n in "SIDNEY PHOEBE GLACIA DRAKE".split()},
         "MAPSEC_METEOR_FALLS_2": "MAPSEC_METEOR_FALLS2", "MAPSEC_FIERY_PATH_2": "MAPSEC_FIERY_PATH2", "MAPSEC_JAGGED_PASS_2": "MAPSEC_JAGGED_PASS2",
         "MAPSEC_BATTLE_TOWER": "MAPSEC_BATTLE_FRONTIER", "MAPSEC_EVIL_TEAM_HIDEOUT": "MAPSEC_AQUA_HIDEOUT_OLD", "HEAL_LOCATION_BATTLE_TOWER_OUTSIDE": "HEAL_LOCATION_BATTLE_FRONTIER_OUTSIDE_EAST",
         "MOVEMENT_ACTION_WALK_DOWN_AFFINE_1": "MOVEMENT_ACTION_WALK_DOWN_AFFINE",
         "MAP_SINGLE_BATTLE_COLOSSEUM": "MAP_BATTLE_COLOSSEUM_2P", "MAP_DOUBLE_BATTLE_COLOSSEUM": "MAP_BATTLE_COLOSSEUM_4P",
         "LAYOUT_SINGLE_BATTLE_COLOSSEUM": "LAYOUT_BATTLE_COLOSSEUM_2P", "LAYOUT_DOUBLE_BATTLE_COLOSSEUM": "LAYOUT_BATTLE_COLOSSEUM_4P"}
GFX = {41: "OBJ_EVENT_GFX_ANABEL", 70: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_1", 71: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_1", 72: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_1", 73: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_1",
       74: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_1", 75: "OBJ_EVENT_GFX_MAUVILLE_OLD_MAN_2"}
# Ruby's routine -> the engine's, where their place in the list does not say it; "" is none
SPECIAL = {"BattleTowerUtil": "", "SpawnBerryBlenderLinkPlayerSprites": "SpawnLinkPartnerObjectEvent", "Berry_FadeAndGoToBerryBagMenu": "Bag_ChooseBerry", "sub_808350C": "TryRecordMixLinkup",
           "special_0x44": "GetRandomActiveShowIdx", "GetTVShowType": "GetSelectedTVShow", "sub_8083614": "TryBerryBlenderLinkup", "sub_80835D8": "", "nullsub_814B200": "",
           "CheckFreePokemonStorageSpace": "ScriptCheckFreePokemonStorageSpace", "DoBrailleWait": "", "sub_80818A4": "DoOrbEffect", "sub_80818FC": "FadeOutOrbEffect", "ShowBattleTowerRecords": "",
           "sub_810FF48": "SetPlayerGotFirstFans", "ScriptRandom": "GenerateContestRand", "GetNameOfEnigmaBerryInPlayerParty": "DoesPartyHaveEnigmaBerry", "TryEnableBravoTrainerBattleTower": "",
           "GetBestBattleTowerStreak": "", "ReducePlayerPartyToThree": "ReducePlayerPartyToSelectedMons", "sub_8134548": "", "StartSpecialBattle": "DoSpecialTrainerBattle",
           **{n: "" for n in "ChooseNextBattleTowerTrainer CheckPartyBattleTowerBanlist PrintBattleTowerTrainerGreeting PrintEReaderTrainerGreeting SetBattleTowerProperty SetBattleTowerParty "
              "SaveBattleTowerProgress BattleTower_SoftReset DetermineBattleTowerPrize GiveBattleTowerPrize AwardBattleTowerRibbons ChooseBattleTowerPlayerParty".split()}}


# names `values` takes for bounds of a list
ALSO = {"flags": {"FLAG_SYS_TV_START": 0x832},
        "vars": {"VAR_REPEL_STEP_COUNT": 0x4021, "VAR_ICE_STEP_COUNT": 0x4022, "VAR_ASH_GATHER_COUNT": 0x4048, "VAR_CRUISE_STEP_COUNT": 0x404A}}


def constants(root: Path, kind: str) -> dict[str, int]:
    prefix, header = g.KINDS[kind]
    for h in dict.fromkeys([header, *sorted(f.name for f in (root / "include/constants").glob("*.h"))]):
        if (root / "include/constants" / h).exists() and (a := g.values(root, h, prefix, ["-DRUBY", "-DENGLISH", "-DREVISION=0"])):
            return a
    return {}


def main(old: Path, new: Path, emerald: Path | None = None) -> None:
    out: dict = {k: EM[k] for k in SAME_NUMBER}
    out["gfx"] = {**EM["gfx"], **{str(k): v for k, v in GFX.items()}}
    code = "\n".join(f.read_text(errors="replace") for d in ("src", "include") for f in (new / d).rglob("*.[ch]") if "constants" not in f.parts and "generated" not in f.parts)
    in_code = set(re.findall(r"\b(?:FLAG|VAR|TRAINER)_\w+", code))
    notes = {}
    for kind in ("songs", "action", "class", "pic", "mapsec", "heal", "maps", "layouts", "vars", "flags", "trainers"):
        have = g.values(new, g.KINDS[kind][1], g.KINDS[kind][0], [])
        mine: dict[int, list[str]] = {}
        for n, v in {**constants(old, kind), **ALSO.get(kind, {})}.items():
            mine.setdefault(v, []).append(n)
        rows: dict[int, str] = {}
        for v, ns in mine.items():
            hit = next((n for n in (ALIAS.get(n, n) for n in ns) if n in have), None)
            if hit or ns[0] in ALSO.get(kind, {}):
                rows[v] = hit or ns[0]
        taken, left = set(rows.values()), []
        em = {int(k): n for k, n in EM[kind].items()}
        for v, ns in sorted(mine.items()):
            if v in rows:
                continue
            e = em.get(v + 0x60 if kind == "flags" and v >= 0x800 else v, "?")          # the system's flags moved up as one block
            if kind == "flags" and ns[0].startswith("FLAG_HIDDEN_ITEM_"):                 # the engine finds these by counting from the first
                rows[v] = next((n for n, k in have.items() if n.startswith("FLAG_HIDDEN_ITEM") and k == v - 600 + 500), f"(FLAG_HIDDEN_ITEMS_START + {v - 600})")
                continue
            if e[0] != "?" and e not in taken and kind in ("songs", "action", "vars", "flags") and not (kind == "flags" and "HIDE" in ns[0] and "HIDE" not in e):
                rows[v] = e
                taken.add(e)
            else:
                left.append((v, ns[0]))
        if kind in ("flags", "vars", "trainers"):
            lo, hi = {"flags": (0x50, 0x3E8), "vars": (0x4050, 0x40FF), "trainers": (1, 855)}[kind]
            pool = [n for n, v in sorted(have.items(), key=lambda x: x[1]) if lo <= v < hi and n not in taken and (kind == "trainers" or n not in in_code) and n in EM[kind].values()
                    and not re.search(r"HIDDEN_ITEM|UNKNOWN|DAILY|TEMP|FLAG_SYS|REGISTERED|FLAG_ITEM|DECORATION|OBJ_GFX|FRONTIER|TRAINER_NONE", n)]
            numbers = {have[n] for n in taken if n in have}
            pool = [n for n in pool if have[n] not in numbers]
            got = {}
            for n in list(pool):
                got.setdefault(have[n], n)
            pool = sorted(got.values(), key=lambda n: n in in_code)            # Ruby's own list of rematches replaces the engine's
            for v, n in left:                                                            # the namesake first (ROXANNE is ROXANNE_1), then what is left
                same = [x for x in pool if x.rsplit("_", 1)[0] == n or x == n + "_1"] if kind == "trainers" else difflib.get_close_matches(n, pool, 1, 0.75)
                if same:
                    rows[v] = same[0]
                    pool.remove(same[0])
            for v, n in left:
                if v not in rows:
                    rows[v] = pool.pop(0)
            print(kind, "given a free one:", len(left), "still free:", len(pool))
            if kind != "trainers":
                out.setdefault("free", {})[kind] = pool                        # for the numbers Ruby leaves unused and a hack takes
            left = []
        notes[kind] = left
        out[kind] = {str(k): rows.get(k, "?" + mine[k][0]) for k in sorted(mine)}
        print(kind, len(mine), "without:", len(left), [n for _, n in left][:30])
    groups = json.loads((old / "data/maps/map_groups.json").read_text())
    known = {json.loads(f.read_text())["id"]: f.parent.name for f in (new / "data/maps").glob("*/map.json")}
    ids = {json.loads(f.read_text())["name"]: json.loads(f.read_text())["id"] for f in (old / "data/maps").glob("*/map.json")}
    out["map_names"] = {}
    for i, k in enumerate(groups["group_order"]):
        for j, m in enumerate(groups[k]):
            out["map_names"][f"{i}.{j}"] = known.get(ALIAS.get(ids[m], ids[m]), "?" + m)
    L = json.loads((old / "data/layouts/layouts.json").read_text())["layouts"]
    out["layout_names"] = {str(i + 1): x["name"] for i, x in enumerate(L) if x.get("name")}
    back = {v: k for k, v in EM["action"].items()}
    out["steps"] = {k: EM["steps"][back[n]] for k, n in out["action"].items() if n in back and back[n] in EM["steps"]}
    listed = re.findall(r"^\s*(?:def_special|special|\.4byte)\s+(\w+)", (old / "data/specials.inc").read_text(), re.M)
    engine = set(re.findall(r"^\s*def_special\s+(\w+)", (new / "data/specials.inc").read_text(), re.M))
    names: list[str | None] = [SPECIAL.get(n, n if n in engine else None) or None for n in listed]
    for op, a, b, c, d in difflib.SequenceMatcher(None, listed, EM["specials"], autojunk=False).get_opcodes():
        if op == "replace":
            free, place = [x for x in EM["specials"][c:d] if x not in names], [i for i in range(a, b) if names[i] is None and listed[i] not in SPECIAL]
            if d - c >= b - a:
                for i, x in zip(place, free):
                    names[i] = x if x in engine else None
            else:
                print("  specials to look at:", listed[a:b], EM["specials"][c:d])
    for n, own in (("DoBrailleWait", "UpcBrailleWait"), ("GetNonMassOutbreakActiveTVShow", "UpcSkipOutbreakShow")):       # upc/ruby_engine.py writes these
        names[listed.index(n)] = own
    out["specials"] = names
    out["std"] = EM["std"]
    out["multi"] = choices(old, emerald) if emerald else json.loads((DATA / "ruby_names.json").read_text())["multi"]
    out["special_names"] = listed
    print("specials without:", [n for n, x in zip(listed, names) if not x])
    (DATA / "ruby_names.json").write_text(json.dumps(out, separators=(",", ":")) + "\n")


def choices(old: Path, emerald: Path) -> dict[str, str]:
    """Ruby's choice boxes that say what one of Emerald's says."""
    sys.path.insert(0, str(DATA.parent.parent))
    from upc import own_choices
    from upc.rom import Rom
    def boxes(folder: Path, stem: str, table: str) -> dict[int, tuple]:
        at = int(re.search(rf"^([0-9a-f]+) \w {table}$", subprocess.run(["arm-none-eabi-nm", str(folder / f"{stem}.elf")], capture_output=True, text=True, check=True).stdout, re.M)[1], 16)
        rom = Rom.load(str(folder / f"{stem}.gba"))
        got = {n: own_choices.words(rom, n, at - 0x08000000) for n in range(120)}
        return {n: tuple(re.sub(r"\{[^}]*\}|\W", "", x).lower() for x in w) for n, w in got.items() if w}
    theirs: dict[tuple, str] = {}
    for n, w in boxes(emerald, "pokeemerald", "sMultichoiceLists").items():
        if (c := EM["multi"].get(str(n))) and c[0] != "?":
            theirs.setdefault(w, c)
    mine = {n: w for n, w in boxes(old, "pokeruby", "gMultichoiceLists").items() if n < 73}
    print("choice boxes as Emerald has them:", sum(w in theirs for w in mine.values()), "of", len(mine))
    return {str(n): theirs.get(w, "?") for n, w in mine.items()}


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) > 3 else None)
