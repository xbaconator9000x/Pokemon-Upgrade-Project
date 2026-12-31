/* Plays a game step by step from a saved state: the quick way to look at something.
   play ROM STATE_IN|- STATE_OUT|- "commands" [PICTURE_FOLDER]
     .60       wait 60 frames            a100    press A, then wait 100 frames (a b s=Start e=Select u d l r, L=L R=R)
     u16x5     the same five times       U80     hold Up for 80 frames (U D F=left G=right, B=hold B)
     !name     save the picture          ?addr   print the word at this address
     %5        five times a frame later: where the program is (PC and LR)
     =addr:hex  write these bytes there
     ^hex      run these script bytes (CTX, STATUS and LOCK in the environment: sGlobalScriptContext, sGlobalScriptContextStatus,
               sLockFieldControls)     @  back to STATE_IN
     SAV=file in the environment: the cartridge's save, read at the start and written back at the end */
#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/core/serialize.h>
#include <mgba/gba/core.h>
#include <mgba/internal/arm/arm.h>
#include <mgba-util/vfs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void quiet(struct mLogger *l, int c, enum mLogLevel v, const char *f, va_list a) { (void)l; (void)c; (void)v; (void)f; (void)a; }
static struct mLogger logger = { .log = quiet };
static struct mCore *core;
static mColor *buf;
static unsigned w, h;
static void run(int keys, int n) { while (n-- > 0) { core->setKeys(core, keys); core->runFrame(core); } }

int main(int argc, char **argv)
{
    if (argc < 5) return 2;
    mLogSetDefaultLogger(&logger);
    core = GBACoreCreate(); core->init(core); mCoreInitConfig(core, NULL);
    core->baseVideoSize(core, &w, &h); buf = calloc(w * h, sizeof *buf); core->setVideoBuffer(core, buf, w);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) return 2;
    core->rtc.override = RTC_FIXED; core->rtc.value = 1767225600000LL;
    core->loadSave(core, getenv("SAV") ? VFileOpen(getenv("SAV"), O_CREAT | O_RDWR) : VFileMemChunk(NULL, 0)); core->reset(core);
    if (strcmp(argv[2], "-")) {
        struct VFile *s = VFileOpen(argv[2], O_RDONLY);
        if (!s || !mCoreLoadStateNamed(core, s, SAVESTATE_ALL)) return 3;
        s->close(s);
    }
    for (char *t = strtok(argv[4], " \n"); t; t = strtok(NULL, " \n")) {
        if (*t == '!') {
            char p[600]; snprintf(p, sizeof p, "%s/%s.ppm", argc > 5 ? argv[5] : ".", t + 1); FILE *o = fopen(p, "wb"); if (!o) return 4;
            fprintf(o, "P6\n%u %u\n255\n", w, h);
            for (unsigned x = 0; x < w * h; x++) { fputc(buf[x] & 0xFF, o); fputc((buf[x] >> 8) & 0xFF, o); fputc((buf[x] >> 16) & 0xFF, o); }
            fclose(o); continue;
        }
        if (*t == '?') { unsigned a = strtoul(t + 1, NULL, 16); printf("%08x: %08x\n", a, core->busRead32(core, a)); continue; }
        if (*t == '%') { struct ARMCore *cpu = core->cpu; for (int n = atoi(t + 1); n > 0; n--) { run(0, 1); printf("PC %08x LR %08x SP %08x\n", cpu->gprs[15], cpu->gprs[14], cpu->gprs[13]); } continue; }
        if (*t == '=') { char *x; unsigned at = strtoul(t + 1, &x, 16), v; for (x++; x[0] && x[1]; x += 2) { sscanf(x, "%2x", &v); core->busWrite8(core, at++, v); } continue; }
        if (*t == '@') { struct VFile *s = VFileOpen(argv[2], O_RDONLY); mCoreLoadStateNamed(core, s, SAVESTATE_ALL); s->close(s); continue; }
        if (*t == '^') {
            unsigned at = 0x0203FE40, c = strtoul(getenv("CTX"), NULL, 16), v;
            for (char *x = t + 1; x[0] && x[1]; x += 2) { sscanf(x, "%2x", &v); core->busWrite8(core, at++, v); }
            core->busWrite8(core, c, 0); core->busWrite8(core, c + 1, 1); core->busWrite8(core, c + 2, 0);
            core->busWrite32(core, c + 4, 0); core->busWrite32(core, c + 8, 0x0203FE40);
            core->busWrite8(core, strtoul(getenv("STATUS"), NULL, 16), 0); core->busWrite8(core, strtoul(getenv("LOCK"), NULL, 16), 1); continue;
        }
        const char *names = "absedurlLR", *hold = "UDFGB"; char *x = strchr(t, 'x');
        static const int key[] = { 1, 2, 8, 4, 128, 64, 16, 32, 512, 256 }, held[] = { 64, 128, 32, 16, 2 };
        int n = atoi(t + 1), times = x ? atoi(x + 1) : 1; const char *k;
        while (times-- > 0) {
            if (*t == '.') run(0, n);
            else if ((k = strchr(hold, *t))) run(held[k - hold], n);
            else if ((k = strchr(names, *t))) { run(key[k - names], 4); run(0, n - 4); }
            else return 5;
        }
    }
    if (strcmp(argv[3], "-")) {
        struct VFile *s = VFileOpen(argv[3], O_CREAT | O_TRUNC | O_RDWR);
        mCoreSaveStateNamed(core, s, SAVESTATE_ALL); s->close(s);
    }
    core->unloadROM(core);
    return 0;
}
