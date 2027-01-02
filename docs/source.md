# The source of an upgraded game

An upgraded game is a full pokeemerald-expansion source tree. `upc source` makes a copy of it that a person can work in: the numbers the converter
used for names become names, and every map and script gets a short note.

```
python3 -m upc source OUT_DIR my-hack.zip          # or a new folder
```

In the app it's "Save the source" once a game is done, or under "Change the game" later. The zip is for a computer: unpack it, start with `SOURCE_GUIDE.md`, set up
pokeemerald-expansion as its `INSTALL.md` says, and build. The maps open in Porymap, or in PokéBacon Studio on a phone.

It holds the hack's maps, text and pictures, so it is for your own use. Ask whoever made the hack before you share any of it.

## In the app

"Change the game" opens the source of the last game you upgraded, and "Build the game" makes a new ROM from it on the same device. No computer or GitHub needed.

- **What people say:** search for a few words or a place. A line on the page is a line on the screen, an empty line starts a new box, and lines that don't fit get wrapped.
- **Trainers:** name, class, team, moves and items.
- **Scripts:** everything a place's scripts do.
- **Any file:** the rest of the source that is text, the engine's own files as well.

Everything the upgrade compiled is still on the device, so only what a change touches gets built again. Changing one line of text in Ash Gray took 21 seconds on my test machine, where the upgrade took 10 minutes. Changing a header that everything uses, or the first build after an app update, compiles nearly everything again. What's kept for it takes about 120 MB. If it doesn't
build, the app says which file and line and opens it there. Your changes are kept, and they also go into "Save the source" and "Put it on GitHub". They go, like the source itself, when you upgrade another game,
so save the source first.

"Build a source zip" builds a source you changed somewhere else, from the zip you get with "Save the source". The first time it builds everything.

There's no map editor in it. On a phone, use [PokéBacon Studio](https://github.com/xbaconator9000x/pokebacon-studio) for that: "Save the source" here, attach the zip there as a source project, change the maps and export the source ZIP,
then "Build a source zip" here. Build it here and not there, since "Build ROM here" in PokéBacon makes the Emerald side of the project. I checked this with one changed map in Ash Gray. PokéBacon up to 4.91.0 can't draw a few of its maps; that's fixed in the next one.
On a computer there's Porymap.

## On GitHub, from a phone

"Put it on GitHub" in the app goes through it with you, and opens the right page for each step:

1. Make a **private** repo. It won't build in a public one, because the maps, text and art belong to whoever made the game.
2. Add the workflow `.github/workflows/build.yml`. The app fills it in.
3. Save the package, `<game> github.zip`. It's only what the engine doesn't have: 7.5 MB for Ash Gray.
4. Upload it to the repo.

GitHub then gets pokeemerald-expansion, puts the package over it, commits the whole source, builds the game and puts it under Releases. Every change after that builds it again. If a
build fails, its page says which file and line, and the last game that worked stays where it is. The package is unpacked once: a repo that has a game already is left alone.

On a computer: `python3 -m upc source OUT_DIR "my-hack github.zip" --github`. The scripts are in `upc/data/github`.

## What gets a name

| Before | After | Where it comes from |
| --- | --- | --- |
| `UpcMap3_116_Frlg` | `MandarinIsland_Area2_Frlg` | the name the hack shows for the place, and what sort of map it is (its tiles, a nurse, a shop) |
| `UpcMap3_67_EventScript_Obj1_S4` | `Route1_Area2_EventScript_Pikachu_GivePikachu` | who the trainer is, who the text says is talking, the picture; then what the piece does |
| `..._Text_Obj1_T2` | `..._Text_HeyKidImTalking` | its first words |
| `Shared_Movement_BattleColosseum_4P_MapScript_OnFrame0_M1` | `Shared_Movement_EmoteExclamationMark` | the steps |
| `OBJ_EVENT_GFX_UPC_259` | `OBJ_EVENT_GFX_PIKACHU` | the cry its scripts play or the name in front of what it says, when most of them agree |
| `0x1042` | `FLAG_HIDE_ROUTE_1_AREA_2_PIKACHU` | the person it hides, what is given with it, or the one map that uses it |
| `0x6079` | `VAR_MAP_SCENE_ROUTE_1_AREA_2_2` | the map whose scenes wait for it |
| `MAPSEC_RESORT_GORGEOUS` | `MAPSEC_MANDARIN_ISLAND` | only when the hack's name for the place has nothing in common with the old one |

Files and folders move along with their names. A map in one of the original's slots keeps its name unless its place got another one.

What nothing speaks for keeps its number in the way pret writes it (`FLAG_0x1059`, `VAR_0x6306`, `OBJ_EVENT_GFX_CUSTOM_260`). Code that starts with `Upc` is the
converter's own.

## The notes

Above each map: its place, what's in it, where it leads, its trainers, and its number in the original ROM. Above each script that something starts: what
starts it, the first thing it says, what it gives, fights or warps to, and which flags and variables it changes. They are worked out from the scripts. They say
what happens, not why, and a name can be off when the hack's own text is (a sign that quotes somebody).

## How it was checked

Names, comments and file names are all that changes, so the game has to come out the same. Ash Gray 4.5.3 (13,492 names) and Rocket Edition (11,509) were
built from the named source and from the plain one, and so was a small Emerald hack made for the test: the ROMs are identical, byte for byte. Ash Gray's zip was also
unpacked in an empty folder and built with the engine's own `make firered RELEASE=1`. That build went through; nobody has played it. The tests (`tests/test_source_names.py`) hold the rules.
