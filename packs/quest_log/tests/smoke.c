// Headless Quest Log test using libmgba.
// Phase 0: boot a new game to the overworld; the self-test build fires QL_EVENT_ARRIVED, cuts the scene and saves in game.
// Phase 1: reset the core with the save kept, mash through title and main menu, press Continue, and expect the Quest Log
// playback (gQuestLogState 2) to start, finish (back to 0) and the overworld to resume without a hang.
// Usage: smoke ROM GMAIN QLSTATE CB2OVERWORLD GQLSELFTEST [GHELPOPENCOUNT GHELPCLOSECOUNT]
// With the two optional Help System counters the harness also opens the help menu with L after the save and closes it
// again (gating).
// Optional 9th argument: a directory; when given the harness walks the help menus and writes numbered PNG screenshots
// there (non-gating, for visual review of text tokens such as {CIRCLE_n} and {TRIANGLE}).
// Exit: 0 pass, 1 check failed, 2 usage/setup, 3 timeout or hang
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

enum { KEY_A = 0, KEY_B, KEY_SELECT, KEY_START, KEY_RIGHT, KEY_LEFT, KEY_UP, KEY_DOWN };

static struct mCore *core;
static unsigned gMain, qlState, cb2Overworld, st;
static int fails = 0;

#define ST(i) core->busRead32(core, st + 4 * (i))
#define CHECK(name, cond) do { int ok_ = (cond) ? 1 : 0; printf("CHECK %-44s %s\n", name, ok_ ? "PASS" : "FAIL"); if (!ok_) fails++; } while (0)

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
static void press(int key, int frames)
{
    for (int i = 0; i < frames; i++) { core->setKeys(core, i < 4 ? 1 << key : 0); core->runFrame(core); }
}
static void waitFrames(int n) { for (int i = 0; i < n; i++) { core->setKeys(core, 0); core->runFrame(core); } }

static void mash(int f, uint32_t *keys)
{
    int ph = f % 40;
    if (ph < 4) *keys |= 1 << KEY_A;
    if (ph == 20) *keys |= 1 << KEY_START;
}

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc < 6) { puts("usage: smoke ROM GMAIN QLSTATE CB2OVERWORLD GQLSELFTEST"); return 2; }
    gMain = strtoul(argv[2], 0, 0); qlState = strtoul(argv[3], 0, 0); cb2Overworld = strtoul(argv[4], 0, 0); st = strtoul(argv[5], 0, 0);
    core = GBACoreCreate();
    if (!core) { puts("no core"); return 2; }
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h;
    core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    videoBuf = buf; videoW = w; videoH = h;
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    remove("/tmp/ql_smoke.sav");
    struct VFile *sav = VFileOpen("/tmp/ql_smoke.sav", O_CREAT | O_RDWR | O_TRUNC);
    if (!sav || !core->loadSave(core, sav)) { puts("save open failed"); return 2; }
    core->reset(core);
    puts("rom and save loaded");

    // ---- phase 0: record, cut, save ----
    int reached = 0, f, walkFrom = 0;
    for (f = 1; f <= 40000; f++) {
        uint32_t keys = 0;
        uint32_t cb2 = core->busRead32(core, gMain + 4);
        if (!reached) {
            mash(f, &keys);
            if (cb2 == cb2Overworld + 1) { reached = f; walkFrom = f + 60; printf("overworld at frame %d\n", f); }
        } else if (f > walkFrom && f < walkFrom + 600) {
            keys |= 1 << ((((f - walkFrom) / 40) % 2 == 0) ? KEY_DOWN : KEY_UP);
        }
        core->setKeys(core, keys);
        core->runFrame(core);
        if (f % 4000 == 0) printf("frame %d cb2=%08X questLogState=%d\n", f, cb2, core->busRead8(core, qlState));
        if (reached && ST(21) == 1) break;
    }
    if (!reached) { printf("RESULT overworld=no cb2=%08X\n", core->busRead32(core, gMain + 4)); return 3; }
    if (ST(21) != 1) { printf("RESULT phase0 timeout ticks=%u\n", ST(0)); return 3; }
    printf("phase0: fired=%u startType=%u script0=0x%04X script1=0x%04X mid-state=%u stateAfterCut=%u afterCutType=%u afterCutScript0=0x%04X saveRet=%u\n",
           ST(2), ST(1), ST(3), ST(31), ST(15), ST(17), ST(18), ST(19), ST(20));
    CHECK("event recorded: startType set", ST(1) != 0);
    CHECK("event recorded: script written", ST(3) != 0);
    CHECK("recording still active mid-scene", ST(15) == 1);
    CHECK("QuestLog_CutRecording ends the scene", ST(17) == 0);
    CHECK("scene unchanged by cut", ST(18) == ST(1) && ST(19) == ST(3));
    CHECK("in-game save succeeded (SAVE_STATUS_OK)", ST(20) == 1);
    unsigned savedType = ST(18), savedScript0 = ST(19), savedScript1 = ST(31);
    if (fails) return 1;

    // ---- phase 2: item, shop, PC, held item and battle events (self-test hooks call the menus' entry points) ----
    {
        core->busWrite32(core, st + 4 * 16, 2);
        for (f = 0; f < 3000 && ST(43) == 0; f++) { core->setKeys(core, 0); core->runFrame(core); }
        printf("phase2: done=%u usedItemDiscarded=%u stateA=%u shopPreFlush=%u bought=%u sold=%u pcDeposit=%u pcWithdraw=%u wildPre=%u trainerPre=%u trainerPost=%u gym=%u wildPost=%u trainerDeferredPost=%u\n",
               ST(43), ST(45), ST(46), ST(47), ST(48), ST(49), ST(53), ST(54), ST(55), ST(56), ST(57), ST(33), ST(36), ST(37));
        printf("phase2: arrivedState=%u usedItem=%u gave=%u took=%u swapped=%u switched=%u stateAfter=%u\n",
               ST(58), ST(59), ST(61), ST(62), ST(63), ST(41), ST(42));
        // event data words: 64+id counts, 128+id*4+k data
        #define EVT(id, k) ST(128 + (id) * 4 + (k))
        printf("phase2: boughtData item=%u qty=%u money=0x%04X%04X soldData item=%u qty=%u money=0x%04X%04X\n",
               EVT(37, 2), EVT(37, 3), EVT(37, 1), EVT(37, 0), EVT(38, 2), EVT(38, 3), EVT(38, 1), EVT(38, 0));
        CHECK("events: harness battery completed", ST(43) == 1);
        CHECK("events: item use discarded with no scene (before game clear)", ST(45) == 0 && ST(46) == 0);
        CHECK("shop: nothing recorded before the flush", ST(47) == 0);
        CHECK("shop: purchase event recorded on flush", ST(48) == 1);
        CHECK("shop: sale event recorded on flush", ST(49) == 1);
        CHECK("shop: purchase data (last item antidote, qty 3)", EVT(37, 2) == 43 && EVT(37, 3) == 3);
        CHECK("shop: purchase total money", ((EVT(37, 1) << 16) | EVT(37, 0)) == ST(50));
        CHECK("shop: sale data (item potion, qty 1, half price)", EVT(38, 2) == 28 && EVT(38, 3) == 1 && ((EVT(38, 1) << 16) | EVT(38, 0)) == ST(51));
        CHECK("PC: item deposit event recorded", ST(53) == 1 && EVT(28, 0) == 28);
        CHECK("PC: item withdraw event recorded", ST(54) == 1 && EVT(29, 0) == 43);
        CHECK("battle: wild win dropped before game clear", ST(55) == 0);
        CHECK("battle: ordinary trainer win dropped before game clear", ST(56) == 0);
        CHECK("battle: gym leader recorded before game clear", ST(33) == 1);
        CHECK("battle: wild win recorded after game clear", ST(36) == 1);
        CHECK("battle: trainer win deferred until battle end", ST(37) == 0);
        CHECK("battle: trainer win recorded at battle end", ST(57) == 1);
        CHECK("scene active: arrival keeps recording", ST(58) == 1);
        CHECK("bag: item use recorded in an active scene", ST(59) == 1 && EVT(4, 0) == 28);
        CHECK("party: give held item recorded", ST(61) == 1);
        CHECK("party: take held item recorded", ST(62) == 1);
        CHECK("party: swap held item recorded", ST(63) == 1);
        CHECK("party: switched party order recorded", ST(41) == 1);
        CHECK("scene cut at the end of the battery", ST(42) == 0);
        if (fails) return 1;
    }

    // ---- optional: Help System open and close (gating when the counters are passed) ----
    if (argc >= 8) {
        unsigned openAddr = strtoul(argv[6], 0, 0), closeAddr = strtoul(argv[7], 0, 0);
        unsigned ticks0 = ST(0);
        for (f = 0; f < 300; f++) { core->setKeys(core, 0); core->runFrame(core); }
        for (f = 0; f < 4; f++) { core->setKeys(core, 1 << 9); core->runFrame(core); } // L button is bit 9
        core->setKeys(core, 0);
        for (f = 0; f < 600; f++) core->runFrame(core);
        unsigned opened = core->busRead8(core, openAddr);
        CHECK("help menu opens with L (overworld stalls)", opened == 1 && ST(0) <= ticks0 + 310);
        if (argc >= 9) {
            // Non-gating walk through the help menus: welcome, then descend (A) and come back (B) for several top entries.
            const char *dir = argv[8];
            char nm[64];
            shot(dir, "help_00_open");
            press(KEY_A, 30); waitFrames(120);
            shot(dir, "help_01_menu");
            // top menu: "What should I do in this situation?" is the second entry; its categories hold the pages with
            // numbered steps ({CIRCLE_n}) and the {TRIANGLE} marker.
            press(KEY_DOWN, 30); waitFrames(20);
            press(KEY_A, 30); waitFrames(60);
            shot(dir, "help_02_situations");
            for (int k = 0; k < 6; k++) {
                if (k > 0) { press(KEY_DOWN, 30); waitFrames(20); }
                press(KEY_A, 30); waitFrames(60);
                snprintf(nm, sizeof nm, "help_c%d_topics", k);
                shot(dir, nm);
                for (int t = 0; t < 4; t++) {
                    if (t > 0) { press(KEY_DOWN, 30); waitFrames(20); }
                    press(KEY_A, 30); waitFrames(60);
                    snprintf(nm, sizeof nm, "help_c%d_t%d_page", k, t);
                    shot(dir, nm);
                    press(KEY_B, 30); waitFrames(40);
                }
                press(KEY_B, 30); waitFrames(40);
            }
        }
        for (f = 0; f < 3000 && core->busRead8(core, closeAddr) == 0; f++) {
            uint32_t k = 0;
            // welcome screen waits for A (first open only); L closes the menu from any level
            if (f % 120 < 4) k |= 1 << KEY_A;
            else if (f % 120 >= 60 && f % 120 < 64) k |= 1 << 9;
            core->setKeys(core, k);
            core->runFrame(core);
        }
        core->setKeys(core, 0);
        for (f = 0; f < 120; f++) core->runFrame(core);
        unsigned t1 = ST(0);
        for (f = 0; f < 120; f++) core->runFrame(core);
        CHECK("help menu closes and overworld resumes", core->busRead8(core, closeAddr) == 1 && ST(0) > t1);
        if (fails) return 1;
        if (argc >= 9) {
            // Non-gating: the Bag screen's help pages ("How to use the BAG" and friends) carry the numbered steps.
            const char *dir = argv[8];
            char nm[64];
            press(KEY_START, 30); waitFrames(40);
            shot(dir, "bag_0_start_menu");
            press(KEY_A, 30); waitFrames(90);
            shot(dir, "bag_1_screen");
            press(9, 30); waitFrames(120);
            shot(dir, "bag_2_help_top");
            for (int r = 0; r < 4; r++) {
                if (r > 0) { press(KEY_DOWN, 30); waitFrames(20); }
                for (int lvl = 0; lvl < 3; lvl++) {
                    press(KEY_A, 30); waitFrames(60);
                    snprintf(nm, sizeof nm, "bag_help_r%d_l%d", r, lvl + 1);
                    shot(dir, nm);
                }
                for (int lvl = 0; lvl < 3; lvl++) { press(KEY_B, 30); waitFrames(40); }
            }
        }
    }

    // ---- phase 1: reset with the save kept, Continue, playback ----
    core->reset(core);
    core->setKeys(core, 0);
    for (f = 0; f < 10; f++) core->runFrame(core);
    for (int i = 0; i < 320; i++) core->busWrite32(core, st + 4 * i, 0);
    core->busWrite32(core, st + 4 * 16, 1);
    puts("core reset with save kept; waiting for Continue and playback");

    int seenPlayback = 0, playbackEnd = 0, maxState = 0, overworldAfter = 0, startedAt = 0, endedAt = 0;
    for (f = 1; f <= 30000; f++) {
        uint32_t keys = 0;
        int ql = core->busRead8(core, qlState);
        uint32_t cb2 = core->busRead32(core, gMain + 4);
        if (ql > maxState) maxState = ql;
        if (!seenPlayback && ql >= 2) { seenPlayback = 1; startedAt = f; printf("playback started at frame %d (state %d)\n", f, ql); }
        if (seenPlayback && !playbackEnd && ql == 0) { playbackEnd = 1; endedAt = f; printf("playback ended at frame %d\n", f); }
        if (!seenPlayback) mash(f, &keys); // stop pressing once playback has begun so A/B cannot skip it
        if (playbackEnd && cb2 == cb2Overworld + 1 && !overworldAfter) overworldAfter = f;
        core->setKeys(core, keys);
        core->runFrame(core);
        if (f % 4000 == 0) printf("frame %d cb2=%08X questLogState=%d\n", f, cb2, ql);
        if (overworldAfter && f >= overworldAfter + 600) break;
    }
    printf("phase1: reloadSeen=%u startType=%u script0=0x%04X script1=0x%04X scenes=%u seenPlayback=%d maxState=%d playbackEnd=%d overworldAfter=%d ticksSinceReload=%u\n",
           ST(24), ST(25), ST(26), ST(32), ST(27), seenPlayback, maxState, playbackEnd, overworldAfter, ST(30));
    CHECK("saved scene survives reload: startType", ST(24) == 1 && ST(25) == savedType);
    CHECK("saved scene survives reload: script content", ST(26) == savedScript0 && ST(32) == savedScript1);
    CHECK("Continue starts playback (state 2)", seenPlayback);
    CHECK("playback finishes (state back to 0)", playbackEnd);
    CHECK("overworld resumes after playback", overworldAfter != 0);
    CHECK("no hang: ticks advance after playback", overworldAfter != 0 && ST(30) > 400);
    if (!seenPlayback || !playbackEnd || !overworldAfter) {
        printf("RESULT timeout/hang cb2=%08X state=%d\n", core->busRead32(core, gMain + 4), core->busRead8(core, qlState));
        return fails ? 1 : 3;
    }
    printf("RESULT %s startedAt=%d endedAt=%d\n", fails ? "FAIL" : "PASS", startedAt, endedAt);
    return fails ? 1 : 0;
}
