"""ROM loading, identification, pointer helpers and a claimed-region ledger."""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass, field
from pathlib import Path

ROM_BASE = 0x08000000

# Known clean dumps. Keyed by SHA-1.
KNOWN_ROMS = {
    "41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc": "FireRed (USA) v1.0 [BPRE rev0]",
    "dd5945db9b930750cb39d00c84da8571feebf417": "FireRed (USA) v1.1 [BPRE rev1]",
    "574fa542ffebb14be69902d1d36f1ec0a4afd71e": "LeafGreen (USA) v1.0 [BPGE rev0]",
    "7862c67bdecbe21d1d69ce082ce34327e1c6ed5e": "LeafGreen (USA) v1.1 [BPGE rev1]",
    "f3ae088181bf583e55daf962a92bb46f4f1d07b7": "Emerald (USA, Europe) [BPEE rev0]",
    "f28b6ffc97847e94a6c21a63cacf633ee5c8df1e": "Ruby (USA) v1.0 [AXVE rev0]",
    "610b96a9c9a7d03d2bafb655e7560ccff1a6d894": "Ruby (USA, Europe) v1.1 [AXVE rev1]",
    "5b64eacf892920518db4ec664e62a086dd5f5bc8": "Ruby (USA, Europe) rev 2 [AXVE rev2]",
    "3ccbbd45f8553c36463f13b938e833f652b793e4": "Sapphire (USA) v1.0 [AXPE rev0]",
    "4722efb8cd45772ca32555b98fd3b9719f8e60a9": "Sapphire (USA, Europe) v1.1 [AXPE rev1]",
    "89b45fb172e6b55d51fc0e61989775187f6fe63c": "Sapphire (USA, Europe) rev 2 [AXPE rev2]",
}


class RomError(Exception):
    pass


@dataclass
class Ledger:
    """Records every region the extractor understands: (offset, size, kind, label)."""

    entries: list[tuple[int, int, str, str]] = field(default_factory=list)

    def claim(self, offset: int, size: int, kind: str, label: str = "") -> None:
        self.entries.append((offset, size, kind, label))

    def covered_bytes(self) -> int:
        spans = sorted((o, o + s) for o, s, _, _ in self.entries)
        total, end = 0, -1
        for a, b in spans:
            if b <= end:
                continue
            total += b - max(a, end)
            end = b
        return total

    def by_kind(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for _, s, k, _ in self.entries:
            out[k] = out.get(k, 0) + s
        return out


MOVED = b"UPC1.0"         # in the header's unused bytes: a LeafGreen game in FireRed 1.0's layout (layout.py)


def is_fr10(rom) -> bool:
    """Everything the original has lies where FireRed 1.0 has it."""
    code, data = getattr(rom, "game_code", ""), getattr(rom, "data", b"")
    return getattr(rom, "revision", 0) == 0 and (code == "BPRE" or code == "BPGE" and data[0xB5:0xBB] == MOVED)


class Rom:
    def __init__(self, data: bytes, name: str = "") -> None:
        if len(data) < 0xC0:
            raise RomError("file too small to be a GBA ROM")
        self.data = data
        self.name = name
        self.size = len(data)
        self.sha1 = hashlib.sha1(data).hexdigest()
        self.title = data[0xA0:0xAC].rstrip(b"\0").decode("ascii", "replace")
        self.game_code = data[0xAC:0xB0].decode("ascii", "replace")
        self.maker = data[0xB0:0xB2].decode("ascii", "replace")
        self.revision = data[0xBC]
        self.header_code = self.game_code
        if self.game_code not in ("BPRE", "BPGE", "BPEE", "AXVE", "AXPE"):  # a hack that renamed itself (Ultra Violet is PUVV)
            from . import basegame
            found = basegame.detect(data, self.revision)
            if found and found[1] >= 0.9:
                self.game_code = found[0]
        self.ledger = Ledger()
        self._refs: set[int] | None = None
        self._moved: bool | None = None

    @classmethod
    def load(cls, path: str | Path) -> "Rom":
        p = Path(path)
        return cls(p.read_bytes(), p.name)

    @property
    def code_moved(self) -> bool:
        """The game was built again from source: see basegame.code_moved."""
        if self._moved is None:
            from . import basegame
            self._moved = basegame.code_moved(self.data)
        return self._moved

    @property
    def source_built(self) -> str | None:
        """'Emerald' or 'FireRed' when a game was compiled from that decompilation. One with a game code of its own has the
        original's version name in the header; one that kept the original's code has none of the
        original's code in place (Emerald ones are told later, against the base ROM: port.compiled_anew)."""
        if self.game_code in ("BPRE", "BPGE", "BPEE", "AXVE", "AXPE"):
            return {"BPRE": "FireRed", "BPGE": "LeafGreen"}.get(self.game_code) if self.code_moved else None
        name = self.data[0x108:0x128].rstrip(b"\0")
        return {b"pokemon emerald version": "Emerald", b"pokemon red version": "FireRed", b"pokemon green version": "LeafGreen"}.get(name)

    # identification -------------------------------------------------------
    @property
    def known_name(self) -> str | None:
        return KNOWN_ROMS.get(self.sha1)

    @property
    def is_firered_family(self) -> bool:
        return self.game_code in ("BPRE", "BPGE")

    @property
    def is_rse_family(self) -> bool:
        return self.game_code in ("BPEE", "AXVE", "AXPE")

    def referenced(self) -> set[int]:
        """File offsets that some aligned word of the ROM points at (built once). A hack that moves or lengthens a table
        repoints the code to the new copy and usually leaves the old one behind, so this tells the live copy apart."""
        if self._refs is None:
            lo, hi = ROM_BASE, ROM_BASE + self.size
            words = struct.unpack(f"<{self.size // 4}I", self.data[: self.size // 4 * 4])
            self._refs = {v - lo for v in words if lo <= v < hi}
        return self._refs

    def live(self, candidates: list[int]) -> list[int]:
        """The candidates the ROM points at, or all of them when it points at none."""
        refs = self.referenced() if candidates else set()
        return [c for c in candidates if c in refs] or list(candidates)

    # raw access -----------------------------------------------------------
    def u8(self, o: int) -> int:
        return self.data[o]

    def s8(self, o: int) -> int:
        return struct.unpack_from("<b", self.data, o)[0]

    def u16(self, o: int) -> int:
        return struct.unpack_from("<H", self.data, o)[0]

    def s16(self, o: int) -> int:
        return struct.unpack_from("<h", self.data, o)[0]

    def u32(self, o: int) -> int:
        return struct.unpack_from("<I", self.data, o)[0]

    def s32(self, o: int) -> int:
        return struct.unpack_from("<i", self.data, o)[0]

    def raw(self, o: int, n: int) -> bytes:
        return self.data[o : o + n]

    # pointers -------------------------------------------------------------
    def is_ptr(self, v: int) -> bool:
        return ROM_BASE <= v < ROM_BASE + self.size

    def off(self, ptr: int) -> int:
        """Pointer value -> file offset."""
        return ptr - ROM_BASE

    def ptr_at(self, o: int) -> int | None:
        """Read a pointer at file offset o; None if it is not a ROM pointer."""
        if o < 0 or o + 4 > self.size:
            return None
        v = self.u32(o)
        return v - ROM_BASE if self.is_ptr(v) else None

    def find(self, needle: bytes, start: int = 0) -> int:
        return self.data.find(needle, start)
