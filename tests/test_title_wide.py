from upc import resolve

CODE = """static const struct BgTemplate sBgTemplates[] = {
    {
        .bg = 0,
        .charBaseIndex = 0,
        .mapBaseIndex = 31,
    }, {
        .bg = 1,
        .charBaseIndex = 1,
        .mapBaseIndex = 30,
    }, {
        .bg = 2,
        .charBaseIndex = 2,
        .mapBaseIndex = 29,
    }, {
        .bg = 3,
        .charBaseIndex = 3,
        .mapBaseIndex = 28,
    }
};
"""


def _png(tmp, tiles):
    d = tmp / "graphics/title_screen_frlg"
    d.mkdir(parents=True)
    (d / "copyright_press_start.png").write_bytes(resolve._indexed_png(bytes(32 * tiles), 4, 32, [(0, 0, 0)] * 16))


def test_empty_picture_header():
    assert resolve.is_empty_picture_header(bytes([0x10, 0, 0, 0, 9]))
    assert not resolve.is_empty_picture_header(bytes([0x10, 0, 5, 0]))
    assert not resolve.is_empty_picture_header(bytes([0x00, 0, 0, 0]))


def test_widening_moves_two_layers_once(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / resolve.TITLE_CODE).write_text(CODE)
    _png(tmp_path, 64)
    assert resolve.can_widen_logo(tmp_path) and resolve.widen_logo(tmp_path)
    t = (tmp_path / resolve.TITLE_CODE).read_text()
    assert ".bg = 1,\n        .charBaseIndex = 2" in t and ".bg = 2,\n        .charBaseIndex = 3" in t
    assert ".bg = 0,\n        .charBaseIndex = 0" in t and ".bg = 3,\n        .charBaseIndex = 3" in t
    assert resolve.widen_logo(tmp_path) and (tmp_path / resolve.TITLE_CODE).read_text() == t   # again changes nothing


def test_no_widening_when_the_copyright_picture_is_big(tmp_path):
    (tmp_path / "src").mkdir()
    (tmp_path / resolve.TITLE_CODE).write_text(CODE)
    _png(tmp_path, 300)
    assert not resolve.can_widen_logo(tmp_path)
