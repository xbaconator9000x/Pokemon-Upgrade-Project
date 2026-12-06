from pathlib import Path

from upc import prune_species as ps, romsize


def _tree(tmp: Path) -> Path:
    d = tmp / "src/data/pokemon/species_info"
    d.mkdir(parents=True)
    (d / "gen_1_families.h").write_text(
        "#if P_FAMILY_BULBASAUR\n    [SPECIES_BULBASAUR] =\n    {\n        .speciesName = _(\"Bulbasaur\"),\n    },\n"
        "    [SPECIES_IVYSAUR] =\n    {\n        .speciesName = _(\"Ivysaur\"),\n    },\n#endif //P_FAMILY_BULBASAUR\n\n"
        "#if P_FAMILY_RATTATA\n    [SPECIES_RATTATA] =\n    {\n        .speciesName = _(\"Rattata\"),\n    },\n#endif //P_FAMILY_RATTATA\n")
    (tmp / "include/config").mkdir(parents=True)
    (tmp / "include/config/species_enabled.h").write_text(
        "#define P_GEN_1_POKEMON TRUE\n#define P_FAMILY_BULBASAUR   P_GEN_1_POKEMON\n#define P_FAMILY_RATTATA     P_GEN_1_POKEMON\n")
    return tmp


def test_families_and_estimate(tmp_path):
    t = _tree(tmp_path)
    assert ps.families(t) == {"P_FAMILY_BULBASAUR": {"SPECIES_BULBASAUR", "SPECIES_IVYSAUR"}, "P_FAMILY_RATTATA": {"SPECIES_RATTATA"}}
    assert romsize.switched_off_species(t) == 0
    cfg = t / ps.CONFIG
    cfg.write_text(cfg.read_text().replace("P_FAMILY_BULBASAUR   P_GEN_1_POKEMON", "P_FAMILY_BULBASAUR   FALSE"))
    assert romsize.switched_off_species(t) == 2


def test_gens_and_parse(tmp_path):
    t = _tree(tmp_path)
    assert ps.family_gens(t) == {"P_FAMILY_BULBASAUR": 1, "P_FAMILY_RATTATA": 1}
    assert ps.parse_gens("4-6,9") == {4, 5, 6, 9}
    assert ps.parse_gens("all") == set(range(1, 10))
