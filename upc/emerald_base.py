"""An Emerald hack next to the clean ROM and the names of its source (pret/pokeemerald, built): what every Emerald exporter starts from.

`Ref.where(off)` says where the hack keeps what the original has at `off`. A hack moves things by writing the new address over the pointers that
named the old one, and it moves tables of pointers too, so the pointers are looked for in the moved tables."""
from __future__ import annotations

import bisect
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path

from .export_music import NEW_SONGS
from .rom import Rom

NAMES = json.loads((Path(__file__).parent / "data" / "emerald_names.json").read_text())
ROM_BASE = 0x08000000
STEM = "pokeemerald"


def name(kind: str, v: int) -> str | None:
    """The expansion's name for one of Emerald's numbers; None when it has none (the unused ones)."""
    if kind == "songs" and v in NEW_SONGS:
        return NEW_SONGS[v]
    n = NAMES[kind].get(str(v))
    return n if n and n[0] != "?" else None


class Ref:
    faithful = False                # species, moves and items keep their GBA names and texts even where the hack left them alone
    full = False                    # the tree holds another game than `base`: compare nothing, write all (ruby.py)

    def __init__(self, hack: Rom, base: Rom, decomp: Path, stem: str = STEM):
        self.hack, self.base, self.decomp, self.stem = hack, base, Path(decomp), stem
        self.map_text = (self.decomp / f"{stem}.map").read_text()
        self.names: dict[int, list[str]] = {}
        self.at: dict[str, int] = {}
        for addr, n in self._symbols():
            self.names.setdefault(addr - ROM_BASE, []).append(n)
            self.at.setdefault(n, addr - ROM_BASE)
        self.starts = sorted(self.names)
        self._slots: dict[int, list[int]] | None = None
        self._where: dict[int, int] = {}
        m = re.search(r"^ script_data\s+(0x[0-9a-f]+)\s+(0x[0-9a-f]+)\s+\S*event_scripts\.o", self.map_text, re.M)
        self.scripts = (int(m[1], 16) - ROM_BASE, int(m[1], 16) - ROM_BASE + int(m[2], 16))
        self.code_end = max((int(a, 16) + int(b, 16) - ROM_BASE for a, b in re.findall(r"^ \.text\S*\s+(0x08[0-9a-f]+)\s+(0x[0-9a-f]+)\s+src/\S+\.o", self.map_text, re.M)), default=self.scripts[0])

    def _symbols(self) -> list[tuple[int, str]]:
        elf, listed, lines = self.decomp / f"{self.stem}.elf", self.decomp / f"{self.stem}.sym", []
        nm = shutil.which("arm-none-eabi-nm")
        if elf.is_file() and nm:
            lines = subprocess.run([nm, str(elf)], capture_output=True, text=True, check=False).stdout.splitlines()
        elif listed.is_file():
            lines = listed.read_text().splitlines()
        out = [(int(p[0], 16), p[2]) for l in lines if len(p := l.split()) == 3 and p[0].startswith("08") and p[2][0] not in "$."]
        if not out:
            raise ValueError(f"no list of names for the clean game in {self.decomp}")
        return out

    @property
    def every_name(self) -> str:
        """The linker map's list with the names private to one file added, as the resolvers read it."""
        if not hasattr(self, "_every"):
            count = Counter(n for ns in self.names.values() for n in ns)
            self._every = "".join(f"                0x{ROM_BASE + o:08x}                {n}\n" for o in self.starts for n in self.names[o] if count[n] == 1)
        return self._every

    def size(self, off: int) -> int:
        i = bisect.bisect_right(self.starts, off)
        return (self.starts[i] if i < len(self.starts) else self.base.size) - off

    def inside(self, off: int) -> int:
        """The start of the named thing `off` lies in."""
        return self.starts[max(0, bisect.bisect_right(self.starts, off) - 1)]

    def slots(self, off: int) -> list[int]:
        """The aligned words of the clean ROM that point at `off`."""
        if self._slots is None:
            self._slots = {}
            want, d = self.names, self.base.data
            for i, v in enumerate(memoryview(d[:len(d) & ~3]).cast("I")):
                if v >> 24 == 8 and v & 0xFFFFFF in want:
                    self._slots.setdefault(v & 0xFFFFFF, []).append(4 * i)
        return self._slots.get(off, [])

    def where(self, off: int) -> int:
        if off in self._where:
            return self._where[off]
        self._where[off] = off                                              # a table that names itself
        votes: Counter = Counter()
        for s in self.slots(off):
            home = self.inside(s)
            at = s if home == off or home < self.code_end else self.where(home) + s - home
            if at + 4 <= self.hack.size and (v := self.hack.ptr_at(at)) is not None:
                votes[v] += 1
        moved = Counter({v: n for v, n in votes.items() if v != off})
        if moved and votes[off] <= moved.most_common(1)[0][1]:
            self._where[off] = moved.most_common(1)[0][0]
        return self._where[off]

    def symbol(self, n: str) -> int:
        """Where the hack keeps the thing of this name."""
        return self.where(self.at[n])

    def same(self, n: str) -> bool:
        a, b, k = self.at[n], self.symbol(n), self.size(self.at[n])
        return self.base.raw(a, k) == self.hack.raw(b, k)
