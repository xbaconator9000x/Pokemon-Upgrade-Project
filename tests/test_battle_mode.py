import shutil
import subprocess

import pytest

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


def _effects_tree(tmp_path, same_host):
    t = tmp_path
    (t / "include/config").mkdir(parents=True)
    (t / "include/config/item.h").write_text("#define I_HEAL GEN_LATEST\n")
    (t / "src/data/pokemon").mkdir(parents=True)
    (t / "src/data/pokemon/item_effects.h").write_text(
        "#if I_HEAL >= GEN_7\nconst u8 gItemEffect_Potion[1] = {60};\n#else\nconst u8 gItemEffect_Potion[1] = {20};\n#endif\n")
    (t / "src/data/items.h").write_text("const struct Item gItemsInfo[] =\n{\n    [0] = { .effect = gItemEffect_Potion },\n};\n")
    (t / "include/item.h").write_text("extern const struct Item gItemsInfo[1];\n")
    eff, items = '#include "data/pokemon/item_effects.h"\n', '#include "data/items.h"\n'
    head = '#include "global.h"\n'
    if same_host:
        (t / "src/item.c").write_text(head + eff + items)
    else:
        (t / "src/item.c").write_text(head + "extern const u8 gItemEffect_Potion[];\n" + items)
        (t / "src/pokemon.c").write_text(head + eff)
    return t


GLOBAL_H = """#include <stddef.h>
#include <stdint.h>
typedef uint8_t u8; typedef uint8_t bool8; typedef int bool32;
#define EWRAM_DATA
#define TRUE 1
#define FALSE 0
#define GEN_3 3
#define GEN_7 7
#define GEN_LATEST 9
#include "config/item.h"
struct Item { const u8 *effect; };
#include "item.h"
"""


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs a host gcc")
@pytest.mark.parametrize("same_host", [True, False])
def test_item_effects_follow_the_mode_when_compiled(tmp_path, monkeypatch, same_host):
    t = _effects_tree(tmp_path, same_host)
    monkeypatch.setattr(bm, "TABLES", [("src/item.c", "data/items.h", ["gItemsInfo"])])
    r = bm.apply(t)
    assert r["failed"] == []
    before = (t / "src/item.c").read_text()
    assert bm.apply(t)["failed"] == [] and (t / "src/item.c").read_text() == before
    (t / "include/global.h").write_text(GLOBAL_H)
    (t / "main_test.c").write_text(
        '#include <stdio.h>\n#include "global.h"\n#include "upc_battle_mode.h"\nint main(void){UpcSetBattleMode(1);int a=gItemsInfo[0].effect[0];'
        'UpcSetBattleMode(0);printf("%d %d",a,gItemsInfo[0].effect[0]);return 0;}\n')
    srcs = [str(p) for p in (t / "src").glob("*.c")]
    subprocess.run(["gcc", "-I", str(t / "include"), "-I", str(t / "src"), *srcs, str(t / "main_test.c"), "-o", str(t / "x")], check=True)
    assert subprocess.run([str(t / "x")], capture_output=True, text=True).stdout == "60 20"


def test_generation_names_are_not_switches_and_reusable_tms_follow_the_mode(tmp_path):
    t = _tree(tmp_path)
    (t / "include/config/general.h").write_text("#define GEN_LATEST GEN_9\n")
    (t / "include/config/item.h").write_text("#define I_REUSABLE_TMS FALSE // note\n")
    assert bm.profile_names(t) == ["B_A", "B_B"]
    bm.set_modern_flags(t)
    assert "#define I_REUSABLE_TMS TRUE // note" in (t / "include/config/item.h").read_text()
    assert "#define I_REUSABLE_TMS FALSE" in bm.profile_text([], bm.flag_names(t))
