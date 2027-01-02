# What I've tested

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
and Unbound 2.1.1 to build and boot. The sizes in [docs/matrix.md](matrix.md) are from those runs. Booting is the bar:
none of them has been played through, and some runs hit trouble after the first scenes (see
[docs/limits.md](limits.md)). I haven't heard any of the sound.

CI runs the tests on every push, and builds vanilla FireRed from the decomp, exports it into the expansion, builds the result and
boots it. See [docs/ci.md](ci.md).

Radical Red, Ghost Grey, Unbound, Ash Gray, Odyssey, Team Rocket Edition and both Jessie & James versions have since been compared with the originals screen by screen: start-up, menus, the first
frames of every script, battles, shops and saves. [limits.md](limits.md) has what that turned up.
