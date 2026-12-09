# Known gaps

What does not work or does not come across, as far as I know on 6 December 2026. `upc doctor` and the export report tell
you which of these your ROM runs into.

## The hack ports

Odyssey 4.1.1, Ash Gray 4.5.3, Rocket Edition and Unbound 2.1.1 build and boot; `docs/matrix.md` has the latest run of each, with screenshots. None has been played through. The boot
check is mGBA pressing buttons automatically for about four minutes of game time, and this is what it ran into:

- Unbound: the new game intro now runs through to the overworld (8 December 2026; it used to stop on the intro background).
  The room it lands in is small with black around it, and I have not walked around it or checked that it is the right place.
  See also "Variables and flags past the end of the save" below.
- Rocket Edition: the developer build (`make firered`) stops in the hideout briefing on the expansion's blue error screen
  (`scrcmd.c`, a movement applied to local id 1, an object the hack hides with a flag). The old engine ignored that. A
  `RELEASE=1` build runs the whole scene, so build that to play. Other hacks can hit the same screen; Start continues it.
- Odyssey and Ash Gray: runs that also pressed Start ended on the first Help System screen, which further presses did not
  leave. I have not checked whether this happens when a person plays.
- Sound has not been listened to. Cries and music are checked only by building and booting.

## Code

- What real hacks change that is not carried, ranked, is in [docs/gaps.md](docs/gaps.md). Carried: type chart, type names, shiny odds (only when the hack changes just the comparison constant) and enemy sprite elevation. Not carried: experience tables, Pokedex order tables, item effects, the screens the expansion draws with its own art (summary screen, bag, shop).

- Custom code is not carried: battle mechanics, engine features, inserted routines. This is most of what CFRU style hacks
  add. `upc codediff` helps find it; porting it is manual work.
- Scripts that call custom or unmatched specials do nothing at that point, and are listed in the report.

## Species, moves, items and abilities

- Matching is by name. Anything the expansion has no namesake for is reported. In trainer parties an unknown species
  becomes Rattata, and unknown moves and items are left out.
- Hacks that give forms the base species' name get only the first of them. Mega, Gigantamax and Primal forms are never
  matched.
- A hack that renames something to a different thing's name will be matched to that other thing.
- Species added past FireRed's 412 bring stats, learnsets, evolutions and cries, but not pictures, names or Pokedex text.
- TM, HM and tutor compatibility is not read for hacks with more species than FireRed.
- Moves and items the expansion does not have are not created.
- A species with an evolution that cannot be translated keeps all of the expansion's evolutions (expanded hacks).
- Item effects (healing amounts, boosts), hold effects, field and battle use and pockets, and the expansion's newer move fields (category, contest data,
  animations) are not carried.
- Trainers added past FireRed's 743 slots are not carried.

## Title screen and graphics

- Title pieces are all or nothing, so a hack picture that is a different size and cannot be repacked leaves that part of
  the title as the expansion's. Rocket Edition, Unbound and Odyssey keep the expansion's title art apart from the
  background palette (and Odyssey's flames). Ash Gray carries its logo and title Pokemon, but not its copyright and press
  start sheet.
- Species animations, trainer back animations and overworld sprite animations are not carried. Trainer back pictures are (a picture with another frame count is left alone). Tileset animations are not
  exported for new tilesets.
- Interface art that `resolve` cannot find or match is left alone; see `skipped` and `not_located` in `resolve.json`.
- Town Map section positions and sizes, the dungeon layer and the map graphics are not carried.

## Sound

- Cries are carried only for hacks whose cry numbering is retail FireRed's or Unbound's. Odyssey's is neither.
- Cries are all or nothing against the 32 MB limit. Species that share one expansion cry get only one of the hack's.
- The ROM size check is an estimate made before the build. On the four ports it came out 0.25 to 0.55 MB high, so it can
  leave cries out that would just have fitted. A tree much unlike the pinned expansion with both packs will throw it off.
  Unbound passes it with only about 34 KB to spare.
- If maps and music alone are too big, the export warns but does not trim anything.
- Sound effects and sound driver changes are not carried.

## Games and revisions

- Only FireRed and LeafGreen can be exported. On Ruby, Sapphire and Emerald, `upc doctor` only reads the main tables.
  Emerald based hacks (Polished TRE, Monomyth) do not port.
- Real hacks tested so far are built on FireRed 1.0, plus the Jessie & James work. LeafGreen and FireRed 1.1 are covered by
  clean ROMs and synthetic hacks.

## Project

- There is no licence file yet.
- CI does not build any real hack.

## ROM size

The expansion links nine generations of Pokemon, about 10 MB of sprites, icons and cries that a FireRed or LeafGreen hack
mostly does not have. On export the tool switches off every species family none of whose members the hack has (found by the
names in the hack's species table), so a hack that stays in the first three generations leaves about 16 MB free. Unbound,
which keeps 435 of the 538 families, built at 29.9 MB with all its own cries. Use `--keep-all-species` to opt out.

`upc sizes <pokefirered.map> --base <other map>` shows where the bytes of a built ROM went, by kind. Two smaller options are
off by default because they free little: `--prune-sound` (songs, voicegroups and samples nothing uses; about 88 KB on Unbound,
whose 5 MB of added music is its own song data) and `--prune-hoenn` (stubs the Hoenn maps the hack never enters; about
130 KB). `--no-cries` keeps the expansion's cries if a ROM is close to the limit.

## Choosing which species to keep

By default the families your game has no member of are switched off to save space. To keep more:

- `--include-gens 4,5` (also `4-9` or `all`) keeps whole generations.
- `--include-forms regional,mega,gmax,tera` keeps every family that has those forms.
- `--include-species Perrserker,Lucario` keeps the family of each named species.
- `--keep-all-species` keeps everything (may not fit in 32 MB).

These work on `upc export` and `upc port`. Each kept species costs about 9 to 10 KB.

## Machine code inside a hack

Some hacks run their own machine code from scripts (`callnative`), for example Unbound's opening, its message boxes and many other scenes. The port does not carry that code, so the call would point at nothing in the new ROM. The tool turns each such call into a `nop`, drops the `waitstate` that followed it, and counts it in the script report. If the hack's start map depends on such calls, the new game starts where the base game does instead of in the hack's custom intro. Scenes that rely on this code will run without their effects and need to be rebuilt as ordinary scripts.

In Unbound, 462 different native routines are called about 3,800 times. One of them (about half of all calls) sizes the text box to fit the message it is about to show, so dropping it costs nothing: the text still shows in the normal box. The rest need a look one by one. The ones that matter most are those followed by a test of the script result, because the native code decided which way the script went and the port now always takes the same branch.

A native routine that only sets the script result to a fixed number is translated into `setvar VAR_RESULT, N` (found by reading the Thumb code). In Unbound that covers 48 calls. A few routines only ask something the expansion can answer itself, and those become the matching script commands (matched instruction for instruction): is a species caught, does the party have Pokerus, and does the party have two usable Pokemon for a double battle. In Unbound that covers 29 calls. The caught check is only translated when the species number before it has a match (all 14 do, now that scripts follow the hack's own species numbering, matched by name). Everything else stays a no-op until it is looked at by hand.

Each export writes `native_calls_export.json`: every native routine the scripts call, with how many calls and how many of them feed a branch, biggest first. To settle one by hand, pass `--native-results FILE` with a JSON object of address to the number the routine should leave in `VAR_RESULT` (for example `{"0x09EC7B69": 0}`). Those calls become `setvar VAR_RESULT, N` and the script goes the way you chose.

Worked example, Unbound: `0x09EC7B69` (62 calls) turned out to be the check behind the daily gift givers, such as the Cerulean Cave scientist and the Celadon Raid Den lady. The scripts give the gift when it leaves 0 and tell the player to come back later for anything else, so `docs/examples/unbound_native_results.json` sets it to 0. In the port each of those NPCs will give their gift once, because the hack's real-time clock code that resets the daily flag is not carried. The routines that pick the gift item are translated as well (see below). `0x09ECAB6D`, which an earlier version of this page called a yes/no menu, is in fact the two usable Pokemon check for double battles and is translated as such.

`0x09EC7B1D` (5 calls) is Unbound's birthday check (Mom and the birthday survey in the Viridian school). It leaves 1 on the player's birthday and 0xFFFF when it has no usable date, which is the case in the port, so the example sets 65535.

No other branch routine in Unbound returns a fixed answer. The rest read the party, bag, flags, clock or the hack's own menus, so a single number would force one branch whatever the player has done. Apart from those below, they stay as no-ops until each is translated or rebuilt.

### Routines replaced by reading their code (December 2026)

All are matched instruction for instruction (`upc/native.py`), so different code at the same address is left alone.

- **Gift pickers** (14 routines, such as `0x09EC9249` and `0x09EC91BD`). Each passes its own list of items to one shared routine. If the bag has room for none of them it leaves 0 in `VAR_RESULT` and the first item in `VAR_0x8000`. Otherwise it draws at random until it gets one there is room for, and leaves that item in `VAR_0x8000`, 1 in `VAR_0x8001` and 1 in `VAR_RESULT`. Repeats in a list make an item more likely. The port writes the same thing as a script with `checkitemspace` and `random`.
- **Intro character select** (`0x09EBE42D`). `VAR_0x8000` holds the button just pressed and `VAR_0x8001` which of three choices is being edited. Left and right step the choice (wrapping, with a sound) and leave 2, A leaves 1 (next), B leaves 0 (back). The choices change the player pictures drawn by other routines in the same scene, and those pictures are not carried, so a menu would change nothing on screen. The port leaves 1, which confirms the default and cannot loop. A working select needs the hack's player sprites exported first.
- **Trainer pickers.** Before many gym and rival battles a routine puts the trainer number in a variable, chosen by Unbound's difficulty setting (variable 0x50DF). The port battles the trainer for setting 0. A picker that reads story progress (`0x09ECE581`, which reads 0x50AE and 0x5012) is left alone, and its 14 battles are still reported.
- **Money commands.** `addmoney`, `removemoney`, `checkmoney` and `showmoneybox` end in an "ignore" byte, and FireRed's `scrcmd.c` skips the whole command when it is non-zero. Unbound has 15 with a non-zero byte; the port now writes them as comments, because they do nothing.
- **Unbound's specials.** It fills slots FireRed leaves empty. Replaced by small C helpers: 62 (add to a variable, capped), 65 (divide, returning the remainder), 173 (time of day), 217 (hour), 218 (day of week) and 43 (A or B held). The clock ones use the expansion's clock. `GetPlayerXY` (143) becomes `getplayerxy`.

### Script issues left in Unbound (76, was 345)

| Count | What | Why it is left |
| --- | --- | --- |
| 37 | Trainers 919 to 921 | Past FireRed's 743 trainer slots, which are not carried. |
| 18 | Battles with the trainer in a variable | 14 follow the story progress picker; 4 have another source. |
| 37 | Specials | 14 are number 82, a long routine (party and move checks, calls into other routines) that needs its own reading. The rest are Unbound's own, one to three uses each, not read yet, and 4 are Battle Tower. |
| 2 | `checkpartymove` | No equivalent. |

### Variables and flags past the end of the save (not fixed)

Unbound adds its own saved variables (0x5000 and up) and many more flags. The port writes their numbers through unchanged, but the expansion's variables stop at 0x40FF and its flags at about 0x960. In the Unbound export there are about 2,400 uses of 216 such variables and 1,900 uses of 577 such flags. The expansion does not check the range, so these read and write other parts of the save data. Expect wrong story state or a damaged save. This needs its own storage in the save before the port can be played seriously.

**Trainers 919 to 921 (37 issues).** These are generated facility trainers, not fixed ones. Unbound's own party builder (`CreateNPCTrainerParty`, moved to `0x08BFC98`) still indexes the vanilla 743-entry table, so ids 919 to 921 have no row anywhere in the ROM. The scripts around them set Unbound variables `0x50D2` and `0x50D3` and call its specials `0x113` and `0x114` before the battle, and the ROM has a separate trainer picture table keyed by ids `0x391` to `0x39C` (at `0x19E00B8`). Together that is a battle facility: the team is built at run time from a pool. The expansion has no such facility, so these battles cannot be carried as plain trainer battles. Porting them means writing a facility for the expansion, which is a feature, not a translation. The battles whose trainer id is a variable (`0x8000` to `0x800F`) are carried: the script sets `VAR_0x8007` to the variable's number and calls the special `UpcTrainerFromVar`, and a two-line hook the export adds to `ConfigureTrainerBattle` in `battle_setup.c` reads that variable for the next battle. Unbound has 18 of these. The new helper and hook compile; they have not been run in a battle.
