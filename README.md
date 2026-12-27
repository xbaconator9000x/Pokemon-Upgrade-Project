# Upgrade Project app 1.5

The app takes a FireRed, LeafGreen or Emerald game, or a hack of one, and moves it onto pokeemerald-expansion, all on your own device. Nothing gets uploaded.

**Android:** download `Upgrade-Project.apk` and open it. Android will ask if you want to allow the install.

**Browser:** unzip `Upgrade-Project-web.zip`, run `python3 -m http.server 8000` in that folder and open `http://localhost:8000`.

You need your own hack as a `.gba` file and an untouched copy of the game it was made from. There's no game in the download.

Things to know:
- It takes 5 to 30 minutes and wants about 1.5 GB of free memory. If it gets cut off, open it again and press Carry on.
- I've tested it start to finish in Chrome on a computer. The APK hasn't been through a full run on a real phone yet, so tell me how it goes.
- Converted games build and boot, but nobody has played one through to the end. Keep your original ROM and save.
- [What doesn't come across yet](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/limits.md)

GCC and binutils are inside, under the GPL v3. [Their sources and my changes](https://github.com/xbaconator9000x/Pokemon-Upgrade-Project/blob/main/docs/APP.md#licences).
