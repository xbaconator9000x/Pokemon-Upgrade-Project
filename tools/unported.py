"""Every callnative and special a hack's scripts use that the converter has no equivalent for: python3 tools/unported.py HACK.gba [HACK.gba..]"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import export_item_scripts as xi, firered, native, scripts, translate  # noqa: E402
from upc.rom import Rom  # noqa: E402


def unported(path: str) -> Counter:
    rom = Rom(Path(path).read_bytes())
    maps = firered.read_maps(rom)
    maps["maps"].append(xi.pseudo_map(xi.read_item_scripts(rom)))
    translate.specials.correct_from_rom(rom)
    out: Counter = Counter()
    for cmds in scripts.decode_all(rom, maps)["scripts"].values():
        for c in cmds:
            if c["name"] == "callnative":
                a = c["args"].get("func", 0)
                if a in translate.NATIVE_RESULTS or native.is_charselect(rom, a) or native.gift_items(rom, a) or native.callnative_kind(rom, a) \
                        or translate.native_equivalent(rom, a) or translate.native_constant_result(rom, a) is not None:
                    continue
                out[f"native {a:#x}"] += 1
            elif c["name"] in ("special", "specialvar"):
                i = c["args"]["special_id"]
                n = translate.specials.fr_name(i)
                if n and not translate.specials.to_expansion(n) and not native.special_helper(rom, i):
                    out[f"special {i} {n}"] += 1
    return out


if __name__ == "__main__":
    for p in sys.argv[1:]:
        r = unported(p)
        print("##", Path(p).stem, len(r), "routines,", sum(r.values()), "uses")
        for k, v in r.most_common():
            print(f"  {v:5} {k}")
