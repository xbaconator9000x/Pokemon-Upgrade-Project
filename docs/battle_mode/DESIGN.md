# Battle Mode pack: design and spike results

The Jessie & James hack asks for CLASSIC or MODERN at the start of a new game. CLASSIC is Gen III rules; MODERN is the latest
generation (physical/special split, reusable TMs, current stats and movesets). The expansion fixes its generation rules at build time
with the `B_*`, `I_*`, `P_*` and similar switches in `include/config/` (323 of them are `GEN_*` values). A runtime choice therefore
needs the rules to exist twice.

## What depends on a switch (counted on the pinned expansion tree)

| Where | Uses | How it can be switched at runtime |
|---|---|---|
| Data tables: species_info, moves_info, items, abilities, types_info, battle_environment, item_effects, contest_moves (`#if B_X >= GEN_n`) | about 1,300 | compile each table twice (Classic profile, Modern profile) and read through a pointer |
| Battle and overworld code, as expressions (`if (B_X >= GEN_5)`) | about 2,000 in 75 files | redefine each switch as `(gUpcClassic ? GEN_3 : <original>)`; no source change needed |
| Battle and overworld code, as `#if` | 50 | rewrite each as a runtime `if` (the work that cannot be automated safely) |

## The mechanism, proven on the move table

`spike_moves.patch` (against the pinned tree with both packs and the RC125 export):
- `include/config/upc_classic_profile.h` is generated: for every `GEN_*` switch, `#undef` then `#define X GEN_3`.
- `src/move.c` includes `data/moves_info.h` twice, once as `gMovesInfoModern` and once, after the profile, as `gMovesInfoClassic`.
  The one non-table symbol in that file (`gNotDoneYetDescription`) is renamed for the second copy.
- `gMovesInfo` becomes a macro for `gMovesInfoActive`, an EWRAM pointer set by `UpcSetBattleMode()`. It must be set at boot, because
  EWRAM variables are zeroed; `AgbMain` does it. The ROM header's `.moves` field points at the Modern table (it needs a constant).

Verified: the build links, both tables are in the ROM at 0xE9C0 bytes each, and 2,022 of their bytes differ. ROM use goes from
82.43% to 82.63% (about 69 KB for the second move table; species_info will be the large one). EWRAM grows by 4 bytes (99.35% used already).
Not yet verified: that the game reads the right table in battle, and that Classic values are right (a GEN_3 profile may be wrong for
a switch whose lowest value is not GEN_3).

## Remaining work, in order

1. Same treatment for abilities, items, item_effects, types_info, battle_environment, contest_moves, then species_info (largest).
2. The 50 `#if` uses in logic code.
3. The runtime expression macros (`gUpcClassic`), with the profile and these generated from one list so they cannot drift.
4. The choice screen: a menu after the title, storing the choice in the save (a flag), and calling `UpcSetBattleMode` after load and new game.
5. Make the resolver generate all of this when it finds the hack's Battle Mode screen.
6. Test: run the same battle in both modes in the emulator and compare damage and categories to the original hack.


## Status after step 1 (3 December)

`upc/battle_mode.py` now does the table work for the pinned expansion tree: moves, abilities, items, types (and the type chart),
battle environments, contest effects and species are each compiled twice (Classic profile, Modern), reached through
`gXActive` pointers and set by `UpcSetBattleMode()`. Files that take addresses inside a table in a static initialiser (`PINS`) and
the ROM headers use the Modern copy.

Verified on RC125 exported onto the pinned tree with both packs: it builds, ROM use goes from 82.43% to 84.20% (about 600 KB),
EWRAM from 260,440 to 260,476 bytes, the converted game boots to the same start room as before, and after boot all five checked
pointers point at the Modern copies. Not yet verified: that Classic mode is selectable and plays correctly (no screen sets it yet).

Still open: item effects (`data/pokemon/item_effects.h`, about 100 symbols, 10 switches), the 50 `#if` uses in logic code, the
expression macros for the roughly 2,000 runtime uses, the choice screen and save flag, and a battle-level comparison with the original hack.
