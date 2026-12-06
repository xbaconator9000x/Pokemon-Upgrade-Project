# Verification matrix

Written by `python3 tools/harness/matrix.py`. Each ROM goes through `port.sh` (export, resolve, build), then the original
and the converted ROM are booted in an emulator with `tools/harness/title.keys` (start pressed at frame 1700, screenshot
at 2400). The converted ROM is also run for 4 minutes of game time with `scene.keys` (A pressed every 20 frames; "after 4 min"
is the share of black pixels in the last screenshot). Size is the last byte of the built ROM that is not 0xFF; free is 32 MiB minus that.

| ROM | maps (new) | trainers | species | moves | items | songs | cries | export | resolve | build | real size | free | title | after 4 min | screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FireRed v1.0 (clean) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,860,544 (50.2%) | 16,693,888 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr10/original.png), [converted](matrix/fr10/converted.png), [scene](matrix/fr10/scene.png) |
| FireRed v1.1 (clean) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,860,532 (50.2%) | 16,693,900 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr11/original.png), [converted](matrix/fr11/converted.png), [scene](matrix/fr11/scene.png) |
| LeafGreen v1.1 (clean) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,859,840 (50.2%) | 16,694,592 | picture shown, 97% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/lg11/original.png), [converted](matrix/lg11/converted.png), [scene](matrix/lg11/scene.png) |
| Ash Gray 4.5.3 | 544 (125) | 624 | 388/389 | 350/354 | 284/308 | 0 | 2 | ok | ok | ok | 17,455,936 (52.0%) | 16,098,496 | picture shown, 65% same as original at that frame (original ok) | 50 colours, 45% black | [original](matrix/ashgray/original.png), [converted](matrix/ashgray/converted.png), [scene](matrix/ashgray/scene.png) |
| Rocket Edition | 419 (0) | 624 | 384/386 | 476/485 | 289/313 | 11 | 12 | ok | ok | ok | 18,555,804 (55.3%) | 14,998,628 | picture shown, 100% same as original at that frame (original ok) | ERROR SCREEN | [original](matrix/rocket/original.png), [converted](matrix/rocket/converted.png), [scene](matrix/rocket/scene.png) |
| Unbound 2.1.1+ | 639 (222) | 624 | 1132/1270 | 688/957 | 596/690 | 491 | 1356 | ok | ok | ok | 29,888,636 (89.1%) | 3,665,796 | picture shown, 40% same as original at that frame (original ok) | 8 colours, 0% black | [original](matrix/unbound/original.png), [converted](matrix/unbound/converted.png), [scene](matrix/unbound/scene.png) |
| Ultra Violet 1.22 (file as supplied) (same file as fr11) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,860,532 (50.2%) | 16,693,900 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr11/original.png), [converted](matrix/fr11/converted.png), [scene](matrix/fr11/scene.png) |
| Squirrels FireRed (same file as fr10) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,860,544 (50.2%) | 16,693,888 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr10/original.png), [converted](matrix/fr10/converted.png), [scene](matrix/fr10/scene.png) |
| Odyssey 4.1.1 | 419 (0) | 624 | 394/411 | 369/477 | 283/349 | 108 | 0 | ok | ok | ok | 18,908,940 (56.4%) | 14,645,492 | picture shown, 39% same as original at that frame (original ok) | 45 colours, 0% black | [original](matrix/odyssey/original.png), [converted](matrix/odyssey/converted.png), [scene](matrix/odyssey/scene.png) |

Counts: maps is `maps_written` (new maps your hack added in brackets); species, moves and items are matched by name
out of the hack's own table; songs are new plus edited; cries are the hack cries carried.

## Where the bytes went

### FireRed v1.0 (clean)

```
built        base       added
code and other               4,866,335   4,866,335          +0
graphics                     4,828,130   4,828,130          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,601,734   1,601,722         +12
map layouts and tilesets     1,102,593   1,102,593          +0
pokemon, move and item data     730,796     730,796          +0
songs                          687,344     687,344          +0
map headers and events          74,060      74,060          +0
total                       16,858,324  16,858,312         +12
free below 32 MB            16,696,108
```

### FireRed v1.1 (clean)

```
built
code and other               4,866,335
graphics                     4,828,130
voicegroups and cries        2,967,332
scripts, text and movement   1,601,722
map layouts and tilesets     1,102,593
pokemon, move and item data     730,796
songs                          687,344
map headers and events          74,060
total                       16,858,312
free below 32 MB            16,696,120
```

### LeafGreen v1.1 (clean)

```
built        base       added
code and other               4,866,239   4,866,335         -96
graphics                     4,828,526   4,828,130        +396
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,600,730   1,601,722        -992
map layouts and tilesets     1,102,593   1,102,593          +0
pokemon, move and item data     730,796     730,796          +0
songs                          687,344     687,344          +0
map headers and events          74,060      74,060          +0
total                       16,857,620  16,858,312        -692
free below 32 MB            16,696,812
```

### Ash Gray 4.5.3

```
built        base       added
code and other               4,869,006   4,866,335      +2,671
graphics                     4,826,418   4,828,130      -1,712
voicegroups and cries        2,969,664   2,967,332      +2,332
scripts, text and movement   1,784,959   1,601,722    +183,237
map layouts and tilesets     1,490,653   1,102,593    +388,060
pokemon, move and item data     729,672     730,796      -1,124
songs                          687,344     687,344          +0
map headers and events          96,000      74,060     +21,940
total                       17,453,716  16,858,312    +595,404
free below 32 MB            16,100,716
```

### Rocket Edition

```
built        base       added
code and other               4,871,709   4,866,335      +5,374
graphics                     4,832,714   4,828,130      +4,584
voicegroups and cries        3,007,860   2,967,332     +40,528
songs                        1,964,752     687,344  +1,277,408
scripts, text and movement   1,955,564   1,601,722    +353,842
map layouts and tilesets     1,106,389   1,102,593      +3,796
pokemon, move and item data     730,868     730,796         +72
map headers and events          83,728      74,060      +9,668
total                       18,553,584  16,858,312  +1,695,272
free below 32 MB            15,000,848
```

### Unbound 2.1.1+

```
built        base       added
voicegroups and cries        7,166,504   2,967,332  +4,199,172
graphics                     6,965,478   4,828,130  +2,137,348
songs                        5,681,932     687,344  +4,994,588
code and other               4,996,595   4,866,335    +130,260
scripts, text and movement   2,323,979   1,601,722    +722,257
map layouts and tilesets     1,815,252   1,102,593    +712,659
pokemon, move and item data     759,328     730,796     +28,532
map headers and events         177,348      74,060    +103,288
total                       29,886,416  16,858,312 +13,028,104
free below 32 MB             3,668,016
```

### Ultra Violet 1.22 (file as supplied)

```
built        base       added
code and other               4,866,335   4,866,335          +0
graphics                     4,828,130   4,828,130          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,601,722   1,601,722          +0
map layouts and tilesets     1,102,593   1,102,593          +0
pokemon, move and item data     730,796     730,796          +0
songs                          687,344     687,344          +0
map headers and events          74,060      74,060          +0
total                       16,858,312  16,858,312          +0
free below 32 MB            16,696,120
```

### Squirrels FireRed

```
built        base       added
code and other               4,866,335   4,866,335          +0
graphics                     4,828,130   4,828,130          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,601,734   1,601,722         +12
map layouts and tilesets     1,102,593   1,102,593          +0
pokemon, move and item data     730,796     730,796          +0
songs                          687,344     687,344          +0
map headers and events          74,060      74,060          +0
total                       16,858,324  16,858,312         +12
free below 32 MB            16,696,108
```

### Odyssey 4.1.1

```
built        base       added
code and other               4,846,691   4,866,335     -19,644
graphics                     4,756,274   4,828,130     -71,856
voicegroups and cries        2,879,532   2,967,332     -87,800
scripts, text and movement   2,140,906   1,601,722    +539,184
songs                        1,934,804     687,344  +1,247,460
map layouts and tilesets     1,522,165   1,102,593    +419,572
pokemon, move and item data     738,480     730,796      +7,684
map headers and events          87,868      74,060     +13,808
total                       18,906,720  16,858,312  +2,048,408
free below 32 MB            14,647,712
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
