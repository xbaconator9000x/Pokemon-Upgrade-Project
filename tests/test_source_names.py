import json
import re
import zipfile

from upc import app, options, source_names as s


def tree():
    person = lambda g, script, flag="0x1042", lid="LOCALID_UPC_MAP3_67_1": {"local_id": lid, "graphics_id": g, "x": 3, "y": 4, "script": script, "flag": flag}
    m = {"id": "MAP_UPC_MAP_3_67", "name": "UpcMap3_67_Frlg", "layout": "LAYOUT_UPC_385", "region_map_section": "MAPSEC_RESORT_GORGEOUS", "map_type": "MAP_TYPE_ROUTE",
         "connections": [{"map": "MAP_ROUTE1", "offset": 0, "direction": "up"}], "warp_events": [], "bg_events": [{"type": "sign", "x": 1, "y": 2, "script": "UpcMap3_67_EventScript_Sign_1_2"}],
         "coord_events": [{"x": 5, "y": 6, "var": "0x6080", "var_value": "1", "script": "UpcMap3_67_EventScript_Coord_5_6"}],
         "object_events": [person("OBJ_EVENT_GFX_UPC_259", "UpcMap3_67_EventScript_Obj1"), person("OBJ_EVENT_GFX_UPC_12", "Shared_EventScript_UpcMap3_67_Obj2", "0", "LOCALID_UPC_MAP3_67_2")]}
    scripts = """UpcMap3_67_Frlg_MapScripts::
	map_script MAP_SCRIPT_ON_FRAME_TABLE, UpcMap3_67_Frlg_MapScripts_OnFrame
	.byte 0

UpcMap3_67_Frlg_MapScripts_OnFrame::
	map_script_2 0x6079, 1, UpcMap3_67_EventScript_MapScript_OnFrame0
	.2byte 0

UpcMap3_67_EventScript_MapScript_OnFrame0::
	setvar 0x6079, 2
	end

UpcMap3_67_EventScript_Obj1::
	msgbox UpcMap3_67_Text_Obj1_T1, MSGBOX_NPC
	compare_var_to_value 0x6079, 3
	goto_if EQUAL, UpcMap3_67_EventScript_Obj1_S1
	applymovement LOCALID_UPC_MAP3_67_1, UpcMap3_67_Movement_Obj1_M1
	end

UpcMap3_67_EventScript_Obj1_S1::
	givemon SPECIES_PIKACHU, 5
	setflag 0x1100
	end

UpcMap3_67_Text_Obj1_T1::
	.string "{COLOR 5}MISTY: UpcMap3_67 isn't\\n"
	.string "0x6079, setvar 0x6079, 1$"

UpcMap3_67_Movement_Obj1_M1::
	.byte 0xFE
	walk_up
	walk_up
	face_left
	step_end

UpcMap3_67_EventScript_Sign_1_2::
	end

UpcMap3_67_EventScript_Coord_5_6::
	setvar 0x6080, 0x6079
	end
"""
    t = {
        "data/maps/UpcMap3_67_Frlg/map.json": json.dumps(m, indent=2), "data/maps/UpcMap3_67_Frlg/scripts.inc": scripts,
        "data/maps/map_groups.json": json.dumps({"group_order": ["gMapGroup_Upc"], "gMapGroup_Upc": ["UpcMap3_67_Frlg"]}),
        "data/scripts/upc_shared_frlg.inc": "Shared_EventScript_UpcMap3_67_Obj2::\n\tend\n",
        "data/event_scripts.s": '\t.include "data/maps/UpcMap3_67_Frlg/scripts.inc"\n\t.include "data/scripts/upc_shared_frlg.inc"\n',
        "data/layouts/layouts.json": json.dumps({"layouts": [{"id": "LAYOUT_UPC_385", "name": "Upc_Layout_385_Layout", "width": 20, "secondary_tileset": "gTileset_PalletTown",
                                                              "border_filepath": "data/layouts/Upc_Layout_385_Frlg/border.bin", "blockdata_filepath": "data/layouts/Upc_Layout_385_Frlg/map.bin"}]}),
        "data/layouts/Upc_Layout_385_Frlg/map.bin": "", "data/layouts/Upc_Layout_385_Frlg/border.bin": "",
        "src/data/region_map/region_map_sections.json": json.dumps({"map_sections": [{"id": "MAPSEC_RESORT_GORGEOUS", "name": "MANDARIN ISLAND"}]}),
        "src/a.c": 'if (map == MAP_UPC_MAP_3_67) x(0x6079); // MAPSEC_RESORT_GORGEOUS\nINCBIN("graphics/object_events/pics/upc/upc_1.png", "graphics/object_events/pics/upc/upc_12.png")\ngObjectEventPic_Upc1 gObjectEventPic_Upc12\n',
        "src/data/object_events/object_event_graphics_info_pointers.h": "[OBJ_EVENT_GFX_UPC_259] = &gObjectEventGraphicsInfo_Upc1,\n[OBJ_EVENT_GFX_UPC_12] = &gObjectEventGraphicsInfo_Upc12,\n",
        "src/data/object_events/object_event_graphics_info.h": "",
        "graphics/object_events/pics/upc/upc_1.png": "", "graphics/object_events/pics/upc/upc_12.png": "",
        "include/constants/flags.h": "#ifndef A\n#define FLAG_A 1\n#endif\n", "include/constants/vars.h": "#ifndef B\n#endif // B\n",
    }
    return t


def test_names_say_what_the_hack_says():
    t = tree()
    n = s.Names(t, t.get, "Test").run()
    d = n.texts["data/maps/MandarinIsland_Frlg/scripts.inc"]
    assert "MandarinIsland_EventScript_Misty::" in d and "goto_if EQUAL, MandarinIsland_EventScript_Misty_GivePikachu" in d and "MandarinIsland_Movement_RawStepWalkUp2FaceLeft::" in d
    assert "@ Map 3.67 in the original ROM (group.number)." in d and "@ Talk to LOCALID_MANDARIN_ISLAND_MISTY at 3, 4 in MandarinIsland_Frlg." in d
    m = json.loads(n.texts["data/maps/MandarinIsland_Frlg/map.json"])
    assert m["id"] == "MAP_MANDARIN_ISLAND" and m["object_events"][0]["graphics_id"] == "OBJ_EVENT_GFX_MISTY" and m["object_events"][0]["flag"] == "FLAG_HIDE_MANDARIN_ISLAND_MISTY"
    assert "OBJ_EVENT_GFX_CUSTOM_12" == m["object_events"][1]["graphics_id"] and m["region_map_section"] == "MAPSEC_MANDARIN_ISLAND"
    assert "map_script_2 VAR_MAP_SCENE_MANDARIN_ISLAND, 1" in d and "setflag FLAG_GOT_PIKACHU" in d
    assert "FLAG_GOT_PIKACHU" in n.texts["include/constants/flags.h"] and n.texts["include/constants/flags.h"].rstrip().endswith("#endif")


def test_text_and_numbers_that_are_not_names_stay():
    t = tree()
    n = s.Names(t, t.get).run()
    d = n.texts["data/maps/MandarinIsland_Frlg/scripts.inc"]
    assert ".string \"{COLOR 5}MISTY: UpcMap3_67 isn't\\n\"" in d and '.string "0x6079, setvar 0x6079, 1$"' in d
    assert "setvar VAR_MAP_SCENE_MANDARIN_ISLAND_2, 0x6079" in d                       # a value, not a variable
    assert "x(0x6079); // MAPSEC_MANDARIN_ISLAND" in n.texts["src/a.c"] and "MAP_MANDARIN_ISLAND)" in n.texts["src/a.c"]


def test_files_move_with_their_names():
    t = tree()
    n = s.Names(t, t.get).run()
    assert 'INCBIN("graphics/object_events/pics/custom/misty.png", "graphics/object_events/pics/custom/custom_12.png")\ngObjectEventPic_Misty gObjectEventPic_Custom12' in n.texts["src/a.c"]
    assert n.moved["graphics/object_events/pics/upc/upc_12.png"].endswith("custom/custom_12.png") and n.moved["data/layouts/Upc_Layout_385_Frlg/map.bin"] == "data/layouts/MandarinIsland_Frlg/map.bin"
    assert '.include "data/maps/MandarinIsland_Frlg/scripts.inc"' in n.texts["data/event_scripts.s"] and '"data/scripts/shared_by_maps_frlg.inc"' in n.texts["data/event_scripts.s"]
    known = {n.moved.get(f, f) for f in t} | {"SOURCE_GUIDE.md", ".histignore"}
    assert len(known) == len(t) + 2 and set(n.texts) <= known


def test_the_only_new_lines_are_notes_and_every_label_is_there_once():
    t = tree()
    n = s.Names(t, t.get).run()
    old, new = t["data/maps/UpcMap3_67_Frlg/scripts.inc"], n.texts["data/maps/MandarinIsland_Frlg/scripts.inc"]
    code = lambda x: [l for l in x.split("\n") if l.strip() and not l.startswith("@")]
    assert len(code(old)) == len(code(new)) and all(l.isascii() for l in new.split("\n") if l.startswith("@"))
    labels = re.findall(r"^([^\s@]+)::", new, re.M)
    assert all(re.fullmatch(r"[A-Za-z_]\w*", x, re.A) for x in [*labels, *n.new.values(), *n.raw["vars"].values(), *n.raw["flags"].values()])
    assert len(labels) == len(set(labels))


def test_the_zip_from_the_engines_zip_is_the_same_as_the_plain_one(tmp_path):
    t = {**tree(), "engine.txt": "the engine's own" * 50, "build_tools.sh": "#!/bin/sh\n"}
    with zipfile.ZipFile(tmp_path / "e.zip", "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("engine-1/", "")
        z.writestr("engine-1/test/a.c", "a test")
        for f in ("engine.txt", "build_tools.sh", "include/constants/flags.h"):
            i = zipfile.ZipInfo("engine-1/" + f)
            i.compress_type, i.external_attr = zipfile.ZIP_DEFLATED, (0o100755 if f.endswith(".sh") else 0o100644) << 16
            z.writestr(i, t[f])
    for f, x in t.items():
        (tmp_path / "t" / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "t" / f).write_text(x)
    same = app.same_as_engine(str(tmp_path / "t"), str(tmp_path / "e.zip"))
    assert set(json.loads(same)) == {"engine.txt", "build_tools.sh", "include/constants/flags.h"}
    for f in json.loads(same):
        (tmp_path / "t" / f).unlink()
    app.save_source(str(tmp_path / "t"), same, "My Hack!", str(tmp_path / "a.zip"), str(tmp_path / "e.zip"))
    t["test/a.c"] = "a test"                               # the app doesn't unpack those
    n = s.Names(t, t.get, "My Hack!").run()
    s.zip_source(tmp_path / "b.zip", n, lambda f: t[f].encode(), folder=s.folder_name("My Hack!"))
    a, b = zipfile.ZipFile(tmp_path / "a.zip"), zipfile.ZipFile(tmp_path / "b.zip")
    assert a.testzip() is None and b.testzip() is None and {i: a.read(i) for i in a.namelist()} == {i: b.read(i) for i in b.namelist()}
    assert "My-Hack/engine.txt" in a.namelist() and a.getinfo("My-Hack/build_tools.sh").external_attr >> 16 == 0o100755


def test_pokemon_names_in_small_letters(tmp_path):
    f = tmp_path / "src/data/pokemon/species_info/gen_1.h"
    f.parent.mkdir(parents=True)
    f.write_text('.speciesName = _("BULBASAUR"),\n.speciesName = _("MR. MIME"),\n.speciesName = _("HO-OH"),\n.speciesName = _("FARFETCH\'D"),\n.speciesName = _("Pidgey"),\n.categoryName = _("SEED"),\n')
    assert options.apply(tmp_path, {"mon_names": "modern"}) == ["4 Pokemon names in small letters"]
    assert re.findall(r'"(.*?)"', f.read_text()) == ["Bulbasaur", "Mr. Mime", "Ho-Oh", "Farfetch'd", "Pidgey", "SEED"]


def test_the_upload_for_github_has_only_what_the_engine_lacks(tmp_path):
    t = tree()
    files = {k: v if isinstance(v, bytes) else v.encode() for k, v in t.items()} | {"Makefile": b"all:\n", "src/main.c": b"int main;\n", "graphics/own.gbapal": b"\x01\x02"}
    n = s.Names([f for f in files], lambda f: files[f].decode(), "My Game 1.0").run()
    out = tmp_path / "x github.zip"
    s.zip_github(out, n, files.get, {"Makefile", "src/main.c"}, ["Makefile", "src/main.c", "src/dropped.c", ".github/workflows/ci.yml"], "a" * 40, "firered", "My Game 1.0")
    z = zipfile.ZipFile(out)
    about, got = json.loads(z.read("upc-github/game.json")), set(z.namelist())
    assert about["gone"] == ["src/dropped.c"] and about["commit"] == "a" * 40 and about["file"] == "My-Game-1.0"
    assert not {"Makefile", "src/main.c"} & got and {"graphics/own.gbapal", "README.md", "SOURCE_GUIDE.md", "upc-github/unpack.py", "upc-github/build.sh"} <= got
    assert "{" not in z.read("README.md").decode().replace("{COLOR", "") and not any(f.startswith("/") or ".github/" in f for f in got)
