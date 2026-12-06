"""Rebuild upc/data/code_slots.json from the four vanilla decomp builds: gen_code_slots.py <dir with .gba and .map files>

For each game and revision it records where retail code refers to a table the hack may have moved (the literal pool words that
hold its address), and where a simple constant sits inside a function. A hack that moves the table still has to update those
words, so the same words in the hack give the table's new address.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import codediff, literals  # noqa: E402
from upc.rom import Rom  # noqa: E402

TABLES = ("gTypeEffectiveness", "gTypeNames", "gExperienceTables", "gTrainerBackPicTable", "gTrainerBackPicPaletteTable", "gEnemyMonElevation")
d = Path(sys.argv[1])
from upc import text  # noqa: E402

vanilla = {}
out = {"vanilla": vanilla}
for name in ("pokefirered", "pokefirered_rev1", "pokeleafgreen", "pokeleafgreen_rev1"):
    rom = Rom.load(d / f"{name}.gba")
    mtext = (d / f"{name}.map").read_text()
    syms = dict((n, a) for a, n in codediff.parse_symbols(mtext))
    rec = {"tables": {}, "shiny_cmp": None}
    for t in TABLES:
        if t in syms:
            rec["tables"][t] = {"offset": syms[t], "slots": literals.slots_of(rom.data, syms[t])}
    if "IsMonShiny" in syms:
        lo = syms["IsMonShiny"]
        rng = codediff.function_ranges(mtext, {"IsMonShiny"}, len(rom.data))["IsMonShiny"]
        hits = [p for p in range(rng[0], rng[1], 2) if rom.data[p + 1] == 0x2A and rom.data[p] == 7]  # cmp r2, #7
        rec["shiny_cmp"] = hits[0] if len(hits) == 1 else None
    off = rec["tables"]["gTypeEffectiveness"]["offset"]
    chart, i = [], off
    while rom.data[i] != 0xFF:
        chart.append(list(rom.data[i:i + 3]))
        i += 3
    nm = rec["tables"]["gTypeNames"]["offset"]
    names = [text.decode(rom.data[nm + 7 * k:nm + 7 * k + 7].split(b"\xff")[0]) for k in range(18)]
    assert vanilla.setdefault("type_chart", chart) == chart and vanilla.setdefault("type_names", names) == names
    from upc import export_graphics  # noqa: E402
    import hashlib
    rec["back_pics"] = {str(i): {k: hashlib.sha1(v).hexdigest() for k, v in g.items()}
                        for i, g in export_graphics.read_trainer_back_pictures(rom).items()}
    eo = rec["tables"]["gEnemyMonElevation"]["offset"]
    assert vanilla.setdefault("elevation", list(rom.data[eo:eo + 412])) == list(rom.data[eo:eo + 412])
    out[literals.version_key(rom)] = rec
    print(name, literals.version_key(rom), {k: len(v["slots"]) for k, v in rec["tables"].items()}, rec["shiny_cmp"])
Path("upc/data/code_slots.json").write_text(json.dumps(out, indent=1, sort_keys=True))
