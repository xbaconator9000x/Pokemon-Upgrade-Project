// Headless boot test using libmgba. Mashes A/Start through the intro, then walks, and reports
// whether the overworld was reached and what gQuestLogState is. Usage: smoke ROM GMAIN QLSTATE CB2OVERWORLD GQLSELFTEST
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

int main(int argc, char **argv)
{
    setvbuf(stdout, NULL, _IONBF, 0);
    if (argc < 6) { puts("usage"); return 2; }
    printf("args %s %s %s %s\n", argv[1], argv[2], argv[3], argv[4]);
    unsigned gMain = strtoul(argv[2], 0, 0), qlState = strtoul(argv[3], 0, 0), cb2Overworld = strtoul(argv[4], 0, 0), selftest = strtoul(argv[5], 0, 0);
    struct mCore *core = GBACoreCreate();
    if (!core) { puts("no core"); return 2; }
    core->init(core);
    mCoreInitConfig(core, NULL);
    unsigned w, h;
    core->baseVideoSize(core, &w, &h);
    mColor *buf = calloc(w * h, sizeof(mColor));
    core->setVideoBuffer(core, buf, w);
    struct VFile *rom = VFileOpen(argv[1], O_RDONLY);
    if (!rom || !core->loadROM(core, rom)) { puts("load failed"); return 2; }
    puts("rom loaded");
    core->reset(core);
    puts("reset done");

    int reached = 0, walkFrom = 0, last = 0;
    for (int f = 1; f <= 40000; f++) {
        uint32_t keys = 0;
        uint32_t cb2 = core->busRead32(core, gMain + 4);
        int ql = core->busRead8(core, qlState);
        if (!reached) {
            int ph = f % 40;
            if (ph < 4) keys |= 1 << KEY_A;
            if (ph == 20) keys |= 1 << KEY_START;
            if (cb2 == cb2Overworld + 1) { reached = f; walkFrom = f + 60; printf("overworld at frame %d\n", f); }
        } else if (f > walkFrom && f < walkFrom + 600) {
            keys |= 1 << ((((f - walkFrom) / 40) % 2 == 0) ? KEY_DOWN : KEY_UP);
        }
        core->setKeys(core, keys);
        core->runFrame(core);
        last = f;
        if (f % 2000 == 0) printf("frame %d cb2=%08X questLogState=%d\n", f, cb2, ql);
        if (reached && f == walkFrom + 700) {
            unsigned fired = core->busRead32(core, selftest + 8), startType = core->busRead32(core, selftest + 4), script0 = core->busRead32(core, selftest + 12);
            printf("RESULT overworld=yes frame=%d questLogState=%d eventFired=%u scene0StartType=%u scene0Script0=0x%04X\n", reached, ql, fired, startType, script0);
            printf("DIAG pbState=%u link=%u union=%u map=%04X curSceneStart=%u stateInEvent=%u recPtr=%u scenes=%u,%u,%u,%u\n",
                   core->busRead32(core, selftest + 16), core->busRead32(core, selftest + 20), core->busRead32(core, selftest + 24),
                   core->busRead32(core, selftest + 28), core->busRead32(core, selftest + 32), core->busRead32(core, selftest + 36),
                   core->busRead32(core, selftest + 40), core->busRead32(core, selftest + 44), core->busRead32(core, selftest + 48),
                   core->busRead32(core, selftest + 52), core->busRead32(core, selftest + 56));
            return (fired == 1 && startType != 0 && script0 != 0 && core->busRead32(core, selftest + 36) == 1 && core->busRead32(core, selftest + 60) == 1) ? 0 : 1;
        }
    }
    printf("RESULT overworld=no frames=%d cb2=%08X questLogState=%d\n", last,
           core->busRead32(core, gMain + 4), core->busRead8(core, qlState));
    return 1;
}
