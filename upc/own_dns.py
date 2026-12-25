"""The colours of the day as the hack has them. The expansion tints morning, evening and night its own way (purple, quite dark); a hack that reads the
clock brought its own tint. Two are known, each read from the ROM:

- CFRU (Unbound, Radical Red): a colour and a strength for every ten minutes of the day, black left alone;
- the older public routine (Jessie and James, Ash Gray): five times of day and four tints, each of which halves some of red, green and blue."""
from __future__ import annotations

import struct
from pathlib import Path

# from "the time, as h << 16 | m << 8 | s" of that routine
_SIGN = bytes.fromhex("0cb52c4b05331878013319780133")
_SKIPS = "mapType != MAP_TYPE_NONE && mapType != MAP_TYPE_UNDERGROUND && mapType != MAP_TYPE_INDOOR && mapType != MAP_TYPE_SECRET_BASE"


def cfru(d: bytes) -> list[tuple[int, int]] | None:
    """[(strength of 16, colour)] for every ten minutes, or None. The table: 144 pairs that rise and fall a step at a time, nothing at midday."""
    midday = bytes(4 * 12)
    i = d.find(midday)
    while i >= 0:
        j = i + (-i & 3)
        for at in range(j - 4 * 71, j - 4 * 40, 4):
            if at < 0 or at + 576 > len(d) or not d[at + 2] or d[at + 3]:
                continue
            v = struct.unpack_from("<288H", d, at)
            col, amt = v[0::2], v[1::2]
            if max(amt) <= 16 and max(col) < 0x8000 and amt[143] and not any(amt[66:84]) and all(abs(amt[k] - amt[k - 1]) <= 2 for k in range(144)) \
                    and len(set(amt)) > 3 and all(c > 0x40 for c, a in zip(col, amt) if a):
                return list(zip(amt, col))
        e = i + len(midday)
        while e < len(d) and not d[e]:
            e += 1
        i = d.find(midday, e)
    return None


def classic(d: bytes) -> dict | None:
    """{"times": [five seconds of the day], "tints": [(red, green, blue) halved?] for phase 1 to 4} or None."""
    a = d.find(_SIGN)
    while a >= 0 and (a & 1):
        a = d.find(_SIGN, a + 1)
    if a < 0:
        return None
    times = []
    for t in struct.unpack_from("<5I", d, a + 0xCC):
        h, m, s = t >> 16, t >> 8 & 0xFF, t & 0xFF
        if h > 24 or m > 59 or s > 59:
            return None
        times.append(max(times + [h * 60 + m]))        # a time before the one it follows: that part of the day is left out
    tints = []
    for at in (0x13C, 0x186, 0x1D0, 0x21A):
        row = []
        for k, op in enumerate(struct.unpack_from("<3H", d, a + at)):
            shift = 0x0800 | 1 << 6 | (5 + k) << 3 | 5 + k         # lsrs rN, rN, #1
            if op not in (0, shift):
                return None
            row.append(op == shift)
        tints.append(tuple(row))
    return {"times": times, "tints": tints}


def _once(t: str, old: str, new: str) -> str:
    if t.count(old) != 1:
        raise ValueError("day and night colours: the expansion's source is not what this expects")
    return t.replace(old, new)


MIX = r"""    // the hack's own colours of the day (upc.own_dns)
    if (blend0->unused)
    {
        s32 coeff = blend0->coeff;
        s32 red = blend0->blendColor & 31, green = (blend0->blendColor >> 5) & 31, blue = (blend0->blendColor >> 10) & 31;
        u32 i;

        for (; palettes; palettes >>= 1, src += 16, dst += 16)
        {
            if (!(palettes & 1))
                continue;
            for (i = 0; i < 16; i++)
            {
                u32 color = src[i] & 0x7FFF;
                s32 r = color & 31, g = (color >> 5) & 31, b = color >> 10;

                if (blend0->unused == 1)
                {
                    if (color != RGB_BLACK)
                        color = RGB2(r + (((red - r) * coeff) >> 4), g + (((green - g) * coeff) >> 4), b + (((blue - b) * coeff) >> 4));
                }
                else if (coeff != 0)
                {
                    color = RGB2((r & 30) >> (coeff & 1), (g & 30) >> ((coeff >> 1) & 1), (b & 30) >> ((coeff >> 2) & 1));
                }
                dst[i] = color;
            }
        }
        return;
    }

"""


def apply(hack: bytes, tree: Path, dry_run: bool = False) -> str | None:
    f, p = Path(tree) / "src/overworld.c", Path(tree) / "src/palette.c"
    if not f.exists() or "sOwnTimeColors" in f.read_text():
        return None
    old = classic(hack)
    new = None if old else cfru(hack)
    if not old and not new:
        return None
    if new:
        table = "static const struct { u16 coeff; u16 color; } sOwnTimeColors[24 * 6] =\n{\n" + "\n".join(
            "    " + " ".join("{%d, 0x%04X}," % x for x in new[k:k + 6]) for k in range(0, 144, 6)) + "\n};\n\n"
        use = """        u32 own = (hours * 6 + minutes / 10) % ARRAY_COUNT(sOwnTimeColors);

        gTimeBlend.startBlend = (struct BlendSettings){.blendColor = sOwnTimeColors[own].color, .coeff = sOwnTimeColors[own].coeff, .unused = 1};
"""
    else:
        kinds = [sum(1 << k for k in range(3) if t[k]) | 8 for t in old["tints"]]      # 8: tinted at all (the lowest bit of each colour goes)
        a, b, c, d, e = old["times"]
        table = "// until when (minutes), and what is halved: 1 red, 2 green, 4 blue\nstatic const struct { u16 until; u16 halves; } sOwnTimeColors[] =\n{\n" + "\n".join(
            "    {%d, %d}," % x for x in ((a, kinds[3]), (b, kinds[0]), (c, 0), (d, kinds[1]), (e, kinds[2]), (24 * 60, kinds[3]))) + "\n};\n\n"
        use = """        u32 own = 0;

        while (own < ARRAY_COUNT(sOwnTimeColors) - 1 && hours * 60 + minutes >= sOwnTimeColors[own].until)
            own++;
        gTimeBlend.startBlend = (struct BlendSettings){.coeff = sOwnTimeColors[own].halves, .unused = 2};
"""
    t = f.read_text()
    t = _once(t, "void UpdateTimeOfDay(bool32 updateBlend)\n{", "// The hack's own colours of the day (made by upc.own_dns)\n" + table + "void UpdateTimeOfDay(bool32 updateBlend)\n{")
    i = t.index("void UpdateTimeOfDay(bool32 updateBlend)\n{")
    j = t.index("\n}\n", i)
    t = t[:j] + "\n    if (updateBlend)\n    {\n" + use + "        gTimeBlend.endBlend = gTimeBlend.startBlend;\n        gTimeBlend.weight = 256;\n    }" + t[j:]
    t = _once(t, """         && (mapType == MAP_TYPE_TOWN
          || mapType == MAP_TYPE_CITY
          || mapType == MAP_TYPE_ROUTE
          || mapType == MAP_TYPE_OCEAN_ROUTE));""", f"         && {_SKIPS});")
    q = p.read_text()
    q = _once(q, "    color0 = blend0->blendColor;\n    tint0 = blend0->isTint;\n", MIX + "    color0 = blend0->blendColor;\n    tint0 = blend0->isTint;\n")
    if not dry_run:
        f.write_text(t)
        p.write_text(q)
    return "day and night: the hack's own colours" + (" (morning from %d:%02d, day %d:%02d, evening %d:%02d and %d:%02d, night %d:%02d)" % tuple(x for v in old["times"] for x in divmod(v, 60)) if old else "")


def weather(tree: Path, dry_run: bool = False) -> str | None:
    """FireRed's snow, ash and sandstorm: the scene darkens while it snows, and ash and sand are as thick as they were drawn."""
    f = Path(tree) / "src/field_weather_effect.c"
    if not f.exists():
        return None
    t = u = f.read_text()
    i = u.find("void Snow_InitVars(void)\n{")
    if i >= 0:
        j = u.index("\n}\n", i)
        u = u[:i] + u[i:j].replace("targetColorMapIndex = 0;", "targetColorMapIndex = 3;") + u[j:]
    u = u.replace("Weather_SetTargetBlendCoeffs(10, 12, 1);", "Weather_SetTargetBlendCoeffs(16, 0, 1);").replace("Weather_SetTargetBlendCoeffs(16, 2, 0);", "Weather_SetTargetBlendCoeffs(16, 0, 0);")
    if u == t:
        return None
    if not dry_run:
        f.write_text(u)
    return "weather: snow, ash and sandstorm as FireRed shows them"
