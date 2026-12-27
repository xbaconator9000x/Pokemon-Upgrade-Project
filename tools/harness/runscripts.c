/* Runs field scripts inside a built port, one at a time, each from the same moment of the game, and says how each ended.
   runscripts ROM KEYS SYMS TESTS SHOTDIR
     KEYS   as boot16: takes a new game to where the player can walk
     SYMS   "name address" lines: sGlobalScriptContext, sGlobalScriptContextStatus, sLockFieldControls, gMain, CB2_Overworld
     TESTS  "name hexbytes [frames]" lines. A first test called SETUP runs once, and the others start from what it leaves.
   The bytes go to the end of EWRAM, which the port must leave free (IWRAM is no good: a map load takes the stack through it).
   A test script ends by writing 0x5A to MARK - see runscripts.py. */
#include <mgba/core/core.h>
#include <mgba/core/config.h>
#include <mgba/core/log.h>
#include <mgba/core/serialize.h>
#include <mgba/gba/core.h>
#include <mgba-util/image.h>
#include <mgba-util/vfs.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <mgba/internal/arm/arm.h>

static struct mCore *core; static mColor *buf; static unsigned w, h; static char *shots;
static uint32_t ctx, status_, lock_, gmain, overworld, SCRIPT = 0x0203FE40, MARK = 0x0203FE30;
static int fatal; static char why[256];

static void onlog(struct mLogger *l, int cat, enum mLogLevel lev, const char *fmt, va_list a)
{
    (void)l; (void)cat;
    if (lev & (mLOG_FATAL | mLOG_ERROR)) { if (!fatal) vsnprintf(why, sizeof why, fmt, a); fatal++; }
}
static struct mLogger logger = { .log = onlog };

/* TRACE=1 in the environment: step instruction by instruction, keep the deepest stack and the last jumps before a crash */
static uint32_t ringstop; static int stopped;
static int trace, watching; static uint32_t watch, seen; /* with TRACE, WATCH=address reports every change of a word */
static uint32_t low, lowpc, ring[512]; static int rp;
static void frame(void)
{
    if (!trace) { core->runFrame(core); return; }
    struct ARMCore *cpu = core->cpu; uint32_t f = core->frameCounter(core), last = 0;
    while (core->frameCounter(core) == f && !fatal) {
        uint32_t pc = cpu->gprs[15], sp = cpu->gprs[13];
        if (cpu->privilegeMode == MODE_SYSTEM && sp < low) { low = sp; lowpc = pc; }
        if (ringstop && pc - ringstop < 32) stopped = 1; /* RINGSTOP=address: keep the jumps that led to a routine (a crash screen) */
        if (pc - last > 8 && pc >= 0x08000000 && !stopped && pc != ring[(rp - 1) & 511]) ring[rp++ & 511] = pc;
        last = pc; core->step(core);
        if (watch) { uint32_t v = core->busRead32(core, watch); if (v != seen) { if (watching) { printf("  %08x: %08x -> %08x at pc %08x lr %08x, r0-r13", watch, seen, v, pc, cpu->gprs[14]); for (int i = 0; i < 14; i++) printf(" %x", cpu->gprs[i]); printf(", jumps:"); for (int i = 0; i < 512; i++) printf(" %x", ring[(rp + i) & 511]); puts(""); } seen = v; } watching = 1; }
    }
    if (fatal) { printf("  deepest stack %08x at pc %08x, jumps:", low, lowpc); for (int i = 0; i < 512; i++) printf(" %x", ring[(rp + i) & 511]); puts(""); }
}

static void shot(const char *n)
{
    char p[512]; snprintf(p, sizeof p, "%s/%s.ppm", shots, n);
    FILE *f = fopen(p, "wb"); if (!f) return;
    fprintf(f, "P6\n%u %u\n255\n", w, h);
    for (unsigned i = 0; i < w * h; i++) { fputc(buf[i] & 0xFF, f); fputc((buf[i] >> 8) & 0xFF, f); fputc((buf[i] >> 16) & 0xFF, f); }
    fclose(f);
}
static void inject(const char *hex)
{
    uint32_t a = SCRIPT;
    for (; hex[0] && hex[1]; hex += 2) { unsigned v; sscanf(hex, "%2x", &v); core->busWrite8(core, a++, v); }
    core->busWrite8(core, MARK, 0);
    core->busWrite8(core, ctx, 0); core->busWrite8(core, ctx + 1, 1); core->busWrite8(core, ctx + 2, 0);
    core->busWrite32(core, ctx + 4, 0); core->busWrite32(core, ctx + 8, SCRIPT);
    core->busWrite8(core, status_, 0); core->busWrite8(core, lock_, 1);
}
static uint32_t rd(uint32_t a) { return core->busRead32(core, a); }

/* TEXT=address: every text that comes to stand there while a test runs (FF ends it), as hex, on a line of its own after the test's */
static uint32_t textat; static uint8_t text[600], shown[600]; static int textn, still_;
static void texts(FILE *o, int fresh) {
    if (!textat) return;
    uint8_t now[600]; int n = 0;
    while (n < 599 && (now[n] = core->busRead8(core, textat + n)) != 0xFF) n++;
    now[n] = 0xFF;
    if (fresh) { memcpy(shown, now, sizeof shown); memcpy(text, now, sizeof text); textn = n; still_ = 0; return; }
    if (n != textn || memcmp(text, now, n)) { memcpy(text, now, n + 1); textn = n; still_ = 0; }
    else if (++still_ == 2 && n && (memcmp(shown, now, n + 1))) { memcpy(shown, now, n + 1); fprintf(o, " "); for (int i = 0; i < n; i++) fprintf(o, "%02x", now[i]); }
}

/* PEEK=address: eight words of memory (or PEEKN) after each map and each script */
static void peek(void) {
    if (!getenv("PEEK")) return;
    uint32_t a = strtoul(getenv("PEEK"), NULL, 16);
    printf("  %08x:", a); int n = getenv("PEEKN") ? atoi(getenv("PEEKN")) : 8;
    for (int i = 0; i < n; i++) printf(" %08x", rd(a + 4 * i)); puts("");
}

int main(int argc, char **argv)
{
    if (argc < 6) return 2;
    setvbuf(stdout, NULL, _IONBF, 0);
    mLogSetDefaultLogger(&logger);
    if (getenv("SCRATCH")) { MARK = strtoul(getenv("SCRATCH"), NULL, 16); SCRIPT = MARK + 16; }     /* SCRATCH=address: a game that needs the usual place itself */
    core = GBACoreCreate(); core->init(core); mCoreInitConfig(core, NULL);
    core->baseVideoSize(core, &w, &h); buf = calloc(w * h, sizeof *buf); core->setVideoBuffer(core, buf, w); shots = argv[5];
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) return 2;
    if (getenv("RTC")) { core->rtc.override = RTC_FIXED; core->rtc.value = strtoll(getenv("RTC"), NULL, 10); }     /* RTC=milliseconds since 1970: the cartridge clock stands still there */
    static unsigned char own[1 << 18]; size_t ownn = 0;                                                                /* SAVEIN=file: start from this save, not from none */
    if (getenv("SAVEIN")) { FILE *s = fopen(getenv("SAVEIN"), "rb"); if (!s) return 2; ownn = fread(own, 1, sizeof own, s); fclose(s); }
    core->loadSave(core, VFileMemChunk(ownn ? own : NULL, ownn)); core->reset(core);
    FILE *f = fopen(argv[3], "r"); char n[128]; unsigned v;
    while (fscanf(f, "%127s %x", n, &v) == 2) {
        if (!strcmp(n, "sGlobalScriptContext")) ctx = v; else if (!strcmp(n, "sGlobalScriptContextStatus")) status_ = v;
        else if (!strcmp(n, "sLockFieldControls")) lock_ = v; else if (!strcmp(n, "gMain")) gmain = v; else if (!strcmp(n, "CB2_Overworld")) overworld = v | 1;
    }
    fclose(f);
    static int kf[4096], km[4096]; int nk = 0, endf = 1000, fr, mk; char t[8];
    f = fopen(argv[2], "r");
    while (fscanf(f, "%7s", t) == 1) {
        if (t[0] == 'K' && fscanf(f, "%d %d", &fr, &mk) == 2) { kf[nk] = fr; km[nk++] = mk; }
        else if (t[0] == 'S') { if (fscanf(f, "%d %127s", &fr, n) != 2) break; }
        else if (t[0] == 'E' && fscanf(f, "%d", &endf) != 1) break;
    }
    fclose(f);
    for (int i = 0; i < endf; i++) {
        int k = 0;
        for (int j = 0; j < nk; j++) if (i >= kf[j] && i < kf[j] + 4) k |= km[j];
        core->setKeys(core, k); core->runFrame(core);
    }
    core->setKeys(core, 0); for (int i = 0; i < 60; i++) core->runFrame(core);
    if (rd(gmain + 4) != overworld) { printf("not in the field: callback %08x\n", rd(gmain + 4)); shot("start"); return 1; }
    size_t sz = core->stateSize(core); void *st = malloc(sz); core->saveState(core, st);
    const char *seq = getenv("SEQ");
    int film = getenv("FILM") ? atoi(getenv("FILM")) : 0;
    static char line[1 << 16], name[256], hex[1 << 15];
    void *base = malloc(sz); memcpy(base, st, sz);
    f = fopen(argv[4], "r");
    while (fgets(line, sizeof line, f)) {
        int frames = 300; char only = 0;                                      /* a last column A: press nothing but A */
        if (sscanf(line, "%255s %32767s %d %c", name, hex, &frames, &only) < 2) continue;
        fatal = 0; why[0] = 0; low = ~0u; trace = getenv("TRACE") != NULL; ringstop = getenv("RINGSTOP") ? strtoul(getenv("RINGSTOP"), NULL, 16) & ~3u : 0; stopped = 0; watch = getenv("WATCH") ? strtoul(getenv("WATCH"), NULL, 16) : 0; watching = 0;
        if (!strncmp(name, "SHOT:", 5)) {   /* just a picture of the place, with nothing pressed */
            core->loadState(core, base); inject(hex); core->setKeys(core, 0);
            for (int i = 0; i < frames && !fatal; i++) frame();
            shot(name + 5); peek(); printf("%s\t%s\tcb2=%08x\t%s\n", fatal ? "CRASH" : rd(gmain + 4) == overworld ? "shot" : "OTHER", name, rd(gmain + 4), why);
            continue;
        }
        if (!strncmp(name, "WARP:", 5)) {   /* the tests after this one start on that map */
            core->loadState(core, base); inject(hex);
            for (int i = 0; i < 700; i++) { core->setKeys(core, i > 200 && i % 24 < 3 ? 1 : i > 200 && i % 24 >= 12 && i % 24 < 15 ? 2 : 0); frame(); if (fatal) break; }
            core->setKeys(core, 0); for (int i = 0; i < 40 && !fatal; i++) core->runFrame(core);
            peek();
            if (trace) printf("  deepest stack %08x at pc %08x\n", low, lowpc);
            printf("%s\t%s\tcb2=%08x\tpc=%08x\t%s\n", fatal ? "CRASH" : rd(gmain + 4) == overworld ? "map" : "MAPSCREEN", name, rd(gmain + 4), ((struct ARMCore *)core->cpu)->gprs[15], why);
            if (fatal || rd(gmain + 4) != overworld) { shot(name + 5); core->loadState(core, base); }
            core->saveState(core, st); continue;
        }
        core->loadState(core, st);
        char *said = NULL; size_t saidn = 0; FILE *ts = NULL;
        if (getenv("TEXT")) { textat = strtoul(getenv("TEXT"), NULL, 16); ts = open_memstream(&said, &saidn); texts(ts, 1); }
        inject(hex);
        if (getenv("MARKRAM")) {     /* MARKRAM=from:to: every 64th byte of that memory gets its own address with A5 on top, to find in a save what is kept where */
            unsigned a, b; if (sscanf(getenv("MARKRAM"), "%x:%x", &a, &b) == 2) for (; a < b; a += 64) core->busWrite32(core, a, 0xA5000000 | (a & 0xFFFFFF));
        }
        int done = -1, i, screen = 0; uint32_t vb = 0; int still = 0;
        for (i = 0; i < frames; i++) {
            /* A now and then, and B now and then: texts, menus, and out of any screen */
            int k = i % 24 < 3 ? 1 : only != 'A' && only != 'P' && i % 24 >= 12 && i % 24 < 15 ? 2 : 0;
            if (only == 'P' && i % 24 < 3) { static const int seq[] = {0, 0, 1, 0, 0, 1, 0, 0, 8, 0, 0, 1, 0}; static int from; if (!screen) from = i / 24; int n = i / 24 - from - 6; k = !screen || n > 12 ? 1 : n >= 0 ? seq[n] : 0; }   /* P: fill the team screen that opens, otherwise A */
            if (seq) { k = 0; for (const char *q = seq; q; q = strchr(q, ' ')) { int at, key; while (*q == ' ') q++; if (sscanf(q, "%d:%d", &at, &key) == 2 && i >= at && i < at + 4) k = key; } }   /* SEQ="frame:keys ...": exactly these presses */
            core->setKeys(core, k); frame(); if (ts) texts(ts, 0);
            if (getenv("DUMP") && i == atoi(getenv("DUMP"))) {     /* DUMP=n: what the screen is made of at frame n: registers, palettes, video memory, sprites */
                char p[600]; snprintf(p, sizeof p, "%s/%s_dump.bin", shots, name); FILE *d = fopen(p, "wb");
                static const uint32_t part[4][2] = {{0x04000000, 0x60}, {0x05000000, 0x400}, {0x06000000, 0x18000}, {0x07000000, 0x400}};
                for (int k = 0; k < 4; k++) for (uint32_t x = 0; x < part[k][1]; x += 2) { uint16_t v = core->busRead16(core, part[k][0] + x); fwrite(&v, 2, 1, d); }
                fclose(d);
            }
            if (film && i % film == film - 1) { char p[300]; snprintf(p, sizeof p, "%s_%05d", name, i + 1); shot(p); }     /* FILM=n: a picture every n frames */
            if (rd(gmain + 4) != overworld) screen = 1;
            uint32_t c = rd(gmain + 0x24); still = c == vb ? still + 1 : 0; vb = c;
            if (done < 0 && (core->busRead8(core, MARK) == 0x5A || (i > 2 && core->busRead8(core, status_) == 2))) done = i;
            if (!seq && done >= 0 && i > done + 60 && rd(gmain + 4) == overworld) break;
            if (fatal || (still > 1200 && !seq)) break;
        }
        peek();
        uint32_t cb = rd(gmain + 4);
        struct ARMCore *cpu = core->cpu;
        if (trace && getenv("RING")) { printf("  last jumps:"); for (int i = 0; i < 512; i++) printf(" %x", ring[(rp + i) & 511]); puts(""); }
        const char *r = fatal ? "CRASH" : still > 600 ? "FROZEN" : cb != overworld ? "SCREEN" : done < 0 ? "WAITS" : "ok";
        printf("%s\t%s\tdone=%d\tscreen=%d\tcb2=%08x\tpc=%08x\tnext=%08x\t%s\n", r, name, done, screen, cb, cpu->gprs[15], rd(ctx + 8), why);
        if (ts) { fclose(ts); printf("TEXT\t%s\t%s\n", name, said); free(said); }
        if (strcmp(r, "ok") || !strcmp(name, "SETUP") || getenv("SHOTALL")) shot(name);
        if (getenv("SAVEOUT") && strcmp(name, "SETUP")) {     /* SAVEOUT=file: the cartridge's save after this script (menus included), for the save converter */
            void *sv = NULL; size_t n = core->savedataClone(core, &sv); FILE *o = fopen(getenv("SAVEOUT"), "wb"); if (o) { fwrite(sv, 1, n, o); fclose(o); } free(sv);
        }
        if (!strcmp(name, "SETUP")) { core->saveState(core, st); core->saveState(core, base); }
    }
    return 0;
}
