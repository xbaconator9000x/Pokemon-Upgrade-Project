"""What goes by a trainer's class around a battle: the song after a win and the emblem that covers the screen before it.

The engine has Emerald's rules: Team Aqua's and Team Magma's emblem and song, the League's song. FireRed has none of them, and a hack that renamed Emerald's old
classes got their emblem on its own people. The song is what the hack's routine answers (it is run on the ROM itself), the emblems are CFRU's table of them."""
from __future__ import annotations

import struct
from collections import Counter
from pathlib import Path

from .export_rules import _song_expr, _song_guards, _trainer_class
from .export_tilesets import lz77_decompress

WON, PLAY_BGM, STOP_SOUND = 0x15670, 0x722A0, 0x35314                    # FireRed 1.0: HandleEndTurn_BattleWon, PlayBGM, BattleStopLowHpSound
FLAGS, OPPONENT, HEARD = 0x02022B4C, 0x020386AE, 0x0203FFF0
TRAINERS = 0xFC00                                                        # a word that has the address of gTrainers
FOLDER = "graphics/upc_own/transitions"


def _classes(d: bytes) -> dict[int, int]:
    """class -> one trainer who has it."""
    from .export import TABLES
    table, out = struct.unpack_from("<I", d, TRAINERS)[0] - 0x08000000, {}
    for i in sorted(int(k) for k in TABLES["trainers"]):
        if i and 0 < table and table + 40 * i + 40 <= len(d):
            out.setdefault(d[table + 40 * i + 1], i)
    return out


def victory_songs(d: bytes) -> dict[int, int] | None:
    from .thumb import Gave, Thumb
    if d[0xAC:0xB0] != b"BPRE" or d[0xBC]:
        return None
    rom = bytearray(d)
    # PlayBGM only notes what it was asked for: ldr r1, [pc, #0]; strh r0, [r1]; bx lr
    rom[PLAY_BGM:PLAY_BGM + 12] = bytes.fromhex("0149" "0880" "7047" "0000") + struct.pack("<I", HEARD)
    rom[STOP_SOUND:STOP_SOUND + 2] = bytes.fromhex("7047")
    out = {}
    for c, trainer in _classes(d).items():
        cpu = Thumb(bytes(rom))
        cpu.write(FLAGS, 4, 8)
        cpu.write(OPPONENT, 2, trainer)
        try:
            cpu.call(0x08000000 + WON, limit=20000)
        except Gave:
            pass                                                          # what comes after the song needs a whole battle
        if song := cpu.read(HEARD, 2):
            out[c] = song
    return out or None


def emblems(d: bytes) -> list[tuple[int, int, int, int]]:
    """CFRU's gBattleTransitionLogos: (class, tiles, palette, map). Its first entry, 0xFF, is the one for raids."""
    def packed(p: int, most: int) -> int:
        o = p - 0x08000000
        n = int.from_bytes(d[o + 1:o + 4], "little") if 0 <= o < len(d) - 4 and d[o] == 0x10 else 0
        return n if 0 < n <= most else 0

    def row(a: int):
        c, tiles, pal, tmap = struct.unpack_from("<4I", d, a)
        return (c, tiles - 0x08000000, pal - 0x08000000, tmap - 0x08000000) if c < 0x100 and packed(tiles, 0x4000) and packed(tmap, 0x800) in (0x500, 0x800) and 0x08000000 <= pal < 0x08000000 + len(d) else None
    at = d.find(b"\xff\0\0\0")
    while at >= 0:
        if at % 4 == 0 and at + 32 <= len(d) and row(at) and row(at + 16):
            out, a = [], at + 16
            while a + 16 <= len(d) and (r := row(a)):
                out.append(r)
                a += 16
            return out
        at = d.find(b"\xff\0\0\0", at + 1)
    return []


def apply(tree: Path, d: bytes, dry_run: bool = False) -> list[str]:
    said = []
    f = tree / "src/battle_main.c"
    t = f.read_text() if f.exists() else ""
    a = t.find("        switch (GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA))\n        {\n        case TRAINER_CLASS_ELITE_FOUR:\n")
    if a >= 0:
        b = t.index("        }\n", a) + len("        }\n")
        heard = victory_songs(d)
        if heard:
            usual = Counter(heard.values()).most_common(1)[0][0]
            by: dict[int, list[str]] = {}
            for c, s in heard.items():
                if s != usual and (n := _trainer_class(tree, c)) and n not in by.setdefault(s, []):
                    by[s].append(n)
            by = {s: n for s, n in by.items() if n}
            used = {s: _song_expr(s)[1] for s in [*by, usual]}
            new = "        // upc: the song after a win, as the hack has it\n        switch (GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA))\n        {\n" + "".join(
                "".join(f"        case {n}:\n" for n in names) + f"            PlayBGM(UPC_SONG_{s} != 0 ? UPC_SONG_{s} : MUS_VICTORY_GYM_LEADER);\n            break;\n" for s, names in sorted(by.items()))
            new += f"        default:\n            PlayBGM(UPC_SONG_{usual} != 0 ? UPC_SONG_{usual} : MUS_VICTORY_TRAINER);\n            break;\n        }}\n"
            head = "\nstatic void HandleEndTurn_BattleWon(void)\n{"
            words = f"the song after a win: {len(by) + 1} of the hack's, by trainer class"
        else:
            used, head, words = {}, None, "the song after a win: FireRed's"
            new = ("        // upc: FireRed has one song for Gym Leaders and the Champion, one for everybody else\n        switch (GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA))\n        {\n"
                   "        case TRAINER_CLASS_LEADER_FRLG:\n        case TRAINER_CLASS_CHAMPION_FRLG:\n            PlayBGM(MUS_VICTORY_GYM_LEADER);\n            break;\n"
                   "        default:\n            PlayBGM(MUS_VICTORY_TRAINER);\n            break;\n        }\n")
        t = t[:a] + new + t[b:]
        if head and t.count(head) == 1:
            t = t.replace(head, "\n" + _song_guards(used) + "\n" + head, 1)
        elif head:
            t, words = None, "the song after a win: the engine's code is not as expected, left alone"
        if t and not dry_run:
            f.write_text(t)
        said.append(words)

    s, tr = tree / "src/battle_setup.c", tree / "src/battle_transition.c"
    t, u = (p.read_text() if p.exists() else "" for p in (s, tr))
    a, b = t.find("    if (trainerClass == TRAINER_CLASS_TEAM_MAGMA\n"), t.find("        return B_TRANSITION_AQUA;\n")
    if a < 0 or b < a:
        return said
    b += len("        return B_TRANSITION_AQUA;\n")
    rows = [(n, *x) for c, *x in emblems(d) if (n := _trainer_class(tree, c))]
    init, setgfx = "    DecompressDataWithHeaderVram(sTeamAqua_Tileset, tileset);\n    LoadPalette(sEvilTeam_Palette, BG_PLTT_ID(15), sizeof(sEvilTeam_Palette));\n", "    DecompressDataWithHeaderVram(sTeamAqua_Tilemap, tilemap);\n"
    if rows and u.count(init) == u.count(setgfx) == 1:
        files: dict[tuple, int] = {}
        for _, *x in rows:
            files.setdefault(tuple(x), len(files))
        if not dry_run:
            (tree / FOLDER).mkdir(parents=True, exist_ok=True)
            for (tiles, pal, tmap), i in files.items():
                for ext, at in (("4bpp.lz", tiles), ("bin.lz", tmap)):
                    (tree / FOLDER / f"emblem_{i}.{ext}").write_bytes(_stream(d, at))
                (tree / FOLDER / f"emblem_{i}.gbapal").write_bytes(d[pal:pal + 32])
        art = "".join(f'static const u32 sUpcEmblem{i}_Gfx[] = INCBIN_U32("{FOLDER}/emblem_{i}.4bpp.lz");\nstatic const u32 sUpcEmblem{i}_Map[] = INCBIN_U32("{FOLDER}/emblem_{i}.bin.lz");\n'
                      f'static const u16 sUpcEmblem{i}_Pal[] = INCBIN_U16("{FOLDER}/emblem_{i}.gbapal");\n' for i in files.values())
        art += ("\n// upc: the hack's emblems before a battle, by trainer class\nstatic const struct { u16 trainerClass; const u32 *gfx; const u32 *map; const u16 *pal; } sUpcEmblems[] =\n{\n"
                + "".join(f"    {{{n}, sUpcEmblem{files[tuple(x)]}_Gfx, sUpcEmblem{files[tuple(x)]}_Map, sUpcEmblem{files[tuple(x)]}_Pal}},\n" for n, *x in rows) + "};\n\n"
                "static u32 UpcEmblem(void)\n{\n    u32 i, trainerClass = GetTrainerClassFromId(TRAINER_BATTLE_PARAM.opponentA);\n\n    for (i = 0; i < ARRAY_COUNT(sUpcEmblems); i++)\n"
                "        if (sUpcEmblems[i].trainerClass == trainerClass)\n            break;\n    return i;\n}\n\nbool32 UpcHasEmblem(void)\n{\n    return UpcEmblem() < ARRAY_COUNT(sUpcEmblems);\n}\n\n")
        head = "static bool8 Aqua_Init(struct Task *task)\n{\n"
        u = u.replace(init, "    if (UpcHasEmblem())\n    {\n        DecompressDataWithHeaderVram(sUpcEmblems[UpcEmblem()].gfx, tileset);\n        LoadPalette(sUpcEmblems[UpcEmblem()].pal, BG_PLTT_ID(15), PLTT_SIZE_4BPP);\n    }\n    else\n    {\n"
                      + "".join("    " + x + "\n" for x in init.splitlines()) + "    }\n", 1)
        u = u.replace(setgfx, "    DecompressDataWithHeaderVram(UpcHasEmblem() ? sUpcEmblems[UpcEmblem()].map : sTeamAqua_Tilemap, tilemap);\n", 1).replace(head, art + head, 1)
        if '"battle.h"' not in u:
            u = u.replace('#include "global.h"\n', '#include "global.h"\n#include "battle.h"\n', 1)
        for inc in ("battle_setup.h", "data.h"):
            if f'"{inc}"' not in u:
                u = u.replace('#include "battle.h"\n', f'#include "battle.h"\n#include "{inc}"\n', 1)
        t = t[:a] + "    if (UpcHasEmblem()) // upc: the hack's own, instead of Team Aqua's and Team Magma's\n        return B_TRANSITION_AQUA;\n" + t[b:]
        t = t.replace("enum BattleTransition GetTrainerBattleTransition(void)\n{\n", "bool32 UpcHasEmblem(void);\nenum BattleTransition GetTrainerBattleTransition(void)\n{\n", 1)
        said.append(f"emblems before a battle: the hack's own {len(files)}, for {len(rows)} trainer classes")
        if not dry_run:
            tr.write_text(u)
    else:
        t = t[:a] + "    // upc: Team Aqua's and Team Magma's emblems are Emerald's\n" + t[b:]
        said.append("emblems before a battle: none, as in FireRed")
    if not dry_run:
        s.write_text(t)
    return said


def _stream(d: bytes, at: int) -> bytes:
    """One LZ77 stream as it is in the ROM."""
    from .own_opening import lz77_length
    raw = d[at:at + lz77_length(d, at)]
    lz77_decompress(d, at)
    return raw + bytes(-len(raw) % 4)
