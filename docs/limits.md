# Known gaps

What does not work or does not come across. Written on 6 December 2026, with later sections dated; corrected on 23 December 2026. `upc doctor` and the export report tell
you which of these your ROM runs into.

## The hack ports

Odyssey 4.1.1, Ash Gray 4.5.3 (as released, and with patrickfcarey's community bug-fix patch, which `matrix.py`
fetches and applies), Rocket Edition and Unbound 2.1.1 build and boot; `docs/matrix.md` has the latest run of each, with screenshots. None has been played through. The boot
check is mGBA pressing buttons automatically for about four minutes of game time, and this is what it ran into:

- Unbound: the new game intro now runs through to the overworld (8 December 2026; it used to stop on the intro background).
  The room it lands in is small with black around it, and I have not walked around it or checked that it is the right place.
  See also "Variables and flags past the end of the save" below.
- Rocket Edition: the developer build (`make firered`) stops in the hideout briefing on the expansion's blue error screen
  (`scrcmd.c`, a movement applied to local id 1, an object the hack hides with a flag). The old engine ignored that. A
  `RELEASE=1` build runs the whole scene, so build that to play. Other hacks can hit the same screen; Start continues it.
- Odyssey: a run that also pressed Start ended on the first Help System screen, which further presses did not leave. I
  have not checked whether this happens when a person plays. Ash Gray (the build with the helpers below) gets through
  Oak's speech and the player's name and into the bedroom with scripted presses.
- Sound has not been listened to. Cries and music are checked only by building and booting.

## Code

- What real hacks change that is not carried, ranked, is in [docs/gaps.md](docs/gaps.md). Carried: type chart, type names, shiny odds (only when the hack changes just the comparison constant) and enemy sprite elevation. Checked and not needed: experience tables (Unbound and Radical Red only make them longer; levels 1 to 100 are FireRed's) and item effects (hacks change X items, which match the expansion's, and make items evolve Pokemon, which is carried). Not carried: Pokedex order tables, the screens the expansion draws with its own art (summary screen, bag, shop).

- Custom code in the engine is carried only where an exporter knows it. What is carried of CFRU (Unbound, Radical Red) is in [cfru-features.md](cfru-features.md). Routines that scripts call are carried when every call and address in
  them is understood ([relinker.md](relinker.md)); the rest do nothing at that point and are listed in the report.

## Species, moves, items and abilities

- Matching is by name, with short names, forms and the hack's own entries handled as in [names-and-new-entries.md](names-and-new-entries.md).
- A hack that renames something to a different thing's name will be matched to that other thing.
- A new ability has no effect, a new move has a borrowed animation, and a new move's special conditions are not carried.
- A species with an evolution that cannot be translated keeps all of the expansion's evolutions (expanded hacks).
- Hold effects, field and battle use and pockets, and the expansion's newer move fields (category, contest data,
  animations) are not carried.
- Trainers added past FireRed's 743 slots are not carried.

## Title screen and graphics

- Title pieces are all or nothing, so a hack picture that is a different size and cannot be repacked leaves that part of
  the title as the expansion's. Rocket Edition, Unbound and Odyssey keep the expansion's title art apart from the
  background palette (and Odyssey's flames). Ash Gray carries its logo and title Pokemon, but not its copyright and press
  start sheet.
- Overworld sprites a hack adds past FireRed's 152 are carried when the maps use them (`upc/export_newobjects.py`): each
  becomes `OBJ_EVENT_GFX_UPC_<n>` with its frames, its palette under a new tag, and the graphics info of the FireRed sprite
  that shares its animation table and size. A sprite whose first frame (in its colours) and frame count match one the
  expansion already has uses that one instead; checked against vanilla FireRed, 105 of its 152 sprites are found this
  way. Unbound: none of its 75 match (three are recolours of the Biker), so all are added.
- Species animations, trainer back animations and overworld sprite animations are not carried. Trainer back pictures are (a picture with another frame count is left alone). Moving tiles (flowers, water,
  fountains, the hack's own) are carried for every tileset: see `upc/tileset_anims.py`.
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

In Unbound, 462 different native routines are called about 3,800 times. One of them (about half of all calls) shows the speaker's name box and is now translated (see below). The rest need a look one by one. The ones that matter most are those followed by a test of the script result, because the native code decided which way the script went and the port now always takes the same branch.

A native routine that only sets the script result to a fixed number is translated into `setvar VAR_RESULT, N` (found by reading the Thumb code). In Unbound that covers 48 calls. A few routines only ask something the expansion can answer itself, and those become the matching script commands (matched instruction for instruction): is a species caught, does the party have Pokerus, and does the party have two usable Pokemon for a double battle. In Unbound that covers 29 calls. The caught check is only translated when the species number before it has a match (all 14 do, now that scripts follow the hack's own species numbering, matched by name). Everything else stays a no-op until it is looked at by hand.

Each export writes `native_calls_export.json`: every native routine the scripts call, with how many calls and how many of them feed a branch, biggest first. To settle one by hand, pass `--native-results FILE` with a JSON object of address to the number the routine should leave in `VAR_RESULT` (for example `{"0x09EC7B69": 0}`). Those calls become `setvar VAR_RESULT, N` and the script goes the way you chose.

Worked example, Unbound: `0x09EC7B69` (62 calls) turned out to be the check behind the daily gift givers, such as the Cerulean Cave scientist and the Celadon Raid Den lady. The scripts give the gift when it leaves 0 and tell the player to come back later for anything else, so `docs/examples/unbound_native_results.json` sets it to 0. In the port each of those NPCs will give their gift once, because the hack's real-time clock code that resets the daily flag is not carried. The routines that pick the gift item are translated as well (see below). `0x09ECAB6D`, which an earlier version of this page called a yes/no menu, is in fact the two usable Pokemon check for double battles and is translated as such.

`0x09EC7B1D` (5 calls) is Unbound's birthday check (Mom and the birthday survey in the Viridian school). It leaves 1 on the player's birthday and 0xFFFF when it has no usable date, which is the case in the port, so the example sets 65535.

No other branch routine in Unbound returns a fixed answer. The rest read the party, bag, flags, clock or the hack's own menus, so a single number would force one branch whatever the player has done. Apart from those below, they stay as no-ops until each is translated or rebuilt.

### Routines replaced by reading their code (December 2026)

All are matched instruction for instruction (`upc/native.py`), so different code at the same address is left alone.

- **Gift pickers** (14 routines, such as `0x09EC9249` and `0x09EC91BD`). Each passes its own list of items to one shared routine. If the bag has room for none of them it leaves 0 in `VAR_RESULT` and the first item in `VAR_0x8000`. Otherwise it draws at random until it gets one there is room for, and leaves that item in `VAR_0x8000`, 1 in `VAR_0x8001` and 1 in `VAR_RESULT`. Repeats in a list make an item more likely. The port writes the same thing as a script with `checkitemspace` and `random`.
- **Intro character select** (`0x09EBE42D`). `VAR_0x8000` holds the button just pressed and `VAR_0x8001` which of five choices is being edited. Left and right step the choice (wrapping, with a sound) and leave 2, A leaves 1 (next), B leaves 0 (back). Written in C in `upc/character.c.txt`, with the hack's colour tables.
- **Trainer pickers.** Before many gym and rival battles a routine puts the trainer number in a variable, chosen by Unbound's difficulty setting (variable 0x50DF). The port battles the trainer for setting 0. A picker that reads story progress (`0x09ECE581`, which reads 0x50AE and 0x5012) is left alone, and its 14 battles are still reported.
- **Money commands.** `addmoney`, `removemoney`, `checkmoney` and `showmoneybox` end in an "ignore" byte, and FireRed's `scrcmd.c` skips the whole command when it is non-zero. Unbound has 15 with a non-zero byte; the port now writes them as comments, because they do nothing.
- **Unbound's specials.** It fills slots FireRed leaves empty. Replaced by small C helpers: 62 (add to a variable, capped), 65 (divide, returning the remainder), 173 (time of day), 217 (hour), 218 (day of week) and 43 (A or B held). The clock ones use the expansion's clock. `GetPlayerXY` (143) becomes `getplayerxy`.

### Script issues left in Unbound (236, December 2026)

The count went up from 76 before it came down: the translator used to name specials from FireRed 1.0's list, which
called 140 of Unbound's real routines `NullFieldSpecial` and exported them as silent no-ops. Specials are now named
from the ROM's own table, so those show up as issues until they are translated.

| Count | What | Why it is left |
| --- | --- | --- |
| about 30 | Battle facility specials still open (85, 87, 103, 109, 113, 277 to 284, 300) | Multi battles, Metronome rooms, Frontier Brain details. |
| about 90 | Other Unbound specials, 1 to 6 uses each | Not read yet. |

Translated so far, by matching the routine's code: 37 (a menu whose options the script sets, becomes `dynmultipush` and
`dynmultistack`; 396 calls), 154 (stop sound effects), 209, 210, 211 and 225 (an NPC following the player; the
expansion's NPC followers, switched on when used), 63 (subtract variables), 177 (pick an item from a bag pocket,
Berry Pouch or TM Case).
The menu, item picker and name box were boot-tested in the FireRed-mode build.

Unbound's most-used native routine (1,921 calls, `loadword 0, name` then `callnative`) shows the speaker's name in a box
over the next message. An earlier version of this page said it only sized the text box. It now becomes the
expansion's `setspeaker`. Unbound clears that box with `hidecoinsbox`; the expansion's `hidecoinsbox` removed the
message window instead, so in a script that shows no coins box it is dropped. Also matched by code (with FireRed's
symbol map): resetting the saved music, the saved player position for camera scenes, the current box name, a game
stat, and the first enemy's highest stat. About 1,440 calls to other native routines are still dropped; most of the
big ones are sprite and palette effects (scaling objects, screen tints).

### Unbound's Battle Tower (playable core, December 2026)

Unbound's Battle Tower (the Trainer Tower map slots, run by CFRU's frontier code) now runs on the expansion's own
Battle Frontier code. Specials 82 (pick a trainer), 83 (its greeting), 84 (win streak) and 115 (keep the chosen
Pokemon), FireRed's `ChooseBattleTowerPlayerParty`, the routine that stores the chosen style, and the battles against
trainers 919 to 921 are replaced by `UpcFacility*` helpers: trainers, teams and greetings come from the expansion's
Battle Tower data at level 50 or open level, singles or doubles, and the streak is kept in the expansion's tower
streak. The opponent object in the battle rooms shows the picked trainer. Boot-tested: lobby, party choice, save,
walk to the room, and a full battle against a generated trainer.

The Tower Tycoon (trainer 919) is a generated trainer: the expansion's Frontier Brain data is Emerald's and, tried in
FRLG mode, showed a wrong name, class and picture.
Unbound's list menus (CFRU hooks FireRed's `ListMenu` to show its own lists, picked by VAR_0x8000) are read from the
ROM and become `dynmultipush` / `dynmultistack` menus with the hack's own text, so the tier, level and rule menus
show Unbound's options. A win was played through (test build with weakened opponents): the team is healed, the next
opponent is announced and a new trainer comes in, battle after battle.

Not done: the rules picked in those menus (tiers such as Smogon OU, inverse battles, music) are not enforced; the
Multi Battle and Random Multi Battle (styles 2 and 6) are the expansion's Tower multi battles: two generated
opponents and a generated partner with two Pokemon from its own set; you choose two Pokemon. In Unbound's Battle Salon
the trainers (empty scripts in the ROM: the hack picks partners in its own code) now each offer themselves: "I'm
GAVIN. I'm bringing Altaria and ...", and the one you take is your partner. Link Multi stays refused by Unbound's own
script (no link play in a port).

Battle Points: Unbound's scripts keep BP in variable 0x5034 (now stored, see below); the routine that sets how many a
won round gives is replaced by `UpcFacilityBpAmount` (2, or 4 after five rounds of the streak).

Metronome Battle Rooms: every Pokemon on both sides knows only Metronome for the battle (the real moves come back
after it). Boot-tested through a long battle.

The player's team is levelled to the challenge level (50, or 100 for open level) for each battle, up or down, as
Unbound does, and gets its real levels back after it; the party choice therefore takes Pokemon of any level.

### Ash Gray's own specials (December 2026)

Ash Gray fills FireRed's empty special slots with its own Thumb code: a Pokemon-editing set and a dynamic multichoice.
The translator matches them by their code (as for Unbound) and writes helpers in `src/upc_script_helpers.c`:

- special 6 loads a party Pokemon (VAR_0x8004 = slot) into a scratch copy, and the next special 6 writes it back; in
  between, specials read or change its EVs and contest stats (7, 15), IVs (8), friendship (13, 19), held item (14, 21),
  ball (20), species (22, 24) and moves (23). The hack does this on the Pokemon's decrypted substructures; the helpers
  use the expansion's `GetMonData`/`SetMonData` on a copy, and recalculate stats when it is written back. Species and
  item numbers in the scripts are FireRed's, so the helpers convert them (the table is written from the port's own
  species and item names).
- special 101 and 102 read and change a party Pokemon's HP (slot 15 is the whole party).
- special 37 is its dynamic multichoice (a text pointer per option, 0 to 6), written as `dynmultipush`/`dynmultistack`.

Of Ash Gray's 342 unnamed-special issues, 321 are now translated, including the stopwatch (specials 70, 74 and 79: two
chained hardware timers that count seconds, used by Mom's berry errand in the Pallet Town house) and the A/B-held read (43).
Read since (23 December 2026): special 81 makes the next wild Pokemon shiny, 86 and 87 switch a swarm on and off (the Spearow
flock), and 129 resets the walking script. The first two are helpers now. 82 and 83 set two bytes that `SetMonData` hands out a few times;
nothing visible was found.

Boot-tested on an Ash Gray build: a new Pikachu loaded with special 6, given 50 Beauty, a held item (FireRed item 195),
a move and 19 friendship, then written back, read back as 50, 195, 89 and species 25 (FireRed's number again, converted
both ways); the stopwatch read 3 seconds after a 180-frame wait. Not tested: the HP special, the dynamic multichoice in Ash Gray, and the moves going into a full set.

### Bad Eggs from variables and flags past the end of the save

Ash Gray's Bad Eggs have a known cause (patrickfcarey/pokemon-ashgray-bugfix, `audit/d1-var-classification.md`): its
story variables 0x6000 to 0x70xx are past FireRed's variable table, and in FireRed's save they land in PC Boxes 2, 3
and 6, so a Pokemon stored there and the story overwrite each other. The export now reports this for every hack
(`bad_egg_risk` in the export report: each hack variable and flag, and the box and slot it shared in the original
game; Ash Gray: 187 ids in Boxes 2, 3, 6, 7 and 8, matching the audit's slots). It is only meaningful for hacks that
kept FireRed's save layout (CFRU hacks such as Unbound move their save). In the port these ids have their own
storage (below), so this cause of Bad Eggs is gone.

### Variables and flags past the end of the save (fixed, December 2026)

Unbound adds its own saved variables (0x5000 and up) and flags past FireRed's 0x8FF. The expansion did not check the
range, so these read and wrote other parts of the save. The export now gives every such id the scripts and maps use a
slot in SaveBlock3 (Unbound: 233 variables and 128 flag bytes), looked up from a sorted table in `GetVarPointer` and
`GetFlagPointer`. The build passes the save size check, and a test script that sets and reads back hack variables and flags gets the
right values. Saved to flash with the in-game save, soft reset, Continue: the values come back (1234 and 77).

**Trainers 919 to 921.** These are generated facility trainers with no row in the trainer table. They run on the expansion's Battle Tower
(see the section on Unbound's Battle Tower above). The battles whose trainer id is a variable (`0x8000` to `0x800F`) are carried: the script sets `VAR_0x8007` to the variable's number and calls the special `UpcTrainerFromVar`, and a two-line hook the export adds to `ConfigureTrainerBattle` in `battle_setup.c` reads that variable for the next battle. Unbound has 18 of these. Tested in a battle (December 2026): the right trainer's party loads.

## 16-bit object graphics ids (December 2026)

Ash Gray, Rocket Edition and Unbound widen an overworld sprite id to 16 bits: the high byte sits in the object template's
padding and picks a page of a table of graphics infos. The maps now read that byte, and `export_new_objects` adds each paged
sprite as `OBJ_EVENT_GFX_UPC_<id>`. Ash Gray port: 139 sprites added, none left as a bare number, build succeeds. Not yet
seen in play: that each page-1 sprite looks right in its map. The hack's player and variable-driven sprites (page 255)
are not carried.

## Ash Gray's overworld hooks (December 2026)

- Ghost battle (`special StartMarowakBattle`): when VAR_0x8004 is not 0 and VAR_0x8005 is 100 or less, the ghost is that
  species and level, with the IVs from VAR_0x8006/7. Patched into the tree's `StartMarowakBattle`. Also found in Unbound.
- Wild levels that follow the party (variable 0x4051: mode in bits 8 to 11, offset in the low byte): highest, lowest,
  average, each plus or minus n, a range, or a fixed level. Patched into `ChooseWildMonLevel`. Builds; not yet seen in play.
  Also found in Unbound.
- Safari Zone step hook: the hack's version keeps the vanilla step limit (the flag it tests, 0x800, is `FLAG_SYS_SAFARI_MODE`)
  and adds step counters in a scratch block.
- Walking scripts (variable 0x407E: Misty on your heels, for one). An earlier version of this page took the hook for the Safari counter and
  said there was nothing to port, which was wrong. `upc/export_step_scripts.py` carries them, for Ghost Grey too (variable 0x500B).
- Not decoded yet: specials 82 to 89 set up a small config block (a flag byte plus parameters) that the hack's trainer-sight
  and Unown-region code reads. They are left as no-ops, so those features do not run. Which maps use them is the next thing to check.

## Ash Gray player back sprite outfits

Ash Gray picks the player's battle back sprite from a table indexed by VAR 0x4062. The port uses the expansion's single back sprite, so
outfit-specific back sprites do not appear. (Its moving tiles, which come from a record table, are carried.)

## What a FireRed port looks like

Carried from the hack: tilesets and moving tiles, the message box, window frames and prompt arrow, blue and red speakers, battle backgrounds,
the battle text box, the health boxes, the Pokemon under a surfing player, the battle messages and interface texts, the spelling of every
name, the letters and list arrows, the summary screen, the Pokedex, the map name sign, the
settings a new game starts with and the credits. `--look words|expansion` changes that; see docs/USING.md.

- From power-on to the first step it is the hack's too: splash, company logo, film, title screen, main menu, controls guide, opening speech
  (picture, words, line spacing, the Pokemon that comes out of the ball or none), naming screen (keys, icon, capitals or small letters, and whether the rival is asked for at all) and new game. The PRET and RHH picture the
  expansion shows at start-up is off in these ports; both are named on a page of their own in the credits.
- Unbound draws its title in layers between white flashes. `upc/own_title.py` follows the loads in its code and rebuilds it. Another hack with title
  code of its own gets FireRed's title sequence with that hack's pictures.
- The screens are FireRed's own code with the hack's pictures, words, numbers and positions. Screens the hacks programmed themselves that are
  also carried: Odyssey's main menu and grid START menu, Unbound's START bar, the two-column team screen (Odyssey, Unbound, Radical Red), the
  letters for IVs and the EV and IV page (A on the skills page), and the physical, special and status icon on the moves page.
- Since 26 December 2026 also: Odyssey's list of quests, Unbound's Mission Log with the lists of things to find, the hint of the main story over its
  START bar and the order the player gives that bar (SELECT), and Radical Red's second START page (Dexnav and the PC to carry along), its Nickname and
  Move Relearn entries in the team menu and its level cap. (Unbound's data has a Costume Box entry, but its code never puts it in the bar.)
- The DexNav is the expansion's own, behind the hack's flag. It looks different from the hacks', lists by its own rules and does not keep search levels.
- Radical Red's level cap is the game's: at the cap one point of experience for each battle, no Rare Candies past it. The difficulty options of the
  converter still add no cap to any game.
- The Mission Log's two missions whose reward depends on a list only Unbound keeps (all Pokemon of the West Borrius Pokedex, every hidden trainer) stay
  Active until the hack's own script moves them on. Its pages change without the cross-fade.
- A game within a megabyte of the 32 MB limit (Unbound) has the sounds nothing uses taken out by itself (as `--prune-sound` does), and leaves out the program for Pokemon Colosseum on a GameCube that FireRed's intro carries.
- Radical Red's move relearner is the expansion's screen, not the hack's.
- One screen is added: the Jessie and James QoL ROM holds a second set of trainer teams (Hard) that its own menus do not offer at a new game, and the port
  asks Normal or Hard after Battle Mode. `--difficulty normal` leaves the question out.
- Unbound's character screen (boy or girl, skin, hair, jacket, trim) works and the player keeps those colours on the map, on the trainer card and in
  battle (`upc/own_character.py`). 
- People whose sprite a script picks through variables 0x4080 to 0x408F (page 255 of a CFRU sprite table) are carried since 25 December 2026; before
  that they had the FireRed sprite of the same number, often the player's.
- What the expansion adds to the battle screen (type badges, last Ball, move info) stays, in grey when the game is drawn in grey.
- The day and night tint (`OW_ENABLE_DNS`) is only on in a port of a hack that reads the cartridge clock.
- Messages only the expansion has (newer moves and abilities) are in the expansion's words.
