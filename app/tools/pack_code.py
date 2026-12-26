"""pack_code.py OUT.zip: the converter's Python and the packs, for the app."""
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
with zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for top in ("upc", "packs"):
        for p in sorted((root / top).rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc":
                z.writestr(zipfile.ZipInfo(p.relative_to(root).as_posix(), (2026, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
print(Path(sys.argv[1]).stat().st_size)
