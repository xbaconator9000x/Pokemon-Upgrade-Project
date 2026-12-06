from upc import codediff, resolve


def _setup(monkeypatch):
    monkeypatch.setattr(codediff, "parse_symbols", lambda t: [(0x100, "gGraphics_TitleScreen_GameTitleLogoTiles")])
    monkeypatch.setattr(codediff, "parse_map", lambda t: [{"section": ".text", "obj": "src/title_screen.o", "addr": 0x08000000, "size": 64}])
    monkeypatch.setattr(codediff, "module", lambda o: "src/title_screen")


def _roms(word_in_hack: bytes, filler: bytes = b"\x00"):
    base = bytearray(0x400)
    base[8:12] = (0x08000100).to_bytes(4, "little")
    hack = bytearray(base)
    hack[8:12] = word_in_hack
    for i in range(16, 64):
        hack[i] = filler[0]
    return bytes(base), bytes(hack)


def test_a_word_left_alone_is_in_place(monkeypatch):
    _setup(monkeypatch)
    b, h = _roms((0x08000100).to_bytes(4, "little"))
    assert resolve.title_status(b, h, "x")["gGraphics_TitleScreen_GameTitleLogoTiles"] == "in place"


def test_a_word_naming_new_data_is_repointed(monkeypatch):
    _setup(monkeypatch)
    b, h = _roms((0x08000200).to_bytes(4, "little"))
    assert resolve.title_status(b, h, "x")["gGraphics_TitleScreen_GameTitleLogoTiles"] == "repointed"


def test_rewritten_title_code_is_unverified(monkeypatch):
    _setup(monkeypatch)
    b, h = _roms((0x08000100).to_bytes(4, "little"), filler=b"\xAA")   # most of the code's bytes differ
    assert resolve.title_status(b, h, "x")["gGraphics_TitleScreen_GameTitleLogoTiles"] == "unverified"
