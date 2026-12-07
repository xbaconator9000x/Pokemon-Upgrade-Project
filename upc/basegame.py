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
