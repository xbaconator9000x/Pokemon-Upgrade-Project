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

| Mode | Level cap | Trainers | Battle items |
|---|---|---|---|
| Normal | off | as the hack ships | allowed |
| Hard | by badges | as the hack ships, plus smarter AI | allowed |
| Expert | by badges (tighter) | difficulty copy of each trainer if the hack has one, smarter AI | trainers only |

The player picks once at new game and it is stored in a game variable. A level cap table is a list of caps per badge count, supplied
by the hack author (a default table is generated from the hack's gym leaders' top levels when the hack has no table).

## Steps

1. Add a Difficulty row to the new game menu, next to Battle Mode. Stores to a free event variable.
2. Set `B_LEVEL_CAP_TYPE` to the variable type and point `B_LEVEL_CAP_VARIABLE` at a variable the pack updates from badge count and mode.
3. Set `B_VAR_DIFFICULTY` to the same variable and, where the hack has no difficulty copies of its trainers, leave them alone.
4. Smarter AI for Hard and Expert: set the trainer AI flags at battle start from the mode.
5. Options on `upc export`: `--difficulty` to add it, `--difficulty-caps FILE` for a hack's own cap table.
6. Tests, then a forced battle check at each mode with a trainer above the cap.

## Open questions for the hack author

- Should the cap follow badges or story flags?
- Is there a mode that should lock the player into Set battle style?
- Are there trainers that already have harder versions to use?

## Not yet done

Nothing here is built. The expansion options named above exist in the converted tree; I have not run any of them yet.
