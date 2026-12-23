# Review queue

Work through these in order. For each cluster: read the hack's new code in disassembly (`/tmp/discode.py` style, or
`upc codediff --disasm`), write what it does in `docs/review-decoded.md`, then either implement the equivalent in the port,
or record why the expansion already covers it. Update the verdict in `upc/reviews/<hack>.json` and tick it here.
Commit and push after each cluster. Run `python3 -m pytest -q tests` (deselect `test_chain_with_the_slow_parts_faked` if the
disk has under 2 GB free).

Order: J&J v1.2, J&J QoL, Rocket, Odyssey, Unbound. Cluster lists: `docs/review-clusters.md`.

- [x] J&J v1.2: trainer battle music (class table, per-variable table): `export_battle_music`; also covers the QoL build and Rocket
- [x] J&J v1.2: player avatar override flag 0x406: `export_avatar_override`
- [x] J&J v1.2: trainer picture table (engine equivalent)
- [ ] J&J v1.2: trainer battle transitions per trainer (tables at 0x826D90, 0x83FA740)
- [x] J&J v1.2: scripted movesets (VAR 0x40FF): `export_scripted_moveset`
- [x] J&J v1.2: battle UI block 0x970460 to 0x9713CC is dormant Mega Evolution code (no stones or ring in the game)
- [ ] J&J v1.2: global field tint modes
- [ ] J&J v1.2: remaining small routines (GetEvolutionTargetSpecies, MovePlayerNotOnBike, StartTrainerBattle, NewGameInitData, ItemUseCB_EvolutionStone, UpdateRepelCounter, FieldUseFunc_Repel, SetMoveEffect, GetMoveTarget, CalculateBaseDamage)
- [ ] J&J QoL RC125 (95 routines): diff against v1.2 first, since most are shared
- [ ] Rocket (60)
- [ ] Odyssey (151)
- [ ] Unbound (537): start with the 49 gaps, then the 115 that were sorted by name only

- [x] Bag capacity: exporter `bag_capacity` raises the pockets to at least FireRed's 42/30/13/58/43 and to the hack's own (QoL 250 via SetBagPocketsPointers immediates, Odyssey 400, Unbound table at its pocket copy 450/75/50/128/75). Measured limit: the expansion's SaveBlock1 assert fails at 246 pocket slots in total (Items max 90 with the other pockets at default; measured with the real compiler flags), so the exporter clamps to 240 slots, Items first: QoL 250 -> 84, Odyssey 400 -> 84, Unbound 450/75/50/128/75 -> 84/30/16/64/46. Saves with more items than that cannot fit; the save converter must drop or report the overflow. Fixed on 23 December 2026: the port leaves the e-Reader and Mystery Gift buffers out of the save when the bag needs the room (495 more slots).

- Note: Unbound's 'level cap' label on CreateBoxMon, PokemonUseItemEffects and the other 'level cap' gaps came from name matching and is wrong for CreateBoxMon (decoded: CFRU CreateBoxMon). The rest of the Unbound gap labels need the same decode before they can be trusted.
- [x] QoL difficulty mode gate (17 sites) found; the rewritten bodies at 0xF548D5-0xF56121 still need a vanilla diff.

- [x] J&J Hard trainer tables found and decoded (0xEE8000 and 0xF34000, 740 rows each; docs/review-decoded.md). Next: export them as a Hard party set and a Hard choice at New Game; decide which table is Classic and which Modern.
- [x] Modern TM prices exporter (modern_tm_prices).
- Expansion already has Nature Mints, Bottle Caps, Power items, Exp. Share (= Exp. All) as items; the QoL README's item package is data placement (shops, maps), not engine work.
