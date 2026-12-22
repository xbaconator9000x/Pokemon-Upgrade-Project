# Decoded hack code (read in disassembly)

Each entry says what the hack's new code does, then what the port does about it. Add to this file as clusters are read.
Addresses are ROM offsets in the named build.

## J&J official v1.2

- **Trainer battle music** (`PlayTrainerEncounterMusic` at 0x80650, `ClearBattleMonForms+0x36` at 0x43FF2; code at 0x81C740).
  Encounter music: a table of 30 song ids at 0x81C700 indexed by the trainer's encounter music field (songs 283, 284, 285, 316,
  315, 352, 356, 359, 381, 383 for indexes 0 to 9). Battle music: for a trainer battle, class pairs at 0x81C840
  `{class, song}` ending 0xFEFE (class 0 to 299, 44 to 355, 3 to 372, 55 to 373, 48 to 372, 56 to 373, 47 to 373, 2 to 373,
  23 to 377); classes 0x54 and 0x57 use row 3 and 0x5A row 4 of a per-variable table at 0x81C880 chosen by VAR 0x40F6
  (10 bytes per row: five song ids). Link battles and wild battles keep their normal music.
  Port: **carried** by `export_battle_music` (`upc/export_rules.py`), which wraps `GetBattleBGM` in pokemon.c with the class
  table and the music sets. Link and legendary battles keep the expansion's music, as the hack's own early exits do. Class 44
  has no name in the tool's class table, so its song (355) is skipped and reported. The same code is in the QoL build and in Rocket (36 sets).
- **Player avatar override** (`InitPlayerAvatar` at 0x5CA4C, code at 0x81FEF0): when flag 0x406 is set the avatar's gender
  is taken from VAR_0x8000 (unless 0xFF). Scripts use it to play as another character. Port: not carried.
- **Trainer pictures** (`CreateTrainerSprite` at 0x83862, 0x81 code at 0x826AE0, and `BattleSetup_GetTerrainId` at 0x7FF90,
  `FldEff_PokeballTrail` at 0xD28C6): classes 87 and 90 take their picture from a table at 0x826D90 indexed by the
  opponent's picture byte. Port: not carried; the expansion's own trainer pictures are used.
- **Summary screen** (`SetPokemonSummaryScreenMode` at 0x13A178, code at 0x84FF40): copies a move-type icon graphic (48 bytes
  per type, base 0x84FD00) into VRAM for the selected move. Cosmetic; the expansion has its own move type icons.
- **Scripted battle movesets** (`SetBattleMonMoveSlot` at 0x3EA46, code at 0x9568CC): when VAR 0x40FF is not 0, the battle mon
  gets up to four moves from VAR 0x8003 onward. Scripts use it to force an opponent or ally moveset. Port: not carried.
- **Battle UI and special animations** (hooks at 0x38668, 0x38A50, 0x33224, 0x2EC10, 0x2E438, 0x326C4, 0x3495C, 0x483A4,
  0x4BE80, 0x4BEDC, 0x154A0, 0x159DC; code 0x970460 to 0x9713CC): a special battle animation launcher (`LaunchBattleAnimation`
  and `InitAndLaunchSpecialAnimation`), health box placement and a hit animation. Not yet decoded in detail.
- **Overworld palettes, weather tint, sprites** (hooks 0x5F574 to 0x15D600; code 0x81D398 to 0x81DCC0): the hack's own dynamic
  palette loader and global field tint (grayscale or sepia modes), used by weather, reflections, disguises and the Fame
  Checker. Port: the expansion's dynamic palettes and weather cover the engine side; the tint modes themselves are not carried.
- **Save, flags** (0xA9CB90 and up): extended flags in RAM at 0x0203C000 with save sectors 30 and 31. Carried by the save
  converter; the port keeps the flags in SaveBlock3.
