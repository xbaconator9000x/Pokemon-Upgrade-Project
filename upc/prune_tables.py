"""Big tables that are empty, or that only Emerald's own maps use, left out of the ROM.

- Trainer slides (a trainer speaking in the middle of a battle): one row of pointers for every trainer, battle partner and
  difficulty, a third of a megabyte, and the expansion ships them empty. While they are empty one blank row serves everybody.
- The song of Mauville's bard: a sound for every species and move, 120 KB, in a game without Mauville.

- Only when the game is within a megabyte of the 32 MB a cartridge holds: the program the intro hands to a GameCube with Pokemon Colosseum on the
  other end of the cable, 160 KB. The one the GameCube sent itself is started then.
- Then too, in a FireRed game none of whose maps play it: the film of Rayquaza over Sootopolis, 70 KB.

They come back by setting the switch at the top of the file to TRUE.
"""
from __future__ import annotations

import re
from pathlib import Path


def slides(tree: Path) -> bool:
    p = Path(tree) / "src/trainer_slide.c"
    t = p.read_text() if p.exists() else ""
    if not t or "UPC_TRAINER_SLIDES" in t:
        return False
    tables = re.findall(r"static const u8\* const s(?:Frontier)?TrainerSlides\[DIFFICULTY_COUNT\]\[[^\n]*\]\[TRAINER_SLIDE_COUNT\] =\n\{\n.*?\n\};\n", t, re.S)
    if len(tables) != 2 or any(re.search(r"COMPOUND_STRING|\[TRAINER_|_\(|NULL|#include", x.split("=\n", 1)[1]) for x in tables):
        return False            # someone has filled them
    use = "    if (gBattleTypeFlags & BATTLE_TYPE_FRONTIER)\n        return sFrontierTrainerSlides[difficulty][trainerId];\n    else\n        return sTrainerSlides[difficulty][trainerId];\n"
    if use not in t:
        return False
    first, last = t.index(tables[0]), t.index(tables[1]) + len(tables[1])
    t = (t[:first] + "#define UPC_TRAINER_SLIDES FALSE // TRUE once there are slides to write: the tables take 330 KB\n\n#if UPC_TRAINER_SLIDES\n" + t[first:last]
         + "#else\nstatic const u8 *const sNoTrainerSlides[TRAINER_SLIDE_COUNT] = {NULL};\n#endif\n" + t[last:])
    t = t.replace(use, "#if UPC_TRAINER_SLIDES\n" + use + "#else\n    return sNoTrainerSlides;\n#endif\n", 1)
    p.write_text(t)
    return True


def bard(tree: Path) -> bool:
    p = Path(tree) / "src/bard_music.c"
    t = p.read_text() if p.exists() else ""
    if not t or "UPC_BARD" in t:
        return False
    for name, table, words in (("pokemon", "sBardSoundTemplates_Pokemon", "const enum Species gNumBardWords_Species = NUM_SPECIES;"), ("moves", "sBardSoundTemplates_Moves", "const enum Move gNumBardWords_Moves = MOVES_COUNT;")):
        inc, use = f'#include "data/bard_music/{name}.h"\n', f"        ptr = {table};\n"
        if inc not in t or use not in t:
            return False
        t = t.replace(inc, f"#if UPC_BARD\n{inc}#else\n{words}\n#endif\n", 1).replace(use, f"#if UPC_BARD\n{use}#else\n        return sEmptyPhonemeTemplate;\n#endif\n", 1)
    first = t.index('#include "data/bard_music/') if t.index('#include "data/bard_music/') < t.index("#if UPC_BARD") else t.index("#if UPC_BARD")
    t = t[:first] + "#define UPC_BARD FALSE // the bard of Mauville sings every species and move: 120 KB\n" + t[first:]
    p.write_text(t)
    return True


def colosseum(tree: Path) -> bool:
    data = Path(tree) / "data/multiboot_pokemon_colosseum.s"
    if not data.exists() or '.incbin "data/mb_colosseum.gba"' not in (d := data.read_text()):
        return False
    done = 0
    for n in ("src/intro.c", "src/intro_frlg.c"):
        p = Path(tree) / n
        if not p.exists():
            continue
        t, k = re.subn(r"^( +)(CpuCopy16\(&?gMultiBootProgram_PokemonColosseum_Start,[^\n]*\n)", r"\1if (UPC_COLOSSEUM)\n\1    \2", p.read_text(), flags=re.M)
        if k:
            i = t.index("#include")
            t = t[:i] + "#define UPC_COLOSSEUM FALSE // the program for Pokemon Colosseum left out: 160 KB (put .incbin back in data/multiboot_pokemon_colosseum.s for it)\n" + t[i:]
            p.write_text(t)
            done += 1
    if done:
        data.write_text(d.replace('.incbin "data/mb_colosseum.gba"', ".space 4 @ upc: was .incbin \"data/mb_colosseum.gba\""))
    return bool(done)


def rayquaza(tree: Path) -> bool:
    """Script_DoRayquazaScene goes straight on to what comes after the film, and the compiler leaves out what only the film uses."""
    tree = Path(tree)
    p = tree / "src/rayquaza_scene.c"
    t = p.read_text() if p.exists() else ""
    start = "void DoRayquazaScene(u8 animId, bool8 endEarly, MainCallback exitCallback)\n{\n"
    if start not in t or "UPC_RAYQUAZA" in t:
        return False
    for f in list(tree.glob("data/maps/*/scripts.inc")) + list(tree.glob("data/scripts/upc_*.inc")):
        if (f.parent.name.startswith("UpcMap") or f.parent.name.endswith("_Frlg") or f.name.startswith("upc_")) and "Script_DoRayquazaScene" in f.read_text(errors="replace"):
            return False            # the hack plays it
    t = t.replace(start, start + "    if (!UPC_RAYQUAZA_SCENE)\n    {\n        SetMainCallback2(exitCallback);\n        return;\n    }\n", 1)
    i = t.index("#include")
    p.write_text(t[:i] + "#define UPC_RAYQUAZA_SCENE FALSE // Emerald's film of Rayquaza over Sootopolis left out: 70 KB (TRUE brings it back)\n" + t[i:])
    return True


def apply(tree: Path, frlg: bool = True) -> dict:
    from . import romsize
    tight = romsize.estimate(Path(tree)) > romsize.LIMIT - 1024 * 1024
    return {"colosseum": tight and colosseum(tree), "rayquaza_scene": tight and frlg and rayquaza(tree), "trainer_slides": slides(tree), "bard": frlg and bard(tree)}
