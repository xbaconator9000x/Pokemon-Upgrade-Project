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

Read one by one, 26 are now carried or covered, 19 are data only and 20 are still not carried. Details: `docs/audit_ashgray.md`.

Carried by a resolver (re-implemented): whiteout respawn point from variables 0x405A to 0x405C, Light Ball doubles Attack, boxes 2, 3 and 6 skipped when stepping through boxes or choosing one automatically, the Pikachu/Charmeleon/Primeape obedience helper, the new game scene, ghost battle (`StartMarowakBattle`, plus the variable 0x7020 hook), wild levels that follow the party, 16-bit sprite ids.

Covered by the expansion already: the day/night tint (the hack reads the cartridge clock and tints the palette transfer), running indoors, long and short grass behaviours, the physical/special split (the hack's per-move category byte matches the expansion's category for all 354 moves, checked).

Read, no effect: the trainer front picture variables (never set for a male player), the ROM header version, jump table pointer moves in `SetMonData` and `SetBoxMonData`, the Safari step counters.

Still not decoded (20): `GetInteractedLinkPlayerScript` and `CheckForTrainersWantingBattle` (trainer sight and the config set up by specials 82 to 89), `GetUnownLetterByPersonalityLoByte` (Unown region code), `InitRegionMapWithExitCB`, `StartDodrioBerryPicking`, `UpdateTilesetAnimations`, the four `FreeRestoreBattleData` hooks, `BufferStringBattle`, `SetControllerToSafari`, `CB2_EndSafariBattle`, `SetPokemonSummaryScreenMode`, `ProcessSpriteCopyRequests`, `SetSpriteMatrixAnchor`, `InitKeys`, `InitSpin`, `GetObjectEventIdByXY`, `Unref_RemoveAllObjectEventsExceptPlayer`, `FldEff_PokeballTrail`, `SpawnObjectEventsOnReturnToField`, `RemoveObjectEventByLocalIdAndMap`. Several of these are probably layout shifts or small hooks, but none has been read to the end.
