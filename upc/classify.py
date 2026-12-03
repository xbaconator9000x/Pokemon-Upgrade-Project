"""Sort every function a hack changed into what kind of change it is, so each one can be handled the right way.

Classes, from cheapest to hardest to carry over:

  data      only pointer words in the literal pool moved (the function now reads a different table or string). The data
            exporters already carry these; nothing to do in the code.
  constant  only immediates or small literal values changed (a level cap, a price, a damage number). Can be lifted into a
            config value or a one line patch.
  retarget  a `bl` now calls a different function. Often a hook into the hack's own code, sometimes a swap for another
            decomp function.
  hook      an in-place `ldr rN, [pc]; bx rN` that jumps into code the hack added in free space. The new code has to be
            reproduced (or recognised) in the converted engine.
  logic     instructions changed in some other way: the function now behaves differently.

A function can show several kinds of change; its class is the hardest one present, and `kinds` lists all of them.
"""

from __future__ import annotations

import re
from collections import Counter

from . import codediff

ORDER = ["data", "constant", "retarget", "hook", "logic"]
# Thumb formats whose low byte is an immediate: mov/cmp/add/sub rd,#imm8
_IMM8 = {0x20, 0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x29, 0x2A, 0x2B, 0x2C, 0x2D, 0x2E, 0x2F,
         0x30, 0x31, 0x32, 0x33, 0x34, 0x35, 0x36, 0x37, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F}


def _hw(rom: bytes, p: int) -> int:
    return int.from_bytes(rom[p:p + 2], "little")


def _literal_offsets(rom: bytes, lo: int, hi: int) -> set[int]:
    """File offsets of the 4 byte literal-pool words that `ldr rd, [pc, #imm]` in rom[lo:hi] reads."""
    out = set()
    for p in range(lo, hi - 1, 2):
        ld = codediff._ldr_pc_target(_hw(rom, p), p)
        if ld and lo <= ld[1] < hi + 0x400:
            out.add(ld[1])
    return out


def _is_bl_half(h: int) -> bool:
    return h & 0xF800 in (0xF000, 0xF800)


def classify_function(base: bytes, hack: bytes, syms: list[tuple[int, str]], name: str, lo: int, hi: int) -> dict:
    """{class, kinds, changed_instructions, total_instructions, details}"""
    lits = _literal_offsets(base, lo, hi) | _literal_offsets(hack, lo, hi)
    lit_words = set()
    for l in lits:
        lit_words.update((l, l + 2))
    kinds: Counter = Counter()
    details: list[str] = []
    hooks = codediff.find_hooks(base, hack, syms, lo, hi)
    hook_at = {h["at"] + k for h in hooks for k in (0, 2)}
    changed = 0
    p = lo
    while p + 1 < hi:
        a, b = _hw(base, p), _hw(hack, p)
        if a == b or p in lit_words:
            p += 2
            continue
        if p in hook_at:
            kinds["hook"] += 1
            p += 2
            continue
        changed += 1
        if _is_bl_half(a) and _is_bl_half(b) and p + 3 < hi:
            if (a & 0xF800) == 0xF000 and (b & 0xF800) == 0xF000:
                a2, b2 = _hw(base, p + 2), _hw(hack, p + 2)
                ta = codediff.symbol_at(syms, p + 4 + (_sx(a & 0x7FF, 11) << 12) + ((a2 & 0x7FF) << 1))
                tb = codediff.symbol_at(syms, p + 4 + (_sx(b & 0x7FF, 11) << 12) + ((b2 & 0x7FF) << 1))
                kinds["retarget"] += 1
                details.append(f"call {ta} -> {tb}")
                p += 4
                continue
            kinds["retarget"] += 1
            p += 2
            continue
        if (a >> 8) == (b >> 8) and (a >> 8) in _IMM8:
            kinds["constant"] += 1
            details.append(f"immediate {a & 0xFF:#x} -> {b & 0xFF:#x}")
        elif (a & 0xF800) == (b & 0xF800) and (a & 0xF800) in (0x6000, 0x6800, 0x7000, 0x7800, 0x8000, 0x8800, 0x0000, 0x0800, 0x1000) and (a & 0x3F) == (b & 0x3F):
            # load/store with immediate offset, shifts by immediate: only the offset or shift amount differs
            kinds["constant"] += 1
            details.append(f"offset or shift {a:#06x} -> {b:#06x}")
        else:
            kinds["logic"] += 1
        p += 2
    # literal pool differences (the word a hook's `ldr; bx` reads is part of the hook, not a separate change)
    hook_lits = set()
    for h in hooks:
        ld = codediff._ldr_pc_target(_hw(hack, h["at"]), h["at"])
        if ld:
            hook_lits.add(ld[1])
    for l in sorted(lits - hook_lits):
        if l + 4 > len(hack) or l + 4 > len(base) or base[l:l + 4] == hack[l:l + 4]:
            continue
        x, y = int.from_bytes(base[l:l + 4], "little"), int.from_bytes(hack[l:l + 4], "little")
        if codediff.ROM_BASE <= x < codediff.ROM_BASE + len(base) and codediff.ROM_BASE <= y < codediff.ROM_BASE + len(hack):
            kinds["data"] += 1
        elif 0x02000000 <= x < 0x04000000 and 0x02000000 <= y < 0x04000000:
            kinds["constant"] += 1  # a different RAM address: the hack moved a variable
            details.append(f"RAM address {x:#x} -> {y:#x}")
        else:
            kinds["constant"] += 1
            details.append(f"literal {x:#x} -> {y:#x}")
    # a data word changed that no `ldr` in the function reads: still a repoint (jump tables and the like)
    cls = "data"
    for k in ORDER:
        if kinds.get(k):
            cls = k
    if not kinds:
        cls = "data"
    return {"class": cls, "kinds": dict(kinds), "changed_instructions": changed, "total_instructions": (hi - lo) // 2,
            "details": details[:6], "hooks": [h["target_symbol"] for h in hooks]}


def _sx(v: int, bits: int) -> int:
    return v - (1 << bits) if v & (1 << (bits - 1)) else v


def classify(base: bytes, hack: bytes, map_text: str) -> dict:
    """{function: {module, class, ...}} for every function the hack changed."""
    syms = codediff.parse_symbols(map_text)
    res = codediff.diff(base, hack, map_text)
    mod_of = {f: m for m, v in res.items() for f in v["functions"]}
    out = {}
    for n, (lo, hi) in codediff.function_ranges(map_text, set(mod_of), len(base)).items():
        r = classify_function(base, hack, syms, n, lo, hi)
        r["module"] = mod_of[n]
        out[n] = r
    return out


def summary(cls: dict) -> dict:
    """Counts per class, and per module the hardest class present."""
    by_class = Counter(v["class"] for v in cls.values())
    by_mod: dict[str, str] = {}
    for v in cls.values():
        cur = by_mod.get(v["module"])
        if cur is None or ORDER.index(v["class"]) > ORDER.index(cur):
            by_mod[v["module"]] = v["class"]
    return {"functions": dict(by_class), "modules": by_mod}


def feature_area(module: str) -> str:
    """The part of the game a decomp module belongs to, for grouping the work."""
    m = re.sub(r"^src/", "", module)
    for pat, area in [(r"^battle|^pokeball|^trainer_see|^evolution", "battle"), (r"^party_menu|^pokemon|^learn_move|^daycare", "pokemon"),
                      (r"^field|^event_object|^overworld|^fieldmap|^metatile|^wild|^bike|^itemfinder|^heal|^ss_anne|^new_game|^oak|^script", "overworld"),
                      (r"^item|^berry|^tm_case|^shop|^money", "items"), (r"menu|^title|^option|^trainer_card|^save|^help|^fame|^hall|^credits|^region|^player_pc|^quest", "menus and screens"),
                      (r"^sprite|^palette|^m4a|^trainer_pokemon", "engine")]:
        if re.search(pat, m):
            return area
    return "other"


def clusters(base: bytes, hack: bytes, map_text: str, cls: dict | None = None, gap: int = 0x800) -> list[dict]:
    """Group the hack's hooks by where their new code sits. Code the hack added in one go lands in one block of free space,
    so each block is one feature: [{start, end, hooks: [{function, module, at_target}], modules, calls}]. `calls` are the
    decomp functions the new code uses, which says what the feature touches."""
    syms = codediff.parse_symbols(map_text)
    res = codediff.diff(base, hack, map_text)
    items = []
    for n, (lo, hi) in codediff.function_ranges(map_text, {f for v in res.values() for f in v["functions"]}, len(base)).items():
        for h in codediff.find_hooks(base, hack, syms, lo, hi):
            c = codediff.calls(hack, syms, h["target"], base=base)
            items.append({"function": n, "module": next((m for m, v in res.items() if n in v["functions"]), ""),
                          "target": h["target"], "instructions": c["instructions"], "calls": c["calls"]})
    items.sort(key=lambda i: i["target"])
    out: list[dict] = []
    for it in items:
        if out and it["target"] - out[-1]["end"] <= gap:
            g = out[-1]
            g["end"] = max(g["end"], it["target"] + it["instructions"] * 2)
        else:
            out.append({"start": it["target"], "end": it["target"] + it["instructions"] * 2, "hooks": []})
            g = out[-1]
        g["hooks"].append({"function": it["function"], "module": it["module"], "target": it["target"], "instructions": it["instructions"]})
        g.setdefault("calls", [])
        for c in it["calls"]:
            if c not in g["calls"] and not c.startswith("new content"):
                g["calls"].append(c)
    for g in out:
        g["modules"] = sorted({h["module"] for h in g["hooks"]})
        g["areas"] = sorted({feature_area(m) for m in g["modules"]})
    return out


def _first_calls_and_literals(hack: bytes, start: int, n: int = 24) -> tuple[list[int], list[int]]:
    """In the first n instructions at `start`: file offsets of `bl` targets, and ROM-address literals read by `ldr rd, [pc]`."""
    bls, lits = [], []
    lines = codediff.disassemble(hack, start, min(len(hack), start + n * 2))
    for ln in lines:
        m = re.search(r"\bbl\s+0x([0-9a-f]+)", ln)
        if m:
            bls.append(int(m[1], 16) - codediff.ROM_BASE)
        m = re.search(r"ldr r\d+, \[pc, #\d+\] @ \(0x([0-9a-f]+)\)", ln)
        if m:
            lit = int(m[1], 16) - codediff.ROM_BASE
            if lit + 4 <= len(hack):
                v = int.from_bytes(hack[lit:lit + 4], "little")
                if codediff.ROM_BASE <= v < codediff.ROM_BASE + len(hack):
                    lits.append((v & ~1) - codediff.ROM_BASE)
    return bls, lits


def dispatches(base: bytes, hack: bytes, map_text: str) -> dict:
    """The hack's Battle Mode as code: hooks whose new code asks a mode getter and then runs either the original function
    or a replacement. Returns {getter, functions: [{function, module, hook, classic, modern, classic_is_original}]}.
    `classic` is the displaced original prologue (it jumps back into the function) and `modern` is the replacement code."""
    syms = codediff.parse_symbols(map_text)
    res = codediff.diff(base, hack, map_text)
    ranges = codediff.function_ranges(map_text, {f for v in res.values() for f in v["functions"]}, len(base))
    cand = []
    for n, (lo, hi) in ranges.items():
        for h in codediff.find_hooks(base, hack, syms, lo, hi):
            bls, lits = _first_calls_and_literals(hack, h["target"])
            if bls and len(lits) >= 2:
                cand.append((n, lo, hi, h, bls[0], lits))
    from collections import Counter as C
    count = C(c[4] for c in cand)
    if not count:
        return {"getter": None, "functions": []}
    getter, hits = count.most_common(1)[0]
    if hits < 3:
        return {"getter": None, "functions": []}
    out = []
    for n, lo, hi, h, g, lits in cand:
        if g != getter:
            continue
        a, b = lits[0], lits[1]
        info = {"function": n, "module": next((m for m, v in res.items() if n in v["functions"]), ""), "hook": h["target"]}
        # the leg that ends by jumping back into the original function is the original behaviour
        for leg, name in ((a, "a"), (b, "b")):
            _, ll = _first_calls_and_literals(hack, leg, 16)
            info["back_into_original" + name] = any(lo <= x < hi for x in ll)
        if info["back_into_originala"] and not info["back_into_originalb"]:
            info["classic"], info["modern"] = a, b
        elif info["back_into_originalb"] and not info["back_into_originala"]:
            info["classic"], info["modern"] = b, a
        else:
            info["classic"], info["modern"] = None, None
            info["legs"] = [a, b]
        info.pop("back_into_originala")
        info.pop("back_into_originalb")
        if info["modern"] is not None:
            c = codediff.calls(hack, syms, info["modern"], limit=600, base=base)
            info["modern_instructions"] = c["instructions"]
            info["modern_calls"] = [x for x in c["calls"] if not x.startswith("new content")]
        out.append(info)
    return {"getter": getter, "getter_symbol": codediff.label(base, syms, getter), "functions": sorted(out, key=lambda i: i["module"] + i["function"])}


def markdown(cls: dict, cl: list[dict], dp: dict) -> str:
    """A report a person can read: counts, the blocks of added code, and the mode dispatch table."""
    sm = summary(cls)
    L = ["# What the hack changed in code", "",
         f"{len(cls)} functions differ from the vanilla build. By kind of change:", ""]
    meaning = {"data": "only data pointers moved (the data exporters carry these)", "constant": "only a number changed",
               "retarget": "a call now goes somewhere else", "hook": "jumps into code the hack added", "logic": "the instructions themselves changed"}
    for k in ORDER:
        L.append(f"- **{k}**: {sm['functions'].get(k, 0)} ({meaning[k]})")
    L += ["", "## Blocks of new code", "",
          "Code the hack added lands in a few blocks of free space. Each block is one feature, and the old functions that jump into it are its hooks.", "",
          "| Block | Size | Hooks | Parts of the game |", "|---|---|---|---|"]
    for g in cl:
        L.append(f"| 0x{g['start']:06X} | {g['end'] - g['start']:#x} | {len(g['hooks'])} | {', '.join(g['areas'])} |")
    if dp.get("getter"):
        L += ["", "## Battle Mode in the hack's code", "",
              f"{len(dp['functions'])} hooks call `{dp['getter_symbol']}` and then run either the original function or a replacement. "
              "The original (Classic) side is the displaced start of the vanilla function, which jumps back into it. "
              "The replacement (Modern) side is new code in the hack. This is the hack's whole code side of Battle Mode.", "",
              "| Function the hook sits in | Module | Modern code at |", "|---|---|---|"]
        for f in dp["functions"]:
            L.append(f"| `{f['function']}` | `{f['module']}` | " + (f"0x{f['modern']:06X}, {f.get('modern_instructions', 0)} instructions, calls {', '.join('`' + c + '`' for c in f.get('modern_calls', [])[:5]) or 'no decomp function by name'}" if f["modern"] else "not decoded") + " |")
        L += ["", "The function named is the nearest global symbol before the hook, so a hook can sit in a static function next to it."]
    L += ["", "## Changed functions", "", "| Function | Module | Kind | Changed instructions |", "|---|---|---|---|"]
    for n, v in sorted(cls.items(), key=lambda kv: (ORDER.index(kv[1]["class"]) * -1, kv[1]["module"], kv[0])):
        L.append(f"| `{n}` | `{v['module']}` | {v['class']} | {v['changed_instructions']} of {v['total_instructions']} |")
    return "\n".join(L) + "\n"
