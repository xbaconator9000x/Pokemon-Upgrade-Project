# Script export: what is mapped and what is not

`upc export --maps ...` writes `data/maps/<Map>/scripts.inc` for every selected map, plus
`data/scripts/upc_shared_frlg.inc` (scripts reachable from more than one map) and
`data/scripts/upc_stock_compat_frlg.inc` (stock FRLG blocks that files outside the exported maps still use).
The counts below are from vanilla FireRed on 30 November 2026 and have not been recounted since. Gaps that affect hacks are in [limits.md](limits.md).

Run on all 419 maps of a vanilla FireRed ROM (local run, 2026-11-30): 0 decode errors, 163 translation issues,
468 stock trainer blocks pruned. CI status is in `docs/progress_2026-11-30.md`.

## Naming

`<Base>_<EventScript|Text|Movement|Mart|Braille>_<Role>` with roles `Obj<n>`, `Coord_x_y`, `Sign_x_y`,
`MapScript_<Kind>` and S/T/M/P counters for child nodes. Shared nodes are `Shared_<Kind>_<Map>_<Role>`.
A ROM holds no labels, so the stock label at the same event position is used only as a hint, and only when no
file that stays already defines it. `LOCALID_` names come from the map.json object index, so scripts and map.json agree.

## Translation issues (translation_issues_export.json)

| Kind | Count | Result in the build |
| --- | --- | --- |
| FireRed specials with no expansion counterpart | 155 | `nop` (or `setvar out, 0` for specialvar) with an `@ UNMAPPED` comment |
| Unsupported commands (`checkpartymove` and similar) | 3 | left out, listed |
| Other (lossy, unknown) | 5 | listed |

Quest Log and Help System specials exist only because the packs are applied; they map to the packs' specials.

## Known semantic gaps

- Numeric constant families written as FireRed numbers because no name pairing exists: some multichoice ids
  (14 unmapped), `bufferstdstring` index 24, in-game trade, tutor, scrolling multichoice, prize and vending menus,
  fame checker, `setfieldeffectargument`. 18 values are reported as unmapped in the export report.
- 34 FireRed movement macros do not exist in the expansion (for example `walk_slower_down`); 11 uses are reported
  and written as raw bytes would not be correct, so they stay as the macro name and will fail to assemble if
  reached. CI shows whether any are in the selected maps.
- 3 texts use FireRed control function 18 and are kept as raw bytes.
- `callnative` scripts cannot be decoded by the comparison tool.
- Shared scripts use numeric local ids (the object table belongs to a map).
- The expansion's own port restructures about 45 scripts, which `tools/compare_scripts.py` reports as `command` differences.
- Re-exporting into an already exported tree keeps earlier compat blocks. Exporting a scratch tree needs `--no-scripts`.

## Remaining differences against the expansion's own ports (CI: 72 of 2,947 scripts, regression guard `--max-different 72`)

`tools/compare_scripts.py` decodes both builds and compares them command by command. What is left is deliberate or cosmetic:

| Category | Cause |
| --- | --- |
| `special`, `specialvar`, and most of `setvar` | Tutors, trades, list menus and the Trainer Fan Club keep FireRed's own numbers and go through helpers (`UpcMoveTutor`, `UpcTradeInfo`, `UpcListMenu`, `UpcFanName`, `UpcIsFan`). |
| `compare_var_to_value` variable | The rival's starter lives in FireRed's variable here. |
| `command`, `length` | The expansion rewrote the script (day care, trade, Bike Shop, nurse), or gives the present another way after `givemon`. |
| `text` | The game's own words, which is the point. |
| `setfieldeffectargument` | The slot machine's smiley: FireRed swaps two numbers there, and the player is found either way. |
| `loadword` | Trainer Tower scripts of another size. |

Item numbers in variables (berry powder shop, vending machine, Game Corner), choice box numbers, the Deoxys rock's map and the
Pokémon of `CreateEnemyEventMon` were on this list and are written by name now.

### Fixed in this pass

- **Braille signs.** The expansion's `braillemsgbox` closes the braille window (`closebraillemessage`); FireRed's scripts end with
  `releaseall`. The translator now writes `closebraillemessage` after the button press that follows `braillemessage`
  (19 scripts, a real bug: the window stayed open).
- **In-game trades and fan club members.** `setvar VAR_0x8008, INGAME_TRADE_*` and `setvar VAR_0x8004, FANCLUB_MEMBER*`
  are written as names (the expansion offsets both families). Recognised by the consumer: the called script runs
  `GetInGameTradeSpeciesInfo`, or the next special is a fan club one. An earlier, looser rule broke the gym leaders'
  `setvar VAR_0x8008, N` before `call EventScript_AwardBadge`; the consumer check is what keeps that from happening.
- **Move tutors.** `setvar VAR_0x8005, MOVETUTOR_*` before `call EventScript_ChooseMoveTutorMon` becomes `MOVE_*`.
- **`bufferstdstring`.** `STDSTRING_ITEMS_POCKET` and relatives map to the expansion's `STDSTRING_ITEMS` and relatives.
- **Comparison tool.** `callnative` is decoded in the expansion's two-word form and not compared by address (14 calls);
  `trainerbattle` text pointers (`cannot_battle`) are no longer followed as scripts. This removed 44 "undecodable" entries
  that were tool limits, not export bugs.
