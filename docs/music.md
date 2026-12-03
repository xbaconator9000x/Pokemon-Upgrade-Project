# Music and sound carry-over

`upc export --music --base <vanilla.gba>` (also part of `--all`) copies the hack's songs into the expansion tree.

How it works:

- The hack's song table is found by scanning for a long run of valid song entries, so it works even when the hack moved the table.
- Songs the hack added (ids past the vanilla range) get a constant `MUS_UPC_<id>` and are appended to `sound/song_table.inc` and `include/constants/songs.h`. The script and map exporters use the same constants.
- Songs the hack edited in place are found by comparing against the vanilla ROM (`--base`), ignoring where the data sits. Each one is swapped into its existing table entry, so the map and script music ids keep working.
- Song bytes are copied exactly, with no MIDI round trip: header, every track and pattern (found by following GOTO, PATT and REPT), the voicegroup, keysplit tables, nested voicegroups and the samples. Every pointer is rebased. The result is `data/upc_music.s`.
- Only the voices a song actually selects are copied.

Checked on the Jessie & James hack: 39 new and 19 edited songs, 1.6 MB of data. The built ROM's songs match the hack's song data byte for byte (pointers aside), and the game boots.

Not done: other versions (LeafGreen, v1.1) are untested for music, the expansion's own `.mid` files for edited songs are left in place (unused), and the sound effect player settings for new songs use the hack's values as they are.

## Cries

`export_cries` (run with `--music`) finds the hack's cry table by scanning for a run of cry voices, aligns it to the vanilla table, and replaces the expansion's cry for each species whose sample changed (forward and reverse). Compressed and uncompressed samples both work. On the Jessie & James hack that is Pikachu, Mareep, Wobbuffet and Spoink. Species the hack added need their own cry entries and are not handled yet.
