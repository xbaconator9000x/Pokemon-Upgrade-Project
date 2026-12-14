# Verification matrix

Written by `python3 tools/harness/matrix.py`. Each ROM goes through `upc port` (export, resolve, release build), then the original
and the converted ROM are booted in an emulator with `tools/harness/title.keys` (start pressed at frame 1700, screenshot
at 2400). The converted ROM is also run for 4 minutes of game time with `scene.keys` (A pressed every 20 frames; "after 4 min"
is the share of black pixels in the last screenshot). Size is the last byte of the built ROM that is not 0xFF; free is 32 MiB minus that.

| ROM | maps (new) | trainers | species | moves | items | songs | cries | export | resolve | build | real size | free | title | after 4 min | screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Unbound 2.1.1+ | 639 (222) | 624 | 1132/1270 | 688/957 | 596/690 | 491 | 1356 | ok | ok | ok | 29,855,180 (89.0%) | 3,699,252 | picture shown, 40% same as original at that frame (original ok) | 45 colours, 80% black | [original](matrix/unbound/original.png), [converted](matrix/unbound/converted.png), [scene](matrix/unbound/scene.png) |

Counts: maps is `maps_written` (new maps your hack added in brackets); species, moves and items are matched by name
out of the hack's own table; songs are new plus edited; cries are the hack cries carried.

## Where the bytes went

### Unbound 2.1.1+

```
built
voicegroups and cries        7,166,504
graphics                     6,481,378
songs                        5,736,696
code and other               4,824,359
scripts, text and movement   2,779,607
map layouts and tilesets     2,067,108
pokemon, move and item data     619,960
map headers and events         177,348
total                       29,852,960
free below 32 MB             3,701,472
```


## Findings from the 6 December 2026 run

- **Ultra Violet 1.22:** the file supplied is byte for byte clean FireRed v1.1 (same SHA-1 as the v1.1 dump), so the tool
  exporting nothing is correct and there is no hack to carry. The black screen reported before does not reproduce: the harness
  screenshot at frame 1500 is black on every v1.1 ROM (the title appears later), and the frame 2400 screenshot of the original
  shows the FireRed title. A real Ultra Violet ROM has not been tested.
- **Squirrels FireRed:** also a clean dump (retail v1.0, same SHA-1 as the decomp build), so it matches the v1.0 row.
- **Unbound's map table:** read through the hack's own map header lookup (it replaces the lookup and scrambles the table with an
  XOR key): 57 groups, 645 maps. 639 are exported and 6 have no expansion counterpart (the same 6 as in clean FireRed's 425).
  Every warp in those maps lands inside the table (apart from the dynamic 127.127 destination), so no reachable map is missing.
  19 more header-shaped blocks sit in the ROM (14 with layouts of their own, near 0x726678 to 0x73678c) but no pointer anywhere
  reaches them, so they look like removed maps and are not exported.
- **Export exit status:** `export exit 1` was only the "unmatched trainer value" warning (a class, a music id), which every hack has.
  The status is now 1 only when a step failed.
- **Clean LeafGreen:** built with `make firered` it came out as a FireRed game (the FireRed title). It now builds with `make leafgreen`
  and shows the LeafGreen title (97% of pixels equal the original's at the same frame).
- **Rocket Edition, 4 minutes in:** the dev build stops on the expansion's blue error screen in the hideout briefing (`scrcmd.c`: apply
  movement to local id 1, an object the hack hides with a flag). The old engine ignored that; the expansion's developer build does not.
  A `RELEASE=1` build runs the whole scene (`matrix/rocket/scene_release_build.png`). Not a conversion fault, so the build hint now says to use `RELEASE=1` to play.
- **Unbound, 4 minutes in:** the new game intro runs (player and rival pictures, text), then the screen is the intro background with
  no sprites or text and does not change. This is the earlier "black after the intro" item, now seen as a pale background; cause not found.
- **Odyssey:** reruns clean after the species and map changes (394 of 411 species matched; its map table is the stock 425 maps, no new
  ones). Reaches the title and, at 4 minutes, an overworld forest.
- The "title" column compares the converted ROM's screenshot with the original's at the same frame. For hacks with their own intro (Unbound,
  Odyssey) the original is not yet at its title then, so that percentage means little; the screenshots are the check.
