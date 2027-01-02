# The app

The converter as a web page and as an Android app. Both are the same files; everything runs on the device, and no game leaves it. The only thing it can send is a report, when you tap Send.

## What the player needs

- The hack (`.gba`).
- An untouched copy of the game it was made from: FireRed 1.0 or 1.1, LeafGreen 1.0 or 1.1, Ruby or Sapphire 1.0, 1.1 or 1.2, or Emerald. The app says which.
- The engine, once: 60 MB from GitHub. The Android app fetches it. A web page isn't allowed to, so there the browser downloads the zip and you pick it.

An upgrade takes 5 to 30 minutes, depending on the device. If it gets cut off, open the app again and press "Carry on". The Android app goes on while you use other apps, and puts the finished game in Downloads.

## Options

Everything `python3 -m upc options` lists is in the app too; both read `upc/options.py`. There are pages for the game, the world (day and night, followers, found items ...), battles,
experience and Pokemon. What you leave alone stays the way the converter does it by itself.

"Every switch" has the engine's own settings, read from the headers in the engine's zip, about 400 of them. They are set last, over everything else. All of them were built turned
round at once in Ash Gray, which still played a battle; that says nothing about every mix. Three that can't be built without others are left out (`LEFT_OUT` in `upc/options.py`).

## How it works

1. `host.js` starts Python (Pyodide) with the code of `upc/` in it and runs the ordinary `upc port` on files in memory.
2. `upc/build_plan.py` lists what `make` would do, in rounds of small jobs.
3. `tool-worker.js` runs those jobs: GCC, the assembler, the linker and the engine's own tools, all compiled to WebAssembly.

`pieces.js` keeps what a job made, under a key of the job, the programs and every file the job read. A build that was cut off, or the next one with other options, takes those from there.
`host.js` keeps a copy of the converted sources as well until the game is done, gives a failed job to a new helper up to three times, and works with fewer helpers when memory runs out.

Nothing of a game is in the app. `app/web/base/` has the names and addresses of the original's routines and where in the ROM its pictures are; the pictures are cut out of the
player's own copy, and the source files of pret/pokefirered, pret/pokeruby and pret/pokeemerald that the converter reads are fetched from GitHub.

## Reports

`noteDown` in `ui.js` keeps the facts about the last upgrade: the game's header and SHA-1, the options, what came across, what didn't, what the converter couldn't match (`port.gaps`) and the end of the log. "Send to dev" and "Report a problem" show them and send them
with what the player wrote. `report.js` turns that into an issue and sends it, through the box in [RELAY.md](RELAY.md) or by opening GitHub.

## Building it

You need Emscripten 3.1.74, a normal gcc, `arm-none-eabi-gcc` 13.2, and a machine that has run `upc port` once (its cache is used).

```sh
# the programs, once (gnu.sh takes about half an hour; its comment says which sources it wants)
app/toolchain/gnu.sh WORK programs
app/toolchain/tools.sh ~/.cache/upc/pokeemerald-expansion-* programs

# the addresses of the original games, only when pret's builds change
python3 app/tools/make_base.py ~/.cache/upc/pokefirered app/web/base
python3 app/tools/make_base.py ~/.cache/upc/pokeemerald app/web/base
python3 app/tools/make_base.py ~/.cache/upc/pokeruby app/web/base          # make ruby sapphire ruby_rev1 ... in there first

# the page: npm pack pyodide and @fontsource/jersey-10 first
python3 app/tools/make_app.py programs pyodide/package jersey-10-latin-400-normal.woff2 site

# the Android app
KEYPASS=... app/android/build.sh ANDROID_SDK site my.jks upgrade.apk
```

`site` works on any plain web server. Service workers and the hash function need `https` (or `localhost`).

## Games that have the engine already, or were compiled from source

Nobody can build an old engine on a phone first, so the app has a print of each build (`upc/engine_print.py`): a hash of 12 bits for every instruction, where the routines begin, the
names the rules ask for, and which address stands where. It says where things are in a game, and nothing in it can be run or turned back into the game. There's one for each version of
pokeemerald-expansion from 1.7 to 1.18, one for each revision of pret's five games built with the newer compiler, and one of Pokémon Monomyth 1.0, which has an engine of its own (docs/GRAFT.md). They're on the `engines` branch, and the app fetches the one it needs, with the headers of
that version from the engine's own repository.

```sh
python3 tools/gen_engine_print.py 1.14.4 TREE 1.14.gz           # TREE: a built checkout of that version, the last with that number
python3 tools/gen_engine_print.py headers REPO FOLDER           # headers.json: what each release calls its headers; FOLDER has the prints
python3 tools/gen_engine_print.py modern CLEAN.elf MODERN.elf pokefirered-modern.gz      # one of pret's games, built by both compilers and linked with -q
python3 tools/gen_game_print.py monomyth.gba POKEEMERALD monomyth.gz                     # a game with an engine of its own; POKEEMERALD: a built checkout of pret's
```

## What was tested

The page was run from start to finish in Chrome on Linux with Ghost Grey and Radical Red; both games came out byte for byte like the ones built without the app. So did the Emerald test hack, a Ruby test hack and Ash Gray moved into LeafGreen's layout. The Android part (the
server, the work in the background, its notification, saving to Downloads) ran in an Android 15 emulator. The page inside the app has not been run on a phone yet: the browser part
of that emulator doesn't start without hardware help, not even with an empty page.

## Licences

GCC and the binutils are under the GPL, version 3. Their sources are the plain releases from ftp.gnu.org (gcc 13.2.0, binutils 2.42, gmp 6.2.1, mpfr 4.2.1, mpc 1.3.1), and
`gnu.sh` has every change. Pyodide is under the MPL 2.0, newlib under its BSD licences, Jersey 10 under the SIL Open Font Licence. The Hard mode's sets come from
Pokemon Showdown (MIT, `THIRD_PARTY.md`, in the app as `third-party.txt`).

`compresSmol`, the engine's picture packer, is built with a quicker search (`app/toolchain/faster_smol.py`). It makes the same files: checked on 11,828 pictures.

The notes on the original game (about 700 small text files) come from pret on GitHub. When GitHub turns the device away for asking too often, the app takes the same files at the
same commit from jsDelivr, and a stopped download goes on from where it was.

Once a game is picked, the picture at the top is that game: `scene.js` reads up to five of its towns, the people standing in them and its player out of the ROM, and `route.js`
walks the player from one Pokemon Centre to the next as the upgrade gets on. It happens on the device each time and none of it is in the app or kept. It looks for towns with a
Pokemon Centre that can be reached from where a new game starts, and a way to the door that the game itself lets you walk. When it finds none, the app's own drawing stays.
Screenshots of the app for the readme or a release should be taken before a game is picked, since after that they show the game's own graphics.

"Save the source" (`upc/source_names.py`, docs/source.md) works on what the converter wrote. When a game is done `pieces.js` keeps only the files that aren't the engine's own, until the
next game starts; the zip is put together from those and the engine's zip, whose files are copied over as they are packed. That takes about a minute and 60 MB.

"Change the game": `source.js` is a worker that opens those kept files next to the engine's zip, finds text, trainers and scripts in them and puts changes back. Changes are whole files in the page's store under `edits`; the kept
source itself never changes, which is what Undo goes by. `rebuild` in `host.js` lays the tree out again (`app.lay_out_source`), puts the changes over it and runs the same rounds as an upgrade, so `pieces.js` finds all that is still right.
A job that fails there isn't tried again unless it was the memory, since it's most likely a typing mistake. `tests/source_app.test.js` has the editor's rules.
