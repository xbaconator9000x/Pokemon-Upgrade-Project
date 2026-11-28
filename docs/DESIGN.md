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

## Script commands (from the decomp source)

`tools/gen_script_defs.py` reads a decomp's `asm/macros/event.inc` and `data/script_cmd_table.inc` and writes the command definitions to `upc/data/`. The decoder reads those, so nothing is typed in by hand. It decodes all 3,979 scripts reachable from FireRed's maps with no errors, on v1.0 and v1.1.

FireRed and the Emerald expansion share almost all script commands: of 204 shared commands only 2 have a different opcode number. The real differences, listed in [SCRIPT_COMMANDS.md](SCRIPT_COMMANDS.md), are a handful of changed argument layouts, commands that exist in only one engine, and `trainerbattle`, which the expansion encodes in a new fixed-size format.

## Translating scripts to the expansion (`upc/translate.py`)

Output is macro text for the expansion's event scripts. On vanilla FireRed (both versions) the translator handles all 25,311 decoded commands:

- **Same macro, same arguments:** 24,579 commands.
- **Trainer battles:** all 729 re-encoded into the expansion's `trainerbattle_*` macros.
- **Special calls:** FireRed and expansion special numbers differ for 126 of 444 entries, so specials are mapped by name. 798 uses map cleanly. 189 do not: 141 are the Quest Log and Help System, which the expansion's FRLG mode does not have. The rest are renamed or missing functions that need a person to decide.
- **Flags and vars:** FireRed's flag and var numbers are identical in the expansion's FRLG constants (checked all 1,281 shared names), so no remapping is needed.
- **Dropped arguments:** money, coin box and money box commands lose arguments the expansion no longer has. Non-zero values are reported (5 cases).
- **Unsupported:** `checkpartymove` (3 uses) has no equivalent and is flagged.

Every issue is written to `translation_issues.json`. Nothing is guessed: an unmapped special is emitted as `UNMAPPED_<name>`.

Cross-check: the expansion already ships its own port of FireRed (419 `*_Frlg` maps). Diffing pokefirered's map scripts against those shows only a handful of command-level changes, which matches the rules above.

## Feature ports (decision)

When the source engine has a feature the target lacks, the tool should generate an equivalent instead of dropping the calls. First two cases, both from FireRed:

- **Quest Log:** about 4,950 lines across 5 source files, with hooks in about 20 other files and a save block structure. 113 script calls in vanilla FireRed depend on it.
- **Help System:** about 3,470 lines across several files, with hooks in about 20 other files. 19 script calls in vanilla FireRed depend on it.

Plan: treat each as a feature pack. A pack copies the source engine's code into the target project, adds the glue (specials, save data, build rules) and registers the specials the scripts call. Until a pack is applied, calls to its specials stay flagged as unmapped rather than being dropped.

Nothing here can be compiled in the development sandbox (no ARM toolchain), so packs need a build check elsewhere, for example CI in this repo using devkitARM.

## Limits right now

- There is no ARM toolchain in the development sandbox, so the decomps cannot be built here. Script and struct definitions come from reading their source, not from a built reference ROM or symbol map.
- Pointer targets are emitted as numeric labels (`L_08xxxxxx`), not real names, and text is not translated yet.
- Save layout is untouched.

## Roadmap

1. Text tables and labels, so translated scripts reference real text.
2. Tilesets, tilesets and graphics.
3. Exporter into the expansion's FRLG mode, tested on vanilla FireRed first.
4. Source-built hacks (Emerald expansion) as input.
5. Binary hacks as input, diffed against a clean build and recognising CFRU and DPE.

## Test ROMs

Clean vanilla dumps used during development:

- FireRed (USA) v1.0, SHA-1 `41cb23d8dccc8ebd7c649cd8fbb58eeace6e2fdc`
- FireRed (USA) v1.1, SHA-1 `dd5945db9b930750cb39d00c84da8571feebf417`
