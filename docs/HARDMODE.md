# Hard Mode Maker

A small app of its own next to the Upgrade Project. It takes a finished ROM and gives you a copy with harder trainers. No conversion, no original game to compare with, and it takes seconds instead of half an hour.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams] [--always-hard]

## What it takes

- FireRed, LeafGreen, Emerald, Ruby and Sapphire in English, and hacks of them. That includes hacks on CFRU, such as Radical Red and Unbound.
- Games built on pokeemerald-expansion, version 1.7 or later.

It can't read games that moved or renamed the usual tables beyond recognition (Pokémon Monomyth is one), or expansion games older than 1.7.

## Turning it on

Start a new game and it asks if you want Hard Mode, as soon as you can walk. After that there's a **Hard Mode: Off / On** line on the options screen, so you can change your mind whenever you like.

It's a line of its own, above Cancel. The other lines sit a little closer together to make room, and they all still do what they did.

In FireRed and LeafGreen games the help screen on L and R starts out off, because Button Mode starts on LR. Set it to HELP if you want it back.

The setting is one bit in the save that the games don't use, so an old save works and starts with Hard Mode off.

Some hacks have an options screen of their own, with pages, scrolling or icons, and no two are alike. Those get **a small page in front of it** instead. Choose Option in the START menu and it shows Game options, Hard Mode: Off / On, and Back. Game options opens the hack's own screen, just as it was. The page draws itself and only needs the hack to have an Option entry in its START menu, so it doesn't care how the rest is made.

A few games already have a difficulty setting of their own, but hardly any teams for it (Team Rocket Edition has 39). There I fill in **the game's own Hard** and leave its menus alone. The Hard teams it already has stay.

If none of that works out, the switch takes over the Button Mode or Battle Style line, and if the code can't be split up safely you get a copy that's always Hard. You can also ask for that yourself with `--always-hard`.

## What it changes

Each trainer gets a second, Hard team with its own battle items and AI. All of that goes in empty space in the ROM, next to the Normal trainers, which aren't touched. Scripts, maps, wild Pokémon and the save layout stay as they are.

The teams follow the same rules as Hard mode in the Upgrade Project ([TEAMS.md](difficulty/TEAMS.md)). FireRed's and Emerald's trainers have no place for natures, EVs or abilities, so hacks of those only get levels, moves, items, IVs and more Pokémon.

Some trainers stay as they were: entries that can't be read, expansion trainers who pick from a pool, and placeholder teams that a dozen or more trainers share.

## How it reads a game

`upc/hardrom/expansion.py` goes by no version's layout. The header says where the big tables are. Known names show how wide an entry is, and known numbers (Karate Chop's power, Bulbasaur's level 16 evolution) show where each value sits. Trainers are found as the longest run of entries that all point at Pokémon.

`upc/hardrom/gen3.py` uses the readers the converter already had. `upc/hardrom/write.py` builds the teams and writes them.

`upc/hardrom/switch.py` does the option. Every routine that reads the trainer table gets copied twice, one copy for each table, and its old place gets a jump to a few instructions that check the option and pick one. If a hack patched a routine so it jumps out to the hack's own code and back, that code is copied along with it. The question is an extra script on the map a new game starts on.

`upc/hardrom/menu.py` adds the line. It finds every routine of the options screen and copies the lot to free space, and the copy draws its lines and reads its keys through the small program in `tools/hardmenu/menu.c`. `python3 tools/hardmenu/build.py` compiles that one. The page is `tools/hardmenu/page.c`: `menu.py` finds the routine behind Option in the START menu's list, and swaps the screen it opens for the page. The page's setting is kept in a byte of the Pokédex's part of the save that the games never read, because hacks do use the spare bits by the options.

Games compiled from the decompilation with tables of their own (other Pokémon in another order, entries of another width) are read by `upc/hardrom/shape.py`. It finds each table by what it looks like, and uses the names many games share to work out where each value sits. Monomyth is one.

## Building the app

    python3 app/tools/make_hard.py PYODIDE FONT.woff2 SITE
    KEYPASS=... app/android/build.sh SDK SITE KEYSTORE OUT.apk app/hardmode/android

The Android shell is the Upgrade Project's, with its own name, colours and icon.

## What was tested

- 15 ROMs, read back after writing: the teams are the ones that were meant, and nothing outside the trainers' entries and one empty stretch changed. They're FireRed 1.0 and 1.1, Emerald, Ash Gray, Rocket Edition, Jessie & James, Ghost Grey, Radical Red, Unbound, Team Rocket Edition (expansion 1.14.4) and plain expansion builds of 1.7.4, 1.9.4, 1.12.3, 1.15.2 and 1.18.0. `UPC_TEST_ROMS=folder python3 -m pytest tests/test_hardrom.py` runs this on your own.
- The new line, in an emulator: moving on and off it both ways, switching it, the lines around it, leaving and coming back. FireRed 1.0 and 1.1, Emerald, Ash Gray, Rocket Edition, Jessie & James, Ghost Grey and expansion 1.7.4, 1.12.3 and 1.18.0.
- The page, in an emulator: Radical Red, Unbound, Pokémon Monomyth and a Jessie & James style hack with renamed options. Switching it, going back, opening the game's own options and coming back from there, and the question at the start.
- Team Rocket Edition's own code for picking a trainer's set, run for all 2,858 trainers: Normal and Easy give what they gave before, and Hard gives the new teams.
- Every jump the switch adds, run with it off and on in 12 games: off goes to the Normal trainers, on to the Hard ones. And a whole battle's start on expansion 1.12.3: Roxanne has levels 12, 12 and 15 with it off, 13, 13 and 17 with it on.
- The game's own code for making a trainer's team, run by itself on about 20 trainers each in FireRed, Emerald, Ash Gray, Rocket Edition, Ghost Grey, Radical Red, Unbound and Monomyth. Off gives the original team, On gives the Hard one.
- An Ash Gray save, loaded in the new game.
- Not tested: LeafGreen, Ruby and Sapphire, playing a whole game through, and playing Radical Red or Unbound with it.
