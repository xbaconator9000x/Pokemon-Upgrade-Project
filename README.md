# Pokemon-Upgrade-Project

Upgrade your romhack to a superior engine!

I'm building a tool that takes a FireRed hack and moves it onto pokeemerald-expansion (in its FireRed mode), so you get
the newer engine without rebuilding your game by hand. It reads your ROM, writes what it understands into a copy of the
expansion, and you build that. It doesn't get everything across yet, so I've listed what does and doesn't below.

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

`export` exits with 1 if any trainer value couldn't be matched, even when everything else worked, so check the report.

What you lose without the extras:

- No pokefirered build (leave off `--decomp`): `resolve` is skipped, so no title screen, interface graphics, new game
  changes or rewritten engine text.
- No vanilla ROM either (leave off `--base`): songs your hack added still come across, but songs it edited in place and
  cries it replaced don't.

### 4. Build

```
cd ../expansion
make firered -j4
```

Your game is `pokefirered.gba`. The first build takes a while.

## What gets carried

By `export --all`:

- Maps: layouts, block data, connections, NPCs and objects, warps, triggers, signs, and the maps' tilesets.
- New maps your hack added, including their scripts, wild encounters and tilesets.
- Map scripts, in-game text and movement. Anything the translator doesn't understand is listed in the report.
- Trainers: parties, classes, AI, bag items, class names and prize money.
- Trainer front pictures, including new ones your hack added.
- Species stats, names, Pokedex text, height, weight, body colour and held items, for the original species.
- Stats, level-up moves, egg moves and evolutions for species your hack added, where the expansion has a species of the
  same name.
- Level-up moves, egg moves, TM/HM move lists, TM/HM and tutor compatibility, and evolutions.
- Moves: power, type, accuracy, PP, priority, effects, effect chances, King's Rock, names and descriptions.
- Items: prices, names, descriptions and icons. Ability names and descriptions.
- Species front and back pictures, palettes, party icons, footprints, picture sizes and offsets.
- Overworld sprite sheets.
- Wild encounters (grass, water, Rock Smash, fishing).
- Music: songs your hack added, and (with `--base`) songs it edited, copied byte for byte with their instruments.
- Cries (with `--base`): replaced cries for the original species.
- Town Map layout and map section names.

By `resolve` (needs the vanilla ROM and pokefirered build):

- Title screen graphics.
- Interface graphics your hack changed, such as the Pokedex, type icons and menus.
- Some new game changes: the ones it recognises are printed as `new game:` lines.
- Engine text your hack rewrote, where the expansion has a matching string.

## What doesn't get carried

- Custom code: new battle mechanics, engine features, inserted routines. This includes most of what CFRU style hacks add.
  `codediff` helps you find it, but you port it yourself.
- Pictures, cries, names and Pokedex text of species your hack added. Species with no namesake in the expansion, and
  extra forms that share a name, aren't carried at all.
- TM, HM and tutor compatibility for hacks with more than the original species (the expansion's lists are kept).
- Moves and items your hack added beyond the original ones, apart from references to ones the expansion has by name.
- Trainers added past the original 743 slots.
- Sound effects and sound driver changes.
- Trainer back pictures.
- Overworld sprite animations, species picture animations and Pokedex picture offsets.
- Item hold effects, field and battle use, and pockets.
- Move category, contest data, animations and the expansion's newer move fields.
- Town Map section positions and sizes, the dungeon layer and region map graphics.
- Interface art and text that `resolve` can't find or can't match. Check `resolve.json` for `skipped` and `not_located`.

The export also replaces the expansion's newer values with whatever is in your ROM. That's what you want for a hack, but
if you'd like to keep some of the expansion's values, run the single export flags instead of `--all`
(see [docs/USING.md](docs/USING.md)).

## How well it's been tested

CI builds vanilla FireRed from the decomp, exports it into the expansion, builds the result and boots it. I've also run
parts of this on a real hack (Jessie & James), including the music, cries and new trainer pictures. Interface graphics and
the Town Map layout haven't been through a real hack yet. LeafGreen and FireRed v1.1 have only had synthetic hacks.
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
- [docs/data_export.md](docs/data_export.md): the data tables and what CI proves about them
- [docs/music.md](docs/music.md): how songs and cries come across
- [docs/DESIGN.md](docs/DESIGN.md): the plan and what I've learned
- [docs/SCRIPT_COMMANDS.md](docs/SCRIPT_COMMANDS.md): FireRed and Emerald script commands compared
