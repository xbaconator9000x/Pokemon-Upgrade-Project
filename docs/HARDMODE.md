# Hard Mode Maker

A small app of its own next to the Upgrade Project. It takes a finished ROM and gives you a copy with harder trainers. No conversion, no original game to compare with, and it takes seconds instead of half an hour.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams] [--always-hard]

## What it takes

- FireRed, LeafGreen, Emerald, Ruby and Sapphire in English, and hacks of them. That includes hacks on CFRU, such as Radical Red and Unbound.
- Games built on pokeemerald-expansion, version 1.7 or later.

It can't read games that moved or renamed the usual tables beyond recognition (Pokémon Monomyth is one), or expansion games older than 1.7.

## Turning it on

The new game has **Hard Mode: Off / On** on its options screen, on the line that used to be Battle Style: Shift / Set. It's off until you turn it on, and you can change it whenever you like. Nothing is added to the save, so an old save works.

To the game it's still the same setting, so On also plays like Set (no free switch after a knockout) and Off plays like Shift.

If a game has no Battle Style line, or its code can't be split up safely, you get a copy that's always Hard. You can also ask for that yourself with `--always-hard`.

## What it changes

Each trainer gets a second, Hard team with its own battle items and AI. All of that goes in empty space in the ROM, next to the Normal trainers, which aren't touched. Scripts, maps, wild Pokémon and the save layout stay as they are.

The teams follow the same rules as Hard mode in the Upgrade Project ([TEAMS.md](difficulty/TEAMS.md)). FireRed's and Emerald's trainers have no place for natures, EVs or abilities, so hacks of those only get levels, moves, items, IVs and more Pokémon.

Some trainers stay as they were: entries that can't be read, expansion trainers who pick from a pool, and placeholder teams that a dozen or more trainers share.

## How it reads a game

`upc/hardrom/expansion.py` goes by no version's layout. The header says where the big tables are. Known names show how wide an entry is, and known numbers (Karate Chop's power, Bulbasaur's level 16 evolution) show where each value sits. Trainers are found as the longest run of entries that all point at Pokémon.

`upc/hardrom/gen3.py` uses the readers the converter already had. `upc/hardrom/write.py` builds the teams and writes them.

`upc/hardrom/switch.py` does the option. Every routine that reads the trainer table gets copied twice, one copy for each table, and its old place gets a jump to a few instructions that check the option and pick one. If a hack patched a routine so it jumps out to the hack's own code and back, that code is copied along with it.

## Building the app

    python3 app/tools/make_hard.py PYODIDE FONT.woff2 SITE
    KEYPASS=... app/android/build.sh SDK SITE KEYSTORE OUT.apk app/hardmode/android

The Android shell is the Upgrade Project's, with its own name, colours and icon.

## What was tested

- 15 ROMs, read back after writing: the teams are the ones that were meant, and nothing outside the trainers' entries and one empty stretch changed. They're FireRed 1.0 and 1.1, Emerald, Ash Gray, Rocket Edition, Jessie & James, Ghost Grey, Radical Red, Unbound, Team Rocket Edition (expansion 1.14.4) and plain expansion builds of 1.7.4, 1.9.4, 1.12.3, 1.15.2 and 1.18.0. `UPC_TEST_ROMS=folder python3 -m pytest tests/test_hardrom.py` runs this on your own.
- The option: battles in an emulator on expansion 1.7.4, 1.12.3 and 1.18.0 with it off and on, and the options screen in Ash Gray.
- The game's own code for making a trainer's team, run by itself on about 20 trainers each in FireRed, Emerald, Ash Gray, Rocket Edition, Ghost Grey, Radical Red and Unbound. Off gives the original team, On gives the Hard one.
- An Ash Gray save, loaded in the new game.
- Not tested: LeafGreen, Ruby and Sapphire, playing a whole game through, and playing Radical Red or Unbound with it. The Team Rocket Edition port has no Battle Style line, so it only gets the always Hard copy.
