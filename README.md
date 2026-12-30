# Upgrade Project app 1.13

The app takes a FireRed, LeafGreen, Ruby, Sapphire or Emerald game, or a hack of one, and moves it onto pokeemerald-expansion, all on your own device. Nothing gets uploaded.

New in this one:
- **Ruby and Sapphire.** Pick a Ruby or Sapphire game (1.0, 1.1 or 1.2) and it keeps its own Hoenn: maps, people, story, trainers, wild Pokémon, contests, title screen and Professor Birch's intro. The Regi tombs, turning gates and Mauville's switches work the way Ruby had them. Old saves can be converted too.
- **LeafGreen works properly.** The app used to turn a LeafGreen game into FireRed. Now it stays LeafGreen, with its own title screen, and a hack's own title comes across. LeafGreen 1.1 and FireRed 1.1 go through the same steps.

I haven't tried a real LeafGreen, Ruby or Sapphire hack yet. I tested the original games and test hacks I made, and I haven't played any of them through. If you try one and something's off, tap Save the report and send it to me.

What's different in Ruby and Sapphire: the Battle Tower is Emerald's, the PokéNav has no Trainer's Eyes list, and the film before the title is Emerald's.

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
