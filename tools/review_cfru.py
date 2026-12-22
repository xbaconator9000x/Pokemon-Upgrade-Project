"""Build a verdict for every routine a CFRU hack (Unbound) changes, from CFRU's own source.

CFRU's `hooks`, `bytereplacement` and `functionrewrites` files name each patch. This joins them to the routines `upc audit`
lists as not carried, then gives each CFRU feature a verdict against the expansion:

  engine   the expansion implements the same feature natively
  carried  another part of the tool already carries it (flags and vars in SaveBlock3, scripts, data)
  na       not needed in the port (link cable, help system, RTC warnings, vanilla workarounds)
  gap      a CFRU/Unbound feature the port does not have

Run: python3 tools/review_cfru.py CFRU_CHECKOUT HACK.gba FIRERED.gba pokefirered.map OUT.json
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from upc import audit, codediff  # noqa: E402

SEVERITY = {"na": 0, "carried": 1, "engine": 2, "gap": 3}

RULES = [
    (r"CharacterCustomization|OutfitStyle|ChangeTrainer|ChangeEventObjPal|LoadTrainerBackPal|GetEventObjectGraphics|CreateTrainerPicSpriteHook|SetPalNPC|EventObjectSetGraphicsIdFix|GetPlayerAvatar|PlayerAvatar",
     "gap", "character customisation", "Unbound's player outfits and trainer pictures chosen by variable; the port keeps the expansion's player graphics"),
    (r"Raid", "gap", "raid battles", "Unbound's Dynamax raid dens; the expansion has Dynamax but no raid battles"),
    (r"Randomizer", "gap", "randomiser", "Unbound's randomiser option"),
    (r"NewGamePlus", "gap", "new game plus", "Unbound's New Game+ reset"),
    (r"TierBan|ByTier|Camomons", "gap", "tiers and Camomons", "Unbound's Battle Tower tier bans and Camomons rule set"),
    (r"GetCurrentLevelCap|DaycareLevelCapHook|Max Level Updates", "gap", "level cap", "Unbound's story level cap; the port has none"),
    (r"Expanded Boxes", "gap", "storage", "Unbound's larger PC; the expansion's boxes are kept"),
    (r"ExpandedFlags|ExpandedVars|Save Expansion|SaveWriteToFlash|HandleWriteSector|HandleLoadSector|GetSaveValidStatus|TryLoadSaveSector|Decryption|HandleSavingData|NewGameSaveClear|HandleDataTransfer|LinkBattleSaveHook|LinkTradeSaveHook",
     "carried", "saves", "flags and variables past the vanilla arrays live in SaveBlock3; the expansion's save code is kept"),
    (r"Coins|SlotMachineExpanded", "carried", "coins", "the expansion keeps coins as a 32 bit value"),
    (r"FollowMe|Follow", "carried", "followers", "the follower NPC is the expansion's own (UpcSetFollower and friends)"),
    (r"Help System|Help Fix|GetLRKeys|LR Button|LR Scroll|LRScroll|FieldGetPlayerInputLButton|MGBA|Main Menu|RTC|BadSaveType|Remove Old|Remove GF|Remove Ghost|Remove Walk|Remove Item Use|Remove Fixed|Remove Mr|Remove Deoxys|Remove Shiny Quagsire|Disable Plot|Specific For Unbound|Old PokeBall Expansion|Credits|Diploma|OakIntro|TradePokeball|Trade|ForfeitBattleTower|Frontier|LinkBattle|LoadProperMusicForLink|PlayTimeCounter",
     "na", "vanilla workarounds and removals", "CFRU removing or working around a vanilla routine the expansion has already replaced"),
    (r"Bag|Pocket|Berry|Berries|RegisterItem|RegisteredItem|SanitizeItemId|CompactItems|PrintItemDescription|ItemId_Get|OpenBagBugFix|Mart|Shop|TmMart|NPCMart|TM|Tutor|Reusable|HmSymbol|Hm|Disc|PokeDude|Pokedex|Dex",
     "engine", "bag, marts, TMs and dex", "the expansion's bag, mart, TM case and dex, sized by the exported tables and its config"),
    (r".", "engine", "battle, monsters and field", "the expansion's own engine implements this CFRU feature (Gen 8 rules, Mega, Dynamax, evolution, breeding, field moves, followers, relearner, dynamic palettes and weather)"),
]
RULES = [(re.compile(p, re.I), v, a, n) for p, v, a, n in RULES]


def labels_for(cfru: Path, map_text: str, rows) -> dict:
    rng = codediff.function_ranges(map_text, {r["function"] for r in rows}, 0x3D0000)
    ann = []
    for l in (cfru / "hooks").read_text(errors="ignore").splitlines():
        m = re.match(r"^(\w+)\s+(?:0x)?([0-9A-Fa-f]{6,8})\s+\d+", l)
        if m:
            ann.append((int(m.group(2), 16) & 0x1FFFFFF, m.group(1)))
    cur = ""
    for l in (cfru / "bytereplacement").read_text(errors="ignore").splitlines():
        if l.startswith("##"):
            cur = l.lstrip("#").strip()
            continue
        m = re.match(r"^(?:0x)?([0-9A-Fa-f]{6,8})\s", l)
        if m:
            ann.append((int(m.group(1), 16) & 0x1FFFFFF, cur))
    for l in (cfru / "functionrewrites").read_text(errors="ignore").splitlines():
        m = re.match(r"^(\w+)\s+(?:0x)?([0-9A-Fa-f]{6,8})", l)
        if m:
            ann.append((int(m.group(2), 16) & 0x1FFFFFF, m.group(1)))
    out = {}
    for r in rows:
        f = r["function"]
        if f in rng:
            lo, hi = rng[f]
            out[f] = sorted({n for a, n in ann if lo <= a < hi and n})
    return out


def verdict(fn: str, labels: list):
    """A routine with no CFRU annotation only gets a verdict from a specific rule, never the catch-all."""
    best = None
    for lab in labels or [fn]:
        for rx, v, a, n in (RULES if labels else RULES[:-1]):
            if rx.search(lab):
                if best is None or SEVERITY[v] > SEVERITY[best[0]]:
                    best = (v, a, n)
                break
    return best


def review(cfru, base, hack, map_text) -> dict:
    rows = [r for r in audit.audit(base, hack, map_text)["rows"] if r["status"] == "review"]
    lab = labels_for(Path(cfru), map_text, rows)
    out = {}
    for r in rows:
        v = verdict(r["function"], lab.get(r["function"]))
        if v is None:
            out[r["function"]] = {"verdict": "unread", "area": "no CFRU annotation", "note": "no CFRU patch names this routine; needs a disassembly read", "cfru": []}
            continue
        out[r["function"]] = {"verdict": v[0], "area": v[1], "note": v[2], "cfru": lab.get(r["function"], [])[:6]}
    return out


if __name__ == "__main__":
    cfru, hack_p, base_p, map_p, outp = sys.argv[1:6]
    res = review(cfru, Path(base_p).read_bytes(), Path(hack_p).read_bytes(), Path(map_p).read_text())
    Path(outp).write_text(json.dumps(res, indent=1))
    from collections import Counter
    print(len(res), Counter(v["verdict"] for v in res.values()), Counter(v["area"] for v in res.values()))
