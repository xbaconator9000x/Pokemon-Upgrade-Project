"""Moves, items and abilities a hack made up: each gets an entry of its own in the port, so trainers, learnsets, shops and scripts that
name them keep them. The entry starts as a frame here; the ordinary exporters then fill in numbers, texts, effects and icons, because
the shared id -> constant table now has a constant for the id."""
from __future__ import annotations

import re
import shutil
import struct
from collections import Counter
from pathlib import Path

from . import firered, firered_data as fd, species_names, text
from .export import TABLES
from .rom import Rom

# the animation a made-up move borrows: per type, for a physical, a special and a status move
ANIMS = {
    "NORMAL": "Pound Swift Growl", "FIGHTING": "KarateChop AuraSphere BulkUp", "FLYING": "WingAttack AirSlash FeatherDance", "POISON": "PoisonJab SludgeBomb ToxicSpikes",
    "GROUND": "Earthquake EarthPower MudSport", "ROCK": "RockSlide PowerGem RockPolish", "BUG": "XScissor BugBuzz StringShot", "GHOST": "ShadowClaw ShadowBall Curse",
    "STEEL": "IronHead FlashCannon IronDefense", "MYSTERY": "ShadowForce HyperBeam CosmicPower", "FIRE": "FlameWheel Flamethrower SunnyDay", "WATER": "AquaTail Surf RainDance",
    "GRASS": "VineWhip EnergyBall Growth", "ELECTRIC": "ThunderPunch Thunderbolt Charge", "PSYCHIC": "ZenHeadbutt Psychic CalmMind", "ICE": "IcePunch IceBeam Haze",
    "DRAGON": "DragonClaw DragonPulse DragonDance", "DARK": "Crunch DarkPulse NastyPlot", "FAIRY": "PlayRough Moonblast Charm"}
SPECIAL_TYPES = {"FIRE", "WATER", "GRASS", "ELECTRIC", "PSYCHIC", "ICE", "DRAGON", "DARK"}
CATEGORY = ("PHYSICAL", "SPECIAL", "STATUS")


def constants(prefix: str, names: dict[int, str], have: set[str]) -> dict[int, str]:
    out = {}
    for i, n in names.items():
        k = f"{prefix}UPC_" + (re.sub(r"_+", "_", re.sub(r"[^A-Z0-9]", "_", re.sub(r"(?<=[a-z])(?=[A-Z])", " ", n).upper())).strip("_") or str(i))
        while k in have or k in out.values():
            k += f"_{i}"
        out[i] = k
    return out


def _quote(s: str) -> str:
    return s.replace("\\", "").replace('"', "”")


def _split_byte(rom: Rom, base: int) -> int | None:
    """Which byte of the move entry holds physical/special/status, for hacks that have the split."""
    n = firered.MOVE_STRUCT
    for k in (10, 9, 11):
        c = Counter(rom.u8(base + i * n + k) for i in range(1, 355))
        if set(c) == {0, 1, 2} and min(c.values()) > 20:
            return k
    return None


def add_moves(rom: Rom, tree: Path, names: dict[int, str]) -> dict:
    from .export_species import ST
    hdr, info = tree / "include/constants/moves.h", tree / "src/data/moves_info.h"
    h, t = hdr.read_text(), info.read_text()
    at, end = h.find("    MOVES_COUNT_GEN9,"), t.find("    // Z-Moves\n")
    if not names or at < 0 or end < 0:
        return {}
    rows = {m["id"]: m for m in firered.read_moves(rom, max(names) + 1)}
    names = {i: n for i, n in names.items() if rows[i]["type"] != 255}           # a name without data is an empty place in the table
    new = constants("MOVE_", names, set(re.findall(r"\bMOVE_\w+", h)))
    base, blocks = firered.anchor_moves(rom), []
    k = _split_byte(rom, base)
    anims = set(re.findall(r"^gBattleAnimMove_(\w+)::", (tree / "data/battle_anim_scripts.s").read_text(), re.M))
    for i, c in new.items():
        m, ty = rows[i], ST["types"].get(str(rows[i]["type"]), "TYPE_NORMAL")
        kind = ty[len("TYPE_"):]
        cat = rom.u8(m["offset"] + k) if k else 2 if not m["power"] else int(kind in SPECIAL_TYPES)
        cat = 2 if not m["power"] else min(cat, 1)
        anim = ANIMS.get(kind, ANIMS["NORMAL"]).split()[cat]
        blocks.append(f"    [{c}] =\n    {{\n        .name = COMPOUND_STRING(\"{_quote(names[i])}\"),\n        .description = COMPOUND_STRING(\"-\"),\n"
                      f"        .effect = {'EFFECT_HIT' if m['power'] else 'EFFECT_DO_NOTHING'},\n        .power = {m['power']},\n        .type = {ty},\n        .accuracy = {m['accuracy']},\n"
                      f"        .pp = {m['pp']},\n        .target = TARGET_SELECTED,\n        .priority = {m['priority']},\n        .category = DAMAGE_CATEGORY_{CATEGORY[cat]},\n"
                      f"        .battleAnimScript = gBattleAnimMove_{anim if anim in anims else 'Pound'},\n    }},\n\n")
        TABLES["moves"][str(i)] = c
    hdr.write_text(h[:at] + "    // UPC: the hack's own moves\n" + "".join(f"    {c},\n" for c in new.values()) + h[at:])
    info.write_text(t[:end] + "".join(blocks) + t[end:])
    return {names[i]: c for i, c in new.items()}


POCKETS = {1: ("POCKET_ITEMS", "ITEM_TYPE_UNCATEGORIZED"), 2: ("POCKET_KEY_ITEMS", "ITEM_TYPE_UNCATEGORIZED"), 3: ("POCKET_ITEMS", "ITEM_TYPE_UNCATEGORIZED"),
           4: ("POCKET_ITEMS", "ITEM_TYPE_UNCATEGORIZED"), 5: ("POCKET_BERRIES", "ITEM_TYPE_UNCATEGORIZED")}


def add_items(rom: Rom, tree: Path, names: dict[int, str]) -> dict:
    """The use of a new item is that of a known item with the same use routine in the hack (a stone, a potion); a new key item just is one."""
    from .export_species import _blocks
    hdr, info = tree / "include/constants/items.h", tree / "src/data/items.h"
    h, t = hdr.read_text(), info.read_text()
    at, end = h.rfind("    ITEMS_COUNT,"), t.rfind("};\n")
    if at < 0 or end < 0 or not names and fd.num_tm(rom) <= 100:
        return {}
    tms = max(0, fd.num_tm(rom) - 100)            # the expansion has items for 100 TMs
    items = {x["id"]: x for x in firered.read_items(rom, firered.item_count(rom))}
    used = len(re.findall(r"^    ITEM_\w+ = \d+,", h, re.M))
    count = max([int(x) for x in re.findall(r"^    ITEM_\w+ = (\d+),", h, re.M)], default=used)
    if tms:
        i = h.index("\n", h.index("    ITEM_HM08 = ")) + 1
        h = h[:i] + "".join(f"    ITEM_TM{101 + k} = {count + 1 + k},\n" for k in range(tms)) + h[i:]
        m = re.search(r"^    \[ITEM_TM100\] =\n    \{\n.*?^    \},\n", t, re.S | re.M)
        t = t[:m.end()] + "".join("\n" + m[0].replace("TM100", f"TM{101 + k}") for k in range(tms)) + t[m.end():]
        count += tms
        for i, x in items.items():
            n = x["name"].strip()
            if x["pocket"] == 4 and n[:2] == "TM" and n[2:].isdigit():
                TABLES["items"][str(i)] = f"ITEM_TM{int(n[2:]):02d}"
        at, end = h.rfind("    ITEMS_COUNT,"), t.rfind("};\n")
    dropped = sorted(names)[max(0, 1022 - count):]            # the held item field has 10 bits
    names = {i: n for i, n in names.items() if i not in dropped}
    new = constants("ITEM_", names, set(re.findall(r"\bITEM_\w+", h)))
    bodies = {n: t[a:b] for n, a, b in _blocks(t, "ITEM_")}
    like: dict[tuple, str] = {}
    for i, x in items.items():
        b = bodies.get(TABLES["items"].get(str(i), ""))
        if b and x["field_use_ptr"] and i not in names:
            like.setdefault((x["field_use_ptr"], x["type"]), b)
    gfx, ghdr = tree / "src/data/graphics/items.h", tree / "include/graphics.h"
    decl, ext, blocks = "", "", []
    for i, c in new.items():
        x = items[i]
        b = like.get((x["field_use_ptr"], x["type"]), "")
        pick = lambda f: (m[1].strip() if (m := re.search(rf"^        \.{f} = (.*?),[ \t]*$", b, re.M)) else None)
        pocket, sort = POCKETS.get(x["pocket"], POCKETS[1])
        use, kind, effect = pick("fieldUseFunc") or "ItemUseOutOfBattle_CannotUse", pick("type") or "ITEM_USE_BAG_MENU", pick("effect")
        if x["pocket"] == 2 and use == "ItemUseOutOfBattle_EvolutionStone":
            use, kind, effect = "ItemUseOutOfBattle_CannotUse", "ITEM_USE_BAG_MENU", None
        sym = "Upc" + "".join(w.capitalize() for w in c[len("ITEM_UPC_"):].split("_"))
        low = "upc_" + c[len("ITEM_UPC_"):].lower()
        for d, e in (("icons", "png"), ("icon_palettes", "pal")):
            src = tree / f"graphics/items/{d}/question_mark.{e}"
            if src.exists():
                shutil.copyfile(src, tree / f"graphics/items/{d}/{low}.{e}")
        decl += (f'const u32 gItemIcon_{sym}[] = INCGFX_U32("graphics/items/icons/{low}.png", ".4bpp.smol");\n'
                 f'const u16 gItemIconPalette_{sym}[] = INCGFX_U16("graphics/items/icon_palettes/{low}.pal", ".gbapal");\n')
        ext += f"extern const u32 gItemIcon_{sym}[];\nextern const u16 gItemIconPalette_{sym}[];\n"
        blocks.append(f"\n    [{c}] =\n    {{\n        .name = ITEM_NAME(\"{_quote(names[i])}\"),\n        .price = {x['price']},\n        .description = COMPOUND_STRING(\"?????\"),\n"
                      + ("        .importance = 1,\n" if x["pocket"] == 2 else "") + f"        .pocket = {pocket},\n        .sortType = {sort},\n        .type = {kind},\n        .fieldUseFunc = {use},\n"
                      + (f"        .effect = {effect},\n" if effect else "") + f"        .iconPic = gItemIcon_{sym},\n        .iconPalette = gItemIconPalette_{sym},\n    }},\n")
        TABLES["items"][str(i)] = c
    hdr.write_text(h[:at] + "    // UPC: the hack's own items\n" + "".join(f"    {c} = {count + 1 + k},\n" for k, c in enumerate(new.values())) + "\n" + h[at:].replace("    ITEMS_COUNT,", f"    ITEMS_COUNT = {count + 1 + len(new)},", 1))
    info.write_text(t[:end] + "".join(blocks) + t[end:])
    with gfx.open("a") as f:
        f.write("\n// UPC: the hack's own items\n" + decl)
    g = ghdr.read_text()
    j = g.rindex("#endif")
    ghdr.write_text(g[:j] + "// UPC: the hack's own items\n" + ext + "\n" + g[j:])
    return {**{names[i]: c for i, c in new.items()}, **({"dropped (no room)": len(dropped)} if dropped else {})}


def add_abilities(rom: Rom, tree: Path, names: dict[int, str]) -> dict:
    """Name and description; what it does is upc/new_abilities.py's."""
    from .export_species import ST
    hdr, info = tree / "include/constants/abilities.h", tree / "src/data/abilities.h"
    h, t = hdr.read_text(), info.read_text()
    at, end = h.find("    ABILITIES_COUNT_GEN9,"), t.rfind("};\n")
    if not names or at < 0 or end < 0:
        return {}
    new = constants("ABILITY_", names, set(re.findall(r"\bABILITY_\w+", h)))
    table = struct.unpack_from("<I", rom.data, 0x1C4)[0] - 0x08000000 if rom.game_code in ("BPRE", "BPGE") else -1
    blocks = ""
    for i, c in new.items():
        p = rom.ptr_at(table + 4 * i) if 0 < table < rom.size - 4096 else None
        e = rom.data.find(b"\xff", p) if p is not None else -1
        d = text.to_source(rom.data[p:e + 1])[0] if p is not None and 0 < e - p < 80 else "-"
        blocks += f"\n    [{c}] =\n    {{\n        .name = _(\"{_quote(names[i])}\"),\n        .description = COMPOUND_STRING(\"{d}\"),\n        .aiRating = 1,\n    }},\n"
        ST["abilities"][str(i)] = c
    hdr.write_text(h[:at] + "    // UPC: the hack's own abilities\n" + "".join(f"    {c},\n" for c in new.values()) + h[at:])
    info.write_text(t[:end] + blocks + t[end:])
    return {names[i]: c for i, c in new.items()}


def _without_evolutions(body: str) -> str:
    """Drop `.evolutions = EVOLUTION(...)`, which may run over lines with an #if between its entries."""
    m = re.search(r"^ {8}\.evolutions = .*?(?=^ {8}\.|^ {4}\},)", body, re.S | re.M)
    if not m:
        return body
    marks = re.findall(r"^ *#(?:if|el|endif)[^\n]*\n", m[0], re.M)
    even = sum(" #if" in " " + x.strip() for x in marks) == sum("#endif" in x for x in marks) and not (marks and "#if" not in marks[0])
    return body[:m.start()] + ("" if even else "".join(marks)) + body[m.end():]


def add_species(rom: Rom, tree: Path, lost: dict[int, str], names: dict[int, str]) -> dict:
    """A species or form of the hack's own is a copy of the species it is a form of, with pictures and learnsets of its own to fill in."""
    from .export_species import _blocks
    hdr, gfx = tree / "include/constants/species.h", tree / "src/data/graphics/pokemon.h"
    h, g = hdr.read_text(), gfx.read_text()
    at = h.find("    // Add any custom species between here")
    if not lost or at < 0:
        return {}
    files = {f: f.read_text() for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h"))}
    # the whole entry, from its `[SPECIES_X] =` to its closing brace
    where = {n: (f, t.rfind(f"    [{n}]", 0, a), b + len("\n    },\n")) for f, t in files.items() for n, a, b in _blocks(t, "SPECIES_")}
    from .export_species import aliases
    al = aliases(tree, "species.h", "SPECIES_")
    own = {i: n for i, n in names.items() if i in lost}
    new = constants("SPECIES_", own, set(re.findall(r"\bSPECIES_\w+", h)))
    learn = [f for d in ("level_up_learnsets", ".") for f in sorted((tree / "src/data/pokemon" / d).glob("gen_*.h" if d != "." else "egg_moves.h"))]
    texts = {f: f.read_text() for f in learn}
    add_to: dict[Path, list[tuple[int, str]]] = {}
    decl, made, rep = "", [], {}
    for i, c in new.items():
        base = al.get(lost[i], lost[i]) or "SPECIES_DITTO"
        if base not in where:
            if lost[i]:
                TABLES["species"][str(i)] = lost[i]        # its block is written by a macro: the form stays the species
            continue
        f, a, b = where[base]
        body = files[f][a:b]
        stem = "Upc" + "".join(w.capitalize() for w in c[len("SPECIES_UPC_"):].split("_"))
        low = "upc_" + c[len("SPECIES_UPC_"):].lower()
        body = re.sub(r"\[" + base + r"\]", f"[{c}]", body, count=1)
        body = re.sub(r"^#if P_GENDER_DIFFERENCES.*?^#endif.*?\n", "", body, flags=re.S | re.M)
        body = _without_evolutions(body)
        body = re.sub(r"^ +\.(formSpeciesIdTable|formChangeTable|frontPicFemale|backPicFemale|frontPicSizeFemale|backPicSizeFemale|frontPicYOffsetFemale|backPicYOffsetFemale|paletteFemale|shinyPaletteFemale|iconSpriteFemale) = [^\n]*,\n", "", body, flags=re.M)
        body = re.sub(r'\.speciesName = _\("[^"]*"\)', f'.speciesName = _("{_quote(names[i])}")', body)
        for sym in sorted(set(re.findall(r"\bgMon(?:FrontPic|BackPic|Palette|ShinyPalette|Icon)_\w+", body))):
            kind = sym[:sym.index("_")]
            lines = re.findall(rf"^ *(const u(?:8|16|32) ){sym}(\[\] = INCGFX_\w+\(\")(graphics/[^\"]+)(\".*)$", g, re.M)
            pick = next((x for x in lines if "_gba." in x[2]), lines[0] if lines else None)
            if pick is None or not (tree / pick[2]).exists():
                continue
            dst = f"graphics/pokemon/{low}/{Path(pick[2]).name}"
            (tree / dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(tree / pick[2], tree / dst)
            body = re.sub(rf"\b{sym}\b", f"{kind}_{stem}", body)
            decl += f"{pick[0]}{kind}_{stem}{pick[1]}{dst}{pick[3]}\n"
        for sym in sorted(set(re.findall(r"\bs\w+(?:LevelUpLearnset|EggMoveLearnset)\b", body))):
            if sym == "sNoneEggMoveLearnset":
                continue
            other = "s" + stem + ("LevelUpLearnset" if sym.endswith("LevelUpLearnset") else "EggMoveLearnset")
            for p, t in texts.items():
                for m in re.finditer(rf"^static const [^\n]*\b{sym}\[\] = \{{.*?^\}};\n", t, re.S | re.M):
                    add_to.setdefault(p, []).append((m.end(), "\n" + m[0].replace(sym, other, 1)))
            body = re.sub(rf"\b{sym}\b", other, body)
        add_to.setdefault(f, []).append((b, "\n" + body.rstrip("\n") + "\n"))
        TABLES["species"][str(i)] = c
        species_names.RENUMBERED[i] = c
        made.append(c)
        rep[f"{i} {names[i]}"] = f"{c} (from {base})"
    for p, puts in add_to.items():
        t = files.get(p) or texts[p]
        for pos, s in sorted(puts, reverse=True):
            t = t[:pos] + s + t[pos:]
        p.write_text(t)
    hdr.write_text(h[:at] + "    // UPC: the hack's own species and forms\n" + "".join(f"    {c},\n" for c in made) + h[at:])
    gfx.write_text(g.rstrip("\n") + "\n\n// UPC: the hack's own species and forms\n" + decl)
    return rep


def add(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    lost = species_names.UNMATCHED
    rep = {k: len(v) for k, v in lost.items()}
    if dry_run:
        return {"would_add": rep}
    tree = Path(tree)
    out = {"moves": add_moves(rom, tree, lost.get("moves", {})), "items": add_items(rom, tree, lost.get("items", {}))}
    out["species"] = add_species(rom, tree, dict(species_names.LOST), species_names.hack_names(rom))
    abilities = add_abilities(rom, tree, lost.get("abilities", {}))
    from . import new_abilities
    out["abilities"] = {"names": abilities, **new_abilities.apply(tree, abilities)}
    return out
