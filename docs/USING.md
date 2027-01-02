# Using the exporter with your own ROM

This takes a FireRed ROM (vanilla or a data hack) and a checkout of pokeemerald-expansion, and carries the ROM's gameplay
data and maps into the expansion's FRLG mode so that `make firered` builds a game with that content. Bring your own legally
obtained ROM. Nothing here ships a ROM and nothing uploads one.

## What you need

- Python 3.10 or newer (no other packages).
- The ARM toolchain the expansion needs: `gcc-arm-none-eabi`, `binutils-arm-none-eabi`, `libnewlib-arm-none-eabi`, `libpng-dev`
  (on Debian or Ubuntu: `sudo apt-get install gcc-arm-none-eabi binutils-arm-none-eabi libnewlib-arm-none-eabi libpng-dev`).
- A FireRed or LeafGreen ROM (BPRE or BPGE, any revision). Hacks work when their data tables keep the usual structure; a
  table moved to free space is followed when the ROM points at the new copy. See `upc doctor` below.

The short version is in [COMMAND_LINE.md](COMMAND_LINE.md): `upc port` does everything on this page in one go (it makes the tree, gets a vanilla base, exports, resolves and builds). This page is the manual version. `upc port-tree ROM TREE` runs just the export and resolve steps into a tree you made yourself.

## 1. Get the expansion at the pinned commit and apply the two packs

The exporter and the packs are tested against one commit, recorded in `packs/quest_log/expansion/BASE_COMMIT`. Use it.
The Quest Log pack and the Help System pack add the two FireRed features the expansion lacks; both are optional for the
export, but the project's checks run with both applied.

```
git clone https://github.com/xbaconator9000x/pokemon-upgrade-project
base=$(cat pokemon-upgrade-project/packs/quest_log/expansion/BASE_COMMIT)
git init expansion && cd expansion
git fetch --depth 1 https://github.com/rh-hideout/pokeemerald-expansion.git "$base"
git checkout FETCH_HEAD
P=../pokemon-upgrade-project/packs
git apply --whitespace=nowarn $P/quest_log/expansion/hooks.patch
cp -r $P/quest_log/expansion/new/. .
git apply --whitespace=nowarn $P/help_system/expansion/hooks.patch
cp -r $P/help_system/expansion/new/. .
xargs -a $P/help_system/expansion/delete.txt -I{} rm -f "{}"
cd ..
```

## 2. Ask what will and will not carry over

```
cd pokemon-upgrade-project
python3 -m upc doctor /path/to/your.gba /path/to/expansion
```

On Ruby, Sapphire and Emerald `doctor` only reports the main tables it can find (names, base stats, move data, items,
trainers, maps). `upc port` takes hacks of all three (see "Emerald hacks" and "Ruby and Sapphire" in docs/limits.md).

`doctor` finds every table the exporter reads, lists values that have no counterpart in the expansion (a species, move,
item, trainer class or map the constant tables do not know), and flags signs of binary hacks: an expanded ROM, scripts that
do not decode with vanilla commands, a table whose first entries were edited so it could not be anchored. With the
expansion path it also dry-runs every exporter and prints how many fields would change. It always lists what is never
carried (machine code, some sound, and what only `upc resolve` carries). Exit status 1 means something would be lost. `--json FILE` writes the full report.

A clean vanilla FireRed ROM still reports a handful of unmapped trainer entries (one trainer class and four trainer pictures
that FireRed defines and the expansion has no constant for); everything else is found and mapped.

## 3. Export

```
python3 -m upc export /path/to/your.gba /path/to/expansion --all --report export-report.json
```

`--all` runs, in order: trainers; every map with its scripts, text and movement; the maps' tilesets; species, moves and item
values; move effects and secondary effect chances; species, trainer and item graphics; learnsets, egg moves and TM/HM and tutor compatibility; evolutions; wild encounters; names, descriptions, dex text,
trainer class names and prize money; the Town Map layout; music; and last, cries when you give `--base`. Graphics replace the expansion's own art for everything the ROM has (see
[data_export.md](data_export.md)); `--data --data-dry-run` shows how much would change first, and the single flags
(`--effects`, `--graphics`) let you leave a part out. A JSON summary of every step is printed (and written with `--report`).
Pieces can also be run alone: `--maps all --tilesets`, `--data` (every data table), or one of `--species --moves --items
--learnsets --evolutions --encounters --text --region-map`. Add `--data-dry-run` to any data flag to write nothing and list the fields
that differ between the ROM and the tree. A second export of the same ROM changes nothing, and a dry run after an export
reports no differences; both are checked in CI.

The data flags overwrite the expansion's modernised values with the ROM's, field by field: that is the point for a hack and
also true for vanilla FireRed, whose values differ from the expansion's in many places (docs/data_export.md has the list).
Leave a flag out to keep the expansion's own value for that kind of data.

Cries go last because they are only carried if they fit. The export estimates the size of the built ROM (`rom_size` in the
report). If the hack's cries would take it past 32 MB, the expansion's cries are kept and you get a warning; if it is over
even without them, the warning says so before you find out at link time. It is an estimate, kept on the high side.
`--no-cries` skips them regardless.

## 4. Build

```
cd /path/to/expansion
make firered -j$(nproc)
```

The result is `pokefirered.gba`. For a LeafGreen ROM use `make leafgreen` and you get `pokeleafgreen.gba`; with `make firered` it would be a FireRed game. A first build takes a while (graphics conversion); later builds are incremental.

## 5. Title screen, interface graphics and other hand-resolved changes

With the vanilla ROM the hack is built on and a pokefirered build of it (the linker map and the built `graphics/` files):

```
python3 -m upc resolve /path/to/hack.gba /path/to/expansion --base vanilla.gba --map pokefirered/pokefirered.map --dry-run --report resolve.json
```

Besides the title screen, new game changes and text, this carries interface graphics: the Pokedex, type icons, menus and
the rest of the art under the decomp's `graphics/` that no exporter owns. Only art the hack changed is written. Each line
says how the tree file was found: `content` (a file holds the vanilla picture), or `symbol` / `path` (the expansion redrew
it, so look at these). A line with "size ... check it" means the hack's data is a different length from vanilla's.
"left alone" lines and `not_located` in the report are what still needs doing by hand.

## When something goes wrong

- A table that cannot be found is reported as `failed` for that step; the other exporters still run and the exit status is 1.
- A trainer value with no match in the expansion is a warning, not a failure: the exit status stays 0, the tree still builds, and the report lists it (before 6 December 2026 this also gave exit 1, which every hack hit).
- `resolve` and `codediff` refuse a `--base` of another game or revision.
- Songs a hack added come across with `--music` (part of `--all`); without it, maps that use them get `MUS_NONE`. Songs it
  edited and its cries also need `--base vanilla.gba`.
- A hack that edits the first entries of a table can stop that table from being found; `doctor` says which one. Open an
  issue with the report.
- Teachable moves are derived by the expansion's own helper (`teachable_learnsets.h`) from `all_learnables.json`, which the
  exporter fills from the ROM's level-up, TM, HM and tutor data; the expansion's TM and tutor lists and its universal moves
  still apply on top.

Everything else that doesn't carry is in [limits.md](limits.md).

## Faithful or modernised data (`--modernise`)

With it off (`upc settings --modernise off`) the port is faithful: every species, move, item, learnset and evolution value is taken from the ROM, so a
FireRed hack comes out with FireRed's numbers even where the hack never touched them (Gen 3 stats, typings and move
data). The engine still brings its own features: the physical/special split (each move keeps the expansion's
category), abilities, Fairy as a type, newer mechanics.

On, the default since the settings came (and `--modernise` on `export` with `--base`), it compares the ROM with vanilla FireRed and carries only what the
hack changed. Everything else keeps the expansion's modern data: newer base stats and typings, learnsets, move power,
accuracy and flags, evolutions. Where the hack changed something, its value wins. Ash Gray with the community fixes,
fields written: species types 15 -> 1, abilities 104 -> 1, move accuracy 47 -> 4 (and none of the move flags), level-up
learnsets 382 -> 194, evolutions 46 -> 14.

## Whose menus and wording (`--look`)

`port`, `resolve`, `export --text`, the settings and the window all have this choice:

| | battle messages, texts, names, letters | summary screen, Pokedex, map name sign, main menu, START menu, team screen |
|---|---|---|
| `own` (default, also `auto`) | the hack's | the hack's |
| `words` | the hack's | the expansion's |
| `expansion` | the expansion's, except what the hack rewrote | the expansion's |

The splash, title and opening speech are the hack's with `own` and `words`.

`python3 -m upc settings --look words` remembers it.

## Options

`python3 -m upc options` lists what you can choose. Give any of it to `port` (or keep it with `settings`):

```sh
python3 -m upc port hack.gba out --option day_night=played --option followers=on --option rules=gba
python3 -m upc settings --option shiny_odds=128
```

`--set SWITCH=VALUE` sets any switch of the engine's `include/config`, for example `--set B_HP_PERCENTAGE_DISPLAY=TRUE`. These win over everything else.
