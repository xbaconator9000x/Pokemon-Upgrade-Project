"""Small things of the game's daily life that FireRed keeps apart from its scripts, as the hack has them: the words for finding and getting an
item, what waits in the PC at a new game, and the Pokemon people trade in their houses."""
from __future__ import annotations

import re
import struct
from pathlib import Path

# the expansion's text: FireRed's
TEXTS = {"gText_ObtainedTheItem": "Text_ObtainedTheX", "gText_TheBagIsFull": "Text_BagIsFull", "gText_PutItemInPocket": "Text_PutItemAway",
         "gText_PlayerFoundOneItem": "Text_FoundOneItem", "gText_TooBadBagIsFull": "Text_TooBadBagFull", "gText_ObtainedTheDecor": "Text_ObtainedTheDecor",
         "gText_PutCoinsAwayInCoinCase": "Text_PutCoinsAwayInCoinCase", "gText_FoundXCoins": "Text_FoundXCoins", "gText_FoundXItems": "Text_FoundXItems",
         "gText_CoinCaseIsFull": "Text_CoinCaseIsFull", "gText_NothingToPutThemIn": "Text_NothingToPutThemIn", "gText_PlayerFoundOneTMHM": "Text_FoundTMHMContainsMove"}
POCKETS = {"STDSTRING_ITEMS": "gText_ItemsPocket", "STDSTRING_KEYITEMS": "gText_KeyItemsPocket", "STDSTRING_POKEBALLS": "gText_PokeBallsPocket",
           "STDSTRING_TMHMS": "gText_TMCase", "STDSTRING_BERRIES": "gText_BerryPouch_2"}
TRADES = "MR_MIME JYNX NIDORAN FARFETCHD NIDORINOA LICKITUNG ELECTRODE TANGELA SEEL".split()


def _said(o, label: str) -> str | None:
    from .own_menus import decode
    for a in o.symbols.get(label, []):
        at = o.follow(a)
        e = o.hack.find(b"\xff", at)
        if 0 <= e - at < 200:
            return decode(o.hack[at:e + 1])
    return None


def words(o, tree: Path, dry_run: bool = False) -> str | None:
    from .own_menus import _esc
    tree = Path(tree)
    files = [f for f in (tree / "data/text/obtain_item.inc", tree / "data/event_scripts.s") if f.exists()]
    menu = tree / "src/data/script_menu.h"
    pockets = {k: _said(o, v) for k, v in POCKETS.items()}
    if not files or not menu.exists() or not all(pockets.values()):
        return None
    n = 0
    for f in files:
        t = u = f.read_text()
        for ours, theirs in TEXTS.items():
            w = _said(o, theirs)
            if not w:
                continue
            if theirs == "Text_FoundTMHMContainsMove":       # the expansion's routine puts the move and the machine the other way round
                w = w.replace("{STR_VAR_1}", "{?}").replace("{STR_VAR_2}", "{STR_VAR_1}").replace("{?}", "{STR_VAR_2}")
            u, k = re.subn(rf'^({ours}::?\n)(?:[ \t]*\.string "[^\n]*"\n)+', lambda m: f'{m[1]}\t.string "{_esc(w)}$"\n', u, count=1, flags=re.M)
            n += k
        if u != t and not dry_run:
            f.write_text(u)
    m = menu.read_text()
    for k, w in pockets.items():
        m = re.sub(rf"(\[{k}\]\s*=\s*)COMPOUND_STRING\(\"[^\"]*\"\)", lambda x: f'{x[1]}COMPOUND_STRING("{_esc(w)}")', m, count=1)
    if not dry_run:
        menu.write_text(m)
    return f"finding and getting items: the game's own words ({n} texts)" if n else None


def pc_items(o, tree: Path, item, dry_run: bool = False) -> str | None:
    """`item` maps the hack's item ids to constants."""
    f = Path(tree) / "src/player_pc.c"
    if not f.exists() or "gNewGamePCItems" not in o.symbols:
        return None
    at, rows = o.follow(o.symbols["gNewGamePCItems"][0]), []
    for i in range(30):
        i_, n = struct.unpack_from("<2H", o.hack, at + 4 * i)
        if not i_ or not n:
            break
        c = item(i_)
        if not c or n > 999:
            return None
        rows.append((c, n))
    t = f.read_text()
    body = "".join(f"    {{ {c}, {n} }},\n" for c, n in rows) + "    { ITEM_NONE, 0 }\n"
    u = re.sub(r"(static const u16 sNewGamePCItems\[\]\[2\] =\n\{\n).*?(\};)", lambda m: m[1] + body + m[2], t, count=1, flags=re.S)
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "in the PC at the start: " + (", ".join(f"{n} {c[5:]}" for c, n in rows) or "nothing")


def trade_order(tree: Path, dry_run: bool = False) -> bool:
    """FireRed's trades keep FireRed's numbers (0-8) and Emerald's go after them, so a hack's script that names a trade by its bare number and one
    that was recognised and names it by constant both mean the same trade."""
    f = Path(tree) / "include/constants/trade.h"
    if not f.exists():
        return False
    t = f.read_text()
    m = re.search(r"(enum InGameTradeID\n\{\n)((?:    INGAME_TRADE_\w+,\n)+)    // FRLG\n((?:    INGAME_TRADE_\w+,\n)+)(\};)", t)
    if m and not dry_run:
        f.write_text(t[:m.start()] + m[1] + "    // FRLG, first: scripts carried from a game give these numbers\n" + m[3] + "    // Emerald\n" + m[2] + m[4] + t[m.end():])
    return bool(m)


def short_trades(o) -> list[bytes] | None:
    """Radical Red keeps its trades in a table of its own: the same fields in 44 bytes a row, with pointers to the two names, read by the
    routine it put in the place of FireRed's. Told back in FireRed's 60 bytes a row."""
    if "GetInGameTradeSpeciesInfo" not in o.symbols:
        return None
    h, a = o.hack, o.symbols["GetInGameTradeSpeciesInfo"][0] - 0x08000000 & ~1
    if h[a + 1] != 0x48 or h[a + 3] != 0x47:          # ldr rN, [pc]; bx rN
        return None
    to = struct.unpack_from("<I", h, a + 4)[0] - 0x08000001
    if not 0 < to < len(h) - 0xC0:
        return None
    inside = lambda p: 0x08000000 < p < 0x08000000 + len(h) - 16
    for i in range(to & ~3, to + 0xC0, 4):
        at = struct.unpack_from("<I", h, i)[0] - 0x08000000
        rows = []
        while 0 < at < len(h) - 44 and len(rows) < 9:
            r = h[at:at + 44]
            nick, ot = (struct.unpack_from("<I", r, k)[0] for k in (0, 36))
            if not inside(nick) or not inside(ot) or max(r[6:12]) > 31 or not 0 < struct.unpack_from("<H", r, 4)[0] < 2000:
                break
            name = lambda p, n: h[p - 0x08000000:h.find(b"\xff", p - 0x08000000)][:n - 1].ljust(n, b"\xff")
            rows.append(name(nick, 11) + b"\0" + r[4:12] + r[12:16] + r[16:20] + r[20:25] + b"\0\0\0" + r[28:32] + r[32:34] + r[34:35] + name(ot, 11) + r[40:42] + r[42:44] + b"\0\0")
            at += 44
        if len(rows) == 9:
            return rows
    return None


def trades(o, tree: Path, species, item, dry_run: bool = False) -> str | None:
    """The nine Pokemon people trade, by the hack's own table (a hack that trades more keeps its rows after them)."""
    from .own_menus import _esc, decode
    f = Path(tree) / "src/data/trade.h"
    if not f.exists() or "sInGameTrades" not in o.symbols:
        return None
    h, at = o.hack, o.follow(o.symbols["sInGameTrades"][0])
    t = u = f.read_text()
    changed, own = [], short_trades(o)
    for i, name in enumerate(TRADES):
        r = own[i] if own else h[at + 60 * i:at + 60 * i + 60]
        m = re.search(rf"    \[INGAME_TRADE_{name}\] = ?\n    \{{\n.*?^    \}},?\n", u, re.M | re.S)
        if not m or len(r) < 60:
            return None
        sp, held, want = (struct.unpack_from("<H", r, k)[0] for k in (0x0C, 0x28, 0x38))
        a, b, c = species(sp), species(want), item(held) if held else "ITEM_NONE"
        nick, ot = decode(r[:11][:r[:11].find(b"\xff") + 1]), decode(r[0x2B:0x36][:r[0x2B:0x36].find(b"\xff") + 1])
        if not a or not b or not c or nick is None or ot is None or a == "SPECIES_NONE" or b == "SPECIES_NONE":
            continue
        mail = re.search(r"\.mailNum = ([^,]+),", m[0])[1]
        row = (f"    [INGAME_TRADE_{name}] =\n    {{\n        .nickname = _(\"{_esc(nick)}\"),\n        .species = {a},\n        .ivs = {{{', '.join(map(str, r[0x0E:0x14]))}}},\n"
               f"        .abilityNum = {min(r[0x14], 1)},\n        .otId = {struct.unpack_from('<I', r, 0x18)[0]},\n        .conditions = {{{', '.join(map(str, r[0x1C:0x21]))}}},\n"
               f"        .personality = 0x{struct.unpack_from('<I', r, 0x24)[0]:08x},\n        .heldItem = {c},\n        .mailNum = {mail},\n        .otName = _(\"{_esc(ot[:7] if '{' not in ot else ot)}\"),\n"
               f"        .otGender = {'FEMALE' if r[0x36] else 'MALE'},\n        .sheen = {r[0x37]},\n        .requestedSpecies = {b}\n    }},\n")
        flat = lambda s: re.sub(r"\s+", "", s)
        if flat(row) != flat(m[0]):
            u = u.replace(m[0], row, 1)
            changed.append(f"{a[8:]} for {b[8:]}")
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return f"trades in people's houses: {len(changed)} are the hack's ({', '.join(changed[:9])})"


_MUSEUM = """// The museum's fossils: a picture in a frame while the words about it are read. The expansion has the two specials without the code.
#define UPC_TAG_FOSSIL 7000
#define tState data[0]
#define tWindow data[1]
#define tSprite data[2]

static const u16 sUpcKabutopsGfx[] = INCBIN_U16("graphics/upc/museum_kabutops.bin");
static const u16 sUpcKabutopsPal[] = INCBIN_U16("graphics/upc/museum_kabutops_pal.bin");
static const u16 sUpcAerodactylGfx[] = INCBIN_U16("graphics/upc/museum_aerodactyl.bin");
static const u16 sUpcAerodactylPal[] = INCBIN_U16("graphics/upc/museum_aerodactyl_pal.bin");

static const struct OamData sUpcFossilOam =
{
    .shape = SPRITE_SHAPE(64x64),
    .size = SPRITE_SIZE(64x64),
};

static const struct SpriteTemplate sUpcFossilTemplate =
{
    .tileTag = UPC_TAG_FOSSIL,
    .paletteTag = TAG_NONE,
    .oam = &sUpcFossilOam,
    .anims = gDummySpriteAnimTable,
    .affineAnims = gDummySpriteAffineAnimTable,
    .callback = SpriteCallbackDummy,
};

static void Task_UpcMuseumFossil(u8 taskId)
{
    struct Task *task = &gTasks[taskId];

    if (task->tState == 1)
    {
        DestroySprite(&gSprites[task->tSprite]);
        FreeSpriteTilesByTag(UPC_TAG_FOSSIL);
        task->tState++;
    }
    else if (task->tState == 2)
    {
        ClearToTransparentAndRemoveWindow(task->tWindow);
        DestroyTask(taskId);
    }
}

bool8 OpenMuseumFossilPic(void)
{
    struct SpriteSheet sheet = {sUpcKabutopsGfx, sizeof(sUpcKabutopsGfx), UPC_TAG_FOSSIL};
    const u16 *palette = sUpcKabutopsPal;
    u8 taskId;

    if (FindTaskIdByFunc(Task_UpcMuseumFossil) != TASK_NONE)
        return FALSE;
    if (gSpecialVar_0x8004 == SPECIES_AERODACTYL)
    {
        sheet.data = sUpcAerodactylGfx;
        palette = sUpcAerodactylPal;
    }
    else if (gSpecialVar_0x8004 != SPECIES_KABUTOPS)
    {
        return FALSE;
    }
    LoadSpriteSheet(&sheet);
    LoadPalette(palette, OBJ_PLTT_ID(13), PLTT_SIZE_4BPP);
    taskId = CreateTask(Task_UpcMuseumFossil, 80);
    gTasks[taskId].tSprite = CreateSprite(&sUpcFossilTemplate, gSpecialVar_0x8005 * 8 + 40, gSpecialVar_0x8006 * 8 + 40, 0);
    gSprites[gTasks[taskId].tSprite].oam.paletteNum = 13;
    gTasks[taskId].tWindow = CreateWindowFromRect(gSpecialVar_0x8005, gSpecialVar_0x8006, 8, 8);
    gTasks[taskId].tState = 0;
    SetStandardWindowBorderStyle(gTasks[taskId].tWindow, TRUE);
    ScheduleBgCopyTilemapToVram(0);
    return TRUE;
}

bool8 CloseMuseumFossilPic(void)
{
    u8 taskId = FindTaskIdByFunc(Task_UpcMuseumFossil);

    if (taskId == TASK_NONE)
        return FALSE;
    gTasks[taskId].tState = 1;
    return TRUE;
}

#undef tState
#undef tWindow
#undef tSprite
"""


def museum(o, tree: Path, dry_run: bool = False) -> str | None:
    """The fossil pictures of the museum, by the hack's own art. (The expansion's specials for them do nothing.)"""
    f = Path(tree) / "src/script_menu.c"
    if not f.exists() or not o.symbols.get("sMuseumKabutopsSprTiles"):
        return None
    t = f.read_text()
    m = re.search(r"#define FOSSIL_PIC_PAL_NUM  13\n\nbool8 OpenMuseumFossilPic\(void\)\n\{\n    //.*?^\}\n\nbool8 CloseMuseumFossilPic\(void\)\n\{.*?^\}\n", t, re.M | re.S)
    if not m:
        return None
    if not dry_run:
        out = Path(tree) / "graphics/upc"
        out.mkdir(parents=True, exist_ok=True)
        for name in ("Kabutops", "Aerodactyl"):
            for part, ext, ours in (("Tiles", "4bpp", ""), ("Palette", "gbapal", "_pal")):
                (out / f"museum_{name.lower()}{ours}.bin").write_bytes(o.picture(f"sMuseum{name}Spr{part}", f"graphics/script_menu/{name.lower()}_fossil.{ext}"))
        t = t[:m.start()] + _MUSEUM + t[m.end():]
        if '"constants/species.h"' not in t:
            t = t.replace('#include "constants/songs.h"\n', '#include "constants/songs.h"\n#include "constants/species.h"\n', 1)
        f.write_text(t)
    return "the museum's fossil pictures are shown"


def apply(o, rom, tree: Path, dry_run: bool = False) -> list[str]:
    from .export_learnsets import _maps
    species, _, item = _maps(rom, Path(tree))
    trade_order(tree, dry_run)
    return [s for s in (pc_items(o, tree, item, dry_run), trades(o, tree, species, item, dry_run), museum(o, tree, dry_run), pictures(o, tree, dry_run)) if s]


def easy_chat(o, tree: Path, dry_run: bool = False) -> str | None:
    """The words of the easy chat (Trainer Tower, the questionnaire, letters) spelled as the hack spells them. The expansion puts them all in
    capitals, as its own table is; a hack that writes its names in small letters has changed the words too."""
    from .own_menus import _esc, decode
    d, c = Path(tree) / "src/data/easy_chat", Path(tree) / "src/easy_chat.c"
    if "sEasyChatGroups" not in o.symbols or not d.is_dir() or not c.exists():
        return None
    s = lambda rom, a: decode(rom[a:rom.find(b"\xff", a) + 1]) if 0 <= rom.find(b"\xff", a) - a < 30 else None
    old, new = {}, {}
    for rom, out, at in ((o.base, old, o.symbols["sEasyChatGroups"][0] - 0x8000000), (o.hack, new, o.follow(o.symbols["sEasyChatGroups"][0]))):
        for g in range(1, 21):
            words_, n = struct.unpack_from("<IH", rom, at + 8 * g)
            if g in (18, 19) or not 0x8000000 <= words_ < 0x8000000 + len(rom) or n > 200:
                continue
            for i in range(n):
                p = struct.unpack_from("<I", rom, words_ - 0x8000000 + 12 * i)[0] - 0x8000000
                if 0 <= p < len(rom) and (w := s(rom, p)):
                    out[g, i] = w
    small = sum(w != w.upper().replace("É", "é") for w in new.values())
    n, lower = 0, small * 2 > len(new)
    if small and not lower:      # a tool that put names in small letters all over the ROM caught some words in passing ("NIce", "PlayED"):
        return None              # the capitals are what the hack's author had there
    change: dict[str, set] = {}
    for k, w in new.items():
        if k in old and old[k] != w:
            change.setdefault(old[k], set()).add(w)
    change = {k.replace("’", "'"): v.pop() for k, v in change.items() if len(v) == 1}
    if not lower and not change:
        return None
    for f in d.glob("easy_chat_group_*.h"):
        t = f.read_text()

        def one(m):
            nonlocal n
            w = change.get(m[1].replace("’", "'"))
            n += w is not None
            return m[0] if w is None else f'.text = COMPOUND_STRING("{_esc(w)}")'
        u = re.sub(r'\.text = COMPOUND_STRING\("([^"]*)"\)', one, t)
        if u != t and not dry_run:
            f.write_text(u)
    if lower:
        t = c.read_text()
        u = t.replace("resultStr = StringCopyUppercase(dest, GetEasyChatWord(groupId, index));", "resultStr = StringCopy(dest, GetEasyChatWord(groupId, index));")
        if u != t and not dry_run:
            c.write_text(u)
    return f"easy chat: {n} words as the game spells them"


ADD_ICON, REMOVE_WINDOW = 0x08098758, 0x08003E3C      # FireRed's AddItemIconSprite and RemoveWindow
SPECIALS = 0x0815FD60

DESCRIBE = """static u8 ReformatItemDescription(enum Item item, u8 *dest)
{
    bool32 big = GetItemPocket(item) == POCKET_KEY_ITEMS || GetItemPocket(item) == POCKET_TM_HM;
    u8 *from, *to;

    StringCopy(dest, GetItemDescription(item));
    StripLineBreaks(dest);
    for (from = to = dest; *from != EOS; from++)        // a line that ended in a space
    {
        if (*from != CHAR_SPACE || (to != dest && to[-1] != CHAR_SPACE))
            *to++ = *from;
    }
    *to = EOS;
    BreakStringAutomatic(dest, big ? 222 : 195, 4, FONT_SMALL, HIDE_SCROLL_PROMPT);
    return CountLineBreaks(dest) + 1;
}
"""
BIG = """    // UPC: a key item or a TM turns up large in the middle of the screen, as in the hack
    if (iconSpriteId != MAX_SPRITES && (GetItemPocket(item) == POCKET_KEY_ITEMS || GetItemPocket(item) == POCKET_TM_HM))
    {
        static const union AffineAnimCmd sTurn[] =
        {
            AFFINEANIMCMD_FRAME(0, 0, 128, 1),
            AFFINEANIMCMD_FRAME(16, 16, -8, 16),
            AFFINEANIMCMD_FRAME(0, 0, -3, 8),
            AFFINEANIMCMD_FRAME(0, 0, 3, 16),
            AFFINEANIMCMD_FRAME(0, 0, -3, 16),
            AFFINEANIMCMD_FRAME(0, 0, 3, 16),
            AFFINEANIMCMD_FRAME(0, 0, -3, 8),
            AFFINEANIMCMD_END,
        };
        static const union AffineAnimCmd *const sTurns[] = {sTurn};

        gSprites[iconSpriteId].oam.affineMode = ST_OAM_AFFINE_DOUBLE;
        gSprites[iconSpriteId].oam.matrixNum = AllocOamMatrix();
        gSprites[iconSpriteId].affineAnims = sTurns;
        StartSpriteAffineAnim(&gSprites[iconSpriteId], 0);
        gSprites[iconSpriteId].x2 = 96 + 16;
        gSprites[iconSpriteId].y2 = 48 + 16;
        gSprites[iconSpriteId].oam.priority = 0;
    }
    else if (iconSpriteId != MAX_SPRITES)
"""


def _calls(rom: bytes, at: int, n: int) -> list[int]:
    out = []
    for i in range(at, min(at + n, len(rom) - 4), 2):
        x, y = struct.unpack_from("<HH", rom, i)
        if x >> 11 == 0x1E and y >> 11 == 0x1F:
            off = (x & 0x7FF) << 12 | (y & 0x7FF) << 1
            out.append(i + 4 + off - (1 << 23 if off & 1 << 22 else 0))
    return out


def picture_shown(rom: bytes) -> tuple[bool, bool]:
    """(an item found shows its picture, its description the first time), read from CFRU's specials 0xE4 and 0xE5."""
    def names(special: int, what: int, n: int) -> bool:
        p = struct.unpack_from("<I", rom, SPECIALS - 0x8000000 + 4 * special)[0]
        at = (p & ~1) - 0x8000000
        if not (p & 1 and 0x800000 <= at < len(rom) - 0x400):       # FireRed's own: an empty routine
            return False
        want = struct.pack("<I", what | 1)
        return any(0 <= f < len(rom) and want in rom[f:f + n] for f in _calls(rom, at, 0x18)[:1])
    shown = names(0xE4, ADD_ICON, 0x240)
    return shown, shown and names(0xE5, REMOVE_WINDOW, 0x100)


def pictures(o, tree: Path, dry_run: bool = False) -> str | None:
    """CFRU can show the picture of an item that is found or given, and its description the first time. The expansion can too, once
    switched on; the sizes and places are made the hack's."""
    shown, described = picture_shown(o.hack)
    cfg, f = Path(tree) / "include/config/overworld.h", Path(tree) / "src/overworld.c"
    if not shown or not cfg.exists() or not f.exists():
        return None
    t, c = f.read_text(), cfg.read_text()
    if BIG in t:
        return None
    a, b = t.find("static u8 ReformatItemDescription("), t.find("void ScriptShowItemDescription(")
    u = t[:a] + DESCRIBE + "\n" + t[b:] if 0 <= a < b else t
    changes = [("u8 dst[0x100];", "u8 dst[0x140];\n    u32 lines;"),
               ("    SetWindowTemplateFields(&template, 0, 1, 1, 28, 3, 15, 8);", "    lines = ReformatItemDescription(item, dst);\n"
                "    SetWindowTemplateFields(&template, 0, 1, 1, 28, lines == 1 ? 3 : lines == 2 ? 4 : 5, 15, 8);"),
               ("    if (ReformatItemDescription(item, dst) == 1)", "    if (lines == 1)"),
               ("sHeaderBoxWindowId, 0, dst, ITEM_ICON_X + 2, textY,", "sHeaderBoxWindowId, 0, dst, GetItemPocket(item) == POCKET_KEY_ITEMS || GetItemPocket(item) == POCKET_TM_HM ? 1 : ITEM_ICON_X + 2, textY,"),
               ("    if (iconSpriteId != MAX_SPRITES)\n    {\n        if (!firstTime)", BIG + "    {\n        if (!firstTime)")]
    for x, y in changes:
        if u.count(x) != 1:
            return None
        u = u.replace(x, y)
    if not described:         # the picture alone: every item counts as known
        u = u.replace("    if (GetSetItemObtained(item, FLAG_GET_ITEM_OBTAINED))\n", "    if (TRUE)\n", 1) \
             .replace("    if (!GetSetItemObtained(gSpecialVar_0x8006, FLAG_GET_ITEM_OBTAINED))\n", "    if (FALSE)\n", 1)
    on = "OW_ITEM_DESCRIPTIONS_FIRST_TIME" if described else "OW_ITEM_DESCRIPTIONS_ALWAYS"
    c2, n = re.subn(r"(#define OW_SHOW_ITEM_DESCRIPTIONS\s+)\w+", rf"\g<1>{on}", c)
    if not n:
        return None
    if not dry_run:
        f.write_text(u)
        cfg.write_text(c2)
    return "the picture of an item found" + (", with its description the first time" if described else "")
