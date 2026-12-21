# What playtesting Ash Gray taught the converter

Each bug Wade hit in the Ash Gray port is listed here as the class of problem behind it, the general fix in the converter,
and how to spot the same class in the next hack. The rule: fix the class, not the instance.

## 1. Data the hack sets from scripts, not from tables

- Seen as: the pyjamas did nothing; outfit changes did nothing.
- Cause: Ash Gray picks the player's sprite from variables (0x4054 walk, 0x4055 bike, 0x4056 surf, 0x4057 field move and
  VS Seeker, 0x4058 fishing, 0x4059 other). Scripts write 16-bit sprite ids there. The sprite exporter only collected ids
  used by map objects, so script-only sprites were never added, and the engine never read the variables.
- Fix: `export_newobjects` finds the hook (its literal pool holds 0x4054 to 0x4059 in a row), collects every id scripts
  `setvar` into those variables, adds those sprites, and installs `UpcPlayerOutfit` in `GetPlayerAvatarGraphicsIdByStateIdAndGender`.
- Next time: any value a script writes into a variable that engine code reads as an id (sprite, species, item, map) is a
  reference like any table entry. Scan scripts for it, not only the tables.

## 2. Id spaces with aliases

- Seen as: the pyjama sprite (0x20F) missing.
- Cause: in Ash Gray's 16-bit sprite table, page 2 points back at FireRed's own table, so 0x2nn is FireRed sprite nn. Pages
  that alias the base table were skipped.
- Fix: `firered_gfx.alias_pages`; map objects and outfit ids on an alias page resolve to the vanilla id.

## 3. Names the expansion spells differently

- Seen as: four redrawn sprites silently dropped (RS Brendan and May, which Ash Gray uses for pyjama Ash; Cut tree; Ho-Oh).
- Cause: the expansion renamed the constants (`LINK_RS_MAY`, `CUTTABLE_TREE_FRLG`, `HOOH`) and the repoint step matched
  one spelling only.
- Fix: `tree_const` tries every known spelling. A FireRed sprite with no constant at all is reported as skipped, never
  dropped silently.
- Next time: every name lookup into the expansion either succeeds or lands in the report. Grep the generated tree for
  declared-but-unused items (an `extern` nothing points at) as a check.

## 4. Undefined hardware state the original relied on

- Seen as: striped artefacts under the bedroom TV.
- Cause: a metatile draws tile slot 0x393, past the end of the secondary tileset's 173 tiles. On FireRed that video
  memory is empty; on the expansion it holds other graphics.
- Fix: `export_tilesets.pad_to_referenced` pads every tileset with blank tiles up to the highest slot its metatiles draw.
- Next time: anything a hack reads past the end of a table worked by accident on the original. Make the accident explicit.

## 5. Expansion features no GBA game had

- Seen as: SELECT not swapping moves, shadows under every sprite, help system colours.
- Cause: the expansion's defaults are modern: time-of-day tint, its own intro movie, shadows, effectiveness label in place
  of PP, L/R shortcuts in battle, summary-screen extras, Gen 4+ PC and poison rules.
- Fix: `resolve.RETAIL_DEFAULTS`, one table with a reason per switch. Battle mechanics stay with the Classic/Modern option.
  (`P_GENDER_DIFFERENCES` cannot be turned off: the expansion's icon code then fails to build.)

## 6. Packs written against another engine's API

- Seen as: help system text drawn in boxes, in the wrong font.
- Cause: the pack set the expansion's text `accent` colour to the foreground (the expansion's fonts paint glyph background
  with it) and passed FireRed's font numbers (2 is NORMAL in FireRed, SHORT in the expansion).
- Fix: accent is the background, fonts are named, line height is FireRed's 14 pixels.
- Next time: a pack must be screenshot-compared with the original, not only built. The harness does this in a few minutes
  (`tools/harness/boot16`, press L in the bedroom).

## 7. Engine text the expansion keeps under other names or other layouts

- Seen as: Nurse Joy's first-battle tutorial (the hack's rewrite of Oak's) and "OAK'S LAB" for the PC are carried; the
  quest log's ferry name and the egg-origin lines were not.
- Fix: the string resolver searches all of `src/`, and accepts one declaration whose words match when the expansion only
  re-broke the lines or respelled a word.
- Still open: a string the expansion reworded (egg from "the traveling man" is "a traveler") needs a hand-made mapping.

## 8. Hack choices that remove engine steps

- Seen as: a boy/girl menu after "Are you sure you're ready to own a POKéMON?".
- Fix: `resolve.resolve_intro_gender` skips the step when the hack's string at that place has no boy/girl wording.

## Still open (found, not fixed)

- Bag screen: the port uses Emerald's bag; FireRed's (and Ash Gray's) is different, and FireRed item descriptions are
  line-broken for FireRed's wider description box. Needs a FireRed bag pack like the help system one.
- Font: the expansion draws with its own font. FireRed's normal font has 1 pixel of letter spacing and 14-pixel lines;
  the glyphs are in the ROM at the same address in Ash Gray (0x1F3100 normal, 0x1EAF00 small) and are the same 2bpp
  format, so carrying them is mechanical. Not done yet because the Emerald-derived screens (bag) are laid out for the
  expansion font.
- Facing in scripted scenes (Mom, Gary): scripts and sprite animation tables match the original; needs a side-by-side
  capture from the original to tell what differs.

## Emote followed straight by another movement (found in the Ash Gray Mom scene)

In the expansion, `emote_exclamation_mark` followed immediately by `face_left` leaves the object facing down; the turn is lost.
FireRed does not do this. The movement export now puts a `delay_1` after any emote that is followed by another command.
Checked by patching the ROM bytes (no emote: turns left; `delay_1`: turns left) and then in a rebuilt ROM.

## Quest Log recap never finishes
Continue runs the Quest Log recap when scenes are saved; in a port it never ended and froze the player under a grey tint.
The resolve pass clears the saved scene count on load, so old saves recover and the recap never runs.

## faceplayer and the player
A step-on script followed by a standard NPC message left the expansion's selected object as the player, so faceplayer turned
the player away. faceplayer now never turns the player.

## Community bug-fixed ROMs
A hack's bug-fixed ROM can differ from its base release in places the author never meant (Ash Gray: one bush tile in the
Pallet Town layout). Compare layouts against the base ROM; known cases live in `upc/hack_fixes.py`, found by content hash.

## Female sprite palettes and footprints
The expansion's female pictures use their own palette order, so a hack's palette gave a red female Rattata. Female pictures
now take the hack's art. The footprint table is anchored on the sparsest of the ascending-pointer tables, not the first.

## Engine extras and defaults
`upc/data/engine_extras.txt` lists switches left modern in every port; `--keep SWITCH` adds more, `--keep-intro` keeps the
splash, `--shiny-odds N` sets the shiny chance (default 16 of 65536, left alone if the hack changed its own).
The Exp. Share is whole-party always, with a held-item bonus (x1.25 if it battled, 3/4 of full if not).

## Hack-specific battle code
Ash Gray patches the FireRed 'modern fateful encounter' helper to make some mons disobey. `resolve_ash_obedience` recognises
the routine by its bytes and writes the same rule into the expansion's obedience code. Unverified in play.

## Start menu help bar (not done)
FireRed shows a description bar under the start menu (button mode HELP). `resolve.resolve_start_help` adds it to the
expansion's start menu, but the first build drew a striped block with no text, because the bar's palette is not loaded
(FireRed loads it with LoadHelpMessageWindowGfx into the dialogue palette slot), and the expansion's menu rows are 16 px
high against FireRed's 15, so the last entry sits under the bar. It stays unwired until both are fixed.

## Party screen background
The expansion's party screen is olive; FireRed's is blue-green. `upc/party_skin.py` takes the hack's own background.
