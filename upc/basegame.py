"""Which game a hack was made from, when its header says something else.

Some hacks change the game code in the header (Ultra Violet is PUVV), so the code alone cannot say FireRed or LeafGreen. The
two games' code differs in thousands of words that nearly every hack leaves alone, so a few hundred sample words from each
vanilla revision (data/frlg_fingerprint.json) vote: the version whose words the ROM holds more of wins."""
from __future__ import annotations

import json
import struct
from pathlib import Path

_FP = Path(__file__).parent / "data" / "frlg_fingerprint.json"


def detect(data: bytes, revision: int) -> tuple[str, float] | None:
    """('BPRE' or 'BPGE', the winner's share of the votes), or None when neither version's words are there."""
    try:
        fp = json.loads(_FP.read_text()).get(str(revision))
    except (OSError, ValueError):
        return None
    if not fp:
        return None
    fr = lg = 0
    for off, a, b in fp:
        if off + 4 > len(data):
            continue
        w = struct.unpack_from("<I", data, off)[0]
        fr += w == a
        lg += w == b
    total = fr + lg
    if total < 40:
        return None
    return ("BPRE", fr / total) if fr >= lg else ("BPGE", lg / total)


def code_moved(data: bytes) -> bool:
    """True for a game that carries the retail game code but was built again from source: nothing of the retail code is where it was,
    so nothing may be read by its retail address. An edited ROM keeps nearly all of it (the busiest hacks keep 99 words in 100)."""
    code, rev = data[0xAC:0xB0], str(data[0xBC])
    if code in (b"BPRE", b"BPGE"):
        words = json.loads(_FP.read_text()).get(rev)
        at = 1 if code == b"BPRE" or data[0xB5:0xBB] == b"UPC1.0" else 2
        pairs = [(e[0], e[at]) for e in words or ()]
    else:
        return False
    if not pairs:
        return False
    there = [(data[o:o + 4], struct.pack("<I", w)) for o, w in pairs if o + 4 <= len(data)]
    if sum(a not in (bytes(4), b"\xff" * 4) for a, _ in there) * 2 < len(pairs):
        return False                                     # no code there at all: not a whole game
    return sum(a == b for a, b in there) * 10 < len(pairs)
