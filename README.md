# Upgrade Project app 1.6

The app takes a FireRed, LeafGreen or Emerald game, or a hack of one, and moves it onto pokeemerald-expansion, all on your own device. Nothing gets uploaded.

New in this one:
- Once you pick a game, the picture at the top is that game. Its own player walks from town to town while it works. It's read from your ROM on your device, so none of it is in the download.
- The report at the end names what didn't come across. It used to point at a file you couldn't open, and listed Pokémon as missing that did come across. You can save the full report too.
- Ash Gray: the League admissions exam gives you its three Pokémon again. Before this you'd have taken it with your own team, so convert it again if you used 1.5. The finished pieces are kept, so it's quicker the second time.

**Android:** download `Upgrade-Project.apk` and open it. It updates over the old one.

**Browser:** open <https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/>. To run it yourself, unzip `Upgrade-Project-web.zip`, run `python3 -m http.server 8000` in that folder and open `http://localhost:8000`.

You need your own hack as a `.gba` file and an untouched copy of the game it was made from. There's no game in the download.

Things to know:
- It takes 5 to 30 minutes and wants about 1.5 GB of free memory. If it gets cut off, open it again and press Carry on.
- Ash Gray has been converted start to finish on a real phone. Nobody has played a converted game through to the end yet, so keep your original ROM and save.
- [What doesn't come across yet](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/limits.md)

GCC and binutils are inside, under the GPL v3. [Their sources and my changes](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/APP.md#licences).
