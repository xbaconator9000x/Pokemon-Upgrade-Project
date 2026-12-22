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

## Ash Gray scripting extensions (specials 78 to 89, key and script hooks)

I read all the machine code the hack adds for these. The earlier table in this
section was partly wrong; this is what the code does.

- **Config at 0x0203F480** (specials 81 to 89). Special 81 sets a flag that
  nudges the next personality written to a shiny one. Specials 82 to 85 make the
  ability-number read return a script value for a count of reads. Specials 86
  and 87 set or clear a scripted wild override and an interaction-script
  override, but they only act when VAR_0x8007 is 1 and every script that calls
  them passes 0, so in practice they only reset. Special 88/89 set a similar
  encounter override.
- **Key hooks at 0x0203F4EC** (in `InitKeys`): scripts can block chosen
  buttons for some presses, hold buttons down, or make a button press run a
  script. Used by cutscenes only.
- **Specials the port now maps**: 99 and 100 (read and write a party Pokémon's
  status condition, slot 15 = whole party) are carried as `UpcAshGetStatus` and
  `UpcAshSetStatus`. Special 129 only stores the RNG seed and nothing reads it
  back, so it stays a no-op.
- **Not ported (documented limits)**: player back sprite outfits chosen by
  VAR 0x4062, and data-driven tileset animations (a record table per tileset,
  where the expansion keeps its own animation callbacks).

The audit now has no routine left in "review": each is handled, carried,
or recorded above with the reason. The interpretations of the config flags
come from disassembly only and are not confirmed in play.
