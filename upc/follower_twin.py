"""Followers in a hack that has the Pokemon in its story as people on the map (Ash Gray's Pikachu): the one behind the player steps aside while the same Pokemon stands
on the screen, so there are never two of it. Which Pokemon a hack's own sprite shows is read from the cries: talk to it and the script plays its cry."""
from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

CODE = "src/event_object_movement.c"
ANCHOR = "// Determine whether follower *should* be visible\nbool32 IsFollowerVisible(void)\n{\n"
C = """// The Pokemon that sprites on the map show (upc/follower_twin.py)
static const u16 sUpcSpriteSpecies[][2] =
{
%s};

static bool32 UpcFollowerHasTwin(void)
{
    struct ObjectEvent *follower = GetFollowerObject();
    enum Species species;

    if (follower == NULL)
        return FALSE;
    species = OW_SPECIES(follower);
    for (u32 i = 0; i < ARRAY_COUNT(sUpcSpriteSpecies); i++)
    {
        if (sUpcSpriteSpecies[i][1] != species)
            continue;
        for (u32 j = 0; j < OBJECT_EVENTS_COUNT; j++)
        {
            if (gObjectEvents[j].active && !gObjectEvents[j].invisible && gObjectEvents[j].graphicsId == sUpcSpriteSpecies[i][0])
                return TRUE;
        }
    }
    return FALSE;
}

"""


def _scripts(tree: Path) -> dict[str, str]:
    out = {}
    for f in [*tree.glob("data/maps/*/scripts.inc"), *tree.glob("data/scripts/*.inc")]:
        parts = re.split(r"^(\w+)::?[^\n]*\n", f.read_text(errors="ignore"), flags=re.M)
        out.update(zip(parts[1::2], parts[2::2]))
    return out


def sprite_species(tree: Path) -> dict[str, str]:
    """{OBJ_EVENT_GFX_...: SPECIES_...}"""
    scripts, known = _scripts(tree), set(re.findall(r"\bSPECIES_\w+", (tree / "include/constants/species.h").read_text()))

    def cries(label: str) -> set[str]:
        seen, todo, got = set(), [(label, 0)], set()
        while todo:
            at, deep = todo.pop()
            if at in seen or at not in scripts or deep > 4:
                continue
            seen.add(at)
            got |= set(re.findall(r"\bplaymoncry (SPECIES_\w+)", scripts[at]))
            todo += [(x, deep + 1) for x in re.findall(r"^\s*(?:goto|call|goto_if \w+,|call_if \w+,)\s+(\w+)", scripts[at], re.M)]
        return got

    votes: dict[str, Counter] = defaultdict(Counter)
    for f in tree.glob("data/maps/*/map.json"):
        for o in json.loads(f.read_text()).get("object_events") or []:
            for s in cries(str(o.get("script"))):
                votes[str(o.get("graphics_id"))][s] += 1
    out = {}
    for name in re.findall(r"\bOBJ_EVENT_GFX_\w+", (tree / "include/constants/event_objects.h").read_text()):
        own = "SPECIES_" + name.removeprefix("OBJ_EVENT_GFX_").removesuffix("_FRLG")
        if own in known:
            out[name] = own
        elif "_UPC_" in name and (v := votes.get(name)):
            (s, n), rest = v.most_common(1)[0], sum(v.values())
            if 2 * n > rest and s in known:                  # one cry stands out
                out[name] = s
    return out


def apply(tree: Path) -> int:
    f = Path(tree) / CODE
    text = f.read_text()
    if "UpcFollowerHasTwin" in text or text.count(ANCHOR) != 1:
        return 0
    table = sprite_species(Path(tree))
    if not table:
        return 0
    rows = "".join(f"    {{{g}, {s}}},\n" for g, s in table.items())
    f.write_text(text.replace(ANCHOR, C % rows + ANCHOR + "    if (UpcFollowerHasTwin())\n        return FALSE;\n"))
    return len(table)
