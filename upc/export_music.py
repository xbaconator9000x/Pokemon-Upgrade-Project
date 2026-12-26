"""Carry a hack's music into the expansion tree.

The hack's song table is found by scanning for a run of valid song entries. Songs the hack added get new
constants (MUS_UPC_<id>) and are appended to the expansion's song table. Songs the hack edited in place are
swapped into their existing table entry. The song bytes, voicegroups and samples are copied exactly (no MIDI
round trip) into data/upc_music.s with every pointer rebased."""
from __future__ import annotations

import bisect
import json
import re
import struct
import sys
from pathlib import Path

from . import m4a, romsize, species_names, tree_sound
from .export import TABLES
from .rom import Rom

NEW_SONGS: dict[int, str] = {}   # hack song id -> constant, for the script and map exporters
ASM = "data/upc_music.s"
VANILLA_IDS = 347                # FireRed/LeafGreen song ids 0..346


def find_song_table(rom: bytes, minimum: int = 300):
    """Offset and entry count of the longest run of song table entries (pointer, player, player)."""
    import array
    n = len(rom) // 4
    words = array.array("I")
    words.frombytes(rom[: n * 4])
    size = len(rom)
    runs = []
    i = 0
    while i < n - 2:
        w = words[i]
        if 0x08000000 <= w < 0x08000000 + size and words[i + 1] < 0x40004:
            cnt, j = 0, i
            while j < n - 1:
                p, q = words[j], words[j + 1]
                if not (0x08000000 <= p < 0x08000000 + size and q & 0xFFFF < 4):
                    break
                cnt += 1
                j += 2
            if cnt >= minimum:
                runs.append((i * 4, cnt))
            i = max(i + 1, j - 1) if cnt >= 3 else i + 1
        else:
            i += 1
    # a hack that adds songs moves the table and usually leaves the old one: prefer the copy the ROM points at
    pointed = [r for r in runs if _pointed_at(rom, r[0])]
    return max(pointed or runs, key=lambda r: r[1], default=(0, 0))


def _pointed_at(rom: bytes, off: int) -> bool:
    want = (0x08000000 + off).to_bytes(4, "little")
    i = rom.find(want)
    while i >= 0 and i % 4:
        i = rom.find(want, i + 1)
    return i >= 0


def _regions(ranges):
    out = []
    for s, e in sorted(ranges):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def _top_count(song: m4a.Song) -> int:
    return max(song.voices) + 1


def song_signature(r: bytes, song: m4a.Song) -> bytes:
    """Song bytes with every pointer made relative, so two copies at different addresses compare equal.
    Only the voices the song actually selects are compared."""
    h = song.header
    parts = [r[h:h + 4]]
    for s, e in sorted(song.segments):
        raw = bytearray(r[s:e])
        for sl in song.slots:
            if s <= sl < e:
                raw[sl - s:sl - s + 4] = b"\0\0\0\0"
        parts.append(bytes(raw))
    vg = m4a.read_voicegroup(r, song.voicegroup - 0x08000000, _top_count(song))
    raw = bytearray(r[vg.addr:vg.addr + 12 * vg.count])
    for sl in vg.slots:
        raw[sl - vg.addr:sl - vg.addr + 4] = b"\0\0\0\0"
    parts.append(bytes(raw))
    return b"|".join(parts)


def collect(r: bytes, songs: list[m4a.Song], known: dict[bytes, str] | None = None, shared: dict[int, str] | None = None):
    """All ROM ranges the songs need and every pointer slot inside them. A sample the tree already has (`known`: WaveData
    bytes -> label) is not copied: its address and label go into `shared`."""
    ranges, slots = [], set()
    for s in songs:
        ranges.append((s.header, s.header + 8 + 4 * s.tracks))
        slots.update([s.header + 4] + [s.header + 8 + 4 * i for i in range(s.tracks)])
        ranges += s.segments
        slots.update(s.slots)
    seen, todo = set(), sorted({(s.voicegroup - 0x08000000, _top_count(s)) for s in songs})
    while todo:
        a, cnt = todo.pop()
        if (a, cnt) in seen:
            continue
        seen.add((a, cnt))
        vg = m4a.read_voicegroup(r, a, 128 if cnt < 0 else cnt, stop_invalid=cnt < 0)
        ranges.append((a, a + 12 * vg.count))
        slots.update(vg.slots)
        todo += [x for x in vg.subs if x not in seen]
        for t in vg.tables:
            ranges.append((t, t + 128))
        for sa in vg.samples:
            sz = m4a.sample_size(r, sa)
            if sz > 0x100000:
                continue
            label = known.get(bytes(r[sa:sa + sz])) if known else None
            if label:
                shared[sa] = label
                continue
            ranges.append((sa, sa + sz))
    return _regions(ranges), sorted(slots)


def emit_asm(r: bytes, regions, slots, entry_labels: dict[str, int], shared: dict[int, str] | None = None) -> str:
    starts = [s for s, _ in regions]
    slotset = set(slots)

    def ref(addr: int) -> str:
        a = addr - 0x08000000
        if shared and a in shared:
            return shared[a]
        k = bisect.bisect_right(starts, a) - 1
        if k >= 0 and a < regions[k][1]:
            off = a - starts[k]
            return f"upc_blob_{starts[k]:06x}" + (f"+{off}" if off else "")
        return f"0x{addr:08X}"          # outside what we copied: keep the number (only for unused slots)

    out = ["@ Generated by upc (export_music). Music carried over from the hack, copied byte for byte.",
           "\t.section .rodata", "\t.align 2", ""]
    for lab in sorted(entry_labels):
        out.append(f"\t.global {lab}")
    for s, e in regions:
        out += [f"\t.align 2", f"upc_blob_{s:06x}:"]
        for lab, a in sorted(((l, a) for l, a in entry_labels.items() if s <= a < e), key=lambda x: x[1]):
            out.append(f"{lab} = upc_blob_{s:06x}+{a - s}")
        o = s
        while o < e:
            if o in slotset and o + 4 <= e and m4a.is_ptr(m4a.u32(r, o), len(r)):
                out.append(f"\t.4byte {ref(m4a.u32(r, o))}")
                o += 4
                continue
            nxt = next((x for x in slots if x > o), e)
            n = min(16, e - o, max(1, nxt - o))
            out.append("\t.byte " + ", ".join(str(b) for b in r[o:o + n]))
            o += n
        out.append("")
    return "\n".join(out) + "\n"


def export_music(rom: bytes, tree: Path, base: bytes | None = None, dry_run: bool = False, vanilla: int = VANILLA_IDS, names: dict | None = None, tables: tuple | None = None) -> dict:
    """`vanilla`, `names`: how many songs the original has and their names, for a game that is not FireRed; `tables`: (where, how many) of the hack and of the original."""
    rep: dict = {"table": None, "new": [], "edited": [], "skipped": []}
    NEW_SONGS.clear()  # constants of an earlier ROM in this process must not leak into this one
    off, count = tables[0] if tables else find_song_table(rom)
    if not count:
        rep["skipped"].append("no song table found")
        return rep
    rep["table"] = (hex(off), count)
    size = len(rom)

    def entry(i):
        p, ms, me = struct.unpack_from("<IHH", rom, off + 8 * i)
        return p - 0x08000000, ms, me

    van, channel = {}, {}
    if base is not None:
        boff, bcount = tables[1] if tables else find_song_table(base)
        for i in range(min(bcount, vanilla)):
            p, was, _ = struct.unpack_from("<IHH", base, boff + 8 * i)
            p -= 0x08000000
            channel[i] = was
            s = m4a.read_song(base, p)
            if not s.problems:
                van[i] = song_signature(base, s)
    todo = []
    for i in range(1, count):
        p, ms, me = entry(i)
        s = m4a.read_song(rom, p)
        if s.problems:
            rep["skipped"].append(f"song {i}: {s.problems[0]}")
            continue
        if i >= vanilla:
            todo.append((i, s, ms, me, "new"))
        elif i in van and (van[i] != song_signature(rom, s) or ms != channel[i] and ms < 4):
            # the channel only where the hack changed it: a jingle's slot used for looping music plays as music, or it never
            # ends as a sound and scripts that wait for sounds wait for good
            todo.append((i, s, ms if ms != channel[i] and ms < 4 else None, me, "edited"))
    rep["new"] = [i for i, *_ , k in todo if k == "new"]
    rep["edited"] = [i for i, *_, k in todo if k == "edited"]
    if not todo:
        return rep
    shared: dict[int, str] = {}
    regions, slots = collect(rom, [s for _, s, *_ in todo], tree_sound.samples(tree), shared)
    rep["shared_with_expansion"] = len(shared)
    labels = {f"upc_song_{i}": s.header for i, s, *_ in todo}
    rep["bytes"] = sum(e - s for s, e in regions)
    if dry_run:
        return rep
    (tree / ASM).write_text(emit_asm(rom, regions, slots, labels, shared))
    _register(tree, todo, rep, names)
    return rep


def _register(tree: Path, todo, rep: dict, names: dict | None = None) -> None:
    own, names = names, names or json.loads((Path(__file__).parent / "data" / "script_values.json").read_text())["categories"]["song"]
    tbl = tree / "sound/song_table.inc"
    text = tbl.read_text()
    hdr = tree / "include/constants/songs.h"
    htext = hdr.read_text()
    players = ["MUSIC_PLAYER_BGM", "MUSIC_PLAYER_SE1", "MUSIC_PLAYER_SE2", "MUSIC_PLAYER_SE3"]
    lines = text.split("\n")
    idx = [k for k, ln in enumerate(lines) if re.match(r"\s*song\s", ln)]
    next_id = len(idx)
    adds, defs = [], []
    for i, s, ms, me, kind in todo:
        label = f"upc_song_{i}"
        if re.search(rf"\bsong\s+{label}\s*,", text):  # carried by an earlier export of this tree
            if kind == "new":
                NEW_SONGS[i] = f"MUS_UPC_{i}"
            continue
        if kind == "new":
            const = f"MUS_UPC_{i}"
            defs.append(f"#define {const:<27} {next_id}")
            adds.append(f"\tsong {label}, {players[ms & 3]}, {me}")
            NEW_SONGS[i] = const
            next_id += 1
            continue
        nm = names.get(str(i))
        low = (nm or "").lower()
        cands = ["mus_rg_" + low[4:] if low.startswith("mus_") and own is None else low, low, low.replace("_rs_", "_")]
        hit = next((k for c in cands for k in idx if re.match(rf"\s*song\s+{re.escape(c)}\s*,", lines[k])), None)
        target = cands[0]
        if hit is None:
            rep["skipped"].append(f"song {i}: no table entry for {target or '?'}")
            continue
        lines[hit] = re.sub(r"song\s+\S+,", f"song {label},", lines[hit])
        if ms is not None:
            lines[hit] = re.sub(r"MUSIC_PLAYER_\w+,\s*\w+", f"{players[ms]}, {ms}", lines[hit])
    if adds:
        last = max(idx)
        lines[last + 1:last + 1] = adds
    tbl.write_text("\n".join(lines))
    if defs:
        marker = "#define FIRST_PHONEME_SONG"
        htext = htext.replace(marker, "\n".join(defs) + "\n\n" + marker, 1) if marker in htext else htext.replace("#endif", "\n".join(defs) + "\n\n#endif", 1)
        hdr.write_text(htext)
        cm = tree / "charmap.txt"          # a text can start a song by name: {PLAY_BGM MUS_UPC_400}
        ctext = cm.read_text(encoding="utf-8") if cm.exists() else ""
        rows = [f"{d.split()[1]} = {int(d.split()[2]) & 0xFF:02X} {int(d.split()[2]) >> 8:02X}\n" for d in defs if f"{d.split()[1]} =" not in ctext]
        m = list(re.finditer(r"^MUS_\w+ = .*\n", ctext, re.M))
        if m and rows:
            cm.write_text(ctext[:m[-1].end()] + "".join(rows) + ctext[m[-1].end():], encoding="utf-8")


# ---- Pokemon cries -------------------------------------------------------------------------------------------

def find_cry_table(rom: bytes, kinds=(0x00, 0x20), minimum: int = 300):
    """Offset and count of the longest run of 12 byte cry voices (type, 60, 0, 0, sample pointer, ff 00 ff 00)."""
    size = len(rom)
    best, i = (0, 0), 0
    while i < size - 12:
        j = rom.find(b"\x3c\x00\x00", i + 1)
        if j < 0:
            break
        s = j - 1
        if s % 4 == 0 and rom[s] in kinds:
            n = 0
            while s + 12 * (n + 1) <= size and rom[s + 12 * n] in kinds and rom[s + 12 * n + 1:s + 12 * n + 4] == b"\x3c\x00\x00" \
                    and rom[s + 12 * n + 8:s + 12 * n + 12] == b"\xff\x00\xff\x00" and m4a.is_ptr(m4a.u32(rom, s + 12 * n + 4), size):
                n += 1
            if n >= minimum and n > best[1]:
                best = (s, n)
            i = s + 12 * max(n, 1)
        else:
            i = j + 1
    return best


def _cry_sig(r: bytes, off: int, i: int):
    kind = r[off + 12 * i]
    w = m4a.u32(r, off + 12 * i + 4)
    if not m4a.is_ptr(w, len(r)):  # an empty cry slot
        return kind, b""
    p = w - 0x08000000
    n = min(m4a.sample_size(r, p), 0x40000)
    return kind, bytes(r[p:p + n])


def _align(rom: bytes, h0: int, hn: int, base: bytes, b0: int) -> int:
    """Run detection can swallow look-alike voices before the table; pick the start where most entries equal the base's."""
    if not h0 or not b0:
        return h0
    best = (-1, h0)
    for k in range(-8, 9):
        o = h0 + 12 * k
        if o < 0:
            continue
        same = sum(1 for i in range(0, 60) if rom[o + 12 * i + 1:o + 12 * i + 4] == base[b0 + 12 * i + 1:b0 + 12 * i + 4]
                   and rom[o + 12 * i] == base[b0 + 12 * i] and rom[o + 12 * i + 8:o + 12 * i + 12] == base[b0 + 12 * i + 8:b0 + 12 * i + 12]
                   and rom[o + 12 * i + 4:o + 12 * i + 6] == base[b0 + 12 * i + 4:b0 + 12 * i + 6])
        if same > best[0]:
            best = (same, o)
    return best[1]


def cry_const(species: str) -> str:
    return "Cry_" + "".join(w.capitalize() for w in species[len("SPECIES_"):].split("_"))


def locate_cry_table(rom: bytes, base: bytes, base_off: int, kinds) -> int:
    """The hack's copy of the base ROM's cry table at `base_off`: what the code word that named it names now. A hack
    that grows the table moves it, and the longest run found by scanning can start part way in. Falls back to the scan."""
    want = (0x08000000 + base_off).to_bytes(4, "little")
    i = base.find(want)
    while i >= 0:
        if i % 4 == 0 and i + 4 <= len(rom):
            w = m4a.u32(rom, i)
            o = w - 0x08000000
            if m4a.is_ptr(w, len(rom) - 24) and all(rom[o + 12 * k + 1:o + 12 * k + 4] == b"\x3c\0\0" for k in (0, 1)):
                return o
        i = base.find(want, i + 1)
    off, _ = find_cry_table(rom, kinds=kinds)
    return _align(rom, off, 0, base, base_off) if off else 0


# SpeciesToCryId as retail FireRed and LeafGreen compile it (the first 12 bytes), its Hoenn table literal 0x24 in
CRY_ID_CODE = bytes.fromhex("00b50004000c011cfa2810d9")
TRAMPOLINE = bytes.fromhex("00490847")                  # ldr r1, [pc]; bx r1
CRY_ID_IS_SPECIES = bytes.fromhex("01300004000c7047")   # return (u16)(species - 1 + 1), as CFRU based hacks do


def cry_indexer(rom: bytes, base: bytes):
    """species id -> index in the hack's cry tables, or None when the hack's SpeciesToCryId is not one of the two known."""
    at = base.find(CRY_ID_CODE)
    if at < 0 or at + 0x28 > len(rom):
        return None
    if rom[at:at + 12] == CRY_ID_CODE:
        hoenn = m4a.u32(rom, at + 0x24) - 0x08000000

        def retail(species: int):
            if species <= 251:
                return species - 1
            if species < 277:  # the old Unown slots
                return None
            o = hoenn + 2 * (species - 277)
            return struct.unpack_from("<H", rom, o)[0] if 0 <= o <= len(rom) - 2 else None

        return retail
    if rom[at:at + 4] == TRAMPOLINE:
        t = (m4a.u32(rom, at + 4) & ~1) - 0x08000000
        if 0 <= t <= len(rom) - 8 and rom[t:t + 8] == CRY_ID_IS_SPECIES:
            return lambda species: species
    return None


def tree_cry_labels(tree: Path) -> dict[str, str]:
    """SPECIES_ constant -> the cry sample label the expansion plays for it (from `.cryId` and the cry table's order)."""
    enum, table = tree / "include/constants/cries.h", tree / "sound/cry_tables.inc"
    ids = re.findall(r"^\s*(CRY_\w+)\s*,", enum.read_text(), re.M) if enum.exists() else []
    ids = [c for c in ids if c not in ("CRY_NONE", "CRY_COUNT")]
    labels = re.findall(r"^\s*cry(?:_uncomp)?\s+(\w+)\s*$", table.read_text(), re.M) if table.exists() else []
    by_id = dict(zip(ids, labels)) if len(ids) == len(labels) else {}
    out: dict[str, str] = {}
    d = tree / "src/data/pokemon/species_info"
    for f in sorted(d.glob("*.h")) if d.exists() else []:
        t = f.read_text(errors="ignore")
        heads = list(re.finditer(r"^    \[(SPECIES_\w+)\]\s*=", t, re.M))
        for h, nxt in zip(heads, heads[1:] + [None]):
            body = t[h.end():nxt.start() if nxt else len(t)]
            body = re.split(r"^#define\b", body, maxsplit=1, flags=re.M)[0]
            c = re.search(r"\.cryId\s*=\s*(CRY_\w+)", body)
            if c and c[1] in by_id:
                out[h[1]] = by_id[c[1]]
    return out


def _species(rom: bytes, tree: Path) -> dict[int, str]:
    """hack species id -> expansion constant, identified by name (see species_names)."""
    r = Rom(rom)
    count = species_names.species_count(r)
    resolve = lambda i: TABLES["species"].get(str(i))  # noqa: E731 - species_names.apply has updated it
    return species_names.data_ids(r, tree, resolve, range(count))


def plan_cries(rom: bytes, base: bytes, tree: Path, species: dict[int, str]):
    """Which cries to swap: ([(label in the tree, reverse, voice kind, sample, species constant)], skipped)."""
    bo, bn = find_cry_table(base)
    br, _ = find_cry_table(base, kinds=(0x10, 0x30))
    if not bn:
        return [], ["no cry table found in the base ROM"]
    ho = locate_cry_table(rom, base, bo, (0x00, 0x20))
    hr = locate_cry_table(rom, base, br, (0x10, 0x30)) if br else 0
    if not ho:
        return [], ["no cry table found"]
    index, base_index = cry_indexer(rom, base), cry_indexer(base, base)
    if index is None or base_index is None:
        return [], ["the hack numbers its cries in a way upc does not know, so none are carried"]
    retail = {c: int(i) for i, c in json.loads((Path(__file__).parent / "data" / "frlg_tables.json").read_text())["species"].items()}
    from .export_species import aliases
    al = aliases(tree, "species.h", "SPECIES_")
    retail.update({al[c]: i for c, i in list(retail.items()) if c in al})
    labels = tree_cry_labels(tree)
    vanilla = {_cry_sig(base, bo, i)[1] for i in range(bn)}
    swaps, skipped, taken = [], [], {}
    for sid in sorted(species):
        sp = al.get(species[sid], species[sid])
        i = index(sid)
        if i is None or not sp:
            continue
        old = labels.get(sp) or cry_const(sp)
        own = retail.get(sp)
        b = base_index(own) if own else None
        for reverse, h0, b0 in ((False, ho, bo), (True, hr, br)):
            if not h0 or h0 + 12 * (i + 1) > len(rom) or rom[h0 + 12 * i + 1:h0 + 12 * i + 4] != b"\x3c\0\0":
                continue
            kind, data = _cry_sig(rom, h0, i)
            if not data:
                continue
            if b is not None:
                if (kind, data) == _cry_sig(base, b0, b):
                    continue  # the hack left this species' cry alone
            elif data in vanilla:
                continue      # a species FireRed does not have, still holding a retail cry as a placeholder
            if (old, reverse) in taken:
                if taken[(old, reverse)] != data:
                    skipped.append(f"{sp}{' (reverse)' if reverse else ''}: shares {old} with another species")
                continue
            taken[(old, reverse)] = data
            swaps.append((old, reverse, kind, data, sp))
    return swaps, skipped


def export_cries(rom: bytes, tree: Path, base: bytes | None, dry_run: bool = False, species: dict[int, str] | None = None) -> dict:
    """The hack's own cries (needs --base) replace the expansion's, species matched by name. All or nothing: when they
    would take the built ROM past 32 MB the expansion keeps all of its cries and the report says so."""
    rep: dict = {"changed": [], "skipped": [], "left_out": None}
    if base is None:
        rep["skipped"].append("no --base: cannot tell which cries changed")
        return rep
    table = tree / "sound/cry_tables.inc"
    swaps, rep["skipped"] = plan_cries(rom, base, tree, _species(rom, tree) if species is None else species)
    text = table.read_text()
    out = ["@ Generated by upc (export_music). Cries the hack replaced.", "\t.section .rodata", "\t.align 2", ""]
    done: dict[bytes, str] = {}
    old_labels, added = set(), 0
    for old, reverse, kind, data, sp in swaps:
        macro = "cry_reverse" if reverse else "cry"
        line = re.compile(rf"^\t{macro}(?:_uncomp)? {old}$", re.M)
        if not line.search(text):
            if "upc_cry" not in text:
                rep["skipped"].append(f"{sp}{' (reverse)' if reverse else ''}: no entry for {old}")
            continue
        label = done.get(data)
        if label is None:  # forward and reverse, and forms, usually share one sample
            label = done[data] = f"upc_cry_{len(done)}"
            out += [f"\t.global {label}", "\t.align 2", f"{label}:"] + [
                "\t.byte " + ", ".join(str(b) for b in data[o:o + 16]) for o in range(0, len(data), 16)] + [""]
            added += (len(data) + 3) & ~3
        text = line.sub(f"\t{macro}{'_uncomp' if kind in (0x00, 0x10) else ''} {label}", text, count=1)
        old_labels.add(old)
        rep["changed"].append(f"{sp}{' (reverse)' if reverse else ''}")
    if not rep["changed"]:
        return rep
    unused = {o for o in old_labels if not re.search(rf"\b{o}\b", text)}
    files = tree_sound.labelled_files(tree)
    freed = sum(tree_sound.compressed_cry_size(files[o]) for o in unused if o in files)
    total = romsize.estimate(tree) + added - freed
    rep.update({"bytes_added": added, "bytes_freed": freed, "estimated_rom": total})
    if total > romsize.BUDGET and added >= freed:          # a hack's that are smaller only help
        rep["left_out"] = (f"{len(rep['changed'])} cries not carried: with them the ROM would be about {total / 1048576:.1f} MB, "
                           f"over the 32 MB limit. The expansion's cries are kept.")
        print(f"warning: {rep['left_out']}", file=sys.stderr)
        rep["changed"] = []
        return rep
    if not dry_run:
        (tree / "data/upc_cries.s").write_text("\n".join(out) + "\n")
        table.write_text(text)
        _drop_samples(tree, unused)
    return rep


def drop_form_cries(tree: Path) -> dict:
    """The cries of kinds of form that are switched off (prune_species): the expansion links them all the same. Their place in the table
    gets the cry before it, so that every number stays."""
    from . import prune_species
    tree = Path(tree)
    table, cfg = tree / "sound/cry_tables.inc", tree / prune_species.CONFIG
    if not table.exists() or not cfg.exists():
        return {}
    text, conf = table.read_text(), cfg.read_text()
    all_ = prune_species.kinds(tree)
    off = {k for k in all_ if re.search(rf"^#define\s+{k}\s+FALSE\b", conf, re.M)}
    squash = lambda n: re.sub(r"[^a-z0-9]", "", n.lower())
    gone = {squash(x[8:]) for k in off for x in all_[k]} - {squash(x[8:]) for k in set(all_) - off for x in all_[k]}
    dropped, last, out = set(), {}, []
    for line in text.split("\n"):
        m = re.match(r"^(\tcry(?:_reverse)?)(?:_uncomp)? (Cry_\w+)$", line)
        if m and squash(m[2][4:]) in gone and m[1] in last:
            dropped.add(m[2])
            line = last[m[1]]
        elif (m := re.match(r"^(\tcry(?:_reverse)?)(?:_uncomp)? \w+$", line)):
            last[m[1]] = line
        out.append(line)
    if dropped:
        table.write_text("\n".join(out))
        _drop_samples(tree, dropped)
    return {"cries_dropped": len(dropped)}


def _drop_samples(tree: Path, labels: set[str]) -> None:
    """Take replaced cries out of the build: every sample in this file is linked whether or not a table names it."""
    p = tree / tree_sound.DATA
    if not p.exists() or not labels:
        return
    t = p.read_text()
    for lab in labels:
        t = re.sub(rf'^{lab}::\n\.if TESTING == FALSE\n\t\.incbin "[^"]+"\n\.endif\n', "", t, flags=re.M)
    p.write_text(t)
