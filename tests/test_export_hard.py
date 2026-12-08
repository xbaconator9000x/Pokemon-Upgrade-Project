from upc import export_hard as h


def test_ai_names():
    assert "Force Setup First Turn" in h.ai_names(0x70F) and "Smart Switching" in h.ai_names(0x407)


def test_species():
    assert h._species("NIDORAN♀") == "SPECIES_NIDORAN_F" and h._species("FARFETCH’D") == "SPECIES_FARFETCHD"


def _row(**kw):
    r = {"mode": "Modern", "trainer_id": "414", "double_battle": "no", "ai_flags": "0x70f", "battle_items": "", "slot": "1",
         "level": "0", "species": "??????????", "held_item_id": "0", "move1_id": "0", "move2_id": "0", "move3_id": "0",
         "move4_id": "0", "nature": "random", "iv": "0"}
    r.update({k: "0" for k, _ in h.STATS})
    r.update(kw)
    return r


def test_placeholder_party_keeps_the_normal_trainer(tmp_path):
    """Jessie & James has Brock's slot (414) as two level 0 "??????????" rows."""
    (tmp_path / "src/data").mkdir(parents=True)
    party = tmp_path / "src/data/trainers_frlg.party"
    party.write_text("=== TRAINER_LEADER_BROCK ===\nName: BROCK\n\nSPECIES_ONIX\nLevel: 14\n")
    roster = tmp_path / "r.csv"
    rows = [_row(), _row(slot="2")]
    roster.write_text(",".join(rows[0]) + "\n" + "".join(",".join(r.values()) + "\n" for r in rows), encoding="utf-8")
    rep = h.apply(tmp_path, roster)
    assert rep["hard_trainers"] == 0 and rep["empty_in_roster"] == [414]
    assert "Difficulty: Hard" not in party.read_text()


def test_baton_pass_flag():
    assert "Prefer Baton Pass" in h.ai_names(0x74F)
