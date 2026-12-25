"""Routines of a hack's own that upc/relink.py cannot carry instruction by instruction, because they reach into structures the
expansion lays out another way (a Pokemon's bytes, the weather, the save), read and written out in C.

Each is known by its address and a hash of its code, so it only ever stands in for the exact routine that was read. In the C text
`{C:9EC78B8}` is another of the hack's routines, carried as usual; `{D:9F0EF10}` is data of the hack's; `{G:21E}` is the port's number
for one of the hack's object graphics,
`{S:9E94066}` a script of the hack's (it is exported with the maps' scripts). Script variables hold the hack's numbers here, as they do for every carried routine.
"""

from __future__ import annotations

import hashlib
import struct

SIGNED = 48         # bytes of the routine that are hashed

ROUTINES: dict[int, tuple[str, str]] = {}


def signature(data: bytes, addr: int) -> str:
    o = addr & 0x1FFFFFE
    return hashlib.sha1(data[o:o + SIGNED]).hexdigest()[:12]


def find(data: bytes, addr: int) -> str | None:
    """The C body for the routine at `addr` of this ROM, if it is one of those written out here."""
    r = ROUTINES.get(addr & ~1)
    if not r or signature(data, addr) != r[0]:
        return None
    return r[1] if isinstance(r[1], str) else r[1](data).strip("\n") + "\n"


def _add(addr: int, sig: str, body) -> None:
    """`body` is the C text, or a function that makes it from the ROM's bytes."""
    ROUTINES[addr] = (sig, body.strip("\n") + "\n" if isinstance(body, str) else body)


_BOSS = """
static void {N}_Boss(u32 personality, const u8 *evFields, u32 evCount)
{
    // var 0x50DF is the difficulty; from Expert on the first enemy gets perfect values
    u32 value, i;

    if (VarGet(0x50DF) <= 1)
        return;
    value = 0x10001000;
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_PERSONALITY, &personality);
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_OT_ID, &value);
    value = 0x3FFFFFFF;
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_IVS, &value);
    for (i = 0; i < evCount; i++)
    {
        value = evFields[2 * i + 1];
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], evFields[2 * i], &value);
    }
    value = 2;          // the hidden ability
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_ABILITY_NUM, &value);
    if (VarGet(0x50DF) > 2)
    {
        value = 252;    // the hardest setting: every effort value full
        for (i = 0; i < NUM_STATS; i++)
            SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_HP_EV + i, &value);
    }
    CalculateMonStats(&gParties[B_TRAINER_OPPONENT_A][0]);
    HealPokemon(&gParties[B_TRAINER_OPPONENT_A][0]);
}
"""

# ---- Unbound 2.1.1.1 -----------------------------------------------------------------------------------------------------------
_add(0x9ECCC5C, "b10010596f68", _BOSS + """
u32 {N}(void)
{
    static const u8 sEvs[] = {MON_DATA_HP_EV, 252, MON_DATA_DEF_EV, 252, MON_DATA_SPATK_EV, 4};
    u32 item = UpcItem(200);

    if (VarGet(0x50DF) > 1)
        SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_HELD_ITEM, &item);
    {N}_Boss(0x76A3B9F1, sEvs, 3);
    return 0;
}
""")
_add(0x9ECC884, "ef83d63444d0", _BOSS + """
u32 {N}(void)
{
    static const u8 sEvs[] = {MON_DATA_HP_EV, 252, MON_DATA_ATK_EV, 4, MON_DATA_DEF_EV, 252};

    {N}_Boss(0x7190538E, sEvs, 3);
    return 0;
}
""")
_add(0x9EC7A0C, "78bf09a43b03", """
// the names the player and the rival have when none was given
u32 {N}(void)
{
    if (gSaveBlock2Ptr->playerName[0] == EOS || gSaveBlock2Ptr->playerName[0] == 0)
        StringCopy(gSaveBlock2Ptr->playerName, gSaveBlock2Ptr->playerGender == MALE ? {D:9F0EF10} : {D:9F0EF18});
    if (gSaveBlock1Ptr->rivalName[0] == EOS || gSaveBlock1Ptr->rivalName[0] == 0)
        StringCopy(gSaveBlock1Ptr->rivalName, {D:9F0EF1F});
    return 0;
}
""")
_add(0x9EC7888, "4315165c4afa", """
u32 {N}(void)
{
    DoNamingScreen(NAMING_SCREEN_RIVAL, gSaveBlock1Ptr->rivalName, 0, 0, 0, CB2_ReturnToFieldContinueScript);
    return 0;
}
""")
_add(0x9EB9264, "d718250eb998", """
u32 {N}(void)
{
    if (VarGet(0x5011) == 0)
    {
        StringCopy(gSaveBlock1Ptr->rivalName, {D:9F0EF1F});
        VarSet(0x5011, 1);
    }
    return 0;
}
""")
_add(0x9EC78F4, "661502d28062", """
// the difficulty picked at the start (VAR_RESULT)
u32 {N}(void)
{
    u32 pick = gSpecialVar_Result;

    if (pick == 2 || pick == 3)
    {
        {C:9EC62C4}();
        UpcFr_FlagSet(0x16E0);
        UpcFr_FlagSet(0x16EC);
        UpcFr_FlagSet(0x16EB);
        VarSet(0x50DF, pick);
        VarSet(0x50E6, pick - 1);
        if (pick == 3)
            gSaveBlock2Ptr->optionsBattleStyle = OPTIONS_BATTLE_STYLE_SET;
    }
    else
    {
        VarSet(0x50DF, pick == 1 ? 0 : 1);
    }
    {C:9EC78B8}();
    return 0;
}
""")
_WAIT = """
static void {N}_Task(u8 taskId)
{
    if (%s)
    {
        ScriptContext_Enable();
        DestroyTask(taskId);
    }
}

u32 {N}(void)
{
    CreateTask({N}_Task, 0xFF);
    return 0;
}
"""
_add(0x9ECC524, "99c9050b7a62", _WAIT % "gWeatherPtr->palProcessingState == WEATHER_PAL_STATE_IDLE")
_add(0x9ECC2D0, "b76c9225c938", _WAIT % "gWeatherPtr->targetColorMapIndex == 0")
_add(0x9EBAFB8, "0bd65edd50c9", """
u32 {N}(void)
{
    BeginNormalPaletteFade(PALETTES_ALL, 6, 0, 16, RGB_RED);
    gWeatherPtr->palProcessingState = WEATHER_PAL_STATE_SCREEN_FADING_OUT;
    return 0;
}
""")
_add(0x9EBAFE4, "0ae0daa43c9d", """
u32 {N}(void)
{
    gWeatherPtr->fadeDestColor = RGB_RED;
    BeginNormalPaletteFade(PALETTES_ALL, 2, 16, 0, RGB_RED);
    gWeatherPtr->palProcessingState = WEATHER_PAL_STATE_SCREEN_FADING_IN;
    gWeatherPtr->fadeInFirstFrame = TRUE;
    gWeatherPtr->fadeInTimer = 0;
    return 0;
}
""")
_add(0x9EC7DF4, "0bec70a53a62", """
// the ability the Pokemon would change to between its first and its hidden one (VAR_0x8005), and its species (VAR_0x8006)
u32 {N}(void)
{
    u32 species;

    gSpecialVar_0x8005 = gSpecialVar_0x8006 = 0;
    if (gSpecialVar_0x8004 >= PARTY_SIZE)
        return 0;
    species = GetMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004], MON_DATA_SPECIES);
    gSpecialVar_0x8006 = UpcFrSpecies(species);
    gSpecialVar_0x8005 = UpcFrAbility(GetAbilityBySpecies(species, GetMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004], MON_DATA_ABILITY_NUM) == 2 ? 0 : 2));
    return 0;
}
""")
_add(0x9EC7E64, "8f72efac7424", """
u32 {N}(void)
{
    if (gSpecialVar_0x8004 < PARTY_SIZE)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];
        u32 slot = GetMonData(mon, MON_DATA_ABILITY_NUM) == 2 ? GetMonData(mon, MON_DATA_PERSONALITY) & 1 : 2;

        SetMonData(mon, MON_DATA_ABILITY_NUM, &slot);
    }
    return 0;
}
""")
_add(0x9ECCF5C, "5c9b73fe9150", """
// draws the map again after its tint (gGlobalFieldTintMode) changed
u32 {N}(void)
{
    u32 i;

    if (gGlobalFieldTintMode == QL_TINT_NONE)
        InitObjectEventPalettes(1);
    else
    {
        for (i = 0; i < 15; i++)
        {
            if (gGlobalFieldTintMode == QL_TINT_GRAYSCALE)
                TintPalette_GrayScale(&gPlttBufferUnfaded[OBJ_PLTT_ID(i)], 16);
            else
                TintPalette_SepiaTone(&gPlttBufferUnfaded[OBJ_PLTT_ID(i)], 16);
        }
    }
    CopyMapTilesetsToVram(gMapHeader.mapLayout);
    LoadMapTilesetPalettes(gMapHeader.mapLayout);
    DrawWholeMapView();
    InitTilesetAnimations();
    return 0;
}
""")
_add(0x9ECB760, "188622906450", """
// takes the eggs that are waiting (var 0x507A) for as long as the party and the boxes have room
u32 {N}(void)
{
    s32 room = (s32){C:9ECB72C}() - CalculatePlayerPartyCount();
    s32 eggs = VarGet(0x507A);

    while (eggs != 0 && eggs + room != 0)
    {
        GiveEggFromDaycare();
        eggs--;
    }
    VarSet(0x507A, eggs);
    return 0;
}
""")
_add(0x9EC6014, "10c65299482f", """
// empties the Pokedex
u32 {N}(void)
{
    memset(gSaveBlock1Ptr->dexSeen, 0, sizeof(gSaveBlock1Ptr->dexSeen));
    memset(gSaveBlock1Ptr->dexCaught, 0, sizeof(gSaveBlock1Ptr->dexCaught));
    return 0;
}
""")
_add(0x9EC6058, "0a857a4193c4", """
// forgets the Pokedex entries from 809 on, but the first of them
u32 {N}(void)
{
    u32 i;

    for (i = 809; i < NATIONAL_DEX_COUNT && i / 8 < sizeof(gSaveBlock1Ptr->dexSeen); i++)
    {
        gSaveBlock1Ptr->dexSeen[i / 8] &= ~(1 << (i % 8));
        gSaveBlock1Ptr->dexCaught[i / 8] &= ~(1 << (i % 8));
    }
    return 0;
}
""")
_add(0x9EC815C, "021922564558", """
// the Pokemon in party place VAR_0x8004 is the gift of someone called Ash
u32 {N}(void)
{
    static const u32 sOtId = 0x021103FD;
    struct Pokemon *mon;
    u32 value;

    if (gSpecialVar_0x8004 >= PARTY_SIZE)
        return 0;
    mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];
    SetMonData(mon, MON_DATA_OT_NAME, {D:9F078C7});
    SetMonData(mon, MON_DATA_OT_ID, &sOtId);
    value = MALE;
    SetMonData(mon, MON_DATA_OT_GENDER, &value);
    value = METLOC_FATEFUL_ENCOUNTER;
    SetMonData(mon, MON_DATA_MET_LOCATION, &value);
    value = 3;
    SetMonData(mon, MON_DATA_MET_LEVEL, &value);
    value = BALL_POKE;
    SetMonData(mon, MON_DATA_POKEBALL, &value);
    CalculateMonStats(mon);
    StringCopy(gStringVar2, gNaturesInfo[GetNature(mon)].name);
    return 0;
}
""")
_add(0x9EB2758, "e9da60eb5b3a", """
// asks about a screen that is never open while a script runs
u32 {N}(void)
{
    gSpecialVar_Result = FALSE;
    return 0;
}
""")
_add(0x9ECA5B8, "848a5cefef50", """
u32 {N}(void)
{
    struct ObjectEvent *player = &gObjectEvents[gPlayerAvatar.objectEventId];

    player->currentMetatileBehavior = player->previousMetatileBehavior = MB_SAND;
    return 0;
}
""")
_add(0x9EC9854, "6031408ae550", """
// the objects that look like {G:21E} by where they stand, left to right: their local ids go to VAR_0x4004 to VAR_0x4006
u32 {N}(void)
{
    s16 x[3];
    u16 id[3];
    s32 i, j, n = 0;

    for (i = 0; i < OBJECT_EVENTS_COUNT && n < 3; i++)
    {
        if (gObjectEvents[i].active && gObjectEvents[i].graphicsId == {G:21E})
        {
            for (j = n++; j > 0 && x[j - 1] > gObjectEvents[i].currentCoords.x; j--)
            {
                x[j] = x[j - 1];
                id[j] = id[j - 1];
            }
            x[j] = gObjectEvents[i].currentCoords.x;
            id[j] = gObjectEvents[i].localId;
        }
    }
    for (i = 0; i < 3; i++)
        VarSet(0x4004 + i, i < n ? id[i] : 0xFFFF);
    return 0;
}
""")
_add(0x9EC7E9C, "4b7a934f3f1b", """
// is there no grass left on this map?
u32 {N}(void)
{
    s32 x, y;

    gSpecialVar_Result = TRUE;
    for (x = 0; x < gMapHeader.mapLayout->width; x++)
    {
        for (y = 0; y < gMapHeader.mapLayout->height; y++)
        {
            if (MetatileBehavior_IsPokeGrass(MapGridGetMetatileBehaviorAt(x + MAP_OFFSET, y + MAP_OFFSET)))
                return 0;
        }
    }
    gSpecialVar_Result = FALSE;
    return 0;
}
""")
_add(0x9EB7170, "782771df97cb", """
// sets the party to the level the Battle Tower plays at (vars 0x50C4 and 0x50C2)
u32 {N}(void)
{
    u32 style = VarGet(0x50C4) & 0xFF, level = 5, i, exp;

    if (style != 4 && style != 9)
    {
        level = 100;
        if (VarGet(0x403A) != 0 || (style != 6 && style != 0x10))
        {
            level = VarGet(0x50C2) & 0xFF;
            level = level > 99 ? 100 : level == 0 ? 1 : level;
        }
    }
    for (i = 0; i < PARTY_SIZE; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];
        u32 species = GetMonData(mon, MON_DATA_SPECIES);

        if (species == SPECIES_NONE)
            continue;
        exp = gExperienceTables[gSpeciesInfo[species].growthRate][level];
        SetMonData(mon, MON_DATA_EXP, &exp);
        CalculateMonStats(mon);
        HealPokemon(mon);
    }
    return 0;
}
""")
_add(0x9ECCFDC, "f638d239e064", """
// the colours turn from inverted back to normal
static void {N}_Task(u8 taskId)
{
    u32 i, left = 15 - gTasks[taskId].data[1];

    if (gTasks[taskId].data[1] > 15)
    {
        ScriptContext_Enable();
        DestroyTask(taskId);
        return;
    }
    for (i = 1; i < PLTT_BUFFER_SIZE; i++)
    {
        u32 c = gPlttBufferUnfaded[i], r = GET_R(c), g = GET_G(c), b = GET_B(c);

        r += (s32)(31 - 2 * r) * (s32)left / 15;
        g += (s32)(31 - 2 * g) * (s32)left / 15;
        b += (s32)(31 - 2 * b) * (s32)left / 15;
        gPlttBufferFaded[i] = RGB(r, g, b);
    }
    gTasks[taskId].data[1]++;
}

u32 {N}(void)
{
    CreateTask({N}_Task, 0xFF);
    return 0;
}
""")
_add(0x9ED91F4, "f36471cd0f59", """
// the five stars of the trainer card: champion, a Battle Tower streak of 100, two feats of the hack's own, a full Pokedex
u32 {N}(void)
{
    u32 i, j, n = UpcFr_FlagGet(0x82C) != 0;

    for (i = 0; i < ARRAY_COUNT(gSaveBlock2Ptr->frontier.towerWinStreaks); i++)
    {
        for (j = 0; j < ARRAY_COUNT(gSaveBlock2Ptr->frontier.towerWinStreaks[0]); j++)
        {
            if (gSaveBlock2Ptr->frontier.towerWinStreaks[i][j] >= 100)
            {
                n++;
                i = j = 0xFF;
                break;
            }
        }
    }
    n += ({C:9EB6398}() & 0xFF) != 0;
    n += ({C:9ED84B4}() & 0xFF) != 0;
    if (UpcFr_FlagGet(0x16E4) == 0 && GetNationalPokedexCount(FLAG_GET_CAUGHT) > 808)
        n++;
    gSpecialVar_Result = n > 4;
    return 0;
}
""")
_add(0x9EC992C, "62dbdae193b1", """
// a place to look and what is said about it, picked at random from the objects that look like {G:21E}
u32 {N}(void)
{
    u16 id[OBJECT_EVENTS_COUNT];
    u32 i, n = 0, pick = Random() % 100;

    for (i = 0; i < OBJECT_EVENTS_COUNT; i++)
    {
        if (gObjectEvents[i].active && gObjectEvents[i].graphicsId == {G:21E})
            id[n++] = gObjectEvents[i].localId;
    }
    VarSet(0x4001, pick < 50 ? (u16)((const s8 *){D:9FB5774})[0x46 + pick] : 0x68);
    if (n != 0)
        VarSet(0x4002, id[Random() % n]);
    StringCopy(gStringVar2, ((const u8 *const *){D:9FE67A4})[8 + (Random() & 3)]);
    return 0;
}
""")
_add(0x9EC94A0, "1064d26eca07", """
// sets where the gift says it was met, which FireRed's givemon never read
u32 {N}(void)
{
    return 0;
}
""")
_add(0x9ECD4E8, "12a74fe19364", """
// a flag for the battle that has just ended: nothing reads it afterwards
u32 {N}(void)
{
    return 0;
}
""")


def _missions(data: bytes) -> str:
    """The people who stand in for others, by the number in var 0x4080 + VAR_0x8004: `returnram` then runs the script picked here."""
    rows = [struct.unpack_from("<HxxI", data, 0x1FB3680 + 8 * i) for i in range(1, 0x1D)]
    cases = "".join(f"        {{{n}, {{S:{p:X}}}}},\n" for n, p in rows if p >> 24 == 9)
    return """
u32 {N}(void)
{
    static const struct { u32 id; const u8 *script; } sScripts[] =
    {
""" + cases + """    };
    u32 i, who = VarGet(0x4080 + (gSpecialVar_0x8004 & 0xFF));

    for (i = 0; i < ARRAY_COUNT(sScripts); i++)
    {
        if (sScripts[i].id == who)
            break;
    }
    if (i == ARRAY_COUNT(sScripts))
        return 0;
    if (i >= 6 && i <= 8)
    {
        // the three who battle: singles or doubles, the party's best level, and which kind of team
        VarSet(0x50C4, Random() & 1 ? 0 : 5);
        VarSet(0x50C2, {C:9ED1BB8}());
        VarSet(0x50C3, 0);
        VarSet(0x50C1, Random() & 1 ? 2 : 3);
        VarSet(0x4001, who);
        VarSet(0x403A, 0);
    }
    gRamScriptRetAddr = sScripts[i].script;
    return 0;
}
"""


_add(0x9EBB5C0, "5f7ca1099c03", _missions)


def _challengers(data: bytes) -> str:
    """The challengers of the day: a row each of who, the kind of team, and the script that `returnram` runs."""
    rows = [struct.unpack_from("<4BI", data, 0x1FB6A50 + 16 * i) for i in range(10)]
    return """
u32 {N}(void)
{
    static const struct { u32 style; const u8 *script; } sRows[] =
    {
""" + "".join(f"        {{{r[3]}, {{S:{r[4]:X}}}}},\n" for r in rows) + """    };
    u32 who = VarGet(0x5110 + gSaveBlock1Ptr->dynamicWarp.warpId) & 0xFF;

    UpcFr_FlagSet(0x2F0);
    UpcFr_FlagSet(0x16E5);
    VarSet(0x50C4, 2);
    VarSet(0x50C2, {C:9ED1BB8}());
    VarSet(0x50C3, 0);
    if (who < ARRAY_COUNT(sRows))
    {
        VarSet(0x50C1, sRows[who].style);
        gRamScriptRetAddr = sRows[who].script;
    }
    return 0;
}
"""


_add(0x9ED1C18, "f356d2cf87d7", _challengers)
_CROWD = """
// people in the stands: %d places, some of them filled, with faces whose colours the map has loaded already
u32 {N}(void)
{
    static const u16 sFaces[] = {/*FACES*/};
    static const struct { s16 x, y; u8 facing; } sPlaces[] = {/*PLACES*/};
    u32 i, j, chance = ({C:9EB92A0}() & 0xFF) ? 25 : 50;

    for (i = 0; i < ARRAY_COUNT(sPlaces); i++)
    {
        if (Random() %% 100 >= chance)
            continue;
        for (j = 0; j < 40; j++)
        {
            u32 face = sFaces[Random() %% ARRAY_COUNT(sFaces)];

            if (IndexOfSpritePaletteTag(GetObjectEventGraphicsInfo(face)->paletteTag) != 0xFF)
            {
                CreateVirtualObject(face, 100 + i, sPlaces[i].x, sPlaces[i].y, 0, sPlaces[i].facing);
                break;
            }
        }
    }
    return 0;
}
"""


def _crowd(at: int, count: int):
    def body(data: bytes) -> str:
        places = [struct.unpack_from("<hhB", data, at + 6 * i) for i in range(count)]
        faces = data[0x1FB2F2C:0x1FB2F2C + 0x59]
        return (_CROWD % count).replace("/*FACES*/", ", ".join(f"{{G:{g:X}}}" for g in faces)).replace(
            "/*PLACES*/", ", ".join(f"{{{x}, {y}, {f}}}" for x, y, f in places))
    return body


_add(0x9EB9460, "5092a8d7d416", _crowd(0x1FB304C, 26))
_add(0x9EB9434, "47980e216e66", _crowd(0x1FB2FA8, 15))
_add(0x805BE08, "7be01e3cd2b4", """
// DoPlayerAvatarTransition
u32 {N}(void)
{
    SetPlayerAvatarTransitionFlags(0);
    return 0;
}
""")
_add(0x804C1DC, "58d0e5f017b2", """
u32 {N}(void)
{
    ClearContinueGameWarpStatus();
    return 0;
}
""")
_add(0x9ECD010, "94c965f5f721", """
// gives two people their colours, which the port's objects have of their own
u32 {N}(void)
{
    return 0;
}
""")
_add(0x9EBBBC4, "b53d1da17b44", """
// the glow over this map, once its weather is up
static void {N}_Task(u8 taskId)
{
    s16 x = 16, y = 8;
    u32 sprite;

    if (gWeatherPtr->palProcessingState == WEATHER_PAL_STATE_SCREEN_FADING_OUT)
        return;
    SetSpritePosToOffsetMapCoords(&x, &y, 4, 4);
    UpcFr_LoadCompressedSheet((const void *){D:9FE666C});
    UpcFr_LoadCompressedPalette((const void *)({D:9FE666C} + 8));
    sprite = CreateSprite((const void *)({D:9FE666C} + 16), x, y, 0xFF);
    if (sprite < MAX_SPRITES)
        gSprites[sprite].coordOffsetEnabled = TRUE;
    DestroyTask(taskId);
}

u32 {N}(void)
{
    CreateTask({N}_Task, 0xFF);
    return 0;
}
""")
_add(0x9EB2D1C, "dc54b836ae1f", """
// an item's picture that pops out of the ground: only for the look of it
u32 {N}(void)
{
    return 0;
}
""")
_PICTURE = """
u32 {N}(void)
{
    u32 slot = %s;

    if (slot < PARTY_SIZE)
        ScriptMenu_ShowPokemonPic(GetMonData(&gParties[B_TRAINER_PLAYER][slot], MON_DATA_SPECIES), 10, 3);
    return 0;
}
"""
_add(0x9EB80FC, "582302c06d00", _PICTURE % "gPartiesCount[B_TRAINER_PLAYER] - 1")
_add(0x9EB811C, "03a36c854247", _PICTURE % "gSpecialVar_0x8004")
_add(0x9ECA878, "35a3ccc72544", """
u32 {N}(void)
{
    FieldInitRegionMap(CB2_ReturnToFieldContinueScript);
    return 0;
}
""")
_add(0x9EB47F4, "dd8223afad92", """
// notes float up around the player; the scene goes on without them
u32 {N}(void)
{
    gSpecialVar_Result = 0xFFFF;
    return 0;
}
""")
_add(0x9EB7224, "cb704e6d0eb2", """
// picks the party for the Battle Tower
void UpcFacilityChooseParty(void);

u32 {N}(void)
{
    UpcFacilityChooseParty();
    return 0;
}
""")
_add(0x9EB32EC, "dfd288749939", """
// a page of text on a black screen (the hack's opening words): the text is the one `loadword 0` named
static EWRAM_DATA u8 *sUpcPageTilemap = NULL;

static void {N}_VBlank(void)
{
    LoadOam();
    ProcessSpriteCopyRequests();
    TransferPlttBuffer();
}

static void {N}_Main(void)
{
    RunTasks();
    AnimateSprites();
    BuildOamBuffer();
    DoScheduledBgTilemapCopiesToVram();
    UpdatePaletteFade();
    if (gPaletteFade.active)
        return;
    if (gMain.state == 0)
    {
        if (JOY_NEW(A_BUTTON | B_BUTTON | START_BUTTON))
        {
            BeginNormalPaletteFade(PALETTES_ALL, 0, 0, 16, RGB_BLACK);
            gMain.state = 1;
        }
        return;
    }
    SetVBlankCallback(NULL);
    FreeAllWindowBuffers();
    Free(sUpcPageTilemap);
    sUpcPageTilemap = NULL;
    SetMainCallback2(CB2_ReturnToFieldContinueScript);
}

static void {N}_Open(void)
{
    static const struct BgTemplate sBg = {.bg = 0, .charBaseIndex = 2, .mapBaseIndex = 31, .priority = 0};
    static const struct WindowTemplate sWindows[] = {{.bg = 0, .tilemapLeft = 0, .tilemapTop = 2, .width = 30, .height = 18, .paletteNum = 15, .baseBlock = 1}, DUMMY_WIN_TEMPLATE};
    static const u8 sColors[] = {TEXT_COLOR_TRANSPARENT, TEXT_COLOR_WHITE, TEXT_COLOR_TRANSPARENT};
    u32 i;

    SetVBlankCallback(NULL);
    SetGpuReg(REG_OFFSET_DISPCNT, 0);
    DmaFill16(3, 0, VRAM, VRAM_SIZE);
    DmaFill32(3, 0, OAM, OAM_SIZE);
    DmaFill16(3, 0, PLTT, PLTT_SIZE);
    ResetPaletteFade();
    ResetTasks();
    ResetSpriteData();
    FreeAllSpritePalettes();
    ScanlineEffect_Stop();
    ResetBgsAndClearDma3BusyFlags(0);
    InitBgsFromTemplates(0, &sBg, 1);
    sUpcPageTilemap = AllocZeroed(BG_SCREEN_SIZE);
    SetBgTilemapBuffer(0, sUpcPageTilemap);
    InitWindows(sWindows);
    DeactivateAllTextPrinters();
    for (i = 0; i < PLTT_BUFFER_SIZE; i++)
        gPlttBufferUnfaded[i] = gPlttBufferFaded[i] = RGB_BLACK;
    LoadPalette(gStandardMenuPalette, BG_PLTT_ID(15), PLTT_SIZE_4BPP);
    FillWindowPixelBuffer(0, PIXEL_FILL(0));
    PutWindowTilemap(0);
    StringExpandPlaceholders(gStringVar4, (const u8 *)sGlobalScriptContext.data[0]);
    for (i = 0; gStringVar4[i] != EOS; i++)
    {
        if (gStringVar4[i] == CHAR_PROMPT_CLEAR || gStringVar4[i] == CHAR_PROMPT_SCROLL)
            gStringVar4[i] = CHAR_NEWLINE;
    }
    AddTextPrinterParameterized4(0, FONT_NORMAL, DISPLAY_WIDTH / 2 - GetStringWidth(FONT_NORMAL, gStringVar4, 0) / 2, 4, 0, (u8)-2, sColors, TEXT_SKIP_DRAW, gStringVar4) /* in the middle, lines 14 apart, as the hack has it */;
    CopyWindowToVram(0, COPYWIN_FULL);
    CopyBgTilemapBufferToVram(0);
    SetGpuReg(REG_OFFSET_DISPCNT, DISPCNT_OBJ_1D_MAP | DISPCNT_OBJ_ON);
    ShowBg(0);
    BeginNormalPaletteFade(PALETTES_ALL, 0, 16, 0, RGB_BLACK);
    gMain.state = 0;
    SetVBlankCallback({N}_VBlank);
    SetMainCallback2({N}_Main);
}

static void {N}_Task(u8 taskId)
{
    if (!gPaletteFade.active)
    {
        CleanupOverworldWindowsAndTilemaps();
        SetMainCallback2({N}_Open);
        DestroyTask(taskId);
    }
}

u32 {N}(void)
{
    FadeScreen(FADE_TO_BLACK, 0);
    CreateTask({N}_Task, 0);
    return 0;
}
""")
_add(0x9EBE2C0, "b1916f2e67d2", """
// the two pictures to choose from; the choice itself is a menu here
u32 {N}(void)
{
    VarSet(0x4001, 0xFFFF);
    VarSet(0x4002, 0xFFFF);
    return 0;
}
""")
_add(0x9EBE318, "de05c055d45b", """
u32 {N}(void)
{
    return 0;
}
""")


def _music(data: bytes) -> str:
    """Keeps the map's music from starting: flag 0x905 for no music at all, else when what var 0x506E names has its own."""
    rows = [struct.unpack_from("<4xH2x", data, 0x1FB3CC4 + 8 * i)[0] for i in range(96)]
    return """
extern bool8 gDisableMusic;

u32 {N}(void)
{
    static const u8 sHasOwn[] = {""" + ", ".join(str(int(r != 0)) for r in rows) + """};
    u32 which = VarGet(0x506E);

    if (UpcFr_FlagGet(0x905))
    {
        gDisableMusic = TRUE;
        FlagSet(FLAG_DONT_TRANSITION_MUSIC);
    }
    if (which != 0 && which < ARRAY_COUNT(sHasOwn) && sHasOwn[which])
        FlagSet(FLAG_DONT_TRANSITION_MUSIC);
    return 0;
}
"""


_add(0x9ED0FE8, "f57a527512de", _music)
_add(0x9EC7998, "e6ec375c4bdc", """
// fills the Pokedex up to 809
u32 {N}(void)
{
    u32 i;

    for (i = 1; i < 810; i++)
    {
        GetSetPokedexFlag(i, FLAG_SET_SEEN);
        GetSetPokedexFlag(i, FLAG_SET_CAUGHT);
    }
    return 0;
}
""")
_add(0x9EB9524, "171fff94a729", """
// keeps the party as it is before the Battle Tower changes its levels
u32 {N}(void)
{
    SavePlayerParty();
    return 0;
}
""")
_add(0x9EB955C, "fabbaf27ac71", """
u32 {N}(void)
{
    LoadPlayerParty();
    return 0;
}
""")


def _choice(*rows: tuple[int, int]):
    """The list for the menu that comes next: those of these whose flag is not set, then Cancel."""
    n = "".join(f"    if (!UpcFr_FlagGet({f:#x}))\n        gUpcMenuList[gUpcMenuCount++].text = {{D:{t:X}}};\n" for f, t in rows)
    return """
u32 {N}(void)
{
    gUpcMenuCount = 0;
""" + n + """    gUpcMenuList[gUpcMenuCount++].text = gText_Cancel2;
    return 0;
}
"""


_add(0x9EC9440, "27a0312e7b5d", _choice((0x1553, 0x9F63D68), (0x1554, 0x9F63D71), (0x1555, 0x9F63D7A)))
_add(0x9EC9568, "0d64d34295f8", _choice((0x1524, 0x9F6B88F), (0x1525, 0x9F6B899), (0x1526, 0x9F6B8A3)))
_add(0x9EC94E4, "c7712c96ab8a", _choice((0x1538, 0x9EFB946), (0x1539, 0x9EFB951), (0x153A, 0x9EFB95D)))
