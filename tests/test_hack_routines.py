import struct
from types import SimpleNamespace

from upc import export_scripts, native, script_code, translate


def _put(data, o, sig, lit, targets):
    """Write the code described by `sig` at `o`; literals go from `lit`, calls go to a stub per first instruction."""
    for t in sig:
        if isinstance(t, int):
            struct.pack_into("<H", data, o, t)
        elif t[0] == "bl":
            if t[1] not in targets:
                targets[t[1]] = 0x600 + 2 * len(targets)
                struct.pack_into("<H", data, targets[t[1]], t[1])
            off = targets[t[1]] - (o + 4)
            struct.pack_into("<2H", data, o, 0xF000 | off >> 12 & 0x7FF, 0xF800 | off >> 1 & 0x7FF)
            o += 2
        else:
            struct.pack_into("<H", data, o, 0x4800 | t[0] << 8 | (lit - ((o + 4) & ~3)) // 4)
            struct.pack_into("<I", data, lit, t[1])
            lit += 4
        o += 2


def _rom(data):
    return SimpleNamespace(data=bytes(data), is_ptr=lambda v: False)


def test_hack_special_becomes_a_helper():
    for name, sig in native.SPECIAL_SIGNATURES.items():
        if name in ("dyn_multi", "dyn_multi_ash"):
            continue   # not a helper: rewritten into dynmultipush (test below)
        data = bytearray(0x70000)
        struct.pack_into("<I", data, native.SPECIAL_TABLE_LITERAL, 0x08000800)
        struct.pack_into("<I", data, 0x800 + 4 * 62, 0x08000101)
        _put(data, 0x100, sig, 0x200, {})
        assert native.special_helper(_rom(data), 62) == native.SPECIAL_HELPERS[name]
        res = translate.Result()
        cmd = {"name": "specialvar", "args": {"output": 0x800D, "special_id": 62}, "offset": 0}
        out = translate.translate_body(_rom(data), [cmd], {"specialvar": ["output", "function"]}, res)
        assert out[0].endswith(native.SPECIAL_HELPERS[name]) and not res.issues
        assert native.SPECIAL_HELPERS[name] in {**export_scripts.HELPERS, **script_code.HELPERS}
    assert native.special_helper(_rom(bytes(0x70000)), 62) is None


def test_get_player_xy_is_a_command():
    cmd = {"name": "special", "args": {"special_id": 143}, "offset": 0}
    res = translate.Result()
    out = translate.translate_body(_rom(b""), [cmd], {"special": ["function"]}, res)
    assert out == ["\tgetplayerxy VAR_0x8004, VAR_0x8005"] and not res.issues


def test_character_select_confirms_the_default():
    data = bytearray(0x700)
    _put(data, 0x100, native.CHARSELECT, 0x300, {})
    cmds = [{"name": "callnative", "args": {"func": 0x08000101}}]
    out = translate.translate_body(_rom(data), cmds, {}, translate.Result())
    assert out == ["\tsetvar VAR_RESULT, 1 @ UPC: character select, default confirmed"]


def _gift_rom():
    data = bytearray(0x700)
    _put(data, 0x400, native.PICKER, 0x500, {})
    struct.pack_into("<10H", data, 0x100, 0x4806, 0xB510, 0x3004, 0x2103, 0xF000, 0xF800, 0x4B04, 0x8018, 0xBD10, 0)
    off = 0x400 - (0x108 + 4)
    struct.pack_into("<2H", data, 0x108, 0xF000 | off >> 12 & 0x7FF, 0xF800 | off >> 1 & 0x7FF)
    struct.pack_into("<I", data, ((0x100 + 4) & ~3) + 6 * 4, 0x08000200)
    struct.pack_into("<I", data, ((0x10C + 4) & ~3) + 4 * 4, 0x020370D0)
    struct.pack_into("<3H", data, 0x204, 14, 14, 21)
    return _rom(data)


def test_gift_picker():
    assert native.gift_items(_gift_rom(), 0x08000101) == [14, 14, 21]
    ctx = translate.Ctx(value=lambda cmd, arg, v, a: f"ITEM_{v}")
    ctx.hint = SimpleNamespace(setvar=None, item=None)
    cmds = [{"name": "callnative", "args": {"func": 0x08000101}}]
    out = translate.translate_body(_gift_rom(), cmds, {}, translate.Result(), ctx)
    assert "\trandom 3" in out and out.count("\tcheckitemspace ITEM_14") == 1
    assert out.count("\tsetvar VAR_0x8000, ITEM_14") == 3  # the fallback and two of the three picks
    # without item names the call stays a no-op
    assert translate.translate_body(_gift_rom(), cmds, {}, translate.Result())[0].startswith("\tnop")


def _picker_rom():
    """r0 = VarGet(0x50DF); result = 600 if r0 == 2 else 537."""
    data = bytearray(0x200)
    code = [0xB510, 0x4807, 0x4B07, 0xF000, 0xF800, 0x2802, 0xD001, 0x4808, 0xE000, 0x4805, 0x4B05, 0x8018, 0xBD10]
    struct.pack_into(f"<{len(code)}H", data, 0x100, *code)
    off = 0x180 - (0x106 + 4)
    struct.pack_into("<2H", data, 0x106, 0xF000 | off >> 12 & 0x7FF, 0xF800 | off >> 1 & 0x7FF)
    struct.pack_into("<H", data, 0x180, 0x4718)
    for ins, value in ((0x102, 0x50DF), (0x104, 0x0806E569), (0x10E, 537), (0x112, 600), (0x114, 0x020370D0)):
        h = struct.unpack_from("<H", data, ins)[0]
        struct.pack_into("<I", data, ((ins + 4) & ~3) + (h & 0xFF) * 4, value)
    return _rom(data)


def test_trainer_picker_with_difficulty_unset():
    assert native.pick_result(_picker_rom(), 0x08000101) == {0x800D: 537}
    cmds = [{"name": "callnative", "args": {"func": 0x08000101}},
            {"name": "trainerbattle", "args": {"type": 3, "trainer": 0x800D, "local_id": 0, "pointer1": 5}, "offset": 0}]
    res = translate.Result()
    out = translate.translate_body(_picker_rom(), cmds, {}, res)
    assert out == [f"\ttrainerbattle_no_intro {translate._TRAINER_NAMES['537']}, 5"] and not res.issues


def test_trainer_picker_gives_up_on_unknown_code():
    assert native.pick_result(_rom(bytes(0x100) + struct.pack("<H", 0xDF00) + bytes(20)), 0x08000101) is None


def test_trainer_picker_reading_story_progress_is_left_alone():
    rom = _picker_rom()
    data = bytearray(rom.data)
    at = data.index(struct.pack("<I", native.VAR_DIFFICULTY))
    struct.pack_into("<I", data, at, 0x50AE)
    assert native.pick_result(_rom(data), 0x08000101) is None


def test_cfru_dynamic_multichoice_becomes_dynmultistack():
    res = translate.Result()
    out = ["\tsetvar VAR_0x8006, 0", "\tloadword 0, T_A", "\t@upc-dynmulti",
           "\tsetvar VAR_0x8006, 1", "\tloadword 0, T_B", "\t@upc-dynmulti",
           "\tmultichoicedefault 0x14, 8, MULTI_THIRSTY_GIRL_FRESH_WATER, 1, 0", "\tend"]
    assert translate._dynamic_multichoice(out, res) == [
        "\tdynmultipush T_A, 0", "\tdynmultipush T_B, 1",
        "\tdynmultistack 0x14, 8, 0, 2, FALSE, 1, DYN_MULTICHOICE_CB_NONE", "\tend"]



def test_hidecoinsbox_without_a_coins_box_is_dropped():
    res = translate.Result()
    out = ["\tsetspeaker T_NAME", "\tmsgbox T_A, MSGBOX_DEFAULT", "\thidecoinsbox", "\tend"]
    assert translate._dynamic_multichoice(out, res)[2].startswith("\tnop @")
    out = ["\tshowcoinsbox 0, 0", "\tmsgbox T_A, MSGBOX_DEFAULT", "\thidecoinsbox", "\tend"]
    assert translate._dynamic_multichoice(out, res)[2] == "\thidecoinsbox"


def test_cfru_list_menu_becomes_dynmultistack():
    translate.CFRU_LISTS.clear()
    translate.CFRU_LISTS[6] = [0x08000000, 0x08000010]
    res = translate.Result()
    out = ["\tsetvar VAR_0x8000, 6", "\tsetvar VAR_0x8001, 6", "\tsetvar VAR_0x8004, 0", "\t@upc-cfrulist", "\twaitstate"]
    got = translate._dynamic_multichoice(out, res)
    translate.CFRU_LISTS.clear()
    assert got[3:7] == ["\tdynmultipush UpcList_6_0, 0", "\tdynmultipush UpcList_6_1, 1",
                        "\tdynmultistack 0, 0, FALSE, 6, FALSE, 0, DYN_MULTICHOICE_CB_NONE",
                        "\tspecial UpcListMenuResult"]


def test_pend_in_a_main_track_does_not_end_it():
    from upc import m4a
    # header: 1 track, voicegroup, track at 0x10; track: VOL, PEND (stray), wait, GOTO back to 0x10
    r = bytearray(0x40)
    r[0:4] = bytes([1, 0, 0, 0]); r[4:8] = (0x08000030).to_bytes(4, "little"); r[8:12] = (0x08000010).to_bytes(4, "little")
    r[0x10:0x1B] = bytes([0xBE, 0x40, 0xB4, 0x80, 0xB2]) + (0x08000010).to_bytes(4, "little") + b"\xb1\xb1"
    s = m4a.read_song(bytes(r), 0)
    assert s.segments == [(0x10, 0x19)] and s.slots == [0x15]
