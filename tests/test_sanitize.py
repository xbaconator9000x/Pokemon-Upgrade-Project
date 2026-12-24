"""The last pass over exported files: undefined names are replaced, defined ones are left alone."""
from upc import sanitize


def make(tmp_path):
    (tmp_path / "include/constants").mkdir(parents=True)
    (tmp_path / "include/constants/items.h").write_text("#define ITEM_NONE 0\n#define ITEM_POTION 13\n")
    (tmp_path / "include/constants/opponents.h").write_text("#define TRAINER_NONE 0\n#define MOVEMENT_TYPE_FACE_LEFT 9\n#define OBJ_EVENT_GFX_BOY 4\n")
    (tmp_path / "src/data").mkdir(parents=True)
    (tmp_path / "src/data/trainers_frlg.party").write_text("=== TRAINER_BROCK ===\nName: BROCK\n")
    m = tmp_path / "data/maps/Route1_Frlg"
    m.mkdir(parents=True)
    (m / "scripts.inc").write_text("\t.set LOCALID_GUY, 3\n\t.2byte ITEM_POTION\n\t.2byte ITEM_0F4\n\ttrainerbattle TRAINER_BROCK, TRAINER_X\n"
                                   "\tapplymovement LOCALID_GUY, A\n\tapplymovement LOCALID_GONE, B\n")
    (m / "map.json").write_text('{"movement_type": "MOVEMENT_TYPE_WALK_IN_PLACE_FAST_LEFT", "graphics_id": "OBJ_EVENT_GFX_UNUSED_X"}')
    return tmp_path


def test_undefined_names_are_replaced_and_listed(tmp_path):
    t = make(tmp_path)
    rep = sanitize.sanitize(t)
    text = (t / "data/maps/Route1_Frlg/scripts.inc").read_text()
    assert ".2byte ITEM_POTION" in text and "TRAINER_BROCK, TRAINER_NONE" in text and ".2byte ITEM_NONE" in text
    assert "LOCALID_GUY, A" in text and "LOCALID_GONE" not in text and "applymovement 0, B" in text
    j = (t / "data/maps/Route1_Frlg/map.json").read_text()
    assert "MOVEMENT_TYPE_FACE_LEFT" in j and "OBJ_EVENT_GFX_BOY" in j
    assert rep["names_replaced"] == 5 and rep["details"]["ITEM_0F4"]["replaced_by"] == "ITEM_NONE"
    assert sanitize.sanitize(t)["names_replaced"] == 0  # idempotent


def test_dry_run_changes_nothing(tmp_path):
    t = make(tmp_path)
    before = (t / "data/maps/Route1_Frlg/scripts.inc").read_text()
    assert sanitize.sanitize(t, dry_run=True)["names_replaced"] == 5
    assert (t / "data/maps/Route1_Frlg/scripts.inc").read_text() == before


def test_a_message_box_without_a_text_ends():
    from upc.sanitize import NO_TEXT
    bad = "A_EventScript_Sign_1_1::\n\t@ skipped\n\tgotostd MSGBOX_DEFAULT\n"
    good = "A_EventScript_Obj1::\n\tloadword 0, T\n\tgotostd MSGBOX_DEFAULT\n"
    assert NO_TEXT.search(bad) and not NO_TEXT.search(good) and not NO_TEXT.search("A_EventScript_Obj1_S2::\n\tgotostd MSGBOX_DEFAULT\n")
