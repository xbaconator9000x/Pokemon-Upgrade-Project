# Pokémon Upgrade Project

**Takes a GBA Pokémon game or ROM hack and moves it onto a newer game engine.**

You give it your ROM. It reads the maps, people, trainers, scripts, Pokémon, text, graphics and music out of it, writes them into a fresh copy of
[pokeemerald-expansion](https://github.com/rh-hideout/pokeemerald-expansion), and builds a new ROM from that. It's still your hack, just with a newer engine underneath.

It runs on your phone, in a browser or on a computer, and it's free. It works with English FireRed, LeafGreen, Ruby, Sapphire and Emerald, and hacks made from them.

**It's in open beta.** It doesn't get everything across yet, and I want to know what breaks. [Here's how you can help](#the-open-beta).

- **Android:** [download the APK](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/Upgrade-Project.apk) and open it. Android will ask if you want to allow installs from your browser or files app. You need Android 8 or newer and about 1.5 GB of free memory.
- **Browser:** [open the web app](https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/). There's nothing to install.
- **Computer:** [use the command line](docs/COMMAND_LINE.md).

There's no game in any of them. You need your own ROM.

## What it's for

A lot of great hacks are binary hacks. Somebody took a finished ROM and changed it byte by byte, so the game is stuck with the engine it was made on. If you want a newer battle engine, or the Pokémon and moves from later generations, you basically have to
rebuild the whole thing by hand in a source project. That's a massive job, and if the hack was never finished there's usually no source to pick up from either.

This does most of that rebuilding for you. There are three reasons you might want it:

- **To play an older hack with modern features.** It still has its own story, maps and look, but battles work like they do in the newer games.
- **To keep working on a hack.** You don't only get a ROM out of it, you also get a full source project with readable names and notes. So you can add to a game, fix it, or finish one that was never finished. If it isn't your hack, ask its author before you share anything.
- **To change how a game plays.** You can add a Pokémon that follows you, day and night, a Hard mode, a randomiser, a Nuzlocke and plenty more before you build it.

## What you get

Unless you turn them off or your hack does its own thing, an upgraded game has:

- the physical and special split, and the battle rules, moves and stats from the newest games
- hints for super effective moves, type icons for Pokémon you've seen, and move descriptions in battle
- a button that throws the last ball you used
- Exp. for the whole team, and for catching Pokémon
- running indoors, and no poison damage while you walk

The hack keeps its own text, menus, battle screens, title screen and start-up. Anything its author changed on purpose stays changed.

There's a lot more under Options. **Play rules** is the one I'd look at first. It's the rules screen from Pokémon Heart & Soul, with their randomiser, Nuzlocke, level caps and challenges. It's their code. I fitted it to the newer engine and to any game that goes through, so
the level caps come from your hack's own gym leaders and the randomiser uses the Pokémon your hack has. The **Heart & Soul style** sets a whole bunch of options at once so a game plays like theirs. It's still pokeemerald-expansion underneath, not their engine, and their Johto extras aren't in it.

## How to use it

1. Pick your hack. It has to be a plain `.gba` file, so unzip it or apply the patch first.
2. Pick an untouched copy of the game it was made from. The app tells you which one. It compares the two, and that's how it knows what the hack changed.
3. Get the new engine. That's about 60 MB from GitHub, and you only do it once.
4. Pick your options, or leave them as they are.
5. Tap Start. It takes 5 to 30 minutes depending on your device. If it gets cut off, it goes on from where it was.

When it's done you can save the game, see what came across and what didn't, and bring your old save file over. You can also open the game's source right there in the app, change what people say, trainers or scripts, and build it again.
[docs/source.md](docs/source.md) explains that part, including how to have GitHub build it for you. The source also opens in [PokéBacon Studio](https://github.com/xbaconator9000x/pokebacon-studio) if you want to change maps.

## What comes across

- **Maps:** layouts, tilesets, connections, warps, signs, people, objects, and any new maps the hack added.
- **Scripts and text:** what people say, what they do, triggers and movement.
- **Trainers:** teams, classes, items, prize money and pictures.
- **Pokémon, moves, items and abilities:** stats, learnsets, evolutions, TMs, Pokédex entries, prices, names, descriptions, pictures and most of what the hack made up itself.
- **Everything around them:** wild encounters, overworld sprites, the Town Map, the type chart, shiny odds, music and cries.
- **The hack's own look:** title screen, menus, battle messages, summary screen, team screen and Pokédex.

## What doesn't

- **Custom code.** This is the big one. If the author wrote a new battle mechanic or a whole new feature, I can only carry it over where I've taught the tool what it is. I've done a lot of that for hacks like Unbound and Radical Red, but a hack I've never seen will have things in it that I've never seen.
- **Things with no match in the new engine,** like a script command it can't read or a picture in a size it doesn't expect.
- **Everything at once in very big hacks.** A GBA game can only be 32 MB, so cries or extra Pokémon might have to stay behind.

You get a list of what was left out every time. [docs/limits.md](docs/limits.md) has the known limits, and [docs/gaps.md](docs/gaps.md) ranks what real hacks change that I don't carry yet.

Hacks that were made with pokeemerald-expansion already, like Team Rocket Edition, don't get converted because there's nothing to convert. The app puts the play rules into them instead. That also works for Pokémon Monomyth, which has its own engine.

## The open beta

I've tested this with a handful of hacks: Ash Gray, Unbound, Radical Red, Odyssey, Ghost Grey, Snakewood, two versions of Jessie & James, and the original games. They build, they start, and I've compared a lot of their maps, menus, scripts and battles with the originals. **None of them has been played through from start to finish.**
So you might run into something that's broken ten hours in. Keep your original ROM and a copy of your save. [docs/TESTED.md](docs/TESTED.md) has what was checked and when.

There are way more hacks out there than I can try, and they all do things differently. That's where you come in.

When an upgrade finishes, or doesn't, tap **Send to dev**. You can add what went wrong, or just send it as it is, because knowing that a hack went through without trouble is useful too. If you find a problem later while you're playing, use **Report a problem** in the menu.

The report has:

- the name of your ROM file, which game it was made from, and a fingerprint of the file (its SHA-1), so I know exactly which version of a hack it is
- what came across, what didn't and what it couldn't match
- the error and the end of the log
- your options, the app version, and what kind of device and browser you have
- whatever you wrote

It doesn't have the ROM or your save in it. Nothing gets sent until you tap Send, and you can read the whole thing first. Reports are [public issues here on GitHub](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/issues?q=label%3A%22beta+report%22), so don't put anything private in them.

You can also [open an issue](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/issues/new) yourself. Please don't attach ROMs or links to them.

## Only want a Hard mode?

There's a smaller app for that called Hard Mode Maker. It adds a Hard mode to a finished FireRed or Emerald hack, or a game made with pokeemerald-expansion, without converting anything. It takes a minute or two. Use it [in the browser](https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/hard-mode/) or get the
[Android app](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/Hard-Mode-Maker.apk). [docs/HARDMODE.md](docs/HARDMODE.md) explains how it picks the teams.

## PokeDaisy

[PokeDaisy](https://github.com/Daiuno/pokedaisy) should be able to read an upgraded game without a game kit, as long as you set Names to Pikachu under Options, Pokémon. I've checked that against the code of PokeDaisy 1.7.1, but not in PokeDaisy itself yet.

## More to read

- [docs/APP.md](docs/APP.md): how the app works and how to build it
- [docs/COMMAND_LINE.md](docs/COMMAND_LINE.md): the command line, its options and the tests
- [docs/USING.md](docs/USING.md): doing every step by hand
- [docs/source.md](docs/source.md): working on the source of an upgraded game
- [docs/GRAFT.md](docs/GRAFT.md): games that have the engine already
- [docs/limits.md](docs/limits.md) and [docs/gaps.md](docs/gaps.md): what's missing
- [docs/TESTED.md](docs/TESTED.md) and [docs/matrix.md](docs/matrix.md): what I've tested
- [docs/ci.md](docs/ci.md), [docs/data_export.md](docs/data_export.md), [docs/music.md](docs/music.md), [docs/DESIGN.md](docs/DESIGN.md), [docs/SCRIPT_COMMANDS.md](docs/SCRIPT_COMMANDS.md): how it's built

## Thanks

RHH for pokeemerald-expansion, pret for the decompilations, the Pokémon Heart & Soul team and TheXaman for the play rules, resetes12 for Modern Emerald, and the Pokémon Showdown team, whose random battle sets the Hard mode learns its roles and movesets from. Their licences are in [THIRD_PARTY.md](THIRD_PARTY.md).
