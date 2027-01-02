# Pokemon-Upgrade-Project

Upgrade your romhack to a superior engine!

I'm building a tool that takes a FireRed, LeafGreen, Ruby, Sapphire or Emerald game, or a hack of one, and moves it onto
[pokeemerald-expansion](https://github.com/rh-hideout/pokeemerald-expansion). You give it your ROM. It reads
it, writes what it understands into a fresh copy of the expansion, and builds that into a new ROM. You get the newer engine
without rebuilding your game by hand.

It doesn't get everything across yet. Custom code is the big one: new battle mechanics and inserted routines stay behind. I've
listed what comes across and what doesn't below, and the rest is in [docs/limits.md](docs/limits.md).

## The app

There's also an app that does all of this on your phone or in a browser, with nothing to install on a computer. You pick your hack
and an untouched copy of the game it was made from, and it does the rest on the device. Nothing gets uploaded. It takes 5 to 30
minutes, and if it gets cut off it carries on from where it was. Under Options you pick things like day and night, a Pokémon that follows you, battle rules and shiny odds. [docs/APP.md](docs/APP.md) has the details and how to build it. The rest of this page is for the command line.

Get it from the [app downloads and release notes](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/tree/downloads), or straight from here:

- **Android:** download [Upgrade-Project.apk](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/Upgrade-Project.apk) and open it. Android will ask if you want to allow installs from your browser or files app. You need Android 8 or newer and
  about 1.5 GB of free memory.
- **Browser:** open <https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/>. To run it yourself, unzip
  [Upgrade-Project-web.zip](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/Upgrade-Project-web.zip) into a folder, run
  `python3 -m http.server 8000` in there and open `http://localhost:8000`. Opening `index.html` straight from the folder doesn't work.

There's no game in either of them. You need your own ROM.

## Only want a Hard mode?

There's a second, smaller app for that: Hard Mode Maker. It takes a finished FireRed or Emerald hack, or a game built on pokeemerald-expansion, and adds a Hard Mode. The game asks if you want it when you start a new one, and you can turn it on and off in the options. It takes a minute or two, and nothing gets converted. See [docs/HARDMODE.md](docs/HARDMODE.md).

Use it in the [browser](https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/hard-mode/), or download the [Android app](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/raw/downloads/Hard-Mode-Maker.apk). It's separate from the Upgrade app, and everything happens on your own device.

## What you need

- Linux, or Ubuntu inside WSL on Windows. I've only run it on Linux. macOS might work but I haven't tried it.
- Python 3.10 or newer, git, make, and the ARM build tools. `upc check-env` lists what's missing and gives you the install line
  for Debian or Ubuntu, macOS and Windows WSL. On Debian or Ubuntu it's:
  `sudo apt-get install build-essential git binutils-arm-none-eabi gcc-arm-none-eabi libnewlib-arm-none-eabi libpng-dev`
- Your own FireRed, LeafGreen, Ruby, Sapphire or Emerald game or hack as a plain `.gba` file (not a zip, not a patch), in English. For FireRed
  and LeafGreen it knows v1.0 and v1.1, for Ruby and Sapphire v1.0, v1.1 and v1.2. I've tried it on a lot of FireRed hacks, only a few Emerald ones, and
  one Ruby hack (Pokémon Snakewood). No real LeafGreen or Sapphire hack yet, just the original games and test hacks I made. Hacks compiled from the source of any of these games (pokefirered, pokeruby, pokeemerald) go through the same conversion, but I've only tested that with hacks I made myself. Hacks made with pokeemerald-expansion, and Pokémon Monomyth, keep their own engine and get the play rules instead (see below).
- The internet the first time, and about 2 GB of disk. The tool downloads the expansion and pret/pokefirered, pret/pokeruby or pret/pokeemerald itself, builds the
  vanilla game it compares your hack against, and keeps all of that in a cache folder (`~/.cache/upc` on Linux) so the next
  conversion doesn't repeat it.

ROMs are never committed here and nothing gets uploaded.

## The three commands

```
git clone https://github.com/xbaconator9000x/Pokemon-Upgrade-Project
cd Pokemon-Upgrade-Project
python3 -m upc check-env
python3 -m upc port /path/to/your-hack.gba ~/my-port
```

`check-env` only reports. `port` does the lot, printing a line for each stage:

1. Works out which game and revision your ROM is.
2. Makes the expansion tree in your output folder, at the commit this tool is tested against, with my Quest Log and Help System packs.
3. Builds the matching vanilla game from pret's source (cached).
4. Exports your game into the tree, then runs the second pass (title screen, interface graphics, new game changes, engine text).
5. Builds it.
6. Prints a summary: what was carried, what wasn't, the size of the ROM and how much of the 32 MB is free.

Your game is `pokefirered-release.gba` in the output folder (`pokeleafgreen-release.gba` for LeafGreen, `pokeemerald-release.gba` for Emerald, Ruby and Sapphire). Run it in mGBA or on a flash
cart. The reports and build log are in `upc-reports/` in the same folder.

It builds the release version by default, because the developer build stops on a blue error screen when a hack's script does
something the old engine quietly ignored. Rocket Edition's hideout briefing does that. If you want the developer build, add `--dev`.

Flags:

- `--no-build`: stop after the export. You get the tree and the summary.
- `--keep-cries`: keep the expansion's own cries instead of carrying the hack's.
- `--keep-all-species`: keep every species the expansion has. Normally the families your hack has no member of are switched off,
  which saves about 10 KB each.
- `--dev`: the developer build.
- `--base`, `--map`, `--decomp`, `--expansion`: use a vanilla ROM and its linker map, a built pokefirered folder, or a local
  expansion checkout that you already have (the last three are for working offline).

If you want `upc` as a plain command, do `pip install .` inside a virtualenv (`python3 -m venv ~/upc-env`, then
`~/upc-env/bin/pip install .`). Installing straight into a system Python can be refused on newer Ubuntu and Debian.

Exit status is 0 for done, 1 for done with problems (listed in the summary), 2 for a bad input, 3 for a missing tool, no
internet, or no disk space.

## What comes across

None of the hack ports has been played through. See [How well it's been tested](#how-well-its-been-tested).

- Maps: layouts, block data, connections, NPCs and objects, warps, triggers, signs, tilesets, and new maps your hack added with
  their scripts and wild encounters.
- Map scripts, in-game text and movement. Whatever the translator doesn't understand is listed in the report.
- Trainers: parties, classes, AI, bag items, class names, prize money, front and back pictures.
- Species, moves, items and abilities, matched to the expansion by name. Stats, level-up and egg moves, evolutions, TM, HM and
  tutor lists, names, Pokedex text, pictures. Move power, type, accuracy, PP, priority, effects and descriptions. Item prices, names,
  descriptions and icons.
- Wild encounters, overworld sprites, the Town Map, the type chart and shiny odds, and enemy sprite elevation.
- Music your hack added or edited, and its cries (the cries are skipped with a warning if they would push the ROM past 32 MB).
- Title screen graphics, interface graphics your hack changed (Pokedex, type icons, menus), the start map for a new game, and
  engine text your hack rewrote where the expansion has a matching string.
- The hack's own look: battle messages, texts, spelling of names and letters, and its boot-up, main menu, START menu,
  team screen, summary screen, Pokedex, map name sign and the people in its credits. `--look words` keeps the texts but has the expansion's screens, `--look expansion` has the expansion's for both.

## Play rules

Turn on "Play rules" (`--option play_rules=on`) and a new game asks how you want to play, on the screen from Pokémon Heart & Soul: a randomiser, a Nuzlocke, level caps,
party limits, one type only and plenty more. You can open it again with SELECT in the game's options. Most rules can only be loosened once you've started, same as in Heart & Soul.
It's their code. I fitted it to the newer engine and to any game that goes through, so the level caps come from your hack's own gym leaders and the randomiser uses
the Pokémon your hack has. It's off unless you pick it.

### The Heart & Soul style

`--option style=heart_soul`, or "Style" at the top of the app's options, sets many options at once so a game plays like Heart & Soul: the play rules, followers, day and night by the clock,
their mix of battle rules (burns, sleep, critical hits and balls like in the GBA games), reusable TMs, a Linking Cord for trade evolutions and a few more. Name another option next to it and yours wins. It's still the newest
pokeemerald-expansion underneath, not their fork, and your game keeps its own story, menus and look. Their Johto extras, like the radio and the Bug Contest, aren't in it.

### Games that already have the engine

Some hacks, like Team Rocket Edition, were made with pokeemerald-expansion in the first place. There's nothing to convert there, but they don't have Heart & Soul's rules. This puts them in and leaves the rest of the game as it is:

```
python3 -m upc rules GAME.gba NEW.gba
```

The app does it too: pick the game and it offers "Add the rules". That only takes a minute or two. It's for games made with expansion 1.7 to 1.18. Team Rocket Edition is the only real hack I've tried it on. The other versions were tested with games I built myself. A few rules are greyed out, like the level cap. [docs/GRAFT.md](docs/GRAFT.md) has the details and what I've tested.

## What doesn't

- Custom code: new battle mechanics, engine features, inserted routines. That includes most of what CFRU style hacks add.
  `upc codediff` helps you find it, but you port it yourself.
- Anything in the summary's "Not carried" list for your ROM: script commands the translator can't read, moves or species with no
  match in the expansion, party entries that made no sense.
- Everything else known is in [docs/limits.md](docs/limits.md), and what real hacks change that I don't carry yet is ranked in
  [docs/gaps.md](docs/gaps.md).

The export also replaces the expansion's newer values with whatever is in your ROM. That's what you want for a hack. A clean
FireRed or LeafGreen ROM carries no songs or cries and renames nothing, so it comes out as the original game's data on the new
engine. To keep some of the expansion's values, use the single export flags instead of `port` (see
[docs/USING.md](docs/USING.md)).

## How well it's been tested

On 6 December 2026 I ran `upc port` from a fresh clone (installed with `pip install .` in a virtualenv), into an empty folder, on a
Linux container with 2 CPUs, then booted the release build in mGBA with automatic button presses. The Rocket Edition run also
started with an empty cache, so its time includes the downloads and the vanilla build:

| ROM | Whole run | Built ROM | What the boot check saw |
| --- | --- | --- | --- |
| Rocket Edition | 8 min | 17.6 MB of 32 MB (55%) | the new game intro, then the hideout |
| FireRed v1.1, clean | 5 min | 16.0 MB of 32 MB (50%) | the title screen, then the player's bedroom |

On 30 December 2026 I did the same with LeafGreen, Ruby and Sapphire. LeafGreen v1.0 and v1.1 built and booted, and so did Ash Gray moved into
LeafGreen's layout, which stands in for a LeafGreen hack. Ruby and Sapphire built too. I compared Ruby's opening with the original side by side up
to the bedroom, looked at a picture of nearly every map, ran a few thousand of its scripts without a crash, and played a Pokémon Contest to the end.
Nobody has played any of them through.

On 31 December 2026 Pokémon Snakewood went through, the first real Ruby hack. It turned up a pile of things the clean game never showed: people in cutscenes
mixed up, hack sprites next to the engine's redrawn ones, flags of its own landing in the wrong place. Those are fixed for every Ruby, Sapphire and Emerald
hack, not just this one. I compared its opening, fights and maps with the original, ran about 2,600 of its scripts, and moved a save across. I haven't played it through.

Earlier runs, built by hand on 5 December against a matching pokefirered build, got Odyssey 4.1.1, Ash Gray 4.5.3, Rocket Edition
and Unbound 2.1.1 to build and boot. The sizes in [docs/matrix.md](docs/matrix.md) are from those runs. Booting is the bar:
none of them has been played through, and some runs hit trouble after the first scenes (see
[docs/limits.md](docs/limits.md)). I haven't heard any of the sound.

CI runs the tests on every push, and builds vanilla FireRed from the decomp, exports it into the expansion, builds the result and
boots it. See [docs/ci.md](docs/ci.md).

## Something went wrong

Every failure should say what it was and what to do. If it didn't, or you think the output is wrong, open an issue at
https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/issues and tell me:

- the game and version (the first line `port` prints), and the hack's name and version
- the full text of the last few lines it printed
- `upc-reports/export.json` and, if the build failed, `upc-reports/build.log`

Please don't attach the ROM. `python3 -m upc doctor your-hack.gba` is also worth running first. It writes nothing and tells you
what in the ROM has no match in the expansion.

## Working on the source

An upgraded game is a full pokeemerald-expansion source tree, so you can go on from there instead of editing a ROM:

```
python3 -m upc source out_dir my-hack.zip
```

That's a copy with readable names (`MandarinIsland_Mart`, `FLAG_HIDE_ROUTE_1_AREA_2_PIKACHU`) and a short note above every map and script. It builds the exact
same game. In the app it's "Save the source".

You can also stay in the app: "Change the game" lets you search and change what people say, trainers, scripts and any other file, then builds the game again right on your phone. "Put it on GitHub" sets it up in a private repo of yours instead, so you can change it on your phone and GitHub builds the game. See [docs/source.md](docs/source.md). It has the hack's maps, text and art in it, so ask its author before you share it.

## PokeDaisy

[PokeDaisy](https://github.com/Daiuno/pokedaisy) can show an upgraded game's party, bag, money, place and battles by itself, with no game kit. It only knows the
game if its Pokemon are written like Pikachu instead of PIKACHU, so set Names to Pikachu under Options, Pokemon (`--option mon_names=modern`).
I checked that against PokeDaisy 1.7.1's code, not in PokeDaisy itself yet.

## Other commands

```
python3 -m upc doctor your-hack.gba [expansion-tree]
python3 -m upc inspect path/to/rom.gba
python3 -m upc extract path/to/rom.gba out/
python3 -m upc port-tree your-hack.gba path/to/expansion --decomp path/to/pokefirered
```

`doctor` is the dry run. `extract` writes JSON (species, moves, items, trainers, maps, scripts), translated scripts, free space, a
pointer index and a summary, with every record keeping its ROM offset. `port-tree` is the step by step version of `port`: export
and resolve into an expansion tree you made yourself, with no build. `codediff` and `battle-mode` are covered by `--help` and the docs.

## Tests

```
python3 -m pytest tests -q
```

You need pytest, plus `arm-none-eabi-objdump` for one test. Tests that need a ROM are skipped unless you point at one:

```
UPC_ROM_V10=/path/to/firered_v1.0.gba UPC_ROM_V11=/path/to/firered_v1.1.gba python3 -m pytest tests -q
```

## Docs

- [docs/USING.md](docs/USING.md): the manual version of the quick start
- [docs/limits.md](docs/limits.md): the known gaps
- [docs/gaps.md](docs/gaps.md): what real hacks change that isn't carried, ranked
- [docs/ci.md](docs/ci.md): what CI runs and how to set up the ROM token
- [docs/data_export.md](docs/data_export.md): the data tables and what CI proves about them
- [docs/music.md](docs/music.md): how songs and cries come across
- [docs/DESIGN.md](docs/DESIGN.md): the plan and what I've learned
- [docs/SCRIPT_COMMANDS.md](docs/SCRIPT_COMMANDS.md): FireRed and Emerald script commands compared

## Saved settings, one-command upgrade and a window

```
python3 -m upc settings --shiny-odds 16 --keep B_SHOW_PARTNER_TARGET   # saved to ~/.config/upc/settings.json
python3 -m upc upgrade /path/to/your-hack.gba                            # port + build, ROM lands next to the original
python3 -m upc gui                                                       # small local page: pick a ROM, tick options, Upgrade
```

`upc settings` with no options shows what is saved. Options on the command line win over the saved ones. The window only
listens on your own computer and nothing is uploaded anywhere.

## Thanks

RHH for pokeemerald-expansion, pret for the decompilations, the Pokémon Heart & Soul team and TheXaman for the play rules (randomiser, Nuzlocke, level caps and challenges), and the Pokémon Showdown team, whose random battle sets the Hard mode's team
builder learns its roles and movesets from. Their licence is in [THIRD_PARTY.md](THIRD_PARTY.md).
