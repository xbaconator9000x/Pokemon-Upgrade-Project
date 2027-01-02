# Known gaps

What does not work or does not come across. Written on 6 December 2026, with later sections dated; corrected on 26 December 2026. `upc doctor` and the export report tell
you which of these your ROM runs into.

## The hack ports

Odyssey 4.1.1, Ash Gray 4.5.3, Rocket Edition, Unbound 2.1.1, Radical Red, Ghost Grey and both Jessie & James versions build, boot and are compared with the original
screen by screen: start-up, menus, the first frames of every script, battles, shops, saves. Nobody has played any of them to the end, and nobody has listened to all of the sound.

- Rocket Edition: the developer build (`make firered`) stops in the hideout briefing on the engine's blue error screen (a movement for somebody the hack hides). A
  `RELEASE=1` build, which the app makes too, runs the whole scene.

## Code

- What real hacks change that is not carried, ranked, is in [docs/gaps.md](docs/gaps.md). Carried: type chart, type names, shiny odds (only when the hack changes just the comparison constant) and enemy sprite elevation. Checked and not needed: experience tables (Unbound and Radical Red only make them longer; levels 1 to 100 are FireRed's) and item effects (hacks change X items, which match the expansion's, and make items evolve Pokemon, which is carried). Not carried: Pokedex order tables, the screens the expansion draws with its own art (summary screen, bag, shop).

- Custom code in the engine is carried only where an exporter knows it. What is carried of CFRU (Unbound, Radical Red) is in [cfru-features.md](cfru-features.md). Routines that scripts call are carried when every call and address in
  them is understood ([relinker.md](relinker.md)); the rest do nothing at that point and are listed in the report.

## Species, moves, items and abilities

- Matching is by name, with short names, forms and the hack's own entries handled as in [names-and-new-entries.md](names-and-new-entries.md).
- A hack that renames something to a different thing's name will be matched to that other thing.
- Everything the engine knows works in full. What a hack's author made up himself (17 abilities and about 120 moves over all the hacks here) is rebuilt from its battle script and its
  description: every ability works, and so do the moves. Such a move borrows the animation of a move of its type. The list is in
  [names-and-new-entries.md](names-and-new-entries.md).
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

## Options

- Trade evolutions changes only Pokemon that still need a trade, so a hack that already did something about them keeps its own way. By level is 37 for those
  that just get traded. Those that hold something evolve at any level while holding it. Karrablast and Shelmet, which are traded for each other, count as plain ones.
  The Linking Cord goes in the shops that sell evolution stones, or else in those with the best balls. It costs 8000. If a hack has neither, the cord isn't sold.
- Nature colours, IVs and EVs, moves and names in the summary belong to the engine's summary screen. A game with its own look keeps its own, without them.
- The options for experience do little in Unbound and Radical Red: their own sum stays. Unbound has its own setting for the Exp. Share.
- A Pokemon that follows you was only seen walking around in Ash Gray. In scenes the hack scripts it may stand in the way.
- "Play time" starts a new game at 10 in the morning. A game that reads the clock itself then goes by that time too.

## The app

- The app (`app/`, docs/APP.md) makes the same ROM as `python3 -m upc build`, byte for byte. That is not the ROM `make` gives by default: link time optimisation needs the whole
  game in memory at once, so the app leaves it out. The game plays the same and is about as large.
- It takes FireRed, LeafGreen, Ruby, Sapphire, Emerald and their hacks. The CSV of Hard teams is for the command line.
- What a build has finished is kept (about 115 MB). It goes on from there after being cut off, and a second conversion with other options only makes what is different.
  Android's web engine freezes a page a few minutes after it goes out of sight, whatever the notification and the wake lock do (Rocket Edition took 65 minutes on a phone
  because of it). Since app 1.7 the page isn't told it is out of sight while a game is in the works. That hasn't been tried on a phone yet.
  Android can still close the app; it then opens itself and goes on, at most three times. That was tested in a browser on a computer, not on a phone.
- It wants about 1.5 GB of free memory. On a phone with 3 GB or less Android may close it.

## Games and revisions

- Ruby and Sapphire games go into the engine's Emerald; see "Ruby and Sapphire" below. Emerald hacks made with map and hex editors port too; see "Emerald hacks". Hacks compiled from the source of any of the five games port as well; see "Hacks compiled from source". Hacks compiled from pokefirered or pokeruby are refused. One made with pokeemerald-expansion 1.7 to 1.18 has the engine already and can get the play rules instead (`upc rules`, see [GRAFT.md](GRAFT.md)).
- Real hacks tested so far are built on FireRed 1.0 and Emerald, plus the Jessie & James work.
- LeafGreen and FireRed 1.1 games are first moved into FireRed 1.0's layout (`upc/layout.py`), so everything that was made for FireRed 1.0 works on them.
  Every address the original has is known from its source. The hack's own addresses are recognised by what they lead to; a few that look like something
  else can be missed. Five FireRed hacks were moved into LeafGreen's layout and back to test it: Ash Gray lost 1 or 2 addresses, Unbound (32 MB) about 780.
  No hack that was really made from LeafGreen has been through it.

## Ruby and Sapphire

`upc/ruby*.py` reads the game next to pret/pokeruby and writes its whole Hoenn over the engine's: all 394 maps with their people and scripts, trainers, rematches,
wild Pokemon, trades, the region map, tilesets with their moving tiles and doors, the pictures of people and trainers, the title screen, the message box and what
Professor Birch says. The three tombs of the Regis, Regice's two minutes, the turning gates, the switches in Mauville's Gym and who roams are Ruby's again.

- It becomes an Emerald build (`pokeemerald-release.gba`), and saves go through the same save converter.
- The Battle Tower's own code doesn't come along. Behind its door is Emerald's Battle Tower, which gives Battle Points nobody takes. A hack that built something else there keeps that.
- The Trainer's Eyes in the PokeNav are gone. Trainers still want rematches, but no list says who.
- The film before the title is Emerald's, without Rayquaza.
- Pokemon Contests keep Ruby's halls and texts and run on Emerald's rules.
- Trading, record mixing and contests over a link cable were not tried.
- The bag, the team screen, the summary and the frame of the battle menu look like Emerald's. What battles say, the start menu's and message boxes' frames, the sign with a place's name, the opening and the Pokedex's colours are the game's own.
- Flags, variables and trainers got new numbers (`upc/data/ruby_names.json`). The first 200 or so flags and 60 variables a hack uses that Ruby
  itself leaves unused get a place of their own; past that they keep their number and could meet something of the engine's.
- Pokemon Snakewood (Ruby 1.0) is the one real Ruby hack that has been through it, on 31 December 2026. No real Sapphire hack has. Snakewood builds and boots; its opening, its first fight, a trainer
  fight and 906 spots on its maps were put next to the original, 2,591 scripts of its own were run, and a save made in the original loads in the port. It has not been played through. What stays different:
  - Nine of its maps have a broken pointer to their layout. An accurate emulator can't show them in the original; the port can.
  - Three of its pictures are broken in the ROM (Chansey's back, one Unown, a Magma grunt) and stay the engine's.
  - The e-Reader trainer's room in Mossdeep restarts the game if you get into it without an e-Reader trainer. The way in is closed without one.
- Variables and flags a hack takes beyond the end of Ruby's lists get storage of their own (Snakewood has 20 variables and 93 bytes of flags out there), and the save converter fills it.
- A script that writes into the original's memory is only understood when it moves the player (a trick to point the camera somewhere). Anything else like that is left out and listed in the report.


## Project

- There is no licence file yet.
- CI does not build any real hack.

## The play rules (31 December 2026)

The option "Play rules" puts Heart and Soul's rules screen into a game: `upc/play_rules.py`, with the adapted sources in `upc/data/play_rules`.

- The MODE tab (since 2 January 2027) has the physical and special split, the Fairy type, Sturdy, Synchronize, the Sitrus Berry and recharging. NORMAL is what the upgraded game does. A Pokemon whose types the
  hack's author changed keeps them. TMs and poison are under FEATURES. Not in it, because they belong to their game: which generation's moves Pokemon learn, other abilities for legendaries, and mints in a shop.
  Games that already have the engine (`upc rules`) don't get the tab.
- Left out of their screen: the clock, which the app's own options set. Frontier bans and the second set of shiny colours belong to their game.
- A Pokemon that waits on the map keeps its looks there when STATIC is random; the battle shows who it really is. People who say a name in plain text still say the old one. A
  name or picture that a script looks up is right. In-game trades, roamers and the Battle Frontier are not randomised.
- Items a script asks for later, key items and HMs are never exchanged, and the first Poke Balls stay Poke Balls.
- Level caps are those of the gym leaders the scripts lead to, in the order of their levels, then the champion, then none. A game where fewer than six are found gets
  Heart and Soul's own numbers, which won't fit it. The report says which it was.
- A Nuzlocke begins with the first Poke Ball and ends with the champion. Every place name on the map is one area. When nobody is left in the party the next one comes out of the
  PC; when nobody is left there either, the run is over and the game goes on without the rules. On HARD, losing a battle deletes the save.
- CHAOS leaves types, abilities and the type chart alone. In Heart and Soul they change each time the game looks.
- Infinite Rare Candies are 999 ordinary ones, which can be sold.
- With few or random Pokemon there may be nobody who can learn an HM. Cut, Surf and the like then work if you have the HM and the badge. Fly and Flash still need somebody who
  knows them.
- Where the scripts pick the leader's team while the game runs (Unbound, for its difficulties) the leaders are found by their class and name, and the easiest team counts.
- Unbound with the rules has 26 KB of its 32 MB left. Its options with more on top may not fit; the build then says by how much.
- The web app makes a FireRed with the rules too, and an Ash Gray save carries over into a game with them.
- Tried in an emulator, rule by rule: FireRed and Snakewood for nearly all of them, and the screen, both ways in, random wild Pokemon and a Nuzlocke death on Unbound and
  Radical Red. Nobody has played a whole game with them, and nobody has tried them on a phone.

## ROM size

The expansion links nine generations of Pokemon, about 10 MB of sprites, icons and cries that a FireRed or LeafGreen hack
mostly does not have. On export the tool switches off every species family none of whose members the hack has (found by the
names in the hack's species table), so a hack that stays in the first three generations leaves about 16 MB free. Unbound,
which keeps 435 of the 538 families, built at 29.9 MB with all its own cries. Use `--keep-all-species` to opt out.

`upc sizes <pokefirered.map> --base <other map>` shows where the bytes of a built ROM went, by kind. When a port gets within half a
megabyte of the limit the converter stubs the Hoenn maps the hack never enters (about 1 MB on Unbound) and leaves out songs, voicegroups
and samples nothing uses (0.8 MB); `--prune-hoenn` and `--prune-sound` do the same for any port. `--no-cries` keeps the expansion's cries.

## Choosing which species to keep

By default the families your game has no member of are switched off to save space. To keep more:

- `--include-gens 4,5` (also `4-9` or `all`) keeps whole generations.
- `--include-forms regional,mega,gmax,tera` keeps every family that has those forms.
- `--include-species Perrserker,Lucario` keeps the family of each named species.
- `--keep-all-species` keeps everything (may not fit in 32 MB).

These work on `upc export` and `upc port`. Each kept species costs about 9 to 10 KB.

## Machine code inside a hack

Hacks run machine code of their own from scripts (`callnative`, and `special` in slots FireRed leaves empty). `upc/relink.py` takes such a
routine apart and carries it with everything it calls, its pictures and its texts (`docs/relinker.md`). What it cannot carry as it is, because
the expansion keeps a Pokemon's bytes or the save in another way, is written out in C in `upc/own_routines.py`, for exactly the routine that
was read. Since 26 December 2026 no `callnative` of Unbound, Radical Red or Odyssey is dropped any more. That brought in, among others:

- Unbound: the notices when a mission begins, moves on or is done; the stone tile puzzle; the Safari game; Cloud Burst; the Stat Scanner; the
  lists of banned Pokemon; the strong wild Pokemon of a place with their moves; Egg moves and hidden abilities of gift Eggs.
- Radical Red: the EV and IV screen, the Ability Patch, the teams lent for some battles, the item that opens the Fly map.
- Odyssey: the EV and IV screen and the EV editor. Jessie & James: the tile puzzle in the ruins.

They were each opened and compared with the original for the first screens. Nobody has played the games in them to the end.
Two dropped calls are left: one in Ghost Grey that only disturbs the random numbers, one in Jessie & James that points at nothing.
All of Unbound's Battle Frontier specials are carried (see its Battle Tower below).

Each export writes `native_calls_export.json`: every native routine the scripts call, with how many calls and how many of them feed a branch.
To settle one by hand, pass `--native-results FILE` with a JSON object of address to the number the routine should leave in `VAR_RESULT`.

### Routines replaced by reading their code (December 2026)

All are matched instruction for instruction (`upc/native.py`), so different code at the same address is left alone.

- **Gift pickers** (14 routines, such as `0x09EC9249` and `0x09EC91BD`). Each passes its own list of items to one shared routine. If the bag has room for none of them it leaves 0 in `VAR_RESULT` and the first item in `VAR_0x8000`. Otherwise it draws at random until it gets one there is room for, and leaves that item in `VAR_0x8000`, 1 in `VAR_0x8001` and 1 in `VAR_RESULT`. Repeats in a list make an item more likely. The port writes the same thing as a script with `checkitemspace` and `random`.
- **Intro character select** (`0x09EBE42D`). `VAR_0x8000` holds the button just pressed and `VAR_0x8001` which of five choices is being edited. Left and right step the choice (wrapping, with a sound) and leave 2, A leaves 1 (next), B leaves 0 (back). Written in C in `upc/character.c.txt`, with the hack's colour tables.
- **Trainer pickers.** Before many gym and rival battles a routine puts the trainer number in a variable, chosen by Unbound's difficulty setting (variable 0x50DF) or by the story. These routines come along (`upc/relink.py`), and the port's `UpcTrainerFromVar` finds the trainer by the hack's number, so a harder setting has its own teams.
- **Money commands.** `addmoney`, `removemoney`, `checkmoney` and `showmoneybox` end in an "ignore" byte, and FireRed's `scrcmd.c` skips the whole command when it is non-zero. Unbound has 15 with a non-zero byte; the port now writes them as comments, because they do nothing.
- **Unbound's specials.** It fills slots FireRed leaves empty. Replaced by small C helpers: 62 (add to a variable, capped), 65 (divide, returning the remainder), 173 (time of day), 217 (hour), 218 (day of week) and 43 (A or B held). The clock ones use the expansion's clock. `GetPlayerXY` (143) becomes `getplayerxy`.

### Specials of Unbound translated by reading them

Translated so far, by matching the routine's code: 37 (a menu whose options the script sets, becomes `dynmultipush` and
`dynmultistack`; 396 calls), 154 (stop sound effects), 209, 210, 211 and 225 (an NPC following the player; the
expansion's NPC followers, switched on when used), 63 (subtract variables), 177 (pick an item from a bag pocket,
Berry Pouch or TM Case).
The menu, item picker and name box were boot-tested in the FireRed-mode build.

Unbound's most-used native routine (1,921 calls, `loadword 0, name` then `callnative`) shows the speaker's name in a box
over the next message. An earlier version of this page said it only sized the text box. It now becomes the
expansion's `setspeaker`. Unbound clears that box with `hidecoinsbox`; the expansion's `hidecoinsbox` removed the
message window instead, so it now does nothing while no coins box is open. Also matched by code (with FireRed's
symbol map): resetting the saved music, the saved player position for camera scenes, the current box name, a game
stat, and the first enemy's highest stat.

### The battle facilities of the Complete FireRed Upgrade (December 2026)

Unbound and Radical Red bring their own trainers, and the port now uses them (`upc/frontier.py` reads the tables from the ROM): Unbound has 154
ordinary trainers with 200 names and their words before and after a battle, 10 special trainers, 11 facility bosses, 10 partners, and about
3,200 Pokemon sets. Before this the port borrowed Emerald's Battle Tower trainers. The battle itself still runs on the expansion's Frontier code.

- Tower: singles, doubles, multi, and the three with drawn teams. Party size, level (any), and tier from the lobby's menus are kept.
- Tiers: Standard, No Restrictions, OU, Ubers, Little Cup, Middle Cup / GS Cup, Monotype, Dynamax Standard, the four Camomons ones, Scalemons, 350 Cup,
  Averagemons, Metronome. They decide who may enter, on both sides, and change stats or types where the tier does.
- Inverse Battles: the flag from the lobby reverses the type chart.
- Battle Salon: the hack's partners with their own Pokemon.
- Ring Challenge: the opponent's three are made beforehand and it sends the one that does best against yours. Moves of the three banned types cannot be picked.
- Battle Circus: 28 of the 32 effects.

What differs from the hack:

- The ban lists of the tiers are rules here (restricted legendaries, mythicals, a base stat total of 680), not the hack's own lists, so a few Pokemon are allowed or barred differently.
- Not there: the circus effects Pixies, Bad Thoughts and Dynamax, the tiers Benjamin Butterfree and Mega Brawl (played as OU and as No Restrictions), the
  chosen battle music, and special songs for bosses.
- Win streaks are kept per style and level, not per tier as well.
- Link Multi stays refused by Unbound's own script (no link play in a port).

Battle Points: Unbound's scripts keep BP in variable 0x5034; the routine that sets how many a won round gives is replaced by `UpcFacilityBpAmount`
(2, or 4 after five rounds of the streak). The player's team is levelled to the challenge level for each battle, up or down, and gets its real
levels back after it.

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
flock), and 129 resets the walking script. The first two are helpers now. 82 and 83 give the next Pokemon made a status: the
Snorlax on Kindle Road starts its battle asleep, and does in the port since 27 December 2026.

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
- Specials 81 to 89: 81 (next one shiny), 82 and 83 (its status), 86 and 87 (the swarm) are carried. No script of the game uses 88 and 89, nor the hooks that take over the
  buttons (201 to 203).

## Ash Gray player back sprite outfits

Ash Gray picks the player's battle back sprite from a table by variable 0x4062 (Ash in disguise in the Celadon Gym). Carried since 27 December 2026
(`export_outfit_backs` in `upc/export_graphics.py`), throwing frames and colours included.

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
- The DexNav is the expansion's own, behind the hack's flag. It looks different from the hacks' and lists by its own rules. It keeps a search level for each Pokemon (since 26 December 2026).
- Radical Red's level cap is the game's: at the cap one point of experience for each battle, no Rare Candies past it. The difficulty options of the
  converter still add no cap to any game.
- A game within a megabyte of the 32 MB limit (Unbound) has the sounds nothing uses taken out by itself (as `--prune-sound` does), and leaves out the program for Pokemon Colosseum on a GameCube that FireRed's intro carries, and
  Emerald's film of Rayquaza over Sootopolis if none of its maps play it.
- The Move Relearner is FireRed's screen in every port, with the hack's pictures and words.
- Items a hack added or put in place of another, songs it added and pictures it keeps in the empty places after Celebi (Ghost Grey's 25
  portraits) have their right number in scripts since 26 December 2026. Before that a script could hand out another item than the game
  (hundreds of places in Unbound and Radical Red). Ports made earlier should be made again.
- Unbound and Radical Red show the picture of an item that is found, large for key items and TMs, and its description the first time.
- Kinds of form no Pokemon of the hack uses (the newest Mega Evolutions, for one) are switched off to make room. `--include-forms` keeps them.
- One screen is added: the Jessie and James QoL ROM holds a second set of trainer teams (Hard) that its own menus do not offer at a new game, and the port
  asks Normal or Hard after Battle Mode. `--difficulty normal` leaves the question out.
- Unbound's character screen (boy or girl, skin, hair, jacket, trim) works and the player keeps those colours on the map, on the trainer card and in
  battle (`upc/own_character.py`). 
- People whose sprite a script picks through variables 0x4080 to 0x408F (page 255 of a CFRU sprite table) are carried since 25 December 2026; before
  that they had the FireRed sprite of the same number, often the player's.
- FireRed's shop, item PC, boxes menu, option screen, special lists (badges, Silph Co. lift, berry powder), money and coins boxes and the Teachy TV
  are FireRed's code in every port. The Teachy TV shows its programmes without their demonstration battles. The board of link battle results
  stays empty: the port's save has no room for the opponents.
- The option screen is the hack's. Radical Red has both its pages and R opens what is chosen there. Unbound has its three pages with all 28 settings, and each does what it
  does in the original (`upc/unbound_settings.py`, since the evening of 26 December 2026). Quality "Low" and "Medium" change the mixer's rate; they save no visible time in an emulator.
- Experience in Unbound and Radical Red is CFRU's own sum, which rounds down at every step, with the hack's yields, Lucky Egg and bonuses (`upc/cfru_exp.py`).
- Who obeys is the hack's rule (`upc/obedience.py`). Ports made before the evening of 26 December 2026 followed the newest games: a Pokemon you caught yourself could disobey for
  want of badges. They should be made again. `--keep B_OBEDIENCE_MECHANICS` gives the new rule back.
- Radical Red: nothing over the level its beaten bosses allow obeys, whoever caught it. In Unbound a Pokemon from a trade inside the game always obeys.
- Trainer classes 2 to 56 have the hack's names (Hive Cultist, Terror Granbull, Team Rocket). Before that hundreds of trainers had the name of an Emerald class, and those on the
  places of Team Aqua and Team Magma got their emblem and song. Emblems and the song after a win are the hack's now (`upc/trainer_battles.py`).
- Unbound's battle backgrounds go by map, ground and time of day (`upc/battle_places.py`). It has no picture for water in a cave; the port shows the cave there.
- Exp. Share for the whole party is always on, but for Unbound, where it follows Exp. Gain in its settings.
- Battle music in Unbound and Radical Red is what their own routine answers for each trainer, trainer class and wild Pokemon (`read_played_music`).
  The random song of battle facilities is not carried.
- L and R open FireRed's help screen only in games that kept it (Ash Gray, of the ones tried here).
- Scripts the engine itself starts (the PC, waking up after a whiteout, surfing, waterfalls, eggs, the Safari game) are the hack's
  (`upc/export_engine_scripts.py`), and so is what Unbound says after a whiteout (the nearest healer, the dream).
  Ports made before the night of 26 December 2026 left out FireRed's scene after a whiteout (the words on black, then the nurse or Mom), and in Unbound and Ash Gray
  could wake up in the wrong place. They should be made again.
- Item prices are the ROM's. Ports of Unbound, Radical Red and Odyssey made before the evening of 26 December 2026 had 85 wrong ones (X Attack at 500
  for 1000) and should be made again.
- Females have the hack's picture, icon and palette. Unbound and Radical Red number a few females apart (Unfezant, Frillish, Jellicent, Pyroar,
  Hippopotas, Hippowdon), and those pictures are used.
- Unbound and Radical Red show the type and the kind of a move as pictures beside its PP. The port draws the same pictures, read from the hack. The mark for how well a move works (from the expansion) stands beside them.
- What the expansion adds to the battle screen (type badges, last Ball, move info) stays, in grey when the game is drawn in grey.
- The day and night tint (`OW_ENABLE_DNS`) is only on in a port of a hack that reads the cartridge clock.
- Messages only the expansion has (newer moves and abilities) are in the expansion's words.

## Trainers of CFRU games (December 2026)

Unbound and Radical Red use CFRU's own team builder and battle commands (`upc/trainer_builds.py`, `upc/scripts.py`, `upc/partners.py`):

- Battle types 10 to 16 (two opponents on the map, a partner, teams that grow). Before this the script of such a trainer was dropped
  whole: 575 of Unbound's 782 battles.
- The number FireRed uses for IVs is a row of a table of spreads: nature, IVs, EVs, ball and ability slot. Everyone else's IVs and balls go by
  trainer class. An ability that depends on chance (either ordinary one, or any) is left to the expansion's own chance.
- Unbound's level scaling by badges, the player's team and the difficulty, with evolution for the battles that ask for it. The table and the rules
  are read from the ROM's code and CFRU's source; on Easy teams stay as written and have no EVs.
- CFRU's AI flags 2 and 4 become the expansion's smart switching and smart trainer. The two AIs do not make the same choices.
- Not carried: Hidden Power types and status conditions a few single trainers get by number, the open world trainers of CFRU's source (no hack here
  has them), and best-stat EVs for some classes on the hardest setting.
- Unbound's sideways stairs patch: steps that walk backwards or diagonally are written as the expansion's with the facing locked. The fastest diagonal
  ones (12 frames) run at the ordinary speed (16).

## Emerald hacks

The engine is built on Emerald, so an Emerald port is the engine's own Hoenn plus whatever the hack changed against the clean game (`upc/emerald*.py`). A clean Emerald changes nothing
but the prices, which are the GBA games'.

Carried: maps, layouts and tilesets (changed and new), warps, people, signs, hidden items, scripts, texts, movements, shops, wild Pokemon, trainers (teams, class, picture, music), stats,
moves, learnsets, evolutions, TMs, egg moves, names and descriptions, trainer classes, type chart, region map, places to wake up, starters, trades, start of a new game, songs, cries, and every
picture the original's source names (Pokemon, trainers, people, items, menus, title screen).

Not carried:

- Code. Menus, battle mechanics and features written in the hack's own machine code stay behind, and unlike with FireRed hacks nothing here moves small routines over. `upc-reports/audit.md`
  names every routine of the original that the hack changed, and every routine its scripts call.
- A script that the hack rewrote to run through its own code keeps the original's version when a fifth or more of what it leads to is such code. The report lists them.
- The Battle Frontier's trainers and Pokemon, contests, berries, decorations, match call, rematch teams, what Pickup finds, the lottery, move animations, battle scripts, growth rates, natures and
  field effects. The report says which of these the hack changed.
- New overworld people (numbers the original does not have) become a boy, and the report says so. Changed ones are carried.
- "Look" does nothing for Emerald hacks: they get the engine's menus, which are close to Emerald's.

Tried with: a clean Emerald, a hack made for the test with one change of each kind (`tools/harness/make_emerald_test.py`), and Better Pokemon Emerald v94. Better Emerald is nearly all code, so what
comes over is its tilesets and one map; its features do not. No large Emerald story hack has been tried.

Ash Gray's League admissions exam: the special that empties the party before the borrowed Pokemon are handed over (SetBattleTowerParty) is carried since 28 December 2026.
Games converted before that let you take the exam with your own team.

Followers (an option) go into their ball when a scene moves somebody, and stay there while the same Pokemon stands on the screen as a person on the map (`upc/follower_twin.py`;
checked in Ash Gray's scene with Pikachu in the tree). Which Pokemon a hack's own sprite shows comes from the cry its script plays, so a sprite nobody can talk to isn't recognised.

## Hacks compiled from source

A hack that was compiled from pret/pokefirered, pokeruby or pokeemerald has nothing where the original has it. The tool lines it up with the clean game, follows the addresses from there, and writes the same game down in the original's layout (`upc/source_game.py`). From then on it's converted like any other hack of that game, with the same limits.

- It knows FireRed and LeafGreen 1.0 and 1.1, Ruby and Sapphire 1.0, 1.1 and 1.2, and Emerald. If the author gave the game a code of its own, its header still says what it was compiled from. Ruby and Sapphire have no such line, so there the game code has to be the original's.
- Both compilers work: agbcc, and the newer GCC (`make modern`). For the newer one the tool fetches some notes once, about 2 MB.
- The author's own C code isn't carried, like with every hack. `upc-reports/audit.md` lists the routines he changed.
- What changed or is new has to fit in 16 MB. Games that replaced most of the original don't fit or can't be lined up, and are refused. Monomyth is one of those, and it gets the play rules instead (docs/GRAFT.md).
- Tested with hacks I compiled myself from FireRed, Ruby and Emerald, with both compilers: one that only moves everything (it comes out the same as the original game), and ones with changed Pokémon, moves, items, trainers, wild Pokémon, starters, scripts, texts, a map, a new person and another start. I built those and played their start, a script, a gift and a battle in an emulator. LeafGreen and Sapphire use the same code, and I only tried them with the original games compiled again. I haven't had a real hack of this kind that gets through yet.

