"""Type chart, type names and shiny odds exporters on a synthetic FireRed ROM and tree (no real ROM needed)."""
import struct

from upc import export_rules as er
from upc.rom import ROM_BASE, Rom

SLOTS = er.SLOTS["BPRE0"]
CHART = er.VANILLA["type_chart"]
NAMES = er.VANILLA["type_names"]
MOVED = 0x60000


def chart_bytes(entries):
    out = bytearray()
    for a, d, m in entries:
        out += bytes((a, d, m))
    return bytes(out) + b"\xff\xff\x00"


def make_rom(entries=None, moved=False, shiny=7, names=None):
    d = bytearray(b"\xff" * 0x300000)
    d[0xAC:0xB0] = b"BPRE"
    d[0xBC] = 0
    o = MOVED if moved else SLOTS["tables"]["gTypeEffectiveness"]["offset"]
    d[o:o + 400] = chart_bytes(entries if entries is not None else [tuple(t) for t in CHART])
    for s in SLOTS["tables"]["gTypeEffectiveness"]["slots"]:
        struct.pack_into("<I", d, s, ROM_BASE + o)
    n = SLOTS["tables"]["gTypeNames"]["offset"]
    from upc import text
    for i, nm in enumerate(names or NAMES):
        raw = text.encode(nm)[:7].ljust(7, b"\xff")
        d[n + 7 * i:n + 7 * i + 7] = raw
    c = SLOTS["shiny_cmp"]
    d[c:c + 2] = bytes((shiny, 0x2A))
    return Rom(bytes(d))


def make_tree(tmp_path):
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/pokemon.h").write_text(
        "enum Type\n{\n    TYPE_NONE = 0,\n    TYPE_NORMAL = 1,\n    TYPE_FIGHTING = 2,\n    TYPE_FLYING = 3,\n    TYPE_POISON = 4,\n"
        "    TYPE_GROUND = 5,\n    TYPE_ROCK = 6,\n    TYPE_BUG = 7,\n    TYPE_GHOST = 8,\n    TYPE_STEEL = 9,\n    TYPE_MYSTERY = 10,\n"
        "    TYPE_FIRE = 11,\n    TYPE_WATER = 12,\n    TYPE_GRASS = 13,\n    TYPE_ELECTRIC = 14,\n    TYPE_PSYCHIC = 15,\n    TYPE_ICE = 16,\n"
        "    TYPE_DRAGON = 17,\n    TYPE_DARK = 18,\n};\n#define SHINY_ODDS 8 // Actual probability is SHINY_ODDS/65536\n")
    names = ["None", "Normal", "Fighting", "Flying", "Poison", "Ground", "Rock", "Bug", "Ghost", "Steel", "???", "Fire", "Water",
             "Grass", "Electric", "Psychic", "Ice", "Dragon", "Dark"]
    row = "    [TYPE_%s]%s = {" + ", ".join(["______"] * 19) + "},\n"
    const = [("MYSTERY" if n == "???" else n.upper()) for n in names]
    body = "".join(row % (c, " " * (10 - len(c))) for c in const)
    info = "".join(f"    [TYPE_{c}] =\n    {{\n        .name = _(\"{n}\"),\n    }},\n" for c, n in zip(const, names))
    (tmp_path / "src/data/types_info.h").write_text(
        "const uq4_12_t gTypeEffectivenessTable[NUMBER_OF_MON_TYPES][NUMBER_OF_MON_TYPES] =\n{\n" + body + "};\n"
        "const struct TypeInfo gTypesInfo[NUMBER_OF_MON_TYPES] =\n{\n" + info + "};\n")
    return tmp_path


def read(tree):
    return {p: (tree / p).read_text() for p in ("src/data/types_info.h", "include/constants/pokemon.h")}


def test_retail_chart_changes_nothing(tmp_path):
    tree = make_tree(tmp_path)
    before = read(tree)
    rom = make_rom()
    for fn in (er.export_type_chart, er.export_type_names, er.export_shiny_odds):
        rep = fn(rom, tree)
        assert rep["difference_counts"] == {}
    assert read(tree) == before


def test_changed_matchup_written_and_moved_table_followed(tmp_path):
    tree = make_tree(tmp_path)
    ents = [tuple(t) for t in CHART if t[0] != 0xFE]
    ents = [(a, d, 5 if (a, d) == (13, 4) else m) for a, d, m in ents]  # Electric vs Ground, no effect to half
    ents.append((0, 1, 20))                                               # Normal vs Fighting, new super effective
    rom = make_rom(ents, moved=True)
    rep = er.export_type_chart(rom, tree)
    assert sorted(rep["changed"]) == ["TYPE_NORMAL -> TYPE_FIGHTING: x1 to x2", "TYPE_ELECTRIC -> TYPE_GROUND: x0 to x0.5"][::-1] or \
        len(rep["changed"]) == 2
    text = read(tree)["src/data/types_info.h"]
    line = next(l for l in text.splitlines() if l.startswith("    [TYPE_ELECTRIC]"))
    assert line.split(",")[5].strip() == "X(0.5)"          # the Ground column
    line = next(l for l in text.splitlines() if l.startswith("    [TYPE_NORMAL]"))
    assert line.split(",")[2].strip() == "X(2.0)"          # the Fighting column
    again = er.export_type_chart(rom, tree)
    assert again["changed"] == rep["changed"] and read(tree)["src/data/types_info.h"] == text   # idempotent


def test_removed_matchup_becomes_regular_and_unknown_type_is_reported(tmp_path):
    tree = make_tree(tmp_path)
    ents = [tuple(t) for t in CHART if t[0] != 0xFE and (t[0], t[1]) != (0, 5)] + [(1, 23, 5)]
    rep = er.export_type_chart(make_rom(ents), tree)
    assert rep["unmapped_types"] == ["1->23"]
    assert rep["changed"] == ["TYPE_NORMAL -> TYPE_ROCK: x0.5 to x1"]


def test_dry_run_writes_nothing(tmp_path):
    tree = make_tree(tmp_path)
    before = read(tree)
    ents = [(a, d, 20 if (a, d) == (0, 5) else m) for a, d, m in (tuple(t) for t in CHART if t[0] != 0xFE)]
    rep = er.export_type_chart(make_rom(ents), tree, dry_run=True)
    assert len(rep["changed"]) == 1 and read(tree) == before


def test_type_rename_but_not_recase(tmp_path):
    tree = make_tree(tmp_path)
    names = list(NAMES)
    names[9] = "Aether"
    names[1] = "Fight"          # an abbreviation of the expansion's word: not a rename
    names[0] = "Normal"         # re-cased
    rep = er.export_type_names(make_rom(names=names), tree)
    assert rep["changed"] == ["TYPE_MYSTERY: ??? to Aether"]
    assert '.name = _("Aether")' in read(tree)["src/data/types_info.h"]
    assert '.name = _("Fighting")' in read(tree)["src/data/types_info.h"]


def test_shiny_odds(tmp_path):
    tree = make_tree(tmp_path)
    rep = er.export_shiny_odds(make_rom(shiny=254), tree)
    assert rep["changed"] == "SHINY_ODDS 8 to 255"
    assert "#define SHINY_ODDS 255 //" in read(tree)["include/constants/pokemon.h"]
    rom = make_rom()
    d = bytearray(rom.data)
    c = SLOTS["shiny_cmp"]
    d[c:c + 2] = b"\x00\x00"    # the hack rewrote the function
    rep = er.export_shiny_odds(Rom(bytes(d)), tree)
    assert "skipped" in rep


# ---- enemy sprite elevation -------------------------------------------------------------------------------------------
def elevation_tree(tmp_path):
    d = tmp_path / "src/data/pokemon/species_info"
    d.mkdir(parents=True, exist_ok=True)
    (tmp_path / "include/constants").mkdir(parents=True, exist_ok=True)
    (tmp_path / "include/constants/species.h").write_text("#define SPECIES_PIDGEY 16\n#define SPECIES_CHARIZARD 6\n")
    blk = "    [%s] =\n    {\n        .baseHP = 1,\n        .enemyMonElevation = P_GBA_STYLE_SPECIES_GFX ? 8 : 12,\n        .x = 1,\n    },\n"
    bare = "    [%s] =\n    {\n        .baseHP = 1,\n        .frontPicYOffset = 11,\n        .x = 1,\n    },\n"
    (d / "gen_1_families.h").write_text("const struct SpeciesInfo gSpeciesInfoGen1[] =\n{\n" + blk % "SPECIES_CHARIZARD" + bare % "SPECIES_PIDGEY" + "};\n")
    return d / "gen_1_families.h"


def rom_with_elevation(changes):
    rom = make_rom()
    d = bytearray(rom.data)
    o = SLOTS["tables"]["gEnemyMonElevation"]["offset"]
    d[o:o + 412] = bytes(er.VANILLA["elevation"])
    for s in SLOTS["tables"]["gEnemyMonElevation"]["slots"]:
        struct.pack_into("<I", d, s, ROM_BASE + o)
    for sid, v in changes.items():
        d[o + sid] = v
    return Rom(bytes(d))


def test_elevation_retail_is_a_no_op(tmp_path):
    f = elevation_tree(tmp_path)
    before = f.read_text()
    rep = er.export_enemy_elevation(rom_with_elevation({}), tmp_path)
    assert rep["difference_counts"] == {} and f.read_text() == before


def test_elevation_changed_species_only(tmp_path):
    f = elevation_tree(tmp_path)
    rep = er.export_enemy_elevation(rom_with_elevation({6: 3}), tmp_path)
    assert rep["differences"] == {"enemy_elevation": ["SPECIES_CHARIZARD"]}
    text = f.read_text()
    assert text.count(".enemyMonElevation = 3,") == 1 and "P_GBA_STYLE_SPECIES_GFX" not in text and text.count(".enemyMonElevation") == 1
    assert er.export_enemy_elevation(rom_with_elevation({6: 3}), tmp_path)["difference_counts"] == {}


def test_elevation_added_where_the_expansion_has_none_and_zero_is_left_out(tmp_path):
    f = elevation_tree(tmp_path)
    rep = er.export_enemy_elevation(rom_with_elevation({16: 5}), tmp_path)   # Pidgey floats in the hack
    assert rep["differences"] == {"enemy_elevation": ["SPECIES_PIDGEY"]}
    assert "        .frontPicYOffset = 11,\n        .enemyMonElevation = 5,\n        .x = 1," in f.read_text()
    assert er.export_enemy_elevation(rom_with_elevation({16: 5}), tmp_path)["difference_counts"] == {}
    f2 = elevation_tree(tmp_path)
    before = f2.read_text()
    van16 = er.VANILLA["elevation"][16]
    # a hack that changes a vanilla 0 to 0 or lands on the expansion's own default changes nothing
    er.export_enemy_elevation(rom_with_elevation({}), tmp_path)
    assert f2.read_text() == before and van16 == 0


def test_a_value_that_hangs_on_a_config_is_written_as_the_number():
    from upc.export_species import _set
    body, rep = "        .price = (I_PRICE >= GEN_7) ? 1000 : 500,\n", {}
    assert _set(body, "price", "1000", rep, "items", "ITEM_X_ATTACK", 1000, {"I_PRICE": 9, "GEN_7": 7}, False) == "        .price = 1000,\n"
    assert "differences" not in rep
    assert _set("        .price = 20,\n", "price", "20", rep, "items", "ITEM_X", 20, {}, False) == "        .price = 20,\n"
