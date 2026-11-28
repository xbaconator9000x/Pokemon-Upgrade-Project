// Headless Quest Log test using libmgba.
// Phase 0: boot a new game to the overworld; the self-test build fires QL_EVENT_ARRIVED, cuts the scene and saves in game.
// Phase 1: reset the core with the save kept, mash through title and main menu, press Continue, and expect the Quest Log
// playback (gQuestLogState 2) to start, finish (back to 0) and the overworld to resume without a hang.
// Usage: smoke ROM GMAIN QLSTATE CB2OVERWORLD GQLSELFTEST [GHELPOPENCOUNT GHELPCLOSECOUNT]
// With the two optional Help System counters the harness also opens the help menu with L after the save and closes it
// again (reported as INFO lines, not yet gating).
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

    // ---- optional: Help System open and close (INFO only) ----
    if (argc >= 8) {
        unsigned openAddr = strtoul(argv[6], 0, 0), closeAddr = strtoul(argv[7], 0, 0);
        unsigned ticks0 = ST(0);
        for (f = 0; f < 300; f++) { core->setKeys(core, 0); core->runFrame(core); }
        for (f = 0; f < 4; f++) { core->setKeys(core, 1 << 9); core->runFrame(core); } // L button is bit 9
        core->setKeys(core, 0);
        for (f = 0; f < 600; f++) core->runFrame(core);
        unsigned opened = core->busRead8(core, openAddr);
        printf("INFO help opened count=%u (after L press), overworld ticks stalled=%d\n", opened, ST(0) <= ticks0 + 310 ? 1 : 0);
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
        printf("INFO help closed count=%u, overworld ticking again=%d\n", core->busRead8(core, closeAddr), ST(0) > t1 ? 1 : 0);
    }

    // ---- phase 1: reset with the save kept, Continue, playback ----
    core->reset(core);
    core->setKeys(core, 0);
    for (f = 0; f < 10; f++) core->runFrame(core);
    for (int i = 0; i < 64; i++) core->busWrite32(core, st + 4 * i, 0);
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
