# Test harness

Scripts for running a ROM through the whole tool and looking at the result. If you are not testing the tool, you want `python3 -m upc port ROM OUT_DIR` (see the README), which does what `mk_tree.sh` and `port.sh` do without needing a prebuilt vanilla folder.

- `mk_tree.sh <dir> [--emerald]`: a clean expansion tree with both packs applied; `--emerald` leaves the packs out (the plain
  expansion, for Emerald hacks: `upc export HACK.gba TREE --species --moves --items --base VANILLA_EMERALD.gba`).
- `port.sh <rom> <tree> <log>`: export, resolve and build a ROM (see the header for options and the vanilla builds it needs).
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
