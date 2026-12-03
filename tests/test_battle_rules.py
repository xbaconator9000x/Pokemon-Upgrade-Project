import shutil
import subprocess

import pytest

from upc import battle_rules as br

NAMES = {"B_A", "B_B"}

SRC = """#include "global.h"
#define SIZE (B_A >= GEN_7 ? 4 : 2)
static const int sTable[] = { B_A >= GEN_7 ? 1 : 0 };
#if B_A >= GEN_7
static const int sFile = 1;
#else
static const int sFile = 0;
#endif
int Expr(void) { return B_A >= GEN_7; }
int Reversed(void) { return GEN_5 <= B_B; }
int Block(int x)
{
    x += 0; // B_A in a comment, "B_A" in a string below
    const char *s = "B_A >= GEN_7";
#if B_A >= GEN_7
    x += 100;
#elif B_B >= GEN_5 && B_A >= GEN_3
    x += 10;
#else
    x += 1;
#endif
    return x + (s != 0) - 1;
}
int Nested(void)
{
    int x = 0;
#if B_A >= GEN_5
#if B_B >= GEN_5
    x = 2;
#endif
    x += 1;
#endif
    return x;
}
int Constants(int v)
{
    static const int sIn = B_A >= GEN_7;
    switch (v)
    {
    case B_A >= GEN_7:
        return sIn;
    }
    return 0;
}
int Declares(void)
{
#if B_A >= GEN_7
    int y = 5;
#else
    int y = 6;
#endif
    return y;
}
int PartOfIf(int x)
{
    if (x)
#if B_A >= GEN_7
        x = 7;
#else
        x = 3;
#endif
    return x;
}
"""


def _tree(tmp_path):
    (tmp_path / "include/config").mkdir(parents=True)
    (tmp_path / "include/config/battle.h").write_text("#define B_A GEN_LATEST\n#define B_B GEN_5\n")
    (tmp_path / "src").mkdir()
    (tmp_path / "src/code.c").write_text(SRC)
    return tmp_path


def test_constant_contexts_and_unsafe_blocks_are_left_and_listed(tmp_path):
    t = _tree(tmp_path)
    r = br.apply(t)
    out = (t / "src/code.c").read_text()
    for kept in ("#define SIZE (B_A >=", "sTable[] = { B_A >=", "#if B_A >= GEN_7\nstatic const int sFile", "sIn = B_A >=",
                 "case B_A >=", "// B_A in a comment", '"B_A >= GEN_7"'):
        assert kept in out
    assert r["blocks"] == 4  # three plain blocks, and the one-variable ladder in Declares
    reasons = " ".join(x[3] for x in r["left_if"])
    assert "larger statement" in reasons and "outside a function" in reasons
    assert "case label" in " ".join(x[3] for x in r["left_expr"])
    assert br.apply(t)["blocks"] == 0 and (t / "src/code.c").read_text() == out


def test_macro_arguments_are_not_rewritten():
    src = "int F(void)\n{\n    return SOME_MACRO(B_A);\n}\n"
    out, n, left = br.rewrite_expressions(src, NAMES)
    assert out == src and n == 0 and "by hand" in left[0][2]


def test_enum_and_array_size_inside_a_function_stay_constant():
    src = "void F(void)\n{\n    enum { X = B_A >= GEN_7 };\n    int a[B_A >= GEN_7 ? 2 : 1];\n}\n"
    assert br.rewrite_expressions(src, NAMES)[1] == 0


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs a host gcc")
def test_converted_code_compiles_and_follows_the_mode(tmp_path):
    t = _tree(tmp_path)
    br.apply(t)
    (t / "include/global.h").write_text(
        "typedef unsigned char bool8;\n#define GEN_3 3\n#define GEN_5 5\n#define GEN_7 7\n#define GEN_LATEST 9\n#include \"config/battle.h\"\n")
    (t / "main_test.c").write_text(
        '#include <stdio.h>\n#include "global.h"\nbool8 gUpcClassic;\nint Expr(void),Reversed(void),Block(int),Nested(void),Declares(void),PartOfIf(int);\n'
        'int main(void){for(int c=0;c<2;c++){gUpcClassic=c;printf("%d %d %d %d %d %d;",Expr(),Reversed(),Block(0),Nested(),Declares(),PartOfIf(1));}return 0;}\n')
    subprocess.run(["gcc", "-I", str(t / "include"), str(t / "src/code.c"), str(t / "main_test.c"), "-o", str(t / "x")], check=True)
    # the last one is a block the converter refuses, so it keeps the Modern result in both modes
    assert subprocess.run([str(t / "x")], capture_output=True, text=True).stdout == "1 1 100 3 5 7;0 0 1 0 6 7;"


def test_calls_to_functions_that_exist_only_sometimes_keep_the_compile_time_block(tmp_path):
    t = _tree(tmp_path)
    (t / "src/code.c").write_text('#include "global.h"\n#if B_A < GEN_5\nstatic void Old(void);\n#endif\n'
                                  "void F(void)\n{\n#if B_A < GEN_5\n    Old();\n#endif\n}\n")
    r = br.apply(t)
    assert r["blocks"] == 0 and "only exists" in r["left_if"][1][3]


def test_a_hand_listed_guard_is_removed_so_the_block_can_follow_the_mode(tmp_path, monkeypatch):
    t = _tree(tmp_path)
    (t / "src/code.c").write_text('#include "global.h"\n#if B_A < GEN_5\nstatic void Old(void);\n#endif\n'
                                  "void F(void)\n{\n#if B_A < GEN_5\n    Old();\n#endif\n}\n")
    monkeypatch.setattr(br, "UNGUARD", [("src/code.c", "B_A < GEN_5")])
    assert br.apply(t)["blocks"] == 1
    out = (t / "src/code.c").read_text()
    assert "#if" not in out and "if (UPC_RT_B_A < GEN_5)" in out


def test_the_config_accessor_is_wrapped_once():
    src = "int F(void)\n{\n    return GetConfig(B_A) >= GEN_5 && GetConfig(EXP) && GetConfig(OTHER);\n}\n"
    out, n, left = br.rewrite_expressions(src, NAMES | {"P_EXP"})
    assert n == 2 and left == [] and "(gUpcClassic ? GEN_3 : GetConfig(B_A)) >= GEN_5" in out
    assert "(gUpcClassic ? GEN_3 : GetConfig(EXP))" in out and " GetConfig(OTHER)" in out
    assert br.rewrite_expressions(out, NAMES | {"P_EXP"})[:2] == (out, 0)


@pytest.mark.skipif(not shutil.which("gcc"), reason="needs a host gcc")
def test_a_ladder_declaring_one_variable_and_a_local_declaration_both_convert(tmp_path):
    t = _tree(tmp_path)
    (t / "src/code.c").write_text(
        '#include "global.h"\nint Ladder(void)\n{\n#if B_A >= GEN_7\n    const int n = 7;\n#elif B_A >= GEN_5\n    const int n = 5;\n'
        '#else\n    const int n = 3;\n#endif\n    return n;\n}\nint Local(void)\n{\n    int r = 0;\n#if B_A >= GEN_7\n    int y = 2;\n    r = y;\n'
        '#endif\n    return r;\n}\n')
    assert br.apply(t)["blocks"] == 2
    (t / "include/global.h").write_text("typedef unsigned char bool8;\n#define GEN_3 3\n#define GEN_5 5\n#define GEN_7 7\n#define GEN_LATEST 9\n#include \"config/battle.h\"\n")
    (t / "m.c").write_text('#include <stdio.h>\n#include "global.h"\nbool8 gUpcClassic;int Ladder(void),Local(void);\n'
                           'int main(void){for(int c=0;c<2;c++){gUpcClassic=c;printf("%d %d;",Ladder(),Local());}return 0;}\n')
    subprocess.run(["gcc", "-I", str(t / "include"), str(t / "src/code.c"), str(t / "m.c"), "-o", str(t / "x")], check=True)
    assert subprocess.run([str(t / "x")], capture_output=True, text=True).stdout == "7 2;3 0;"


def test_a_struct_member_with_the_same_name_is_not_a_later_use():
    src = "void F(void)\n{\n#if B_A >= GEN_7\n    int x = 5;\n    g(x);\n#endif\n    s->x = s2.x;\n}\n"
    assert br.convert_blocks(src, NAMES)[1] == 1


def test_a_declaration_that_later_code_names_is_refused():
    src = "int F(void)\n{\n#if B_A >= GEN_7\n    int y = 5;\n#endif\n    return y;\n}\n"
    assert br.convert_blocks(src, NAMES)[1] == 0
