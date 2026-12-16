"""Tests for the script exporter (upc/export_scripts.py) with a synthetic ROM and a synthetic target tree."""
import json
from pathlib import Path

import pytest

from upc import export_scripts as xs
from upc import scripts, text, translate
from upc.rom import Rom

DEFS = scripts.load_defs("firered")
OP = {c["name"]: op for op, c in DEFS.items() if c.get("fields") is not None}
BASE = 0x08000000


def u32(v):
    return v.to_bytes(4, "little")


def loadword0(ptr):
    return bytes([OP["loadword"], 0]) + u32(ptr)


def callstd(n):
    return bytes([OP["callstd"], n])


END = bytes([OP["end"]])


def make_rom(parts: dict[int, bytes], size=0x1000) -> Rom:
    data = bytearray(b"\xff" * size)
    for off, b in parts.items():
        data[off:off + len(b)] = b
    return Rom(bytes(data), "synthetic.gba")


def make_tree(tmp_path: Path) -> Path:
    t = tmp_path / "tree"
    (t / "asm/macros").mkdir(parents=True)
    (t / "include/constants").mkdir(parents=True)
    (t / "data/maps/TestTown_Frlg").mkdir(parents=True)
    (t / "data/scripts").mkdir(parents=True)
    (t / "data/text").mkdir(parents=True)
    (t / "asm/macros/movement.inc").write_text("create_movement_action walk_down, MOVEMENT_ACTION_WALK_NORMAL_DOWN\n"
                                               "create_movement_action step_end, MOVEMENT_ACTION_STEP_END\n"
                                               "create_movement_action face_left, MOVEMENT_ACTION_FACE_LEFT\n"
                                               "create_movement_action delay_1, MOVEMENT_ACTION_DELAY_1\n"
                                               "create_movement_action emote_exclamation_mark, MOVEMENT_ACTION_EMOTE_EXCLAMATION_MARK\n")
    (t / "include/constants/event_object_movement.h").write_text("#define MOVEMENT_ACTION_WALK_NORMAL_DOWN 0x8\n#define MOVEMENT_ACTION_STEP_END 0xFE\n#define MOVEMENT_ACTION_FACE_LEFT 0x2\n#define MOVEMENT_ACTION_DELAY_1 0x10\n#define MOVEMENT_ACTION_EMOTE_EXCLAMATION_MARK 0x56\n")
    (t / "include/constants/flags.h").write_text("")
    (t / "data/specials.inc").write_text(".macro def_special, ptr:req\n.endm\n\tdef_special NullFieldSpecial\n")
    (t / "data/event_scripts.s").write_text('\t.include "data/scripts/trainers_frlg.inc"\n')
    (t / "data/maps/TestTown_Frlg/scripts.inc").write_text("TestTown_Old_Label::\n\tend\n")
    return t


def tables():
    def ent(g, n, name):
        return {"const": f"MAP_{name.upper()}", "dir": name, "exp": {"name": name + "_Frlg", "objects": [], "coords": [], "bgs": [], "layout": "L"}}

    return {"maps": {"0.0": ent(0, 0, "TestTown"), "0.1": ent(0, 1, "OtherTown")}, "vars": {}, "flags": {}, "flag_aliases": {}}


def obj(script, local_id=1, x=1):
    return {"local_id": local_id, "graphics_id": 1, "kind": 0, "x": x, "y": 1, "elevation": 3, "movement_type": 0,
            "movement_range": 0, "trainer_type": 0, "trainer_range_or_berry": 0, "script_offset": script, "flag": 0}


def build(tmp_path, rom, maps_events):
    maps = {"maps": [{"group": 0, "num": i, "scripts_offset": None, "events": ev} for i, ev in enumerate(maps_events)]}
    decoded = scripts.decode_all(rom, maps)
    tree = make_tree(tmp_path)
    plan = xs.Plan(rom, maps, decoded, tables(), tree, None)
    return plan, tree


def events(objects=(), coords=(), bgs=()):
    return {"objects": list(objects), "coords": list(coords), "bgs": list(bgs), "warps": []}


# text 'Hi' at 0x200, walk_down movement at 0x300, mart at 0x320
PARTS = {
    0x200: text.encode("Hi"),
    0x300: bytes([0x10, 0xFE]),               # FireRed: walk_down (0x10), step_end
    0x320: (1).to_bytes(2, "little") + (0).to_bytes(2, "little"),
}


def test_text_movement_mart_rendered(tmp_path):
    parts = dict(PARTS)
    parts[0x100] = loadword0(BASE + 0x200) + callstd(2) + bytes([OP["applymovement"], 1, 0]) + u32(BASE + 0x300) + \
        bytes([OP["pokemart"]]) + u32(BASE + 0x320) + END
    rom = make_rom(parts)
    plan, tree = build(tmp_path, rom, [events(objects=[obj(0x100)])])
    files, rep = plan.render()
    body = files["data/maps/TestTown_Frlg/scripts.inc"]
    assert "msgbox TestTown_Text_Obj1_T1, MSGBOX_NPC" in body       # loadword + callstd folded into msgbox
    assert '.string "Hi$"' in body
    assert "\twalk_down\n\tstep_end" in body                         # ids differ per engine, names are written
    assert "\t.2byte ITEM_MASTER_BALL\n\tpokemartlistend" in body
    assert "TestTown_Frlg_MapScripts::\n\t.byte 0" in body           # every map still gets its table
    assert plan.maps["0.0"]["root_label"][("obj", 0)] == "TestTown_EventScript_Obj1"


def test_emote_followed_by_a_command_gets_a_delay(tmp_path):
    # FireRed 0x62 = emote_exclamation_mark, 0x02 = face_left; the expansion loses the turn without a frame between
    parts = dict(PARTS)
    parts[0x300] = bytes([0x62, 0x02, 0xFE])
    parts[0x100] = bytes([OP["applymovement"], 1, 0]) + u32(BASE + 0x300) + END
    rom = make_rom(parts)
    plan, tree = build(tmp_path, rom, [events(objects=[obj(0x100)])])
    files, rep = plan.render()
    assert "\temote_exclamation_mark\n\tdelay_1\n\tface_left\n\tstep_end" in files["data/maps/TestTown_Frlg/scripts.inc"]


def test_shared_script_goes_to_the_shared_file(tmp_path):
    # both maps' objects jump to the same script at 0x180
    parts = dict(PARTS)
    parts[0x100] = bytes([OP["goto"]]) + u32(BASE + 0x180)
    parts[0x140] = bytes([OP["goto"]]) + u32(BASE + 0x180)
    parts[0x180] = loadword0(BASE + 0x200) + callstd(4) + END
    rom = make_rom(parts)
    plan, tree = build(tmp_path, rom, [events(objects=[obj(0x100)]), events(objects=[obj(0x140)])])
    files, rep = plan.render()
    shared = files[xs.SHARED_FILE]
    assert "::" in shared and "msgbox" in shared and '.string "Hi$"' in shared
    assert "msgbox" not in files["data/maps/TestTown_Frlg/scripts.inc"]
    label = plan.node_label[("script", 0x180)]
    assert label.startswith("Shared_EventScript_") and f"goto {label}" in files["data/maps/TestTown_Frlg/scripts.inc"]


def test_local_ids_are_named_consistently(tmp_path):
    parts = dict(PARTS)
    # object 2 has ROM local id 7 (not sequential); the script moves it with `turnobject 7, 1`
    parts[0x100] = bytes([OP["turnobject"], 7, 0, 1]) + END
    rom = make_rom(parts)
    plan, tree = build(tmp_path, rom, [events(objects=[obj(0x100, 1), obj(None, 7, x=2)])])
    files, _ = plan.render()
    body = files["data/maps/TestTown_Frlg/scripts.inc"]
    assert "turnobject LOCALID_TEST_TOWN_2, 1" in body
    assert plan.local_name("0.0", 1) == "LOCALID_TEST_TOWN_2"        # map.json gets the same name


def test_hint_label_used_only_when_free(tmp_path):
    parts = dict(PARTS)
    parts[0x100] = END
    rom = make_rom(parts)
    maps = {"maps": [{"group": 0, "num": 0, "scripts_offset": None, "events": events(objects=[obj(0x100)])}]}
    decoded = scripts.decode_all(rom, maps)
    tree = make_tree(tmp_path)
    T = tables()
    T["maps"]["0.0"]["exp"]["objects"] = [{"x": 1, "y": 1, "script": "TestTown_EventScript_OldMan", "local_id": "LOCALID_OLD_MAN"}]
    plan = xs.Plan(rom, maps, decoded, T, tree, None)
    assert plan.maps["0.0"]["root_label"][("obj", 0)] == "TestTown_EventScript_OldMan"
    # a label that a file which stays already defines is not reused
    (tree / "data/scripts/other.inc").write_text("TestTown_EventScript_OldMan::\n\tend\n")
    plan = xs.Plan(rom, maps, decoded, T, tree, None)
    assert plan.maps["0.0"]["root_label"][("obj", 0)] == "TestTown_EventScript_Obj1"


def test_map_script_tables(tmp_path):
    parts = dict(PARTS)
    parts[0x100] = END
    parts[0x110] = END
    # table at 0x400: ON_TRANSITION (3) -> 0x100, ON_FRAME_TABLE (2) -> subtable at 0x420; terminator
    parts[0x400] = bytes([3]) + u32(BASE + 0x100) + bytes([2]) + u32(BASE + 0x420) + bytes([0])
    parts[0x420] = (0x4050).to_bytes(2, "little") + (2).to_bytes(2, "little") + u32(BASE + 0x110) + b"\0\0\0\0"
    rom = make_rom(parts)
    maps = {"maps": [{"group": 0, "num": 0, "scripts_offset": 0x400, "events": events()}]}
    decoded = scripts.decode_all(rom, maps)
    tree = make_tree(tmp_path)
    plan = xs.Plan(rom, maps, decoded, tables(), tree, None)
    files, _ = plan.render()
    body = files["data/maps/TestTown_Frlg/scripts.inc"]
    assert "map_script MAP_SCRIPT_ON_TRANSITION, TestTown_EventScript_MapScript_OnTransition" in body
    assert "map_script MAP_SCRIPT_ON_FRAME_TABLE, TestTown_Frlg_MapScripts_OnFrame" in body
    assert "map_script_2 0x4050, 2, TestTown_EventScript_MapScript_OnFrame0\n\t.2byte 0" in body


def test_split_blocks_and_reconcile(tmp_path):
    src = "A::\n\tend\n\nB::\nC::\n\tmsgbox A\n"
    assert [b[0] for b in xs.split_blocks(src)] == [["A"], ["B", "C"]]
    tree = make_tree(tmp_path)
    (tree / "data/scripts/trainers_frlg.inc").write_text("Old_Trainer::\n\ttrainerbattle_single T, Gone_Text, Gone_Text\n\nKeep::\n\tend\n")
    (tree / "data/scripts/fame.inc").write_text("Fame::\n\tmsgbox Stock_Text_Needed\n")
    stock = {"Gone_Text": "Gone_Text::\n\t.string \"x$\"", "Stock_Text_Needed": "Stock_Text_Needed::\n\t.string \"y$\""}
    rep = xs.reconcile(tree, stock, set(), {"TestTown_Frlg"})
    assert "Old_Trainer" not in (tree / "data/scripts/trainers_frlg.inc").read_text()      # points at a removed label
    assert "Keep::" in (tree / "data/scripts/trainers_frlg.inc").read_text()
    compat = (tree / xs.COMPAT_FILE).read_text()
    assert "Stock_Text_Needed::" in compat and "Gone_Text" not in compat                      # only what stays needs
    assert rep["pruned_blocks"] == 1
    xs.hook_includes(tree)
    xs.hook_includes(tree)
    s = (tree / "data/event_scripts.s").read_text()
    assert s.count(xs.SHARED_FILE) == 1 and s.count(xs.COMPAT_FILE) == 1


def test_std_script_numbers_are_names():
    # FireRed's std 8 and 9 sit at 11 and 12 in the expansion; names make that right
    rom = make_rom({})
    res = translate.Result()
    mac = {"callstd": ["function"]}
    c = {"offset": 0, "name": "callstd", "args": {"function": 8}}
    assert translate.translate_command(rom, c, mac, res).strip() == "callstd STD_PUT_ITEM_AWAY"
    c["args"]["function"] = 9
    assert translate.translate_command(rom, c, mac, res).strip() == "callstd STD_RECEIVED_ITEM"


def test_text_codes_use_expansion_names():
    data = bytes([0xBB, 0xFC, 0x0B, 0x56, 0x01, 0xFC, 0x06, 0x02, 0xFF])
    s, problems = text.to_source(data, song=lambda i: {342: "MUS_RG_ENCOUNTER_GYM_LEADER"}.get(i))
    assert s == "A{PLAY_BGM MUS_RG_ENCOUNTER_GYM_LEADER}{FONT_NORMAL}" and not problems
    s, problems = text.to_source(data)       # without a song table the code is reported, not guessed
    assert problems


def test_movement_table_covers_step_end():
    t = json.loads((Path(xs.__file__).parent / "data" / "movement_firered.json").read_text())
    assert t["macro"]["254"] == "step_end" and t["macro"]["16"] == "walk_down"


def test_stock_local_id_kept_when_other_maps_refer_to_it(tmp_path):
    parts = {0x100: END}
    rom = make_rom(parts)
    maps = {"maps": [{"group": 0, "num": 0, "scripts_offset": None, "events": events(objects=[obj(0x100)])}]}
    decoded = scripts.decode_all(rom, maps)
    tree = make_tree(tmp_path)
    (tree / "data/maps/Elsewhere").mkdir()
    (tree / "data/maps/Elsewhere/map.json").write_text('{"x": [{"target_local_id": "LOCALID_OLD_MAN"}]}')
    T = tables()
    T["maps"]["0.0"]["exp"]["objects"] = [{"x": 1, "y": 1, "script": "S", "local_id": "LOCALID_OLD_MAN"}]
    plan = xs.Plan(rom, maps, decoded, T, tree, {"MAP_TESTTOWN"})
    assert plan.local_name("0.0", 0) == "LOCALID_OLD_MAN"
