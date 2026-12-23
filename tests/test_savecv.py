"""The save converter: a vanilla-layout Pokemon goes through and comes out as the expansion's bit-packed one."""
import json
import os
import struct

import pytest

from upc import savecv

ORD = savecv.ORDERS


def vanilla_mon(species, level, moves, item=0, pid=0x12345678, otid=0x0A0B0C0D, ball=3, ability=1, egg=0, ivs=0x1F | 0x1F << 5):
    g = struct.pack("<HHIBBH", species, item, 1000, 0, 70, 0)
    a = struct.pack("<4H4B", *moves, 10, 20, 30, 40)
    e = bytes([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
    ivword = ivs | egg << 30 | ability << 31
    mi = struct.pack("<BBHII", 0, 5, level | 3 << 7 | ball << 11 | 1 << 15, ivword, 1 << 31 | 0b101)
    sub = {"G": g, "A": a, "E": e, "M": mi}
    dec = b"".join(sub[c] for c in ORD[pid % 24])
    chk = sum(struct.unpack("<24H", dec)) & 0xFFFF
    key = pid ^ otid
    enc = struct.pack("<12I", *[w ^ key for w in struct.unpack("<12I", dec)])
    head = struct.pack("<II10sBB7sBHH", pid, otid, b"\xbb\xbc\xbd\xff" + bytes(6), 2, 2, b"\xc1\xc2\xff" + bytes(4), 3, chk, 0)
    return head + enc


def decode(mon):
    pid, otid = struct.unpack_from("<II", mon, 0)
    key = pid ^ otid
    dec = struct.pack("<12I", *[w ^ key for w in struct.unpack("<12I", mon[32:80])])
    sub = {c: dec[i * 12:(i + 1) * 12] for i, c in enumerate(ORD[pid % 24])}
    assert sum(struct.unpack("<24H", dec)) & 0xFFFF == struct.unpack_from("<H", mon, 0x1C)[0]
    w0, w1, w2 = struct.unpack_from("<HHI", sub["G"], 0)
    a = struct.unpack_from("<4H", sub["A"], 0)
    ball = struct.unpack_from("<H", sub["G"], 10)[0] & 0x3F
    mi = struct.unpack_from("<BBHII", sub["M"], 0)
    return {"species": w0 & 0x7FF, "item": w1 & 0x3FF, "exp": w2 & 0x1FFFFF, "moves": [x & 0x7FF for x in a], "ball": ball,
            "level": mi[2] & 0x7F, "game": mi[2] >> 7 & 0xF, "gender": mi[2] >> 15, "ivs": mi[3] & 0x3FFFFFFF, "egg": mi[3] >> 30 & 1,
            "ability": mi[4] >> 29 & 3, "fateful": mi[4] >> 31, "ribbons": mi[4] & 0x7FFFFFF, "lang": mon[0x12] & 7, "flags": mon[0x13]}


M = {"species": {"6": 6, "150": 150, "252": 73}, "items": {"13": 13, "4": 4}, "moves": {}}


def test_mon_fields_survive():
    src = vanilla_mon(6, 36, [52, 53, 83, 0], item=13, ability=1, egg=0, ball=2)
    d = decode(savecv.convert_box_mon(src, M))
    assert d["species"] == 6 and d["item"] == 13 and d["moves"] == [52, 53, 83, 0] and d["exp"] == 1000
    assert d["level"] == 36 and d["game"] == 3 and d["gender"] == 1
    assert d["ball"] == 2           # gen 3 ball 2 (Great) is the expansion's BALL_GREAT = 2
    assert d["ability"] == 1        # the ability bit moved from the IV word to a two bit field
    assert d["ivs"] == 0x1F | 0x1F << 5 and d["egg"] == 0 and d["fateful"] == 1
    assert d["ribbons"] == 0b101 and d["lang"] == 2 and d["flags"] == 2


def test_species_renumbered_and_ball_mapped():
    d = decode(savecv.convert_box_mon(vanilla_mon(252, 5, [1, 0, 0, 0], ball=3), M))
    assert d["species"] == 73 and d["ball"] == 1


def test_stray_bytes_are_not_pokemon():
    junk = bytes(range(80))
    assert savecv.convert_box_mon(junk, M) == bytes(80)
    assert savecv.convert_box_mon(bytes(80), M) == bytes(80)


def test_checksum_and_save_roundtrip():
    sb2, sb1, pc = bytes([1]) * 0xF24, bytes([2]) * 0x3D68, bytes([3]) * 0x83D0
    raw = savecv.build_save(sb2, sb1, pc, bytes([9]) * 200)
    lay = {"SaveBlock2": {"size": 0xF24}, "SaveBlock1": {"size": 0x3D68}, "PokemonStorage": {"size": 0x83D0}}
    a, b, c = savecv.load_blocks(raw, lay)
    assert (a, b, c) == (sb2, sb1, pc)
    bad = bytearray(raw)
    bad[10] ^= 1
    bad[0x10000 + 10] ^= 1
    with pytest.raises(savecv.SaveError):
        savecv.load_blocks(bytes(bad), lay)


@pytest.mark.skipif(not os.path.exists("/tmp/map.json"), reason="needs a ported tree's map.json")
def test_real_ash_gray_save():
    m = json.load(open("/tmp/map.json"))
    f = "/mnt/user-data/uploads/77549cb6-Pokemon_Ash_Gray_2_4.5.3.sav"
    if not os.path.exists(f):
        pytest.skip("no sample save")
    out, rep = savecv.convert(open(f, "rb").read(), m)
    assert len(out) == 0x20000 and rep["map_found"]


@pytest.mark.skipif(not os.path.exists("/tmp/map.json"), reason="needs a ported tree's map.json")
def test_daycare_mon_converted():
    m = json.load(open("/tmp/map.json"))
    f = "/mnt/user-data/uploads/77549cb6-Pokemon_Ash_Gray_2_4.5.3.sav"
    if not os.path.exists(f):
        pytest.skip("no sample save")
    ls = m["layout"]["src"]
    sb2, sb1, pc = savecv.load_blocks(open(f, "rb").read(), ls)
    sb1 = bytearray(sb1)
    so = ls["SaveBlock1"]["fields"]["daycare"][0]
    sb1[so:so + 80] = vanilla_mon(150, 40, [94, 0, 0, 0])
    struct.pack_into("<HB", sb1, so + 2 * 0x8C, 0x1234, 7)
    out, _ = savecv.convert(savecv.build_save(sb2, bytes(sb1), pc, b""), m)
    ld = m["layout"]["dst"]
    _, d1, _ = savecv.load_blocks(out, ld)
    do = ld["SaveBlock1"]["fields"]["daycare"][0]
    assert decode(d1[do:do + 80])["species"] == 150
    assert struct.unpack_from("<II", d1, do + 2 * 0x8C) == (0x1234, 7)


def test_emerald_layout_save_converts():
    """An Emerald hack's save (Emerald's own layout, 4 byte day care personality and 1 byte step counter) converts. Needs the
    map.json made by `upc export --save-converter` (skipped without it)."""
    p = os.environ.get("EMERALD_MAP", "/tmp/em_map.json")
    if not os.path.exists(p):
        pytest.skip("no Emerald map.json")
    m = json.load(open(p))
    ls, ld = m["layout"]["src"], m["layout"]["dst"]
    F = lambda st, n: ls[st]["fields"][n][0]
    sb2 = bytearray(ls["SaveBlock2"]["size"])
    sb1 = bytearray(ls["SaveBlock1"]["size"])
    pc = bytearray(ls["PokemonStorage"]["size"])
    struct.pack_into("<I", sb2, F("SaveBlock2", "encryptionKey"), 0xA5A5)
    sb1[F("SaveBlock1", "playerPartyCount")] = 1
    p0 = F("SaveBlock1", "playerParty")
    sb1[p0:p0 + 100] = vanilla_mon(277, 12, [33, 45, 0, 0], item=13) + bytes(20)   # Emerald's Treecko is 277
    struct.pack_into("<bbbbhh", sb1, F("SaveBlock1", "location"), 0, 9, -1, 0, 5, 6)
    dc = F("SaveBlock1", "daycare")
    sb1[dc:dc + 80] = vanilla_mon(277, 5, [1, 0, 0, 0])
    struct.pack_into("<IB", sb1, dc + 280, 0xDEADBEEF, 7)
    raw = savecv.build_save(bytes(sb2), bytes(sb1), bytes(pc), bytes(116 * 14))
    out, rep = savecv.convert(raw, m)
    _, d1, _ = savecv.load_blocks(out, ld)
    G = lambda n: ld["SaveBlock1"]["fields"][n][0]
    mon = decode(d1[G("playerParty"):G("playerParty") + 80])
    assert mon["species"] == 252 and mon["item"] == 28 and mon["moves"] == [33, 45, 0, 0]   # the expansion numbers Treecko 252, Potion 28
    assert struct.unpack_from("<bbbbhh", d1, G("location"))[:2] == (0, 9)
    assert decode(d1[G("daycare"):G("daycare") + 80])["species"] == 252
    assert struct.unpack_from("<I", d1, G("daycare") + 280)[0] == 0xDEADBEEF and d1[G("daycare") + 284] == 7


def test_hall_of_fame_is_repacked_and_species_renumbered():
    tid, pers = 0x00010002, 0x00010003            # xor of the halves is 0: shiny
    nick = bytes([0xC1, 0xC2, 0xFF] + [0] * 7)
    mon = struct.pack("<IIH", tid, pers, 277 | 63 << 9) + nick
    hof = bytearray(7936)
    hof[0:20] = mon
    hof = bytes(hof)
    m = {"species": {"277": 252}, "probe": {"dst": {"hof_size": 24, "hof_lvl": 10, "hof_nick": 11}}}
    out = savecv.convert_hof(hof, m)
    t, p, bits = struct.unpack_from("<IIH", out, 0)
    assert (t, p) == (tid, pers) and bits & 1 == 1 and bits >> 1 == 252      # shiny flag, new species
    assert out[10] == 63 and out[11:21] == nick
    assert out[24:48] == bytes(24)                                           # an empty slot stays empty


def test_hall_of_fame_sectors_roundtrip():
    hof = bytes(range(256)) * 31
    raw = savecv.build_save(bytes(10), bytes(10), bytes(10), b"", hof=hof)
    assert savecv.read_hof(raw) == hof
    assert savecv.read_hof(bytes(0x20000)) is None


def test_ids_outside_pokemon_are_renumbered():
    ls = {"SaveBlock1": {"size": 100, "fields": {"registeredItem": [0, 2], "roamer": [4, 28], "mail": [40, 72]}}}
    sb1 = bytearray(200)
    struct.pack_into("<H", sb1, 0, 13)                 # registered item: Potion
    struct.pack_into("<H", sb1, 4 + 8, 277)            # roamer species
    struct.pack_into("<HH", sb1, 40 + 36 + 30, 277, 13)   # second mail: species, item
    m = {"species": {"277": 252}, "items": {"13": 28}, "moves": {},
         "probe": {"dst": {"roamer_species": 8, "mail_size": 36, "mail_species": 30, "mail_item": 32}}}
    rep = {}
    savecv._remap_ids(sb1, ls, ls, m, rep)
    assert struct.unpack_from("<H", sb1, 0)[0] == 28
    assert struct.unpack_from("<H", sb1, 12)[0] == 252
    assert struct.unpack_from("<HH", sb1, 40 + 36 + 30) == (252, 28)
    assert rep["ids_renumbered_elsewhere"] == 4


def test_extra_flag_sectors_are_read():
    ef = {"first": 0x900, "last": 0x1900, "ram_base": 0x203C000, "saved_from": 0x38, "sectors": [30, 31], "sector_bytes": 0xFF0}
    raw = bytearray(savecv.build_save(bytes(10), bytes(10), bytes(10), b""))
    assert savecv.read_extra_sectors(bytes(raw), ef) is None              # a save from before the hack grew its flags
    blob = bytes((i * 7) & 0xFF for i in range(0xFF0 * 2))
    for k, sid in enumerate(ef["sectors"]):
        d = blob[k * 0xFF0:(k + 1) * 0xFF0]
        raw[sid * 4096:(sid + 1) * 4096] = d.ljust(4084, b"\0") + struct.pack("<HHII", sid, 0, savecv.SIG, 1)
    assert savecv.read_extra_sectors(bytes(raw), ef) == blob
    # flag 0x1234: byte 0x1234 >> 3 = 0x246, past the first 0x120, so RAM offset 0x126 from the block, saved offset 0x126 - 0x38
    fb = 0x1234 >> 3
    assert blob[fb - (0x900 >> 3) - 0x38] == ((fb - 0x120 - 0x38) * 7) & 0xFF


def test_a_longer_sector_and_the_items_behind_it():
    """The J&J item pack: 208 more item slots saved behind the PC's last piece."""
    lay = {"SaveBlock2": {"size": 0xF24}, "SaveBlock1": {"size": 0x3D68}, "PokemonStorage": {"size": 0x83D0}}
    raw = bytearray(0x20000)
    for sid in range(14):
        data = bytearray(savecv.DATA)
        size = savecv.sector_sizes(0xF24, 0x3D68, 0x83D0)[sid]
        if sid == 13:
            size = 0xF7C
            struct.pack_into("<HH", data, 0x7D0 + 4 * 207, 44, 9)
        o = sid * savecv.SECTOR
        raw[o:o + len(data)] = data
        struct.pack_into("<HHII", raw, o + 0xFF4, sid, savecv.checksum(bytes(data[:size])), savecv.SIG, 5)
    with pytest.raises(savecv.SaveError):
        savecv.load_blocks(bytes(raw), lay)
    *_, tail = savecv.load_blocks(bytes(raw), lay, {"sector": 13, "size": 0xF7C, "at": 0x7D0, "slots": 208})
    assert savecv._slots(tail, 208)[207] == (44, 9)
