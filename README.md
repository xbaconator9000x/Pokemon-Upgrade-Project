# Upgrade Project app 1.8

The app takes a FireRed, LeafGreen or Emerald game, or a hack of one, and moves it onto pokeemerald-expansion, all on your own device. Nothing gets uploaded.

New in this one:
- With followers on, your Pokémon goes back in its ball for story scenes, and while the same Pokémon is already on the screen. No more two Pikachu in Ash Gray.
- On Android it should now keep working while you use other apps. Before this it froze a few minutes after you left it, so a game could take an hour. It's still quickest with the app open.
- The report says what it means. It used to list things as missing that were only left to the new engine.

New since 1.6: the picture at the top is your own game, read from your ROM on your device, and Ash Gray's League admissions exam gives you its three Pokémon again.

**Android:** download `Upgrade-Project.apk` and open it. It updates over the old one.

**Browser:** open <https://xbaconator9000x.github.io/Pokemon-Upgrade-Project/>. To run it yourself, unzip `Upgrade-Project-web.zip`, run `python3 -m http.server 8000` in that folder and open `http://localhost:8000`.

You need your own hack as a `.gba` file and an untouched copy of the game it was made from. There's no game in the download.

Things to know:
- It takes 5 to 30 minutes and wants about 1.5 GB of free memory. If it gets cut off, open it again and press Carry on.
- Ash Gray has been converted start to finish on a real phone. Nobody has played a converted game through to the end yet, so keep your original ROM and save.
- [What doesn't come across yet](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/limits.md)

GCC and binutils are inside, under the GPL v3. [Their sources and my changes](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/APP.md#licences).
