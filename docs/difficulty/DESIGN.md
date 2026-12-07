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
- Still to find out: how the hack stores them (a second trainer table, flags, or script checks), so the export can carry them.

## Not yet done

Nothing here is built. The expansion options named above exist in the converted tree; I have not run any of them yet.
