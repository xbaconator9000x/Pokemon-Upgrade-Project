"""Choosing who you are at the start, as Pokemon Unbound does it: boy or girl, skin, hair, jacket and trim, each stepped with left and right while the
large picture and the small one change, and the player in those colours from then on.

The hack keeps the four colours in variables 0x5022 to 0x5025 and has a list of palettes for each. A routine copies two or three colours out of the chosen
palette over the player's own wherever the player's palette is loaded. The lists are read from the ROM through that routine; the scripts are the hack's
(they were only confirming the first choice until now)."""
from __future__ import annotations

import re
import struct
from pathlib import Path

VARS = (0x5022, 0x5023, 0x5024, 0x5025)
# (first colour, how many, entries) of skin, hair, jacket, trim
PARTS = ((1, 3, 5), (4, 3, 16), (7, 2, 11), (9, 2, 18))
OLD = re.compile(r"\twaitbuttonpress\n(\tsetvar VAR_0x8001, \w+\n)(?:\tdynmultipush gText_Boy, 0\n\tdynmultipush gText_Girl, 1\n\tdynmultistack [^\n]*\n\tcopyvar VAR_0x8004, VAR_RESULT\n)?"
                 r"\tsetvar VAR_RESULT, 1 @ UPC: character select, default confirmed\n")


def _w(rom: bytes, p: int) -> int:
    return int.from_bytes(rom[p:p + 4], "little")


def find(o) -> dict | None:
    """The four lists of palettes. The routine is the one that asks for the skin's variable and names both screens' palettes; its literals hold the lists."""
    H = o.hack
    for at in (m.start() for m in re.finditer(re.escape(struct.pack("<2I", 0x0806E569, VARS[0])), H)):
        if at & 3:
            continue
        lit = [_w(H, p) for p in range(at, at + 0x40, 4)]
        if not set(VARS) <= set(lit) or 0x020371F8 not in lit or 0x020375F8 not in lit:
            continue
        tables = [v - 0x08000000 for v in lit if 0x08200000 < v < 0x08000000 + len(H) - 0x100 and not v & 3]
        if len(tables) != 3:
            continue
        a, b, c = tables
        starts = (a, a + 4 * PARTS[0][2], c + 56, b + 112)
        looks = []
        for start, (first, n, count) in zip(starts, PARTS):
            row = []
            for i in range(count):
                p = _w(H, start + 4 * i) - 0x08000000
                row.append(None if i == 0 else H[p + 2 * first:p + 2 * (first + n)] if 0 < p < len(H) - 32 else b"")
            looks.append(row)
        if all(x is None or len(x) == 2 * n and not any(b & 0x80 for b in x[1::2]) for row, (_, n, _) in zip(looks, PARTS) for x in row):
            return {"looks": looks}
    return None


def colours(g: dict) -> str:
    rows = []
    for name, row, (_, n, count) in zip(("Skin", "Hair", "Jacket", "Trim"), g["looks"], PARTS):
        rows.append(f"static const u16 s{name}[{count}][{n}] =\n{{\n" + "".join(
            f"    [{i}] = {{ {', '.join(f'0x{v:04X}' for v in struct.unpack(f'<{n}H', x))} }},\n" for i, x in enumerate(row) if x) + "};\n")
    return "\n".join(rows)


def tags(o, tree: Path) -> list[str]:
    """The port's palettes for the sprites that wear the player's in the hack (tag 0x1100): the stock two and those made for changed or new sprites."""
    from .firered_gfx import paged_object_graphics, read_object_graphics
    from .rom import Rom
    rom = Rom(o.hack)
    known = set(re.findall(r"#define (OBJ_EVENT_PAL_TAG_UPC_\d+)\b", (Path(tree) / "include/constants/event_objects.h").read_text()))
    made = [f"OBJ_EVENT_PAL_TAG_UPC_{i}" for i, g in sorted(read_object_graphics(rom, 256, paged_object_graphics(rom)).items()) if g.get("tag") == 0x1100]
    return ["OBJ_EVENT_PAL_TAG_PLAYER_RED", "OBJ_EVENT_PAL_TAG_PLAYER_GREEN"] + [x for x in made if x in known]


def _swap(t: str, old: str, new: str, count: int = 1) -> str:
    if old not in t:
        raise ValueError(f"not found: {old[:60]}")
    return t.replace(old, new, count)


def apply(o, tree: Path, dry_run: bool = False) -> str | None:
    tree = Path(tree)
    own = tree / "src/upc_relinked.c"
    maps = [f for f in sorted((tree / "data/maps").glob("*/scripts.inc")) if "character select, default confirmed" in f.read_text(errors="surrogateescape")]
    if not maps or not own.exists() or (tree / "src/upc_character.c").exists() or (g := find(o)) is None:
        return None
    r = own.read_text()
    show = re.search(r"u32 UpcOwn_09EBE2C0\(void\)\n\{.*?^\}\n", r, re.S | re.M)
    hide = re.search(r"u32 UpcOwn_09EBE318\(void\)\n\{.*?^\}\n", r, re.S | re.M)
    if not show or not hide:
        return None
    r = r.replace(show[0], "void UpcCharacterPictures(void);\nu32 UpcOwn_09EBE2C0(void)\n{\n    UpcCharacterPictures();\n    return 0;\n}\n", 1)
    r = r.replace(hide[0], "void UpcCharacterPicturesOff(void);\nu32 UpcOwn_09EBE318(void)\n{\n    UpcCharacterPicturesOff();\n    return 0;\n}\n", 1)
    out = {own: r}
    for f in maps:
        t = f.read_text(errors="surrogateescape")
        out[f] = OLD.sub(r"\1\tcallnative UpcCharacterKey\n\twaitstate\n", t)
    mv = tree / "src/event_object_movement.c"
    t = mv.read_text()
    t = _swap(t, "static u8 LoadSpritePaletteIfTagExists(const struct SpritePalette *spritePalette)\n{\n    u8 paletteNum = IndexOfSpritePaletteTag(spritePalette->tag);",
              "static u8 LoadSpritePaletteIfTagExists(const struct SpritePalette *spritePalette)\n{\n    struct SpritePalette dressed = {UpcPlayerPalette(spritePalette->tag, spritePalette->data), spritePalette->tag};\n    u8 paletteNum = IndexOfSpritePaletteTag(spritePalette->tag);")
    t = _swap(t, "    paletteNum = LoadSpritePalette(spritePalette);\n    if (paletteNum != 0xFF)", "    paletteNum = LoadSpritePalette(&dressed);\n    if (paletteNum != 0xFF)")
    t = _swap(t, "{sObjectEventSpritePalettes[i].data, copyTag}", "{UpcPlayerPalette(originalTag, sObjectEventSpritePalettes[i].data), copyTag}")
    t = _swap(t, "    LoadPalette(sObjectEventSpritePalettes[paletteIndex].data, OBJ_PLTT_ID(paletteSlot)", "    LoadPalette(UpcPlayerPalette(paletteTag, sObjectEventSpritePalettes[paletteIndex].data), OBJ_PLTT_ID(paletteSlot)")
    t = _swap(t, "struct Sprite *sprite)\n{\n    // Free palette if otherwise unused\n", "struct Sprite *sprite)\n{\n    struct SpritePalette dressed = {UpcPlayerPalette(spritePalette->tag, spritePalette->data), spritePalette->tag};\n\n    // Free palette if otherwise unused\n")
    k = t.index("    // Free palette if otherwise unused\n")
    t = t[:k] + t[k:].replace("LoadSpritePalette(spritePalette)", "LoadSpritePalette(&dressed)", 2)
    out[mv] = _swap(t, "\n#define ", "\nconst u16 *UpcPlayerPalette(u32 tag, const u16 *pal);\n\n#define ")
    d = tree / "include/data.h"
    t = d.read_text()
    for side in ("Front", "Back"):
        t = _swap(t, f"static inline const u16 *GetTrainer{side}PicPalette(enum TrainerPicID trainerPic)\n{{\n    return gTrainerPicInfo[Sanitize{side}TrainerPic(trainerPic)].{side.lower()}Pic->paletteData;",
                  f"static inline const u16 *GetTrainer{side}PicPalette(enum TrainerPicID trainerPic)\n{{\n    return UpcTrainerPalette(trainerPic, gTrainerPicInfo[Sanitize{side}TrainerPic(trainerPic)].{side.lower()}Pic->paletteData);")
    out[d] = _swap(t, "static inline const u16 *GetTrainerFrontPicPalette(", "const u16 *UpcTrainerPalette(u32 trainerPic, const u16 *pal);     // the player's in the colours chosen at the start\n\nstatic inline const u16 *GetTrainerFrontPicPalette(")
    out[tree / "src/upc_character.c"] = (Path(__file__).parent / "character.c.txt").read_text().replace("@@COLOURS@@", colours(g)).replace("@@TAGS@@", ", ".join(tags(o, tree)))
    if not dry_run:
        for f, t in out.items():
            f.write_text(t, errors="surrogateescape")
    return "choosing your character, skin, hair, jacket and trim at the start, and the player in those colours"
