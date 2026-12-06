# Pokemon-Upgrade-Project

Upgrade your romhack to a superior engine!

I'm building a tool that takes a FireRed hack and moves it onto pokeemerald-expansion (in its FireRed mode), so you get
the newer engine without rebuilding your game by hand. It reads your ROM, writes what it understands into a copy of the
expansion, and you build that. It doesn't get everything across yet, so I've listed what does and doesn't below, with the
rest in [docs/limits.md](docs/limits.md).

## Where it stands

My ports of Pokemon Odyssey, Ash Gray, Rocket Edition and Unbound export, resolve, build and boot. Booting is the bar:
none of them has been played through. Species, moves, items and abilities are matched to the expansion by name, so a hack
that renumbers them or adds later generations still points at the right thing where the expansion has that name. Title
screens are carried all or nothing: a title picture, its palette and its tilemap arrive together, or the expansion keeps
all three.

## Quick start

You need:

- Python 3.10 or newer. No Python packages.
- git and the ARM toolchain. On Debian or Ubuntu:
  `sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-arm-none-eabi libpng-dev`
- Your own FireRed (or LeafGreen) hack, and the vanilla ROM it was built on (same game, same revision).
- A built copy of [pret/pokefirered](https://github.com/pret/pokefirered) for that same game and revision. Follow their
  `INSTALL.md`. This is only for the `resolve` step. You can skip it, and I explain what you lose below.

ROMs are never committed here and nothing gets uploaded.

### 1. Get this project and a fresh expansion

The exporter is tested against one expansion commit, so use that one. Start with a fresh checkout, because the export
overwrites data and art in it.

```
git clone https://github.com/xbaconator9000x/pokemon-upgrade-project
base=$(cat pokemon-upgrade-project/packs/quest_log/expansion/BASE_COMMIT)
git init expansion && cd expansion
git fetch --depth 1 https://github.com/rh-hideout/pokeemerald-expansion.git "$base"
git checkout FETCH_HEAD
```

Then, still inside `expansion`, add my two packs. They put back the Quest Log and the Help System, which the expansion
doesn't have. They're optional, but my checks run with both.

```
P=../pokemon-upgrade-project/packs
git apply --whitespace=nowarn $P/quest_log/expansion/hooks.patch
cp -r $P/quest_log/expansion/new/. .
git apply --whitespace=nowarn $P/help_system/expansion/hooks.patch
cp -r $P/help_system/expansion/new/. .
xargs -a $P/help_system/expansion/delete.txt -I{} rm -f "{}"
cd ../pokemon-upgrade-project
```

### 2. Doctor: see what will and won't make it

```
python3 -m upc doctor /path/to/hack.gba ../expansion
```

It writes nothing. It lists the tables it found, anything in your ROM with no match in the expansion, and signs of custom
code. Exit status 1 means something would be lost. A clean vanilla ROM gets that too, because of a few trainer entries
the expansion has no name for.

### 3. Port it

```
python3 -m upc port /path/to/hack.gba ../expansion --base /path/to/vanilla.gba --decomp /path/to/pokefirered
```

That runs `export --all` and then `resolve`, and finishes by telling you how to build. It picks the right linker map in
your pokefirered folder from the hack's game and revision (`pokefirered.map`, `pokefirered_rev1.map`,
`pokeleafgreen.map` or `pokeleafgreen_rev1.map`). Reports and logs land in `upc-reports/<rom name>/`. If an input is
wrong it says so before touching the expansion. Exit status is 0 for done, 1 for done with problems, 2 for bad input.

If you'd rather run the two steps yourself:

```
python3 -m upc export /path/to/hack.gba ../expansion --all --base /path/to/vanilla.gba --report export.json
python3 -m upc resolve /path/to/hack.gba ../expansion --base /path/to/vanilla.gba \
    --map /path/to/pokefirered/pokefirered.map --report resolve.json
```

`export` exits with 1 only if a step failed (the report names it). Trainer values that couldn't be matched are listed in the report and as a warning, and the exit status stays 0.

What you lose without the extras:

- No pokefirered build (leave off `--decomp`): `resolve` is skipped, so no title screen, interface graphics, new game
  changes or rewritten engine text.
- No vanilla ROM either (leave off `--base`): songs your hack added still come across, but songs it edited in place and
  its cries don't.

### 4. Build

```
cd ../expansion
make firered -j4
```

Your game is `pokefirered.gba`. For a LeafGreen hack run `make leafgreen -j4` instead (`upc port` says which); the result is
`pokeleafgreen.gba`. A LeafGreen ROM built with `make firered` comes out as a FireRed game, title screen included. The first
build takes a while.

That is a developer build: when a hack's script does something the old engine quietly ignored (moving an object that is not
there, say), it stops on a blue error screen. Start continues it. To play, build `make firered RELEASE=1 -j4` instead; the
result is `pokefirered-release.gba` and the error screens are off. Rocket Edition's hideout briefing is an example: the dev build
stops there, the release build runs the whole scene.

## What gets carried

By `export --all`:

- Maps: layouts, block data, connections, NPCs and objects, warps, triggers, signs, and the maps' tilesets.
- New maps your hack added, including their scripts, wild encounters and tilesets.
- Map scripts, in-game text and movement. Anything the translator doesn't understand is listed in the report.
- Trainers: parties, classes, AI, bag items, class names and prize money.
- Trainer front pictures, including new ones your hack added, and trainer back pictures (the player, Pokedude, Old Man).
- Species, moves, items and abilities, identified by name.
- Species stats, level-up moves, egg moves and evolutions, including added species the expansion has under the same name.
- Species names, Pokedex text, height, weight, body colour, held items and pictures, for FireRed's own species ids.
- TM and HM move lists, TM, HM and tutor compatibility (not for hacks with more species than FireRed).
- Moves: power, type, accuracy, PP, priority, effects, effect chances, King's Rock, names and descriptions.
- Items: prices, names, descriptions and icons. Ability names and descriptions.
- Overworld sprite sheets.
- Wild encounters (grass, water, Rock Smash, fishing).
- Music: songs your hack added, and (with `--base`) songs it edited, copied byte for byte with their instruments.
- Cries (with `--base`): the hack's own cries, placed on the expansion species of the same name, including later
  generations. If they would push the ROM past 32 MB, none are carried and the export warns you.
- Town Map layout and map section names.
- Game rules the hack changed in data or one constant: the type chart and type names, shiny odds, and enemy sprite elevation. Only
  what differs from retail is written. See [docs/gaps.md](docs/gaps.md) for what real hacks change that is still not carried.

By `resolve` (needs the vanilla ROM and pokefirered build):

- Title screen graphics.
- Interface graphics your hack changed, such as the Pokedex, type icons and menus.
- Some new game changes: the ones it recognises are printed as `new game:` lines.
- Engine text your hack rewrote, where the expansion has a matching string.

## What doesn't get carried

The big one is custom code: new battle mechanics, engine features and inserted routines, which includes most of what CFRU
style hacks add. `codediff` helps you find it, but you port it yourself. The full list of known gaps is in
[docs/limits.md](docs/limits.md).

The export also replaces the expansion's newer values with whatever is in your ROM. That's what you want for a hack, but
if you'd like to keep some of the expansion's values, run the single export flags instead of `--all`
(see [docs/USING.md](docs/USING.md)).

## How well it's been tested

CI builds vanilla FireRed from the decomp, exports it into the expansion, builds the result and boots it. A clean FireRed
or LeafGreen ROM carries no songs or cries and renames nothing.

The hack ports were last built on 5 December 2026 against a matching pokefirered build, and booted in mGBA with automatic
button presses:

| Hack | Built ROM (of 32 MB) | What the boot check saw |
| --- | --- | --- |
| Odyssey 4.1.1 | 87% | opening warnings, then its first map |
| Ash Gray 4.5.3 | 82% | the new game intro, then the bedroom |
| Rocket Edition | 85% | the new game intro, then the hideout briefing |
| Unbound 2.1.1 | 98% | the new game intro, then a mostly black first scene |

Some of those runs also ran into trouble after that point; see [docs/limits.md](docs/limits.md).

Expect rough edges, and send me the doctor output when you hit one.

## Other commands

```
python3 -m upc inspect path/to/rom.gba
python3 -m upc extract path/to/rom.gba out/
```

`extract` writes JSON (species, moves, items, trainers, maps, scripts), translated scripts, free space, a pointer index
and a summary. Every record keeps its ROM offset. `codediff` and `battle-mode` are covered by `--help` and the docs.

## Tests

```
python3 -m pytest tests -q
```

You need pytest, plus `arm-none-eabi-objdump` for one test. Tests that need a ROM are skipped unless you point at one:

```
UPC_ROM_V10=/path/to/firered_v1.0.gba UPC_ROM_V11=/path/to/firered_v1.1.gba python3 -m pytest tests -q
```

## Docs

- [docs/USING.md](docs/USING.md): the longer version of the quick start
- [docs/limits.md](docs/limits.md): the known gaps
- [docs/data_export.md](docs/data_export.md): the data tables and what CI proves about them
- [docs/music.md](docs/music.md): how songs and cries come across
- [docs/DESIGN.md](docs/DESIGN.md): the plan and what I've learned
- [docs/SCRIPT_COMMANDS.md](docs/SCRIPT_COMMANDS.md): FireRed and Emerald script commands compared
