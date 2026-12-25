"""From power-on to the first step, the START menu, the team screen and the page of genes, as the hack has them."""
import shutil
from pathlib import Path

import pytest

from upc import own_credits, own_main_menu, own_menus, own_opening, own_start_menu, own_summary, party_grid

ROMS, MAP = Path("/home/claude/rom"), Path("/root/.cache/upc/pokefirered/pokefirered.map")
TREE = Path("/root/.cache/upc/pokeemerald-expansion-c9a7ce3b25")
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
