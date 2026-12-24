"""The Pokemon under a surfing player: FireRed's drawing (or the hack's), in the player's own colours.

The expansion shows Emerald's blob in every game, in the colours of the standard player. FireRed's has six frames (two for each direction) and
is drawn with whatever palette the player is wearing, so the colour numbers of one do not fit the other: with a FireRed player on it,
Emerald's comes out as a black lump.
"""
from __future__ import annotations

import re
from pathlib import Path

from .bag_skin import _follow
from .export_tilesets import tiles_to_png

SIZE = 6 * 16 * 32
PALETTE = "sprite->oam.paletteNum = LoadPlayerObjectEventPalette(gSaveBlock2Ptr->playerGender);"


def apply(hack: bytes, base: bytes, map_text: str, tree: Path, dry_run: bool = False) -> list[str]:
    tree = Path(tree)
    png, fx, helpers = (tree / p for p in ("graphics/field_effects/pics/surf_blob.png", "src/data/field_effects/field_effect_objects.h", "src/field_effect_helpers.c"))
    m = re.search(r"^\s+0x0*([0-9a-f]+)\s+gObjectEventPic_SurfBlob\s*$", map_text, re.M)
    if not m or not all(p.exists() for p in (png, fx, helpers)):
        return []
    at = _follow(hack, base, int(m[1], 16))
    art = hack[at:at + SIZE] if at is not None else b""      # all blank in some hacks: the player is drawn on a boat
    t, h = fx.read_text(), helpers.read_text()
    new = t
    for way, frames, flip in (("South", (0, 1), ""), ("North", (2, 3), ""), ("West", (4, 5), ""), ("East", (4, 5), ", .hFlip = TRUE")):
        new = re.sub(rf"(sSurfBlobAnim_Face{way}\[\] =\s*\{{\n)\s*ANIMCMD_FRAME\([^\n]*\n",
                     lambda k: k[1] + "".join(f"    ANIMCMD_FRAME({f}, 48{flip}),\n" for f in frames), new, count=1)
    if len(art) != SIZE or new.count("48") - t.count("48") != 8 or PALETTE not in h:
        return ["surfing: not in the expected shape, left as the expansion's"]
    if not dry_run:
        png.write_bytes(tiles_to_png(art, None, 4))
        fx.write_text(new)
        helpers.write_text(h.replace(PALETTE, PALETTE + "\n        if (gSprites[gPlayerAvatar.spriteId].inUse)   // UPC: FireRed draws it in the player's own colours\n"
                                     "            sprite->oam.paletteNum = gSprites[gPlayerAvatar.spriteId].oam.paletteNum;", 1))
    return ["surfing: the hack's own Pokemon under the player"]
