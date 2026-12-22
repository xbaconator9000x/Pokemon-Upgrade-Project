"""For each hooked routine in a register, what the hack's new code it jumps to refers to.

New code lives far from the vanilla routines, so it reaches them through literal-pool pointers, not `bl`. This scans the words
in the hook target for pointers into vanilla code (named from the matching build's map) and to vanilla RAM, and for the ROM
strings and tables it points at. Run: python3 tools/hook_sig.py HACK.gba FIRERED.gba MAP REGISTER.json"""
import json, re, struct, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import audit, codediff

hack_p, base_p, map_p, reg_p = sys.argv[1:5]
h = Path(hack_p).read_bytes(); base = Path(base_p).read_bytes(); mt = Path(map_p).read_text()
syms = codediff.parse_symbols(mt)
ram = {}
for m in re.finditer(r'^\s+0x([0-9a-f]{8})\s+([A-Za-z_]\w+)\s*$', mt, re.M):
    a = int(m.group(1), 16)
    if a >= 0x02000000:
        ram[a] = m.group(2)
reg = json.load(open(reg_p))
rows = {r["function"]: r for r in audit.audit(base, h, mt)["rows"]}
for f, x in reg.items():
    calls, rams, tgts, ext = set(), set(), [], 0
    for ht in rows.get(f, {}).get("hooks", []):
        m = re.search(r"0x([0-9A-Fa-f]+)", ht)
        if not m:
            continue
        t = int(m.group(1), 16) & 0x1FFFFFF
        tgts.append(hex(t))
        for o in range(t, min(t + 0x200, len(h) - 3), 2):
            w = struct.unpack_from("<I", h, o)[0]
            if 0x08000001 <= w < 0x083D0000 and w & 1:
                calls.add(codediff.symbol_at(syms, (w & ~1) & 0x1FFFFFF))
            elif w in ram:
                rams.add(ram[w])
            elif 0x08400000 <= w < 0x0A000000:
                ext += 1
    x["target"] = tgts[:3]; x["calls"] = sorted(calls)[:10]; x["ram"] = sorted(rams)[:8]; x["ext_refs"] = ext
json.dump(reg, open(reg_p, "w"), indent=1)
print(sum(1 for x in reg.values() if x.get("calls")), "of", len(reg), "have vanilla calls decoded")
