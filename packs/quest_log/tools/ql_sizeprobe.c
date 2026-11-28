// CI-only probe: each line fails to compile on purpose, and the error text carries the number
// (type 'char (*)[N]'). Not part of the pack proper.
#include "global.h"
#include <stddef.h>
#define PROBE(name, expr) char (*name)[expr] = 1;
PROBE(probe_sizeof_sb1, sizeof(struct SaveBlock1))
PROBE(probe_off_secretBases, offsetof(struct SaveBlock1, secretBases))
PROBE(probe_off_playerRoomDecorations, offsetof(struct SaveBlock1, playerRoomDecorations))
PROBE(probe_off_tvShows, offsetof(struct SaveBlock1, tvShows))
PROBE(probe_off_contestWinners, offsetof(struct SaveBlock1, contestWinners))
PROBE(probe_off_daycare, offsetof(struct SaveBlock1, daycare))
PROBE(probe_off_pokeblocks, offsetof(struct SaveBlock1, pokeblocks))
PROBE(probe_off_questLog, offsetof(struct SaveBlock1, questLog))
PROBE(probe_sizeof_questLog, sizeof(((struct SaveBlock1 *)0)->questLog))
PROBE(probe_sizeof_secretBases, sizeof(((struct SaveBlock1 *)0)->secretBases))
