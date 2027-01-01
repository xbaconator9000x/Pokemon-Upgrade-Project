# Play rules for games that already have the engine

A game that was compiled from pokeemerald-expansion (Team Rocket Edition is one) has nothing to convert. Moving it to a newer engine would lose whatever its author wrote himself. What it doesn't have is Heart & Soul's play rules: the randomiser, the Nuzlocke, the difficulty and the challenges.

```
python3 -m upc rules GAME.gba NEW.gba
```

puts them into the finished ROM and leaves the rest alone. A new game asks for the rules after the game's own intro. Later, SELECT on the options screen opens them. Old saves go on working.

It works for games made with expansion 1.7 to 1.18. The first time takes about 10 minutes, because it fetches that version of the engine and builds it. After that it takes about half a minute. `upc upgrade` does the same by itself when you give it such a game.

## How it works

1. **Which engine.** The ROM's header says which version it was made from (`RHHEXP`). Games made with 1.11 lost that header when they were linked, so they're told by the names in their tables, and the tool takes 1.11.4 for them. The tool also tries which settings give the species table the shape it has in the ROM.
2. **Where everything is.** That version is built and lined up with the game (`upc/lineup.py`, `upc/graft_names.py`). Routines are matched by their instructions with the addresses left out. Every matched routine then tells where the things it names are, and those lead to the next ones.
3. **The rules.** The same source as in a converted game (`upc/data/play_rules`) is compiled against that version, with a small layer on top (`upc/data/graft`).
4. **Hanging it in.** The code goes into empty space of the ROM, about 34 KB. The first bytes of about 40 routines become a jump to it, and it goes on to the original. Four script commands and two specials are swapped in their tables. Nothing else in the ROM changes.

What the author changed is read from the ROM and not assumed: how many species and items there are, the numbers of the bag pockets, the numbers of a Pokémon's data fields, the TMs and HMs, who the scripts give away, and how the save is laid out.

The rules are kept in the save, in bytes no block uses. They add up to zero, so a checksum that covers them still comes out right. The original game can open such a save too.

If a routine can't be found or can't be hooked safely, its rule is greyed out on the screen and the tool says which one. If something is missing that everything needs, it stops and says why.

The app can't build an engine, so it goes by a print of that build instead (docs/APP.md). On the same game both give the same result, apart from the order of a few strings.

## What is greyed out everywhere

- Level cap: the tool would need to know the order of the bosses.
- Item drops, random items, random ways to evolve and forced nicknames: these have no hook yet.
- Field poison, in games where poison does nothing outside battle.
- Random types and equal stats, in games made with 1.7 to 1.12. In 1.7 the shiny odds too.

## Good to know

- The boxes are the game's own. If you take a dead Pokémon out of the PC, or more than your party limit, they are put back when you close it.
- Pokémon the author made himself can turn up in the randomiser if they have a Pokédex number of their own and moves to learn. Bosses and special versions of a Pokémon don't turn up, but they do get swapped for others.
- A text that names a gift in plain words still says the old name. The picture, the cry and names filled in by the script are right.

## Tested

In an emulator, on Team Rocket Edition 3.0.6 (English), on a plain build of 1.14.4, and on a small test hack I compiled with each of 1.7.4, 1.8.6, 1.9.4, 1.10.3, 1.11.4, 1.12.3, 1.13.4, 1.15.3, 1.16.4, 1.17.3 and 1.18.1. On the test hacks a script checks a new game with the rules screen, gifts, wild, fixed and trainer Pokémon, moves, abilities, evolution, prices, EVs, the party limit, EXP, a battle, and a save that is loaded again. On Team Rocket Edition: the intro up to the starter, the rules screen in a new game and from the options, saving and loading in both directions, and each rule by itself: random starters, gifts, wild, fixed and trainer Pokémon, moves, types, abilities, type chart, evolutions and eggs; Nuzlocke deaths, the one catch per area, the refused ball and the wiped save; party limit, EXP, IVs and EVs, items in battle, running away, healing, prices, one type only, equal stats, evolution limit and mirror.

Some of these (prices, revives, vitamins, level-up moves, eggs, surfing without the move) were checked by calling the game's own routine and not by playing up to that point.

Not tested: a whole playthrough, a real phone or console, shiny odds over a long run, and any other real hack made with the expansion. Games made with an expansion older than 1.7 don't say which one they have, so they're refused.
