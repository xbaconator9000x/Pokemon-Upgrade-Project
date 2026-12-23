"""Numbers in script variables that turn out to be items, species or moves (upc/idflow.py), and commands a hack rewrote."""
import struct

from upc import idflow, scripts


class FakeRom:
    size = 0x2000000

    def is_ptr(self, v):
        return v >> 24 in (8, 9)

    def off(self, v):
        return v & 0x1FFFFFF


def cmd(o, name, **a):
    return {"offset": o, "name": name, "args": a}


P = 0x08000000


def test_a_prize_number_is_followed_through_a_jump_and_a_copy():
    s = {0x100: [cmd(0x100, "setvar", destination=0x4001, value=0xD7), cmd(0x105, "goto", destination=P + 0x200)],
         0x200: [cmd(0x200, "bufferstring", string_var=0, text=0), cmd(0x206, "setorcopyvar", destination=0x8000, source=0x4001),
                 cmd(0x20B, "callstd", function=0), cmd(0x20D, "end")]}
    assert idflow.families(FakeRom(), s) == {0x100: "item"}


def test_a_routine_goes_back_to_its_own_caller():
    # two scripts share a routine; only one of them uses its variable as a species
    s = {0x100: [cmd(0x100, "setvar", destination=0x4001, value=25), cmd(0x105, "call", destination=P + 0x300),
                 cmd(0x10A, "playmoncry", species=0x4001, mode=0), cmd(0x10F, "end")],
         0x200: [cmd(0x200, "setvar", destination=0x4001, value=3), cmd(0x205, "call", destination=P + 0x300), cmd(0x20A, "end")],
         0x300: [cmd(0x300, "nop"), cmd(0x301, "return")]}
    assert idflow.families(FakeRom(), s) == {0x100: "species"}


def test_comparisons_get_the_name_only_when_they_ask_for_the_same():
    def script(cond):
        return {0x100: [cmd(0x100, "bufferitemname", string_var=0, item=0x4001), cmd(0x105, "compare_var_to_value", var=0x4001, value=13),
                        cmd(0x10A, "goto_if", condition=cond, destination=P + 0x200), cmd(0x110, "end")], 0x200: [cmd(0x200, "end")]}
    assert idflow.families(FakeRom(), script(1)) == {0x105: "item"}
    assert idflow.families(FakeRom(), script(2)) == {}


def test_a_new_value_ends_the_old_one():
    s = {0x100: [cmd(0x100, "setvar", destination=0x4001, value=2), cmd(0x105, "setvar", destination=0x4001, value=13),
                 cmd(0x10A, "additem", itemId=0x4001, quantity=1), cmd(0x10F, "end")]}
    assert idflow.families(FakeRom(), s) == {0x105: "item"}


def test_a_carried_routine_gets_and_gives_the_hacks_numbers():
    s = {0x100: [cmd(0x100, "setvar", destination=0x8004, value=30), cmd(0x105, "showmonpic", species=0x8004, x=0, y=0),
                 cmd(0x10A, "callnative", func=P + 0x9001), cmd(0x10F, "additem", itemId=0x8000, quantity=1), cmd(0x114, "end")]}
    crossing = {}
    fams = idflow.families(FakeRom(), s, lambda c: {0x8000, 0x8004} if c["name"] == "callnative" else set(), crossing)
    assert fams == {0x100: "species"}
    assert crossing == {0x10A: ((0x8000, "item"), (0x8004, "species"))}


def test_a_command_the_hack_rewrote_is_read_its_way():
    class Rom:
        game_code, revision = "BPRE", 0
        data = bytearray(0x200000)
    d = Rom.data
    struct.pack_into("<I", d, scripts.SCRIPT_TABLE_REF, P + 0x100000)
    for i in range(scripts.SCRIPT_TABLE_SIZE):
        struct.pack_into("<I", d, 0x100000 + 4 * i, P + 0x110001)
    sig = next(k for k, v in scripts.REWRITTEN.items() if v[0] == "lock_faceplayer")
    struct.pack_into("<8H", d, 0x120000, *sig)
    struct.pack_into("<I", d, 0x100000 + 4 * 0x81, P + 0x120001)
    defs = scripts.defs_for(Rom())
    assert defs[0x81]["name"] == "lock_faceplayer" and defs[0x81]["fields"] == []
    assert defs[0x6A]["name"] == "lock" and scripts.load_defs("firered")[0x81]["name"] == "bufferdecorationname"


def test_nothing_waits_again_after_a_list_menu():
    from upc import translate
    n = next(iter(translate.CFRU_LISTS), None)
    if n is None:
        translate.CFRU_LISTS[0] = ["One", "Two"]
        n = 0
    out = translate._dynamic_multichoice([f"\tsetvar VAR_0x8000, {n}", "\t@upc-cfrulist", "\twaitstate", "\tend"], translate.Result())
    assert "\tspecial UpcListMenuResult" in out and "\twaitstate" not in out
