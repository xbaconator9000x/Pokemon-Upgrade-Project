# Notes on the engines

The app fetches these when you pick a game that was made with pokeemerald-expansion, one compiled from the source of FireRed, LeafGreen, Ruby, Sapphire or Emerald, or Pokémon Monomyth, which has an engine of its own. They tell it where things are in the game: a short hash for every instruction, where the routines begin and what a few of them are called. There's no game and no code in them.

`tools/gen_engine_print.py` and `tools/gen_game_print.py` on the main branch make them, and [docs/APP.md](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/APP.md) says more.
