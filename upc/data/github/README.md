# {name}

This is the source of {name}, made by the [Upgrade Project](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project) on pokeemerald-expansion. Change something here and GitHub builds the game again.

**Keep this repo private.** The maps, text and art belong to whoever made the game.

## Getting the game

Open **Releases** on this repo's page and download `{file}.gba`. It's always the newest one that built.

## Changing something on your phone

1. Find the file. Searching the repo for a few words somebody says works best.
2. Open the file, tap the pencil, change it, and tap **Commit changes**.
3. Wait for the build under **Actions**. If there's a red cross, open it: it says which file and line it didn't like.

| To change | Look in |
| --- | --- |
| What somebody says or does | `data/maps/<place>/scripts.inc` |
| Who stands where | `data/maps/<place>/map.json` |
| Trainers' teams | {trainers} |
| Wild Pokémon | `src/data/wild_encounters.json` |
| Pokémon | `src/data/pokemon/species_info/` |
| Engine settings | `include/config/` |

`SOURCE_GUIDE.md` lists every map, flag and variable. For maps themselves you need a computer: clone the repo and open it in Porymap.

Text keeps its codes: `\n` is a new line, `\p` a new box, and every text ends with `$`.
