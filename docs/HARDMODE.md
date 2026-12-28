# Hard Mode Maker

A small app of its own next to the Upgrade Project. It takes a finished ROM and gives you a copy with harder trainers. No conversion, no original game to compare with, and it takes seconds instead of half an hour.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams] [--always-hard]

## What it takes

- FireRed, LeafGreen, Emerald, Ruby and Sapphire in English, and hacks of them. That includes hacks on CFRU, such as Radical Red and Unbound.
- Games built on pokeemerald-expansion, version 1.7 or later.

It can't read games that moved or renamed the usual tables beyond recognition (Pokémon Monomyth is one), or expansion games older than 1.7.

## Turning it on

Start a new game and it asks if you want Hard Mode, as soon as you can walk. After that there's a **Hard Mode: Off / On** line on the options screen, so you can change your mind whenever you like.

That line replaces Button Mode. The game now always acts as if the buttons were set to LR, so L=A is gone, and so is FireRed's help screen on L and R. Battle Style is left alone.

Nothing is added to the save, so an old save works. Check the option when you load one: if Button Mode was on LR, Hard Mode starts out on.

Some games have no Button Mode line I can use (Unbound has its own options screen). Those get the switch on the Battle Style line instead, where On also plays like Set and Off like Shift, and a new game doesn't ask. If there's no Battle Style line either, or the code can't be split up safely, you get a copy that's always Hard. You can also ask for that yourself with `--always-hard`.

## What it changes

Each trainer gets a second, Hard team with its own battle items and AI. All of that goes in empty space in the ROM, next to the Normal trainers, which aren't touched. Scripts, maps, wild Pokémon and the save layout stay as they are.

The teams follow the same rules as Hard mode in the Upgrade Project ([TEAMS.md](difficulty/TEAMS.md)). FireRed's and Emerald's trainers have no place for natures, EVs or abilities, so hacks of those only get levels, moves, items, IVs and more Pokémon.

Some trainers stay as they were: entries that can't be read, expansion trainers who pick from a pool, and placeholder teams that a dozen or more trainers share.

## How it reads a game

`upc/hardrom/expansion.py` goes by no version's layout. The header says where the big tables are. Known names show how wide an entry is, and known numbers (Karate Chop's power, Bulbasaur's level 16 evolution) show where each value sits. Trainers are found as the longest run of entries that all point at Pokémon.

`upc/hardrom/gen3.py` uses the readers the converter already had. `upc/hardrom/write.py` builds the teams and writes them.

`upc/hardrom/switch.py` does the option. Every routine that reads the trainer table gets copied twice, one copy for each table, and its old place gets a jump to a few instructions that check the option and pick one. The question is an extra script on the map a new game starts on. If a hack patched a routine so it jumps out to the hack's own code and back, that code is copied along with it.

## Building the app

    python3 app/tools/make_hard.py PYODIDE FONT.woff2 SITE
    KEYPASS=... app/android/build.sh SDK SITE KEYSTORE OUT.apk app/hardmode/android

The Android shell is the Upgrade Project's, with its own name, colours and icon.

## What was tested

- 15 ROMs, read back after writing: the teams are the ones that were meant, and nothing outside the trainers' entries and one empty stretch changed. They're FireRed 1.0 and 1.1, Emerald, Ash Gray, Rocket Edition, Jessie & James, Ghost Grey, Radical Red, Unbound, Team Rocket Edition (expansion 1.14.4) and plain expansion builds of 1.7.4, 1.9.4, 1.12.3, 1.15.2 and 1.18.0. `UPC_TEST_ROMS=folder python3 -m pytest tests/test_hardrom.py` runs this on your own.
- The new game question and the options screen, in an emulator: FireRed, Emerald, Radical Red, Ghost Grey and expansion 1.7.4, 1.12.3 and 1.18.0. The question alone in Ash Gray, Rocket Edition and Jessie & James.
- Every jump the switch adds, run with it off and on in 12 games: off goes to the Normal trainers, on to the Hard ones. Whole battles with it off and on were in version 1.1, on the same three expansion versions, when the switch was still on Battle Style.
- The game's own code for making a trainer's team, run by itself on about 20 trainers each in FireRed, Emerald, Ash Gray, Rocket Edition, Ghost Grey, Radical Red and Unbound. Off gives the original team, On gives the Hard one.
- An Ash Gray save, loaded in the new game.
- Not tested: LeafGreen, Ruby and Sapphire, playing a whole game through, and playing Radical Red or Unbound with it. The Team Rocket Edition port has neither line, so it only gets the always Hard copy. Expansion versions between the ones above may end up on the Battle Style line.
