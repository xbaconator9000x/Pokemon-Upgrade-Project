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
- **Trainer pictures** (`CreateTrainerSprite` hook at 0x83862, code at 0x826AE0): the picture drawn is read from the trainer's
  own table entry (byte 3, `trainerPic`) unless the picture id is 135 or 136 (the player pictures). The expansion does the same
  from `gTrainers[].trainerPic`, which the trainer exporter fills. Verdict: engine.
- **Trainer battle transitions** (`GetTrainerBattleTransition`, named `BattleSetup_GetTerrainId` in the map; hooks at 0x7FF90 and
  0xD28C6, code at 0x826B14 to 0x826B90, tables at 0x826D90 and 0x83FA740): special transition lists per trainer (Elite Four
  and the champion pick an entry from a table of 16 lists by the trainer's id) and for class 87 and 90. Port: **not carried**;
  the expansion picks mugshot transitions by the trainer's mugshot colour. Needs the tables read and a per-trainer transition
  override; queued.
- **Summary screen** (`SetPokemonSummaryScreenMode` at 0x13A178, code at 0x84FF40): copies a move-type icon graphic (48 bytes
  per type, base 0x84FD00) into VRAM for the selected move. Cosmetic; the expansion has its own move type icons.
- **Scripted initial moveset** (`SetBattleMonMoveSlot` in the map, really the level up loop of `GiveMonInitialMoveset`, hook at
  0x3EA46, code at 0x9568CC): while VAR 0x40FF is not 0 and VAR_0x8003 is not 0, the call that gives each level up move gives
  the four moves in VAR_0x8003 to VAR_0x8006 instead. Scripts use it to create a Pokemon with a chosen moveset. With 0 in
  VAR_0x8003 the hack gives no moves at all. Port: **carried** by `export_scripted_moveset` (that last case gives the level up
  moves, since a mon with no moves cannot battle). Same code in the QoL build; not in Rocket.
- **Battle UI block** (hooks at 0x38668, 0x38A50, 0x33224, 0x2EC10, 0x2E438, 0x326C4, 0x3495C, 0x483A4, 0x4BE80, 0x4BEDC, 0x154A0, 0x159DC;
  code 0x970460 to 0x9713CC): CFRU-style Mega Evolution (strings "X's Y is reacting to Z's Mega Ring!", "has evolved into Mega ...!"),
  with its trigger, healthbox indicator and turn order hook. The ROM has no Mega stones, Mega Ring or Dynamax item names, so it never
  runs. Port: nothing to carry. (Unbound has the real items, so the same block there is live and the expansion's Mega support applies.)
- **Overworld palettes, weather tint, sprites** (hooks 0x5F574 to 0x15D600; code 0x81D398 to 0x81DCC0): the hack's own dynamic
  palette loader and global field tint (grayscale or sepia modes), used by weather, reflections, disguises and the Fame
  Checker. Port: the expansion's dynamic palettes and weather cover the engine side; the tint modes themselves are not carried.
- **Save, flags** (0xA9CB90 and up): extended flags in RAM at 0x0203C000 with save sectors 30 and 31. Carried by the save
  converter; the port keeps the flags in SaveBlock3.

## Small changes inside larger routines (J&J v1.2 and the QoL build, both the same)

- `GetEvolutionTargetSpecies` (0x43156): evolution into a species above 151 no longer needs the National Dex. The expansion has no such limit.
- `GetWhoStrikesFirst` (0x14E1A, 0x14E60, 0x14F02, 0x14F40) and `CalculateBaseDamage` (0x3EE24, 0x3EE56, 0x3EE8C, 0x3EEC4): the
  gym badge stat boosts are gone (the FlagGet result is forced to 0 for flags 0x822, 0x824 and 0x826) and paralysis halves
  speed instead of quartering it. The expansion's Modern defaults (`B_BADGE_BOOST`, `B_PARALYSIS_SPEED`) do the same; its Classic
  profile gives the Gen 3 values back, which these hacks never had.
- `ObjectEventSetGraphicsId` (0x5F092, 0x5F114): skips the vanilla palette patch, since the hack loads palettes itself. Expansion: same.
- `TryWriteSpecialSaveSector` (0xDA5E0): returns 0xFF at once; the special sector is unused. No port change.


## J&J QoL RC125: the difficulty mode gate

One helper at 0x8FD1000 returns true when the halfword at SaveBlock1+0x11FA is 0x4A31 (or the 'CMJJ' word at 0x0203FBE8 says mode 1). 17 call sites in the ROM test it and branch to a rewritten body when it is true:
CalculateBaseDamage (0xF52004), AbilityBattleEffects (0xF52048), a battle-script routine at 0xF5208C, two AI spots (0xF520D0, 0xF52330), UproarWakeUpCheck (0xF52124, 0xF52168), IsRunningFromBattleImpossible (0xF521B4), GetMoveTarget (0xF52200), AI Random spots (0xF52244, 0xF52294), SetMoveEffect (0xF522E4), 0xF52384, ItemBattleEffects (0xF523D8), BufferStringBattle (0xF5241C), AddTextPrinterParameterized3/4 (0xF52460, 0xF524A4), plus RemoveBagItem (0x292810), Repel (0x292A60), ItemId_GetPrice (0xCB0844) and two more at 0xFBC4D8, 0xFBC814, 0xFDC184.
So QoL RC125 has an opt-in hard mode. The port carries the non-mode behaviour. The rewritten bodies are at 0xF548D5 .. 0xF56121 and have not been compared with vanilla yet; I read the IsRunningFromBattleImpossible one (0xF553F4) and it is the same shape as vanilla (Run Away, Shadow Tag, Arena Trap, held item), so the real differences need a diff, not a skim.

## J&J QoL v1.2: the Hard mode trainer tables (decoded)

Two complete trainer tables sit in the QoL ROM next to the official one. Rows are the vanilla FireRed struct (40 bytes: partyFlags, class, music, pic, name[12], items[4], double battle, aiFlags, partySize, party pointer):

| Table | Where | Rows |
|---|---|---|
| Official (Normal) | 0x23EAF0 | 742, trainer 1 first |
| Hard A | 0xEE8000 | 740, row t+1 is the Normal row t |
| Hard B | 0xF34000 | same rows as A |

Hard parties are custom-moves-and-held-item parties (partyFlags 3, 16 bytes a mon: IV, level, species, item, four moves) for every trainer. Levels are raised a little (a Level 5 trainer mon becomes 6), 140 of the 740 trainers have different species, held items are set, and aiFlags is 1031 for 640 trainers and 1807 for 90 (smart AI) against 1 in Normal. A and B differ in 345 rows, in moves and AI only (A gives a Sneasel Faint Attack, B swaps it for other moves), so one is the Classic set and the other the Modern set; which is which is not settled. Parties are at 0xF3C000 onward (B) and 0xEF0000 onward (A). `tools/jj_trainer_tables.py` reads the rows.

This is the data for the Hard feature pack: export both sets as a second trainer table and pick it from a Hard choice at New Game, the way the Battle Mode menu already picks Classic or Modern.
