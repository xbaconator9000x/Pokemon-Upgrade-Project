"""make_ruby_test.py CLEAN.gba POKERUBY OUT.gba: like make_emerald_test.py, a Ruby or Sapphire hack of one change of each kind, to test the converter with."""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from upc import text                                                                           # noqa: E402
from upc.export_tilesets import lz77_compress, lz77_decompress                                 # noqa: E402
from upc.rom import Rom                                                                        # noqa: E402
from upc.ruby import RubyRef, names                                                            # noqa: E402

P = 0x08000000


def make(clean: bytes, decomp: Path) -> bytes:
    with names():
        ref = RubyRef(Rom(clean), Rom(clean), decomp)
    d, at, free = bytearray(clean), ref.at, [0x6C0000]

    def put(data: bytes, align: int = 4) -> int:
        free[0] = (free[0] + align - 1) & -align
        d[free[0]:free[0] + len(data)] = data
        free[0] += len(data)
        return free[0] - len(data)

    def aim(o: int, new: int) -> None:
        old, i = struct.pack("<I", P + o), 0
        while (i := clean.find(old, i)) >= 0:
            d[i:i + 4] = struct.pack("<I", P + new)
            i += 1

    say = lambda s: put(text.encode(s), 1)
    u16 = lambda o, *v: d.__setitem__(slice(o, o + 2 * len(v)), struct.pack(f"<{len(v)}H", *v))
    word = lambda o: struct.unpack_from("<I", clean, o)[0]
    ptr = lambda o: struct.pack("<I", P + o)
    # a text over the old one, a longer one elsewhere, a script of a shared file and one of a map that say something new
    t = at["Common_EventScript_PkmnCenterNurse"]
    aim(at["gText_NurseJoy_Welcome"], say("Hello from the test nurse!"))
    girl = at["OldaleTown_EventScript_Girl"]
    d[girl:girl + 9] = b"\x0F\x00" + ptr(say("The girl of OLDALE says something else now.")) + b"\x09\x02\x02"
    # a new map in group 0, a copy of Littleroot with other blocks and a person
    lay = at["LittlerootTown_Layout"]
    w, h, border, blocks, pri, sec = struct.unpack_from("<6I", clean, lay)
    cells = bytearray(clean[blocks - P:blocks - P + 2 * w * h])
    cells[0:8] = cells[40:48]
    l2, layouts = put(struct.pack("<6I", w, h, border, P + put(bytes(cells)), pri, sec)), at["gMapLayouts"]
    n = ref.size(layouts) // 4
    while not word(layouts + 4 * (n - 1)):
        n -= 1
    aim(layouts, put(clean[layouts:layouts + 4 * n] + ptr(l2)))
    talk = put(b"\x5C\x00" + struct.pack("<HH", 265, 0) + ptr(say("Test battle!")) + ptr(say("You are good!")) + b"\x0F\x00" + ptr(say("A script of its own. {EVIL_TEAM}?".replace("{EVIL_TEAM}", "X"))) + b"\x09\x04"
               + b"\x29" + struct.pack("<H", 0x860 - 0x60 + 7) + b"\x29" + struct.pack("<H", 0x4F0) + b"\x16" + struct.pack("<HH", 0x40F1, 3) + b"\x02", 1)
    person = struct.pack("<BBBBhhBBBBHHIHH", 1, 5, 0, 0, 8, 8, 3, 8, 0x11, 0, 1, 3, P + talk, 0, 0)
    ev = put(struct.pack("<4B4I", 1, 1, 0, 0, P + put(person), P + put(struct.pack("<HHBBBB", 5, 8, 0, 0, 9, 0)), 0, 0))
    head = bytearray(clean[at["LittlerootTown"]:at["LittlerootTown"] + 28])
    head[0:4], head[4:8], head[8:12], head[12:16], head[18:20] = ptr(l2), ptr(ev), ptr(put(b"\0")), b"\0\0\0\0", struct.pack("<H", n + 1)
    g0 = at["gMapGroup_TownsAndRoutes"]
    k = ref.size(g0) // 4
    aim(g0, put(clean[g0:g0 + 4 * k] + ptr(put(bytes(head)))))
    # Littleroot: one block and the first door
    u16(blocks - P + 2 * 30, 0x3001)
    events = word(at["LittlerootTown"] + 4) - P
    warps = word(events + 8) - P
    d[warps + 5:warps + 8] = bytes([0, k, 0])
    # numbers
    party = word(at["gTrainers"] + 40 * 265 + 36) - P
    u16(party + 2, 7, 25)
    u16(at["gBattleMoves"] + 12, 55 << 8)
    d[at["gBaseStats"] + 28] = 99
    d[at["gSpeciesNames"] + 11 * 16:at["gSpeciesNames"] + 11 * 17] = text.encode("TESTY").ljust(11, b"\xff")
    d[at["gLevelUpLearnsets"] + 4:at["gLevelUpLearnsets"] + 8] = ptr(put(struct.pack("<4H", 1 << 9 | 33, 5 << 9 | 52, 60 << 9 | 53, 0xFFFF)))
    wild = next(i for i in range(200) if clean[at["gWildMonHeaders"] + 20 * i:][:2] == bytes([0, 16]))
    mons = word(word(at["gWildMonHeaders"] + 20 * wild + 4) - P + 4) - P
    d[mons:mons + 4] = struct.pack("<BBH", 8, 9, 280)
    u16(at["sStarterMons"], 1, 4, 7)
    m = at["NewGameInitData"]
    money = next(o for o in range(m & ~3, m + ref.size(m), 4) if word(o) == 3000)
    d[money:money + 4] = struct.pack("<I", 12345)
    # pictures
    aim(at["gMonFrontPic_Bulbasaur"], at["gMonFrontPic_Pikachu"])
    tiles = bytearray(lz77_decompress(clean, at["gTrainerFrontPic_Hiker"]))
    tiles[0:32] = bytes([0x11] * 32)
    aim(at["gTrainerFrontPic_Hiker"], put(lz77_compress(bytes(tiles))))
    door = word(at["gDoorAnimGraphicsTable"] + 12 * 1 + 4) - P
    d[door:door + 32] = bytes([0x11] * 32)
    u16(at["gUnknown_08E9F624"] + 2, 0x7C1F)
    assert t
    return bytes(d)


if __name__ == "__main__":
    Path(sys.argv[3]).write_bytes(make(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2])))
