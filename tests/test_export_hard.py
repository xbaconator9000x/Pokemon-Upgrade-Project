from upc import export_hard as h


def test_ai_names():
    assert "Force Setup First Turn" in h.ai_names(0x70F) and "Smart Switching" in h.ai_names(0x407)


def test_species():
    assert h._species("NIDORAN♀") == "SPECIES_NIDORAN_F" and h._species("FARFETCH’D") == "SPECIES_FARFETCHD"
