"""m4a (Gen 3 sound engine) song reader: song headers, track bytecode, voice tables and samples.

Everything is found by following pointers, so a song can be lifted out of a ROM and
re-emitted with its pointers rebased."""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

ROM_BASE = 0x08000000


def is_ptr(v: int, size: int) -> bool:
    return ROM_BASE <= v < ROM_BASE + size


def u32(r: bytes, o: int) -> int:
    return struct.unpack_from("<I", r, o)[0]


@dataclass
class Song:
    header: int
    tracks: int
    voicegroup: int
    track_ptrs: list = field(default_factory=list)
    segments: list = field(default_factory=list)   # (start, end) byte ranges of track data
    slots: list = field(default_factory=list)      # ROM offsets of pointer words inside the track data
    voices: set = field(default_factory=lambda: {0})
    problems: list = field(default_factory=list)

    def span(self):
        if not self.segments:
            return None
        return min(s for s, _ in self.segments), max(e for _, e in self.segments)


def scan_track(r: bytes, start: int, limit: int = 0x4000, pattern: bool = True):
    """Walk one track or pattern from `start`. Returns (end, pointer_slots, targets, pattern_targets).
    PEND ends a pattern; in a track that was not called as a pattern the player ignores it and carries on (Unbound's
    battle songs have stray PENDs), so `pattern=False` walks past it."""
    o, slots, goto, patt = start, [], [], []
    voices = scan_track.voices = set()
    n = len(r)
    while o < min(n, start + limit):
        b = r[o]
        if b == 0xB1:                       # FINE
            return o + 1, slots, goto, patt
        if b == 0xB4 and pattern:           # PEND
            return o + 1, slots, goto, patt
        if b in (0xB2, 0xB3):               # GOTO / PATT
            t = u32(r, o + 1)
            slots.append(o + 1)
            (goto if b == 0xB2 else patt).append(t)
            o += 5
            if b == 0xB2:
                return o, slots, goto, patt
            continue
        if b == 0xBD and o + 1 < n:         # VOICE
            voices.add(r[o + 1])
        if b == 0xB5:                       # REPT count, ptr
            t = u32(r, o + 2)
            slots.append(o + 2)
            patt.append(t)
            o += 6
            continue
        o += 1
    return o, slots, goto, patt


def read_song(r: bytes, header: int) -> Song:
    size = len(r)
    tracks = r[header]
    s = Song(header, tracks, u32(r, header + 4))
    if not (1 <= tracks <= 16) or not is_ptr(s.voicegroup, size):
        s.problems.append("not a song header")
        return s
    s.track_ptrs = [u32(r, header + 8 + 4 * i) for i in range(tracks)]
    seen, queue = set(), []
    for p in s.track_ptrs:
        if not is_ptr(p, size):
            s.problems.append("bad track pointer")
            return s
        queue.append((p - ROM_BASE, False))
    junk = {header, s.voicegroup - ROM_BASE}      # a track that jumps into the header or voice table is a bug in the song
    while queue:
        a, is_pattern = queue.pop()
        if (a, is_pattern) in seen:
            continue
        if a in junk and a != header:
            s.problems_soft = getattr(s, "problems_soft", []) + ["jump into the voice table"]
            continue
        seen.add((a, is_pattern))
        end, slots, goto, patt = scan_track(r, a, pattern=is_pattern)
        s.voices |= scan_track.voices
        s.segments.append((a, end))
        s.slots += slots
        for t, as_pattern in [(t, is_pattern) for t in goto] + [(t, True) for t in patt]:
            if is_ptr(t, size):
                queue.append((t - ROM_BASE, as_pattern))
            else:
                s.problems.append("bad jump target")
    s.slots = sorted(set(s.slots))
    return s


@dataclass
class VoiceGroup:
    addr: int
    slots: list = field(default_factory=list)   # ROM offsets of pointer words
    groups: list = field(default_factory=list)  # nested voicegroup addresses (ROM offsets)
    tables: list = field(default_factory=list)  # keysplit tables, 128 bytes each
    samples: list = field(default_factory=list)  # sample addresses
    count: int = 0
    subs: list = field(default_factory=list)     # (group address, voice count) for nested groups


def sample_size(r: bytes, a: int) -> int:
    """A WaveData is a 16 byte header (type, status, freq, loop, size) then size+1 bytes of data."""
    n = struct.unpack_from("<I", r, a + 12)[0]
    if struct.unpack_from("<H", r, a)[0] == 1:          # compressed (cries): 33 byte blocks of 64 samples
        return 16 + -(-(n + 1) // 64) * 33
    return 16 + n + 1


VOICE_KINDS = {0x00, 0x01, 0x02, 0x03, 0x04, 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x10, 0x40, 0x80}


def valid_voice(r: bytes, o: int) -> bool:
    kind = r[o]
    if kind not in VOICE_KINDS:
        return False
    w1, w2 = u32(r, o + 4), u32(r, o + 8)
    if kind in (0x00, 0x08, 0x10) and w1 == 0:     # an empty key: drum kits often start with some
        return True
    if kind in (0x00, 0x08, 0x10, 0x40, 0x80) and not is_ptr(w1, len(r)):
        return False
    return not (kind == 0x40 and not is_ptr(w2, len(r)))


def read_voicegroup(r: bytes, addr: int, count: int = 128, stop_invalid: bool = False) -> VoiceGroup:
    vg = VoiceGroup(addr)
    size = len(r)
    for i in range(count):
        o = addr + 12 * i
        if stop_invalid and not valid_voice(r, o):
            break
        vg.count = i + 1
        kind = r[o]
        w1, w2 = u32(r, o + 4), u32(r, o + 8)
        if kind in (0x00, 0x08, 0x10, 0x18, 0x20, 0x28) and kind not in (0x20,):
            if is_ptr(w1, size):
                vg.slots.append(o + 4)
                vg.samples.append(w1 - ROM_BASE)
        elif kind == 0x40:
            for k, w in ((o + 4, w1), (o + 8, w2)):
                if is_ptr(w, size):
                    vg.slots.append(k)
            if is_ptr(w1, size) and is_ptr(w2, size):
                t = w2 - ROM_BASE
                vg.groups.append(w1 - ROM_BASE)
                vg.tables.append(t)
                vg.subs.append((w1 - ROM_BASE, max(r[t:t + 128]) + 1))
        elif kind == 0x80:
            if is_ptr(w1, size):
                vg.slots.append(o + 4)
                vg.groups.append(w1 - ROM_BASE)
                vg.subs.append((w1 - ROM_BASE, -1))     # every-key group: as many valid voices as there are
    return vg
