# Pokemon-Upgrade-Project

Upgrade your romhack to a superior engine!

The goal is a tool that can:

1. **Map** a Gen 3 Pokemon game: every map, script, trigger, Pokemon, item and trainer, plus where each one lives in the ROM and what points at it.
2. **Remap** it: find free space and move data around safely.
3. **Convert** it to another engine (the main feature), for example FireRed on the Emerald expansion engine, or a FireRed hack onto an expanded engine.

It is early days. Right now step 1 works for vanilla FireRed.

## Status

| Piece | State |
|---|---|
| ROM identification (FireRed v1.0 and v1.1) | working |
| Pokemon, moves, items, trainers (with parties) | working, checked against both ROMs |
| Maps: headers, layouts, connections, objects, warps, triggers, signs | working |
| Free space scan and pointer index | working |
| Event script decoding (3,979 scripts, no errors) | working, generated from the decomp source |
| FireRed vs Emerald script command comparison | done, see [docs/SCRIPT_COMMANDS.md](docs/SCRIPT_COMMANDS.md) |
| Script translation to the expansion's FRLG mode | working for vanilla FireRed, see docs/DESIGN.md |
| Text and graphics | planned |
| Export to the Emerald expansion's FireRed/LeafGreen mode | planned |
| Identifying binary hacks (CFRU, DPE and custom code) | stretch goal |

## Usage

You need Python 3.10 or newer. No other packages are needed. Bring your own legally obtained ROM; ROMs are never committed here.

```
python3 -m upc inspect path/to/rom.gba
python3 -m upc extract path/to/rom.gba out/
```

`extract` writes JSON files (`species`, `moves`, `items`, `trainers`, `maps`, `scripts`), `scripts_expansion.inc` and `translation_issues.json`, `free_space.json`, `pointers.csv` and a `summary.json` that says how much of the ROM has been understood so far. Every record keeps its ROM offset.

## Tests

```
python3 -m pytest
```

Tests that need a ROM are skipped unless you point at one:

```
UPC_ROM_V10=/path/to/firered_v1.0.gba UPC_ROM_V11=/path/to/firered_v1.1.gba python3 -m pytest
```

See [docs/DESIGN.md](docs/DESIGN.md) for the plan and what has been learned so far.
