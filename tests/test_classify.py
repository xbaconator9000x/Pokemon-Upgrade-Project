from upc import classify

SYMS = [(0, "Func")]


def _rom(words: list[int], size: int = 0x100) -> bytes:
    r = bytearray(b"\xff" * size)
    for i, w in enumerate(words):
        r[i * 2:i * 2 + 2] = w.to_bytes(2, "little")
    return bytes(r)


def test_immediate_change_is_a_constant():
    base, hack = _rom([0x2005, 0x4770]), _rom([0x200A, 0x4770])  # movs r0,#5 -> #10
    r = classify.classify_function(base, hack, SYMS, "Func", 0, 4)
    assert r["class"] == "constant" and r["changed_instructions"] == 1


def test_other_instruction_change_is_logic():
    base, hack = _rom([0x2005, 0x4770]), _rom([0x1C08, 0x4770])  # movs r0,#5 -> adds r0,r1,#0
    assert classify.classify_function(base, hack, SYMS, "Func", 0, 4)["class"] == "logic"


def test_no_change_in_instructions_but_moved_pointer_is_data():
    # ldr r0,[pc,#0]; bx lr; then a literal word pointing at another place in the ROM
    base = bytearray(_rom([0x4800, 0x4770, 0x0000, 0x0000]))
    base[4:8] = (0x08000040).to_bytes(4, "little")
    hack = bytearray(base)
    hack[4:8] = (0x08000080).to_bytes(4, "little")
    r = classify.classify_function(bytes(base), bytes(hack), SYMS, "Func", 0, 4)
    assert r["class"] == "data"


def test_hook_is_detected_and_its_literal_is_not_a_constant():
    # hack: ldr r1,[pc,#4]; bx r1; ...; literal at 8 pointing at 0x08000080 (erased in the base, so new code)
    base = _rom([0x2000, 0x2100, 0x4770, 0x0000, 0x0000, 0x0000])
    hack = bytearray(_rom([0x4901, 0x4708, 0x4770, 0x0000, 0x0000, 0x0000]))
    hack[8:12] = (0x08000081).to_bytes(4, "little")
    r = classify.classify_function(base, bytes(hack), SYMS, "Func", 0, 12)
    assert r["class"] == "hook" and r["kinds"].get("hook") and "constant" not in r["kinds"]


def test_summary_counts_hardest_kind_per_module():
    cls = {"A": {"module": "src/x", "class": "data"}, "B": {"module": "src/x", "class": "logic"}, "C": {"module": "src/y", "class": "constant"}}
    s = classify.summary(cls)
    assert s["modules"] == {"src/x": "logic", "src/y": "constant"} and s["functions"] == {"data": 1, "logic": 1, "constant": 1}


def test_feature_area():
    assert classify.feature_area("src/battle_main") == "battle" and classify.feature_area("src/party_menu") == "pokemon"
