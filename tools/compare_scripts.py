#!/usr/bin/env python3
"""Compare the event scripts of two builds of the expansion's FRLG mode, command by command.

usage: compare_scripts.py STOCK.gba STOCK.map EXPORTED.gba EXPORTED.map [--labels-from EXPORTED_TREE] [--out report.json] [--max-different N]

STOCK is the expansion's own FRLG ports, EXPORTED is the same tree after `upc export` replaced them with scripts
generated from a ROM. Labels defined in both builds are the entry points; every script is decoded from the ROM
bytes (so macro spelling does not matter) and followed in lockstep through its jumps, text, movement and mart
pointers. Reports how many scripts are identical and, for the rest, the first difference (an argument, a
command, a different length) with a category count.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import scripts, translate  # noqa
from upc.rom import Rom  # noqa

args = sys.argv[1:]
opt = lambda n, d=None: args[args.index(n) + 1] if n in args else d
pos = [a for i, a in enumerate(args) if not a.startswith("--") and (i == 0 or not args[i - 1].startswith("--"))]  # options all take a value
sa, ma, sb, mb = pos[:4]


def symbols(path):
    out = {}
    for m in re.finditer(r"^\s+0x([0-9a-f]{8,16})\s+(\w+)\s*$", Path(path).read_text(), re.M):
        out[m[2]] = int(m[1], 16)
    return out


A, B = Rom.load(sa), Rom.load(sb)
SA, SB = symbols(ma), symbols(mb)
defs = scripts.load_defs("expansion")
TB = {}


# FireRed calls that only exist because of the Quest Log and Help System packs; the expansion's own FRLG ports
# do not have them, so they are dropped from the exported side before comparing (and counted).
QL_SPECIALS = {"SetUsedPkmnCenterQuestLogEvent", "Script_SetHelpContext", "BackupHelpContext", "RestoreHelpContext",
               "QuestLog_StartRecordingInputsAfterDeferredEvent", "GetQuestLogState", "QuestLog_CutRecording",
               "SetHelpContextForMap", "HelpSystem_Disable", "HelpSystem_Enable"}
tree = opt("--labels-from")
SPEC = re.findall(r"^\s*def_special\s+(\w+)", (Path(tree) / "data/specials.inc").read_text(), re.M) if tree else []
dropped = Counter()


def decode(rom, off, drop_ql=False):
    cmds, o = [], off
    for _ in range(4000):
        cmd, nxt = scripts.decode_command(rom, o, defs)
        cmds.append(cmd)
        if cmd["name"] in scripts.TERMINATORS:
            break
        o = nxt
    if not drop_ql or not SPEC:
        return cmds
    out, i = [], 0
    while i < len(cmds):
        c = cmds[i]
        sid = c["args"].get("special_id")
        if c["name"] in ("special", "specialvar") and sid is not None and sid < len(SPEC) and SPEC[sid] in QL_SPECIALS:
            dropped[SPEC[sid]] += 1
            i += 1
            if SPEC[sid] == "GetQuestLogState":  # its result is only used by the compare and branch that follow
                while i < len(cmds) and (cmds[i]["name"].startswith("compare") or cmds[i]["name"] in ("goto_if", "call_if")):
                    i += 1
                    if cmds[i - 1]["name"] in ("goto_if", "call_if"):
                        break
            continue
        out.append(c)
        i += 1
    return out


def ptr_kind(cmd, k):
    name = cmd["name"]
    if name == "loadword" and k == "value":
        return "text"
    if name == "trainerbattle":
        t = cmd["args"]
        return "tb"
    return {"destination": "script", "text": "text", "movements": "movement", "products": "mart", "msg": "braille"}.get(k, "unknown")


def blob(rom, off, term):
    d = rom.data
    e = d.find(bytes([term]), off)
    return d[off:e + 1] if e >= 0 else d[off:off + 16]


def mart(rom, off):
    out, o = [], off
    while o + 2 <= rom.size and len(out) < 64:
        v = rom.u16(o)
        o += 2
        out.append(v)
        if v == 0:
            break
    return out


seen, queue = set(), []
stats = Counter()
diffs, examples = [], {}


def note(cat, where, detail):
    stats[cat] += 1
    examples.setdefault(cat, [])
    if len(examples[cat]) < 80:
        examples[cat].append(f"{where}: {detail}")


def push(kind, a, b, where):
    if (kind, a, b) not in seen:
        seen.add((kind, a, b))
        queue.append((kind, a, b, where))


def compare_script(a, b, where):
    try:
        ca, cb = decode(A, a), decode(B, b, drop_ql=True)
    except scripts.ScriptError as e:
        note("undecodable", where, str(e))
        return False
    ok = True
    for i in range(min(len(ca), len(cb))):
        x, y = ca[i], cb[i]
        if x["name"] != y["name"]:
            note("command", where, f"#{i} {x['name']} vs {y['name']}")
            return False
        for k in sorted(set(x["args"]) | set(y["args"])):
            va, vb = x["args"].get(k), y["args"].get(k)
            if x["name"] in ("callnative", "gotonative") and k == "func":
                stats["native_calls_not_compared"] += 1  # code addresses differ by build; the callee is not compared
            elif va is not None and vb is not None and A.is_ptr(va) and B.is_ptr(vb):
                kd = ptr_kind(x, k)
                if x["name"] == "trainerbattle":
                    kd = "script" if "script" in k else "text"  # the other trainerbattle pointers are texts (intro, defeat, cannot battle)
                if kd == "unknown" and x["name"] != "trainerbattle":
                    kd = "script" if "script" in k or k == "destination" else "text"
                push(kd, A.off(va), B.off(vb), f"{where}#{i}.{x['name']}.{k}")
            elif va != vb:
                note(f"arg:{x['name']}.{k}", where, f"#{i} stock={va} export={vb}")
                ok = False
    if len(ca) != len(cb):
        note("length", where, f"{len(ca)} vs {len(cb)} commands")
        ok = False
    return ok


lab_tree = opt("--labels-from")
mine = set()
if lab_tree:
    for f in list(Path(lab_tree).glob("data/maps/*_Frlg/scripts.inc")) + [Path(lab_tree) / "data/scripts/upc_shared_frlg.inc"]:
        mine |= set(re.findall(r"^(\w+)::", f.read_text(), re.M))
roots = sorted(n for n in SA if n in SB and (not mine or n in mine) and "_MapScripts" not in n)
for n in roots:
    if True:
        push("script", SA[n] - 0x08000000, SB[n] - 0x08000000, n)
total = ident = 0
bad_roots = set()
while queue:
    kind, a, b, where = queue.pop(0)
    try:
        if kind == "script":
            total += 1
            if compare_script(a, b, where):
                ident += 1
            else:
                bad_roots.add(where.split("#")[0])
        elif kind in ("text", "braille"):
            if blob(A, a, 0xFF) != blob(B, b, 0xFF):
                note("text", where, f"{blob(A, a, 0xFF)[:24].hex()} vs {blob(B, b, 0xFF)[:24].hex()}")
        elif kind == "movement":
            if blob(A, a, 0xFE) != blob(B, b, 0xFE):
                note("movement", where, f"{blob(A, a, 0xFE).hex()} vs {blob(B, b, 0xFE).hex()}")
        elif kind == "mart":
            if mart(A, a) != mart(B, b):
                note("mart", where, f"{mart(A, a)} vs {mart(B, b)}")
    except Exception as e:  # report, never hide
        note("error", where, repr(e))
rep = {"entry_labels": len(roots), "scripts_compared": total, "scripts_identical": ident,
       "scripts_different": total - ident, "difference_categories": {k: v for k, v in stats.most_common() if k != "native_calls_not_compared"},
       "native_calls_not_compared": stats["native_calls_not_compared"], "quest_log_calls_ignored": dict(dropped), "examples": examples}
if opt("--out"):
    Path(opt("--out")).write_text(json.dumps(rep, indent=1))
print(json.dumps({k: v for k, v in rep.items() if k != "examples"}, indent=1))
for k, v in examples.items():
    print(k, *v[:3], sep="\n   ")
mx = opt("--max-different")
sys.exit(1 if mx is not None and total - ident > int(mx) else 0)
