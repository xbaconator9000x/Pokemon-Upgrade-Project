"""--modernise: a species the hack left as vanilla is skipped; one the hack edited at all keeps its whole hack list."""
from upc import export_learnsets as el


def test_same_as_base_per_species(monkeypatch):
    base = {1: [(1, 10), (5, 11)], 2: [(1, 10)], 3: [(1, 10)]}
    monkeypatch.setattr(el, "BASE", object())
    reader = lambda rom: base  # noqa: E731 - both ROMs read through the same stub
    hack = {1: [(1, 10), (5, 11)],            # untouched: skipped, keeps modern learnset
            2: [(1, 10), (7, 99)],            # one move added: kept whole
            3: [(1, 10)], 4: [(1, 33)]}       # 3 untouched; 4 has no vanilla entry: kept
    assert el._same_as_base(reader, hack) == {1, 3}


def test_no_base_skips_nothing(monkeypatch):
    monkeypatch.setattr(el, "BASE", None)
    assert el._same_as_base(lambda r: {}, {1: []}) == set()


def test_a_species_at_another_number_is_compared_with_itself(monkeypatch):
    from upc import export_learnsets as el, species_names as sn
    t = dict(sn.TABLES0["species"])
    monkeypatch.setitem(sn.TABLES, "species", t)
    monkeypatch.setitem(sn.OWN, "species", {30})
    t["249"] = "SPECIES_PLUSLE"
    t["353"] = "SPECIES_ARTICUNO"
    t["26"] = "SPECIES_KLEAVOR"
    assert sn.before("species", 249) == 353 and sn.before("species", 25) == 25
    assert sn.before("species", 26) is None and sn.before("species", 30) is None
    monkeypatch.setattr(el, "BASE", object())
    was = {25: [26], 353: [], 1: [2], 249: [9]}
    same = el._same_as_base(lambda _: was, {25: [26], 1: [2], 249: []}, lambda v: {"species": v})
    assert same == {1, 249}              # Pikachu's 26 is no longer Raichu; 249 has what FireRed's Plusle has
