# Difficulty pack: design (draft)

Goal: let any converted hack offer a difficulty choice at the start of a game, the way the Battle Mode pack offers Classic or
Modern. Jessie & James is the first user.

## What the expansion already has

Checked on the converted tree (`include/config/` and `src/`):

| Need | Already there | Where |
|---|---|---|
| Level cap | `B_LEVEL_CAP_TYPE` (none, flag list, or an event variable), `B_LEVEL_CAP_VARIABLE`, `B_LEVEL_CAP_EXP_UP` | `include/config/caps.h` |
| Trainer versions by difficulty | `B_VAR_DIFFICULTY`: a variable that picks which difficulty copy of a trainer loads | `include/config/battle.h` |
| A start-of-game menu to add a row to | the Battle Mode menu | `upc/battle_menu.py` |

So most of the pack is wiring, not new engine code.

## Proposed modes (default, easy to change)

Level caps are a separate option, off in every mode. Jessie & James Hard mode has no cap on purpose, and a cap is only
something a hack author turns on.

| Mode | Trainers | Battle items |
|---|---|---|
| Normal | as the hack ships | allowed |
| Hard | smarter AI, and the difficulty copy of each trainer if the hack has one | trainers only |

More modes can be added the same way. The player picks once at new game and it is stored in a game variable.

Optional level cap: if a hack author wants one, `--difficulty-caps FILE` supplies a cap per badge count and the pack sets
`B_LEVEL_CAP_TYPE` to the variable type. Without that option no cap is built in.

## Steps

1. Add a Difficulty row to the new game menu, next to Battle Mode. Stores to a free event variable.
2. Only when a cap table is supplied: set `B_LEVEL_CAP_TYPE` to the variable type and point `B_LEVEL_CAP_VARIABLE` at a variable the pack updates from badge count.
3. Set `B_VAR_DIFFICULTY` to the same variable and, where the hack has no difficulty copies of its trainers, leave them alone.
4. Smarter AI for Hard and Expert: set the trainer AI flags at battle start from the mode.
5. Options on `upc export`: `--difficulty` to add it, and optionally `--difficulty-caps FILE` for a cap table.
6. Tests, then a forced battle check at each mode.

## Decided

- No mode locks the battle style: Shift or Set stays the player's choice.
- Jessie & James has harder trainer versions already, so Hard uses them through `B_VAR_DIFFICULTY`.
- How Jessie & James stores Hard mode (found in the patch pack, QoL patch 4 on the Spanish ROM): two complete trainer tables of 743
  entries, at 0xEE8000 and 0xF34000, next to the original at 0x23EAC8. Their party data sits at 0xED7000 and 0xF3C000. In both,
  736 trainers have party type 3 (custom moves and a held item), against 19 in the original; the battle items and AI flags
  differ (AI flags 0x0407 against 0x0001). The tables are Hard for Classic (0xF34000) and Hard
  for Modern (0xEE8000), confirmed by the pack's own notes (`pack/hard/README.md`).
- The pack also ships a machine readable roster, `pack/hard/roster/hard_teams.csv`: one row per Pokemon with trainer id, AI flags,
  battle items, level, species, held item, four moves, nature, IVs and EVs, for both modes.
- Hard AI is deliberately light: a small Radical Red style intelligence with as few custom scripts as possible (smart swapping and
  the main setup, Spikes, Destiny Bond and priority rules). It has been tested in the game. All Hard trainers get flags 0x407,
  bosses 0x70F. Bits 0 to 8 are standard FireRed AI flags; bits 9 and 10 call the custom scripts.
- The expansion already has a much fuller AI, so most of this should become flags instead of scripts: the standard trio
  (`AI_FLAG_CHECK_BAD_MOVE`, `TRY_TO_FAINT`, `CHECK_VIABILITY`), `AI_FLAG_SMART_SWITCHING` and `SMART_MON_CHOICES` for the
  swapping, and for bosses `FORCE_SETUP_FIRST_TURN` and `HP_AWARE`. Whether that matches the tested behaviour closely enough
  is to be checked in battle; any rule the flags do not cover is written against the expansion's AI.

## Status

Built and checked on a Jessie & James port (Classic and Modern rule sets in the roster; Modern used by default).

- `upc port ROM OUT --hard-roster hard_teams.csv` writes a `Difficulty: Hard` block next to each normal trainer (level, species, held item, four moves, nature, IVs, EVs, battle items, AI flags). Trainers the expansion's FRLG list does not have (119 in this roster, the same ones the normal export skips) are left out.
- A Difficulty screen (NORMAL / HARD) follows Battle Mode, or comes first when the hack has no Battle Mode screen. The choice goes to `B_VAR_DIFFICULTY`, a free variable, after `NewGameInitData` clears the variables. `--difficulty normal|hard` fixes it and skips the screen.
- No level caps in either mode.
- Checked in a forced battle against the same trainer: Normal shows the level 15 party, Hard the level 17 party with held items. The screens were reached by pressing buttons in the emulator and the game starts after them.
- The saved choice and the Hard AI were checked in the emulator; see the next section.
- Also fixed for hacks that add many maps: the generated map group count table is now 16 bit, because a group of 266 maps overflowed it.

## Hard AI and save check (8 December 2026)

Setup: clean FireRed v1.0 ported with `--hard-roster` (the Jessie & James Modern teams), release build, forced battles with
`tools/force_battle_patch.py --trainer ... --difficulty ... --player ...`. To separate the AI from the teams, the test tree
also had a control copy of some trainers: the Hard team with the Normal AI flags. The control is a test edit only.

| Behaviour | Seen on Hard | Same team, Normal AI flags |
|---|---|---|
| Set up | Lance's Gyarados used Dragon Dance four times | the same |
| Status moves | Surge's Electrode used Toxic; the rival's Pidgeotto used Sand Attack | the same |
| Trainer items | X Attack and X Special on the first turn | the same |
| Switching | withdrew a Raticate that could not hit Gengar and sent in Kadabra | the same |
| Priority | used Quick Attack to finish a faster, hurt Electrode | the same |

![Set up and status moves](shots/setup_and_status.png)

![Switching and priority](shots/switch_and_priority.png)

What this means: Hard does play differently from Normal, but in these battles the difference came from the Hard teams, moves,
levels and items. The extra flags (Smart Switching, Force Setup First Turn, HP Aware, Powerful Status) changed nothing
visible. The switching and priority tests were built so that there was one obvious answer, and the standard three flags
already find it. Not shown either way: a switch only Smart Switching would make, Spikes, Destiny Bond, and a boss using a set
up move on turn one when it could also finish the target. These are a handful of short battles, not a measurement.

Saved choice: picked HARD on the Difficulty screen, saved in the bedroom, reset and chose Continue. The variable read 2. The
same run with NORMAL read 1.

![The Difficulty screen after the Oak speech](shots/screen_after_oak.png)

### Bugs found and fixed

- **The choice could be lost.** It was stored in 0x4083, which Emerald calls unused but FireRed uses for the Lost Cave room 10
  scene. That script sets it to 1, which is Normal. The pack now picks a variable by number, checking every name and every use
  in scripts (0x4091 on a clean port). A tree converted earlier moves to the new variable when `resolve` is run again. A save
  made with the older build reads as Normal after rebuilding.
- **No Difficulty screen with the normal intro.** The screen was only hooked in for hacks that skip the Oak speech, so other
  games could never choose Hard. It now follows the speech. `upc port` also reports a failed difficulty hook instead of
  staying quiet.
- **Level 0 Brock.** Trainer 414 in the Jessie & James roster is two empty rows (level 0, species "??????????"), which became
  two level 0 Rattata on Hard. Empty rows are now skipped, so Hard uses the normal Brock. Worth checking whether the roster
  should have a real Hard team for him.
- **Prefer Baton Pass was dropped.** Roster bit 6 (flags 0x74F) is now carried over.

Still open: one held item in the roster (internal id 100) has no match in the expansion and is left off.

## Generated Hard mode (phase 1)

For a hack with no Hard roster, `upc port ROM OUT --hard-generate` (or `upc export ... --hard-generate`) writes a `Difficulty: Hard` copy of every trainer from rules in `upc/hard_generate.py`:

- levels up 12 percent (15 for bosses), at least one level; no level caps
- IVs by level tier, bosses at the maximum
- held items by level (berries, then Sitrus; bosses Leftovers, Lum and similar), never the same item twice in a team; items the hack already gave are kept
- battle items by level, from Potion up to Full Restore, plus Full Heal and an X item
- AI: Check Bad Move, Try To Faint, Check Viability, Smart Switching; bosses add Force Setup First Turn, HP Aware and Powerful Status

The Difficulty screen is added the same way as with a roster. Moves are left as the hack has them. Still to port from the Jessie & James generator: rule-based movesets (coverage against walls, set-up, recovery and status moves), natures and EVs, and hand-built boss teams. Those need species data (stats, types, learnsets) from the expansion tree. A hack that ships its own Hard roster should use `--hard-roster`, which wins when both are given.
