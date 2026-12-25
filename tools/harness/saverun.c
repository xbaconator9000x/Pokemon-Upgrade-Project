/* Plays a game from its own save, or from none, and hands the save back: the way to check the save converter with a real save.
   saverun ROM SAVE_IN|- SAVE_OUT KEYS SHOTDIR
     KEYS  as runscripts: "K frame keys", "S frame name" (a picture), "E frame" (the end). RTC=milliseconds since 1970 stops the clock there. */
#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/gba/core.h>
#include <mgba-util/vfs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void quiet(struct mLogger *l, int c, enum mLogLevel v, const char *f, va_list a) { (void)l; (void)c; (void)v; (void)f; (void)a; }
static struct mLogger logger = { .log = quiet };

int main(int argc, char **argv)
{
    static int kf[8192], km[8192], sf[512]; static char sn[512][64]; int nk = 0, ns = 0, end = 1000, fr, mk; char t[8], n[64];
    if (argc < 6) return 2;
    mLogSetDefaultLogger(&logger);
    struct mCore *core = GBACoreCreate(); core->init(core); mCoreInitConfig(core, NULL);
    unsigned w, h; core->baseVideoSize(core, &w, &h); mColor *buf = calloc(w * h, sizeof *buf); core->setVideoBuffer(core, buf, w);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) return 2;
    if (getenv("RTC")) { core->rtc.override = RTC_FIXED; core->rtc.value = strtoll(getenv("RTC"), NULL, 10); }
    struct VFile *sav = VFileMemChunk(NULL, 0);
    if (strcmp(argv[2], "-")) {
        FILE *f = fopen(argv[2], "rb"); if (!f) return 2;
        static unsigned char b[1 << 18]; size_t k = fread(b, 1, sizeof b, f); fclose(f);
        sav = VFileMemChunk(b, k);
    }
    core->loadSave(core, sav); core->reset(core);
    FILE *f = fopen(argv[4], "r"); if (!f) return 2;
    while (fscanf(f, "%7s", t) == 1) {
        if (t[0] == 'K' && fscanf(f, "%d %d", &fr, &mk) == 2 && nk < 8192) { kf[nk] = fr; km[nk++] = mk; }
        else if (t[0] == 'S' && fscanf(f, "%d %63s", &fr, n) == 2 && ns < 512) { sf[ns] = fr; strcpy(sn[ns++], n); }
        else if (t[0] == 'E' && fscanf(f, "%d", &end) != 1) break;
    }
    fclose(f);
    for (int i = 0; i <= end; i++) {
        int k = 0; for (int j = 0; j < nk; j++) if (i >= kf[j] && i < kf[j] + 4) k |= km[j];
        core->setKeys(core, k); core->runFrame(core);
        for (int j = 0; j < ns; j++) if (sf[j] == i) {
            char p[600]; snprintf(p, sizeof p, "%s/%s.ppm", argv[5], sn[j]); FILE *o = fopen(p, "wb"); if (!o) continue;
            fprintf(o, "P6\n%u %u\n255\n", w, h);
            for (unsigned x = 0; x < w * h; x++) { fputc(buf[x] & 0xFF, o); fputc((buf[x] >> 8) & 0xFF, o); fputc((buf[x] >> 16) & 0xFF, o); }
            fclose(o);
        }
    }
    void *out = NULL; size_t sz = core->savedataClone(core, &out);
    f = fopen(argv[3], "wb"); if (!f) return 2;
    fwrite(out, 1, sz, f); fclose(f); printf("save %zu bytes\n", sz);
    return 0;
}
