# Script export: what is mapped and what is not

`upc export --maps ...` writes `data/maps/<Map>/scripts.inc` for every selected map, plus
`data/scripts/upc_shared_frlg.inc` (scripts reachable from more than one map) and
`data/scripts/upc_stock_compat_frlg.inc` (stock FRLG blocks that files outside the exported maps still use).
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
