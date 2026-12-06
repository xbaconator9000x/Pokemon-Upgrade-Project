# Emerald direction, 6 December 2026

Reading taken (nobody to ask): an Emerald hack converts onto the plain expansion in its normal Emerald mode, so no FRLG packs.
"No-op for a clean Emerald" means: export a vanilla Emerald ROM with that same ROM as `--base` and nothing in the tree changes.
Because the expansion already is an Emerald engine, Emerald export is a delta: only what the hack changed against vanilla
Emerald is written (FireRed instead writes every ROM value over the expansion's modernised ones). Without `--base` every value is
written, as for FireRed.

## What works

- `python3 -m upc export HACK.gba TREE --species --moves --items --base VANILLA_EMERALD.gba` (also `--data`, `--all`, `--data-dry-run`).
  Code is in `upc/emerald.py` (`cmd_export`, `export_trainers`) and a `base` argument on `export_species`, `export_moves`,
  `export_items`. Only BPEE is exported; Ruby and Sapphire are still doctor-only.
- Names: species, moves, abilities and items matched by name as for FireRed. Items are numbered by name only, since Emerald's
  item ids are not FireRed's.
- Stats, types, abilities, egg groups, EVs, move data and prices in delta mode.
- Trainers: name, items, double battle, AI flags and party of changed trainers go into `src/data/trainers.party`. Class, picture and
  music are kept from the tree.
- `tools/harness/mk_tree.sh DIR --emerald` makes the plain tree (pinned commit, no packs).

## Verified by build and boot

- Plain pinned expansion builds (`make`) and boots to the Emerald title (`docs/img/emerald_plain_title.png`).
- Vanilla Emerald (TrashMan dump) as hack and base: dry run reports zero differences for species, moves, items and trainers.
- A copy of vanilla Emerald with five edits (Bulbasaur HP, Pikachu Attack, Pound power, Master Ball price, one trainer's first
  Pokemon level) exported into a copy of the plain tree. The tree diff shows exactly those changes. The rebuilt ROM differs from the
  plain build in exactly 7 bytes, all at the edited fields, and boots to the title (`docs/img/emerald_edited_title.png`).
- Tests: `python3 -m pytest tests -q` passes (264 passed, 6 skipped before the trainer test; new delta tests for species and trainers).
  Clean FireRed and LeafGreen paths are untouched.

Not verified: the edited values in a battle (boot reaches the title only), and no real hack went through.

## Where it stopped, and why

Polished and Monomyth could not be read, and this is the main finding. Both are built on pokeemerald-expansion, not vanilla Emerald,
so the vanilla table layouts the reader relies on are not there:

- Polished 3.06: ability names are 28 bytes apart, move names 48 bytes apart (name inside a move struct), species names 168 bytes apart
  (name inside a species struct, with the Pokedex category text next to it), items carry their description inline. No vanilla
  name table exists, so the doctor finds only the map table (1100 maps in 55 groups).
- Monomyth 1.2: 680 moves, 828 maps, and no species names found under the vanilla charmap at all.

To carry these, the reader would need to parse the expansion's `SpeciesInfo`, `MoveInfo` and `ItemInfo` structs. Their layout changes
between expansion versions, so it needs either a layout guess by structure (like the map table search) or the hack's own linker map or
source. That is a separate piece of work. Everything above is for hacks that keep Emerald's table layouts (Emerald ROM hacks made with
binary tools, and the vanilla ROM itself).

Not started: wild encounters (the header and slot layouts match FireRed's, so `export_encounters` should be adaptable, but map
constants differ), maps, layouts, tilesets and scripts (`firered.py` and `export_maps.py` need a version switch), text, music and the
title screen. Learnsets, evolutions and TM/HM lists also not done.

## Next

1. Struct-based reader for expansion-built ROMs (Polished, Monomyth), starting with species names and base stats.
2. Wild encounters for vanilla layout Emerald, then map and script export with a version switch.
