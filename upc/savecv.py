"""Convert a save from a hack built on FireRed (or FireRed itself) to the save format of a ported game.

Standard library only, so the script that is written next to a ported ROM (`save-converter/convert_save.py`) runs anywhere.
It needs the `map.json` that `upc port` writes beside it: the field layouts of both engines (read from the headers by
`upc/savemap.py`), the species / item / move numbering of the hack and of the port, and where the port keeps the hack's own
variables and flags.

What is converted: the player (name, id, play time, options), Pokedex, party, all PC boxes, bag, PC items, money, coins, flags,
variables, map position, rival name, and the hack's own flags and variables (rehomed in the port's SaveBlock3). What is not:
the quest log (starts empty), mid-cutscene state, and anything the port has no place for. Save while standing in a normal
overworld place before converting.
"""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

SECTOR, DATA, CHUNK, NSECT, SIG = 4096, 3968, 116, 14, 0x08012025
SB2_ID, SB1_IDS, PC_IDS = 0, range(1, 5), range(5, 14)
ORDERS = ["GAEM", "GAME", "GEAM", "GEMA", "GMAE", "GMEA", "AGEM", "AGME", "AEGM", "AEMG", "AMGE", "AMEG",
          "EGAM", "EGMA", "EAGM", "EAMG", "EMGA", "EMAG", "MGAE", "MGEA", "MAGE", "MAEG", "MEGA", "MEAG"]
# Gen 3 ball numbers (stored in the origins word) -> the expansion's
# the old games write down the item number of the Ball: Master 1, Ultra 2, Great 3, Poke 4, Safari 5, ...
BALLS = {1: 4, 2: 3, 3: 2, 4: 1, 5: 23, 6: 7, 7: 9, 8: 8, 9: 13, 10: 11, 11: 14, 12: 5}
SB1_VAR_GAP = 0x80  # RAM between the end of SaveBlock1 and the start of the PC storage in the hack (see docs/code-audit.md)


class SaveError(Exception):
    pass


def checksum(data: bytes) -> int:
    n = len(data) // 4
    s = sum(struct.unpack_from(f"<{n}I", data)) & 0xFFFFFFFF
    return ((s >> 16) + s) & 0xFFFF


# ---- the save file -----------------------------------------------------------------------------------------------------

def read_slot(raw: bytes, slot: int, sizes: dict) -> tuple[int, dict] | None:
    """(counter, {sector id: data}) of one save slot, or None if it is not a complete valid slot."""
    secs, counter = {}, -1
    base = slot * NSECT * SECTOR
    for i in range(NSECT):
        o = base + i * SECTOR
        if o + SECTOR > len(raw):
            return None
        sid, chk, sig, cnt = struct.unpack_from("<HHII", raw, o + 0xFF4)
        if sig != SIG or sid >= NSECT:
            return None
        size = sizes.get(sid, DATA)
        if checksum(raw[o:o + size]) != chk:
            return None
        secs[sid] = raw[o:o + DATA]
        counter = max(counter, cnt)
    return (counter, secs) if len(secs) == NSECT else None


def sector_sizes(sb2: int, sb1: int, pc: int) -> dict:
    out = {0: min(sb2, DATA)}
    for blk, ids, total in ((1, SB1_IDS, sb1), (5, PC_IDS, pc)):
        for k, sid in enumerate(ids):
            out[sid] = max(0, min(DATA, total - k * DATA))
    return out


def load_blocks(raw: bytes, layout: dict, tail: dict | None = None) -> tuple[bytes, bytes, bytes] | tuple[bytes, bytes, bytes, bytes]:
    sz = {k: layout[k]["size"] for k in ("SaveBlock2", "SaveBlock1", "PokemonStorage")}
    sizes = sector_sizes(sz["SaveBlock2"], sz["SaveBlock1"], sz["PokemonStorage"])
    if tail:        # a hack that saves more of one sector: its checksum covers all of it
        sizes[tail["sector"]] = tail["size"]
    slots = [s for s in (read_slot(raw, 0, sizes), read_slot(raw, 1, sizes)) if s]
    if not slots:
        raise SaveError("no complete, valid save slot found (is this a 128 KB .sav from the right game?)")
    _, secs = max(slots, key=lambda s: s[0])
    sb2 = secs[0][:sz["SaveBlock2"]]
    sb1 = b"".join(secs[i] for i in SB1_IDS)[:sz["SaveBlock1"]]
    pc = b"".join(secs[i] for i in PC_IDS)[:sz["PokemonStorage"]]
    if tail:
        return sb2, sb1, pc, secs[tail["sector"]][tail["at"]:tail["at"] + 4 * tail["slots"]]
    return sb2, sb1, pc


def build_save(sb2: bytes, sb1: bytes, pc: bytes, sb3: bytes, counter: int = 2, hof: bytes | None = None) -> bytes:
    """A full 128 KB save file: both slots hold the same data (the second one older)."""
    sizes = sector_sizes(len(sb2), len(sb1), len(pc))
    blobs = {0: sb2}
    for k, sid in enumerate(SB1_IDS):
        blobs[sid] = sb1[k * DATA:(k + 1) * DATA]
    for k, sid in enumerate(PC_IDS):
        blobs[sid] = pc[k * DATA:(k + 1) * DATA]
    out = bytearray(b"\xff" * (2 * 0x10000))
    for slot, cnt in ((0, counter), (1, counter - 1)):
        for sid in range(NSECT):
            data = bytes(blobs[sid]).ljust(DATA, b"\0")
            chunk = sb3[sid * CHUNK:(sid + 1) * CHUNK].ljust(CHUNK, b"\0")
            sec = bytearray(data + chunk)
            sec += struct.pack("<HHII", sid, checksum(data[:sizes[sid]]), SIG, cnt)
            o = slot * NSECT * SECTOR + sid * SECTOR
            out[o:o + SECTOR] = sec
    if hof:
        for k, sid in enumerate((28, 29)):
            data = hof[k * DATA:(k + 1) * DATA].ljust(DATA, b"\0")
            out[sid * SECTOR:(sid + 1) * SECTOR] = data + bytes(CHUNK) + struct.pack("<HHII", sid, checksum(data), SIG, counter)
    return bytes(out)


RAM = 0x02000000
FIRERED = [[0x02024588, 0xF24]] + [[0x0202552C + 0xF80 * k, n] for k, n in enumerate((0xF80, 0xF80, 0xF80, 0xEE8))] + \
          [[0x02029314 + 0xF80 * k, 0xF80 if k < 8 else 0x7D0] for k in range(9)]


def memory(raw: bytes, shape: dict) -> tuple[bytearray, bool]:
    """The hack's work RAM as its save puts it back: the save blocks where the game has them, and whatever it tucked into the ends of sectors
    and into sectors 30 and 31. Also whether the save is in the hack's own form (a save from before the hack changed it is in FireRed's)."""
    for rows, tucked in ((shape["sectors"], shape["tucked"]), (FIRERED, [])):
        slots = []
        for slot in (0, 1):
            secs, counter, marks = {}, -1, set()
            for i in range(NSECT):
                o = (slot * NSECT + i) * SECTOR
                sid, chk, sig, cnt = struct.unpack_from("<HHII", raw, o + 0xFF4)
                marks.add(sig)                             # some hacks have a mark of their own instead of FireRed's
                if sid < NSECT and checksum(raw[o:o + rows[sid][1]]) == chk:
                    secs[sid] = o
                    counter = max(counter, cnt)
            if len(secs) == NSECT and len(marks) == 1:
                slots.append((counter, secs))
        if slots:
            _, secs = max(slots, key=lambda s: s[0])
            mem = bytearray(0x40000)
            for sid, (a, n) in enumerate(rows):
                mem[a - RAM:a - RAM + n] = raw[secs[sid]:secs[sid] + n]
            for sid, at, a, n in tucked:
                o = secs[sid] + at if sid < NSECT else sid * SECTOR
                part = raw[o:o + n]
                if part.count(0xFF) != len(part):
                    mem[a - RAM:a - RAM + n] = part
            return mem, bool(tucked) or rows is not FIRERED
    raise SaveError("no complete, valid save slot found (is this a 128 KB .sav from the right game?)")


def read_hof(raw: bytes) -> bytes | None:
    """The two Hall of Fame sectors (28, 29) of a save, or None if they are not both there and valid."""
    parts = []
    for sid in (28, 29):
        o = sid * SECTOR
        if o + SECTOR > len(raw):
            return None
        i, chk, sig, _cnt = struct.unpack_from("<HHII", raw, o + 0xFF4)
        if sig in (0, 0xFFFFFFFF) or i != sid or chk not in (checksum(raw[o:o + DATA]), checksum(raw[o:o + 0xFF0])):
            return None
        parts.append(raw[o:o + DATA])
    return b"".join(parts)


HOF_SRC_MON, HOF_TEAMS, HOF_TEAM_MONS = 20, 50, 6


def convert_hof(hof: bytes, m: dict) -> bytes:
    """Hall of Fame teams: the vanilla 20 byte entry (species:9 and level:7 share a u16) becomes the expansion's (a shiny flag and
    a 15 bit species, then the level on its own), with the species renumbered."""
    pr = (m.get("probe") or {}).get("dst", {})
    dsz, dlvl, dnick = pr.get("hof_size", 24), pr.get("hof_lvl", 10), pr.get("hof_nick", 11)
    out = bytearray(HOF_TEAMS * HOF_TEAM_MONS * dsz)
    sp = m["species"]
    for t in range(HOF_TEAMS * HOF_TEAM_MONS):
        e = hof[t * HOF_SRC_MON:(t + 1) * HOF_SRC_MON]
        tid, pers, bits = struct.unpack_from("<IIH", e, 0)
        species, lvl = bits & 0x1FF, bits >> 9
        if not species:
            continue
        species = int(sp.get(str(species), species))
        shiny = ((tid >> 16) ^ (tid & 0xFFFF) ^ (pers >> 16) ^ (pers & 0xFFFF)) < 8
        o = t * dsz
        struct.pack_into("<IIH", out, o, tid, pers, int(shiny) | species << 1)
        out[o + dlvl] = lvl
        out[o + dnick:o + dnick + 10] = e[10:20]
    return bytes(out)


# ---- Pokemon ---------------------------------------------------------------------------------------------------------------

def _rd(sub: bytes, fmt: str, o: int):
    return struct.unpack_from(fmt, sub, o)[0]


def convert_box_mon(src: bytes, m: dict, own: dict | None = None) -> bytes:
    """One 80 byte BoxPokemon from the hack's (vanilla FireRed) layout to the expansion's bit-packed one."""
    pid, otid = struct.unpack_from("<II", src, 0)
    flags = src[0x13]
    if not (flags & 2):
        return bytes(80)
    key = pid ^ otid
    raw = struct.unpack("<12I", src[32:80])
    dec = struct.pack("<12I", *[w ^ key for w in raw])
    order = ORDERS[pid % 24]
    sub = {c: dec[i * 12:(i + 1) * 12] for i, c in enumerate(order)}
    g, a, e, mi = sub["G"], sub["A"], sub["E"], sub["M"]
    if sum(struct.unpack("<24H", dec)) & 0xFFFF != struct.unpack_from("<H", src, 0x1C)[0]:
        return bytes(80)  # not a Pokemon (the hack's own variables sat in the boxes) or a corrupt one
    species, item, exp, ppb, fr = struct.unpack_from("<HHIBB", g, 0)
    species = m["species"].get(str(species), species)
    item = m["items"].get(str(item), item)
    moves = list(struct.unpack_from("<4H", a, 0))
    pps = list(a[8:12])
    moves = [m["moves"].get(str(x), x) if x else 0 for x in moves]
    pokerus, met_loc, origins, ivword, ribbons = struct.unpack_from("<BBHII", mi, 0)
    met_loc = m.get("sections", {}).get(str(met_loc), met_loc)
    if (most := m.get("port_pp")):
        pps = [min(p, (n := most.get(str(x), 64)) + n * (ppb >> 2 * k & 3) // 5) for k, (p, x) in enumerate(zip(pps, moves))]
    met_level, met_game = origins & 0x7F, origins >> 7 & 0xF
    ball = BALLS.get(origins >> 11 & 0xF, 1)
    ot_gender = origins >> 15 & 1
    ability = ivword >> 31 & 1
    if own:
        ball, ability = own.get("ball", ball), own.get("ability", ability)
    ivs = ivword & 0x3FFFFFFF
    is_egg = ivword >> 30 & 1
    fateful = ribbons >> 31 & 1
    # expansion substructs
    g2 = struct.pack("<HHIBBH", species & 0x7FF, item & 0x3FF, exp & 0x1FFFFF, ppb, fr, ball & 0x3F)
    a2 = struct.pack("<HHHHBBBB", moves[0] & 0x7FF, moves[1] & 0x7FF, moves[2] & 0x7FF, moves[3] & 0x7FF,
                     pps[0] & 0x7F, pps[1] & 0x7F, pps[2] & 0x7F, pps[3] & 0x7F)
    # (moves 1/2 carry an evolution tracker in their top 5 bits; the pp bytes' top bit is a hyper training flag)
    m2 = struct.pack("<BBHII", pokerus, met_loc, (met_level & 0x7F) | (met_game & 0xF) << 7 | ot_gender << 15,
                     ivs | is_egg << 30, (ribbons & 0x07FFFFFF) | (ability << 29) | (fateful << 31))
    new = {"G": g2, "A": a2, "E": e, "M": m2}
    dec2 = b"".join(new[c] for c in order)
    chk = sum(struct.unpack("<24H", dec2)) & 0xFFFF
    enc = struct.pack("<12I", *[w ^ key for w in struct.unpack("<12I", dec2)])
    head = bytearray(src[:32])
    lang = src[0x12] & 7
    head[0x12] = lang  # hiddenNatureModifier 0
    head[0x13] = flags & 7  # isBadEgg, hasSpecies, isEgg
    head[0x1B] = src[0x1B] & 0x0F  # markings; compressedStatus 0
    struct.pack_into("<H", head, 0x1C, chk)
    struct.pack_into("<H", head, 0x1E, 0)
    return bytes(head) + enc


# the Complete FireRed Upgrade's numbers for Balls (one byte of their own), as the expansion's
CFRU_BALLS = [4, 3, 2, 1, 23, 7, 9, 8, 13, 11, 14, 5, 10, 6, 12, 27, 25, 20, 15, 16, 21, 19, 18, 17, 24, 26, 22]


def unpack_mon(src: bytes, pp: dict) -> bytes:
    """A 58 byte Pokemon of the big PC as the 80 byte one it stands for (its data neither shuffled nor encrypted). PP is not in it: full."""
    if not any(src):
        return bytes(80)
    bits = int.from_bytes(src[0x27:0x2C], "little")
    moves = [bits >> 10 * k & 0x3FF for k in range(4)]
    full = [min(127, (n := pp.get(str(x), 5)) + n * (src[0x24] >> 2 * k & 3) // 5) if x else 0 for k, x in enumerate(moves)]
    return src[:0x1C] + bytes(4) + src[0x1C:0x27] + b"\0" + struct.pack("<4H4B", *moves, *full) + src[0x2C:0x32] + bytes(6) + src[0x32:0x3A] + bytes(4)


def seal(src: bytes) -> bytes:
    """A Pokemon with open data, shuffled and encrypted as FireRed has it, so that one routine converts both. The Ball's own byte and the
    hidden ability, which FireRed's form has no room for, come back beside it."""
    pid, otid = struct.unpack_from("<II", src, 0)
    parts = dict(zip("GAEM", (src[32 + 12 * i:44 + 12 * i] for i in range(4))))
    dec = b"".join(parts[c] for c in ORDERS[pid % 24])
    enc = struct.pack("<12I", *[w ^ pid ^ otid for w in struct.unpack("<12I", dec)])
    return src[:0x1C] + struct.pack("<HH", sum(struct.unpack("<24H", dec)) & 0xFFFF, 0) + enc


def convert_open_mon(src: bytes, m: dict, cfru: bool) -> bytes:
    if not src[0x13] & 2 or not 0 < struct.unpack_from("<H", src, 0x20)[0] < 4000:
        return bytes(80)
    pid = struct.unpack_from("<I", src, 0)[0]
    own = {}
    if cfru:
        own = {"ball": CFRU_BALLS[src[0x2A]] if src[0x2A] < len(CFRU_BALLS) else 1, "ability": 2 if src[0x4B] >> 7 else pid & 1}
    return convert_box_mon(seal(src[:80]), m, own)


def convert_party_mon(src: bytes, m: dict) -> bytes:
    shape = m["hack"].get("shape") or {}
    box = convert_open_mon(src[:80], m, bool(shape.get("boxes"))) if shape.get("plain") else convert_box_mon(src[:80], m)
    return box + src[80:100]


# ---- the conversion -----------------------------------------------------------------------------------------------------------

def _field(layout: dict, st: str, name: str):
    f = layout[st]["fields"].get(name)
    return tuple(f) if f else None


def _extents(layout: dict, st: str) -> dict:
    fl = sorted(layout[st]["fields"].items(), key=lambda kv: kv[1][0])
    out = {}
    for i, (n, (o, _)) in enumerate(fl):
        nxt = fl[i + 1][1][0] if i + 1 < len(fl) else layout[st]["size"]
        out[n] = (o, nxt - o)
    return out


# fields rebuilt by hand; the generic copy skips them
SKIP = {"SaveBlock1": {"playerPartyCount", "playerParty", "pcItems", "flags", "vars", "bagPocket_Items", "bagPocket_KeyItems",
                       "bagPocket_PokeBalls", "bagPocket_TMHM", "bagPocket_Berries", "seen1", "seen2", "questLog", "giftRibbons",
                       "daycare", "route5DayCareMon", "objectEvents", "objectEventTemplates", "gameStats"},
        "SaveBlock2": {"encryptionKey", "pokedex"},
        "PokemonStorage": {"boxes"}}


def _copy_fields(src: bytes, dst: bytearray, ls: dict, ld: dict, st: str) -> list[str]:
    es, ed = _extents(ls, st), _extents(ld, st)
    dropped = []
    for n, (so, sl) in es.items():
        if n in SKIP.get(st, ()):
            continue
        d = ed.get(n)
        if d and d[1] == sl:
            dst[d[0]:d[0] + sl] = src[so:so + sl]
        else:
            dropped.append(n)
    return dropped


def _slots(buf: bytes, n: int) -> list[tuple[int, int]]:
    return [struct.unpack_from("<HH", buf, i * 4) for i in range(n)]


# what each field of the old engine is, for the list of what the port has no place for
WHY = {"questLog": "Quest Log (the port's engine has none)", "fameChecker": "Fame Checker", "enigmaBerry": "Enigma Berry",
       "mysteryGift": "Mystery Gift data", "ramScript": "RAM script", "registeredTexts": "registered texts",
       "battleTower": "Battle Tower records", "linkBattleRecords": "link battle records", "seen1": "Pokedex copy",
       "seen2": "Pokedex copy", "mapView": "map snapshot"}

# fields the port keeps under another name or in another block, and ones that shrank (the first bytes are the ones that mean anything)
ALIASES = [("SaveBlock1", "additionalPhrases", "SaveBlock1", "unlockedTrendySayings"),   # FireRed's extra easy chat phrases
           ("SaveBlock1", "giftRibbons", "SaveBlock1", "giftRibbons"),
           ("SaveBlock1", "unused_9C2", "SaveBlock1", "unused_9C2"),
           # Ruby and Sapphire have older names for much of it
           *[("SaveBlock1", a, "SaveBlock1", b) for a, b in (("warp1", "continueGameWarp"), ("warp4", "escapeWarp"), ("playerRoomDecor", "playerRoomDecorations"), ("playerRoomDecorPos", "playerRoomDecorationPositions"),
             ("decorDesk", "decorationDesks"), ("decorChair", "decorationChairs"), ("decorPlant", "decorationPlants"), ("decorOrnament", "decorationOrnaments"), ("decorMat", "decorationMats"),
             ("decorPoster", "decorationPosters"), ("decorDoll", "decorationDolls"), ("decorCushion", "decorationCushions"), ("outbreakUnk5", "outbreakDaysLeft"), ("unk2D8C", "unlockedTrendySayings"),
             ("mauvilleMan", "oldMan"), ("easyChatPairs", "dewfordTrends"), ("contestWinners", "contestWinners"), ("linkBattleRecords", "linkBattleRecords"))],
           ("SaveBlock1", "filler_2D90", "SaveBlock1", "unlockedTrendySayings", 4), ("SaveBlock1", "museumPortraits", "SaveBlock1", "contestWinners", 256),
           *[("SaveBlock1", "easyChats", "SaveBlock1", n, 0, 12 * i) for i, n in enumerate(("easyChatProfile", "easyChatBattleStart", "easyChatBattleWon", "easyChatBattleLost"))],
           ("PokemonStorage", "wallpaper", "PokemonStorage", "boxWallpapers")]


def _alias_fields(srcs: dict, dsts: dict, ls: dict, ld: dict, report: dict):
    es = {st: _extents(ls, st) for st in ls}
    ed = {st: _extents(ld, st) for st in ld}
    for sst, sn, dst_, dn, *at in ALIASES:
        so, do = es.get(sst, {}).get(sn), ed.get(dst_, {}).get(dn)
        if not so or not do:
            continue
        into, out_of = (*at, 0, 0)[:2]
        n = min(so[1] - out_of, do[1] - into)
        dsts[dst_][do[0] + into:do[0] + into + n] = srcs[sst][so[0] + out_of:so[0] + out_of + n]
        for nm in (sn,):
            if nm in report["dropped"].get(sst, []):
                report["dropped"][sst].remove(nm)


def _remap_ids(sb1: bytearray, ls: dict, ld: dict, m: dict, report: dict):
    """Species, item and move numbers stored outside Pokemon (the registered item, the roamer, mail, secret bases, contest
    winners, Gabby and Ty, the outbreak) follow the port's numbering too."""
    sp, it, mv = m["species"], m["items"], m["moves"]
    pr = (m.get("probe") or {}).get("dst", {})
    fs, fd = ls["SaveBlock1"]["fields"], ld["SaveBlock1"]["fields"]
    n = 0

    def fix(off: int, table: dict):
        nonlocal n
        v = struct.unpack_from("<H", sb1, off)[0]
        new = table.get(str(v))
        if new is not None and new != v:
            struct.pack_into("<H", sb1, off, new)
            n += 1

    def base(name: str):
        return fd[name][0] if name in fs and name in fd and fs[name][1] == fd[name][1] else None

    if (b := base("registeredItem")) is not None:
        fix(b, it)
    if (b := base("roamer")) is not None and "roamer_species" in pr:
        fix(b + pr["roamer_species"], sp)
    if (b := base("outbreakPokemonSpecies")) is not None:
        fix(b, sp)
    if (b := base("outbreakPokemonMoves")) is not None:
        for i in range(4):
            fix(b + 2 * i, mv)
    if (b := base("mail")) is not None and "mail_size" in pr:
        for i in range(fd["mail"][1] // pr["mail_size"]):
            fix(b + i * pr["mail_size"] + pr["mail_species"], sp)
            fix(b + i * pr["mail_size"] + pr["mail_item"], it)
    if (b := base("secretBases")) is not None and "secret_size" in pr:
        for i in range(fd["secretBases"][1] // pr["secret_size"]):
            o = b + i * pr["secret_size"]
            for j in range(6):
                fix(o + pr["secret_species"] + 2 * j, sp)
                fix(o + pr["secret_items"] + 2 * j, it)
            for j in range(24):
                fix(o + pr["secret_moves"] + 2 * j, mv)
    if (b := base("contestWinners")) is not None and "winner_size" in pr:
        for i in range(fd["contestWinners"][1] // pr["winner_size"]):
            fix(b + i * pr["winner_size"] + pr["winner_species"], sp)
    if (b := base("gabbyAndTyData")) is not None and "gabby_mon1" in pr:
        fix(b + pr["gabby_mon1"], sp)
        fix(b + pr["gabby_mon2"], sp)
        fix(b + pr["gabby_move"], mv)
    report["ids_renumbered_elsewhere"] = n


def renumber(sb1: bytes, was: dict, now: dict, m: dict) -> dict[str, bytes]:
    """Flags and variables put where the port has the ones of the same meaning. `was` and `now` say where the two lists lie: [offset, size]."""
    flags, vars_ = bytearray(now["flags"][1]), bytearray(now["vars"][1])
    for old, new in m["flag_numbers"].items():
        o = int(old)
        if o < 8 * was["flags"][1] and new < 8 * len(flags) and sb1[was["flags"][0] + (o >> 3)] >> (o & 7) & 1:
            flags[new >> 3] |= 1 << (new & 7)
    for old, new in m["var_numbers"].items():
        a, b = 2 * (int(old) - 0x4000), 2 * (new - 0x4000)
        if 0 <= a < was["vars"][1] and 0 <= b < len(vars_):
            vars_[b:b + 2] = sb1[was["vars"][0] + a:was["vars"][0] + a + 2]
    return {"flags": bytes(flags), "vars": bytes(vars_)}


def convert(raw: bytes, m: dict) -> tuple[bytes, dict]:
    ls, ld = m["layout"]["src"], m["layout"]["dst"]
    tail = m["hack"].get("bag_tail")
    shape, mem = m["hack"].get("shape"), None
    if shape and not tail:
        mem, own_form = memory(raw, shape)
        cut = lambda st, a: bytes(mem[a - RAM:a - RAM + ls[st]["size"]])
        sb2s, sb1s, pcs, more_items = cut("SaveBlock2", FIRERED[0][0]), cut("SaveBlock1", FIRERED[1][0]), cut("PokemonStorage", FIRERED[5][0]), b""
        if not own_form:
            shape = None
    else:
        shape = None
        sb2s, sb1s, pcs, more_items = load_blocks(raw, ls, tail) if tail else (*load_blocks(raw, ls), b"")
    if not shape:
        m = m | {"hack": m["hack"] | {"shape": None}}
    at = lambda a, n: int.from_bytes(mem[a - RAM:a - RAM + n], "little")
    report: dict = {"dropped": {}}
    sb2 = bytearray(ld["SaveBlock2"]["size"])
    sb1 = bytearray(ld["SaveBlock1"]["size"])
    pc = bytearray(ld["PokemonStorage"]["size"])
    sb3 = bytearray(m["sb3"]["size"])

    for st, s, d in (("SaveBlock2", sb2s, sb2), ("SaveBlock1", sb1s, sb1), ("PokemonStorage", pcs, pc)):
        report["dropped"][st] = _copy_fields(s, d, ls, ld, st)
    _alias_fields({"SaveBlock2": sb2s, "SaveBlock1": sb1s, "PokemonStorage": pcs}, {"SaveBlock2": sb2, "SaveBlock1": sb1, "PokemonStorage": pc}, ls, ld, report)

    # --- SaveBlock2: keep the encryption key (money, coins, game stats and item counts stay valid), the Pokedex flags
    ks = _field(ls, "SaveBlock2", "encryptionKey")
    kd = _field(ld, "SaveBlock2", "encryptionKey")[0]
    key = struct.unpack_from("<I", sb2s, ks[0])[0] if ks else 0          # Ruby and Sapphire hide nothing
    struct.pack_into("<I", sb2, kd, key)
    pks = _field(ls, "SaveBlock2", "pokedex")[0]
    pkd = _field(ld, "SaveBlock2", "pokedex")[0]
    sb2[pkd:pkd + 16] = sb2s[pks:pks + 16]          # order, mode, national magic, unown / spinda personality
    owned, seen = sb2s[pks + 0x10:pks + 0x44], sb2s[pks + 0x44:pks + 0x78]
    dseen, dcaught = _field(ld, "SaveBlock1", "dexSeen"), _field(ld, "SaveBlock1", "dexCaught")
    if shape and dseen and dcaught and "seen" in shape and "caught" in shape:      # some keep them for a thousand Pokemon, elsewhere
        gap = abs(shape["caught"] - shape["seen"])
        for a, f in ((shape["seen"], dseen), (shape["caught"], dcaught)):
            n = min(f[1], gap)
            sb1[f[0]:f[0] + n] = mem[a - RAM:a - RAM + n]
    elif dseen and dcaught:
        sb1[dseen[0]:dseen[0] + len(seen)] = seen
        sb1[dcaught[0]:dcaught[0] + len(owned)] = owned

    # --- SaveBlock1 pieces
    def put(name: str, data: bytes):
        f = _field(ld, "SaveBlock1", name)
        sb1[f[0]:f[0] + len(data)] = data[:f[1]]

    ps, pd = _field(ls, "SaveBlock1", "playerParty")[0], _field(ld, "SaveBlock1", "playerParty")[0]
    count = min(6, sb1s[_field(ls, "SaveBlock1", "playerPartyCount")[0]])
    sb1[_field(ld, "SaveBlock1", "playerPartyCount")[0]] = count
    for i in range(count):
        sb1[pd + i * 100:pd + i * 100 + 100] = convert_party_mon(sb1s[ps + i * 100:ps + i * 100 + 100], m)

    def items(src_off: int, n_src: int, dst_name: str, n_dst: int, keep_qty=True):
        f = _field(ld, "SaveBlock1", dst_name)
        out, lost = [], 0
        for it, q in _slots(sb1s[src_off:src_off + n_src * 4], n_src):
            if not it:
                continue
            nit = m["items"].get(str(it), it)
            if not nit:
                lost += 1
                continue
            out.append((nit, q))
        if len(out) > n_dst:
            lost += len(out) - n_dst
            out = out[:n_dst]
        for i, (it, q) in enumerate(out):
            struct.pack_into("<HH", sb1, f[0] + i * 4, it, q)
        return lost

    lay = m["layout"]
    pcitems = _field(ls, "SaveBlock1", "pcItems")[0]
    lost = items(pcitems, m["counts"]["src"]["pc_items"], "pcItems", m["counts"]["dst"]["pc_items"])
    bag = _field(ld, "SaveBlock1", "bag")[0]
    sizes_dst = m["counts"]["dst"]
    off = bag
    for pocket, (sname, n_dst, src_name, n_src) in enumerate((("items", sizes_dst["bag_items"], "bagPocket_Items", m["counts"]["src"]["bag_items"]),
                                          ("keyItems", sizes_dst["bag_key"], "bagPocket_KeyItems", m["counts"]["src"]["bag_key"]),
                                          ("pokeBalls", sizes_dst["bag_balls"], "bagPocket_PokeBalls", m["counts"]["src"]["bag_balls"]),
                                          ("TMsHMs", sizes_dst["bag_tm"], "bagPocket_TMHM", m["counts"]["src"]["bag_tm"]),
                                          ("berries", sizes_dst["bag_berries"], "bagPocket_Berries", m["counts"]["src"]["bag_berries"]))):
        so = _field(ls, "SaveBlock1", src_name)[0]
        out = []
        extra = more_items if sname == "items" else b""
        held = _slots(sb1s[so:so + n_src * 4] + extra, n_src + len(extra) // 4)
        if shape and "bag" in shape:                      # wherever the hack's bag is, and however long
            a, n = shape["bag"][pocket]
            held = [(it, q ^ (key & 0xFFFF) if shape.get("bag_plain") else q) for it, q in _slots(mem[a - RAM:a - RAM + 4 * n], n)]
        for it, q in held:
            if it:
                nit = m["items"].get(str(it), it)
                if nit:
                    out.append((nit, q))
        lost += max(0, len(out) - n_dst)
        out = out[:n_dst]
        for i, (it, q) in enumerate(out):
            struct.pack_into("<HH", sb1, off + i * 4, it, q)
        off += n_dst * 4
    report["items_lost"] = lost
    if shape and "coins" in shape and (f := _field(ld, "SaveBlock1", "coins")):
        struct.pack_into("<H", sb1, f[0], min(at(shape["coins"], 4), 9999) ^ (key & 0xFFFF))
    if shape and "dexnav" in shape and (f := _field(ld, "PokemonStorage", "dexNavSearchLevels")):
        n = min(f[1], 999)
        pc[f[0]:f[0] + n] = mem[shape["dexnav"] - RAM:shape["dexnav"] - RAM + n]

    # gameStats keep their meaning but not their length
    gs, gd = _field(ls, "SaveBlock1", "gameStats"), _field(ld, "SaveBlock1", "gameStats")
    sb1[gd[0]:gd[0] + min(gs[1], gd[1])] = sb1s[gs[0]:gs[0] + min(gs[1], gd[1])]
    # Where the player stands. The port's map numbers differ from the hack's, so each warp is renumbered by map. The game is
    # told to start from the "continue game warp", which loads the map and its people fresh (object events are not copied).
    def remap_warp(off: int) -> bool:
        g, n, wid, _pad, x, y = struct.unpack_from("<bbbbhh", sb1, off)
        new = m["maps"].get(f"{g}.{n}")
        if new is None:
            return False
        struct.pack_into("<bbbbhh", sb1, off, new[0], new[1], wid, 0, x, y)
        return True

    loc = _field(ld, "SaveBlock1", "location")[0]
    here = ".".join(map(str, struct.unpack_from("<bb", sb1, loc)))
    ok = remap_warp(loc)
    if (f := _field(ld, "SaveBlock1", "mapLayoutId")):
        # Continue builds the saved map by its layout's number before the warp above happens
        spot = m["maps"].get(here) or next((v for v in m["maps"].values() if len(v) > 2 and v[2]), [0, 0, 1])
        struct.pack_into("<H", sb1, f[0], spot[2] if len(spot) > 2 and spot[2] else 1)
    for n in ("dynamicWarp", "lastHealLocation", "escapeWarp"):
        remap_warp(_field(ld, "SaveBlock1", n)[0])
    px, py = struct.unpack_from("<hh", sb1s, 0)
    cw = _field(ld, "SaveBlock1", "continueGameWarp")[0]
    g, n_, _w, _p, _x, _y = struct.unpack_from("<bbbbhh", sb1, loc)
    struct.pack_into("<bbbbhh", sb1, cw, g, n_, -1, 0, px, py)
    struct.pack_into("<hh", sb1, 0, px, py)
    sb2[_field(ld, "SaveBlock2", "specialSaveWarpFlags")[0]] |= 1
    if (f := _field(ld, "SaveBlock1", "mapView")):      # the map around the player as it was: the warp loads it afresh
        sb1[f[0]:f[0] + f[1]] = bytes(f[1])
    report["map_found"] = ok
    # day care: each DaycareMon is a BoxPokemon plus mail and a step count; the counters after the two of them grew
    def daycare_mon(so: int, do: int, rest: bytes | None = None):
        sb1[do:do + 80] = convert_box_mon(sb1s[so:so + 80], m)
        sb1[do + 80:do + 0x8C] = rest or sb1s[so + 80:so + 0x8C]
        pr = (m.get("probe") or {}).get("dst", {})
        for k, tab in (("daycare_mail_species", m["species"]), ("daycare_mail_item", m["items"])):   # mail held by the day care mon
            if k in pr:
                v = struct.unpack_from("<H", sb1, do + pr[k])[0]
                if str(v) in tab:
                    struct.pack_into("<H", sb1, do + pr[k], tab[str(v)])

    ex_s, ex_d = _extents(ls, "SaveBlock1"), _extents(ld, "SaveBlock1")
    if "daycare" in ex_s and "daycare" in ex_d:
        so, do = ex_s["daycare"][0], ex_d["daycare"][0]
        apart = (m.get("daycare") or {}).get("src", {})
        for i in range(2):
            if "mail" in apart:
                letter, steps = so + apart["mail"] + i * apart["mail_sz"], so + apart["steps"] + 4 * i
                daycare_mon(so + i * apart["mon"], do + i * 0x8C, sb1s[letter:letter + apart["mail_sz"]] + sb1s[steps:steps + 4])
            else:
                daycare_mon(so + i * 0x8C, do + i * 0x8C)
        dc = m.get("daycare") or {"src": {"mon": 0x8C, "pers_off": 0x118, "pers_sz": 2, "step_off": 0x11A, "step_sz": 1},
                                  "dst": {"mon": 0x8C, "pers_off": 0x118, "pers_sz": 4, "step_off": 0x11C, "step_sz": 4}}
        rd = lambda b, base, o, n: int.from_bytes(b[base + o:base + o + n], "little")
        pers, steps = rd(sb1s, so, dc["src"]["pers_off"], dc["src"]["pers_sz"]), rd(sb1s, so, dc["src"]["step_off"], dc["src"]["step_sz"])
        sb1[do + dc["dst"]["pers_off"]:do + dc["dst"]["pers_off"] + dc["dst"]["pers_sz"]] = pers.to_bytes(dc["dst"]["pers_sz"], "little")
        sb1[do + dc["dst"]["step_off"]:do + dc["dst"]["step_off"] + dc["dst"]["step_sz"]] = steps.to_bytes(dc["dst"]["step_sz"], "little")
    if "route5DayCareMon" in ex_s and "route5DayCareMon" in ex_d:
        daycare_mon(ex_s["route5DayCareMon"][0], ex_d["route5DayCareMon"][0])
    for n in ("daycare",):
        if n in report["dropped"]["SaveBlock1"]:
            report["dropped"]["SaveBlock1"].remove(n)

    # --- flags and variables, including the hack's own that lived past the arrays
    past = bytes(sb1s) + (bytes(SB1_VAR_GAP) + bytes(pcs) if m["game"] == "FIRERED" else b"")   # the RAM the hack's unchecked accesses saw
    # (the gap is measured from the end of SaveBlock1, i.e. from the start of this concatenation's tail)
    fl_s = _field(ls, "SaveBlock1", "flags")
    vr_s = _field(ls, "SaveBlock1", "vars")
    fl_d, vr_d = _field(ld, "SaveBlock1", "flags"), _field(ld, "SaveBlock1", "vars")
    n_flag_bytes = min(fl_s[1], fl_d[1])
    sb1[fl_d[0]:fl_d[0] + n_flag_bytes] = sb1s[fl_s[0]:fl_s[0] + n_flag_bytes]
    if m.get("trainers"):      # flags 0x500 on: who is beaten, by trainer number, which the port has in another order
        first, last = 0x500, min(0x800, 8 * n_flag_bytes)
        for i in range(first, last):
            sb1[fl_d[0] + (i >> 3)] &= ~(1 << (i & 7)) & 0xFF
        for old, new in m["trainers"].items():
            i, j = first + int(old), first + new
            if i < last and j < last and sb1s[fl_s[0] + (i >> 3)] >> (i & 7) & 1:
                sb1[fl_d[0] + (j >> 3)] |= 1 << (j & 7)
    n_vars = min(vr_s[1], vr_d[1])
    sb1[vr_d[0]:vr_d[0] + n_vars] = sb1s[vr_s[0]:vr_s[0] + n_vars]
    if m.get("flag_numbers"):  # Ruby and Sapphire: another list of flags and variables, moved by name
        for f, now in ((fl_d, "flags"), (vr_d, "vars")):
            sb1[f[0]:f[0] + f[1]] = renumber(sb1s, {"flags": fl_s, "vars": vr_s}, {"flags": fl_d, "vars": vr_d}, m)[now]
        for n in ("trainerRematches", "externalEventData", "externalEventFlags"):            # who wants to fight again goes by the place in a list of its own
            if (f := _field(ld, "SaveBlock1", n)):
                sb1[f[0]:f[0] + f[1]] = bytes(f[1])
    hv, hf = m["hack"]["vars"], m["hack"]["flag_bytes"]
    v_off, f_off = m["hack"]["sb3_vars_offset"], m["hack"]["sb3_flags_offset"]
    for i, vid in enumerate(hv):
        if shape:
            if (a := shape["vars"].get(str(vid))):
                struct.pack_into("<H", sb3, v_off + 2 * i, at(a, 2))
            continue
        a = vr_s[0] + 2 * (vid - 0x4000)
        if a + 2 <= len(past):
            struct.pack_into("<H", sb3, v_off + 2 * i, struct.unpack_from("<H", past, a)[0])
    for i, fb in enumerate(hf):
        if shape:
            if (a := shape["flags"].get(str(fb))):
                sb3[f_off + i] = at(a, 1)
            continue
        a = fl_s[0] + fb
        if a < len(past) and fb < 0x4000 >> 3:
            sb3[f_off + i] = past[a]
    report["hack_vars"], report["hack_flag_bytes"] = len(hv), len(hf)

    fc_s, fc_d = _field(ls, "SaveBlock1", "fameChecker"), _field(ld, "SaveBlock3", "upcFameChecker") if "SaveBlock3" in ld else None
    if fc_s and fc_d:           # sixteen people: how each is shown (2 bits) and which of the six pages are known, in a word each; a byte in the port
        rows = [struct.unpack_from("<H", sb1s, fc_s[0] + fc_s[1] // 16 * i)[0] for i in range(16)]
        if all(w & 3 < 3 and w >> 2 < 64 for w in rows):
            sb3[fc_d[0]:fc_d[0] + 16] = bytes(w & 0xFF for w in rows)
            report["fame_checker"] = sum(bin(w >> 2).count("1") for w in rows)
            if "fameChecker" in report["dropped"]["SaveBlock1"]:
                report["dropped"]["SaveBlock1"].remove("fameChecker")

    modes = m["hack"].get("modes")
    if modes:           # the answers given at New Game
        classic = struct.unpack_from("<H", sb1s, modes["modern_at"])[0] != modes["modern_mark"]
        hard = bool(sb1s[modes["hard_at"]] & modes["hard_bit"])
        a = fl_d[0] + (modes["classic_flag"] >> 3)
        bit = 1 << (modes["classic_flag"] & 7)
        sb1[a] = sb1[a] | bit if classic else sb1[a] & ~bit & 0xFF
        struct.pack_into("<H", sb1, vr_d[0] + 2 * (modes["difficulty_var"] - 0x4000), modes["hard"] if hard else 1)
        report["modes"] = ("Classic" if classic else "Modern") + (", Hard" if hard else "")

    # --- PC boxes
    bs, bd = _field(ls, "PokemonStorage", "boxes")[0], _field(ld, "PokemonStorage", "boxes")[0]
    pc[0:4] = pcs[0:4]
    if shape and "boxes" in shape:                          # up to 25 boxes: those past the port's own go to the free places
        old = [unpack_mon(bytes(mem[a - RAM + 58 * k:a - RAM + 58 * k + 58]), m.get("move_pp", {})) for a in shape["boxes"] for k in range(30)]
        mons = [convert_open_mon(x, m, True) for x in old]
    elif shape and shape.get("plain"):
        mons = [convert_open_mon(pcs[bs + i * 80:bs + i * 80 + 80], m, False) for i in range(14 * 30)]
    else:
        mons = [convert_box_mon(pcs[bs + i * 80:bs + i * 80 + 80], m) for i in range(14 * 30)]
    here, over = mons[:14 * 30], [x for x in mons[14 * 30:] if any(x)]
    for i, x in enumerate(here):
        if over and not any(x):
            here[i] = over.pop(0)
    report["mons_moved"], report["mons_lost"] = sum(any(x) for x in mons[14 * 30:]) - len(over), len(over)
    pc[bd:bd + 80 * len(here)] = b"".join(here)
    if pc[0] >= 14:
        pc[0] = 0
    for n in ("questLog",):   # skipped by the generic copy because the layouts rarely agree; say so when the port has nowhere to put it
        if n in ls["SaveBlock1"]["fields"] and n not in ld["SaveBlock1"]["fields"]:
            report["dropped"]["SaveBlock1"].append(n)
    _remap_ids(sb1, ls, ld, m, report)
    hof = read_hof(raw)
    report["hall_of_fame"] = bool(hof)
    return build_save(bytes(sb2), bytes(sb1), bytes(pc), bytes(sb3), hof=convert_hof(hof, m) if hof else None), report


def main(argv: list[str]) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Convert an old save to the ported game's save format.")
    ap.add_argument("save", help="the old .sav (128 KB)")
    ap.add_argument("out", nargs="?", help="where to write the converted .sav (default: <name>.converted.sav)")
    ap.add_argument("--map", default=str(Path(__file__).with_name("map.json")), help="map.json written by upc port")
    a = ap.parse_args(argv)
    m = json.loads(Path(a.map).read_text())
    raw = Path(a.save).read_bytes()
    if len(raw) not in (0x20000, 0x20010):
        raise SystemExit(f"{a.save}: expected a 128 KB save, got {len(raw)} bytes")
    out, rep = convert(raw[:0x20000], m)
    dest = Path(a.out) if a.out else Path(a.save).with_suffix(".converted.sav")
    dest.write_bytes(out)
    print(f"wrote {dest}")
    if not rep["map_found"]:
        print("  warning: the map the save was made on is not in the port; the player will start at the game's default place")
    print(f"  hack variables carried: {rep['hack_vars']}, flag bytes: {rep['hack_flag_bytes']}, bag items that did not fit: {rep['items_lost']}")
    print(f"  Hall of Fame carried: {rep['hall_of_fame']}, other ids renumbered: {rep['ids_renumbered_elsewhere']}")
    if rep.get("mons_moved"):
        print(f"  {rep['mons_moved']} Pokemon from boxes past the 14th were put in free places of the others")
    if rep.get("mons_lost"):
        print(f"  WARNING: {rep['mons_lost']} Pokemon found no place (14 boxes in the port). Keep the old save, or free some room in the old game first.")
    if rep.get("modes"):
        print(f"  battle mode carried: {rep['modes']}")
    names = [n for v in rep["dropped"].values() for n in v]
    unused = [n for n in names if n.startswith(("unused", "filler", "padding", "unk"))]
    real = [n for n in names if n not in unused]
    if real:
        print("  not carried, because the port has no such feature:", ", ".join(WHY.get(n, n) for n in real))
    if unused:
        print(f"  ({len(unused)} unused or filler fields hold nothing and were left out)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
