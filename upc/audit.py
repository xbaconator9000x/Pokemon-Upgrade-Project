"""`upc audit`: every routine the hack changed against the vanilla build, and whether the port carries it.

The data exporters carry changes to data and to constants. A changed routine (logic, a hook into new code, a retargeted call)
is only carried if a resolver re-implements it. This lists each one and marks it `handled` (a resolver knows it) or
`review` (nobody re-implemented it, so the port runs the expansion's own version and the hack's change is lost until
someone reads the code). Nothing is dropped silently."""
from __future__ import annotations

from pathlib import Path

from . import classify

# (function, text that must appear in the hook list or "" for any, resolver, what it does)
HANDLED = [
    ("StartNewGameScene", "", "resolve_newgame", "new game intro and Battle Mode screen"),
    ("StartMarowakBattle", "", "specials tables", "special script converted"),
    ("OpenMuseumFossilPic", "", "specials tables", "special script converted"),
    ("GetMoveTarget", "0x89CCB0", "resolve_ash_obedience", "Ash Gray's disobedience helper (Pikachu, Charmeleon, Primeape)"),
    ("CalculateBaseDamage", "0x728950", "resolve_ash_light_ball", "Light Ball also doubles Pikachu's Attack (the second hook only re-reads the move type)"),
    ("SetWhiteoutRespawnWarpAndHealerNpc", "", "resolve_whiteout_vars", "whiteout respawn point from variables 0x405A-0x405C"),
    ("GiveMonToPlayer", "", "not needed (port keeps the cause out of the boxes)", "the hack skips boxes 2, 3 and 6 because its variables live there; the port stores them in SaveBlock3"),
    ("IsDestinationBoxFull", "", "not needed (port keeps the cause out of the boxes)", "the hack skips boxes 2, 3 and 6 because its variables live there; the port stores them in SaveBlock3"),
    ("HandleBoxChooseSelectionInput", "", "not needed (port keeps the cause out of the boxes)", "same as above"),
    ("CB2_ReturnToPokeStorage", "", "not needed (port keeps the cause out of the boxes)", "same as above"),
    ("AgbMain", "", "engine day/night tint", "hook reads the cartridge clock for the day/night tint (OW_ENABLE_DNS)"),
    ("TransferPlttBuffer", "", "engine day/night tint", "hook applies the tint to the palette transfer (OW_ENABLE_DNS)"),
    ("IsRunningDisallowed", "", "engine default", "hack ignores the map's run flag; OW_RUNNING_INDOORS GEN_LATEST does the same"),
    ("MetatileBehavior_IsTallGrass", "", "engine", "long and short grass behaviours (3 and 7) are real in the expansion"),
    ("MetatileBehavior_IsLongGrass", "", "engine", "the expansion's own long grass check"),
    ("MetatileBehavior_IsShortGrass", "", "engine", "the expansion's own short grass check"),
    ("AI_TypeCalc", "", "engine", "hack's physical/special split: its category byte equals the expansion's category for all 354 moves"),
    ("DisableWildEncounters", "", "wild level patch", "wild levels that follow the party (docs/limits.md)"),
    ("SafariZoneTakeStep", "", "no-op", "only adds counters nothing reads (docs/limits.md)"),
    ("SetControllerToSafari", "", "no-op", "Safari ball counts past 99 (two-byte counter); the expansion's Safari rules are kept"),
    ("CB2_EndSafariBattle", "", "no-op", "same two-byte Safari ball counter"),
    ("BufferStringBattle", "", "no-op", "Safari action text for the longer ball counter"),
    ("FreeRestoreBattleData", "", "no-op", "calls into the Ash config struct hooks (docs/code-audit.md, reviewed, story scenes only)"),
    ("CheckForTrainersWantingBattle", "", "no-op", "scripted interaction override (flag 0x20 in the config struct); every script call resets it"),
    ("GetInteractedLinkPlayerScript", "", "no-op", "mislabelled: free-space code for the config struct, key blocking and script overrides (docs/code-audit.md)"),
    ("GetUnownLetterByPersonalityLoByte", "", "no-op", "scripted wild override that only fires when VAR_0x8007 is 1; no script sets it"),
    ("InitKeys", "", "no-op", "scripted key blocking and forced keys for cutscenes; scenes still play"),
    ("GetObjectEventIdByXY", "", "paged sprites", "wider graphics id"),
    ("InitSpin", "", "paged sprites", "wider graphics id"),
    ("RemoveObjectEventByLocalIdAndMap", "", "paged sprites", "wider graphics id"),
    ("SpawnObjectEventsOnReturnToField", "", "paged sprites", "wider graphics id"),
    ("Unref_RemoveAllObjectEventsExceptPlayer", "", "paged sprites", "wider graphics id"),
    ("SetSpriteMatrixAnchor", "", "no-op", "one-instruction change, no visible effect found"),
    ("SetPokemonSummaryScreenMode", "", "modern switch", "move category icon on the summary screen (Move category icons)"),
    ("ProcessSpriteCopyRequests", "", "documented limit", "player back sprite outfits chosen by VAR 0x4062 (docs/limits.md)"),
    ("UpdateTilesetAnimations", "", "documented limit", "data-driven tileset animations (docs/limits.md)"),
    ("StartDodrioBerryPicking", "", "no-op", "different art tables for the Dodrio minigame; the minigame is kept as is"),
    ("InitRegionMapWithExitCB", "", "region map export", "the region map layout is exported from the ROM"),
    ("FldEff_PokeballTrail", "", "no-op", "Pokeball trail effect tweak; cosmetic"),
    ("CopyObjectGraphicsInfoToSpriteTemplate", "", "paged sprites", "16-bit sprite ids (export_new_objects)"),
    ("GetObjectEventGraphicsInfo", "", "paged sprites", "16-bit sprite ids (export_new_objects)"),
    ("PlayerGenderToFrontTrainerPicId", "", "no effect", "reads variables 0x4060/0x4061, which no Ash Gray script sets for the male player"),
    ("RomHeaderSoftwareVersion", "", "no effect", "ROM header version byte"),
    ("SetMonData", "", "data pointers", "only a jump table pointer moved"),
    ("SetBoxMonData", "", "data pointers", "only jump table pointers moved"),
    ("UproarWakeUpCheck", "0x874120", "ghost battle", "var 0x7020 = 1 makes openpartyscreen act as in a ghost battle; the patched StartMarowakBattle already sets that battle type"),
    ("IsMonShiny", "", "resolve_shiny_odds", "hack's own shiny odds: the resolver leaves the odds alone"),
]
CARRIED = {"data", "constant"}


def load_reviews(path) -> dict:
    """A reviews file (see tools/review_cfru.py): routine -> {verdict, area, note}. 'unread' entries stay in review."""
    import json
    return json.loads(Path(path).read_text()) if path and Path(path).is_file() else {}


def audit(base: bytes, hack: bytes, map_text: str, reviews: dict | None = None) -> dict:
    cls = classify.classify(base, hack, map_text)
    rows = []
    for name, v in sorted(cls.items(), key=lambda kv: (kv[1]["module"], kv[0])):
        c = v["class"]
        hooks = " ".join(v.get("hooks") or [])
        status, by = "review", ""
        if c in CARRIED:
            status, by = "carried", "data exporters"
        else:
            for fn, key, resolver, _ in HANDLED:
                if fn == name and key in hooks:
                    status, by = "handled", resolver
                    break
        rv = (reviews or {}).get(name)
        if status == "review" and rv and rv["verdict"] != "unread":
            status, by = "reviewed", f'{rv["verdict"]}: {rv["area"]}'
        rows.append({"function": name, "module": v["module"], "class": c, "status": status, "by": by,
                     "changed": v["changed_instructions"], "total": v["total_instructions"], "hooks": v.get("hooks") or []})
    return {"rows": rows, "blocks": classify.clusters(base, hack, map_text, cls)}


def summary(rep: dict) -> dict:
    out = {"carried": 0, "handled": 0, "reviewed": 0, "review": 0}
    for r in rep["rows"]:
        out[r["status"]] += 1
    return out


def render(rep: dict) -> str:
    s = summary(rep)
    lines = [f"{len(rep['rows'])} functions differ from the vanilla build: {s['carried']} carried by the data exporters, "
             f"{s["handled"]} handled by a resolver, {s["reviewed"]} read against the expansion, {s["review"]} still unread."]
    rev = sorted((r for r in rep["rows"] if r["status"] == "review"), key=lambda r: -r["changed"])
    if rev:
        lines.append("Not carried (the port runs the expansion's own version):")
        for r in rev:
            extra = f", hooks {', '.join(r['hooks'])}" if r["hooks"] else ""
            lines.append(f"  {r['function']:36s} {r['module']:30s} {r['class']:8s} {r['changed']}/{r['total']} instructions{extra}")
    return "\n".join(lines)


def markdown(rep: dict) -> str:
    s = summary(rep)
    o = ["# Code audit", "",
         f"{len(rep['rows'])} functions differ from the vanilla build: **{s['carried']}** carried by the data exporters, "
         f"**{s['handled']}** handled by a resolver, **{s['review']}** not carried.", "",
         "A function that is not carried runs as the expansion's own version in the port. Read its diff with "
         "`upc codediff ROM --base BASE --map MAP --disasm NAME`.", "",
         "| Function | Module | Kind | Status | By | Changed |", "|---|---|---|---|---|---|"]
    for r in rep["rows"]:
        if r["status"] == "carried":
            continue
        o.append(f"| `{r['function']}` | `{r['module']}` | {r['class']} | {r['status']} | {r['by']} | {r['changed']}/{r['total']} |")
    o += ["", f"Also {s['carried']} data/constant-only functions, which the exporters carry.", "",
          f"## Blocks of new code ({len(rep['blocks'])})", ""]
    for g in rep["blocks"]:
        o.append(f"- 0x{g['start']:06X}-0x{g['end']:06X}: {len(g['hooks'])} hooks, {', '.join(g['areas'])}")
    return "\n".join(o) + "\n"
