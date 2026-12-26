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
    u32 was = gSpecialVar_Result, i, j, chance = ({C:9EB92A0}() & 0xFF) ? 25 : 50;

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
    gSpecialVar_Result = was;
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
_PICTURE = """
u32 {N}(void)
{
    u32 slot = %s;

    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][slot];
    u32 task;

    if (slot >= PARTY_SIZE || !ScriptMenu_ShowPokemonPic(GetMonData(mon, MON_DATA_SPECIES), gSpecialVar_0x8000, gSpecialVar_0x8001))
        return 0;
    for (task = 0; task < NUM_TASKS && !(gTasks[task].isActive && gTasks[task].priority == 0x50 && gTasks[task].data[1] == GetMonData(mon, MON_DATA_SPECIES)); task++)
        ;
    if (task < NUM_TASKS && IsMonShiny(mon))       // the one the player has, not one of its kind
        LoadPalette(GetMonSpritePalFromSpeciesAndPersonality(GetMonData(mon, MON_DATA_SPECIES), TRUE, GetMonData(mon, MON_DATA_PERSONALITY)),
                    OBJ_PLTT_ID(gSprites[gTasks[task].data[2]].oam.paletteNum), PLTT_SIZE_4BPP);
    return 0;
}
"""
_add(0x9EB80FC, "582302c06d00", _PICTURE % "gPartiesCount[B_TRAINER_PLAYER] - 1")
_add(0x9EB811C, "03a36c854247", _PICTURE % "gSpecialVar_0x8004")
_add(0x9ECA878, "35a3ccc72544", """
u32 {N}(void)
{
    UpcFr_TownMap(0, CB2_ReturnToFieldContinueScript);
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


# ---- missions: the notice over the map, and how many are done
_NOTICE = """
extern void UpcMissions_Notice(u32) __attribute__((weak));

u32 {N}(void)
{
    if (UpcMissions_Notice != NULL)
        UpcMissions_Notice(%d);
    return 0;
}
"""
_add(0x9EB5988, "349e44a8ce04", _NOTICE % 0)
_add(0x9EB59A0, "ebad5c0b6c49", _NOTICE % 1)
_add(0x9EB59B8, "64659ad17566", _NOTICE % 2)
_add(0x9EC0FAC, "18ae8049ff22", """
extern u32 UpcMissions_Count(void) __attribute__((weak));

u32 {N}(void)
{
    VarSet(0x501A, UpcMissions_Count != NULL ? UpcMissions_Count() : 0);
    return 0;
}
""")

# ---- Pokemon with something of their own
_add(0x9EC8894, "760ec26043ad", """
// a strong wild Pokemon that belongs to the place: its species, its moves, and which ability it has
u32 {N}(void)
{
    const u8 *lists = {D:9FB54F4};
    const u16 *moves = (const u16 *)(lists + 14);
    u32 species = 0, i, slot, place = (u8)(UpcFr_MapSection() - 90);

    ZeroEnemyPartyMons();
    if (place <= 92)
    {
        species = T1_READ_16({D:9FB5B10:186} + 2 * place);
        moves = ((const u16 *const *){D:9FB599C:p372})[place];
    }
    else
    {
        species = 0x306;
    }
    CreateRandomMon(&gParties[B_TRAINER_OPPONENT_A][0], UpcSpecies(species), 50);
    slot = (const u8 *)moves == lists + 14 ? 0 : (const u8 *)moves == lists + 22 ? 1 : 2;
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_ABILITY_NUM, &slot);
    for (i = 0; i < MAX_MON_MOVES; i++)
    {
        if (moves[i] <= 0x39A)
            SetMonMoveSlot(&gParties[B_TRAINER_OPPONENT_A][0], UpcMove(moves[i]), i);
    }
    MonRestorePP(&gParties[B_TRAINER_OPPONENT_A][0]);
    return 0;
}
""")
_add(0x9EC8A20, "aac3e34223e7", """
// both wild Pokemon with their hidden ability
u32 {N}(void)
{
    u32 slot = 2;

    SetMonData(&gParties[B_TRAINER_OPPONENT_A][0], MON_DATA_ABILITY_NUM, &slot);
    SetMonData(&gParties[B_TRAINER_OPPONENT_A][1], MON_DATA_ABILITY_NUM, &slot);
    return 0;
}
""")
_add(0x9EB8174, "3003d7b52d38", """
// which species the last one of the party is
u32 {N}(void)
{
    if (gSpecialVar_Result != 0 && gSpecialVar_Result <= PARTY_SIZE)
        gSpecialVar_0x8004 = UpcFrSpecies(GetMonData(&gParties[B_TRAINER_PLAYER][gSpecialVar_Result - 1], MON_DATA_SPECIES));
    return 0;
}
""")
_add(0x9EBB854, "8014cb017b50", """
// the Egg just given gets its hidden ability and one of its Egg moves
u32 {N}(void)
{
    struct Pokemon *mon;
    const u16 *moves;
    u32 n, tries, slot = 2;

    if (gSpecialVar_Result == 0 || gSpecialVar_Result > PARTY_SIZE)
        return 0;
    mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_Result - 1];
    SetMonData(mon, MON_DATA_ABILITY_NUM, &slot);
    moves = GetSpeciesEggMoves(GetMonData(mon, MON_DATA_SPECIES));
    for (n = 0; moves[n] != MOVE_UNAVAILABLE; n++)
        ;
    for (tries = 0; n != 0 && tries < 100; tries++)
    {
        u32 move = moves[Random() % n];

        if (!MonKnowsMove(mon, move))
        {
            if (GiveMoveToMon(mon, move) == MON_HAS_MAX_MOVES)
                DeleteFirstMoveAndGiveMoveToMon(mon, move);
            break;
        }
    }
    return 0;
}
""")
_add(0x89C50B8, "646ac74a0f6b", """
// one of the battle facilities' Pokemon as a wild one (kind 1 to 3: a list of its own, else the long one)
u32 {N}(bool32 wild, u32 unused, u16 kind)
{
    static const struct { const u8 *list; u16 count; u8 level; } sKinds[] =
        {{{D:8A5B844:56448}, 2016, 50}, {{D:8A59950:7924}, 283, 50}, {{D:8A53750:18844}, 673, 5}, {{D:8A580EC:6244}, 223, 50}};
    static const u8 sIvs[] = {MON_DATA_HP_IV, MON_DATA_ATK_IV, MON_DATA_DEF_IV, MON_DATA_SPEED_IV, MON_DATA_SPATK_IV, MON_DATA_SPDEF_IV};
    static const u8 sEvs[] = {MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV};
    struct Pokemon *mon = &gParties[B_TRAINER_OPPONENT_A][0];
    const u8 *from;
    u32 i, species;
    u16 item;

    if (kind > 3)
        kind = 0;
    from = sKinds[kind].list + 28 * (Random() % sKinds[kind].count);
    species = UpcSpecies(T1_READ_16(from));
    CreateMon(mon, species, sKinds[kind].level, GetMonPersonality(species, MON_GENDER_RANDOM, from[2] % NUM_NATURES, RANDOM_UNOWN_LETTER), OTID_STRUCT_PLAYER_ID);
    for (i = 0; i < NUM_STATS; i++)
    {
        u8 iv = T1_READ_32(from + 4) >> (5 * i) & 31, ev = from[8 + i];

        SetMonData(mon, sIvs[i], &iv);
        SetMonData(mon, sEvs[i], &ev);
    }
    item = UpcItem(T1_READ_16(from + 14));
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
    for (i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, UpcMove(T1_READ_16(from + 16 + 2 * i)), i);
    CalculateMonStats(mon);
    MonRestorePP(mon);
    return 0;
}
""")

# ---- Cloud Burst: pictures over one another by how far away they are
_add(0x9ED178C, "db077cea46a0", """
u32 {N}(void)
{
    u32 i;

    if (gUpcFrSpriteOrder[0] == gUpcFrSpriteOrder[1])
    {
        for (i = 0; i < MAX_SPRITES; i++)
            gUpcFrSpriteOrder[i] = i;
    }
    for (i = 0; i < MAX_SPRITES; i++)
        gUpcFrSpritePriorities[i] = gSprites[i].subpriority | (gSprites[i].oam.priority << 8);
    {C:9ED01B4}();
    for (i = 0; i < MAX_SPRITES; i++)
        gSprites[gUpcFrSpriteOrder[i]].subpriority = i;
    BuildOamBuffer();
    return 0;
}
""")

# ---- small ones that look at the save or a map's people
_add(0x9EC6598, "ea6b7669a9ed", """
// the lamp in front of the player: where it stands and which picture its two halves get
u32 {N}(u32 picture)
{
    const u16 *pictures = (const u16 *){D:9FE67A4};
    s32 x = gSaveBlock1Ptr->pos.x, y = gSaveBlock1Ptr->pos.y;
    u32 row;

    switch ((u32)GetPlayerFacingDirection())
    {
    case DIR_NORTH:
        y -= 2;
        break;
    case DIR_WEST:
        y--;
        x--;
        break;
    case DIR_EAST:
        y--;
        x++;
        break;
    }
    row = {C:9EC655A}(x, y);
    gSpecialVar_0x8000 = x;
    gSpecialVar_0x8001 = y;
    gSpecialVar_0x8002 = pictures[5 * picture + row];
    gSpecialVar_0x8003 = row == 0;
    y++;
    row = {C:9EC655A}(x, y);
    gSpecialVar_0x8004 = x;
    gSpecialVar_0x8005 = y;
    gSpecialVar_0x8006 = pictures[5 * picture + row];
    return 0;
}
""")
_add(0x9EC8AE4, "164ce203894c", """
// whether the way ahead of an object is free, people who have gone from their place aside
u32 {N}(void)
{
    u32 i, id = GetObjectEventIdByLocalId(gSpecialVar_0x8000);
    s16 x, y;

    gSpecialVar_Result = FALSE;
    if (id >= OBJECT_EVENTS_COUNT || GetCollisionInDirection(&gObjectEvents[id], gObjectEvents[id].movementDirection) != COLLISION_NONE)
        return 0;
    x = gObjectEvents[id].currentCoords.x;
    y = gObjectEvents[id].currentCoords.y;
    MoveCoords(gObjectEvents[id].movementDirection, &x, &y);
    for (i = 0; i < gMapHeader.events->objectEventCount; i++)
    {
        const struct ObjectEventTemplate *template = &gSaveBlock1Ptr->objectEventTemplates[i];

        if (template->x + MAP_OFFSET == x && template->y + MAP_OFFSET == y && !FlagGet(template->flagId)
         && GetObjectEventIdByLocalIdAndMap(template->localId, gSaveBlock1Ptr->location.mapNum, gSaveBlock1Ptr->location.mapGroup) >= OBJECT_EVENTS_COUNT)
            return 0;
    }
    gSpecialVar_Result = TRUE;
    return 0;
}
""")
_add(0x9EC7BB0, "3f5b9b376554", """
// whether the two Pokemon of the title may be fused or freed: one that was traded counts only for who has caught none of their own
static bool32 {N}_Own(struct BoxPokemon *mon)
{
    u32 species = UpcFrSpecies(GetBoxMonData(mon, MON_DATA_SPECIES_OR_EGG));
    u8 name[PLAYER_NAME_LENGTH + 1];

    if (species != 0x33A && species != 0x345)
        return FALSE;
    GetBoxMonData(mon, MON_DATA_OT_NAME, name);
    return !IsOtherTrainer(GetBoxMonData(mon, MON_DATA_OT_ID), name);
}

u32 {N}(void)
{
    u32 i, j, species;
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];

    gSpecialVar_Result = FALSE;
    if (gSpecialVar_0x8004 >= PARTY_SIZE)
        return 0;
    species = UpcFrSpecies(GetMonData(mon, MON_DATA_SPECIES_OR_EGG));
    if (species != 0x33A && species != 0x345)
        return 0;
    if (IsTradedMon(mon))
    {
        if (gSpecialVar_0x8000 < 100)
            return 0;
        for (i = 0; i < PARTY_SIZE; i++)
        {
            if ({N}_Own(&gParties[B_TRAINER_PLAYER][i].box))
                return 0;
        }
        for (i = 0; i < DAYCARE_MON_COUNT; i++)
        {
            if ({N}_Own(&gSaveBlock1Ptr->daycare.mons[i].mon))
                return 0;
        }
        for (i = 0; i < TOTAL_BOXES_COUNT; i++)
        {
            for (j = 0; j < IN_BOX_COUNT; j++)
            {
                if ({N}_Own(&gPokemonStoragePtr->boxes[i][j]))
                    return 0;
            }
        }
    }
    gSpecialVar_Result = TRUE;
    return 0;
}
""")
_add(0x9EB7348, "8588e406588e", """
// the team kept in row 1 to 5 of the last box, as the party
u32 {N}(void)
{
    u32 i, n = 0, row = VarGet(0x4002) - 1;

    if (row > 4)
        return 0;
    ZeroPlayerPartyMons();
    for (i = 0; i < PARTY_SIZE; i++)
    {
        u32 species = GetBoxMonDataAt(TOTAL_BOXES_COUNT - 1, 6 * row + i, MON_DATA_SPECIES_OR_EGG);

        if (species != SPECIES_NONE && species != SPECIES_EGG)
        {
            BoxMonAtToMon(TOTAL_BOXES_COUNT - 1, 6 * row + i, &gParties[B_TRAINER_PLAYER][n]);
            CalculateMonStats(&gParties[B_TRAINER_PLAYER][n++]);
        }
    }
    CalculatePlayerPartyCount();
    return 0;
}
""")
_add(0x9ED91DC, "c19f0046a2e0", """
u32 {N}(void)
{
    gSpecialVar_Result = ({C:9ED84E8}() & 0xFF) >= 3;
    return 0;
}
""")
_add(0x8A00910, "5c8716d920b3", """
// standing at a door and looking north: the way through it is the next warp
u32 {N}(void)
{
    s16 x, y;
    u32 i;

    PlayerGetDestCoords(&x, &y);
    gSpecialVar_Result = 0;
    if (GetPlayerFacingDirection() != DIR_NORTH)
        return 0;
    for (i = 0; i < gMapHeader.events->warpCount; i++)
    {
        const struct WarpEvent *warp = &gMapHeader.events->warps[i];

        if (warp->x + MAP_OFFSET == x && warp->y + MAP_OFFSET == y)
        {
            StoreInitialPlayerAvatarState();
            SetWarpDestinationToMapWarp(warp->mapGroup, warp->mapNum, warp->warpId);
            gSpecialVar_Result = 1;
            break;
        }
    }
    return 0;
}
""")
_add(0x9EB2738, "4d901388ce83", """
// no search of the DexNav is going on while a script runs
u32 {N}(void)
{
    return FALSE;
}
""")
ROUTINES[0x9ED84E8] = ("7d391dff0357", ROUTINES[0x9ED91F4][1].replace("    gSpecialVar_Result = n > 4;\n    return 0;", "    return n;"))
_add(0x9EC71C8, "e2e8e6d64b9b", """
// over a hole the player falls through, unless riding fast
u32 {N}(u8 taskId)
{
    s16 x, y;

    PlayerGetDestCoords(&x, &y);
    if ((MetatileBehavior_IsMtPyreHole(MapGridGetMetatileBehaviorAt(x, y)) || MetatileBehavior_IsCrackedFloorHole(MapGridGetMetatileBehaviorAt(x, y))) && GetPlayerSpeed() <= 3)
    {
        VarSet(0x4030, 0);
        DestroyTask(taskId);
    }
    return 0;
}
""")

# ---- Radical Red
_add(0x8805168, "7f25573acbd9", """
// leaving the EV and IV screen
u32 {N}(u8 taskId)
{
    u8 **screen = (u8 **)&{R:3007490};

    if (gPaletteFade.active)
        return 0;
    {C:88050C4}((*screen)[4]);
    FreeAllWindowBuffers();
    DestroyTask(taskId);
    SetMainCallback2(CB2_ReturnToField);
    Free(*screen);
    *screen = NULL;
    return 0;
}
""")
_add(0x90B6004, "90de52225eed", """
// what the Ability Patch would do to the Pokemon chosen: nothing, or the name of the ability it gets
u32 {N}(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];
    u32 species = GetMonData(mon, MON_DATA_SPECIES), hidden = GetAbilityBySpecies(species, 2);
    u32 now = GetMonData(mon, MON_DATA_ABILITY_NUM), next = now == 2 ? GetMonData(mon, MON_DATA_PERSONALITY) & 1 : 2;

    gSpecialVar_Result = hidden != ABILITY_NONE && GetAbilityBySpecies(species, next) != GetAbilityBySpecies(species, now);
    if (gSpecialVar_Result)
    {
        GetMonNickname(mon, gStringVar1);
        StringCopy(gStringVar2, gAbilitiesInfo[GetAbilityBySpecies(species, next)].name);
    }
    return 0;
}
""")
_add(0x90B5F8C, "19418593cafd", """
// and the patch itself
u32 {N}(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][gSpecialVar_0x8004];
    u32 next = GetMonData(mon, MON_DATA_ABILITY_NUM) == 2 ? GetMonData(mon, MON_DATA_PERSONALITY) & 1 : 2;

    gSpecialVar_Result = GetAbilityBySpecies(GetMonData(mon, MON_DATA_SPECIES), 2) != ABILITY_NONE;
    if (gSpecialVar_Result)
        SetMonData(mon, MON_DATA_ABILITY_NUM, &next);
    return 0;
}
""")
_add(0x90BB2A0, "2a8a9b1ccfa5", """
// whether the cartridge holds a Hall of Fame: the game was finished once
u32 {N}(void)
{
    extern struct HallofFameTeam *gHoFSaveBuffer;

    gSpecialVar_Result = FALSE;
    gHoFSaveBuffer = AllocZeroed(SECTOR_SIZE * 2);
    if (gHoFSaveBuffer != NULL)
    {
        gSpecialVar_Result = LoadGameSave(SAVE_HALL_OF_FAME) == SAVE_STATUS_OK;
        Free(gHoFSaveBuffer);
        gHoFSaveBuffer = NULL;
    }
    return 0;
}
""")
_add(0x90B0938, "0389f657d598", """
// sound in stereo
u32 {N}(void)
{
    gSaveBlock2Ptr->optionsSound = OPTIONS_SOUND_STEREO;
    return 0;
}
""")
_TEAM = """
static void {N}_Mon(struct Pokemon *mon, const u8 *from)
{
    static const u8 sIvs[] = {MON_DATA_HP_IV, MON_DATA_ATK_IV, MON_DATA_DEF_IV, MON_DATA_SPEED_IV, MON_DATA_SPATK_IV, MON_DATA_SPDEF_IV};
    static const u8 sEvs[] = {MON_DATA_HP_EV, MON_DATA_ATK_EV, MON_DATA_DEF_EV, MON_DATA_SPEED_EV, MON_DATA_SPATK_EV, MON_DATA_SPDEF_EV};
    u32 i, species = UpcSpecies(T1_READ_16(from)), level = from[26];
    u16 item = UpcItem(T1_READ_16(from + 14));

    if (level > MAX_LEVEL)          // 101 to 104: as high as the party's best, less one for each
        level = GetHighestLevelInPlayerParty() + 101 - level;
    CreateMon(mon, species, max(level, 1), GetMonPersonality(species, MON_GENDER_RANDOM, from[2] % NUM_NATURES, RANDOM_UNOWN_LETTER), OTID_STRUCT_PLAYER_ID);
    for (i = 0; i < NUM_STATS; i++)
    {
        u8 iv = T1_READ_32(from + 4) >> (5 * i) & 31, ev = from[8 + i];

        SetMonData(mon, sIvs[i], &iv);
        SetMonData(mon, sEvs[i], &ev);
    }
    SetMonData(mon, MON_DATA_HELD_ITEM, &item);
    for (i = 0; i < MAX_MON_MOVES; i++)
        SetMonMoveSlot(mon, UpcMove(T1_READ_16(from + 16 + 2 * i)), i);
    CalculateMonStats(mon);
    MonRestorePP(mon);
}
"""
for _a, _s, _team in ((0x9079288, "b0e45d01db54", "((const u8 *const *)({D:9124D00:p480} + 60 * (VarGet(0x5127) & 0xFF) + 156))[0]"),
                      (0x9079300, "eb8ae536ee71", "((const u8 *const *)({D:9124D00:p480} + 60 * (VarGet(0x5127) & 0xFF) + 36))[0]"),
                      (0x90790C8, "ffa3e1099033", "VarGet(0x512B) == 7 ? {D:912C908:168} : VarGet(0x512B) == 6 ? {D:912C860:168} : NULL")):
    _add(_a, _s, "// a team lent for the battles to come" + _TEAM + """
u32 {N}(void)
{
    const u8 *team = """ + _team + """;
    u32 i;

    for (i = 0; team != NULL && i < PARTY_SIZE; i++)
        {N}_Mon(&gParties[B_TRAINER_PLAYER][i], team + 28 * i);
    CalculatePlayerPartyCount();
    return 0;
}
""")
_add(0x909921C, "30a2c9ed77e4", """
// the first of the party that can come along
u32 {N}(void)
{
    u32 i;

    gSpecialVar_Result = FALSE;
    for (i = 0; i < gPartiesCount[B_TRAINER_PLAYER]; i++)
    {
        struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][i];

        if (GetMonData(mon, MON_DATA_HP) != 0 && !GetMonData(mon, MON_DATA_IS_EGG))
        {
            GetMonNickname(mon, gStringVar1);
            VarSet(0x5130, GetMonData(mon, MON_DATA_SPECIES));
            gSpecialVar_Result = TRUE;
            break;
        }
    }
    return 0;
}
""")
_add(0x90988E4, "2ebdeea75bef", """
// the Pokemon that walks along is kept up to date by the port itself
u32 {N}(void)
{
    return 0;
}
""")
_add(0x80C4EF8, "bcd9e32cd676", """
// the item that opens the map to fly from
u32 {N}(void)
{
    LockPlayerFieldControls();
    CleanupOverworldWindowsAndTilemaps();
    SetMainCallback2(CB2_OpenFlyMap);
    return 0;
}
""")

# ---- Unbound's Stat Scanner
_add(0x9ED275C, "b8a94964ea38", """
// what the Pokemon shown would become if it reached the level picked, fond of its Trainer
u32 {N}(void)
{
    struct Pokemon *mon = &gParties[B_TRAINER_PLAYER][{C:9ED235C}() & 0xFF];
    u8 level = GetMonData(mon, MON_DATA_LEVEL), friendship = GetMonData(mon, MON_DATA_FRIENDSHIP), full = 255;
    u32 species;

    SetMonData(mon, MON_DATA_LEVEL, *(u8 **)&{R:203E038} + 58);
    SetMonData(mon, MON_DATA_FRIENDSHIP, &full);
    species = GetEvolutionTargetSpecies(mon, EVO_MODE_NORMAL, ITEM_NONE, NULL, NULL, CHECK_EVO);
    SetMonData(mon, MON_DATA_LEVEL, &level);
    SetMonData(mon, MON_DATA_FRIENDSHIP, &friendship);
    return UpcFrSpecies(species);
}
""")
_add(0x9ED4E7C, "d603353965d2", """
// leaving it, back to the script it was opened from
u32 {N}(void)
{
    {C:9ED2658}();
    Free(*(void **)&{R:203E038});
    m4aMPlayVolumeControl(&gMPlayInfo_BGM, TRACKS_ALL, 0x100);
    SetMainCallback2(CB2_ReturnToFieldContinueScript);
    return 0;
}
""")
_add(0x9ED9154, "0c56d49360a3", """
// whether a star of the trainer card is still missing
u32 {N}(void)
{
    return ({C:9ED84E8}() & 0xFF) < 5;
}
""")

# a few instructions of a routine that work with addresses the port has elsewhere: where they begin -> (hash, where it goes on, the C for them)
PATCHES: dict[int, tuple] = {
    0x9ECFC7E: ("5ea8c7a82fbb", 0x9ECFC68, """
void {N}(void)
{
    u32 i;

    for (i = 0; i < 0x2000; i++)
        ((vu16 *)(BG_VRAM + 0xC000))[i] = T1_READ_16(gDecompressionBuffer + 2 * i);
}
"""),
    0x8805E4C: ("09559d423e69", 0x8805E54, """
// the steps the day care has counted, up to 255
u32 {N}(void)
{
    return gSaveBlock1Ptr->daycare.stepCounter & 0xFF;
}
""", 0x0003),        # movs r3, r0
}


def patch(data: bytes, o: int) -> tuple[int, str, int] | None:
    """(offset where the routine goes on, C) for the instructions at offset o, if they are ones to replace."""
    p = PATCHES.get(0x08000000 + o)
    return (p[1] & 0x1FFFFFF, p[2], p[3] if len(p) > 3 else 0) if p and signature(data, o) == p[0] else None

# the public engine keeps box Pokemon in a shorter form; its routines for them are the port's own here
_add(0x8A04B5C, "4bcc9c1d5f6a", """
u32 {N}(u8 box, u8 slot, s32 field, const u8 *data)
{
    UpcFr_SetBoxMonDataAt(box, slot, field, data);
    return 0;
}
""")
# after a partner of the Battle Salon was asked which of their Pokemon to bring: a partner of the port's brings its own two
_add(0x89E861C, "7102c80ae1b6", """
u32 {N}(void)
{
    gSpecialVar_Result = TRUE;
    return 0;
}
""")

# tables of the hacks' own that nothing in the ROM gives the length of: address -> (the first 48 bytes, bytes)
LENGTHS = {0x8A7FBA3: ("cf696f736b52", 3 * 1294)}      # what each species is banned from
