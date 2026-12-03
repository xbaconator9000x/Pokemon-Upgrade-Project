#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/gba/core.h>
#include <mgba/gba/interface.h>
#include <mgba-util/image.h>
#include <mgba-util/vfs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>




// Minimal PNG writer (stored deflate blocks, no zlib dependency). mColor is 0xXXBBGGRR.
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
static mColor *videoBuf;
static unsigned videoW, videoH;
static void shot(const char *dir, const char *name)
{
    char path[512];
    snprintf(path, sizeof path, "%s/%s.png", dir, name);
    writePng(path, videoBuf, videoW, videoH);
    printf("INFO screenshot %s\n", path);
}
int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc < 3) return 2;
    struct mCore *core = GBACoreCreate();
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h;
    core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    videoBuf = buf; videoW = w; videoH = h;
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    remove("/tmp/boot.sav");
    struct VFile *sav = VFileOpen("/tmp/boot.sav", O_CREAT | O_RDWR | O_TRUNC);
    core->loadSave(core, sav);
    core->reset(core);
    int shotn = 0; int modern = atoi(argv[3]);
    for (int f = 0; f < 6500; f++) {
        int k = 0; int w = f % 1000;
        #define PRESS(t, key) if (f >= (t) && f < (t) + 4) k = (key);
        PRESS(2000, 1 << 3) PRESS(2200, 1) PRESS(2300, 1)
        if (modern) PRESS(2600, 1 << 7)
        PRESS(2800, 1) PRESS(3000, 1 << 6) PRESS(3200, 1)
        if (f >= 3500 && f % 100 < 4) k = 1;
        (void)w;
        core->setKeys(core, k);
        core->runFrame(core);
        if (f % 100 == 99 && f >= 2299 && f < 3600) { char n[32]; snprintf(n, sizeof n, "m%d_%02d", modern, shotn++); shot(argv[2], n); }
    }
    { FILE *o = fopen(argv[4], "wb"); for (uint32_t a = 0x02000000; a < 0x02040000; a++) fputc(core->busRead8(core, a), o); fclose(o);
      uint32_t sb1 = core->busRead32(core, 0x03005008); o = fopen(argv[5], "wb"); for (uint32_t i = 0; i < 0x4000; i++) fputc(core->busRead8(core, sb1 + i), o); fclose(o); printf("sb1=%08x\n", sb1); }
    puts("done");
    return 0;
}
