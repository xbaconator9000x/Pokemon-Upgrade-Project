// Headless picture of an exported map: boot a new game, let the self-test hook (upc_selftest.c, built with a warp
// target) warp the player into the map, wait for the fade and the map to draw, then write a screenshot. The check is
// only that the picture is not blank (several distinct colours); the PNG is the evidence a person looks at.
// Usage: map_smoke ROM GMAIN CB2OVERWORLD GUPCSELFTEST SHOT_PNG
// Exit: 0 pass, 1 check failed, 2 usage/setup, 3 timeout
#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/gba/core.h>
#include <mgba-util/image.h>
#include <mgba-util/vfs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { KEY_A = 0, KEY_B, KEY_SELECT, KEY_START };
static struct mCore *core;
static int fails;
#define CHECK(name, cond) do { int ok_ = (cond) ? 1 : 0; printf("CHECK %-52s %s\n", name, ok_ ? "PASS" : "FAIL"); if (!ok_) fails++; } while (0)

static uint32_t crcTable[256];
static uint32_t crc32u(uint32_t c, const unsigned char *d, size_t n)
{
    if (!crcTable[1]) for (uint32_t i = 0; i < 256; i++) { uint32_t v = i; for (int k = 0; k < 8; k++) v = v & 1 ? 0xEDB88320u ^ (v >> 1) : v >> 1; crcTable[i] = v; }
    c = ~c;
    while (n--) c = crcTable[(c ^ *d++) & 0xFF] ^ (c >> 8);
    return ~c;
}
static void chunk(FILE *f, const char *type, const unsigned char *d, uint32_t n)
{
    unsigned char hdr[8] = { n >> 24, n >> 16, n >> 8, n, type[0], type[1], type[2], type[3] };
    fwrite(hdr, 1, 8, f);
    if (n) fwrite(d, 1, n, f);
    uint32_t c = crc32u(0, (unsigned char *)type, 4);
    c = crc32u(c, d, n);
    unsigned char t[4] = { c >> 24, c >> 16, c >> 8, c };
    fwrite(t, 1, 4, f);
}
static void writePng(const char *path, const mColor *px, unsigned w, unsigned h)
{
    size_t rawLen = (size_t)h * (1 + 3 * w);
    unsigned char *raw = malloc(rawLen);
    for (unsigned y = 0; y < h; y++) {
        unsigned char *r = raw + (size_t)y * (1 + 3 * w);
        *r++ = 0;
        for (unsigned x = 0; x < w; x++) {
            uint32_t c = px[y * w + x];
            if (sizeof(mColor) == 2) { *r++ = (c & 31) << 3; *r++ = ((c >> 5) & 31) << 3; *r++ = ((c >> 10) & 31) << 3; }
            else { *r++ = c & 0xFF; *r++ = (c >> 8) & 0xFF; *r++ = (c >> 16) & 0xFF; }
        }
    }
    size_t blocks = (rawLen + 65534) / 65535, zLen = 2 + rawLen + 5 * blocks + 4;
    unsigned char *z = malloc(zLen), *o = z;
    *o++ = 0x78; *o++ = 0x01;
    uint32_t a = 1, b = 0;
    for (size_t i = 0; i < rawLen; i++) { a = (a + raw[i]) % 65521; b = (b + a) % 65521; }
    for (size_t off = 0; off < rawLen; off += 65535) {
        size_t n = rawLen - off < 65535 ? rawLen - off : 65535;
        *o++ = off + n >= rawLen; *o++ = n; *o++ = n >> 8; *o++ = ~n; *o++ = (~n) >> 8;
        memcpy(o, raw + off, n); o += n;
    }
    uint32_t ad = (b << 16) | a;
    *o++ = ad >> 24; *o++ = ad >> 16; *o++ = ad >> 8; *o++ = ad;
    FILE *f = fopen(path, "wb");
    if (f) {
        fwrite("\x89PNG\r\n\x1a\n", 1, 8, f);
        unsigned char ih[13] = { w >> 24, w >> 16, w >> 8, w, h >> 24, h >> 16, h >> 8, h, 8, 2, 0, 0, 0 };
        chunk(f, "IHDR", ih, 13);
        chunk(f, "IDAT", z, o - z);
        chunk(f, "IEND", NULL, 0);
        fclose(f);
    }
    free(raw); free(z);
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc < 6) { puts("usage: map_smoke ROM GMAIN CB2OVERWORLD GUPCSELFTEST SHOT_PNG"); return 2; }
    unsigned gMain = strtoul(argv[2], 0, 0), cb2Overworld = strtoul(argv[3], 0, 0), st = strtoul(argv[4], 0, 0);
    core = GBACoreCreate();
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h;
    core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    remove("/tmp/map_smoke.sav");
    struct VFile *sav = VFileOpen("/tmp/map_smoke.sav", O_CREAT | O_RDWR | O_TRUNC);
    if (!sav || !core->loadSave(core, sav)) { puts("save open failed"); return 2; }
    core->reset(core);

    int f, reached = 0, warped = 0, shot = 0;
    for (f = 1; f <= 40000; f++) {
        uint32_t keys = 0;
        uint32_t cb2 = core->busRead32(core, gMain + 4);
        if (core->busRead32(core, st + 4) == 0) {            // until the hook warps: get through the new game intro
            int ph = f % 40;
            if (ph < 4) keys |= 1 << KEY_A;
            if (ph == 20) keys |= 1 << KEY_START;
            if (!reached && cb2 == cb2Overworld + 1) { reached = f; printf("overworld at frame %d\n", f); }
            if (reached) keys = 0;
        } else if (!warped) {
            warped = f;
            printf("warp requested at frame %d\n", f);
        } else if (f > warped + 600) {                         // fade out, load the map, fade in, settle
            shot = 1;
            break;
        }
        core->setKeys(core, keys);
        core->runFrame(core);
    }
    unsigned distinct = 0;
    if (shot) {
        mColor seen[64];
        for (unsigned i = 0; i < w * h; i++) {
            unsigned k;
            for (k = 0; k < distinct && seen[k] != buf[i]; k++) ;
            if (k == distinct && distinct < 64) seen[distinct++] = buf[i];
        }
        writePng(argv[5], buf, w, h);
        printf("INFO screenshot %s, %u distinct colours\n", argv[5], distinct);
    }
    CHECK("overworld reached in a new game", reached != 0);
    CHECK("hook requested the warp", warped != 0);
    CHECK("picture after the warp is not blank (>= 8 colours)", distinct >= 8);
    printf("RESULT %s\n", fails ? "FAIL" : "PASS");
    return fails ? 1 : (shot ? 0 : 3);
}
