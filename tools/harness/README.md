# Test harness

Scripts for running a ROM through the whole tool and looking at the result.

- `mk_tree.sh <dir>`: a clean expansion tree with both packs applied.
- `port.sh <rom> <tree> <log>`: export, resolve and build a ROM (see the header for options and the vanilla builds it needs).
- `boot16 <rom> <shotdir> <keyscript> <ewramdump>`: boots a ROM in an emulator and saves screenshots. Static x86-64 Linux
  binary built from `boot16.c` (mGBA); the shot folder must exist. `title.keys` is a key script that reaches the title screen
  and the first scenes: `S <frame> <name>` saves a screenshot, `K <frame> <key>` presses a key, `E <frame>` ends and dumps memory.
- Real size of a build: the last byte of the ROM that is not 0xFF; `python3 -m upc sizes <pokefirered.map> --base <other.map>`
  shows where the bytes went.

Test ROMs live in the private repo xbaconator9000x/TESTING-ENVIRONMENT (patches and zips; `tools/apply_patch.py` applies a patch).
