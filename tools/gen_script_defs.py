#!/usr/bin/env python3
"""Generate event-script command definitions from a pret-style decomp.

Reads asm/macros/event.inc (opcode and argument layout of every command) and
data/script_cmd_table.inc (the dispatch table), cross-checks them, and writes JSON.

    python3 tools/gen_script_defs.py /path/to/pokefirered upc/data/script_cmds_firered.json
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

WIDTH = {".byte": 1, ".2byte": 2, ".short": 2, ".hword": 2, ".4byte": 4, ".word": 4}


def parse_table(path: Path) -> tuple[dict[int, str], dict[str, int]]:
    """Dispatch table: opcode -> command name, plus SCR_OP_* constant -> opcode (newer decomps)."""
    names: dict[int, str] = {}
    consts: dict[str, int] = {}
    for line in path.read_text().splitlines():
        code = line.split("@")[0]
        m = re.match(r"\s*script_cmd_table_entry\s+(SCR_OP_\w+)\s+ScrCmd_(\w+)", code)
        if m:
            consts[m.group(1)] = len(names)
            names[len(names)] = m.group(2)
            continue
        m = re.match(r"\s*\.4byte\s+ScrCmd_(\w+)", code)
        if m:
            names[len(names)] = m.group(1)
    return names, consts


def parse_macros(path: Path) -> dict[str, dict]:
    text = path.read_text()
    macros: dict[str, dict] = {}
    for m in re.finditer(r"^\s*\.macro\s+(\w+)([^\n]*)\n(.*?)^\s*\.endm", text, re.S | re.M):
        name, params, body = m.group(1), m.group(2), m.group(3)
        plist = [re.split(r"[:=]", p)[0].strip() for p in params.split(",") if p.strip()]
        macros[name] = {"params": plist, "body": body}
    return macros


# Helper macros called from inside other macros. Their emitted layout is identical in
# pokefirered and pokeemerald-expansion (asm/macros/event.inc, map.inc), so it is
# expanded here into explicit fields. formatwarp always emits 7 bytes: map, warp id, x, y.
NESTED = {
    "map": [("map_group", 1), ("map_num", 1)],
    "formatwarp": [("map_group", 1), ("map_num", 1), ("warp_id", 1), ("x", 2), ("y", 2)],
    "stringvar": [("string_var", 1)],
}

# Macros whose body is conditional but always the same size. The expansion's
# callnative/gotonative emit `\\func` or `\\func + ROM_SIZE`, both 4 bytes.
FIXED_OVERRIDES = {
    "callnative": [("func", 4)],
    "gotonative": [("func", 4)],
}

SKIP = (".warning", ".error", ".set", ".equ", ".align", ".ifndef", ".ifdef")


def variants(body: str, params: list[str], consts: dict[str, int]) -> list[dict]:
    """Every opcode a macro can emit, with its fields. Handles `.if \\arg == CONST` switches."""
    def as_opcode(arg: str):
        if re.fullmatch(r"0x[0-9a-fA-F]+|\d+", arg):
            return int(arg, 0)
        return consts.get(arg)

    out: list[dict] = []
    cur = None          # the variant currently collecting fields
    closed = True
    case_arg = None     # switching on this macro argument
    case_key = None
    for raw in body.splitlines():
        line = raw.split("@")[0].strip()
        if not line:
            continue
        d, _, rest = line.partition(" ")
        rest = rest.strip()
        if d in SKIP:
            continue
        if d in WIDTH:
            w = WIDTH[d]
            if d == ".byte" and as_opcode(rest) is not None:
                cur = {"opcode": as_opcode(rest), "fields": [], "cases": None}
                out.append(cur)
                closed = False
                case_arg = case_key = None
                continue
            if cur is None or closed:
                continue
            lit = re.fullmatch(r"0x[0-9a-fA-F]+|\d+", rest)
            ref = rest.lstrip("\\")
            if lit:
                f = {"kind": "literal", "width": w, "value": int(rest, 0)}
            elif ref in params:
                f = {"kind": "arg", "width": w, "name": ref}
            else:
                f = {"kind": "expr", "width": w, "expr": rest}
            if case_key is not None:
                cur["cases"][case_key].append(f)
            else:
                cur["fields"].append(f)
        elif d in (".if", ".elseif") and cur is not None and not closed:
            m = re.fullmatch(r"\\(\w+)\s*==\s*(\w+)", rest)
            if m:
                case_arg, case_key = m.group(1), m.group(2)
                if cur["cases"] is None:
                    cur["cases"] = {}
                    cur["case_arg"] = case_arg
                cur["cases"][case_key] = []
            else:
                closed = True
        elif d in (".else", ".elseif", ".endif"):
            if case_key is None:
                closed = True
            elif d == ".endif":
                closed = True
                case_key = None
        elif d.isidentifier() and cur is not None and not closed:
            if d == "waitmovement":          # applywaitmovement: two commands under one name
                cur = None
                continue
            if d not in NESTED:
                raise SystemExit(f"unhandled nested macro {d!r} in line {line!r}")
            target = cur["cases"][case_key] if case_key is not None else cur["fields"]
            target.extend({"kind": "arg", "width": w, "name": n} for n, w in NESTED[d])
    return out


def build(root: Path) -> dict:
    table, consts = parse_table(root / "data/script_cmd_table.inc")
    macros = parse_macros(root / "asm/macros/event.inc")
    commands: dict[int, dict] = {}
    for name, mac in macros.items():
        for v in variants(mac["body"], mac["params"], consts):
            op = v["opcode"]
            # prefer the macro whose name matches the dispatch table
            if op in commands and table.get(op) != name:
                continue
            fields = v["fields"]
            if not fields and name in FIXED_OVERRIDES:
                fields = [{"kind": "arg", "width": w, "name": n} for n, w in FIXED_OVERRIDES[name]]
            commands[op] = {"opcode": op, "name": table.get(op, name), "macro": name,
                            "params": mac["params"], "fields": fields}
            if v["cases"]:
                commands[op]["case_arg"] = v["case_arg"]
                commands[op]["cases"] = v["cases"]
    unresolved = [{"opcode": o, "name": n} for o, n in table.items() if o not in commands]
    for u in unresolved:
        commands[u["opcode"]] = {"opcode": u["opcode"], "name": u["name"], "macro": None, "params": [], "fields": None}
    mismatch = [{"opcode": o, "table": table[o], "macro": c["macro"]}
                for o, c in commands.items() if o in table and c["macro"] not in (None, table[o])]
    all_macros = {n: m["params"] for n, m in macros.items()}
    return {"source": root.name, "table_size": len(table), "all_macros": all_macros, "commands": [commands[k] for k in sorted(commands)],
            "unresolved_opcodes": unresolved, "name_mismatches": mismatch}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    out = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(out, indent=1))
    print(f"{out['source']}: table={out['table_size']} commands={len(out['commands'])} "
          f"unresolved={len(out['unresolved_opcodes'])} mismatches={len(out['name_mismatches'])}")
    for u in out["unresolved_opcodes"][:40]:
        print("  unresolved", hex(u["opcode"]), u["name"])
    for m in out["name_mismatches"][:20]:
        print("  mismatch", hex(m["opcode"]), m["table"], "vs macro", m["macro"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
