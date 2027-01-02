"""Names and notes for a finished source tree, so that a person can work in it.

The converter names what a hack added by number (UpcMap3_67, ..._EventScript_Obj3_S2, 0x6079). This gives those the kind of names pret's decompilations use, from
what the hack itself says (the town's name, who talks, what a script gives, which map a variable belongs to) and writes a short note above every map and script.
What nothing speaks for keeps its number, in pret's way (FLAG_0x1042). Only names, comments and file names change: the game that comes out is the same, byte for byte."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict

TEXT = (".inc", ".s", ".h", ".c", ".json", ".party", ".mk", ".txt", ".pory")
PLACES = ("data/", "src/", "include/", "asm/", "constants/")
LOOSE = ("map_data_rules.mk", "json_data_rules.mk", "spritesheet_rules.mk", "graphics_file_rules.mk", "Makefile")
WORD = re.compile(r"[A-Za-z_]\w*")
LABEL = re.compile(r"^([A-Za-z_]\w*)::?[ \t]*(?:@.*)?$")
AUTO = re.compile(r"(?:_(?:Obj\d+|(?:Coord|Sign)_\d+_\d+|MapScript_On[A-Z][a-z]+\d*|Step_\w+|Engine_\w+|[0-9A-F]{6}_*)(?:_[STMPB]\d+)*(?:_\d+)?$)|^(?:Shared_|Upc_)")
KINDS = ("EventScript", "Text", "Movement", "Mart", "Braille", "OnFrame", "Data")
VAR_AT = {"setvar": (0,), "addvar": (0,), "subvar": (0,), "copyvar": (0, 1), "setorcopyvar": (0, 1), "compare_var_to_value": (0,), "compare_var_to_var": (0, 1),
          "map_script_2": (0, 1), "specialvar": (0,)}
FLAG_AT = {"setflag": 0, "clearflag": 0, "checkflag": 0}
PLUMBING = {"compare_var_to_value", "compare_var_to_var", "goto_if", "call_if", "goto", "checkflag", "end", "return", "release", "releaseall", "lock", "lockall", "faceplayer", "nop"}
SMALL = {"the", "a", "an", "is", "to", "of", "and", "it", "s", "t", "re", "ll", "m", "ve", "d", "in", "at", "for", "that", "this"}


def camel(words, most: int = 4, long: int = 26) -> str:
    out = ""
    for w in words[:most]:
        w = w[0].upper() + w[1:].lower()
        if out and len(out) + len(w) > long:
            break
        out += w
    return out[:long]


def plain(s: str) -> str:
    """Text without the game's codes and with nothing but plain letters."""
    s = re.sub(r"\{[^}]*\}", " ", s)
    s = re.sub(r"\\[nlp]", " ", s).split("$")[0]
    for a, b in (("é", "e"), ("É", "E"), ("’", "'"), ("‘", "'"), ("“", ""), ("”", ""), ("…", "..."), ("♂", " M"), ("♀", " F")):
        s = s.replace(a, b)
    return " ".join(s.encode("ascii", "ignore").decode().split())


def words(s: str) -> list[str]:
    return re.findall(r"[A-Za-z0-9]+", s.replace("'", ""))


def snake(name: str) -> str:
    """ViridianCity_PokemonCenter_1F -> VIRIDIAN_CITY_POKEMON_CENTER_1F"""
    return re.sub(r"(?<=[a-z])(?=[A-Z0-9])|(?<=[A-Z0-9])(?=[A-Z][a-z])|(?<=\D)(?=\d+$)(?<!_)", "_", name).upper().replace("__", "_")


def title(const: str, prefix: str) -> str:
    const = re.sub(r"_FRLG$", "", const)
    return "".join(w.capitalize() if not w.isdigit() else w for w in const.removeprefix(prefix).split("_"))


class Names:
    """`files`: paths; `read(path)` -> text. The result is in .moved ({old path: new path}), .texts ({new path: text}) and .guide (a page about the maps and names)."""

    def __init__(self, files, read, game: str = "this game"):
        self.files, self._read, self.game = sorted(files), read, game
        self.text = {f: read(f) for f in self.files if (f.startswith(PLACES) and f.endswith(TEXT)) or f in LOOSE}
        self.taken = {w for t in self.text.values() for w in WORD.findall(t)}
        self.new: dict[str, str] = {}                      # identifier -> identifier
        self.raw = {"vars": {}, "flags": {}}               # number -> name
        self.paths: list[tuple[str, str]] = []             # (old, new), whole paths or folders
        self.notes: dict[str, list[str]] = {}              # label -> lines
        self.heads: dict[str, list[str]] = {}              # file -> lines at its top
        self.moved, self.texts, self.guide = {}, {}, ""

    # ---- reading -------------------------------------------------------------------------------------------------------------------------
    def load(self) -> None:
        self.maps = {}
        for f, t in self.text.items():
            if f.startswith("data/maps/") and f.endswith("/map.json"):
                m = json.loads(t)
                if m.get("shared_events_map") is None or m.get("object_events") is not None:
                    self.maps[f.split("/")[2]] = m
        self.blocks: dict[str, list[tuple[str, list[str]]]] = {}
        self.lines: dict[str, list[str]] = {}
        for f, t in self.text.items():
            if not (f.startswith("data/") and f.endswith((".inc", ".s"))):
                continue
            now: list[str] = []
            for line in t.split("\n"):
                if line and line[0] not in " \t@#.\"" and (m := LABEL.match(line)):
                    now = self.lines.setdefault(m[1], [])
                    if now:                                 # the same label under another #if
                        now = []
                    continue
                s = line.strip()
                if s and s[0] not in "@#/":
                    now.append(s)
        self.blocks = {n: [self._cmd(s) for s in ls] for n, ls in self.lines.items()}
        sec = json.loads(self.text["src/data/region_map/region_map_sections.json"])["map_sections"]
        self.places = {s["id"]: plain(s.get("name") or "") for s in sec}
        self.layouts = {l["id"]: l for l in json.loads(self.text["data/layouts/layouts.json"])["layouts"] if "id" in l}
        self.hack_maps = {n for n, m in self.maps.items() if n.startswith("Upc") or any(AUTO.search(l) for l in self._scripts_of(n, m))}

    @staticmethod
    def _cmd(s: str) -> tuple[str, list[str]]:
        name, _, rest = s.partition(" ") if not s.startswith(".string") else (".string", "", s[7:].strip())
        return name, [rest] if name == ".string" else [a.strip() for a in rest.split("@")[0].split(",")] if rest else []

    def _table(self, label: str) -> list[str]:
        return [a[-1] for c, a in self.blocks.get(label, []) if c in ("map_script", "map_script_2") and a]

    def _scripts_of(self, name: str, m: dict) -> list[str]:
        out = [e.get("script") for k in ("object_events", "coord_events", "bg_events") for e in m.get(k) or []]
        for x in self._table(f"{name}_MapScripts"):
            out.append(x)
            out += self._table(x)
        return [x for x in out if x]

    # ---- names ---------------------------------------------------------------------------------------------------------------------------
    def free(self, want: str, sep: str = "_", first: int = 2) -> str:
        want = re.sub(r"\W+", "_", want, flags=re.A)
        n, i = want, first
        while n in self.taken:
            n, i = f"{want}{sep}{i}", i + 1
        self.taken.add(n)
        return n

    def name(self, old: str, want: str, **k) -> str:
        if old not in self.new:
            self.new[old] = old if want == old else self.free(want, **k)
        return self.new[old]

    def reach(self, label: str, most: int = 400) -> list[str]:
        out, todo, seen = [], [label], {label}
        while todo and len(out) < most:
            n = todo.pop(0)
            out.append(n)
            for c, a in self.blocks.get(n, []):
                for x in a if c != ".string" else ():
                    if x in self.blocks and x not in seen:
                        seen.add(x)
                        todo.append(x)
        return out

    def said(self, label: str) -> str:
        return plain("".join(a[0].strip().strip('"') for c, a in self.blocks.get(label, []) if c == ".string"))

    def speaker(self, label: str) -> str | None:
        """Who talks first in a script, when the text says so ("MISTY: ...")."""
        for n in self.reach(label, 40):
            if self._is_text(n):
                m = re.match(r"([A-Z][A-Za-z0-9 .'\-]{1,14}?) ?: ", self.said(n))
                return m[1] if m and m[1].upper() == m[1] and m[1] not in ("PLAYER", "RIVAL", "NOTE", "PS", "TM", "NEWS") else None
        return None

    def _is_text(self, n: str) -> bool:
        return bool(self.blocks.get(n)) and self.blocks[n][0][0] == ".string"

    def name_maps(self) -> None:
        self.was, used = {}, set(self.maps)
        fake = {}
        for m in (self.maps[n] for n in self.hack_maps):
            s = m.get("region_map_section") or ""
            shown = self.places.get(s, "")
            a, b = {w.upper() for w in words(shown)}, set(s.removeprefix("MAPSEC_").split("_"))
            big = {w for w in a if len(w) > 2}
            if big and "".join(words(shown)).upper() != "".join(s.removeprefix("MAPSEC_").split("_")) and not big & b:
                fake[s] = shown                             # the hack calls the place something else
        self.renamed_places = {s: self.name(s, "MAPSEC_" + "_".join(words(n)).upper()) for s, n in sorted(fake.items())}
        order = sorted(self.hack_maps, key=lambda n: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", n)])
        for old in order:
            m = self.maps[old]
            sec = m.get("region_map_section") or ""
            if not old.startswith("Upc") and sec not in fake:
                continue
            tail = "_Frlg" if old.endswith("_Frlg") else ""
            place = "".join(w.capitalize() for w in words(self.places.get(sec) or sec.removeprefix("MAPSEC_"))) or "Somewhere"
            if place[0].isdigit():
                place = "Place" + place
            kind = self._kind(old, m)
            if not old.startswith("Upc") and not kind and old.count("_") > 1:
                kind = "Area"
            i = 1
            while True:
                n = place + (f"_{kind or 'Area'}{'' if i == 1 and kind in ('PokemonCenter', 'Mart', 'Gym', 'Lab') else i}" if kind or i > 1 else "")
                if n + tail not in used and "MAP_" + snake(n) not in self.taken and n + "_Frlg" not in used:
                    break
                i += 1
            used.add(n + tail)
            self.was[n + tail] = old
            base = old.removesuffix("_Frlg")
            self.new[old] = n + tail
            self.name(m["id"], "MAP_" + snake(n))
            for w in [w for w in self.taken if w.startswith(old + "_") or w.startswith(f"s{base}_") or (old.startswith("Upc") and w.startswith(f"g{base}_"))]:
                self.new[w] = w.replace(old, n + tail, 1) if w.startswith(old) else w.replace(base, n, 1)
            self.paths.append((f"data/maps/{old}", f"data/maps/{n}{tail}"))
        self.now = {self.new.get(n, n): n for n in self.maps}
        users = defaultdict(list)
        for n in self.now:
            users[self.maps[self.now[n]].get("layout")].append(n)
        for lid, l in self.layouts.items():
            who = sorted(users.get(lid, []), key=lambda n: (len(n), n))
            auto = "UPC" in lid
            if not (auto and who) and not (len(who) == 1 and who[0] in self.was and not auto and lid in self.taken):
                if auto:
                    who = ["Unused" + lid.rsplit("_", 1)[-1]]
                else:
                    continue
            base = who[0].removesuffix("_Frlg")
            if self.text["data/layouts/layouts.json"].count(f'"{l["name"]}"') > 1:
                continue
            self.name(lid, "LAYOUT_" + snake(base))
            self.name(l["name"], base + "_Layout")
            folder = l["blockdata_filepath"].rsplit("/", 1)[0]
            shared = sum(folder + "/" in (x.get("blockdata_filepath", ""), x.get("border_filepath", "")) or x.get("border_filepath", "").startswith(folder + "/")
                         or x.get("blockdata_filepath", "").startswith(folder + "/") for x in self.layouts.values())
            to = "data/layouts/" + base + ("_Frlg" if folder.endswith("_Frlg") else "")
            if shared == 1 and l["border_filepath"].startswith(folder + "/") and not any(f.startswith(to + "/") for f in self.files) and to not in [p[1] for p in self.paths]:
                self.paths.append((folder, to))

    def _kind(self, name: str, m: dict) -> str:
        """What sort of map it is; nothing for the open air."""
        all_ = [n for r in self._scripts_of(name, m) for n in self.reach(r, 60)]
        cmds = {c for n in all_ for c, _ in self.blocks.get(n, [])}
        inside = m.get("map_type") not in ("MAP_TYPE_ROUTE", "MAP_TYPE_TOWN", "MAP_TYPE_CITY", "MAP_TYPE_OCEAN_ROUTE", "MAP_TYPE_UNDERWATER")
        tiles = self.layouts.get(m.get("layout"), {}).get("secondary_tileset") or ""
        gfx = " ".join(str(o.get("graphics_id")) for o in m.get("object_events") or [])
        big = self.layouts.get(m.get("layout"), {}).get("width", 0) > 40
        if inside and ("_NURSE" in gfx or "PkmnCenterNurse" in " ".join(all_)):
            return "PokemonCenter"
        if inside and "pokemart" in cmds and "Mart" in tiles:
            return "Mart"
        if "Gym" in tiles:
            return "Gym"
        if "SSAnne" in tiles:
            return "Ship"
        if "Cave" in tiles or m.get("map_type") == "MAP_TYPE_UNDERGROUND" or m.get("requires_flash"):
            return "Cave"
        if not inside:
            return ""
        if "Forest" in tiles:
            return "Forest"
        if "Lab" in tiles:
            return "Lab"
        return "Hall" if big else "Room" if m.get("map_type") == "MAP_TYPE_NONE" else "House" if re.search("Building|Mart|FanClub|Restaurant", tiles) else "Inside"

    def name_own(self) -> None:
        """Species, items and so on that only this game has, and doors to maps that it doesn't have."""
        for w in sorted(w for w in self.taken if re.match(r"(?:SPECIES|ITEM|MOVE|ABILITY)_UPC_[A-Z]", w)):
            kind, rest = w.split("_UPC_", 1)
            self.name(w, f"{kind}_{re.sub(r'_[0-9]+$', '', rest)}_CUSTOM")
        for w in sorted(w for w in self.taken if w.startswith("MAP_UPC_UNMAPPED_")):
            self.name(w, w.replace("MAP_UPC_UNMAPPED_", "MAP_MISSING_"))

    def name_pictures(self) -> None:
        """The people and Pokemon the hack drew itself: by who they say they are, or the cry they give."""
        votes = defaultdict(Counter)
        for n in self.hack_maps:
            for o in self.maps[n].get("object_events") or []:
                g, s = str(o.get("graphics_id")), o.get("script")
                if not re.fullmatch(r"OBJ_EVENT_GFX_UPC_\d+", g) or s not in self.blocks:
                    continue
                who = self.speaker(s)
                cries = [a[0] for x in self.reach(s, 6) for c, a in self.blocks.get(x, []) if c == "playmoncry" and a]
                votes[g]["_".join(words(who)).upper() if who else cries[0].removeprefix("SPECIES_") if len(set(cries)) == 1 else ""] += 1
        info = self.text.get("src/data/object_events/object_event_graphics_info.h", "")
        ptr = dict(re.findall(r"\[(OBJ_EVENT_GFX_UPC_\w+)\]\s*=\s*&gObjectEventGraphicsInfo_(Upc\w+)", self.text.get("src/data/object_events/object_event_graphics_info_pointers.h", "")))
        self.people, by_info = {}, {}
        for g in sorted({w for w in self.taken if re.fullmatch(r"OBJ_EVENT_GFX_UPC_\d+", w)}, key=lambda g: int(g.rsplit("_", 1)[1])):
            c, num = votes.get(g, Counter()), g.rsplit("_", 1)[1]
            best, k = c.most_common(1)[0] if c else ("", 0)
            who = best if best and not best[0].isdigit() and k * 10 >= 6 * sum(c.values()) else ""
            new = self.name(g, f"OBJ_EVENT_GFX_{who}" if who else f"OBJ_EVENT_GFX_CUSTOM_{num}")
            by_info.setdefault(ptr.get(g), new.removeprefix("OBJ_EVENT_GFX_"))
            if who:
                self.people[g] = who
        for w in sorted(w for w in self.taken if re.fullmatch(r"(?:gObjectEventPic|gObjectEventPal|gObjectEventGraphicsInfo|sPicTable)_Upc\d+", w)):
            head, up = w.split("_")
            who = by_info.get(up)
            self.name(w, f"{head}_{title(who, '') if who else 'Custom' + up[3:]}")
        for w in sorted(w for w in self.taken if re.fullmatch(r"OBJ_EVENT_PAL_TAG_UPC_\d+", w)):
            m = re.search(rf"gObjectEventGraphicsInfo_(Upc\d+) = \{{(?:(?!\}};).)*?paletteTag = {w},", info, re.S)
            self.name(w, "OBJ_EVENT_PAL_TAG_" + (by_info.get(m[1]) if m and by_info.get(m[1]) else "CUSTOM_" + w.rsplit("_", 1)[1]))
        folder = {f for f in self.files if re.fullmatch(r"graphics/object_events/(?:pics/upc|palettes)/upc_\d+\.(?:png|pal)", f)}
        for f in sorted(folder):
            up = "Upc" + re.search(r"upc_(\d+)\.", f)[1]
            n = (by_info.get(up) or "custom_" + up[3:]).lower()
            self.paths.append((f, f.replace("pics/upc/", "pics/custom/").rsplit("/", 1)[0] + f"/{'' if '/pics/' in f else 'custom_' if not n.startswith('custom_') else ''}{n}.{f.rsplit('.', 1)[1]}"))

    def name_scripts(self) -> None:
        self.owner = {}
        for old in sorted(self.hack_maps):
            m, base = self.maps[old], self.new.get(old, old).removesuffix("_Frlg")
            for i, o in enumerate(m.get("object_events") or [], 1):
                role = self._who(o)
                self._root(o.get("script"), base, role)
                if (lid := o.get("local_id")) and "UPC" in str(lid):
                    self.name(lid, f"LOCALID_{snake(base)}_{snake(role).removeprefix('TRAINER_')}")
            for i, e in enumerate(m.get("coord_events") or [], 1):
                self._root(e.get("script"), base, "Trigger", number=True)
            for i, e in enumerate(m.get("bg_events") or [], 1):
                self._root(e.get("script"), base, "Sign", number=True)
            for c, a in self.blocks.get(f"{old}_MapScripts", []):
                if c != "map_script" or len(a) < 2:
                    continue
                kind = {"MAP_SCRIPT_ON_LOAD": "OnLoad", "MAP_SCRIPT_ON_TRANSITION": "OnTransition", "MAP_SCRIPT_ON_RESUME": "OnResume", "MAP_SCRIPT_ON_FRAME_TABLE": "OnFrame",
                        "MAP_SCRIPT_ON_WARP_INTO_MAP_TABLE": "OnWarp", "MAP_SCRIPT_ON_RETURN_TO_FIELD": "OnReturn", "MAP_SCRIPT_ON_DIVE_WARP": "OnDive"}.get(a[0], "OnEvent")
                if kind in ("OnFrame", "OnWarp"):
                    if a[1] not in self.new and AUTO.search(a[1]):
                        self.name(a[1], f"{base}_{kind}")
                    for x in self._table(a[1]):
                        self._root(x, base, "Scene" if kind == "OnFrame" else "Arrive", number=True)
                else:
                    self._root(a[1], base, "", whole=f"{base}_{kind}")
        for n in list(self.blocks):                         # what the engine or another script leads to
            if AUTO.search(n) and n not in self.new and any(f"_{k}_" in n for k in KINDS):
                self._root(n, None, "")

    def _who(self, o: dict) -> str:
        s, g = o.get("script"), str(o.get("graphics_id"))
        near = self.reach(s, 12) if s in self.blocks else []
        for n in near:
            for c, a in self.blocks[n]:
                if c.startswith("trainerbattle") and a and a[0].startswith("TRAINER_"):
                    return title(a[0], "TRAINER_")
        if "ITEM_BALL" in g or g.endswith("_POKE_BALL"):
            for n in near:
                for c, a in self.blocks[n]:
                    if c in ("additem", "giveitem", "finditem", "setorcopyvar") and a and (i := next((x for x in a if x.startswith("ITEM_")), None)):
                        return self._short(i)
        who = self.speaker(s) if near else None
        if who:
            return camel(words(who), 3)
        g = self.new.get(g, g)
        return title(g, "OBJ_EVENT_GFX_") if g.startswith("OBJ_EVENT_GFX_") else "Person"

    def _root(self, label, base, role, number=False, whole=None) -> None:
        if label not in self.blocks:
            return
        if base is None or label.startswith(("Shared_", "Upc_")):
            base = "Shared" if label.startswith(("Shared_", "Upc_")) or base is None and label.startswith("Upc") else base or re.split("_(?:%s)_" % "|".join(KINDS), label)[0]
            base, whole = self.new.get(base + "_Frlg", base).removesuffix("_Frlg"), None
        me = label if label not in self.new else self.new[label]
        if AUTO.search(label) and label not in self.new:
            if whole:
                me = self.name(label, whole)
            elif number and not self._title(label):
                i = 1
                while f"{base}_EventScript_{role}{i}" in self.taken:
                    i += 1
                me = self.name(label, f"{base}_EventScript_{role}{i}")
            else:
                me = self._piece(label, base, role + (self._title(label) if number else ""))
        self._leads(label, base, me)

    def _title(self, label: str) -> str:
        """What a sign or a scene is about: its first words."""
        for n in self.reach(label, 4):
            if self._is_text(n):
                w = [w for w in words(re.sub(r"^[A-Z .'\-]{2,14}: ", "", self.said(n)))]
                return camel(w, 3, 20)
        return ""

    def _leads(self, label: str, base: str, me: str) -> None:
        stem = me
        for n in self.reach(label)[1:]:
            if AUTO.search(n) and n not in self.new:
                b = "Shared" if n.startswith("Shared_") else base
                self._piece(n, b, stem.split("_EventScript_")[-1] if "_EventScript_" in stem else stem.removeprefix(base + "_"), below=True)

    def _piece(self, n: str, base: str, role: str, below: bool = False) -> str:
        cs = self.blocks[n]
        first = cs[0][0] if cs else ""
        if first == ".string":
            w = words(re.sub(r"^[A-Z][A-Z0-9 .'\-]{1,14}: ", "", self.said(n)))
            return self.name(n, f"{base}_Text_{camel(w) or 'Blank'}")
        if "_Movement_" in n:
            return self.name(n, f"{base}_Movement_{self._steps(cs)}")
        if "_Mart_" in n:
            return self.name(n, f"{base}_Mart_{role or 'Items'}")
        if "_Braille_" in n:
            return self.name(n, f"{base}_Braille_{role or 'Text'}")
        return self.name(n, f"{base}_EventScript_{role}{('_' if role else '') + self._does(cs) if below or not role else ''}")

    @staticmethod
    def _steps(cs) -> str:
        runs = []
        for c, _ in cs:
            if c == "step_end":
                break
            c = "raw_step" if c.startswith(".") else c
            if runs and runs[-1][0] == c:
                runs[-1][1] += 1
            else:
                runs.append([c, 1])
        out = "".join("".join(w.capitalize() for w in c.split("_")) + (str(k) if k > 1 else "") for c, k in runs[:3])
        return (out or "None") + ("Etc" if len(runs) > 3 else "")

    @staticmethod
    def _short(const: str) -> str:
        return title(re.sub(r"_CUSTOM(?:_\d+)?$", "", const.replace("_UPC_", "_")).split("_", 1)[1], "")

    def _does(self, cs) -> str:
        for c, a in cs:
            if c in ("givemon", "giveegg") and a:
                return "Give" + self._short(a[0]) if a[0].startswith("SPECIES_") else "GiveMon"
            if c.startswith("trainerbattle"):
                return "Battle"
            if c == "setwildbattle" and a:
                return "Battle" + self._short(a[0])
            if c == "additem" and a and a[0].startswith("ITEM_"):
                return "Give" + self._short(a[0])
            if c == "removeitem" and a and a[0].startswith("ITEM_"):
                return "Take" + self._short(a[0])
            if c == "pokemart":
                return "Shop"
            if c.startswith("warp") and a and a[0].startswith("MAP_"):
                return "Warp"
        for c, a in cs:
            if c in ("msgbox", "message") and a and self._is_text(a[0]):
                w = words(re.sub(r"^[A-Z][A-Z0-9 .'\-]{1,14}: ", "", self.said(a[0])))
                return camel([x for x in w if x.lower() not in SMALL] or w, 3, 20) or "Talk"
        names = {c for c, _ in cs}
        if names <= {"end", "return", "release", "releaseall", "closemessage", "nop"}:
            return "End"
        if names <= PLUMBING:
            return "Check"
        if "setmetatile" in names:
            return "ChangeTiles"
        if names & {"addobject", "removeobject", "setobjectxyperm", "setobjectxy", "setobjectmovementtype"}:
            return "PlacePeople"
        if "applymovement" in names:
            return "Move"
        if "special" in names or "specialvar" in names:
            return "Special"
        if names & {"setvar", "setflag", "clearflag", "addvar", "copyvar", "setorcopyvar"}:
            return "Remember"
        return "Next"

    # ---- variables and flags ---------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _num(s) -> int | None:
        return int(s, 0) if isinstance(s, str) and re.fullmatch(r"0[xX][0-9A-Fa-f]+|\d+", s) else None

    def name_numbers(self) -> None:
        where = {}
        for old in sorted(self.hack_maps):
            for r in self._scripts_of(old, self.maps[old]):
                for n in self.reach(r):
                    where.setdefault(n, set()).add(old)
        var_maps, flag_maps, scene, hides, gives = defaultdict(set), defaultdict(set), defaultdict(Counter), {}, {}
        for n, cs in self.blocks.items():
            for i, (c, a) in enumerate(cs):
                for k in VAR_AT.get(c, ()):
                    if k < len(a) and (v := self._num(a[k])) and 0x4000 <= v < 0x8000:
                        var_maps[v] |= where.get(n, {None})
                        if c == "map_script_2":
                            scene[v][n] += 1
                if c in FLAG_AT and a and (v := self._num(a[0])):
                    flag_maps[v] |= where.get(n, {None})
                    if c == "setflag":
                        got = next((x[0] for cc, x in cs if cc in ("givemon", "additem", "giveitem") and x and x[0].startswith(("SPECIES_", "ITEM_"))), None)
                        if got:
                            gives.setdefault(v, []).append(got.replace("_UPC_", "_").split("_", 1)[1])
        self.used_var, self.used_flag = var_maps, flag_maps
        for old in sorted(self.hack_maps):
            base = snake(self.new.get(old, old).removesuffix("_Frlg"))
            for o in self.maps[old].get("object_events") or []:
                if (v := self._num(o.get("flag"))):
                    hides.setdefault(v, []).append((base, snake(self._who(o))))
                    flag_maps[v].add(old)
            for x in [x for t in self._table(f"{old}_MapScripts") if (x := t) in self.blocks]:
                for c, a in self.blocks[x]:
                    if c == "map_script_2" and (v := self._num(a[0])) and v >= 0x4000:
                        scene[v][base] += 10
            for e in self.maps[old].get("coord_events") or []:
                if (v := self._num(e.get("var"))) and v >= 0x4000:
                    scene[v][base] += 3
                    var_maps[v].add(old)
        short = lambda m: snake(self.new.get(m, m).removesuffix("_Frlg"))
        for v in sorted(var_maps):
            s = [(k, x) for x, k in scene[v].items() if x in {short(m) for m in self.hack_maps}]
            if s:
                k, x = max(s, key=lambda t: (t[0], t[1]))
                n = f"VAR_MAP_SCENE_{x}" if len(s) <= 2 else ""
            else:
                n = f"VAR_{short(next(iter(var_maps[v])))}_STATE" if len(var_maps[v]) == 1 and None not in var_maps[v] else ""
            self.raw["vars"][v] = self.free(n or f"VAR_0x{v:X}")
        for v in sorted(flag_maps):
            if v in hides:
                b, w = hides[v][0]
                same = {x[1] for x in hides[v]}
                n = f"FLAG_HIDE_{b}_{w}" if len(same) == 1 else f"FLAG_HIDE_{b}_{w}_AND_OTHERS"
            elif v in gives and len(set(gives[v])) == 1:
                n = f"FLAG_GOT_{gives[v][0]}"
            elif len(flag_maps[v]) == 1 and None not in flag_maps[v]:
                n = f"FLAG_{short(next(iter(flag_maps[v])))}_EVENT"
            else:
                n = ""
            self.raw["flags"][v] = self.free(n or f"FLAG_0x{v:X}")

    # ---- notes -----------------------------------------------------------------------------------------------------------------------------
    def _now(self, w: str) -> str:
        return self.new.get(w, w)

    def _story(self, label: str) -> list[str]:
        """What a script does, all that it leads to included."""
        does, sets, said = [], [], ""
        for n in self.reach(label, 80):
            if self._is_text(n):
                if not said:
                    said = self.said(n)
                continue
            for c, a in self.blocks[n]:
                a0 = a[0] if a else ""
                if c.startswith("trainerbattle") and a0.startswith("TRAINER_"):
                    does.append(f"battle with {a0}")
                elif c == "setwildbattle":
                    a0 = self._now(a0)
                    does.append(f"wild battle with {a0} at level {a[1]}" if len(a) > 1 else f"wild battle with {a0}")
                elif c == "givemon" and a0:
                    does.append(f"gives {self._now(a0)}")
                elif c == "additem":
                    does.append(f"gives {self._now(a0)}")
                elif c == "removeitem":
                    does.append(f"takes {self._now(a0)}")
                elif c == "pokemart":
                    does.append("opens a shop")
                elif c.startswith("warp") and a0.startswith("MAP_"):
                    does.append(f"warps to {self._now(a0)}")
                elif c in ("setflag", "clearflag") and a0:
                    v = self._num(a0)
                    sets.append(("sets " if c == "setflag" else "clears ") + (self.raw["flags"].get(v) or a0))
                elif c == "setvar" and len(a) > 1 and not a0.startswith("VAR_0x8") and (self._num(a0) or 0) < 0x8000:
                    sets.append(f"{self.raw['vars'].get(self._num(a0)) or a0} = {a[1]}")
        out = []
        if said:
            out.append("Says: " + (said if len(said) <= 90 else said[:87].rsplit(" ", 1)[0] + "..."))
        for head, l in (("Does: ", does), ("Remembers: ", sets)):
            l = list(dict.fromkeys(l))
            if l:
                out.append(head + ", ".join(l[:6]) + (f" and {len(l) - 6} more" if len(l) > 6 else ""))
        return out

    def note(self, label, how: str) -> None:
        if label in self.blocks and how not in self.notes.get(label, []) and not self._is_text(label):
            if label not in self.notes:
                self.notes[label] = [how] + self._story(label)
            elif len(self.notes[label]) < 8:
                self.notes[label].insert(1, how)

    def write_notes(self) -> None:
        rows = []
        dirs = {"up": "north", "down": "south", "left": "west", "right": "east"}
        for new, old in sorted(self.now.items()):
            if old not in self.hack_maps:
                continue
            m = self.maps[old]
            for o in m.get("object_events") or []:
                self.note(o.get("script"), f"{'Talk to' if 'BALL' not in str(o.get('graphics_id')) else 'Pick up'} {self._now(str(o.get('local_id') or self._who(o)))} at {o.get('x')}, {o.get('y')} in {new}.")
            for e in m.get("coord_events") or []:
                v = self.raw["vars"].get(self._num(e.get("var"))) or e.get("var")
                self.note(e.get("script"), f"Step on {e.get('x')}, {e.get('y')} in {new}" + (f" while {v} is {e.get('var_value')}." if v and v != "0" else "."))
            for e in m.get("bg_events") or []:
                self.note(e.get("script"), f"Press A at {e.get('x')}, {e.get('y')} in {new}.")
            for c, a in self.blocks.get(f"{old}_MapScripts", []):
                if c == "map_script" and len(a) > 1:
                    for cc, b in self.blocks.get(a[1], []):
                        if cc == "map_script_2" and len(b) > 2:
                            v = self.raw["vars"].get(self._num(b[0])) or b[0]
                            self.note(b[2], f"{'Starts by itself' if 'FRAME' in a[0] else 'Runs on arrival'} in {new} while {v} is {b[1]}.")
                    if "TABLE" not in a[0]:
                        self.note(a[1], {"MAP_SCRIPT_ON_LOAD": "Runs when the map is drawn", "MAP_SCRIPT_ON_TRANSITION": "Runs on the way into the map",
                                         "MAP_SCRIPT_ON_RESUME": "Runs each time the map comes back on screen"}.get(a[0], "Runs by itself") + f" ({new}).")
            sec = m.get("region_map_section") or ""
            goes = [f"{self._now(c['map'])} ({dirs.get(c['direction'], c['direction'])})" for c in m.get("connections") or []]
            goes += list(dict.fromkeys(self._now(w["dest_map"]) for w in m.get("warp_events") or []))
            count = ", ".join(f"{len(m[k])} {one if len(m[k]) == 1 else many}" for k, one, many in (("object_events", "person or thing", "people and things"), ("coord_events", "trigger tile", "trigger tiles"),
                                                                                                  ("bg_events", "sign or hidden spot", "signs and hidden spots")) if m.get(k))
            fights = sorted({title(a[0], "TRAINER_") for r in self._scripts_of(old, m) for n in self.reach(r) for c, a in self.blocks.get(n, []) if c.startswith("trainerbattle") and a and a[0].startswith("TRAINER_")})
            head = [f"{new.removesuffix('_Frlg')}. Place on the map: {self.places.get(sec) or sec or 'none'}."]
            if count:
                head.append(f"Has {count}.")
            if goes:
                head.append("Leads to " + ", ".join(goes[:8]) + (f" and {len(goes) - 8} more." if len(goes) > 8 else "."))
            if fights:
                head.append("Trainers: " + ", ".join(fights[:10]) + (f" and {len(fights) - 10} more." if len(fights) > 10 else "."))
            if old.startswith("Upc"):
                head.append(f"Map {re.sub('[A-Za-z]', '', old.removeprefix('UpcMap').removesuffix('_Frlg')).replace('_', '.')} in the original ROM (group.number).")
            elif new != old:
                head.append(f"In the slot of the original game's {old.removesuffix('_Frlg')}.")
            self.heads[f"data/maps/{old}/scripts.inc"] = head
            rows.append((new, self.places.get(sec) or sec, count, ", ".join(fights[:4]) + (" ..." if len(fights) > 4 else ""), old if new != old else ""))
        line = lambda *c: "| " + " | ".join(str(x).replace("|", "/") for x in c) + " |"
        v, f = self.raw["vars"], self.raw["flags"]
        g = [f"# {self.game}: a guide to the source", "",
             "Made by the Upgrade Project (https://github.com/xbaconator9000x/Pokemon-Upgrade-Project) on pokeemerald-expansion.", "",
             "This folder holds the maps, text and pictures of the game it was made from. It is for your own use: check with whoever made that game before you share any of it.", "",
             "## Building it", "", "Set up pokeemerald-expansion as `INSTALL.md` says, then run " + ("`make firered -j4 RELEASE=1`" if any(n.endswith("_Frlg") for n in self.hack_maps) else "`make -j4 RELEASE=1`") + " in this folder.", "",
             "## How to read the names", "",
             "Names and notes were worked out from the game itself: what a town is called, who is talking, what a script gives. They say what happens, not why its author did it.", "",
             "- A map's people and warps are in `data/maps/<name>/map.json`, its scripts and text in `scripts.inc` next to it. Both open in Porymap, or in PokéBacon Studio on a phone.",
             *(["- `Shared_...` scripts are used by more than one map and are in " + ", ".join(f"`{n}`" for _, n in self.shared) + "."] if self.shared else []),
             "- `OBJ_EVENT_GFX_CUSTOM_12` is a picture the game drew itself where nothing says who it is. The number is its number in the original.",
             "- `FLAG_0x1042` and `VAR_0x6079` are used in several places without one clear job. Rename them once you know what they do.",
             "- Code whose names start with `Upc` was added by the converter to carry over something the engine doesn't have.", "",
             f"## Maps ({len(rows)})", "", line("Map", "Place", "Has", "Trainers", "Was"), line(*["---"] * 5), *(line(*r) for r in rows), "",
             f"## Variables ({len(v)})", "", line("Name", "Number", "Used in"), line("---", "---", "---"), *(line(n, hex(k), self._spots(self.used_var[k])) for k, n in v.items()), "",
             f"## Flags ({len(f)})", "", line("Name", "Number", "Used in"), line("---", "---", "---"), *(line(n, hex(k), self._spots(self.used_flag[k])) for k, n in f.items()), ""]
        self.guide = "\n".join(g)

    def _spots(self, maps) -> str:
        l = sorted(self._now(m) for m in maps if m)
        return ", ".join(l[:4]) + (f" and {len(l) - 4} more" if len(l) > 4 else "") if l else "shared code"

    # ---- writing ---------------------------------------------------------------------------------------------------------------------------
    def _numbers(self, line: str) -> str:
        m = re.match(r"(\s+)(\w+)(\s+)(.*)$", line)
        if not m or (m[2] not in VAR_AT and m[2] not in FLAG_AT):
            return line
        a = m[4].split(",")
        for k in VAR_AT.get(m[2], ()) or (FLAG_AT[m[2]],):
            if k < len(a) and (v := self._num(a[k].strip())) is not None and (n := self.raw["vars" if m[2] in VAR_AT else "flags"].get(v)):
                a[k] = a[k].replace(a[k].strip(), n)
        return m[1] + m[2] + m[3] + ",".join(a)

    def run(self) -> "Names":
        self.load()
        self.shared = [(f, f"data/scripts/{n}") for f, n in (("data/scripts/upc_shared_frlg.inc", "shared_by_maps_frlg.inc"), ("data/scripts/upc_scripts.inc", "shared_by_maps.inc")) if f in self.text]
        self.paths += self.shared
        self.name_maps()
        self.name_own()
        self.name_pictures()
        self.name_scripts()
        self.name_numbers()
        self.write_notes()
        self.new = {a: b for a, b in self.new.items() if a != b}
        paths = sorted(self.paths, key=lambda p: -len(p[0]))
        whole = dict(paths)
        for f in self.files:
            to = whole.get(f) or next((whole[d] + f[len(d):] for d in (f.rsplit("/", i)[0] for i in range(1, f.count("/"))) if d in whole), None)
            if to:
                self.moved[f] = to
        # a path in a file is put right by its folder or its own name; the longest first, so that upc_1 leaves upc_12 alone
        inside = re.compile("|".join(re.escape(a) + (r"(?=/)" if "." not in a.rsplit("/", 1)[1] else "") for a, _ in paths)) if paths else None
        word = re.compile(r"(?<![\w/.])[A-Za-z_]\w*(?!\w)")
        for f, t in self.text.items():
            out = t
            if inside and "/" in out:
                out = inside.sub(lambda m: whole[m[0]], out)
            scripts = f.startswith("data/") and f.endswith((".inc", ".s"))
            if scripts:
                lines, done = [], set()
                for line in out.split("\n"):
                    m = LABEL.match(line) if line and line[0] not in " \t@#." else None
                    if m and m[1] in self.notes and m[1] not in done:
                        done.add(m[1])
                        lines += ["@ " + x for x in self.notes[m[1]]]
                    lines.append(line if m or ".string" in line else self._numbers(line))
                out = "\n".join([*("@ " + h for h in self.heads.get(f, [])), *([""] if f in self.heads else []), *lines])
                out = "\n".join(l if l.lstrip().startswith((".string", "@")) else word.sub(lambda m: self.new.get(m[0], m[0]), l) for l in out.split("\n"))
            else:
                if f.startswith("data/maps/") and f.endswith("map.json"):
                    out = re.sub(r'("(flag|var)": ")(\w+)(")', lambda m: m[1] + (self.raw["flags" if m[2] == "flag" else "vars"].get(self._num(m[3])) or m[3]) + m[4], out)
                out = word.sub(lambda m: self.new.get(m[0], m[0]), out)
            if f in ("include/constants/flags.h", "include/constants/vars.h"):
                kind = "flags" if "flags" in f else "vars"
                own = "".join(f"#define {n:<60} 0x{v:X}\n" for v, n in self.raw[kind].items())
                at = out.rstrip().rfind("#endif")
                out = f"{out[:at]}// What the game added, named after where it is used.\n{own}\n{out[at:]}" if own else out
            if out != t or f in self.moved:
                self.texts[self.moved.get(f, f)] = out
        self.texts["SOURCE_GUIDE.md"] = self.guide
        self.texts[".histignore"] = ""                        # the engine won't build a folder without git unless this is there
        return self


def wanted(f: str) -> bool:
    return not f.startswith(("upc-reports/", "build/", ".git/", ".upc-pristine/")) and f != "upc_selftest.json" and not re.search(r"\.o$|^[^/]*\.(?:gba|elf|map|sym|sav)$", f)


def folder_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "-", name).strip("-.") or "source"


def _hidden(tree) -> list[str]:
    import subprocess
    r = subprocess.run(["git", "-C", str(tree), "-c", "core.quotepath=off", "ls-files", "-oi", "--exclude-standard"], capture_output=True, text=True)
    return [f for f in r.stdout.split("\n") if f and not f.startswith("build/")]


def note_hidden(tree, to) -> None:
    """Before the build: the files git ignores that are there already, so not made by it."""
    from pathlib import Path
    if (Path(tree) / ".git").exists() and Path(to).parent.is_dir() and not Path(to).exists():
        Path(to).write_text("\n".join(_hidden(tree)) + "\n")


def listed(tree) -> list[str]:
    """The files of a tree on disk that are source: what git ignores is what a build makes, but for the raw pictures the converter wrote (note_hidden)."""
    import subprocess
    from pathlib import Path
    tree = Path(tree)
    if (tree / ".git").exists():
        out = subprocess.run(["git", "-C", str(tree), "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split("\n")
        noted = tree / "upc-reports/source-files.txt"
        out += noted.read_text().split("\n") if noted.is_file() else [f for f in _hidden(tree) if "upc" in f and f.startswith(("graphics/", "data/", "sound/")) and not f.endswith(".inc")]
        files = {f for f in out if f and (tree / f).is_file()}
    else:
        files = {p.relative_to(tree).as_posix() for p in tree.rglob("*") if p.is_file()}
    return sorted(f for f in files if wanted(f))


def tidy_tree(tree, out=None, name: str = "") -> Names:
    """The tidied copy of a tree on disk in `out`, built things and git left out; without `out` nothing is written."""
    import shutil
    from pathlib import Path
    tree = Path(tree)
    n = Names(listed(tree), lambda f: (tree / f).read_text(), name or tree.name).run()
    if out:
        for f in n.files:
            to = Path(out) / n.moved.get(f, f)
            to.parent.mkdir(parents=True, exist_ok=True)
            if n.moved.get(f, f) not in n.texts:
                shutil.copy2(tree / f, to)
        for f, t in n.texts.items():
            (Path(out) / f).parent.mkdir(parents=True, exist_ok=True)
            (Path(out) / f).write_text(t)
            if f in n.files:
                shutil.copymode(tree / f, Path(out) / f)
    return n


# ---- the zip ---------------------------------------------------------------------------------------------------------------------------------
def zip_source(out, names: Names, get, engine=None, same=frozenset(), folder: str = "source", only=None) -> int:
    """The tidied source as a zip. `get(path)` -> bytes. With `engine` (the engine's own zip) the files in `same`, which are still as they are in there, are copied
    over packed as they are: that saves a phone minutes and most of the memory. `only`: nothing but these."""
    import struct
    import zipfile
    import zlib
    want = {names.moved.get(f, f): f for f in names.files}
    packed, top = {}, ""
    z = zipfile.ZipFile(engine) if engine else None
    if z:
        top = z.namelist()[0].split("/")[0] + "/"
        packed = {i.filename[len(top):]: i for i in z.infolist()}
    ends, at = [], 0
    with open(out, "wb") as w:
        def add(path: str, data, method: int, crc: int, size: int, mode: int) -> None:
            nonlocal at
            name = (f"{folder}/{path}" if folder else path).encode()
            if size >= 1 << 32 or at >= 1 << 32:
                raise ValueError("too big for a zip")
            head = struct.pack("<HHHHHIIIHH", 20, 0x800, method, 0, 0x5B21, crc, len(data), size, len(name), 0)
            ends.append(b"PK\1\2" + struct.pack("<H", 0x314) + head + struct.pack("<HHHII", 0, 0, 0, mode << 16, at) + name)
            w.write(b"PK\3\4" + head + name)
            w.write(data)
            at += 30 + len(name) + len(data)
        for path in sorted(set(want) | set(names.texts) if only is None else only):
            old = want.get(path)
            i = packed.get(old)
            mode = (i.external_attr >> 16 if i else 0) or 0o100644
            if path not in names.texts and i and old in same:
                z.fp.seek(i.header_offset)
                h = z.fp.read(30)
                z.fp.seek(i.header_offset + 30 + int.from_bytes(h[26:28], "little") + int.from_bytes(h[28:30], "little"))
                add(path, z.fp.read(i.compress_size), i.compress_type, i.CRC, i.file_size, mode)
                continue
            data = names.texts[path].encode() if path in names.texts else bytes(get(old))
            c = zlib.compressobj(6, zlib.DEFLATED, -15)
            small = c.compress(data) + c.flush()
            add(path, *((small, 8) if len(small) < len(data) else (data, 0)), zlib.crc32(data), len(data), mode)
        start = at
        for e in ends:
            w.write(e)
            at += len(e)
        many = min(len(ends), 0xFFFF)
        if len(ends) > 0xFFFF:                              # more files than the old kind of zip can count
            w.write(b"PK\6\6" + struct.pack("<QHHIIQQQQ", 44, 45, 45, 0, 0, len(ends), len(ends), at - start, start))
            w.write(b"PK\6\7" + struct.pack("<IQI", 0, at, 1))
        w.write(b"PK\5\6" + struct.pack("<HHHHIIH", 0, 0, many, many, at - start, start, 0))
    return len(ends)


GITHUB = "upc-github"


def zip_github(out, names: Names, get, same, engine_files, commit: str, target: str, name: str) -> int:
    """What the engine hasn't got, small enough for one upload to GitHub, with what the workflow there needs to put the rest to it and build the game
    (data/github). `same`: the files that are still as they are in the engine; `engine_files`: all of the engine's."""
    import json
    from pathlib import Path
    there = Path(__file__).parent / "data" / "github"
    want = {names.moved.get(f, f): f for f in names.files}
    paths, file = set(want) | set(names.texts), folder_name(name)
    about = {"name": name, "file": file, "target": target, "engine": "rh-hideout/pokeemerald-expansion", "commit": commit,
             "gone": sorted(f for f in engine_files if f not in paths and not f.startswith(".github/"))}
    trainers = "`src/data/trainers.party`" if target == "emerald" else "`src/data/trainers_frlg.party`"
    names.texts |= {f"{GITHUB}/{n}": (there / n).read_text("utf-8") for n in ("unpack.py", "build.sh")}
    names.texts[f"{GITHUB}/game.json"] = json.dumps(about, indent=1, ensure_ascii=False) + "\n"
    names.texts["README.md"] = (there / "README.md").read_text("utf-8").replace("{name}", name).replace("{file}", file).replace("{trainers}", trainers)
    only = {p for p in paths | set(names.texts) if (p in names.texts or want[p] != p or p not in same) and not p.startswith(".github/")}
    return zip_source(out, names, get, folder="", only=only)


def target(files) -> str:
    return "emerald" if ".upc-emerald" in files else "leafgreen" if ".upc-leafgreen" in files else "firered"


def save_github(tree, out, name: str = "") -> int:
    """`upc source TREE OUT.zip --github`"""
    import subprocess
    from pathlib import Path
    tree, name = Path(tree), name or Path(tree).name
    git = lambda *a: subprocess.run(["git", "-C", str(tree), "-c", "core.quotepath=off", *a], capture_output=True, text=True, check=True).stdout
    commit = git("rev-parse", "HEAD").strip()
    engine = {f for f in git("ls-tree", "-r", "--name-only", commit).split("\n") if f}
    other = set(git("diff", "--name-only", "HEAD").split("\n"))          # git's own comparison: some files have other line ends on disk
    n = tidy_tree(tree, None, name)
    same = engine - other
    count = zip_github(out, n, lambda f: (tree / f).read_bytes(), same, engine, commit, target(n.files), name)
    print(f"{out}: {count} files, {Path(out).stat().st_size / 1e6:.1f} MB. docs/source.md says how to put it on GitHub")
    return 0


def save(tree, out, name: str = "", github: bool = False) -> int:
    """`upc source TREE OUT`: OUT is a zip, or a new folder."""
    from pathlib import Path
    if github:
        return save_github(tree, out, name)
    tree, out = Path(tree), Path(out)
    if out.suffix.lower() == ".zip":
        n = tidy_tree(tree, None, name)
        count = zip_source(out, n, lambda f: (tree / f).read_bytes(), folder=folder_name(name or tree.name))
    else:
        if out.exists() and any(out.iterdir()):
            print(f"error: {out} isn't empty")
            return 2
        n = tidy_tree(tree, out, name)
        count = len(set(n.files) | set(n.texts))
    print(f"{out}: {count} files, {len(n.new) + sum(map(len, n.raw.values()))} names, notes on {len(n.notes)} scripts and {len(n.heads)} maps. Start with SOURCE_GUIDE.md")
    return 0
