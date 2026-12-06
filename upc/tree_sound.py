"""The expansion's own samples, read from its .wav sources the way its wav2agb converts them.

Music uses this to point at a sample the tree already links instead of adding a second copy; cries use it to know how much
room a replaced cry gives back."""
from __future__ import annotations

import math
import re
import struct
from pathlib import Path

DATA = "sound/direct_sound_data.inc"


def labelled_files(tree: Path) -> dict[str, Path]:
    """sample label -> its .wav, from the `Label::` / `.incbin "x.bin"` pairs of direct_sound_data.inc."""
    p = Path(tree) / DATA
    if not p.exists():
        return {}
    pairs = re.findall(r'^(\w+)::\s*\n(?:[ \t]*\.if[^\n]*\n)?[ \t]*\.incbin "([^"]+)\.bin"', p.read_text(), re.M)
    return {lab: Path(tree) / (f + ".wav") for lab, f in pairs}


def _chunks(path: Path) -> dict[bytes, bytes]:
    b = path.read_bytes()
    out, o = {}, 12
    while b[:4] == b"RIFF" and o + 8 <= len(b):
        n = struct.unpack_from("<I", b, o + 4)[0]
        out[b[o:o + 4]] = b[o + 8:o + 8 + n]
        o += 8 + n + (n & 1)
    return out


def _info(c: dict[bytes, bytes]):
    """(sample rate, key, tuning, loop start or None, end) of a mono 8 bit wav; None for any other."""
    if b"fmt " not in c or b"data" not in c:
        return None
    fmt, channels, rate = struct.unpack_from("<HHI", c[b"fmt "])
    if (fmt, channels, struct.unpack_from("<H", c[b"fmt "], 14)[0]) != (1, 1, 8):
        return None
    key, tuning, start, end = 60, 0.0, None, len(c[b"data"])
    s = c.get(b"smpl")
    if s:
        key = min(struct.unpack_from("<I", s, 12)[0], 127)
        tuning = struct.unpack_from("<I", s, 16)[0] / (4294967296.0 * 100.0)
        if struct.unpack_from("<I", s, 28)[0] == 1:
            start, last = struct.unpack_from("<II", s, 44)
            end = min(last + 1, end)
    if len(c.get(b"agbl", b"")) >= 4:
        end = struct.unpack_from("<I", c[b"agbl"])[0] or end
    return rate, key, tuning, start, end


def wave_data(path: Path) -> bytes | None:
    """The uncompressed WaveData the build makes from this wav: 16 byte header, the samples and the closing loop sample."""
    c = _chunks(path)
    info = _info(c)
    if info is None:
        return None
    rate, key, tuning, start, end = info
    pitch = struct.unpack_from("<I", c[b"agbp"])[0] if len(c.get(b"agbp", b"")) >= 4 else 0
    if not pitch:
        hz = rate if key == 60 and tuning == 0.0 else rate * math.pow(2.0, (60.0 - key) / 12.0 + tuning / 1200.0)
        pitch = int(hz * 1024.0)
    raw = c[b"data"]
    samples = bytes((raw[i] - 128) & 0xFF if i < len(raw) else 0 for i in range(end))
    closing = samples[start:start + 1] if start is not None else b""
    return struct.pack("<IIII", 0x40000000 if start is not None else 0, pitch, start or 0, end) + samples + (closing or b"\0")


def samples(tree: Path) -> dict[bytes, str]:
    """WaveData bytes -> label, for every uncompressed instrument sample the tree links."""
    out: dict[bytes, str] = {}
    for lab, f in labelled_files(tree).items():
        if "cries" not in f.parts and f.exists() and (w := wave_data(f)) is not None:
            out.setdefault(w, lab)
    return out


def compressed_cry_size(path: Path) -> int:
    """Bytes a compressed cry takes in the ROM (0 when the wav cannot be read: no room is counted as given back)."""
    if not path.exists():
        return 0
    c = _chunks(path)
    info = _info(c)
    if not info:
        return 0
    full, rest = divmod(info[4], 64)
    return 16 + 33 * full + (rest // 2 + 1 if rest else 0)
