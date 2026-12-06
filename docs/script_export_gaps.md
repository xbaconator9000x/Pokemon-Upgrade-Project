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

## Remaining differences against the expansion's own ports (CI: 84 of 2,941 scripts, regression guard `--max-different 84`)

`tools/compare_scripts.py` decodes both builds and compares them command by command. After the fixes below, 2,857 of 2,941
compared scripts are identical. The 84 that differ, by cause (first difference per script, so one script can hide more):

| Count | Category | Cause | Real semantic difference? |
| --- | --- | --- | --- |
| 33 | `setvar` value | Item, TM and move numbers kept in plain variables (vending machine, game corner prize clerk, powder exchange, thirsty girl). FireRed ids are written as numbers; the expansion's item ids differ, so the numbers point at other items. The consumer sits in another script node, so the exporter cannot see that the variable holds an item. | **Yes**, until a data-flow pass names them. |
| 5 | `compare` value | Same cause (compare against an item id, for example Daisy's tea). | **Yes**. |
| 3 | `setfieldeffectargument`, `multichoice` id, `loadword` | Numeric families without a name pairing (slot machine arguments, two multichoice ids, one Trainer Tower pointer to a script of a different size). | Yes, small. |
| about 20 | `setorcopyvar` or other command against `nop` | The exporter writes `nop` for a FireRed special that has no expansion counterpart; the expansion's port does the job with other commands (starter and gift Pokemon, fossil, prize Pokemon, Safari Zone and Museum entrance, Cinnabar). Listed under "UNMAPPED" in `translation_issues_export.json`. | **Yes**: that behaviour is missing. |
| 6 | `fadescreenswapbuffers` against `fadescreen` | The expansion's port chose the buffer-swapping fade in these scripts. FireRed's own scripts use `fadescreen`. | No (equivalent fade). |
| about 10 | Restructured scripts | The expansion rewrote a script (in-game trade, day care, Bike Shop, Badge Guy, Nurse, vending machine exit, Oak's Lab). Commands differ but the intent is the same. | Not checked line by line. |
| 14 | `text` | The expansion edited the text (clerk greeting, size record units, gym defeat lines, Daisy's colour code). The ROM's text is exported, so for an edited hack the exported text is the right one. | No, expected. |
| 1 | `movement` | Day care woman: the expansion's port has an extra step. | No (port edit). |
| 1 each | `copyvar` destination, `specialvar` output | Variable renumbering inside the restructured trade script. | No. |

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
