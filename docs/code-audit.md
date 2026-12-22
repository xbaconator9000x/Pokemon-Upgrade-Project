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

Carried by a resolver (re-implemented): whiteout respawn point from variables 0x405A to 0x405C, Light Ball doubles Attack, the Pikachu/Charmeleon/Primeape obedience helper, the new game scene, ghost battle (`StartMarowakBattle`, plus the variable 0x7020 hook), wild levels that follow the party, 16-bit sprite ids.

Covered by the expansion already: the day/night tint (the hack reads the cartridge clock and tints the palette transfer), running indoors, long and short grass behaviours, the physical/special split (the hack's per-move category byte matches the expansion's category for all 354 moves, checked).

Read, not needed: the box skipping (boxes 2, 3 and 6). The hack keeps its extra variables past the end of SaveBlock1, which is where the PC boxes sit, so those boxes hold variables and a Pokemon stored there would overwrite them. That is the Bad Egg problem. The port stores the variables in SaveBlock3 instead, so the skip is opt-in (`--keep ASH_BOX_SKIP`). Importing an original Ash Gray save would need those variables moved out of the boxes; there is no importer yet.

Read, no effect: the trainer front picture variables (never set for a male player), the ROM header version, jump table pointer moves in `SetMonData` and `SetBoxMonData`, the Safari step counters.

Still not decoded (20): `GetInteractedLinkPlayerScript` and `CheckForTrainersWantingBattle` (trainer sight and the config set up by specials 82 to 89), `GetUnownLetterByPersonalityLoByte` (Unown region code), `InitRegionMapWithExitCB`, `StartDodrioBerryPicking`, `UpdateTilesetAnimations`, the four `FreeRestoreBattleData` hooks, `BufferStringBattle`, `SetControllerToSafari`, `CB2_EndSafariBattle`, `SetPokemonSummaryScreenMode`, `ProcessSpriteCopyRequests`, `SetSpriteMatrixAnchor`, `InitKeys`, `InitSpin`, `GetObjectEventIdByXY`, `Unref_RemoveAllObjectEventsExceptPlayer`, `FldEff_PokeballTrail`, `SpawnObjectEventsOnReturnToField`, `RemoveObjectEventByLocalIdAndMap`. Several of these are probably layout shifts or small hooks, but none has been read to the end.

## Ash Gray config struct (specials 78 to 89)

Specials 81 to 89 write a small config struct at EWRAM 0x0203F480. I traced
the consumers. They are hooks inside the Pokémon data accessors, not trainer
sight code:

| Flag | Set by | Effect |
| --- | --- | --- |
| 0x80 | special 81 | The next personality value written is nudged so the Pokémon is shiny (used for scripted one-off encounters such as the Icefall Cave Onix). |
| 0x40 / 0x04 | specials 82, 84 | The ability-number read returns a script-chosen value (byte 1), for a count of reads (byte 2) or until cleared. |
| 0x20 | special 86 | Scripted wild-encounter override (species/level source, count). Consumers sit in the Unown/encounter hooks. |
| 0x10 | special 88 | Encounter table override with a value cap. |

These only change a handful of scripted story scenes (Kindle Road Snorlax,
Viridian Forest swarm, Route 2 house). The port currently turns the specials
into no-ops, and the scenes still play, with the normal Pokémon. They are
reviewed, not ported. Flag 0x20 and 0x10 semantics are the least certain
(read from disassembly only, not confirmed in play).
