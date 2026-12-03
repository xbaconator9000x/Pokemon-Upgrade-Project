from upc import battle_mode as bm


def _tree(tmp_path):
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/config/battle.h").write_text("#define B_A GEN_LATEST\n#define B_B GEN_5\n#define B_NOT 3\n")
    d = tmp_path / "src/data"
    d.mkdir(parents=True)
    (d / "table.h").write_text(
        '#include "data/sub.h"\nconst u8 gText[] = _(\n    "x");\nconst struct Foo gFooInfo[] =\n{\n    [0] = { .a = 1 },\n};\n'
        'static const struct {\n    int a;\n} sPairs[] = {\n    {1},\n};\n')
    (d / "sub.h").write_text("static const u8 *const sAnims[] =\n{\n    a,\n};\n")
    return tmp_path


def test_profile_lists_only_generation_switches(tmp_path):
    t = _tree(tmp_path)
    assert bm.profile_names(t) == ["B_A", "B_B"]
    text = bm.profile_text(bm.profile_names(t))
    assert "#undef B_A\n#define B_A GEN_3" in text and "B_NOT" not in text


def test_top_level_symbols_follow_includes_and_anonymous_structs(tmp_path):
    t = _tree(tmp_path)
    assert bm.top_level_symbols(t, "data/table.h") == ["sAnims", "gText", "gFooInfo", "sPairs"]


def test_apply_wraps_the_include_and_is_idempotent(tmp_path):
    t = _tree(tmp_path)
    (t / "src/host.c").write_text('#include "global.h"\n#include "data/table.h"\n')
    (t / "include").mkdir(exist_ok=True)
    (t / "include/foo.h").write_text("extern const struct Foo gFooInfo[FOO_COUNT];\n")
    old = bm.TABLES
    bm.TABLES = [("src/host.c", "data/table.h", ["gFooInfo"])]
    try:
        r = bm.apply(t)
        assert r["failed"] == [] and r["declared"] == ["gFooInfo"]
        host = (t / "src/host.c").read_text()
        assert host.count('#include "data/table.h"') == 2 and "#define gFooInfo gFooInfoClassic" in host
        assert "#define gText gText_Classic" in host and "#define sAnims sAnims_Classic" in host
        assert "extern const struct Foo *gFooInfoActive;" in (t / "include/foo.h").read_text()
        assert "gFooInfoActive = modern ? gFooInfoModern : gFooInfoClassic;" in (t / "src/upc_battle_mode.c").read_text()
        r2 = bm.apply(t)
        assert (t / "src/host.c").read_text() == host and r2["failed"] == []
    finally:
        bm.TABLES = old
