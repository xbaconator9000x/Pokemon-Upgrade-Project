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

## Status after steps 2 to 4 (3 December, scheduled run)

This run had no ROMs and could not attach the expansion repository. Real-tree checks were done by the `battle-mode` job in
`.github/workflows/decomps.yml`: the pinned expansion with both packs, `python3 -m upc battle-mode src --screen`, `make firered`,
then `tools/selftest/battle_mode_smoke.c` in libmgba. It has no hack export in it.

### Done

- Item effects are compiled twice in `src/item.c` and the Classic items point at the Classic effects.
- `GEN_LATEST` and `GEN_CHAMPIONS` were wrongly treated as switches by step 1 (the Classic profile set them to `GEN_3`). Fixed:
  names starting with `GEN_` are left alone.
- `I_REUSABLE_TMS` is a TRUE / FALSE setting, not a generation: TRUE in Modern, FALSE in the Classic profile (data only).
- Code (`upc/battle_rules.py`): 504 expressions and 3 `#if` blocks in 48 files follow the mode.
- The screen (`upc/battle_menu.py`), the save flag, the hooks, `resolve` support and the `battle-mode` command.

### Decisions

| Decision | Reason |
|---|---|
| Rewrite each use to `UPC_RT_X` instead of redefining `X` | static data, `case` labels, array sizes, enums and `#if` need a constant; the Modern value is still the config header's own |
| `GetConfig(X)` becomes `(gUpcClassic ? GEN_3 : GetConfig(X))` | the expansion's accessor pastes its argument into a function name; most battle code uses it |
| The choice is a flag, set means CLASSIC | old and new saves with a clear flag are MODERN. The tool picked `FLAG_UNUSED_0x4A7` on the pinned tree; a hack export could pick another |
| A tree that already has the screen keeps its flag | changing it would lose the mode of existing saves |
| MODERN also asks for confirmation ("Choose MODERN mode? For this game only.") | the hack text only gives the CLASSIC wording |
| B does nothing on the first menu; the yes / no starts on NO | the new game has already been chosen; avoids choosing by accident |
| A file-level guard around the field poison step is removed (`UNGUARD`) | Classic needs the step; the function must exist in both modes |

### Converted by hand or by a special rule

| Place | What |
|---|---|
| `src/field_control_avatar.c`, `OW_POISON_DAMAGE < GEN_5` | file-level guards removed, the call became a run-time `if` |
| Metronome move count (`src/battle_move_resolution.c`) | a ladder declaring one variable in every branch is declared once and assigned per branch (generated) |

### Stays Modern

| Place | Switch | Reason |
|---|---|---|
| `src/pokemon.c` | `P_LVL_UP_LEARNSETS` | chooses which learnset files are included at file level. Classic movesets are therefore not done (see Remaining) |
| `src/berry.c` | `OW_BERRY_*` | file-level tables and macros |
| `src/ow_abilities.c` | `OW_SYNCHRONIZE_NATURE` | file-level definitions |
| `src/battle_main.c` | `B_TRAINER_CLASS_POKE_BALLS` | static data |
| `src/pokemon_storage_system.c`, `src/map_name_popup.c`, `src/pokemon_sprite_visualizer.c` | `OW_PC_MOVE_ORDER`, `OW_POPUP_GENERATION`, `B_ENEMY_MON_SHADOW_STYLE` | file-level; interface or debug only |
| `src/fishing.c`, `src/item_use.c`, `src/battle_message.c`, `src/strings.c` | `I_FISHING_BITE_ODDS`, `I_EXP_SHARE_ITEM`, `B_OVERWORLD_SNOW`, `OW_POISON_DAMAGE` | file-level data or text |
| `include/constants/rtc.h`, `items.h`, `pokemon.h` | `OW_TIMES_OF_DAY`, `B_CONFUSE_BERRIES_HEAL`, `P_LEGENDARY_PERFECT_IVS` | headers: constants used in other constant contexts |
| `src/battle_anim_ice.c` | `B_UPDATED_MOVE_DATA` | animation only; the branch declares variables the converter will not rescope |
| `src/daycare.c`, `src/fake_rtc.c`, `src/fishing.c`, `src/rtc.c` | uses not compared with a `GEN_` constant | passed as a value or macro argument; not reviewed one by one |

The full list with line numbers is `upc_battle_mode_report.md`, written into the tree and kept in the CI artifact `battle-mode`.
Not in that list: `static inline` functions in headers and any direct `GetConfigInternal(CONFIG_X)` call keep Modern values;
neither was audited.

### Verified

- Unit tests, including host gcc compiles of converted code and of the item effect copies, run in both modes.
- CI: the pinned tree with both packs and Battle Mode builds (ROM 82.29% used, EWRAM 260,480 bytes, 99.37%).
- Emulator, for each choice: a new game shows the screen, it waits for input, the game reaches the overworld, `gUpcClassic`
  and the move table pointer match the choice. Screenshots of the screen were looked at once and the text fits.

### Not verified

- Saving and continuing: that the flag restores the mode was never run.
- Anything in a battle: damage, categories, abilities, items, or the AI in Classic mode. Only the move table pointer was read.
- Field poison in Classic.
- A real hack: `resolve` finding the screen in RC125 (it looks for BATTLE MODE, CLASSIC and MODERN in the game's text encoding),
  and Battle Mode applied after a full export. The ROMs were not available.
- Emerald mode with Battle Mode applied.

## Remaining

1. Run the full RC125 export, resolve and build locally, and compare battles in both modes with the original hack.
2. Save, reset and Continue in each mode.
3. Classic level-up learnsets: include the Gen III learnset file a second time and point the Classic species copy at it, after
   deciding how that combines with the hack's exported learnsets.
4. Check what the exporter writes into data guarded by switches: a value exported as a plain field is the same in both modes, so
   Classic is "Gen III settings on top of the export", not necessarily the hack's own Classic data.
5. Review the "stays Modern" rows that affect play (Synchronize nature, berries, Poke Balls by trainer class, egg cycles).

EWRAM is 99.37% full before any hack export; keep new RAM use small.

### Checked on the real hack (3 December, evening)

RC125 exported onto the pinned tree with both packs, `upc resolve` (which found the hack's Battle Mode screen by itself and applied
the rules to 8 tables), and `make firered`: builds, ROM 84.24%, EWRAM 99.36%. In the emulator (`tools/emu_battle_mode_choice.c`,
which presses the keys for each choice): choosing CLASSIC leaves the move table pointer on the Classic copy, choosing MODERN on the
Modern copy. Not yet run: a battle in either mode, and save then continue.

### Move categories in both modes (3 December, evening)

A temporary self-test in the converted RC125 build called `GetBattleMoveCategory` for eight moves in each mode and the results were read
from RAM in the emulator. Classic follows type, Modern follows the move: Bite and Crunch (dark) special in Classic and physical in
Modern; Shadow Ball (ghost), Gust (flying) and Sludge Bomb (poison) physical in Classic and special in Modern; Flamethrower and
Psychic special, Earthquake physical in both. All eight match Gen III and the latest generation respectively.

Move power reads the same in both modes for this hack: Flamethrower is 95 in both tables because the exporter writes the hack's own
values as plain fields (open item 4). So Classic currently means "Gen III rules in code, the hack's data in the tables".
The self-test is not kept in the tree. Save then continue was checked earlier; a real battle is below.

### Save and Continue (3 December, evening)

Run with the scripted harness (`tools/emu_script.c`: key script, screenshots, soft reset, RAM dump) on the converted RC125 build:
choose CLASSIC, walk to the bedroom, save from the start menu, soft reset, Continue: the move table pointer is on the Classic copy.
The same with MODERN gives the Modern copy. The Classic result is the meaningful one, because a reset boots on Modern. The saved
games were made and read within one emulator session on a fresh save; no older save was tried.

### How the original hack stores and uses the choice (read from its code)

The hack keeps the choice in a small structure at 0x0203FBE8 (a marker word, then the choice byte at +4) until it can write it to a
game variable (the variable is set to a marker value with the choice in the low bit). One function (around 0xFD1000) returns the mode:
it uses the RAM structure when the marker matches and the variable otherwise. The code that reads the mode lives in the hack's
battle patches. So the hack implements MODERN as code patches plus data in ROM, not as the expansion's generation switches.

What this means for the port: our Classic and Modern come from the expansion's rules (Gen III versus latest), which is what the
screen's text promises, but the hack's own Modern data (for example its stats and movesets) has not been extracted. The exporter writes
the hack's values into the tables, so both modes carry the hack's data, and Flamethrower reads 95 in both. Finding the hack's alternate
Modern tables, if it keeps them in ROM, is a separate piece of work and is listed under Remaining.


## A real battle in both modes

`tools/battle_test_patch.py` (test only, never part of a conversion) makes SELECT start a wild battle in the chosen mode: the player gets a level 12 Charmander and meets a level 8 Pidgey. `tools/emu_script.c` drives it with `tools/emu_battle.keys` (new game, save, soft reset, Continue, SELECT, then A presses). Both ROMs were built from the same converted tree.

Result: in Classic and in Modern the battle starts, the intro and send-out play, the FIGHT menu lists Scratch, Growl and Ember with PP and type, moves resolve, HP bars drop, the opponent uses Tackle and Sand Attack, accuracy drops show their messages, and the turn loop returns to the command menu. No crash or garbled text in either mode. Screenshots: `docs/img/battle_classic.png` and `docs/img/battle_modern.png`.

One thing that looks like a bug and is not: in one run the Charmander "began to nap" instead of attacking. That is the disobedience check for a gifted level 12 Pokémon with no badges, which happens in both modes (the random numbers differ between the two runs).

This is a smoke test of one battle each. It does not compare damage numbers, and it does not yet reach the cases where the modes differ (critical hits, abilities, held items, switch rules), so the data and rule differences are still verified by the unit tests and the data diff, not by play.
