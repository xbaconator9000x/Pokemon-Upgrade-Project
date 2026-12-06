"""Where the bytes in a built ROM went, read from the linker map.

The export's size estimate is rough. The map is exact: every linked section with its address and size, named by the
object file it came from. Grouping those by source folder shows which part of an export is taking the room, and
comparing against the map of an unmodified expansion build shows what the export added."""
from __future__ import annotations

import re
from pathlib import Path

ROM_END = 0x0A000000
_SYM = re.compile(r"^\s+0x(0[89a-f][0-9a-f]{6})\s+([A-Za-z_]\w*)\s*$")

# first match wins; names are the decomp's own, so the same rules fit any hack converted onto the expansion
KINDS = [
    (r"^(upc_song|mus_|se_|ph_|gSong|gMPlay|gSongTable|sSong)", "songs"),
    (r"^upc_cry", "voicegroups and cries"),
    (r"voicegroup|^gVoice|^sVoice|^voice_|ProgrammableWave|^gDrum|^DirectSound_.*Cry|^Cry_|^gCry", "voicegroups and cries"),
    (r"^DirectSound_|^gSample|^sample_", "instrument samples"),
    (r"(Layout|Blockdata|Metatile|Tileset|MapBorder|_Border|Attributes)", "map layouts and tilesets"),
    (r"(EventScript|_Text_|_Text$|MapScripts|Movement|_Common_|Std_|Script_)", "scripts, text and movement"),
    (r"^(gMapGroup|gMapHeader|gMapEvents|gMapConnections|sMap|.*_MapEvents|.*_MapConnection|.*_ObjectEvents|.*_Warps)", "map headers and events"),
    (r"(Gfx|Pal|Palette|Tiles|Tilemap|Pic|Icon|Frame|Sprite|Anim|Image)", "graphics"),
    (r"^(gSpecies|gBaseStats|gLevelUp|gEvolution|gMove|gItems|gTrainer|gAbility|gTM|gTeachable|gEgg|sSpecies|s.*Learnset|gSpeciesInfo)", "pokemon, move and item data"),
]


def kind_of(name: str) -> str:
    for pat, label in KINDS:
        if re.search(pat, name):
            return label
    return "code and other"


def read_map(path: Path) -> dict[str, int]:
    """Approximate bytes of ROM per kind: each global symbol runs to the next one. Local labels are not in the map, so
    they count toward the global symbol before them."""
    syms = []
    for line in Path(path).read_text(errors="ignore").splitlines():
        m = _SYM.match(line)
        if m:
            syms.append((int(m[1], 16) + 0x08000000 - 0x08000000, m[2]))
    syms = sorted({a: n for a, n in syms}.items())
    out: dict[str, int] = {}
    for (a, n), (b, _) in zip(syms, syms[1:]):
        if a < ROM_END and b - a < 0x2000000:
            k = kind_of(n)
            out[k] = out.get(k, 0) + (b - a)
    return out


def report(built: dict[str, int], base: dict[str, int] | None = None) -> str:
    rows = sorted(built, key=lambda g: -built[g])
    head = f"{'':26}{'built':>12}" + (f"{'base':>12}{'added':>12}" if base else "")
    lines = [head]
    for g in rows:
        line = f"{g:26}{built[g]:>12,}"
        if base:
            line += f"{base.get(g, 0):>12,}{built[g] - base.get(g, 0):>+12,}"
        lines.append(line)
    tot = sum(built.values())
    lines.append(f"{'total':26}{tot:>12,}" + (f"{sum(base.values()):>12,}{tot - sum(base.values()):>+12,}" if base else ""))
    lines.append(f"{'free below 32 MB':26}{33554432 - tot:>12,}")
    return "\n".join(lines)
