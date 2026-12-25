# Save converter

Every port now writes a `save-converter/` folder in the expansion tree: `convert_save.py`, `map.json` and a short README.
`python3 convert_save.py OLD.sav NEW.sav` (Python 3 only) turns a save from the original game or the hack into one the port reads.
`upc savecv OLD.sav NEW.sav --map save-converter/map.json` does the same from the tool.

## How it works

- **Layouts come from the headers.** `upc/savemap.py` runs the C preprocessor over both engines' `SaveBlock1`, `SaveBlock2`,
  `PokemonStorage` and `SaveBlock3`, lists every field, and asks the compiler for each offset and size. Nothing is typed in by
  hand, so a different engine version still converts. A field is copied when it has the same size in both engines; the rest are
  rebuilt by `savecv.py` or reported as not carried.
- **Pokémon** are decrypted, remapped (species, item and move numbers by name, ball numbers, the ability bit) and repacked into the
  expansion's bit-packed substructures, then re-encrypted with a new checksum. Stray bytes in the PC (the hack's own variables
  sat in boxes 2, 3 and 6) fail the checksum and are not turned into Bad Eggs.
- **Bag and PC items** are remapped by item name and fitted to the new pocket sizes (the count that does not fit is reported).
- **The hack's own flags and variables** (those past the normal arrays) are read from where the hack kept them, including the
  part that spilled into the PC, and written into the port's SaveBlock3 table.
- **Where you stand**: every map is renumbered to the port's map numbers, and the game is told to start from the continue-game
  warp, so the map and its people load fresh.

## Checked

Wade's Ash Gray 4.5.3 save converts and continues in the port: Pikachu with its moves, the bag, the Pokédex counts and the map
all show correctly. A synthetic save with a Charizard, a Mewtwo and a Treecko (with items and nicknames) shows the right species,
moves, ability, nickname and trainer memo on the summary screen. `tests/test_savecv.py` covers the Pokémon conversion, stray
box bytes and the save file checksums.

## The J&J QoL pack

Its saves did not load at all before (24 December 2026): the item pack saves the PC's last sector longer than FireRed does, with 208 more
item slots behind the PC data, so the sector's checksum covers more bytes. The converter now knows the longer sector, reads all 250 item
slots, and carries the New Game answers: Classic or Modern (the mark `0x4A31` at SaveBlock1 + 0x11FA) and Hard (bit 0 at + 0xF7E).

## How a hack's own save is read (26 December 2026)

A real save made in Jessie & James v1.2 did not load in the converter at all, and one from Unbound, Radical Red or Odyssey would have been taken
apart in the wrong places: these games cut their save blocks into longer sectors (0xFF0 bytes, not 0xF80) and tuck more memory into the unused ends of
sectors 0, 4 and 13, and into 30 and 31. Nothing about a hack is assumed any more. `upc/saveshape.py` asks the ROM when the port is made: the table of
sectors is read, and the game's own small routines are run (`upc/thumb.py`, a little Thumb interpreter) to see where each variable, flag, bag pocket,
the Coins and the Pokedex marks are, whether amounts in the bag are encrypted, and whether a Pokemon's data is. The converter puts the old memory back
together and looks there. For games built on the Complete FireRed Upgrade that means:

- the big bag (450 items and so on), Coins, the variables from 0x5000 and the flags from 0x900, the Pokedex of a thousand, DexNav search levels
- the 25 boxes of packed Pokemon. The port has 14, so Pokemon of the later boxes go to free places of the others; if there are too many the converter
  says how many found none. Hidden abilities and the newer Balls are kept. A packed Pokemon has no PP, so it comes out with full PP, as in the hack.

Also put right: the Ball a Pokemon was caught in (it came out one off), the place it was met (the port numbers places differently), PP above what the
port's version of a move has.

`tools/harness/saverun.c` plays a ROM from a save and hands the save back, and `runscripts` can write one (`SAVEOUT`) or mark memory (`MARKRAM`) to see
which sector keeps it. That is how the above was checked, with saves the games themselves wrote.

## Not carried

The quest log, people's positions on the current map (they reload), the Battle Tower and link records, and mystery gift data. Save somewhere ordinary,
not in a cutscene or battle. Not carried from the Complete FireRed Upgrade's memory: its extra roaming Pokemon.
Saves from an Emerald-based hack are not supported.

## Emerald hacks

`upc export HACK.gba TREE --base EMERALD.gba --save-converter` also writes `TREE/save-converter/` for an Emerald hack (add
`--decomp PATH` to use your own pokeemerald checkout; otherwise pret/pokeemerald is cloned once into the cache). The old layout is
read from the vanilla pokeemerald headers and the new one from the expansion in Emerald mode (the tool runs `make tools` and
`make generated` once so the map headers exist). The same script converts it: Emerald's day care block (a 4 byte personality and a
1 byte step counter, which the expansion widens to 4) is walked by sizes read from the headers, and maps keep their Emerald
group and number. Species, items and moves are renumbered by name (Emerald's Treecko is 277, the expansion's 252).
Not carried: Hall of Fame, secret base decorations that moved, and anything an Emerald hack stored outside Emerald's arrays.

The game rebuilds the map a save stands on by the number of its layout before it warps. A converted save without that number (made before
26 December 2026) could write over the game's memory on Continue, after which saving failed in some ports. Convert such saves again.
