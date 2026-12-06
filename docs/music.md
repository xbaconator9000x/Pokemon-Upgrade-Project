# Music and sound carry-over

`upc export --music --base <vanilla.gba>` (also part of `--all`) copies the hack's songs into the expansion tree.

How it works:

- The hack's song table is found by scanning for a long run of valid song entries, so it works even when the hack moved the table.
- Songs the hack added (ids past the vanilla range) get a constant `MUS_UPC_<id>` and are appended to `sound/song_table.inc` and `include/constants/songs.h`. The script and map exporters use the same constants.
- Songs the hack edited in place are found by comparing against the vanilla ROM (`--base`), ignoring where the data sits. Each one is swapped into its existing table entry, so the map and script music ids keep working.
- Song bytes are copied exactly, with no MIDI round trip: header, every track and pattern (found by following GOTO, PATT and REPT), the voicegroup, keysplit tables, nested voicegroups and the samples. Every pointer is rebased. The result is `data/upc_music.s`.
- Only the voices a song actually selects are copied.
- An instrument sample that is byte for byte one the expansion already has is not copied again; the song points at the
  expansion's. On Unbound this is what makes the ROM fit.
- Drum kits that start with empty keys are copied whole.

Checked on the Jessie & James hack: 39 new and 19 edited songs, 1.6 MB of data. The built ROM's songs match the hack's song data byte for byte (pointers aside), and the game boots.

Not done: other versions (LeafGreen, v1.1) are untested for music, the expansion's own `.mid` files for edited songs are left in place (unused), and the sound effect player settings for new songs use the hack's values as they are.

## Cries

`export_cries` (run with `--music`, after everything else) needs `--base`.

- The hack's cry tables are found through the code word that names them in the vanilla ROM, so a longer, moved table is
  read from its start.
- The hack's cry numbering is read from its code. Two forms are understood: retail FireRed and LeafGreen, and the form
  Unbound uses (cry number equals species number). Anything else carries no cries and says so.
- Each hack species is matched to an expansion species by name. A FireRed species gets the hack's cry if it differs from
  that species' retail cry. A later species gets it unless it is just a retail cry left as a placeholder.
- Forward and reverse entries that share a sample share one copy, and the expansion samples they replace are removed from
  `sound/direct_sound_data.inc`.
- All or nothing: if the estimated ROM would pass 32 MB, nothing is changed and the export warns.

On 5 December 2026: Unbound carried 1,356 table entries (forward and reverse), Rocket Edition 12, Ash Gray 2. Odyssey's
numbering is not recognised, so it keeps the expansion's cries. Clean FireRed and LeafGreen carry none.
