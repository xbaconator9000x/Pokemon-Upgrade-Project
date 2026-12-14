# Next steps (written 9 December 2026, not yet run)

## Root cause of the failed hook test

My test builds of the Unbound port used `make RELEASE=1`. That builds the expansion in Emerald mode
(`pokeemerald-release.gba`, `IS_FRLG` 0), so a new game warps to Emerald's `InsideOfTruck` (the moving
boxes) and never reaches the map I put the test script in. The tool itself builds with `make firered`,
so this was a test mistake, not a tool bug. It also means the "Unbound boots past the opening" check
earlier on 9 December was an Emerald-mode build and needs redoing.

## 1. Test the trainer-from-variable hook: PASSED (2026-12-11)

Unbound port, FireRed mode, test in PalletTown_PlayersHouse_2F_Frlg OnFrame0 (`givemon SPECIES_MEWTWO, 100`, then
`setvar VAR_0x8007, TRAINER_LEADER_BROCK`, `special UpcTrainerFromVar`, `trainerbattle_no_intro TRAINER_NONE, ...`). The
battle loads trainer 314's party (in this expansion table that is "Jax": Salamence Lv68 and Hitmontop Lv66 lead, a doubles
battle). Two lessons from the earlier runs: the test needs the player to have a Pokémon (with an empty party the player's
box shows Lv0 and the opponent's Pokémon appear to be "sent out" by the player), and the test must write the trainer id
itself into VAR_0x8007 (the translator does this; the earlier test copied it through another variable).

Original plan:

1. Free disk: `rm -rf /tmp/ub/build/emerald* /tmp/ub/pokeemerald-release.* /tmp/shots/out* /tmp/shots/e* /tmp/rr`
   (all my own scratch).
2. Fresh tree: `rm -rf /tmp/ub && python -m upc port --no-build --native-results docs/examples/unbound_native_results.json /home/claude/rom/unbound.gba /tmp/ub`
3. In FRLG mode a new game starts in `MAP_PALLET_TOWN_PLAYERS_HOUSE_2F` (`WarpToTruck` in `src/new_game.c`).
   Put the test at the top of `PalletTown_PlayersHouse_2F_EventScript_MapScript_OnFrame0` in
   `data/maps/PalletTown_PlayersHouse_2F_Frlg/scripts.inc` (it runs while var `0x5011` is 0):
   ```
   	setvar VAR_0x8000, TRAINER_LEADER_BROCK
   	setvar VAR_0x8007, VAR_0x8000
   	special UpcTrainerFromVar
   	trainerbattle_no_intro TRAINER_NONE, UpcTestDefeat
   	end
   UpcTestDefeat::
   	.string "Variable trainer works.$"
   UpcOrig_OnFrame0::
   ```
   If `0x5011` is not 0 at that point, use an `ON_TRANSITION` script or `force_battle_patch.py` instead.
4. Build: `cd /tmp/ub && make firered -j4 RELEASE=1` (about 8 minutes). Output is `pokefirered-release.gba`.
5. Boot: `tools/harness/boot16 /tmp/ub/pokefirered-release.gba OUT /tmp/shots/ub2.keys d.bin`
   (mash A to about frame 13000, screenshots every 1500 frames).
6. Pass if the battle shows Brock's party (Geodude, Onix). If it shows no battle or a blank trainer, check
   that `gUpcTrainerVar` is set (the special ran) and that the hook in `ConfigureTrainerBattle` comes after
   `TrainerBattleLoadArgs`.
7. Also take screenshots of the normal opening (without the test) to redo the "boots past the opening" check.

## 2. checkpartymove with move 568: DONE (2026-12-11)

Move ids past FireRed's 355-move table are now matched by the hack's name (`_hack_move` in `upc/export_scripts.py`):
568 is "EerieImpulse", which becomes `MOVE_EERIE_IMPULSE`. The Unbound port translates 2 `checkpartymove` commands
now; one remains, `0xF53F` (data read as a command), which is left as an issue.

Old plan:

Move ids past FireRed's table come from the hack's own move list. Read the hack's move names
(`firered.read_moves` / move name table) and match them to `MOVE_` constants by name, like
`species_names.py` does for species. Then `checkpartymove` uses the matched constant. The second
`checkpartymove` issue looks like data read as a command: confirm it is unreachable and leave it.

## 3. Special 82 (14 issues): part of the battle facility, left

Special 82 (and 83, 85, 87, 103, 109, 113, 115) belong to Unbound's Trainer Tower / facility code, like trainers 919
to 921. See docs/limits.md. Done instead (December 2026): specials are named from the ROM's own table; 37, 63, 154,
177, 209 to 211 and 225 are translated; speaker name boxes, the hidecoinsbox fix and save storage for the hack's own
variables and flags. Next: test saving and loading in the Unbound port; read the next native routines (0x09EBBE59,
85 calls; 0x09ECA1A3, 60; 0x09ED1245, 34).

Old notes:

The routine is at `0x089E7D89`. It reads `gSpecialVar_0x8004`, calls `0x089E92D4`, then indexes a 20-byte
table (`ldrb [table + n*20 + 4]`). Disassemble the full function and the callee with `/tmp/dis.py`
(pass the length in decimal), name what the table holds, and translate it to a small C helper in
`HELPERS` (`upc/export_scripts.py`) if it is self-contained. If it depends on Unbound save data, document it.

## Not worth doing now

Trainers 919 to 921 are a generated battle facility (see `docs/limits.md`). Porting them needs a new
feature in the expansion, not a translation fix.

## Found during the Battle Tower work (December 2026), not fixed

- **The move Metronome can freeze a battle in the Unbound port.** Tried for the Metronome Battle Rooms (every Pokemon
  given only Metronome): the player's Metronome worked, but twice the game stopped while printing the opponent's
  "Waggling a finger let it use ..." (after Discharge once, and before the move once). The text stops mid-word, so the
  game is stuck in a loop, not waiting. Not seen with other moves. Look at `GetMetronomeMove` /
  `RandomUniformExcept` with the hack's exported move table (a move whose effect makes every pick invalid, or a called
  move's script that never ends). Until then the Metronome rooms run as ordinary battles.
- **Multi battles** (Unbound's style 2 and up, trainer 920 as partner) run as singles against one generated trainer.
- **Battle Points** are not awarded.

