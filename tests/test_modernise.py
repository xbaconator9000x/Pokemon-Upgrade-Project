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
