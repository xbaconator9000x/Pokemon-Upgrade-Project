// Headless check of Battle Mode: start a new game, wait for the CLASSIC / MODERN screen, choose, and require the game to
// reach the overworld with the matching data tables active. Screenshots of the screen are the evidence a person looks at.
// Usage: battle_mode_smoke ROM GMAIN MENUCB CB2OVERWORLD GUPCCLASSIC ACTIVEPTR MODERN CLASSIC CHOICE(0|1) SHOTDIR
// Exit: 0 pass, 1 check failed, 2 usage/setup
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

static mColor *video;
static unsigned vw, vh;
static void run(int frames, uint32_t keys)
{
    for (int i = 0; i < frames; i++) { core->setKeys(core, keys); core->runFrame(core); }
}
static void tap(int key) { run(4, 1 << key); run(40, 0); }
static void shot(const char *dir, const char *what, int choice)
{
    char path[512];
    snprintf(path, sizeof path, "%s/%s_%s.png", dir, choice ? "modern" : "classic", what);
    writePng(path, video, vw, vh);
    printf("INFO screenshot %s\n", path);
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc < 11) { puts("usage: battle_mode_smoke ROM GMAIN MENUCB CB2OVERWORLD GUPCCLASSIC ACTIVEPTR MODERN CLASSIC CHOICE SHOTDIR"); return 2; }
    unsigned a[7];
    for (int i = 0; i < 7; i++) a[i] = strtoul(argv[2 + i], 0, 0);
    unsigned gMain = a[0], menu = a[1], overworld = a[2], flag = a[3], active = a[4], modern = a[5], classic = a[6];
    int choice = atoi(argv[9]);
    core = GBACoreCreate();
    core->init(core);
    mCoreInitConfig(core, NULL);
    core->baseVideoSize(core, &vw, &vh);
    video = calloc(vw * vh, sizeof(mColor));
    core->setVideoBuffer(core, video, vw);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    remove("/tmp/bm_smoke.sav");
    struct VFile *sav = VFileOpen("/tmp/bm_smoke.sav", O_CREAT | O_RDWR | O_TRUNC);
    if (!sav || !core->loadSave(core, sav)) { puts("save open failed"); return 2; }
    core->reset(core);

    int f, seen = 0, reached = 0;
    for (f = 0; f < 20000 && !seen; f++) {
        int ph = f % 40;
        run(1, ph < 4 ? 1 << KEY_A : (ph >= 20 && ph < 24) ? 1 << KEY_START : 0);
        seen = core->busRead32(core, gMain + 4) == menu + 1;
    }
    CHECK("Battle Mode screen shown for a new game", seen);
    if (seen) {
        run(90, 0);
        shot(argv[10], "1_screen", choice);
        CHECK("screen waits for the player", core->busRead32(core, gMain + 4) == menu + 1);
        if (choice) tap(7); // down
        shot(argv[10], "2_cursor", choice);
        tap(KEY_A);
        shot(argv[10], "3_confirm", choice);
        // two pages about the choice, then YES or NO with the cursor on YES: A each time, once the text has stopped
        for (int k = 0; k < 6 && core->busRead32(core, gMain + 4) == menu + 1; k++) {
            run(400, 0);
            if (core->busRead32(core, gMain + 4) == menu + 1)
                tap(KEY_A);
        }
        for (f = 0; f < 20000 && !reached; f++) {
            run(1, f % 40 < 4 ? 1 << KEY_B : 0);
            reached = core->busRead32(core, gMain + 4) == overworld + 1;
        }
        run(300, 0);
        shot(argv[10], "4_game", choice);
    }
    unsigned c = core->busRead8(core, flag), p = core->busRead32(core, active);
    printf("INFO gUpcClassic=%u active=%08x modern=%08x classic=%08x\n", c, p, modern, classic);
    CHECK("overworld reached", reached);
    CHECK("mode matches the choice", c == (choice ? 0 : 1));
    CHECK("move table matches the choice", p == (choice ? modern : classic));
    printf("RESULT %s\n", fails ? "FAIL" : "PASS");
    return fails ? 1 : 0;
}
