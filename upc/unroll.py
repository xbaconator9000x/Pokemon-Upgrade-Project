"""Write out the species the expansion declares through a macro.

Unown, Arceus, Silvally, Scatterbug to Vivillon, Flabebe to Florges, Furfrou, Minior, Alcremie, Ogerpon and a few others are
`[SPECIES_X] = SOMETHING_INFO(...)`. The exporters change a species by editing the fields of its entry, so a hack's own
stats, evolutions or pictures for one of these had nowhere to go. This puts the macro's text in the entry's place."""
from __future__ import annotations

import re
from pathlib import Path


def macros(text: str) -> dict[str, tuple[list[str] | None, str]]:
    """Name -> (parameters, body) of each `#define` of species fields that has one definition only."""
    out: dict = {}
    twice = set()
    for m in re.finditer(r"^[ \t]*#define[ \t]+(\w+)(\([^)]*\))?[ \t]*((?:.*\\\n)*.*)$", text, re.M):
        if m[1] in out:
            twice.add(m[1])
        out[m[1]] = ([p.strip() for p in m[2][1:-1].split(",")] if m[2] else None, re.sub(r"[ \t]*\\$", "", m[3], flags=re.M))
    return {n: v for n, v in out.items() if n not in twice and re.search(r"^\s*\.\w+\s*=|^\s*[A-Z_]+_INFO\(", v[1], re.M)}


def _args(text: str, at: int) -> tuple[list[str], int]:
    """The arguments of the call whose opening bracket is at `at`, and where the call ends."""
    out, depth, start, i, quote = [], 0, at + 1, at, False
    while True:
        c = text[i]
        if c == '"' and text[i - 1] != "\\":
            quote = not quote
        elif not quote and c in "([{":
            depth += 1
        elif not quote and c in ")]}":
            depth -= 1
            if not depth:
                return out + [text[start:i].strip()], i + 1
        elif not quote and c == "," and depth == 1:
            out.append(text[start:i].strip())
            start = i + 1
        i += 1


def _body(params, args, body: str) -> str:
    if params:
        sub = dict(zip(params, args))
        pat = re.compile(r'"(?:[^"\\]|\\.)*"|\b(?:' + "|".join(map(re.escape, params)) + r")\b")
        body = pat.sub(lambda m: m[0] if m[0][0] == '"' else sub.get(m[0], m[0]), body)
    return re.sub(r"[ \t]*##[ \t]*", "", body)


def unroll(text: str) -> tuple[str, list[str]]:
    known = macros(text)
    done: list[str] = []
    if not known:
        return text, done

    def expand(t: str) -> str:
        """Calls that stand on a line of their own, as often as they nest."""
        for _ in range(4):
            m = next((m for m in re.finditer(r"^[ \t]*(\w+)(?=[(,\s])", t, re.M) if m[1] in known), None)
            if not m:
                break
            params, body = known[m[1]]
            args, end = _args(t, m.end()) if params is not None else ([], m.end())
            new = _body(params, args, body).strip("\n").rstrip()
            t = t[:m.start()] + new + ("" if new.endswith(",") else ",") + t[end + (t[end:end + 1] == ","):]
        return t

    out, pos = [], 0
    for m in re.finditer(r"^    \[(SPECIES_\w+)\]\s*=\s*(?:(\w+)|\n    \{\n)", text, re.M):
        if m.start() < pos:
            continue
        if m[2]:
            if m[2] not in known:
                continue
            params, body = known[m[2]]
            args, end = _args(text, m.end()) if params is not None else ([], m.end())
            body = _body(params, args, body).strip()
            if not (body.startswith("{") and body.endswith("}")):
                continue
            body = body[1:-1].strip("\n").rstrip()
            end += text[end:end + 1] == ","
        else:
            end = text.find("\n    },", m.end())
            body = text[m.end():end]
            if not any(re.search(rf"^[ \t]*{n}\b", body, re.M) for n in known):
                continue
            end += len("\n    },")
        body = expand(body)
        first = re.search(r"^( *)\.\w+", body, re.M)
        if first and len(first[1]) != 8:
            by = 8 - len(first[1])
            body = re.sub(r"^ *", lambda s: " " * max(0, len(s[0]) + by), body, flags=re.M)
        body = re.sub(r",[ \t]*,", ",", re.sub(r"[ \t]+$", "", body, flags=re.M))
        out.append(text[pos:m.start()] + f"    [{m[1]}] =\n    {{\n{body}\n    }},")
        done.append(m[1])
        pos = end
    return "".join(out) + text[pos:], done


def apply(tree: Path, dry_run: bool = False) -> dict:
    n: list[str] = []
    for f in sorted((Path(tree) / "src/data/pokemon/species_info").glob("gen_*_families.h")):
        t = f.read_text()
        new, done = unroll(t)
        n += done
        if done and not dry_run:
            f.write_text(new)
    return {"species": len(n)}
