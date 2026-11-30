// Headless check that an exported script runs: boot a new game, wait for the self-test hook (upc_selftest.c) to start the
// exported sign/NPC script, expect its message in gStringVar4 (byte for byte as the ROM has it), close it with A and
// expect the script to finish. Writes a screenshot of the open message box when a directory is given.
// Usage: npc_smoke ROM GMAIN CB2OVERWORLD GUPCSELFTEST GSTRINGVAR4 EXPECTED_HEX [SHOT_DIR]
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
    if (argc < 7) { puts("usage: npc_smoke ROM GMAIN CB2OVERWORLD GUPCSELFTEST GSTRINGVAR4 EXPECTED_HEX [SHOT_DIR]"); return 2; }
    unsigned gMain = strtoul(argv[2], 0, 0), cb2Overworld = strtoul(argv[3], 0, 0), st = strtoul(argv[4], 0, 0), strVar = strtoul(argv[5], 0, 0);
    size_t n = strlen(argv[6]) / 2;
    unsigned char *want = malloc(n);
    for (size_t i = 0; i < n; i++) { char h[3] = { argv[6][2 * i], argv[6][2 * i + 1], 0 }; want[i] = strtoul(h, 0, 16); }
    core = GBACoreCreate();
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h;
    core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    remove("/tmp/npc_smoke.sav");
    struct VFile *sav = VFileOpen("/tmp/npc_smoke.sav", O_CREAT | O_RDWR | O_TRUNC);
    if (!sav || !core->loadSave(core, sav)) { puts("save open failed"); return 2; }
    core->reset(core);

    int f, reached = 0, matched = 0, shown = 0;
    for (f = 1; f <= 40000; f++) {
        uint32_t keys = 0;
        uint32_t cb2 = core->busRead32(core, gMain + 4);
        if (core->busRead32(core, st + 4) == 0) {            // until the hook starts the script: get through the new game intro
            int ph = f % 40;
            if (ph < 4) keys |= 1 << KEY_A;
            if (ph == 20) keys |= 1 << KEY_START;
            if (!reached && cb2 == cb2Overworld + 1) { reached = f; printf("overworld at frame %d\n", f); }
            if (reached && ph == 20) keys &= ~(1 << KEY_START); // no menu once in the overworld
            if (reached) keys = 0;
        } else if (!matched) {
            unsigned char got[512];
            for (size_t i = 0; i < n && i < sizeof got; i++) got[i] = core->busRead8(core, strVar + i);
            if (memcmp(got, want, n < sizeof got ? n : sizeof got) == 0) {
                matched = f; printf("message in gStringVar4 at frame %d\n", f);
            }
        } else {
            if (!shown && f > matched + 120) {                 // text has had time to print
                shown = 1;
                if (argc >= 8) { char p[512]; snprintf(p, sizeof p, "%s/npc_message_box.png", argv[7]); writePng(p, buf, w, h); printf("INFO screenshot %s\n", p); }
            }
            if (shown && (f % 30) < 4) keys |= 1 << KEY_A;        // read through the message and close it
        }
        core->setKeys(core, keys);
        core->runFrame(core);
        if (f % 4000 == 0) printf("frame %d cb2=%08X idle=%u started=%u finished=%u\n", f, cb2, core->busRead32(core, st), core->busRead32(core, st + 4), core->busRead32(core, st + 8));
        if (core->busRead32(core, st + 8) == 1) break;
    }
    printf("hook: idleFrames=%u started=%u finished=%u frame=%d\n", core->busRead32(core, st), core->busRead32(core, st + 4), core->busRead32(core, st + 8), f);
    CHECK("overworld reached in a new game", reached != 0);
    CHECK("exported script started by the hook", core->busRead32(core, st + 4) == 1);
    CHECK("message box shows the exported text (bytes equal ROM)", matched != 0);
    CHECK("script finishes after the message is closed", core->busRead32(core, st + 8) == 1);
    printf("RESULT %s\n", fails ? "FAIL" : "PASS");
    return fails ? 1 : (f > 40000 ? 3 : 0);
}
