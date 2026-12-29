"""From power-on to the first step, the START menu, the team screen and the page of genes, as the hack has them."""
import shutil
from pathlib import Path

import pytest

from upc import own_credits, own_main_menu, own_menus, own_opening, own_start_menu, own_summary, party_grid

ROMS, MAP = Path("/home/claude/rom"), Path.home() / ".cache/upc/pokefirered/pokefirered.map"
TREE = Path.home() / ".cache/upc/pokeemerald-expansion-c9a7ce3b25"
real = pytest.mark.skipif(not ((ROMS / "fr10.gba").exists() and MAP.with_suffix(".elf").exists() and TREE.exists()), reason="needs the ROMs, the built decomp and the expansion")


def _o(name: str, edit: dict[int, bytes] | None = None) -> own_menus.Original:
    if not (ROMS / f"{name}.gba").exists():
        pytest.skip(f"needs {name}")
    base, hack = (ROMS / "fr10.gba").read_bytes(), bytearray((ROMS / f"{name}.gba").read_bytes())
    for at, b in (edit or {}).items():
        hack[at:at + len(b)] = b
    return own_menus.Original(bytes(hack), base, MAP)


def _tree(tmp: Path, *files: str) -> Path:
    for f in files:
        (tmp / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(TREE / f, tmp / f)
    return tmp


CODE = ("src/intro_frlg.c", "src/title_screen_frlg.c", "src/oak_speech.c", "src/credits_frlg.c", "src/strings.c", "src/naming_screen.c", "include/config/general.h")


@real
def test_plain_firered_keeps_the_expansions_art():
    o = _o("fr10")
    assert own_opening.pictures(o) == {} and own_opening.wiped(o) == []
    assert own_start_menu.find_grid(o) is None and own_start_menu.find_bar(o) is None and party_grid.find(o) is None
    assert own_main_menu.find_panels(o) is None and own_summary.iv_letters(o) is None and own_summary.ev_page(o) is None


@real
def test_opening_is_the_hacks(tmp_path):
    t = _tree(tmp_path, *CODE)
    said = own_opening.apply(_o("ghostgrey"), t)
    intro = (t / "src/intro_frlg.c").read_text()
    assert 'sGameFreakText_Gfx[] = INCBIN_U32("graphics/upc_own/opening/sGameFreakText_Gfx.bin")' in intro
    assert "            GFScene_CreatePresentsSprite();" not in intro                       # 1.0 forgets the word
    assert "FALSE" in next(x for x in (t / "include/config/general.h").read_text().splitlines() if "define EXPANSION_INTRO" in x)
    assert own_credits.ENGINE in (t / "src/credits_frlg.c").read_text()
    assert any("nothing comes out of the ball" in x for x in said)
    assert not own_credits.engine(t)                                                         # once


@real
def test_cry_guide_and_waiting(tmp_path):
    t = _tree(tmp_path, *CODE)
    own_opening.apply(_o("fr10", {0x78C05: b"\xe0", 0x12EE8C: b"\x3d\xf3\x12\x08"}), t)
    assert "if (FALSE) // UPC: the hack's title screen waits for ever" in (t / "src/title_screen_frlg.c").read_text()
    oak = (t / "src/oak_speech.c").read_text()
    assert "Task_PikachuIntro_LoadPage1; // UPC" in oak and "CreateTextCursorSprite(0, 230, 149" not in oak and "(u8)(0 - 2)" in oak


@real
def test_picture_with_a_spoilt_head():
    o = _o("rocket")
    raw = own_opening.pictures(o)["sOakSpeech_Oak_Tiles"]
    assert raw[:4] == b"\x10\x00\x18\x00"


@real
def test_credits_list_without_a_last_comma(tmp_path):
    t = _tree(tmp_path, "src/credits_frlg.c")
    assert own_credits.engine(t)
    s = (t / "src/credits_frlg.c").read_text()
    assert "FALSE }\n    {" not in s


@real
def test_main_menu():
    src = own_main_menu.convert(_o("fr10").source("src/main_menu.c"))
    assert "void UpcOwnMainMenu_Init(void)" in src and "IsTextPrinterActive(" not in src
    assert "pal = 0x0000;" in own_main_menu.layout(_o("ghostgrey"), src)
    p = own_main_menu.find_panels(_o("odyssey"))
    assert p["words"]["NEW"] == "New Game" and p["words"]["CONTINUE"].startswith("Continue")


@real
def test_start_menus(tmp_path):
    g = own_start_menu.find_grid(_o("odyssey"))
    assert [i[1] for i in g["items"]] == ["POKÉDEX", "POKÉMON", "BAG", "STATUS", "SAVE", "QUESTS", "RETIRE", "OPTIONS"]
    b = own_start_menu.find_bar(_o("unbound"))
    assert b["rows"][0][1] == "Pokédex" and set(b["sheets"]) == {0, 1}
    t = _tree(tmp_path, "src/start_menu.c", "include/constants/flags_frlg.h", "include/constants/flags.h")
    s = (t / "src/start_menu.c").read_text()
    s, said = own_start_menu.hidden_entries(_o("radicalred"), s, t)
    assert said and s.count("the hack can hide it") == 3
    s, said = own_start_menu.clock(_o("radicalred"), s)
    assert said and '"Time: {STR_VAR_1}:{STR_VAR_2}:{STR_VAR_3}"' in s


@real
def test_team_screen(tmp_path):
    assert party_grid.find(_o("rocket")) is None
    g = party_grid.find(_o("odyssey"))
    assert g["size"] == (14, 5) and len({w[1] for w in g["windows"][0]}) == 2
    t = _tree(tmp_path, "src/party_menu.c", "src/data/party_menu.h")
    assert "two columns" in party_grid.apply(_o("odyssey"), t) and party_grid.apply(_o("odyssey"), t) is None
    assert ".height = 5," in (t / "src/data/party_menu.h").read_text()


@real
def test_genes():
    o = _o("radicalred")
    raw, places, when = own_summary.iv_letters(o)
    assert len(raw) == 1024 and places[0] == (41, 2) and when is None
    assert own_summary.iv_letters(_o("unbound"))[2] == ([0x82C, 0x1757], 0x50DF)
    assert own_summary.ev_page(o)["words"]["TOTAL"] == "TOTAL:"
    assert own_summary.category_icons(o) and own_summary.category_icons(_o("unbound"))


@real
def test_layered_title(tmp_path):
    from upc import own_title
    g = own_title.find(_o("unbound"))
    assert g["waits"] == [42, 75, 83] and [(s["x"], s["y"]) for s in g["sprites"]] == [(119, 74), (120, 127)] and g["blink"] == (163, 160, 4)
    assert own_title.find(_o("fr10")) is None and own_title.find(_o("radicalred")) is None
    t = _tree(tmp_path, "src/title_screen_frlg.c")
    assert own_title.apply(_o("unbound"), t) and own_title.apply(_o("unbound"), t) is None


def test_bar_does_not_close_on_the_key_that_opened_it():
    s = (Path(own_start_menu.__file__).parent / "start_menu_bar.c.txt").read_text()
    body = s[s.index("static void Task_BarInput(u8 taskId)\n{"):]
    assert body.index("data[0] = 1;") < body.index("START_BUTTON")


@real
def test_glass_box_is_dark_after_each_load(tmp_path):
    from upc import script_code
    t = _tree(tmp_path, "src/field_message_box.c")
    (t / "src/upc_script_helpers.c").write_text("void UpcGlassApply(void)\n{\n}\n")
    assert script_code.hook_glass(t) and script_code.hook_glass(t)
    assert (t / "src/field_message_box.c").read_text().count("UpcGlassApply") == 2


@real
def test_bag_menu_is_a_column(tmp_path):
    from upc import own_bag_menu
    t = _tree(tmp_path, "src/item_menu.c")
    assert own_bag_menu.apply(_o("odyssey"), t) and own_bag_menu.apply(_o("odyssey"), t) is None
    s = (t / "src/item_menu.c").read_text()
    assert '[ACTION_USE]               = {COMPOUND_STRING("Use"),' in s and '[ACTION_REGISTER]          = {COMPOUND_STRING("Select"),' in s
    assert s.count("sUpcColumn = FALSE;") == 2 and "if (sUpcColumn || gBagMenu->contextMenuNumItems <= 2)" in s


@real
def test_intro_mon_has_both_pictures(tmp_path):
    from upc.resolve import lz77_decompress
    t = _tree(tmp_path, "src/oak_speech.c")
    assert own_opening.intro_mon(_o("rocket"), t)
    d = lz77_decompress((t / "graphics/upc_own/opening/intro_mon.4bpp.lz").read_bytes(), 0)
    assert len(d) == 0x1000 and d[:0x800] == d[0x800:]


@real
def test_help_strip_does_not_ask_the_button_mode():
    s = "upc: start menu help || gSaveBlock2Ptr->optionsButtonMode != OPTIONS_BUTTON_MODE_NORMAL)\n        return;"
    assert "optionsButtonMode" not in own_start_menu.help_texts(_o("radicalred"), s)[0]
    assert "optionsButtonMode" in own_start_menu.help_texts(_o("rocket"), s)[0]


@real
def test_character_colours(tmp_path):
    from upc import own_character
    g = own_character.find(_o("unbound"))
    assert [len(r) for r in g["looks"]] == [5, 16, 11, 18] and g["looks"][2][1].hex() == "472d6214"
    assert own_character.find(_o("radicalred")) is None
    was = "\twaitbuttonpress\n\tsetvar VAR_0x8001, 0\n\tdynmultipush gText_Boy, 0\n\tdynmultipush gText_Girl, 1\n\tdynmultistack 0, 0, TRUE, 2, FALSE, 0, DYN_MULTICHOICE_CB_NONE\n" \
          "\tcopyvar VAR_0x8004, VAR_RESULT\n\tsetvar VAR_RESULT, 1 @ UPC: character select, default confirmed\n"
    assert own_character.OLD.sub(r"\1!", was) == "\tsetvar VAR_0x8001, 0\n!"


def test_people_whose_sprite_is_in_a_variable(tmp_path):
    from upc import export_maps, export_newobjects
    assert export_maps._object_gfx({"graphics_id": 2, "graphics_hi": 255}, {}) == "OBJ_EVENT_GFX_UPC_VAR_2"
    for f, t in {"data/maps/A/map.json": '{"object_events": [{"graphics_id": "OBJ_EVENT_GFX_UPC_VAR_2"}]}',
                 "data/maps/A/scripts.inc": "\tsetvar VAR_X, 0x255\n\tsetvar VAR_Y, 0x99\n\tsetvar 0x408F, 7\n",
                 "include/constants/vars.h": "#define VAR_X 0x4082\n#define VAR_Y 0x4010\n",
                 "include/constants/event_objects.h": "#define OBJ_EVENT_GFX_VAR_F  (OBJ_EVENT_GFX_VARS + 0xF)\n",
                 "src/event_object_movement.c": "    if (graphicsId >= OBJ_EVENT_GFX_VARS && graphicsId <= OBJ_EVENT_GFX_VAR_F)\n",
                 "src/event_data.c": '#include "global.h"\nu16 VarGetObjectEventGraphicsId(u8 id)\n{\n    return VarGet(VAR_OBJ_GFX_ID_0 + id);\n}\n'}.items():
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_text(t)
    assert export_newobjects._uses_varied(tmp_path) and export_newobjects._varied_ids(tmp_path) == {0x255, 7}
    assert export_newobjects._install_varied(tmp_path, {7: "OBJ_EVENT_GFX_LEAF_NORMAL"})
    s = (tmp_path / "src/event_data.c").read_text()
    assert "{0x7, OBJ_EVENT_GFX_LEAF_NORMAL}" in s and "UpcVariedGfx(VarGet(0x4080 + id - 16))" in s
    assert "<= OBJ_EVENT_GFX_UPC_VAR_F" in (tmp_path / "src/event_object_movement.c").read_text()


def test_which_variables_dress_the_player():
    from types import SimpleNamespace as R
    from upc.export_newobjects import outfit_vars
    lits = lambda *v: b"".join(x.to_bytes(4, "little") for x in v)
    cfru = outfit_vars(R(data=bytes(8) + lits(0x0806E569, 0x501F, 0x5020, 0x5021, 0x5022, 0x503D, 0x5023, 0x5025) + bytes(8)))
    assert cfru["VSSEEKER"] == 0x503D and cfru["FISHING"] == 0x5023 and cfru["UNDERWATER"] == 0x5025
    ash = outfit_vars(R(data=bytes(5) + lits(*range(0x4054, 0x405A)) + bytes(8)))
    assert ash["FIELD_MOVE"] == ash["VSSEEKER"] == 0x4057 and ash["OTHER"] == 0x4059
    assert outfit_vars(R(data=bytes(64))) is None


@real
def test_team_message_frame(tmp_path):
    from upc import own_bag_menu
    t = _tree(tmp_path, "src/party_menu.c")
    assert own_bag_menu.team_message(None, t) and own_bag_menu.team_message(None, t) is None
    assert (t / "src/party_menu.c").read_text().count("LoadStdWindowGfx(0, 0x58, BG_PLTT_ID(15))") == 2


@real
def test_menu_with_nothing_saved():
    src = own_main_menu.convert(_o("fr10").source("src/main_menu.c"))
    assert own_main_menu.options(_o("jj_official_v12"), src) == src
    out = own_main_menu.options(_o("jj_qol_v12_patcher"), src)
    assert 'sText_Options[] = _("OPTIONS")' in out and out.count("PrintOptions(MAIN_MENU_WINDOW_") == 2 and "CB2_InitOptionMenu" in out


@real
def test_logo_sprites_have_their_own_colours(tmp_path):
    t = _tree(tmp_path, "src/intro_frlg.c")
    assert own_opening.logo_sprite_palette(_o("rocket"), t) is None
    assert own_opening.logo_sprite_palette(_o("unbound"), t) and own_opening.logo_sprite_palette(_o("unbound"), t) is None
    assert (t / "graphics/upc_own/opening/logo_sprites.bin").read_bytes()[8:14].hex() == "ea0019069f5f"


@real
def test_speech_that_never_asks_for_the_rivals_name(tmp_path):
    t = _tree(tmp_path, "src/oak_speech.c")
    assert own_opening.rival(_o("odyssey"), t) is None
    assert "Green" in own_opening.rival(_o("rocket"), t) and own_opening.rival(_o("rocket"), t) is None
    s = (t / "src/oak_speech.c").read_text()
    assert 'sUpcFixedRivalName[] = _("Green")' in s and s.count("gTasks[taskId].func = Task_OakSpeech_FadeOutPlayerPic") == 0
    assert "tTrainerPicFadeState = 1;" in s                            # or the last words never come
    assert "UNUSED static void Task_OakSpeech_FadeOutPlayerPic(u8 taskId)" in s


@real
def test_keyboard_turns_to_small_letters_only_where_the_hack_does(tmp_path):
    t = _tree(tmp_path, "include/config/general.h")
    assert own_opening.lowercase(_o("unbound"), t) is None and own_opening.lowercase(_o("radicalred"), t) is None
    assert own_opening.lowercase(_o("ghostgrey"), t) and own_opening.lowercase(_o("ghostgrey"), t) is None
    assert "AUTO_LOWERCASE_KEYBOARD      GEN_3" in (t / "include/config/general.h").read_text()


@real
def test_icon_beside_the_rivals_name(tmp_path):
    t = _tree(tmp_path, "src/naming_screen.c")
    assert own_opening.naming_icons(_o("rocket"), t) is None
    assert own_opening.naming_icons(_o("ghostgrey"), t) and own_opening.naming_icons(_o("ghostgrey"), t) is None
    assert 'sRival_Gfx[] = INCBIN_U16("graphics/upc_own/opening/naming_sRival_Gfx.bin")' in (t / "src/naming_screen.c").read_text()
    assert (t / "graphics/upc_own/opening/naming_sRival_Gfx.bin").stat().st_size == 0x900


@real
def test_ready_made_names(tmp_path):
    t = _tree(tmp_path, "src/oak_speech.c")
    assert own_opening.name_choices(_o("fr10"), t) is None
    assert "rival's" in own_opening.name_choices(_o("ghostgrey"), t) and own_opening.name_choices(_o("ghostgrey"), t) is None
    s = (t / "src/oak_speech.c").read_text()
    s = s[s.index("*const sRivalNameChoices[] ="):][:200]
    assert [x for x in ("Fame", "Love", "Power", "Nothing") if f'COMPOUND_STRING("{x}")' in s] == ["Fame", "Love", "Power", "Nothing"]
