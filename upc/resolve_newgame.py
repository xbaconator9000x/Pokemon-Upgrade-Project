"""Resolver for how a hack starts a new game.

Reads three things out of the hack, each recognised by what the decomp calls the surrounding code:
  * StartNewGameScene sets its main callback to CB2_NewGame: the hack skips the Oak intro.
  * NewGameInitData points to a short text string that is not in the base: the default player name.
  * NewGameInitData's starting money constant (3000 in FireRed) differs.
and writes each into the expansion's own functions. A vanilla ROM gives no findings and changes nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import codediff, text

MARK = "UPC"


def analyse(hack: bytes, base: bytes, map_text: str) -> dict:
    syms = codediff.parse_symbols(map_text)
    rng = codediff.function_ranges(map_text, {"StartNewGameScene", "NewGameInitData"}, len(base))
    out: dict = {}
    if has_battle_mode_screen(hack, base):
        out["battle_mode_screen"] = True
    if "StartNewGameScene" in rng:
        lo, hi = rng["StartNewGameScene"]
        for c in codediff.literal_changes(base, hack, syms, lo, min(hi, lo + 0x40)):
            if c["new"] == "CB2_NewGame":
                out["skips_oak_intro"] = True
        # or it goes to a step of the hack's own (Unbound: what New Game Plus keeps), which goes on to CB2_NewGame
        new_game = next((a for a, n in syms if n == "CB2_NewGame"), None)
        for p in range((lo + 3) & ~3, min(hi, lo + 0x40) - 3, 4):
            b, h = int.from_bytes(base[p:p + 4], "little"), int.from_bytes(hack[p:p + 4], "little")
            o = (h & 0x1FFFFFE)
            if b != h and h & 1 and h >> 24 in (8, 9) and new_game is not None and o + 0x400 < len(hack) \
                    and any(int.from_bytes(hack[q:q + 4], "little") & 0x1FFFFFE == new_game & 0x1FFFFFE for q in range((o + 3) & ~3, o + 0x400, 4)):
                out["skips_oak_intro"] = True
    if out.get("skips_oak_intro") and _rival_name(hack):
        out["rival_name"] = _rival_name(hack)
    if "NewGameInitData" in rng:
        lo, hi = rng["NewGameInitData"]
        hi = min(hi, lo + 0x120)
        for p in range(lo & ~3, hi - 3, 4):
            b, h = int.from_bytes(base[p:p + 4], "little"), int.from_bytes(hack[p:p + 4], "little")
            if b == h:
                continue
            if b == 3000 and 0 <= h <= 999999:
                out["starting_money"] = h
            elif codediff.ROM_BASE <= h < codediff.ROM_BASE + len(hack):
                s = hack[h - codediff.ROM_BASE:][:12]
                n = s.find(b"\xff")
                name = text.decode(s[:n]) if 1 <= n <= 10 else ""
                if name and "{" not in name and "name" not in out:
                    out["player_name"] = name
        w = _start_warp(hack, syms, lo, hi), _start_warp(base, syms, lo, hi)
        if w[0] and w[0] != w[1]:
            out["start_warp"] = w[0]
    return out


def has_battle_mode_screen(hack: bytes, base: bytes) -> bool:
    """The hack added a CLASSIC / MODERN choice: its menu words are in the hack and not in the base."""
    words = [text.encode(w, terminate=False) for w in ("BATTLE MODE", "CLASSIC", "MODERN")]
    return words[0] not in base and all(w in hack for w in words)


RIVAL_CLASSES = (81, 89, 90)  # TRAINER_CLASS_RIVAL_EARLY, RIVAL_LATE, CHAMPION in FireRed


def _rival_name(hack: bytes) -> str:
    """The name the trainer table gives the rival's battles (FireRed's own placeholder is TERRY). Empty if the entries disagree."""
    from . import firered
    from .rom import Rom
    try:
        names = {t["name"] for t in firered.read_trainers(Rom(hack)) if t["trainer_class"] in RIVAL_CLASSES}
    except Exception:  # a ROM whose trainer table is not found
        return ""
    return names.pop() if len(names) == 1 and re.fullmatch(r"[A-Za-z]{1,7}", next(iter(names))) else ""


def _start_warp(rom: bytes, syms: list[tuple[int, str]], lo: int, hi: int) -> dict | None:
    """The map a new game starts on: in NewGameInitData, a call to a small function that calls SetWarpDestination(group, num,
    -1, x, y) then WarpIntoMap (the decomp's WarpToPlayersRoom). Reads the four constants out of its loads."""
    for ln in codediff.disassemble(rom, lo, hi):
        m = re.search(r"\bbl\s+0x([0-9a-f]+)", ln)
        if not m:
            continue
        t = int(m[1], 16) - codediff.ROM_BASE
        body = codediff.disassemble(rom, t, t + 0x24)
        txt = "\n".join(body)
        if "bl" not in txt:
            continue
        names = [codediff.symbol_at(syms, int(x, 16) - codediff.ROM_BASE) for x in re.findall(r"\bbl\s+0x([0-9a-f]+)", txt)]
        if not (names and names[0].startswith("SetWarpDestination") and len(names) > 1 and names[1].startswith("WarpIntoMap")):
            continue
        imm = lambda reg: [int(v) for v in re.findall(rf"movs {reg}, #(\d+)", txt)]
        g, n, x = imm("r0"), imm("r1"), imm("r3")
        y = re.search(r"movs (r\d), #(\d+)[^\n]*\n[^\n]*str \1, \[sp, #0\]", txt)
        if g and n and x and y:
            return {"group": g[-1], "num": n[-1], "x": x[-1], "y": int(y[2])}
    return None


def _needs_native_code(tree: Path, const: str) -> bool:
    for mj in (tree / "data/maps").glob("*/map.json"):
        try:
            if f'"id": "{const}"' in mj.read_text():
                sc = mj.parent / "scripts.inc"
                return sc.exists() and "UPC: callnative" in sc.read_text()
        except OSError:
            return False
    return False


def map_const(group: int, num: int) -> str:
    """The expansion constant for a map: the FRLG table's, or the generated one for a map the hack added."""
    import json
    t = json.loads((Path(__file__).parent / "data" / "frlg_maps.json").read_text())["maps"].get(f"{group}.{num}")
    return (t.get("exp_const") or t["const"]) if t else f"MAP_UPC_MAP_{group}_{num}"


def _sub(path: Path, pattern: str, repl: str, dry_run: bool) -> bool:
    if not path.exists():
        return False
    t = path.read_text()
    n, k = re.subn(pattern, repl, t, count=1, flags=re.S)
    if not k:
        return False
    if n != t and not dry_run:
        path.write_text(n)
    return True


def apply(tree: Path, found: dict, dry_run: bool = False) -> dict:
    """Write the findings into the expansion's source. Returns {"applied": [...], "failed": [...]}."""
    done, failed = [], []
    if found.get("skips_oak_intro"):
        # Modelled on the expansion's own quickstart (CB2_SkipToNewGame): fade out, then reset sprites, palettes and tasks
        # before CB2_NewGame. Going to CB2_NewGame directly from the menu crashes.
        body = (
            f"// {MARK}: this hack starts the game without the Oak intro\n"
            "static void VBlankCB_UpcSkip(void)\n{\n    TransferPlttBuffer(); // the fade waits for each copy: a menu that came straight here has not started any\n}\n\n"
            "static void CB2_UpcSkipToNewGame(void)\n{\n    static const u8 sUpcRivalName[] = _(\"\");\n\n    if (!UpdatePaletteFade())\n    {\n"
            "        StringCopy_PlayerName(gSaveBlock1Ptr->rivalName, sUpcRivalName); // the hack leaves the rival unnamed; NewGameInitData copies this name, so it must at least be terminated\n"
            "        gSaveBlock2Ptr->playerGender = MALE;\n        ResetSpriteData();\n        FreeAllSpritePalettes();\n        ResetTasks();\n        SetMainCallback2(CB2_NewGame);\n    }\n}\n\n"
            "void StartNewGameSceneFrlg(void)\n{\n    FadeOutBGM(4);\n    BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);\n"
            "    SetVBlankCallback(VBlankCB_UpcSkip);\n    SetMainCallback2(CB2_UpcSkipToNewGame);\n}"
        )
        ok = _sub(tree / "src/oak_speech.c",
                  r"(?://[^\n]*\n)?(?:static void VBlankCB_UpcSkip\(void\)\s*\{.*?\n\}\n\n)?(?:static void CB2_UpcSkipToNewGame\(void\)\s*\{.*?\n\}\n\n)?void StartNewGameSceneFrlg\(void\)\s*\{.*?\n\}",
                  lambda m: body, dry_run)
        (done if ok else failed).append("skip the Oak intro")
        if ok and found.get("rival_name"):
            _sub(tree / "src/oak_speech.c", r'(static const u8 sUpcRivalName\[\] = _\()"[^"]*"', rf'\1"{found["rival_name"]}"', dry_run)
    w = found.get("start_warp")
    if w:
        const = map_const(w["group"], w["num"])
        if _needs_native_code(tree, const):
            # the hack's start map is a custom intro run by the hack's own machine code, which a port does not carry:
            # it would stall or loop, so the game starts where the base game does
            done.append(f"start map {const} kept as the base game's (the hack's intro there needs its own machine code)")
            w = None
    if w:
        # the vanilla start map is the same warp the decomp's WarpToPlayersRoom makes, so a vanilla ROM changes nothing
        ok = _sub(tree / "src/new_game.c",
                  r"SetWarpDestination\(MAP_GROUP\(\w+\), MAP_NUM\(\w+\), WARP_ID_NONE, -?\d+, -?\d+\);(\s+else)",
                  f"SetWarpDestination(MAP_GROUP({const}), MAP_NUM({const}), WARP_ID_NONE, {w['x']}, {w['y']});\\1", dry_run)
        (done if ok else failed).append(f"start map {const} at ({w['x']}, {w['y']})")
    if "starting_money" in found:
        ok = _sub(tree / "src/new_game.c", r"SetMoney\(&gSaveBlock1Ptr->money, \d+\);",
                  f"SetMoney(&gSaveBlock1Ptr->money, {found['starting_money']});", dry_run)
        (done if ok else failed).append(f"starting money {found['starting_money']}")
    if "player_name" in found:
        const = f'static const u8 sUpcDefaultPlayerName[] = _("{found["player_name"]}"); // {MARK}: default player name from the hack\n'
        call = f"    StringCopy(gSaveBlock2Ptr->playerName, sUpcDefaultPlayerName); // {MARK}\n"
        f = tree / "src/new_game.c"
        ok = False
        if f.exists():
            t = f.read_text()
            if "sUpcDefaultPlayerName[]" in t:
                n = re.sub(r"static const u8 sUpcDefaultPlayerName\[\] = [^\n]*\n", lambda m: const, t, count=1)
            else:
                n = t.replace("void NewGameInitData(void)\n", const + "\nvoid NewGameInitData(void)\n", 1)
                n = n.replace("    gDifferentSaveFile = TRUE;\n", "    gDifferentSaveFile = TRUE;\n" + call, 1)
            ok = const in n and call in n
            if n != t and not dry_run:
                f.write_text(n)
        (done if ok else failed).append(f"default player name {found['player_name']}")
    if found.get("battle_mode_screen"):
        from . import battle_menu, battle_mode
        rules = battle_mode.apply(tree, dry_run)
        (failed if rules["failed"] else done).append(
            "Battle Mode rules: " + "; ".join(rules["failed"]) if rules["failed"] else f"Battle Mode rules ({len(rules['declared'])} tables)")
        screen = battle_menu.apply(tree, dry_run)
        # a dry run has not written the new game path the screen hooks into
        if not dry_run:
            done += screen["applied"]
            failed += screen["failed"]
    return {"applied": done, "failed": failed}
