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

## Not carried

The quest log, people's positions on the current map (they reload), the Battle Tower and link records, and mystery gift data. Save somewhere ordinary,
not in a cutscene or battle. Other hacks' extra data (an expansion of the bag, custom structures) is only carried when it sits
in the standard fields. Saves from an Emerald-based hack are not supported.

## Emerald hacks

`upc export HACK.gba TREE --base EMERALD.gba --save-converter` also writes `TREE/save-converter/` for an Emerald hack (add
`--decomp PATH` to use your own pokeemerald checkout; otherwise pret/pokeemerald is cloned once into the cache). The old layout is
read from the vanilla pokeemerald headers and the new one from the expansion in Emerald mode (the tool runs `make tools` and
`make generated` once so the map headers exist). The same script converts it: Emerald's day care block (a 4 byte personality and a
1 byte step counter, which the expansion widens to 4) is walked by sizes read from the headers, and maps keep their Emerald
group and number. Species, items and moves are renumbered by name (Emerald's Treecko is 277, the expansion's 252).
Not carried: Hall of Fame, secret base decorations that moved, and anything an Emerald hack stored outside Emerald's arrays.
