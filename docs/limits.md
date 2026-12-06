# Known gaps

What does not work or does not come across, as far as I know on 6 December 2026. `upc doctor` and the export report tell
you which of these your ROM runs into.

## The hack ports

Odyssey 4.1.1, Ash Gray 4.5.3, Rocket Edition and Unbound 2.1.1 build and boot. None has been played through. The boot
check is mGBA pressing buttons automatically for about four minutes of game time, and this is what it ran into:

- Unbound: after the new game intro the screen stays black apart from two sprites. I don't know yet why.
- Rocket Edition: in one run the hideout briefing ended on the expansion's error screen (`scrcmd.c`, a movement applied to
  local id 1 with no such object on the map). A run with different button presses got further.
- Odyssey and Ash Gray: runs that also pressed Start ended on the first Help System screen, which further presses did not
  leave. I have not checked whether this happens when a person plays.
- Sound has not been listened to. Cries and music are checked only by building and booting.

## Code

- Custom code is not carried: battle mechanics, engine features, inserted routines. This is most of what CFRU style hacks
  add. `upc codediff` helps find it; porting it is manual work.
- Scripts that call custom or unmatched specials do nothing at that point, and are listed in the report.

## Species, moves, items and abilities

- Matching is by name. Anything the expansion has no namesake for is reported. In trainer parties an unknown species
  becomes Rattata, and unknown moves and items are left out.
- Hacks that give forms the base species' name get only the first of them. Mega, Gigantamax and Primal forms are never
  matched.
- A hack that renames something to a different thing's name will be matched to that other thing.
- Species added past FireRed's 412 bring stats, learnsets, evolutions and cries, but not pictures, names or Pokedex text.
- TM, HM and tutor compatibility is not read for hacks with more species than FireRed.
- Moves and items the expansion does not have are not created.
- A species with an evolution that cannot be translated keeps all of the expansion's evolutions (expanded hacks).
- Item hold effects, field and battle use and pockets, and the expansion's newer move fields (category, contest data,
  animations) are not carried.
- Trainers added past FireRed's 743 slots are not carried.

## Title screen and graphics

- Title pieces are all or nothing, so a hack picture that is a different size and cannot be repacked leaves that part of
  the title as the expansion's. Rocket Edition, Unbound and Odyssey keep the expansion's title art apart from the
  background palette (and Odyssey's flames). Ash Gray carries its logo and title Pokemon, but not its copyright and press
  start sheet.
- Trainer back pictures, species animations and overworld sprite animations are not carried. Tileset animations are not
  exported for new tilesets.
- Interface art that `resolve` cannot find or match is left alone; see `skipped` and `not_located` in `resolve.json`.
- Town Map section positions and sizes, the dungeon layer and the map graphics are not carried.

## Sound

- Cries are carried only for hacks whose cry numbering is retail FireRed's or Unbound's. Odyssey's is neither.
- Cries are all or nothing against the 32 MB limit. Species that share one expansion cry get only one of the hack's.
- The ROM size check is an estimate made before the build. On the four ports it came out 0.25 to 0.55 MB high, so it can
  leave cries out that would just have fitted. A tree much unlike the pinned expansion with both packs will throw it off.
  Unbound passes it with only about 34 KB to spare.
- If maps and music alone are too big, the export warns but does not trim anything.
- Sound effects and sound driver changes are not carried.

## Games and revisions

- Only FireRed and LeafGreen can be exported. On Ruby, Sapphire and Emerald, `upc doctor` only reads the main tables.
  Emerald based hacks (Polished TRE, Monomyth) do not port.
- Real hacks tested so far are built on FireRed 1.0, plus the Jessie & James work. LeafGreen and FireRed 1.1 are covered by
  clean ROMs and synthetic hacks.

## Project

- There is no licence file yet.
- CI does not build any real hack.

## ROM size

A hack with a lot of its own music can fill the 32 MB limit. `upc sizes <pokefirered.map> --base <other map>` shows where the
bytes of a built ROM went, by kind, so you can see what an export added. On Unbound, about 5 MB of the 6 MB it adds over a
clean conversion is the hack's own song data. The expansion's songs the hack replaced are small, so `--prune-sound` (which
removes songs, voicegroups and samples that nothing uses any more) freed only about 88 KB there. Use `--no-cries` to keep the
expansion's cries when the ROM is close to the limit.
