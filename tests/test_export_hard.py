from upc import export_hard as h


def test_ai_names():
    assert h.ai_names(0x70F) == ["Smart Trainer", "Prediction"] and "Smart Switching" in h.ai_names(0x407)
    assert "Prefer Baton Pass" in h.ai_names(0x74F) and "Force Setup First Turn" in h.ai_names(0x0F)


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


ROMS = __import__("pathlib").Path("/home/claude/rom")


def test_hard_tables_from_the_rom():
    import pytest
    p = ROMS / "jj_qol_v12_patcher.gba"
    if not p.exists():
        pytest.skip("no ROM")
    d = p.read_bytes()
    f = h.find_hard_tables(d)
    assert f == {"Modern": 0xEE8000, "Classic": 0xF34000, "ev_spreads": 0xF33B70}
    misty = h.rom_roster(d, f["Modern"], f["ev_spreads"])[415]
    assert [(m["species_id"], m["level"], m["nature"], m["ev_spe"], m["ev_spa"]) for m in misty] == [(121, 24, "Timid", 252, 252)]
    assert all(h.is_placeholder(r) for r in h.rom_roster(d, f["Modern"], f["ev_spreads"])[414])


def test_no_hard_tables_in_other_roms():
    for n in ("fr10", "jj_official_v12", "unbound", "rocket", "odyssey"):   # Unbound hooks the same routine for its own code
        p = ROMS / f"{n}.gba"
        if p.exists():
            assert h.find_hard_tables(p.read_bytes()) == {}


def test_classic_set_is_a_second_level(tmp_path):
    from upc import difficulty_menu as dm
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "include/constants").mkdir(parents=True)
    party = tmp_path / "src/data/trainers_frlg.party"
    party.write_text("=== TRAINER_LEADER_BROCK ===\nName: BROCK\n\nSPECIES_ONIX\nLevel: 14\n")
    (tmp_path / "include/constants/difficulty.h").write_text("enum {\n    DIFFICULTY_HARD,\n    DIFFICULTY_COUNT,\n};\n")
    row = _row(level="16", species_id=95)
    h._add_level(tmp_path)
    rep = h.apply_rosters(tmp_path, {"Hard": {414: [row]}, "Hard Classic": {414: [row]}})
    assert rep["hard_trainers"] == rep["hard_classic_trainers"] == 1
    assert "Difficulty: Hard Classic\n" in party.read_text()
    (tmp_path / "src/upc_battle_mode_menu.c").write_text("#define UPC_FLAG_CLASSIC_MODE FLAG_UNUSED_X\n")
    (tmp_path / "src/difficulty.c").write_text("{\n    return VarGet(B_VAR_DIFFICULTY);\n}\n")
    assert dm._classic_set(tmp_path)
    assert "FlagGet(FLAG_UNUSED_X)" in (tmp_path / "src/difficulty.c").read_text()
