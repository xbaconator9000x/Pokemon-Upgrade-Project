# Verification matrix

Written by `python3 tools/harness/matrix.py`. Each ROM goes through `upc port` (export, resolve, release build), then the original
and the converted ROM are booted in an emulator with `tools/harness/title.keys` (start pressed at frame 1700, screenshot
at 2400). The converted ROM is also run for 4 minutes of game time with `scene.keys` (A pressed every 20 frames; "after 4 min"
is the share of black pixels in the last screenshot). Size is the last byte of the built ROM that is not 0xFF; free is 32 MiB minus that.

| ROM | maps (new) | trainers | species | moves | items | songs | cries | export | resolve | build | real size | free | title | after 4 min | screenshots |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| FireRed v1.0 (clean) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,802,256 (50.1%) | 16,752,176 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr10/original.png), [converted](matrix/fr10/converted.png), [scene](matrix/fr10/scene.png) |
| FireRed v1.1 (clean) | 419 (0) | 624 | 385/386 | 353/354 | 302/306 | 0 | 0 | ok | ok | ok | 16,801,976 (50.1%) | 16,752,456 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr11/original.png), [converted](matrix/fr11/converted.png), [scene](matrix/fr11/scene.png) |
| LeafGreen v1.1 (clean) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,801,388 (50.1%) | 16,753,044 | picture shown, 97% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/lg11/original.png), [converted](matrix/lg11/converted.png), [scene](matrix/lg11/scene.png) |
| Ash Gray 4.5.3 | 544 (125) | 624 | 388/389 | 350/354 | 284/308 | 0 | 2 | ok | ok | ok | 17,407,692 (51.9%) | 16,146,740 | picture shown, 65% same as original at that frame (original ok) | 50 colours, 45% black | [original](matrix/ashgray/original.png), [converted](matrix/ashgray/converted.png), [scene](matrix/ashgray/scene.png) |
| Ash Gray 4.5.3 + community fixes | 544 (125) | 624 | 388/389 | 350/354 | 284/308 | 0 | 2 | ok | ok | ok | 17,407,704 (51.9%) | 16,146,728 | picture shown, 65% same as original at that frame (original ok) | 50 colours, 45% black | [original](matrix/ashgrayfix/original.png), [converted](matrix/ashgrayfix/converted.png), [scene](matrix/ashgrayfix/scene.png) |
| Rocket Edition | 419 (0) | 624 | 384/386 | 476/485 | 289/313 | 11 | 12 | ok | ok | ok | 18,515,768 (55.2%) | 15,038,664 | picture shown, 100% same as original at that frame (original ok) | 50 colours, 1% black | [original](matrix/rocket/original.png), [converted](matrix/rocket/converted.png), [scene](matrix/rocket/scene.png) |
| Unbound 2.1.1+ | 639 (222) | 624 | 1132/1270 | 688/957 | 596/690 | 491 | 1356 | ok | ok | ok | 30,988,268 (92.4%) | 2,566,164 | picture shown, 40% same as original at that frame (original ok) | 45 colours, 80% black | [original](matrix/unbound/original.png), [converted](matrix/unbound/converted.png), [scene](matrix/unbound/scene.png) |
| Ultra Violet 1.22 (file as supplied) (same file as fr11) | 419 (0) | 624 | 385/386 | 353/354 | 302/306 | 0 | 0 | ok | ok | ok | 16,801,976 (50.1%) | 16,752,456 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr11/original.png), [converted](matrix/fr11/converted.png), [scene](matrix/fr11/scene.png) |
| Squirrels FireRed (same file as fr10) | 419 (0) | 624 | 385/386 | 350/354 | 294/306 | 0 | 0 | ok | ok | ok | 16,802,256 (50.1%) | 16,752,176 | picture shown, 91% same as original at that frame (original ok) | 44 colours, 22% black | [original](matrix/fr10/original.png), [converted](matrix/fr10/converted.png), [scene](matrix/fr10/scene.png) |
| Odyssey 4.1.1 | 419 (0) | 624 | 394/411 | 369/477 | 283/349 | 108 | 0 | ok | ok | ok | 19,301,024 (57.5%) | 14,253,408 | picture shown, 44% same as original at that frame (original ok) | 49 colours, 65% black | [original](matrix/odyssey/original.png), [converted](matrix/odyssey/converted.png), [scene](matrix/odyssey/scene.png) |

Counts: maps is `maps_written` (new maps your hack added in brackets); species, moves and items are matched by name
out of the hack's own table; songs are new plus edited; cries are the hack cries carried.

## Where the bytes went

### FireRed v1.0 (clean)

```
built        base       added
code and other               4,730,883   4,730,623        +260
graphics                     4,276,334   4,276,334          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,901,770   1,901,750         +20
map layouts and tilesets     1,539,597   1,539,597          +0
songs                          690,100     690,100          +0
pokemon, move and item data     619,960     619,960          +0
map headers and events          74,060      74,060          +0
total                       16,800,036  16,799,756        +280
free below 32 MB            16,754,396
```

### FireRed v1.1 (clean)

```
built
code and other               4,730,623
graphics                     4,276,334
voicegroups and cries        2,967,332
scripts, text and movement   1,901,750
map layouts and tilesets     1,539,597
songs                          690,100
pokemon, move and item data     619,960
map headers and events          74,060
total                       16,799,756
free below 32 MB            16,754,676
```

### LeafGreen v1.1 (clean)

```
built        base       added
code and other               4,730,427   4,730,623        -196
graphics                     4,276,338   4,276,334          +4
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,900,758   1,901,750        -992
map layouts and tilesets     1,540,193   1,539,597        +596
songs                          690,100     690,100          +0
pokemon, move and item data     619,960     619,960          +0
map headers and events          74,060      74,060          +0
total                       16,799,168  16,799,756        -588
free below 32 MB            16,755,264
```

### Ash Gray 4.5.3

```
built        base       added
code and other               4,353,546   4,730,623    -377,077
graphics                     4,241,234   4,276,334     -35,100
voicegroups and cries        2,969,664   2,967,332      +2,332
scripts, text and movement   2,247,191   1,901,750    +345,441
map layouts and tilesets     2,189,137   1,539,597    +649,540
songs                          688,740     690,100      -1,360
pokemon, move and item data     619,960     619,960          +0
map headers and events          96,000      74,060     +21,940
total                       17,405,472  16,799,756    +605,716
free below 32 MB            16,148,960
```

### Ash Gray 4.5.3 + community fixes

```
built        base       added
code and other               4,353,546   4,730,623    -377,077
graphics                     4,241,234   4,276,334     -35,100
voicegroups and cries        2,969,664   2,967,332      +2,332
scripts, text and movement   2,247,203   1,901,750    +345,453
map layouts and tilesets     2,189,137   1,539,597    +649,540
songs                          688,740     690,100      -1,360
pokemon, move and item data     619,960     619,960          +0
map headers and events          96,000      74,060     +21,940
total                       17,405,484  16,799,756    +605,728
free below 32 MB            16,148,948
```

### Rocket Edition

```
built        base       added
code and other               4,728,269   4,730,623      -2,354
graphics                     4,293,754   4,276,334     +17,420
voicegroups and cries        3,007,964   2,967,332     +40,632
scripts, text and movement   2,255,584   1,901,750    +353,834
songs                        1,980,976     690,100  +1,290,876
map layouts and tilesets     1,543,313   1,539,597      +3,716
pokemon, move and item data     619,960     619,960          +0
map headers and events          83,728      74,060      +9,668
total                       18,513,548  16,799,756  +1,713,792
free below 32 MB            15,040,884
```

### Unbound 2.1.1+

```
built        base       added
voicegroups and cries        7,166,504   2,967,332  +4,199,172
graphics                     6,491,098   4,276,334  +2,214,764
songs                        6,372,204     690,100  +5,682,104
code and other               4,835,352   4,730,623    +104,729
scripts, text and movement   3,256,406   1,901,750  +1,354,656
map layouts and tilesets     2,067,176   1,539,597    +527,579
pokemon, move and item data     619,960     619,960          +0
map headers and events         177,348      74,060    +103,288
total                       30,986,048  16,799,756 +14,186,292
free below 32 MB             2,568,384
```

### Ultra Violet 1.22 (file as supplied)

```
built        base       added
code and other               4,730,623   4,730,623          +0
graphics                     4,276,334   4,276,334          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,901,750   1,901,750          +0
map layouts and tilesets     1,539,597   1,539,597          +0
songs                          690,100     690,100          +0
pokemon, move and item data     619,960     619,960          +0
map headers and events          74,060      74,060          +0
total                       16,799,756  16,799,756          +0
free below 32 MB            16,754,676
```

### Squirrels FireRed

```
built        base       added
code and other               4,730,883   4,730,623        +260
graphics                     4,276,334   4,276,334          +0
voicegroups and cries        2,967,332   2,967,332          +0
scripts, text and movement   1,901,770   1,901,750         +20
map layouts and tilesets     1,539,597   1,539,597          +0
songs                          690,100     690,100          +0
pokemon, move and item data     619,960     619,960          +0
map headers and events          74,060      74,060          +0
total                       16,800,036  16,799,756        +280
free below 32 MB            16,754,396
```

### Odyssey 4.1.1

```
built        base       added
code and other               4,856,939   4,730,623    +126,316
graphics                     4,123,578   4,276,334    -152,756
voicegroups and cries        2,879,532   2,967,332     -87,800
scripts, text and movement   2,711,946   1,901,750    +810,196
songs                        2,254,124     690,100  +1,564,024
map layouts and tilesets     1,764,857   1,539,597    +225,260
pokemon, move and item data     619,960     619,960          +0
map headers and events          87,868      74,060     +13,808
total                       19,298,804  16,799,756  +2,499,048
free below 32 MB            14,255,628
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
