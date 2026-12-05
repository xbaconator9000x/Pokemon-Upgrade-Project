"""Species past the retail 412: the count comes from the hack's tables, and their data lands on the matching species."""
import struct

from upc import export_learnsets as el, export_species, firered, firered_data as fd, species_names as sn, text
from upc.rom import Rom

NAMES, LEVEL_UP, EVOS, LIST = 0x1000, 0x8000, 0x10000, 0x20000


def _rom(names: dict[int, str], pointers: int, evo_slots: int = 5, evos: dict | None = None) -> Rom:
    d = bytearray(0x40000)
    for i in range(1, max(names) + 1):
        raw = text.encode(names.get(i, "Filler"))
        d[NAMES + 11 * i:NAMES + 11 * i + len(raw)] = raw
    for i in range(pointers):
        struct.pack_into("<I", d, LEVEL_UP + 4 * i, 0x08000000 + LIST)
    for sp, rows in (evos or {}).items():
        for k, row in enumerate(rows):
            struct.pack_into("<4H", d, EVOS + (sp * evo_slots + k) * 8, *row, 0)
    struct.pack_into("<I", d, 0x200, 0x08000000 + EVOS)
    return Rom(bytes(d))


def _anchors(monkeypatch):
    monkeypatch.setattr(firered, "anchor_species_names", lambda r: NAMES)
    monkeypatch.setattr(fd, "anchor_level_up", lambda r: LEVEL_UP)


STARTERS = {1: "Bulbasaur", 2: "Ivysaur", 3: "Venusaur", 4: "Charmander"}


def test_count_follows_the_names_table(monkeypatch):
    _anchors(monkeypatch)
    assert sn.species_count(_rom(STARTERS | {500: "Riolu"}, 501)) == 501


def test_count_is_bounded_by_the_level_up_table(monkeypatch):
    _anchors(monkeypatch)  # a vanilla names table runs into the move names: the pointer table says where species end
    assert sn.species_count(_rom(STARTERS | {800: "Pound"}, 412)) == 412


def test_count_never_below_retail(monkeypatch):
    _anchors(monkeypatch)
    assert sn.species_count(_rom(STARTERS, 100)) == 412


def _tree(tmp_path):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "src/data/pokemon/species_info").mkdir(parents=True)
    (tmp_path / "include/constants/species.h").write_text(
        "#define SPECIES_RIOLU 447\n#define SPECIES_LUCARIO 448\n#define SPECIES_LUCARIO_MEGA 900\n"
        "#define SPECIES_ALCREMIE_GMAX 901\n")
    (tmp_path / "src/data/pokemon/species_info/gen_4_families.h").write_text(
        '    [SPECIES_RIOLU] =\n    {\n        .speciesName = _("Riolu"),\n    },\n'
        '    [SPECIES_LUCARIO] =\n    {\n        .speciesName = _("Lucario"),\n    },\n'
        '    [SPECIES_ALCREMIE_GMAX] =\n    {\n        .speciesName = _("Alcremie"),\n    },\n')
    return tmp_path


def test_added_ids_skip_forms_and_battle_forms(tmp_path, monkeypatch):
    _anchors(monkeypatch)
    rom = _rom(STARTERS | {450: "Riolu", 451: "Lucario", 452: "Lucario", 453: "Alcremie", 454: "Mystery"}, 455)
    got = sn.data_ids(rom, _tree(tmp_path), lambda i: "SPECIES_BULBASAUR" if i == 1 else None, [454])
    assert got == {1: "SPECIES_BULBASAUR", 450: "SPECIES_RIOLU", 451: "SPECIES_LUCARIO"}


def test_a_family_macro_does_not_name_the_entry_before_it(tmp_path):
    tree = _tree(tmp_path)
    (tree / "src/data/pokemon/species_info/gen_6_families.h").write_text(
        '    [SPECIES_SCATTERBUG_X] = SCATTERBUG(),\n#define SPEWPA() { \\\n        .speciesName = _("Spewpa"), }\n')
    assert "spewpa" not in sn.tree_species(tree)


def test_sixteen_slot_evolution_table(monkeypatch):
    _anchors(monkeypatch)
    rom = _rom(STARTERS | {450: "Riolu"}, 451, 16,
               {1: [(4, 16, 2)], 2: [(4, 32, 3)], 450: [(1, 0, 451)]})
    got = fd.read_evolutions(rom)
    assert got[2] == [{"method": 4, "param": 32, "species": 3}]
    assert got[450] == [{"method": 1, "param": 0, "species": 451}]


def test_added_species_evolutions_and_unreadable_ones_are_kept(tmp_path, monkeypatch):
    _anchors(monkeypatch)
    tree = _tree(tmp_path)
    p = tree / "src/data/pokemon/species_info/gen_4_families.h"
    p.write_text(p.read_text().replace('_("Lucario"),\n', '_("Lucario"),\n        .evolutions = EVOLUTION({EVO_LEVEL, 9, SPECIES_RIOLU}),\n'))
    rom = _rom(STARTERS | {450: "Riolu", 451: "Lucario"}, 452, 16,
               {1: [(4, 16, 2)], 2: [(4, 32, 3)], 450: [(4, 20, 451), (254, 1, 451)], 451: [(34, 1, 450)]})
    rep = el.export_evolutions(rom, tree)
    out = p.read_text()
    assert "{EVO_LEVEL, 20, SPECIES_LUCARIO}" in out  # the Mega entry is not an evolution and does not block it
    assert "{EVO_LEVEL, 9, SPECIES_RIOLU}" in out     # an unknown method: the expansion's list stays
    assert rep["kept_from_expansion"] == ["SPECIES_LUCARIO"]


def test_teachables_left_alone_on_an_expanded_hack(tmp_path, monkeypatch):
    monkeypatch.setattr(fd, "read_level_up", lambda r: {450: []})
    rep = el.export_teachables(_rom(STARTERS, 100), tmp_path)
    assert "skipped" in rep
