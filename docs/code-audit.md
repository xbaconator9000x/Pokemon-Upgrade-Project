# Code audit

`upc audit ROM --base VANILLA --map pokefirered.map [--markdown FILE]` lists every routine the hack changed against the
vanilla build and says whether the port carries it. `upc port` and `upc upgrade` run it and write `audit.md` into the
reports folder, so a port never drops hack code without saying so.

- **carried**: only data pointers or constants changed. The data exporters carry these.
- **handled**: a resolver re-implements the change (see `HANDLED` in `upc/audit.py`).
- **not carried**: the port runs the expansion's own version. Someone has to read the diff
  (`upc codediff ... --disasm NAME`) and write the change in C, then add a resolver and a `HANDLED` entry.

Hook lists name the nearest symbol before the hook address, so a hook may be reported against a neighbouring function.

## Ash Gray (v1.0 bugfix build), 65 changed routines

19 carried, 4 handled, 42 not carried. Full list: `docs/audit_ashgray.md`. Triage of the ones that change gameplay:

| Routine | What the hack does | Carried? |
|---|---|---|
| `SetWhiteoutRespawnWarpAndHealerNpc` | whiteout destination read from game variables | no |
| `PlayerGenderToFrontTrainerPicId` | trainer card/front pic chosen by variable plus gender | no |
| `CalculateBaseDamage` | damage formula takes an extra argument, calls new code | no |
| `GetMoveTarget` (hook at 0x89CCB0) | obedience helper | yes, `resolve_ash_obedience` |
| `StartNewGameScene` | custom new game | yes |
| `MetatileBehavior_Is*Grass` | grass tile behaviour ids | no |
| `UpdateTilesetAnimations`, `DisableWildEncounters`, `IsRunningDisallowed`, `IsDestinationBoxFull` | small tweaks | no |

Many other entries are layout shifts or hooks that sit in data the exporters already carry. Each still needs a human read.
