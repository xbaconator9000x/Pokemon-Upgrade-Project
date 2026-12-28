# Hard Mode Maker

A small app of its own next to the Upgrade Project. It takes a finished ROM and gives you a copy with harder trainers. No conversion, no original game to compare with, and it takes seconds instead of half an hour.

    python3 -m upc hardmode GAME.gba OUT.gba [--same-teams]

## What it takes

- FireRed, LeafGreen, Emerald, Ruby and Sapphire in English, and hacks of them. That includes hacks on CFRU, such as Radical Red and Unbound.
- Games built on pokeemerald-expansion, version 1.7 or later.

It can't read games that moved or renamed the usual tables beyond recognition (Pokémon Monomyth is one), or expansion games older than 1.7.

## What it changes

Each trainer's team, battle items and AI. The teams go in empty space in the ROM. Scripts, maps, wild Pokémon and the save layout stay as they are, so an old save works in the Hard copy.

The teams follow the same rules as Hard mode in the Upgrade Project ([TEAMS.md](difficulty/TEAMS.md)). Two things are different:

- There's no Normal/Hard choice in the game. The copy is Hard, and your own file is Normal.
- FireRed's and Emerald's trainers have no place for natures, EVs or abilities, so hacks of those only get levels, moves, items, IVs and more Pokémon.

Some trainers stay as they were: entries that can't be read, expansion trainers who pick from a pool, and placeholder teams that a dozen or more trainers share.

## How it reads a game

`upc/hardrom/expansion.py` goes by no version's layout. The header says where the big tables are. Known names show how wide an entry is, and known numbers (Karate Chop's power, Bulbasaur's level 16 evolution) show where each value sits. Trainers are found as the longest run of entries that all point at Pokémon.

`upc/hardrom/gen3.py` uses the readers the converter already had. `upc/hardrom/write.py` builds the teams and writes them.

## Building the app

    python3 app/tools/make_hard.py PYODIDE FONT.woff2 SITE
    KEYPASS=... app/android/build.sh SDK SITE KEYSTORE OUT.apk app/hardmode/android

The Android shell is the Upgrade Project's, with its own name, colours and icon.

## What was tested

- 15 ROMs, read back after writing: the teams are the ones that were meant, and nothing outside the trainers' entries and one empty stretch changed. They're FireRed 1.0 and 1.1, Emerald, Ash Gray, Rocket Edition, Jessie & James, Ghost Grey, Radical Red, Unbound, Team Rocket Edition (expansion 1.14.4) and plain expansion builds of 1.7.4, 1.9.4, 1.12.3, 1.15.2 and 1.18.0. `UPC_TEST_ROMS=folder python3 -m pytest tests/test_hardrom.py` runs this on your own.
- Battles in an emulator on FireRed, expansion 1.7.4 and 1.18.0. On 1.18.0 the game also made every trainer's team once.
- An Ash Gray save, loaded in the Hard copy.
- Not tested: LeafGreen, Ruby and Sapphire, playing a whole game through, and battles in Radical Red and Unbound.
