"""gen_emerald_tables.py POKEEMERALD EXPANSION: what Emerald's numbers are called in the expansion -> upc/data/emerald_names.json

Both decomps' headers are evaluated by the C compiler, so a value is what the game was built with. A name the expansion dropped is looked up
by its aliases; what stays without one is written with its Emerald name and "?" in front."""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

KINDS = {"species": ("SPECIES_", "species.h"), "items": ("ITEM_", "items.h"), "moves": ("MOVE_", "moves.h"), "flags": ("FLAG_", "flags.h"), "vars": ("VAR_", "vars.h"),
         "songs": ("(?:MUS|SE|PH)_", "songs.h"), "gfx": ("OBJ_EVENT_GFX_", "event_objects.h"), "movement": ("MOVEMENT_TYPE_", "event_object_movement.h"),
         "trainers": ("TRAINER_", "opponents.h"), "weather": ("WEATHER_", "weather.h"), "mapsec": ("MAPSEC_", "region_map_sections.h"), "layouts": ("LAYOUT_", "layouts.h"),
         "behaviour": ("MB_", "metatile_behaviors.h"), "map_type": ("MAP_TYPE_", "map_types.h"), "battle_scene": ("MAP_BATTLE_SCENE_", "map_types.h"),
         "action": ("MOVEMENT_ACTION_", "event_object_movement.h"), "decor": ("DECOR_", "decorations.h"), "maps": ("MAP_", "map_groups.h"),
         "heal": ("HEAL_LOCATION_", "heal_locations.h"), "trainer_type": ("TRAINER_TYPE_", "trainer_types.h"), "class": ("TRAINER_CLASS_", "trainers.h"), "pic": ("TRAINER_PIC_", "trainers.h"),
         "abilities": ("ABILITY_", "abilities.h"), "types": ("TYPE_", "pokemon.h"),
         "multi": ("MULTI_", "script_menu.h"), "stdstring": ("STDSTRING_", "script_menu.h"), "fldeff": ("FLDEFF_", "field_effects.h"), "stat": ("GAME_STAT_", "game_stat.h"),
         "step": ("STEP_CB_", "field_tasks.h"), "coord_weather": ("COORD_EVENT_WEATHER_", "weather.h")}
SKIP = re.compile(r"COUNT$|_START$|_END$|_BASE$|_MASK$|^FLAGS_|^VARS_|^MUS_DUMMY$|NUM_|^MAP_OFFSET|^MAP_GROUPS|^TRAINER_(?:TYPE|CLASS|PIC|ITEM|MUGSHOT|BACK|MON|ENCOUNTER|PARTNER|FLAG|BATTLE)|_LAST$|^MB_LEN_MAX$|^TRAINER_(?:HILL|NAME|ID|SWAP|CARD|REMATCH|HOUSE)_|_FIRST$|_BEGIN$")

WHOLE = ("LAYOUT_", "MAPSEC_", "MAP_TYPE_", "MAP_", "OBJ_EVENT_GFX_", "MULTI_", "HEAL_LOCATION_")


def values(root: Path, header: str, prefix: str, extra: list[str]) -> dict[str, int]:
    f = root / "include/constants" / header
    if not f.exists():
        return {}
    inc = ["-iquote", str(root / "include"), "-DMODERN=1", "-DRELEASE", *extra]
    pre = '#include "global.h"\n' if (root / "include/global.h").exists() else ""
    src = f'{pre}#include "constants/{header}"\n'
    macros = subprocess.run(["arm-none-eabi-gcc", "-E", "-dM", "-x", "c", *inc, "-"], input=src, capture_output=True, text=True).stdout
    names = [m[1] for m in re.finditer(rf"^#define ({prefix}\w+) \S", macros, re.M)]
    text = subprocess.run(["arm-none-eabi-gcc", "-E", "-P", "-x", "c", *inc, "-"], input=src, capture_output=True, text=True).stdout
    names += [n for body in re.findall(r"\benum\b[^{};]*\{([^}]*)\}", text) for n in re.findall(rf"\b({prefix}\w+)\b\s*(?:=[^,]*)?(?:,|$)", body)]
    names = list(dict.fromkeys(n for n in names if (prefix == "TRAINER_CLASS_" or prefix == "TRAINER_PIC_" or prefix == "TRAINER_TYPE_" or prefix in WHOLE or not SKIP.search(n)) and not n.endswith("COUNT")))
    good = {}
    with tempfile.TemporaryDirectory() as t:
        body = src + "".join(f'__asm__("@@{n} %c0" :: "i" ((int)({n})));\n' if False else "" for n in names) + "void f(void) {\n" + "".join(f'__asm__("@@{n} %c0" :: "i" ((int)({n})));\n' for n in names) + "}\n"
        (Path(t) / "a.c").write_text(body)
        for _ in range(12):
            r = subprocess.run(["arm-none-eabi-gcc", "-S", "-O1", "-w", "-std=gnu17", "-mthumb", "-mabi=apcs-gnu", *inc, "-o", "-", str(Path(t) / "a.c")], capture_output=True, text=True)
            if r.returncode == 0:
                for m in re.finditer(r"@@(\w+) (-?\d+)", r.stdout):
                    good[m[1]] = int(m[2]) & 0xFFFFFFFF
                return good
            bad = {int(m[1]) for m in re.finditer(r"a\.c:(\d+):", r.stderr)}
            lines = (Path(t) / "a.c").read_text().split("\n")
            (Path(t) / "a.c").write_text("\n".join("" if i + 1 in bad and "__asm__" in l else l for i, l in enumerate(lines)))
    print("could not evaluate", header, r.stderr[:300], file=sys.stderr)
    return good


def main(old: Path, new: Path) -> None:
    out, lost = {}, {}
    for kind, (prefix, header) in KINDS.items():
        a = values(old, header, prefix, [])
        b = values(new, header, prefix, [])
        rows: dict[int, str] = {}
        have = set(b)
        for n, v in a.items():
            if n in have and (v not in rows or rows[v][0] == "?"):
                rows[v] = n
            elif m := re.fullmatch(r"ITEM_ROOM_(\d)_KEY", n):
                rows[v] = f"ITEM_KEY_TO_ROOM_{m[1]}"
            elif v not in rows:
                rows[v] = "?" + n
        out[kind] = {str(k): rows[k] for k in sorted(rows)}
        lost[kind] = [f"{k}:{n[1:]}" for k, n in sorted(rows.items()) if n[0] == "?"]
        print(kind, len(a), len(b), len(rows), "lost", len(lost[kind]), lost[kind][:12], "same numbers:", all(b.get(n) == v for v, n in rows.items() if n[0] != "?"))
    groups = json.loads((old / "data/maps/map_groups.json").read_text())
    ng = json.loads((new / "data/maps/map_groups.json").read_text())
    known = {m for g in ng["group_order"] for m in ng[g]}
    out["map_names"] = {f"{i}.{j}": m if m in known else "?" + m for i, g in enumerate(groups["group_order"]) for j, m in enumerate(groups[g])}
    L = json.loads((old / "data/layouts/layouts.json").read_text())["layouts"]
    NL = {x.get("name") for x in json.loads((new / "data/layouts/layouts.json").read_text())["layouts"] if x}
    out["layout_names"] = {str(i + 1): (x["name"] if x["name"] in NL else "?" + x["name"]) for i, x in enumerate(L) if x.get("name")}
    out["steps"] = {}
    for name, value in re.findall(r"^\s*create_movement_action (\w+), (\w+)", (old / "asm/macros/movement.inc").read_text(), re.M):
        for num, const in out["action"].items():
            if const.lstrip("?") == value:
                out["steps"][num] = name
    out["specials"] = re.findall(r"^\s*def_special\s+(\w+)", (old / "data/specials.inc").read_text(), re.M)
    out["std"] = re.findall(r"^\s*\.4byte (\w+)", (old / "data/event_scripts.s").read_text().split("gStdScripts::", 1)[1].split("gStdScriptsEnd", 1)[0], re.M)
    f = Path(__file__).resolve().parent.parent / "upc/data/emerald_names.json"
    f.write_text(json.dumps(out, separators=(",", ":")) + "\n")
    print(f.stat().st_size, len(out["map_names"]), len(out["layout_names"]), len(out["specials"]), out["std"], [v for v in out["map_names"].values() if v[0] == "?"], [v for v in out["layout_names"].values() if v[0] == "?"])


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
