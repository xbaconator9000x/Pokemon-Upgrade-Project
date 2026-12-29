"""The game's own words, letters and menu screens (`--look`), and the day and night tint only for games with a clock."""
import os
import re
import struct
from pathlib import Path

import pytest

from upc import export_text, own_menus, own_pokedex, own_summary, resolve, resolve_strings, text

BASE, MAP = Path("/home/claude/rom/fr10.gba"), Path.home() / ".cache/upc/pokefirered/pokefirered.map"
real = pytest.mark.skipif(not (BASE.exists() and MAP.with_suffix(".elf").exists()), reason="needs the ROM and the built decomp")


def test_clock_is_the_cartridge_port():
    rom = bytearray(0x400)
    assert not resolve.has_clock(bytes(rom))
    rom[0x201:0x205] = struct.pack("<I", 0x080000C8)
    assert not resolve.has_clock(bytes(rom))          # not a pointer: it is not on a word
    rom[0x300:0x304] = struct.pack("<I", 0x080000C8)
    assert resolve.has_clock(bytes(rom))


def test_tint_goes_off_without_a_clock(tmp_path):
    f = tmp_path / "include/config/overworld.h"
    f.parent.mkdir(parents=True)
    for hack, keep, on in ((bytes(16), (), False), (bytes(16), ("OW_ENABLE_DNS",), True), (struct.pack("<4I", 0, 0x080000C8, 0, 0), (), True)):
        f.write_text("#define OW_ENABLE_DNS                   TRUE\n")
        resolve.resolve_engine_defaults(tmp_path, keep=keep, hack=hack)
        assert ("TRUE" in f.read_text()) == on


def test_window_tiles_from_nought(tmp_path):
    f = tmp_path / "src/bg.c"
    f.parent.mkdir()
    f.write_text("x\n    fatal_assertf(result > 0);\ny\n")
    assert resolve.resolve_tile_alloc(tmp_path) and "result >= 0" in f.read_text() and resolve.resolve_tile_alloc(tmp_path) == []


def test_spelling(monkeypatch):
    assert export_text.same("Pikachu", "PIKACHU")
    monkeypatch.setattr(export_text, "OWN_SPELLING", True)
    assert not export_text.same("Pikachu", "PIKACHU") and export_text.title("FAINT ATTACK") == "FAINT ATTACK"


def test_native_wording_keeps_blanks_and_outer_spaces(tmp_path):
    ours = {"gText_Yes": ("YES", "Yep"), "gText_Has": ("{STR_VAR_1} is here", "{STR_VAR_1} came"), "gText_Min": ("min. ", "mins"), "gText_Bad": ("One {STR_VAR_1}", "None")}
    base, hack, rows = bytearray(0x1000), bytearray(0x1000), []
    for i, (k, (a, b)) in enumerate(ours.items()):
        for rom, s in ((base, a), (hack, b)):
            raw = b"\xfd\x02".join(text.encode(x, False) for x in s.split("{STR_VAR_1}")) + b"\xff"
            rom[0x100 + 0x40 * i:0x100 + 0x40 * i + len(raw)] = raw
        rows.append(f"                0x{0x08000100 + 0x40 * i:08x}                {k}\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/strings.c").write_text("".join(f'const u8 {k}[] = _("{" " if k == "gText_Min" else ""}{a}");\n' for k, (a, _) in ours.items()))
    done = resolve_strings.native_wording(bytes(hack), bytes(base), "".join(rows), tmp_path)
    t = (tmp_path / "src/strings.c").read_text()
    assert '_("Yep")' in t and '_("{STR_VAR_1} came")' in t and '_(" mins ")' in t and '_("One {STR_VAR_1}")' in t and len(done) == 3


def test_look_choice():
    assert own_menus.wanted("own") and own_menus.wanted("auto") and not own_menus.wanted("words") and not own_menus.wanted("expansion")


def _o(rom: bytes) -> own_menus.Original:
    return own_menus.Original(rom, BASE.read_bytes(), MAP)


@real
def test_follows_a_moved_thing():
    base = BASE.read_bytes()
    o = _o(base)
    a = o.symbols["gMonPaletteTable"][0]
    assert o.follow(a) == a - 0x08000000
    hack, i = bytearray(base), base.find(a.to_bytes(4, "little"))
    while i & 3:
        i = base.find(a.to_bytes(4, "little"), i + 1)
    hack[i:i + 4] = (0x08F00000).to_bytes(4, "little")
    assert _o(bytes(hack)).follow(a) == 0xF00000


@real
def test_plain_game_is_not_grey_and_not_mirrored():
    o = _o(BASE.read_bytes())
    src = own_summary.convert(o.source("src/pokemon_summary_screen.c"))
    assert not own_menus.grey_game(o) and not own_summary.moved(o) and own_summary.layout(o, src) == src and not own_pokedex.shows_stats(o)


@real
def test_mirrored_summary():
    base = bytearray(BASE.read_bytes())
    at = _o(bytes(base)).symbols["PrintInfoPage"][0] - 0x08000000 + 0x20
    assert base[at:at + 2] == b"\x2f\x22"
    base[at:at + 2] = b"\x44\x22"
    o = _o(bytes(base))
    t = own_summary.layout(o, own_summary.convert(o.source("src/pokemon_summary_screen.c")))
    assert "OwnStatColour(STAT_SPEED)" in t and "TRUE, 204, 76," in t and re.search(r"FONT_NORMAL, 68, 20,|68, 20,", t)
    base[at:at + 2] = b"\x45\x22"         # moved to somewhere this does not know: say so rather than draw it wrong
    o = _o(bytes(base))
    with pytest.raises(ValueError):
        own_summary.layout(o, own_summary.convert(o.source("src/pokemon_summary_screen.c")))


@real
def test_ghost_grey_is_grey():
    f = Path("/home/claude/rom/ghostgrey.gba")
    if not f.exists():
        pytest.skip("no Ghost Grey here")
    o = _o(f.read_bytes())
    assert own_menus.grey_game(o) and own_pokedex.shows_stats(o) and o.words("gText_PokeSum_PageName_PokemonInfo") == "Pokémon Info"


@real
def test_battle_messages_come_from_the_rom(tmp_path):
    tree = next(iter(sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/src/battle_message.c"))), None)
    if not tree:
        pytest.skip("no expansion here")
    from upc import battle_text
    (tmp_path / "src").mkdir()
    (tmp_path / "src/battle_message.c").write_text(tree.read_text())
    rom = BASE.read_bytes()
    r = battle_text.apply(rom, rom, MAP.read_text(), tmp_path)
    assert len(r["written"]) > 380 and len(r["kept"]) <= 5
    t = (tmp_path / "src/battle_message.c").read_text()
    assert t.count("UpcRewrapWideLines") == 2 and battle_text.apply(rom, rom, MAP.read_text(), tmp_path) == {"written": [], "kept": []}


@real
def test_message_box_bag_and_colours(tmp_path):
    tree = next(iter(sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/"))), None)
    if not tree:
        pytest.skip("no expansion here")
    for f in ("src/battle_bg.c", "src/battle_anim.c", "src/battle_message.c", "src/item_menu.c", "src/pokemon.c", "include/battle_message.h", "graphics/text_window/text_pal2.pal"):
        (tmp_path / f).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / f).write_bytes((tree / f).read_bytes())
    rom = bytearray(BASE.read_bytes())
    at = _o(bytes(rom)).symbols["gTextWindowPalettes"][0] - 0x08000000
    assert own_menus.bar_colours(bytes(rom), bytes(rom), MAP, tmp_path) == []
    rom[at + 64 + 30:at + 64 + 32] = b"\x1f\x00"
    assert own_menus.bar_colours(bytes(rom), BASE.read_bytes(), MAP, tmp_path)
    assert (tmp_path / "graphics/text_window/text_pal2.pal").read_text().splitlines()[-1] == "255 0 0"
    o = _o(bytes(rom))
    assert own_menus.message_box(o, tmp_path) and own_menus.bag_letters(o, tmp_path) and "25 names" in own_menus.natures(o, tmp_path)
    assert 'COMPOUND_STRING("HARDY")' in (tmp_path / "src/pokemon.c").read_text() and own_menus.greys(o, tmp_path) is None
    assert ".fontId = FONT_NORMAL," in (tmp_path / "src/item_menu.c").read_text()


@real
def test_credits_name_the_hacks_people(tmp_path):
    from upc import own_credits
    tree = next(iter(sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/src/credits_frlg.c"))), None)
    if not tree:
        pytest.skip("no expansion here")
    (tmp_path / "src").mkdir()
    f = tmp_path / own_credits.FILE
    f.write_text(tree.read_text())
    rom = bytearray(BASE.read_bytes())
    o = _o(bytes(rom))
    assert own_credits.apply(o, tmp_path) is None and f.read_text() == tree.read_text()
    at = o.symbols["sCreditsTexts"][0] - 0x08000000 + 4
    rom[0xF00000:0xF00006] = text.encode("Wade")[:4] + b"\xfe\xff"
    rom[at:at + 4] = (0x08F00000).to_bytes(4, "little")
    assert own_credits.apply(_o(bytes(rom)), tmp_path).startswith("credits: the hack's own")
    assert 'COMPOUND_STRING("Wade\\n"), FALSE' in f.read_text() and "sUpcCreditsScene" not in f.read_text()


def test_a_text_the_expansion_picks_with_if_is_replaced_whole(monkeypatch):
    body = ('    {\n        .description = COMPOUND_STRING(\n            "a (b),\\n"\n        #if A >= B\n            "c"),\n        #else\n            "d"),\n        #endif\n'
            '    #if Q\n        .power = 3,\n    #endif\n')
    args = ("description", "COMPOUND_STRING", "Powers up.", {}, "n", False, True)
    assert export_text.text_field(body, *args) == body
    monkeypatch.setattr(export_text, "OWN_SPELLING", True)
    assert export_text.text_field(body, *args) == '    {\n        .description = COMPOUND_STRING(\n            "Powers up."),\n    #if Q\n        .power = 3,\n    #endif\n'


@real
def test_messages_beside_a_routine_the_hack_wrote_itself():
    f = Path("/home/claude/rom/radicalred.gba")
    if not f.exists():
        pytest.skip("no Radical Red here")
    from upc import battle_text
    t = battle_text.collect(f.read_bytes(), BASE.read_bytes(), MAP.read_text())["texts"]
    assert t["sText_WildPkmnAppeared"][1].startswith("A wild {") and t["sText_Trainer1WantsToBattle"][1].startswith("You are challenged by")


@real
def test_new_game_settings(tmp_path):
    rom = bytearray(BASE.read_bytes())
    f = tmp_path / "src/new_game.c"
    f.parent.mkdir()
    was = "static void SetDefaultOptions(void)\n{\n    gSaveBlock2Ptr->optionsTextSpeed = OPTIONS_TEXT_SPEED_MID;\n    gSaveBlock2Ptr->optionsWindowFrameType = 0;\n}\n"
    f.write_text(was)
    m = MAP.read_text()
    assert resolve.resolve_default_options(tmp_path, bytes(rom), bytes(rom), m) == [] and f.read_text() == was
    rom[0x5496C:0x5496E] = b"\x12\x20"        # text speed 2, border 2, as Rocket Edition has it
    assert resolve.resolve_default_options(tmp_path, bytes(rom), BASE.read_bytes(), m)
    assert "optionsTextSpeed = 2;" in f.read_text() and "optionsWindowFrameType = 2;" in f.read_text()


@real
def test_space_inside_a_name_is_as_wide_as_a_space(tmp_path):
    tree = next(iter(sorted((Path.home() / ".cache/upc").glob("pokeemerald-expansion-*/"))), None)
    if not tree:
        pytest.skip("no expansion here")
    import shutil
    shutil.copytree(tree / "graphics/fonts", tmp_path / "graphics/fonts")
    for f in ("src/fonts.c", "src/text.c", "include/text.h"):
        (tmp_path / f).parent.mkdir(exist_ok=True)
        shutil.copy(tree / f, tmp_path / f)
    assert re.search(r"CHAR_NBSP\s+0x%02X\b" % own_menus.NBSP, (tree / "include/constants/characters.h").read_text())
    rom = bytearray(BASE.read_bytes())
    rom[_o(bytes(rom)).symbols["sFontNormalLatinGlyphWidths"][0] - 0x08000000 + own_menus.NBSP] = 0
    assert own_menus.fonts(_o(bytes(rom)), tmp_path).startswith("letters: the game's own")
    widths = re.search(r"gFontNormalLatinGlyphWidths\[\] = \{([^}]*)\}", (tmp_path / "src/fonts.c").read_text())[1]
    widths = [int(v) for v in re.findall(r"\d+", widths)]
    assert widths[own_menus.NBSP] == widths[0] > 0


def test_a_named_description_ends_on_its_line():
    body = "        .a = 1,\n        .description = gEeveePokedexText,\n        .frontPic = gMonFrontPic_Eevee,\n        .frontPicSize = MON_COORDS_SIZE(40, 48),\n"
    a, b = export_text._whole_field(body, "description")
    assert body[a:b] == ".description = gEeveePokedexText,\n"
    body = '        .description = COMPOUND_STRING(\n#if X\n            "a"),\n#else\n            "b"),\n#endif\n        .z = 1,\n'
    a, b = export_text._whole_field(body, "description")
    assert body[b:] == "        .z = 1,\n"
    body = '        .description = COMPOUND_STRING(\n            "a "BINDING" (b)"),\n        .z = F(1),\n'
    assert body[export_text._whole_field(body, "description")[1]:] == "        .z = F(1),\n"
