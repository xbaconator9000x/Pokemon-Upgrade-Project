"""Gen 3 (English) text encoding."""

from __future__ import annotations


def _build() -> dict[int, str]:
    m = {
        0x00: " ", 0xAB: "!", 0xAC: "?", 0xAD: ".", 0xAE: "-", 0xB0: "…",
        0xB1: "“", 0xB2: "”", 0xB3: "‘", 0xB4: "’", 0xB5: "♂", 0xB6: "♀",
        0xB8: ",", 0xBA: "/", 0xF0: ":", 0x1B: "é",
    }
    for i in range(10):
        m[0xA1 + i] = str(i)
    for i in range(26):
        m[0xBB + i] = chr(65 + i)
        m[0xD5 + i] = chr(97 + i)
    return m


DECODE = _build()
ENCODE = {v: k for k, v in DECODE.items()}
TERMINATOR = 0xFF


def decode(data: bytes) -> str:
    """Decode up to the 0xFF terminator. Unknown bytes become {XX}."""
    out = []
    for b in data:
        if b == TERMINATOR:
            break
        out.append(DECODE.get(b, "{%02X}" % b))
    return "".join(out)


def encode(s: str, terminate: bool = True) -> bytes:
    out = bytearray()
    for ch in s:
        if ch not in ENCODE:
            raise ValueError(f"cannot encode {ch!r}")
        out.append(ENCODE[ch])
    if terminate:
        out.append(TERMINATOR)
    return bytes(out)
