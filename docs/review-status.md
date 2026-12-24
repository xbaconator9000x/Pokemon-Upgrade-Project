# Code review status, every test ROM (22 Dec 2026)

"Review" means the hack changed a routine, nothing carries it, and nobody has read what it does yet. Such a routine runs as the
expansion's own version in the port. Ash Gray is at 0 (all 65 read). UV 1.22 is FireRed 1.1 and needs that base to audit. Squirrels
changes no code.

| Area | J&J official v1.2 | J&J QoL RC125 | Rocket Edition | Odyssey | Unbound |
|---|---|---|---|---|---|
| battle | 17 | 25 | 14 | 26 | 126 |
| overworld, sprites, palettes, weather | 32 | 35 | 32 | 50 | 159 |
| menus, bag, storage, Pokédex | 7 | 20 | 9 | 42 | 152 |
| saves, flags, events | 6 | 7 | 1 | 9 | 15 |
| link, sound, system | 5 | 8 | 4 | 24 | 85 |
| **total** | 67 | 95 | 60 | 151 | 537 |

565 different routines in all; 38 are on the list for all five ROMs, 398 for one only (mostly Unbound).

## Found while reading the saves, flags and events routines

- **J&J v1.2 grew the save.** Its `GetFlagAddr` (0xA9CB90) sends flags 0x900 to 0x18FF to RAM at 0x0203C000, and its save hook writes
  that RAM to two extra sectors, 30 and 31 (0xFF0 bytes from 0x0203C038 and 0xFF0 from 0x0203D028). v1.1 and the QoL build have
  neither. The save converter now finds this routine by its first instructions and reads those sectors, so v1.2 flags convert; a v1.1
  save has no such sectors and its extra flags read as clear. Before this the converter assumed Ash Gray's layout for every hack.
- Unbound has a similar flag routine with its RAM at 0x0203C100, but no matching save hook was found next to it: not converted yet.

Unbound: 422 of the 537 routines now have a verdict from CFRU's own annotations (`docs/review-unbound.md`, `upc audit --reviews upc/reviews/unbound.json`); 115 have no CFRU note and stay unread; 27 are Unbound mechanics the port lacks.


## Register for every hack (upc/reviews/*.json)

| Hack | Routines | engine | carried | na | gap | unread |
|---|---|---|---|---|---|---|
| Unbound | 537 | 414 | 36 | 38 | 49 | 0 |
| Rocket | 60 | 49 | 1 | 2 | 8 | 0 |
| Odyssey | 151 | 111 | 7 | 9 | 13 | 11 |
| J&J official v1.2 | 67 | 50 | 8 | 1 | 7 | 1 |
| J&J QoL RC125 | 95 | 68 | 4 | 3 | 9 | 11 |

What the verdicts rest on. Unbound is built on CFRU, so CFRU's own patch notes say what each patch is for. For Rocket, Odyssey
and the two J&J builds, the same join only says which vanilla routine sits at the changed address and what CFRU does there.
It does not decode what that hack changed, so those four registers are a first sort, not a finished review.

Read in disassembly (J&J v1.2, the 23 routines with a small or logic diff):

- `GetWhoStrikesFirst`: paralysis speed cut changed from a quarter to a half (Gen 7). The expansion's default is the same
  (`B_PARALYSIS_SPEED`), so Modern mode matches and Classic mode gives the Gen 3 quarter.
- `TryWriteSpecialSaveSector` returns at once, so the special save sector is never written. The expansion has no such sector.
- `LoadPlayerObjectReflectionPalette` returns at once (the hack draws its own reflection); `SetUpReflection` has two stubbed helpers.
- `GetFlagAddr` is the extended flag area, already carried (`docs/save-converter.md`).
- `GetEvolutionTargetSpecies`, `ObjectEventSetGraphicsId`, `TradeEvolutionScene`, `GetMoveTarget` and `CalculateBaseDamage`:
  one-instruction branch or constant changes inside larger routines (forced branches, a type check zeroed). Their intent is not yet decoded.
- `StartTrainerBattle`, `NewGameInitData`, `SetCurrentAndNextWeather`, `UpdateSpritePaletteWithWeather`, `ItemUseCB_EvolutionStone`:
  rewritten or jump to new code. Not decoded.
- `BattleSetup_GetBattleTowerBattleTransition`: a load narrowed from 16 to 8 bits (data width only).

Hook targets were scanned for the vanilla functions and RAM they refer to (`tools/hook_sig.py`, results stored in each register entry as `calls`, `ram`, `target`); clusters are in `docs/review-clusters.md`. Names with +0x offsets are literal words that happen to fall inside a vanilla routine, so treat them as pointers, not calls.

## J&J v1.2 patcher (supplied by Wade)

The official patcher page ships the QoL pack as byte runs on top of the official v1.2 ROM (English CRC 847da691). Layers: `qol` (4303 runs, 738 KB), `jessie` (Play as Jessie, 3208 runs) and `signs` (translated station signs). Its own description of the QoL pack: "Hard mode, TM and item changes, Exp. All and the rest of the QoL list". That confirms the difficulty mode found in the code (marker 0x4A31 at SaveBlock1+0x11FA, helper at 0xFD1000, 'CMJJ' override word) is a shipped feature, not an accident. Patched ROMs rebuilt from the layers: `jj_qol_v12_patcher.gba` (QoL only) and `jj_qol_v12_patcher_jessie.gba` (QoL plus Jessie). The helper, the 'CMJJ' words (0xFD1038, 0xFD1074) and the 0x4A31 compares are present in them too, so the RC125 findings carry over.

## J&J patch pack README (older patcher, v1.1)

The README lists what the QoL pack contains: a Classic/Modern battle mode menu at New Game (Classic = Gen III rules, Modern = physical/special split and updated abilities); Hard mode, an optional New Game question that gives trainers stronger teams, held items, battle items, boss movesets and smarter AI, locked into the save; an L button move info panel; reusable TMs and repriced TMs in Modern; Light Ball for Raichu and Pichu; Pickup, Rare Candy and Route 2 fixes; a bigger Items pocket, 5 digit prices, Nature Mints, Bottle and Gold Caps, Power items, EV lowering berries and the EV and IV scientists; the Exp. All key item; a mode tag on Continue and the save menu; nature stat colours; replacement title music.

Correction to the earlier cluster note: I called the whole 17-site gate "hard mode". The README says there are two switches, so the 0x4A31 gate that covers damage, abilities, items, text printers and TM prices is most likely Modern battle mode, and the AI/trainer switch at SaveBlock1+0xF7E bit 0 is Hard. The port already has Classic and Modern profiles, so the Modern part is mostly covered. Hard (stronger teams, held items, battle items, boss movesets, smarter AI) is the real gap. Still to confirm by decoding the New Game menu.

## Ghost Grey and Radical Red (24 Dec 2026)

| Hack | Routines | engine | carried | na | gap |
|---|---|---|---|---|---|
| Ghost Grey | 42 | 26 | 3 | 12 | 1 |
| Radical Red | 442 | 315 | 75 | 29 | 23 |

Ghost Grey's in-place edits were read one by one; its battle hooks are the public battle upgrade Rocket also uses, taken over by name.
Radical Red is a build of CFRU: 428 of its 442 routines are hooked by Unbound as well, and those verdicts come from CFRU's source and
Unbound's review, not from reading Radical Red's own copy again. What backs them up is running the result: every carried routine, every
added move and species and every map script was run in the built port (`tools/harness/README.md`).

## 24 December 2026

Every script and routine of the ports is also run in an emulator (`tools/harness/runscripts.py`). See [cfru-features.md](cfru-features.md) for the
Unbound and Radical Red features read and carried since the counts above.

Last full run, on builds of 24 December 2026: every routine and script of Unbound, Radical Red, Ghost Grey, J&J v1.2 and the J&J QoL build,
with no crash, freeze or unwanted restart. Odyssey, Rocket Edition and Ash Gray had the same run on the builds just before the last fixes; their
final builds were only started up. Nobody has played any of them from start to finish.

Found by that run and fixed for every hack:

- healing at a Pokemon Center before using the Union Room could write over memory and crash (a fault of the expansion's FireRed mode);
- texts over 1,000 letters ran past the message buffer; they are now shown in parts;
- some of a hack's own routines were taken for a restart of the game (entering one of Unbound's cities, a service in Radical Red);
- a partner battle's spare Pokemon were kept where the start of a battle wipes memory (never in a finished release).
