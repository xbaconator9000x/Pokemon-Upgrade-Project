#!/usr/bin/env python3
"""Survey a feature in a decomp and write a machine-readable pack manifest.

    python3 tools/gen_pack_manifest.py /path/to/pokefirered quest_log packs/quest_log/manifest.json

A pack manifest lists the files that implement the feature, every place outside those
files that calls into it (the hook sites), and the save data it needs. It is a plan for
a later pack applier; it does not change any project.
"""

import json
import re
import sys
from pathlib import Path

FEATURES = {
    "quest_log": {
        "own_src_glob": "src/quest_log*.c",
        "own_inc_globs": ["include/quest_log*.h", "include/constants/quest_log.h"],
        "extra_files": ["graphics/text_window/quest_log.png", "graphics/quest_log"],
        "symbol_re": r"\b(QuestLog_\w+|gQuestLog\w+)\b",
        "save_fields": ["struct QuestLogScene questLog[QUEST_LOG_SCENE_COUNT]"],
        "script_specials": ["GetQuestLogState", "QuestLog_CutRecording",
                            "QuestLog_StartRecordingInputsAfterDeferredEvent"],
    },
}

FUNC_RE = re.compile(r"^[A-Za-z_][\w\s\*]*?\b(\w+)\s*\([^;]*\)\s*$")


def enclosing_function(lines: list[str], i: int) -> str | None:
    for j in range(i, -1, -1):
        m = FUNC_RE.match(lines[j])
        if m and not lines[j].startswith(("#", "//", "static const", "const")):
            return m.group(1)
    return None


def main() -> int:
    root, feature, out = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
    spec = FEATURES[feature]
    own = sorted(root.glob(spec["own_src_glob"]))
    own_names = {p.name for p in own}
    files = [str(p.relative_to(root)) for p in own]
    for g in spec["own_inc_globs"]:
        files += [str(p.relative_to(root)) for p in sorted(root.glob(g))]
    files += [f for f in spec["extra_files"] if (root / f).exists()]

    sym = re.compile(spec["symbol_re"])
    hooks = []
    for p in sorted((root / "src").glob("*.c")):
        if p.name in own_names:
            continue
        lines = p.read_text(errors="replace").splitlines()
        for i, line in enumerate(lines):
            for m in sym.finditer(line.split("//")[0]):
                hooks.append({"file": f"src/{p.name}", "function": enclosing_function(lines, i),
                              "symbol": m.group(1), "line": i + 1})
    consts = (root / "include/constants/global.h").read_text()
    n = re.search(r"#define QUEST_LOG_SCENE_COUNT\s+(\d+)", consts)
    manifest = {
        "feature": feature,
        "source": root.name,
        "files": files,
        "own_line_count": sum(len(p.read_text(errors="replace").splitlines()) for p in own),
        "hook_sites": hooks,
        "hook_files": sorted({h["file"] for h in hooks}),
        "save_fields": spec["save_fields"],
        "scene_count": int(n.group(1)) if n else None,
        "scene_size_bytes": 0x668,
        "script_specials": spec["script_specials"],
    }
    out.write_text(json.dumps(manifest, indent=1))
    print(f"{feature}: {len(files)} files, {len(hooks)} hook sites in {len(manifest['hook_files'])} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
