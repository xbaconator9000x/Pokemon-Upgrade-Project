# The command line

The same converter as the app, for a computer. CI uses this one too.

## What you need

- Linux, or Ubuntu inside WSL on Windows. I've only run it on Linux. macOS might work but I haven't tried it.
- Python 3.10 or newer, git, make, and the ARM build tools. `upc check-env` lists what's missing and gives you the install line
  for Debian or Ubuntu, macOS and Windows WSL. On Debian or Ubuntu it's:
  `sudo apt-get install build-essential git binutils-arm-none-eabi gcc-arm-none-eabi libnewlib-arm-none-eabi libpng-dev`
- Your own FireRed, LeafGreen, Ruby, Sapphire or Emerald game or hack as a plain `.gba` file (not a zip, not a patch), in English. For FireRed
  and LeafGreen it knows v1.0 and v1.1, for Ruby and Sapphire v1.0, v1.1 and v1.2. I've tried it on a lot of FireRed hacks, only a few Emerald ones, and
  one Ruby hack (Pokémon Snakewood). No real LeafGreen or Sapphire hack yet, just the original games and test hacks I made. Hacks compiled from the source of any of these games (pokefirered, pokeruby, pokeemerald) go through the same conversion, but I've only tested that with hacks I made myself. Hacks made with pokeemerald-expansion, and Pokémon Monomyth, keep their own engine and get the play rules instead (see [further down](#games-that-already-have-the-engine)).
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

## Saved settings, one-command upgrade and a window

```
python3 -m upc settings --shiny-odds 16 --keep B_SHOW_PARTNER_TARGET   # saved to ~/.config/upc/settings.json
python3 -m upc upgrade /path/to/your-hack.gba                            # port + build, ROM lands next to the original
python3 -m upc gui                                                       # small local page: pick a ROM, tick options, Upgrade
```

`upc settings` with no options shows what is saved. Options on the command line win over the saved ones. The window only
listens on your own computer and nothing is uploaded anywhere.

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

## Options

`python3 -m upc options` lists them all, the same ones the app has. You set one with `--option name=value`, like `--option play_rules=on` or `--option style=heart_soul`. If you name
another option next to a style, yours wins. `--look words` keeps your game's texts but has the expansion's screens, and `--look expansion` has the expansion's for both.

The export also replaces the expansion's newer values with whatever is in your ROM. That's what you want for a hack. A clean FireRed or LeafGreen ROM carries no songs or cries and renames
nothing, so it comes out as the original game's data on the new engine. To keep some of the expansion's values, use the single export flags instead of `port` (see [USING.md](USING.md)).

## Games that already have the engine

```
python3 -m upc rules GAME.gba NEW.gba
```

That puts Heart & Soul's play rules into a game made with pokeemerald-expansion 1.7 to 1.18, or into Pokémon Monomyth, and leaves the rest of it alone. Team Rocket Edition is the only real
hack made with the expansion that I've tried it on. I tested the other versions with games I built myself. A few rules are greyed out, like the level cap. [GRAFT.md](GRAFT.md) has the details.

## The source of an upgraded game

```
python3 -m upc source out_dir my-hack.zip
```

That's a copy with readable names (`MandarinIsland_Mart`, `FLAG_HIDE_ROUTE_1_AREA_2_PIKACHU`) and a short note above every map and script. It builds the exact same game. See [source.md](source.md).

## When it goes wrong

Every failure should say what it was and what to do. If it didn't, or you think the output is wrong, [open an issue](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/issues) and tell me:

- the game and version (the first line `port` prints), and the hack's name and version
- the full text of the last few lines it printed
- `upc-reports/export.json` and, if the build failed, `upc-reports/build.log`

Please don't attach the ROM. `python3 -m upc doctor your-hack.gba` is also worth running first. It writes nothing and tells you what in the ROM has no match in the expansion.
