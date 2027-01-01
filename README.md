# Upgrade Project app 1.18.1

The app takes a FireRed, LeafGreen, Ruby, Sapphire or Emerald game, or a hack of one, and moves it onto pokeemerald-expansion, all on your own device. Nothing gets uploaded.

New in 1.18.1: updated app icon. This is a visual update only; the converter works the same way.

New in 1.18: **hacks compiled from any of the five games, and Monomyth.**
- **Hacks compiled from the FireRed, LeafGreen, Ruby or Sapphire source** go through the normal upgrade now, like the Emerald ones already did, whichever compiler they were made with. What the author wrote in code doesn't come across, same as with every other hack, and the report lists it.
- **Pokémon Monomyth 1.0.** Its makers rewrote most of the engine, so moving it to another one would throw their work away. It keeps its engine and gets Heart & Soul's play rules instead: randomiser, Nuzlocke, difficulty and challenges. Pick the game and tap "Add the rules". It takes a minute or so, and old saves keep working. About a dozen of the rules are greyed out, like shiny odds, shop prices, experience and the level cap.

I tested the compiled hacks with ones I made myself from FireRed, Ruby and Emerald, in an emulator on a computer. I haven't had a real one yet, so if yours doesn't go through, send me the report. In Monomyth I tried the rules one by one, not a whole playthrough.

Other games that replaced most of the original, and games made with an expansion older than 1.7, still don't work.

New since 1.16: **games made with pokeemerald-expansion** 1.7 to 1.18, like Team Rocket Edition. They have the new engine already, so nothing gets converted and they get the play rules too. Hacks compiled from Emerald's source get upgraded like any other.

New since 1.15: the app tells you when there's a newer version. You can also check yourself with "App version" in the menu.

New since 1.14: **Play rules.** Turn it on under Options, The game, and your upgraded game asks how you want to play when you start a new one. It's the rules screen from Pokémon Heart & Soul:
- **Randomiser:** starters and gifts, wild Pokémon, trainers, moves, abilities, types, evolutions and items.
- **Nuzlocke:** first encounters, dupes and shiny clauses, nicknames, and a hard one that deletes your save when you lose.
- **Difficulty:** level caps from your game's own gym leaders, exp rate, no items in battle, and tougher trainer stats.
- **Challenges:** party limit, one type only, no healing at the Centre, dearer shops, mirror mode and more.

Open it again with SELECT in the game's options. Once you've started, most rules can only be loosened. It's off unless you pick it, and it's there for every kind of game the app takes.

The screen and the rules are Heart & Soul's code, which builds on TheXaman's and Modern Emerald. I fitted it to the newer engine and to any game that goes through. They're credited in the game's credits too.

I tried nearly every rule on FireRed and Snakewood, and the main ones on Emerald, Unbound and Radical Red, all in an emulator on a computer. I haven't tried a LeafGreen or Sapphire game with them, and nobody has played a whole game with them yet. If something's off, tap Save the report and send it to me.

New since 1.13: Pokémon Snakewood went through, the first real Ruby hack I've tried, and it turned up a lot.
- **Cutscenes move the right people.** When a hack had removed someone from a map, its scripts could move the wrong person. This one goes for Emerald hacks too.
- **Every Pokémon looks like your game's.** Ruby, Sapphire and Emerald hacks had their new sprites next to the engine's redrawn ones. Now they're all the game's own, like FireRed hacks already were. The same goes for names and descriptions.
- **Your own Pokémon listen to you.** In Ruby, Sapphire and Emerald games the ones you caught could ignore you until you had the badges. Now it's only traded ones, like the original.
- **Ruby and Sapphire look more like themselves:** what battles say, coloured text, the sign with a place's name, the opening, Pokédex entries and colours. About 15 maps were running bits of Emerald's scripts, and that's fixed.
- **A hack's own flags and variables** get a proper place in the save, and old saves carry them over.

A game you've already converted needs converting again to get these.

I compared Snakewood's opening, fights and maps with the original, ran about 2,600 of its scripts and moved a save across. I haven't played it through. No real LeafGreen or Sapphire hack yet.

New since 1.12:
- **Ruby and Sapphire.** Pick a Ruby or Sapphire game (1.0, 1.1 or 1.2) and it keeps its own Hoenn: maps, people, story, trainers, wild Pokémon, contests, title screen and Professor Birch's intro. The Battle Tower is Emerald's, the PokéNav has no Trainer's Eyes list, and the film before the title is Emerald's.
- **LeafGreen works properly.** It stays LeafGreen now, with its own title screen, and a hack's own title comes across.

New since 1.11:
- **Your hack's own menus come across.** The little boxes where you pick an answer were getting mixed up when a hack added its own or changed the words. Jessie & James' STEAL / BUY / QUIT box in the shops and Ash Gray's list of towns on the PC are right now. So is the Joyful Game Corner menu in plain FireRed.
- **The right items and Pokémon.** The berry powder shop in Cerulean handed over the wrong item, and the Pokémon on Birth Island wasn't set up as Deoxys. Both fixed, and the rock on Birth Island is told the right map.
- **The Trainer Fan Club in Saffron** gets its members right again.

A game you've already converted needs converting again to get these.

New since 1.10:
- **L and R work in battle.** With the button setting on HELP, which is how the game starts, L opened the help screen instead of the move info. Now L shows the move info and R throws the quick ball. The help screen still opens everywhere outside battle. A game you've already converted needs converting again, or you can change the button setting in its options.

New since 1.9:
- **Trade evolutions, under Options, Pokémon.** Pokémon that need a trade can evolve by level instead (37, or by levelling up with the item they'd be traded with), or with a Linking Cord from the shop. If your hack already changed how they evolve, that stays.

New since 1.8:
- **Save the source.** When a game's done you can also save it as files you can open and change: a zip with the whole pokeemerald-expansion project of your game. Maps, scripts, flags and pictures have readable names like `MandarinIsland_Mart`, and there's a short note above every map and script saying what it does. You need a computer to do anything with it. Start with `SOURCE_GUIDE.md`.
- **Names, under Options, Pokémon.** Pick Pikachu and Pokémon are written like Pikachu instead of PIKACHU. The companion app PokeDaisy should then show your party, bag, money and where you are by itself. I checked that against its code but haven't tried it in PokeDaisy yet.

The source has the hack's maps, text and art in it. Ask whoever made the hack before you share it.

New since 1.7: with followers on, your Pokémon goes back in its ball for story scenes, so no more two Pikachu in Ash Gray.

**Android:** download `Upgrade-Project.apk` and open it. It updates over the old one.

**Browser:** open <https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/>. To run it yourself, unzip `Upgrade-Project-web.zip`, run `python3 -m http.server 8000` in that folder and open `http://localhost:8000`.

You need your own hack as a `.gba` file and an untouched copy of the game it was made from. There's no game in the download.

Things to know:
- It takes 5 to 30 minutes and wants about 1.5 GB of free memory. If it gets cut off, open it again and press Carry on.
- Ash Gray has been converted start to finish on a real phone. Nobody has played a converted game through to the end yet, so keep your original ROM and save.
- [What doesn't come across yet](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/limits.md)

Only after a Hard Mode? There's a separate app for that: [Hard Mode Maker](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/downloads/HARD-MODE.md).

GCC and binutils are inside, under the GPL v3. [Their sources and my changes](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/APP.md#licences).
