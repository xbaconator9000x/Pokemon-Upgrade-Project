# Pokemon-Upgrade-Project

Upgrade your romhack to a superior engine!

The goal is a tool that can:

1. **Map** a Gen 3 Pokemon game: every map, script, trigger, Pokemon, item and trainer, plus where each one lives in the ROM and what points at it.
2. **Remap** it: find free space and move data around safely.
3. **Convert** it to another engine (the main feature), for example FireRed on the Emerald expansion engine, or a FireRed hack onto an expanded engine.

Step 1 works for vanilla FireRed, and step 3 (export into the expansion's FireRed mode) carries trainers, maps, scripts, tilesets, species, moves (with effects), items, learnsets, evolutions, encounters, text and the pictures of species, trainers and items.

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
| Text: decode to expansion source with the right charmap and control codes | working (unit tested; not yet used to export script text) |
| Export trainers (parties, classes, AI, items) to the expansion's FRLG mode | working, proven in CI: exported from a ROM built in CI, compared with the expansion's own data (no unexplained differences), built and booted |
| Export maps (map.json, layouts, block data) to the expansion's FRLG mode | working for all 419 maps the expansion has an FRLG counterpart for, proven in CI: the exported data (344 maps identical to the expansion's own, 75 differing cosmetically) builds and boots. Script bodies and text are not exported, see docs/progress_2026-11-30.md |
| Export script bodies, text and movement per map with stable generated labels | working for all 419 maps, proven in CI: builds, boots, an exported NPC script shows its message box, 2,811 of 2,964 scripts identical to the expansion's own (see docs/script_export_gaps.md) |
| Export tilesets (graphics, palettes, metatiles, attributes) | working, proven in CI: the exported tilesets match the ROM in the built game, a picture of Pallet Town is taken |
| Export species numbers, moves and item prices | working behind flags, proven in CI: export, rebuild, then zero remaining differences against the ROM, boots |
| Export level-up learnsets, egg moves, TM/HM move lists, TM/HM and tutor compatibility, evolutions | working behind `--learnsets` and `--evolutions`, same proof (compatibility goes through the expansion's own teachable-moves helper, see docs/data_export.md) |
| Export wild encounters (land, water, rock smash, fishing) | working, equals the expansion's own FireRed data for vanilla, proven in CI |
| Export names, descriptions, dex text, held items, body colour, trainer class names and prize money, region map names | working behind `--text`, same proof |
| Export the Town Map layout (which map section is in each square) | working behind `--region-map`, checked in CI against vanilla FireRed and an edited copy |
| `upc doctor`: tables found, unmapped constants, signs of binary hacks | working, run in CI on the vanilla ROM |
| One command pipeline (`upc export ROM TREE --all`) and a quick start | working, see [docs/USING.md](docs/USING.md) |
| Export move effects and secondary effect chances (FireRed effect ids to the expansion's `EFFECT_*` and `additionalEffects`), King's Rock | working behind `--effects`, proven in CI: zero remaining differences after export, an edited hack's changed effect and chance arrive, `doctor` lists unmapped effect ids (see docs/data_export.md) |
| Export species pictures (front, back, palettes, party icons, footprints), trainer front pictures, item icons, overworld sprite sheets and picture sizes and offsets | working behind `--graphics`, proven in CI: zero remaining differences, an edited sprite, palette and item palette arrive, a picture of an exported Pokemon (summary screen) is taken in the built game |
| Carry changed interface graphics (Pokedex, type icons, menus and other art under `graphics/`) | working as part of `upc resolve`; vanilla changes nothing and edited art arrives and builds in CI, not yet run on a real hack |
| Item hold and use effects, overworld sprite animations, trainer back pictures, species picture offsets, cries, music and sound, region map section positions and dungeon layer | not exported (known gaps, listed by `upc doctor`) |
| Identifying binary hacks (CFRU, DPE and custom code) | stretch goal |

## Usage

You need Python 3.10 or newer. No other packages are needed. Bring your own legally obtained ROM; ROMs are never committed here.

```
python3 -m upc inspect path/to/rom.gba
python3 -m upc extract path/to/rom.gba out/
python3 -m upc doctor path/to/rom.gba path/to/pokeemerald-expansion
python3 -m upc export path/to/rom.gba path/to/pokeemerald-expansion --all
```

`doctor` reports what cannot be mapped before you export, `export --all` runs every exporter in order. The full quick
start, including how to prepare the expansion checkout, is [docs/USING.md](docs/USING.md); the data tables and what CI
proves about them are in [docs/data_export.md](docs/data_export.md). Smaller exports (`--maps MAP_PALLET_TOWN,MAP_ROUTE1`,
`--data`, `--species`) are described there too.

`export` writes the ROM's trainers into `src/data/trainers_frlg.party` of an expansion checkout and, with `--maps` (a comma separated list of `MAP_` constants, or `all`), the maps' `map.json`, layout block data and `layouts.json` entries. Build the result with `make firered`. A report of everything that could not be mapped is printed (and written with `--report`). The export is verified in CI (job `export-check`) against a vanilla ROM built from the pret decomp.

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
