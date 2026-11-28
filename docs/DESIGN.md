# Design notes

## Approach

Convert at the data level, not the byte level. Read a ROM into a neutral, offset-aware JSON form, then write that out as a project for the target engine. Patching bytes in place breaks too easily, because hacks rely on repoints and free space.

1. **Extractor**: ROM to JSON. Each record keeps its offset, and a ledger tracks which bytes are understood.
2. **Translator**: maps data and script commands between engines (flags, vars, tileset sizes, save layout, script command sets).
3. **Exporter**: writes a project for the target. First target: pokeemerald-expansion in its FireRed/LeafGreen mode.
4. **Remapper**: uses the free-space map and pointer index to move data safely.

Anything the translator cannot convert is listed for manual fixing rather than guessed.

## Anchoring tables

Tables are found by signature (for example, Bulbasaur's base stats followed by Ivysaur's) instead of hard-coded offsets, so the same code finds them in v1.0, v1.1 and hacks that leave the first entries alone. If an anchor fails, the tool says so.

Verified offsets in vanilla ROMs (for reference):

| Table | v1.0 | v1.1 |
|---|---|---|
| Base stats | 0x254784 | 0x2547F4 |
| Moves | 0x250C04 | 0x250C74 |
| Trainers | 0x23EAC8 | 0x23EB38 |
| Items | 0x3DB028 | 0x3DB098 |
| Map groups | 0x3526A8 | 0x352718 |

## Things learned the hard way

- Trainer party entries in FireRed are padded: 8 bytes for default moves, 16 bytes for custom moves. Layout is IV (u16), level (u16), species (u16), then the held item (u16) if the item flag is set, then four moves (u16) if the custom moves flag is set. Checked against all 743 trainers in both versions.
- A map's music value of 0xFFFF means "no music" and is valid.
- FireRed has 43 map groups and 425 maps. Group arrays are contiguous in the ROM.

## Existing work worth reusing

- **pokeemerald-expansion** can build FireRed and LeafGreen from the same codebase (`make firered`). This is our first target engine. It does not cover migrating pokefirered scripts.
- **HexManiacAdvance** (MIT) already understands most Gen 3 tables, scripts and maps, and has CFRU table definitions.
- **Porymap** and the tileset converter scripts in the pret wiki and expansion tutorials handle the FireRed to Emerald tileset size difference.
- **CFRU and DPE** are what most big FireRed binary hacks run on, so recognising them is the key to the stretch goal.

No tool was found that converts a finished binary hack into a decomp project end to end.

## Roadmap

1. Event script decoder and the full script reference graph.
2. Text tables, tilesets and graphics.
3. Exporter into the expansion's FRLG mode, tested on vanilla FireRed first.
4. Source-built hacks (Emerald expansion) as input.
5. Binary hacks as input, diffed against a clean build and recognising CFRU and DPE.

## Test ROMs

Clean vanilla dumps used during development:

- FireRed (USA) v1.0, SHA-1 `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc`
- FireRed (USA) v1.1, SHA-1 `dd5945db9b930750cb39d00c84da8571feebf417`
