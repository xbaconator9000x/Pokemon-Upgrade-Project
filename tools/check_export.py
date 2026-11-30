#!/usr/bin/env python3
"""Local check: export trainers from decomp-derived JSON into a copy of the expansion and diff against stock."""
import json, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from upc import export

tj, tree = json.load(open(sys.argv[1])), Path(sys.argv[2])
tmp = Path(tempfile.mkdtemp()); (tmp / "src/data").mkdir(parents=True); (tmp / "include/constants").mkdir(parents=True)
for f in ("src/data/trainers_frlg.party", "include/constants/opponents_frlg.h", "include/constants/species.h",
          "include/constants/moves.h", "include/constants/items.h"):
    shutil.copy(tree / f, tmp / f)
print(json.dumps(export.export_trainers(tj, tmp))[:400])
sys.exit(subprocess.call([sys.executable, str(Path(__file__).with_name("diff_party.py")), str(tree / "src/data/trainers_frlg.party"),
                          str(tmp / "src/data/trainers_frlg.party")] + sys.argv[3:]))
