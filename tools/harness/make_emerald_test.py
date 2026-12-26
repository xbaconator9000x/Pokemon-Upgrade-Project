"""make_emerald_test.py CLEAN_EMERALD.gba POKEEMERALD OUT.gba: a hack of one change of each kind, made the way the map editors make them (written over the
original, or put in free space with the pointers changed), to test the Emerald converter with. What it did is printed as JSON."""
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from upc import text                                                                           # noqa: E402
from upc.emerald_base import Ref                                                               # noqa: E402
from upc.export_tilesets import lz77_compress, lz77_decompress                                 # noqa: E402
from upc.rom import Rom                                                                        # noqa: E402

P = 0x08000000


def make(clean: bytes, decomp: Path) -> tuple[bytes, dict]:
    ref, d, free, said = Ref(Rom(clean), Rom(clean), decomp), bytearray(clean), [0xE40000], {}
    at = ref.at

    def put(data: bytes, align: int = 4) -> int:
        free[0] = (free[0] + align - 1) & -align
        o = free[0]
        d[o:o + len(data)] = data
        free[0] += len(data)
        return o

    def aim(o: int, new: int) -> None:                  # every pointer to it, aligned or not
        old, i = struct.pack("<I", P + o), 0
        while (i := clean.find(old, i)) >= 0:
            d[i:i + 4] = struct.pack("<I", P + new)
            i += 1

    say = lambda s: put(text.encode(s), 1)
    u16 = lambda o, *v: d.__setitem__(slice(o, o + 2 * len(v)), struct.pack(f"<{len(v)}H", *v))
    ptr = lambda o: struct.pack("<I", P + o)
    # a text written over in place, a longer one put elsewhere
    a = at["LittlerootTown_Text_TownSign"]
    d[a:a + 12] = text.encode("TESTVILLE 1")
    aim(at["OldaleTown_Text_TownSign"], say("A much longer sign for OLDALE TOWN, written by a test."))
    # a new map in group 0: a copy of Littleroot's layout with other blocks, a new second tileset, a person who battles, a shop and a sign
    lay = at["LittlerootTown_Layout"]
    w, h, border, blocks, pri, sec = struct.unpack_from("<6I", clean, lay)
    new_blocks = bytearray(clean[blocks - P:blocks - P + 2 * w * h])
    new_blocks[0:8] = new_blocks[40:48]
    ts = bytearray(clean[sec - P:sec - P + 24])
    pals = bytearray(clean[struct.unpack_from("<I", ts, 8)[0] - P:][:512])
    pals[6 * 32 + 2:6 * 32 + 4] = b"\x1f\x00"
    ts[8:12] = ptr(put(bytes(pals)))
    l2 = put(struct.pack("<6I", w, h, border, P + put(bytes(new_blocks)), pri, P + put(bytes(ts))))
    layouts = at["gMapLayouts"]
    table = clean[layouts:layouts + 4 * 441]
    aim(layouts, put(table + ptr(l2)))
    win = say("You are good!$".rstrip("$"))
    mart = put(struct.pack("<4H", 13, 4, 289, 0))
    walk = put(bytes([0x10, 0x11, 0xFE]), 1)
    fight = put(b"\x5C\x00" + struct.pack("<HH", 318, 0) + ptr(say("Test battle!")) + ptr(win) + b"\x0F\x00" + ptr(say("Buy something.")) + b"\x09\x04"
                + b"\x4F" + struct.pack("<H", 1) + ptr(walk) + b"\x51\x00\x00" + b"\x16\x00\x80" + struct.pack("<H", 277) + b"\x7D\x00\x00\x80"
                + b"\x86" + ptr(mart) + b"\x29" + struct.pack("<H", 0x60) + b"\x02", 1)
    sign = put(b"\x0F\x00" + ptr(say("A new sign.")) + b"\x09\x03\x02", 1)
    person = struct.pack("<BBBBhhBBBBHHIHH", 1, 5, 0, 0, 8, 8, 3, 8, 0x11, 0, 1, 3, P + fight, 0, 0)
    ev = put(struct.pack("<4B4I", 1, 1, 0, 2, P + put(person), P + put(struct.pack("<HHBBBB", 5, 8, 0, 0, 9, 0)), 0,
                         P + put(struct.pack("<HHBBHI", 3, 3, 0, 0, 0, P + sign) + struct.pack("<HHBBHHH", 4, 4, 0, 7, 0, 13, 5))))
    head = bytearray(clean[at["LittlerootTown"]:at["LittlerootTown"] + 28])
    head[0:4], head[4:8], head[8:12], head[12:16] = ptr(l2), ptr(ev), ptr(put(b"\0")), b"\0\0\0\0"
    head[18:20] = struct.pack("<H", 442)
    new_head = put(bytes(head))
    g0 = at["gMapGroup_TownsAndRoutes"]
    aim(g0, put(clean[g0:g0 + 4 * 57] + ptr(new_head)))
    # Littleroot itself: one block, another song, its first door leads to the new map
    u16(blocks - P + 2 * 30, 0x3001)
    u16(at["LittlerootTown"] + 16, 420)
    warps = at["LittlerootTown_MapWarps"] if "LittlerootTown_MapWarps" in at else None
    d[warps + 5:warps + 8] = bytes([0, 57, 0])
    # numbers
    u16(at["gTrainers"] + 40 * 318 + 0, struct.unpack_from("<H", clean, at["gTrainers"] + 40 * 318)[0])
    party = struct.unpack_from("<I", clean, at["gTrainers"] + 40 * 318 + 36)[0] - P
    u16(party + 2, 7, 25)
    d[at["gTrainers"] + 40 * 318 + 3] = 5
    u16(at["gBattleMoves"] + 12 * 1 + 0, 0 | 55 << 8)
    d[at["gSpeciesInfo"] + 28 * 1] = 99
    d[at["gSpeciesNames"] + 11 * 16:at["gSpeciesNames"] + 11 * 17] = text.encode("TESTY").ljust(11, b"\xff")
    learn = at["gLevelUpLearnsets"]
    d[learn + 4 * 1:learn + 4 * 2] = ptr(put(struct.pack("<4H", 1 << 9 | 33, 5 << 9 | 52, 60 << 9 | 53, 0xFFFF)))
    u16(at["gEvolutionTable"] + 40 * 1 + 2, 12)
    u16(at["sTMHMMoves"], 53)
    wild = next(i for i in range(200) if clean[at["gWildMonHeaders"] + 20 * i:][:2] == bytes([0, 16]))
    info = struct.unpack_from("<I", clean, at["gWildMonHeaders"] + 20 * wild + 4)[0] - P
    mons = struct.unpack_from("<I", clean, info + 4)[0] - P
    d[mons:mons + 4] = struct.pack("<BBH", 8, 9, 280)
    u16(at["sStarterMon"], 1, 4, 7)
    d[at["gRegionMapEntries"] + 4:at["gRegionMapEntries"] + 8] = ptr(say("TESTVILLE"))
    d[at["gTrainerClassNames"] + 13 * 5:at["gTrainerClassNames"] + 13 * 6] = text.encode("TEST CLASS").ljust(13, b"\xff")
    d[at["gText_MenuPokedex"] if "gText_MenuPokedex" in at else at["gText_Pokemon"]] ^= 0
    s = at.get("gText_SavingPlayer")
    if s:
        d[s:s + 7] = text.encode("PERSON")
        said["string"] = "gText_SavingPlayer"
    # pictures: Bulbasaur looks like Pikachu, a trainer's picture and the colours of the title screen
    aim(at["gMonFrontPic_Bulbasaur"], at["gMonFrontPic_Pikachu"])
    aim(at["gMonPalette_Bulbasaur"], at["gMonPalette_Pikachu"])
    tiles = bytearray(lz77_decompress(clean, at["gTrainerFrontPic_Hiker"]))
    tiles[0:32] = bytes([0x11] * 32)
    aim(at["gTrainerFrontPic_Hiker"], put(lz77_compress(bytes(tiles))))
    title = at["gTitleScreenBgPalettes"]
    u16(title + 2, 0x7C1F)
    # a new game starts beside the lorry, with more money
    warp = at["WarpToTruck"]
    said["warp"] = clean[warp:warp + ref.size(warp)].hex()
    for o in range(warp, warp + ref.size(warp), 2):
        if clean[o:o + 2] == struct.pack("<H", 0x2019):         # mov r0, #25 (the map group)
            d[o:o + 2] = struct.pack("<H", 0x2000)
        if clean[o:o + 2] == struct.pack("<H", 0x2128):         # mov r1, #40
            d[o:o + 2] = struct.pack("<H", 0x2139)
    scene = at["CB2_NewGame"]
    i = clean.index(struct.pack("<I", P + at["ExecuteTruckSequence"] + 1), scene, scene + ref.size(scene))
    d[i:i + 4] = struct.pack("<I", P + at["FieldCB_WarpExitFadeFromBlack"] + 1)
    # Littleroot's song is one of its own: the Oldale one in its place
    song = at["gSongTable"]
    d[song + 8 * 420:song + 8 * 420 + 4] = clean[song + 8 * 405:song + 8 * 405 + 4]
    d.extend(b"\xff" * (0x1000000 - len(d)))
    return bytes(d[:0x1000000]), said


if __name__ == "__main__":
    out, said = make(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]))
    Path(sys.argv[3]).write_bytes(out)
    print(json.dumps(said))
