# The relinker (`upc/relink.py`)

Hacks run their own machine code from scripts (`callnative`, and specials in slots FireRed leaves empty). Until December 2026 such a call
became a no-op unless somebody had read the routine. The relinker carries the routine itself.

It takes the Thumb code apart, follows every branch and call, and accepts a routine only when it understands every address in it:

- **Calls** to FireRed functions go to the port's function of the same name when both sources were read and mean the same (`SAFE`), or
  through a small C wrapper that turns the hack's species, item, move, song, flag and map numbers into the port's (`WRAPPERS`).
- **Memory** is allowed by name and offset (`RAM`, `LAYOUT`): variables, tasks, sprites, the party's plain fields, and a copy of the
  save's position and warps in FireRed's numbers.
- **Data** of the hack (texts, templates, pictures) is copied. Its own variables get memory of their own.
- **Other hack routines** it calls come along under the same rules.

Anything else refuses the routine, with the reason in `maps.scripts.relinked_code.why` of the export report. It never guesses.

| Hack | Routines carried | Calls carried |
|---|---|---|
| Unbound | all | all |
| Radical Red | all | all |
| Odyssey | all | all |

(December 2026, with the routines written out in `upc/own_routines.py`.)

The code goes to `asm/upc_relinked.s`, the wrappers to `src/upc_relinked.c`. `upc/data/relink_api.json` is made by
`tools/gen_relink_api.py` from the two source trees.

A few instructions inside a routine can be replaced by C too (`PATCHES` in `upc/own_routines.py`), and a read of a Pokemon's species from its
bytes becomes a call by itself.

What it refuses most: routines that hand the whole save on, read a Pokemon's encrypted part, draw their own lists and windows, or use the
weather structure.

`python3 tools/unported.py HACK.gba ...` lists what no part of the tool carries.
