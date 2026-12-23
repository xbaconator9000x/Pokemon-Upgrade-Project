"""Slice 1 exporter, part 2: names, descriptions and dex data.

  species   .speciesName, .categoryName, .description (dex text), .height, .weight, .bodyColor, .itemCommon, .itemRare,
            dex picture scale and offsets
  moves     .name, .description
  items     .name, .description

Text policy. The expansion modernised capitalisation and some wording, FireRed stores names in capitals. A text is
compared on its letters and digits only (case, spaces, punctuation and line breaks ignored), and left alone when that
matches, so a vanilla ROM changes nothing but real wording differences. A text that differs is written from the ROM:
names in title case (`BULBASAUR` becomes `Bulbasaur`, hyphen and space start a new word), descriptions as the ROM has them
with its line breaks. Strings the expansion builds from macros (a `BINDING_TURNS` define inside a description) cannot be
compared and are counted as `unparsed`, never overwritten.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import firered, firered_data as fd, species_names
from .export import TABLES
from .export_learnsets import _diff, _finish, _maps, _species_blocks
from .export_species import _blocks, _set, aliases, config_values
from .rom import Rom

BODY_COLORS = ["RED", "BLUE", "YELLOW", "GREEN", "BLACK", "BROWN", "PURPLE", "GRAY", "WHITE", "PINK"]
LIT = r'"(?:[^"\\]|\\.)*"'


def norm(s: str) -> str:
    s = re.sub(r"\\[nplk]", "", s)
    return "".join(c for c in s.lower() if c.isalnum() or c in "♂♀")


def title(name: str) -> str:
    """FireRed capitals to the expansion's title case: first letter of each word, after space or hyphen."""
    out, up = [], True
    for c in name:
        out.append(c.upper() if up else c.lower())
        up = c in " -"
    return "".join(out)


def _quote(s: str) -> str:
    return s.replace('"', '\\"')


def _lines(text: str, indent: str) -> str:
    parts = text.split("\\n")
    lits = [f'"{_quote(p)}\\n"' for p in parts[:-1]] + [f'"{_quote(parts[-1])}"']
    return ("\n" + indent).join(lits)


def text_field(body: str, field: str, wrap: str, want: str, rep: dict, name: str, dry: bool, multiline: bool) -> str:
    """Set `.field = WRAP("...")` in a block body to the ROM text unless the words already agree."""
    pat = re.compile(r"(\." + field + r"\s*=\s*" + re.escape(wrap) + r"\()\s*((?:" + LIT + r"\s*)+)\)")
    m = pat.search(body)
    if not m:
        if re.search(r"\." + field + r"\s*=", body):
            rep["unparsed"] = rep.get("unparsed", 0) + 1
        return body
    cur = "".join(re.findall(LIT, m[2]))
    cur = "".join(x[1:-1] for x in re.findall(LIT, m[2])).replace('\\"', '"')
    if norm(cur) == norm(want):
        return body
    _diff(rep, field, name)
    if dry:
        return body
    indent = " " * 12
    new = m[1] + ("\n" + indent + _lines(want, indent) if multiline and "\\n" in want else f'"{_quote(want)}"') + ")"
    return body[:m.start()] + new + body[m.end():]


def _item_line(body: str, field: str, want: str | None, rep: dict, name: str, dry: bool, anchor: str) -> str:
    m = re.search(r"^( +)\." + field + r"\s*=\s*(\w+),[ \t]*\n", body, re.M)
    cur = m[2] if m else None
    if cur == want or (cur is None and want is None):
        return body
    _diff(rep, field, name)
    if dry:
        return body
    if m and want:
        return body[:m.start(2)] + want + body[m.end(2):]
    if m:
        return body[:m.start()] + body[m.end():]
    a = re.search(r"^( +)\." + anchor + r"\s*=.*\n", body, re.M)
    if not a:
        return body
    return body[:a.end()] + f"{a[1]}.{field} = {want},\n" + body[a.end():]


def export_species_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    env = config_values(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    to_dex = fd.read_species_to_dex(rom)
    dex = fd.read_dex_entries(rom)
    roms = {}
    for s in firered.read_species(rom, firered.NUM_SPECIES):
        n = sp(s["id"])
        if n:
            roms[n] = s
    seen = set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            s = roms.get(name)
            if s is None:
                continue
            seen.add(name)
            body = text[a:b]
            d = dex.get(to_dex[s["id"]]) if s["id"] < len(to_dex) else None
            body = text_field(body, "speciesName", "_", s["name"].title() if False else title(s["name"]), rep, name, dry_run, False)
            if d:
                body = text_field(body, "categoryName", "_", title(d["category"]), rep, name, dry_run, False)
                body = text_field(body, "description", "COMPOUND_STRING", d["description"], rep, name, dry_run, True)
                for field, key in (("height", "height"), ("weight", "weight"), ("pokemonScale", "pokemon_scale"),
                                   ("pokemonOffset", "pokemon_offset"), ("trainerScale", "trainer_scale"),
                                   ("trainerOffset", "trainer_offset")):
                    body = _set(body, field, str(d[key]), rep, "species", name, d[key], env, dry_run)
            color = BODY_COLORS[s["color_flip"] & 0x7F] if (s["color_flip"] & 0x7F) < len(BODY_COLORS) else None
            if color:
                cur = re.search(r"\.bodyColor\s*=\s*(\w+)", body)
                if cur and cur[1] != "BODY_COLOR_" + color:
                    _diff(rep, "bodyColor", name)
                    if not dry_run:
                        body = body.replace(cur[0], ".bodyColor = BODY_COLOR_" + color)
            body = _item_line(body, "itemCommon", it(s["held_item1"]) if s["held_item1"] else None, rep, name, dry_run, "expYield")
            body = _item_line(body, "itemRare", it(s["held_item2"]) if s["held_item2"] else None, rep, name, dry_run, "expYield")
            out.append(text[pos:a] + body)
            pos = b
        out.append(text[pos:])
        if not dry_run and "".join(out) != text:
            f.write_text("".join(out))
    rep["species_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(roms) - seen)
    return _finish(rep)


def _table_text(rom, tree, header, prefix, path, rom_rows, rep, dry, name_wrap, field_name="name"):
    """Shared walker for moves and items: rows is {tree name: (rom name, description or None)}."""
    text = path.read_text()
    out, pos, seen = [], 0, set()
    for name, a, b in _blocks(text, prefix):
        row = rom_rows.get(name)
        if row is None:
            continue
        seen.add(name)
        body = text[a:b]
        if row[0] is not None:
            body = text_field(body, "name", name_wrap, title(row[0]), rep, name, dry, False)
        if row[1] is not None:
            body = text_field(body, "description", "COMPOUND_STRING", row[1], rep, name, dry, True)
        out.append(text[pos:a] + body)
        pos = b
    out.append(text[pos:])
    if not dry and "".join(out) != text:
        path.write_text("".join(out))
    return seen


def export_moves_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    count = firered.move_count(rom)
    desc = fd.read_move_descriptions(rom, count)
    rows = {}
    for m in firered.read_moves(rom, count):
        n = mv(m["id"])
        if n and (m["id"] < firered.NUM_MOVES or n.startswith("MOVE_UPC_")):
            rows[n] = (None if m["id"] in species_names.SHORTENED.get("moves", ()) else m["name"], desc.get(m["id"]))
    seen = _table_text(rom, tree, "moves.h", "MOVE_", tree / "src/data/moves_info.h", rows, rep, dry_run, "COMPOUND_STRING")
    rep["moves_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(rows) - seen)
    return _finish(rep)


def export_items_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    desc = fd.read_item_descriptions(rom)
    rows = {}
    for i in firered.read_items(rom, firered.item_count(rom)):
        n = it(i["id"])
        if i["id"] >= firered.NUM_ITEMS and not (n or "").startswith("ITEM_UPC_"):
            continue
        if n and i["name"] and not i["name"].startswith("?"):
            rows[n] = (None if i["id"] in species_names.SHORTENED.get("items", ()) else i["name"], desc.get(i["id"]))
    seen = _table_text(rom, tree, "items.h", "ITEM_", tree / "src/data/items.h", rows, rep, dry_run, "ITEM_NAME")
    rep["items_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(rows) - seen)
    return _finish(rep)


def export_classes(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Trainer class names and prize money: the FRLG lines of gTrainerClasses in src/battle_main.c."""
    tree = Path(tree)
    rep: dict = {"unmapped": []}
    path = tree / "src/battle_main.c"
    text = path.read_text()
    classes = {}
    for cid, c in fd.read_trainer_classes(rom).items():
        label = TABLES["trainer_class"].get(str(cid))
        if not label:
            rep["unmapped"].append(f"class {cid}")
            continue
        classes["TRAINER_CLASS_" + label.upper().replace(" ", "_")] = c
    seen = set()

    pat = re.compile(r"(\." + field + r"\s*=\s*" + re.escape(wrap) + r"\()\s*((?:" + LIT + r"\s*)+)\)")
    m = pat.search(body)
    if not m:
        if re.search(r"\." + field + r"\s*=", body):
            rep["unparsed"] = rep.get("unparsed", 0) + 1
        return body
    cur = "".join(re.findall(LIT, m[2]))
    cur = "".join(x[1:-1] for x in re.findall(LIT, m[2])).replace('\\"', '"')
    if norm(cur) == norm(want):
        return body
    _diff(rep, field, name)
    if dry:
        return body
    indent = " " * 12
    new = m[1] + ("\n" + indent + _lines(want, indent) if multiline and "\\n" in want else f'"{_quote(want)}"') + ")"
    return body[:m.start()] + new + body[m.end():]


def _item_line(body: str, field: str, want: str | None, rep: dict, name: str, dry: bool, anchor: str) -> str:
    m = re.search(r"^( +)\." + field + r"\s*=\s*(\w+),[ \t]*\n", body, re.M)
    cur = m[2] if m else None
    if cur == want or (cur is None and want is None):
        return body
    _diff(rep, field, name)
    if dry:
        return body
    if m and want:
        return body[:m.start(2)] + want + body[m.end(2):]
    if m:
        return body[:m.start()] + body[m.end():]
    a = re.search(r"^( +)\." + anchor + r"\s*=.*\n", body, re.M)
    if not a:
        return body
    return body[:a.end()] + f"{a[1]}.{field} = {want},\n" + body[a.end():]


def export_species_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    env = config_values(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    to_dex = fd.read_species_to_dex(rom)
    dex = fd.read_dex_entries(rom)
    roms = {}
    for s in firered.read_species(rom, firered.NUM_SPECIES):
        n = sp(s["id"])
        if n:
            roms[n] = s
    seen = set()
    for f in sorted((tree / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        text = f.read_text()
        out, pos = [], 0
        for name, a, b in _blocks(text, "SPECIES_"):
            s = roms.get(name)
            if s is None:
                continue
            seen.add(name)
            body = text[a:b]
            d = dex.get(to_dex[s["id"]]) if s["id"] < len(to_dex) else None
            body = text_field(body, "speciesName", "_", s["name"].title() if False else title(s["name"]), rep, name, dry_run, False)
            if d:
                body = text_field(body, "categoryName", "_", title(d["category"]), rep, name, dry_run, False)
                body = text_field(body, "description", "COMPOUND_STRING", d["description"], rep, name, dry_run, True)
                for field, key in (("height", "height"), ("weight", "weight"), ("pokemonScale", "pokemon_scale"),
                                   ("pokemonOffset", "pokemon_offset"), ("trainerScale", "trainer_scale"),
                                   ("trainerOffset", "trainer_offset")):
                    body = _set(body, field, str(d[key]), rep, "species", name, d[key], env, dry_run)
            color = BODY_COLORS[s["color_flip"] & 0x7F] if (s["color_flip"] & 0x7F) < len(BODY_COLORS) else None
            if color:
                cur = re.search(r"\.bodyColor\s*=\s*(\w+)", body)
                if cur and cur[1] != "BODY_COLOR_" + color:
                    _diff(rep, "bodyColor", name)
                    if not dry_run:
                        body = body.replace(cur[0], ".bodyColor = BODY_COLOR_" + color)
            body = _item_line(body, "itemCommon", it(s["held_item1"]) if s["held_item1"] else None, rep, name, dry_run, "expYield")
            body = _item_line(body, "itemRare", it(s["held_item2"]) if s["held_item2"] else None, rep, name, dry_run, "expYield")
            out.append(text[pos:a] + body)
            pos = b
        out.append(text[pos:])
        if not dry_run and "".join(out) != text:
            f.write_text("".join(out))
    rep["species_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(roms) - seen)
    return _finish(rep)


def _table_text(rom, tree, header, prefix, path, rom_rows, rep, dry, name_wrap, field_name="name"):
    """Shared walker for moves and items: rows is {tree name: (rom name, description or None)}."""
    text = path.read_text()
    out, pos, seen = [], 0, set()
    for name, a, b in _blocks(text, prefix):
        row = rom_rows.get(name)
        if row is None:
            continue
        seen.add(name)
        body = text[a:b]
        if row[0] is not None:
            body = text_field(body, "name", name_wrap, title(row[0]), rep, name, dry, False)
        if row[1] is not None:
            body = text_field(body, "description", "COMPOUND_STRING", row[1], rep, name, dry, True)
        out.append(text[pos:a] + body)
        pos = b
    out.append(text[pos:])
    if not dry and "".join(out) != text:
        path.write_text("".join(out))
    return seen


def export_moves_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    count = firered.move_count(rom)
    desc = fd.read_move_descriptions(rom, count)
    rows = {}
    for m in firered.read_moves(rom, count):
        n = mv(m["id"])
        if n and (m["id"] < firered.NUM_MOVES or n.startswith("MOVE_UPC_")):
            rows[n] = (None if m["id"] in species_names.SHORTENED.get("moves", ()) else m["name"], desc.get(m["id"]))
    seen = _table_text(rom, tree, "moves.h", "MOVE_", tree / "src/data/moves_info.h", rows, rep, dry_run, "COMPOUND_STRING")
    rep["moves_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(rows) - seen)
    return _finish(rep)


def export_items_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    tree = Path(tree)
    sp, mv, it = _maps(rom, tree)
    rep: dict = {}
    desc = fd.read_item_descriptions(rom)
    rows = {}
    for i in firered.read_items(rom, firered.item_count(rom)):
        n = it(i["id"])
        if i["id"] >= firered.NUM_ITEMS and not (n or "").startswith("ITEM_UPC_"):
            continue
        if n and i["name"] and not i["name"].startswith("?"):
            rows[n] = (None if i["id"] in species_names.SHORTENED.get("items", ()) else i["name"], desc.get(i["id"]))
    seen = _table_text(rom, tree, "items.h", "ITEM_", tree / "src/data/items.h", rows, rep, dry_run, "ITEM_NAME")
    rep["items_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(rows) - seen)
    return _finish(rep)


def export_classes(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Trainer class names and prize money: the FRLG lines of gTrainerClasses in src/battle_main.c."""
    tree = Path(tree)
    rep: dict = {"unmapped": []}
    path = tree / "src/battle_main.c"
    text = path.read_text()
    classes = {}
    for cid, c in fd.read_trainer_classes(rom).items():
        label = TABLES["trainer_class"].get(str(cid))
        if not label:
            rep["unmapped"].append(f"class {cid}")
            continue
        classes["TRAINER_CLASS_" + label.upper().replace(" ", "_")] = c
    seen = set()

    def fix(m):
        c = classes.get(m[1])
        if c is None:
            return m[0]
        seen.add(m[1])
        name, money = m[2], m[3]
        new_name = name if norm(name) == norm(c["name"]) else c["name"]
        new_money = money if (c["money"] is None or (money and int(money) == c["money"])) else str(c["money"])
        if new_name != name:
            _diff(rep, "class_name", m[1])
        if new_money != money:
            _diff(rep, "class_money", m[1])
        if dry_run or (new_name == name and new_money == money):
            return m[0]
        return f'{m[1 - 1] if False else ""}[{m[1]}]{m[4]}{{ _("{new_name}"){", " + new_money if new_money else ""}{m[5]}}}'
    pat = re.compile(r'\[(TRAINER_CLASS_\w+_FRLG|TRAINER_CLASS_\w+)\](\s*=\s*)\{\s*_\("([^"]*)"\)(?:,\s*(\d+))?([^}]*)\}')

    def fix2(m):
        c = classes.get(m[1])
        if c is None:
            return m[0]
        seen.add(m[1])
        name, money = m[3], m[4]
        new_name = name if norm(name) == norm(c["name"]) else c["name"]
        new_money = money if (c["money"] is None or (money and int(money) == c["money"])) else str(c["money"])
        if new_name != name:
            _diff(rep, "class_name", m[1])
        if new_money != money:
            _diff(rep, "class_money", m[1])
        if dry_run or (new_name == name and new_money == money):
            return m[0]
        return f'[{m[1]}]{m[2]}{{ _("{new_name}"){", " + new_money if new_money else ""}{m[5]}}}'
    new = pat.sub(fix2, text)
    if not dry_run and new != text:
        path.write_text(new)
    rep["classes_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(classes) - seen)
    return _finish(rep)


def export_mapsec_names(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    """Region map section names (the `name` of each entry in region_map_sections.json)."""
    import json
    tree = Path(tree)
    rep: dict = {"unmapped": []}
    path = tree / "src/data/region_map/region_map_sections.json"
    data = json.loads(path.read_text())
    from .export_maps import T as MT
    by_id = {e["id"]: e for e in data["map_sections"]}
    changed = False
    for sid, name in fd.read_mapsec_names(rom).items():
        const = MT["mapsec"].get(str(sid))
        e = by_id.get(const)
        if e is None:
            rep["unmapped"].append(f"{sid} {name}")
            continue
        if norm(e.get("name", "")) != norm(name):
            _diff(rep, "mapsec_name", const)
            if not dry_run:
                e["name"] = name
                changed = True
    if changed:
        path.write_text(json.dumps(data, indent=2) + "\n")
    return _finish(rep)


def export_abilities_text(rom: Rom, tree: Path, dry_run: bool = False) -> dict:
    from .export_species import ST
    tree = Path(tree)
    rep: dict = {}
    rows = {}
    for i, a in fd.read_abilities(rom).items():
        const = ST["abilities"].get(str(i))
        if const and i:
            rows[const] = (a["name"], a["description"])
    seen = _table_text(rom, tree, "abilities.h", "ABILITY_", tree / "src/data/abilities.h", rows, rep, dry_run, "_")
    rep["abilities_matched"] = len(seen)
    rep["not_in_tree"] = sorted(set(rows) - seen)
    return _finish(rep)
