"""What a FireRed hack shows before the title screen: its own copyright splash, and whether the Gengar and Nidorino film plays."""
from __future__ import annotations

import struct
from pathlib import Path

from . import codediff
from .resolve import _indexed_png, _pal_text
from .export_tilesets import lz77_decompress

SRC = "src/intro_frlg.c"
ART = "graphics/intro_frlg/copyright"


# the film is a chain of states, each named by a word in the one before; a hack cuts it short by naming the last one early
STATES = {0xECB99: "IntroCB_GF_OpenWindow", 0xECC3D: "IntroCB_GF_Star", 0xECCA9: "IntroCB_GF_RevealName", 0xECD61: "IntroCB_GF_RevealLogo", 0xECEA5: "IntroCB_Scene1"}
EXIT = 0xEDBE9


def _word(hack: bytes, at: int) -> int:
    v = struct.unpack_from("<I", hack, at)[0] - codediff.ROM_BASE
    return v if 0 <= v < len(hack) else -1


def find(hack: bytes, base: bytes, map_text: str, decomp: Path) -> dict:
    """{'skip_intro': bool, 'splash': (tiles offset, map offset, palette offset) or None}"""
    syms = {n: a for a, n in codediff.parse_symbols(map_text)}
    sec = next((x for x in codediff.parse_map(map_text) if x["section"].startswith(".text") and codediff.module(x["obj"]) == "src/intro"), None)
    out: dict = {"skip_intro": False, "splash": None}
    if not sec or "CB2_InitTitleScreen" not in syms:
        return out
    lo, hi = sec["addr"] - codediff.ROM_BASE, sec["addr"] - codediff.ROM_BASE + sec["size"]
    title = syms["CB2_InitTitleScreen"] | 1
    # the wait after the splash names the film's first callback, a function of the same file; a hack names the title screen there
    first = syms.get("CB2_InitCopyrightScreenAfterBootup", lo + 0x27C)
    for p in range(lo, first, 4):
        b = struct.unpack_from("<I", base, p)[0] - codediff.ROM_BASE
        if b & 1 and lo < b < hi and _word(hack, p) == title:
            out["skip_intro"] = True
    if lo == 0xEC5A4:
        for p in range(first, hi, 4):
            b = struct.unpack_from("<I", base, p)[0] - codediff.ROM_BASE
            if b in STATES and _word(hack, p) == EXIT:
                out["cut"] = STATES[b]
    files = [decomp / "graphics/intro" / n for n in ("copyright.4bpp.lz", "copyright.bin.lz", "copyright.gbapal")]
    if not all(f.exists() for f in files):
        files = [next(iter(sorted(decomp.glob(f"graphics/intro/**/{f.name}"))), f) for f in files]
    if all(f.exists() for f in files):
        at = []
        for f in files:
            home = base.find(f.read_bytes())
            lit = (home + codediff.ROM_BASE).to_bytes(4, "little")
            at.append(next((_word(hack, p) for p in range(lo, first, 4) if base[p:p + 4] == lit), -1) if home >= 0 else -1)
        if min(at) >= 0:
            out["splash"], out["files"] = tuple(at), files
    return out


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, decomp: Path, dry_run: bool = False) -> list[str]:
    f = Path(tree) / SRC
    if not f.exists() or not map_text:
        return []
    found, s, out = find(hack, base, map_text, Path(decomp)), f.read_text(), []
    if found["skip_intro"] and "UPC: no film" not in s:
        new = s.replace("        SetMainCallback2(CB2_SetUpIntroFrlg);\n", "        SetMainCallback2(CB2_InitTitleScreen); // UPC: no film\n", 1)
        if new != s:
            s = new
            out.append("straight to the title screen after the splash, as in the hack (no Gengar and Nidorino film)")
    if found.get("cut") and f"SetIntroCB(this, {found['cut']});" in s:
        s = s.replace(f"SetIntroCB(this, {found['cut']});", "SetIntroCB(this, IntroCB_ExitToTitleScreen); // UPC: the hack ends the film here", 1)
        out.append(f"the opening film ends where the hack ends it (before {found['cut'].removeprefix('IntroCB_')})")
    if found["splash"]:
        t, m, p = found["splash"]
        try:
            tiles, tmap, pal = lz77_decompress(hack, t), lz77_decompress(hack, m), hack[p:p + 32]
            if not 0 < len(tiles) <= 0x3800 or not 0x500 <= len(tmap) <= 0x800:
                raise ValueError("its size does not fit the screen")
            same = all(b in (hack[t:], hack[m:], hack[p:])[i][:len(b)] for i, b in enumerate(q.read_bytes() for q in found["files"]))
        except (ValueError, struct.error) as e:
            out.append(f"the splash picture was left alone: {e}")
        else:
            if not same:
                rgb = [((v & 31) * 255 // 31, (v >> 5 & 31) * 255 // 31, (v >> 10 & 31) * 255 // 31) for v in struct.unpack("<16H", pal)]
                if not dry_run:
                    (tree / f"{ART}.png").write_bytes(_indexed_png(tiles, 4, 8, rgb))
                    (tree / f"{ART}.bin").write_bytes(tmap)
                    q = tree / f"{ART}.pal"
                    q.write_text(_pal_text(pal, 1, None))
                s = s.replace('intro_frlg/copyright.png", ".4bpp.smol"', 'intro_frlg/copyright.png", ".4bpp.lz"').replace("intro_frlg/copyright.bin.smolTM", "intro_frlg/copyright.bin.lz")
                out.append("the hack's own splash screen")
    if not dry_run and s != f.read_text():
        f.write_text(s)
    return out
