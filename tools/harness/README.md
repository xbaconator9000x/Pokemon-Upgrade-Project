# Test harness

Scripts for running a ROM through the whole tool and looking at the result. If you are not testing the tool, you want `python3 -m upc port ROM OUT_DIR` (see the README), which does what `mk_tree.sh` and `port.sh` do without needing a prebuilt vanilla folder.

- `mk_tree.sh <dir> [--emerald]`: a clean expansion tree with both packs applied; `--emerald` leaves the packs out (the plain
  expansion, for Emerald hacks: `upc export HACK.gba TREE --species --moves --items --base VANILLA_EMERALD.gba`).
- `port.sh <rom> <tree> <log>`: export, resolve and build a ROM (see the header for options and the vanilla builds it needs).
- `trade_evos_test.c`: the engine's own test runner on `upc/trade_evos.py`: apply it with `level` and `item` to a copy of the engine, put this in `test/`, `make check TESTS="UPC trade"`.
- `matrix.py`: the whole matrix (see its header); writes docs/matrix.md and docs/matrix/.
- `boot16 <rom> <shotdir> <keyscript> <ewramdump>`: boots a ROM in an emulator and saves screenshots. Static x86-64 Linux
  binary built from `boot16.c` (mGBA); the shot folder must exist. `title.keys` is a key script that reaches the title screen
  and the first scenes: `S <frame> <name>` saves a screenshot, `K <frame> <key>` presses a key, `E <frame>` ends and dumps memory.
- Real size of a build: the last byte of the ROM that is not 0xFF; `python3 -m upc sizes <pokefirered.map> --base <other.map>`
  shows where the bytes went.

Test ROMs live in the private repo xbaconator9000x/TESTING-ENVIRONMENT (patches and zips; `tools/apply_patch.py` applies a patch).
- `scene.keys`: Start, then A every 20 frames for 4 minutes of game time, with screenshots at 6000, 10000 and 14000. Key scripts
  must not contain comments (the parser reads every word).
- LeafGreen ROMs build with `make leafgreen` (output `pokeleafgreen.gba`); port.sh and matrix.py choose that from the game code.
- `boot16pc.c`: `boot16` that, after the key script ends, samples the CPU (PC, LR, R0 in system mode) for 4,000 steps and
  dumps IWRAM to /tmp/iwram.bin. For a frozen game: map the PCs and the music players' track pointers with the build's
  `.map`. Build: `gcc -O2 -DENABLE_VFS -DUSE_PNG -DUSE_ZLIB -DM_CORE_GBA -o boot16pc boot16pc.c -I<mgba>/include -I<mgba>/bld/include <mgba>/bld/libmgba.a -lz -lpng -lm -lpthread`.

Starting from a save: build the shim once (`gcc -shared -fPIC -O2 -o keepsave.so keepsave.c -ldl`), copy the save to
`/tmp/boot.sav`, and run with `LD_PRELOAD=tools/harness/keepsave.so`. The shim stops boot16 from deleting and
truncating `/tmp/boot.sav`, so the game loads it (press A through the title to CONTINUE).

## Running a built port's scripts, routines and battles

`runscripts.py` plays a finished port by itself and reports what crashes, freezes or never ends:

```
python3 tools/harness/runscripts.py PORT_TREE build.elf build.gba keys.txt scripts out.tsv
```

`keys.txt` is a boot16 key file that takes a new game to where the player can walk. Three kinds of run:

- `scripts` goes to each of the hack's maps, stands beside each person, sign and trigger, and runs its script, pressing A and B.
- `natives` calls every C routine the exported scripts call, one at a time, with three Pokemon in the party.
- `battles` fights a wild battle with every move and species the hack added.

Each line of the output is `ok`, `SCREEN` (it opened a battle or a menu, which most trainers do), `WAITS` (still in the field when
the time ran out: a long scene, or someone who was not there), `CRASH`, `FROZEN` or `RESTART` (the game went back to its title), with a picture for everything but `ok`.

A test line that starts with `SHOT:` presses nothing and always takes the picture (for looking at places, or comparing a port with the original
ROM). `SEQ="30:8 60:0 90:1"` in the environment gives exact presses (`frame:keys`; A 1, B 2, SELECT 4, START 8, R 16, L 32, UP 64, DOWN 128).

`TRACE=1` in the environment steps instruction by instruction and prints the last jumps before a crash.

`FILM=n` saves a picture every n frames, which is the way to watch a whole battle. In a list of your own tests the mode `P` fills a team
selection screen before pressing A, and `PEEK` prints memory. A walking trainer who never arrives, or a long scene, shows as `WAITS`; that is
the harness's time limit, not a fault.

What it has found so far, all of them converter faults that affected more than one hack:

- a layout only a script puts in place (Seafoam's stopped current) was written with FireRed's number, and crashed the map load;
- the expansion's object palette search counts in 8 bits and never ended once a hack had more than 255 palettes;
- new maps all went in one group, and a map's number in its group is a signed byte;
- warps to the maps the expansion renames (`_FRLG`) went nowhere;
- the families of Pumpkaboo and Wishiwashi were switched off as unused, because their constants have other names.
- 119 trainers FireRed never uses are left out of the expansion, and they are the first ones hacks fill in: 46 to 98 battles a hack
  were against nobody. The numbers are now added, and trainer flags follow the new order in scripts, maps and converted saves;
- people drawn in the four sprite slots FireRed never uses all looked like the same boy;
- FireRed's `pokemartdecoration` is an ordinary shop, and crashed as a decoration shop;
- `walk_slower` and nine other movements were dropped, which left characters a tile short.
