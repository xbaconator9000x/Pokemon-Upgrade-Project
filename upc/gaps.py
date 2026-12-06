"""What a hack changed, symbol by symbol, against its vanilla decomp build, and what the tool does with each change.

`codediff` works per source module. That is too coarse for data: `src/graphics` holds every picture in the game. This module
walks every global symbol of the linker map instead. A data symbol counts as changed when its bytes differ in place, or when a
pointer to it now points somewhere whose bytes differ (a table moved to free space and edited). A code symbol counts as
changed when its instructions differ (see `classify`). Each changed symbol is then put in an area of the game with `area_of`,
and each area says whether, and by which step, the tool carries it (`AREAS`).
"""

from __future__ import annotations

import bisect
import re
import struct
from collections import Counter, defaultdict

from . import classify as classify_mod
from . import codediff

ROM = codediff.ROM_BASE

# (area, regex on the symbol name, visibility 1..5, carried_by). Order matters: the first match wins.
# carried_by says which `upc` step carries the area; "" means nothing does. Keep it in step with docs/gaps.md.
DATA_AREAS = [
    ("Type chart and type names", r"^gTypeEffectiveness$|^gTypeNames$", 4, "export --rules"),
    ("Trainer back pictures", r"^gTrainerBackPic_|^gTrainerBackPicTable_|^gTrainerBackPicPaletteTable|^gTrainerBackAnimsPtrTable|^gTrainerBackPicCoords", 5,
     "export --graphics (pictures and palettes; not animations)"),
    ("Trainers: parties, classes, front pictures", r"^gTrainers$|^gTrainerFrontPic|^gTrainerClassNames|^gTrainerMoneyTable|^gTrainerPalette_|^gTrainerParty", 5, "export (trainers, --graphics)"),
    ("Pokemon pictures, palettes, icons, footprints", r"^gMonFrontPic|^gMonBackPic|^gMonPalette|^gMonShinyPalette|^gMonIcon|^gMonFootprint|^gMonStillFrontPic", 5,
     "export --graphics (FireRed's own species only)"),
    ("Enemy sprite elevation", r"^gEnemyMonElevation", 3, "export --rules"),
    ("Pokemon animations", r"^gMonFrontAnim|^gMonAnim|^sAnim|^gSpriteAnimTable_|^gAffineAnims", 3, ""),
    ("Species stats, learnsets, evolutions", r"^gSpeciesInfo|^gLevelUpLearnset|^gEvolutionTable|^gEggMoves|^gTMHMLearnsets|^gTutorLearnsets|^gSpeciesNames|^gSpeciesTo|^gNationalTo|^gHoennTo|^gTMHMMoves|^sTMHMMoves|^gTutorMoves|^sTutorMoves|^gHeldItem|^gStarterMon|^gBaseStats", 5, "export --species, --learnsets, --evolutions, --text"),
    ("Pokedex text and order", r"PokedexText|^gPokedexEntries|^gPokedexOrder|^gDummyPokedex", 3, "text carried (--text); the order tables are not"),
    ("Experience tables", r"^gExperienceTables", 3, ""),
    ("Abilities", r"^gAbilityNames|^gAbilityDescription", 3, "export --text"),
    ("Moves: stats, names, descriptions", r"^gBattleMoves|^gMoveNames|^gMoveDescription|^gContestMoves|^gContestEffects", 4, "export --moves, --effects, --text"),
    ("Move animations and battle scripts", r"SpriteTemplate|^gOamData|AffineAnim|^gBallParticle|^gBattleBgTemplates|^gBattleStringsTable|^gStatStageRatios|^gBattleAnim|^gBattleScriptsForMoveEffects|^BattleScript_|^Move_[A-Z]|^gBattleAnims|^gSpriteTemplate|^gHydroPump|^gBattleAnimPicTable|^gBattleAnimPaletteTable|^gBattleAnimBackgroundTable|^gBattleScriptingCommandsTable", 4, ""),
    ("Battle AI", r"^AI_|^gBattleAI", 3, ""),
    ("Item effects (healing amounts, boosts)", r"^gItemEffectTable|^gItemEffect_", 4, ""),
    ("Items: prices, names, descriptions, icons", r"^gItems|^gItemDescription|^gItemIcon|^gBerry|^sItemInfo", 4, "export --items, --text, --graphics"),
    ("Wild encounters", r"WildMon|^gWildMon|_FireRed_|_LeafGreen_|^gSwarm", 4, "export --encounters"),
    ("Maps, tilesets, scripts", r"_Layout|_MapEvents|_MapScripts|_Connections|^gMapGroup|^gMapLayouts|^gMapAttributes|^gMapHeader|^gTileset|^sTileset|^gMetatile|^gTilesetPalettes|^gTilesetTiles|_Text_|_EventScript_|_Movement_|^gObjectEvent|^gFieldEffect|^sMap|^gMapObject|_Text$|^Text_", 5, "export --maps, --tilesets"),
    ("Overworld sprites", r"^gObjectEventGraphics|^gObjectEventPic|^gObjectEventPal|^gObjectEventSubspriteTable|^gObjectEventImageAnim|^sPicTable_|^gEventObject", 4, "export --graphics (sheets, not animations)"),
    ("Title screen", r"^gGraphics_TitleScreen|^gTitleScreen|^sTitleScreen", 5, "resolve (title)"),
    ("Music and cries", r"^gSongTable|^gMPlay|^mus_|^se_|^voicegroup|^gVoiceGroup|^Cry_|^gCryTable|^gCries|^sCry|^gDirectSound|^DirectSound|^gKeysplit|^gProgrammable|^gSongs|^gPokemonCry|^gSound", 3, "export --music (data, not the sound driver)"),
    ("Town Map", r"^gRegionMap|^sRegionMap|^gTownMap|^gMapSection|^gRegionMapSection|^sMapsec|^gMapsec|^sTextColor_Red|^gHealLocation", 3, "export --region-map, --text (layout and names; not positions)"),
    ("Start menu, save screen and other menu text", r"^gStartMenuDesc|^gSaveStatName|^gMenuInfoElements|^gOtherText|^gCreditsString|^gMenuText|^gUnknown.*Text|^gPCText_|^gFameCheckerText|^gString_|^gStdStringPtrs|^gStatNamesTable|^gWeatherStartsStringIds", 4, "(the expansion has no counterpart for the FRLG menu)"),
    ("Battle messages", r"^gBattleText_|^gPokeblock|^gStatusConditionStrings|^gMissStrings|^gText_Battle", 4, "resolve (only strings the expansion words the same way)"),
    ("Engine text (gText_, sText_)", r"^gText_|^sText_|^gTexts_UR|^DecorDesc_|^MysteryEvent|^gStringVar|^gQuestLog|^gEasyChat|^gMatchCall", 4, "resolve (strings the expansion has under the same name)"),
    ("Interface graphics", r"^gInterface|^gMenu|^gHelpSystem|^gTrainerCard|^gPartyMenu|^gBag|^gStartMenu|^gOptions|^gNaming|^gMainMenu|^gSummary|^gPokenav|^gTradeScreen|^gShop|^gTmCase|^gBerryPouch|^gTextWindow|^gMessageBox|^gFrameTiles|^gWindowFrame|^gButtonGfx|^gUnusedTile|^gHpBar|^gUnknown_8E|^gHealthbox|^gBattleInterface|^gStatusGfx|^gBattleTerrain|^gBattleEnv|^gBattleAnimBg|^gBattleAnimSpr|^gBattleTransition|^gBallGfx|^gBallPal|^gBallSprite|^gMapName|^gTrainerTower|^gUnion|^gCableCar|^gSlotMachine|^gHallOfFame|^gCredits|^gFile_|^gGraphics_|^gIntro|^gNewGame|^gOak|^gSpritePal|^gSpriteSheet|^gType|^gCompressed|^gBgTile|^gMiniMenu|^gSwitchBall|^gUnusedTilemap|^gBagSwap|^gKeypad|^gDexScreen|^gPokedex|^gDexArea|^gAreaMap", 4, "resolve (interface graphics the tool can locate and match)"),
    ("Other data", r".", 1, ""),
]

CODE_AREAS = [
    ("Battle engine", r"^src/battle|^src/pokeball|^src/trainer_see|^src/evolution|^src/pokemon$|^src/learn_move|^src/battle_|^src/dodrio|^src/safari", 4, ""),
    ("Overworld engine", r"^src/field|^src/event_object|^src/overworld|^src/fieldmap|^src/metatile|^src/wild|^src/bike|^src/itemfinder|^src/heal|^src/new_game|^src/oak|^src/script|^src/scrcmd|^src/start_menu|^src/map_|^src/region_map|^src/cable_car|^src/trade|^src/map_preview|^src/field_player|^src/fldeff|^src/field_", 4, ""),
    ("Menus and screens code", r"menu|^src/title|^src/option|^src/trainer_card|^src/save|^src/help|^src/hall|^src/credits|^src/player_pc|^src/quest|^src/pokedex|^src/party|^src/item|^src/shop|^src/berry|^src/tm_case|^src/bag|^src/summary|^src/pokemon_summary|^src/pokemon_storage|^src/naming|^src/intro|^src/graphics$", 4, ""),
    ("Engine core", r"^src/sprite|^src/palette|^src/m4a|^src/main|^src/text|^src/window|^src/bg|^src/gpu|^src/dma|^src/malloc|^src/decompress|^src/sound|^src/link|^src/random|^src/string_util|^src/task|^src/scanline|^src/librfu|^src/agb|^libs|^asm", 2, ""),
    ("Other code", r".", 2, ""),
]


def area_of(name: str, module: str, is_code: bool) -> tuple[str, int, str]:
    for area, pat, vis, by in (CODE_AREAS if is_code else DATA_AREAS):
        if re.search(pat, module if is_code else name):
            return area, vis, by
    return "Other", 1, ""


def _symbol_table(base: bytes, map_text: str) -> list[dict]:
    """Global symbols with a size (up to the next symbol or the end of its section) and whether they are code."""
    secs = sorted((s for s in codediff.parse_map(map_text)), key=lambda s: s["addr"])
    starts = [s["addr"] - ROM for s in secs]
    syms = codediff.parse_symbols(map_text)
    out = []
    for i, (a, n) in enumerate(syms):
        j = bisect.bisect_right(starts, a) - 1
        if j < 0:
            continue
        s = secs[j]
        end = s["addr"] - ROM + s["size"]
        if a >= end:
            continue
        nxt = syms[i + 1][0] if i + 1 < len(syms) else end
        hi = min(nxt, end)
        if hi <= a:
            continue
        out.append({"name": n, "lo": a, "hi": hi, "module": codediff.module(s["obj"]), "code": s["section"].startswith(".text")})
    return out


def scan(base: bytes, hack: bytes, map_text: str) -> dict:
    """{'data': [changed data symbols], 'code': [changed code symbols with kind], 'new_bytes': count of bytes the hack put in
    space the base left empty}. Each entry: name, module, area, visibility, carried_by, how ('in place', 'repointed')."""
    table = _symbol_table(base, map_text)
    by_addr = {t["lo"] + ROM: t for t in table if not t["code"]}
    # every pointer word in the base that points at the start of a data symbol
    n = len(base) // 4
    words = struct.unpack(f"<{n}I", base[:n * 4])
    refs: dict[int, list[int]] = defaultdict(list)
    for i, w in enumerate(words):
        if w in by_addr:
            refs[w].append(i * 4)
    hn = min(len(hack), len(base)) // 4
    data = []
    for t in table:
        if t["code"]:
            continue
        lo, hi = t["lo"], t["hi"]
        how = None
        if base[lo:hi] != hack[lo:hi]:
            how = "in place"
        for p in refs.get(lo + ROM, ()):
            if p // 4 >= hn:
                continue
            w = int.from_bytes(hack[p:p + 4], "little")
            if w == lo + ROM or not (ROM <= w < ROM + len(hack)):
                continue
            o = w - ROM
            if hack[o:o + (hi - lo)] != base[lo:hi]:
                how = "repointed" if how is None else how + ", repointed"
                break
        if how:
            area, vis, by = area_of(t["name"], t["module"], False)
            data.append({"name": t["name"], "module": t["module"], "bytes": hi - lo, "how": how, "area": area, "visibility": vis, "carried_by": by})
    cls = classify_mod.classify(base, hack, map_text)
    code = []
    for nme, v in cls.items():
        area, vis, by = area_of(nme, v["module"], True)
        code.append({"name": nme, "module": v["module"], "class": v["class"], "area": area, "visibility": vis, "carried_by": by})
    return {"data": data, "code": code}


def summarise(res: dict) -> dict:
    """{area: {'data': n, 'bytes': n, 'code': n, 'classes': Counter}}"""
    out: dict[str, dict] = defaultdict(lambda: {"data": 0, "bytes": 0, "code": 0, "classes": Counter(), "visibility": 0, "carried_by": ""})
    for d in res["data"]:
        a = out[d["area"]]
        a["data"] += 1
        a["bytes"] += d["bytes"]
        a["visibility"], a["carried_by"] = d["visibility"], d["carried_by"]
    for c in res["code"]:
        a = out[c["area"]]
        a["code"] += 1
        a["classes"][c["class"]] += 1
        a["visibility"] = max(a["visibility"], c["visibility"])
    return {k: dict(v, classes=dict(v["classes"])) for k, v in out.items()}
