// Self-test hook for the exported scripts (see tools/selftest/apply.py). Compiled only into the CI test build.
// After the game has been in the overworld for a while with the field controls free, it starts one exported script
// (a sign or NPC of an exported map) the way the game would, and records what happens so the headless emulator
// harness (tools/selftest/npc_smoke.c) can read it:
//   gUpcSelfTest[0] frames spent idle in the overworld, [1] script started, [2] script finished again, [3] script seen running.
#include "global.h"
#include "main.h"
#include "script.h"
#include "overworld.h"
#include "upc_selftest_label.h"
#ifdef UPC_SELFTEST_WARP_MAP
#include "constants/maps.h"
#include "field_screen_effect.h"
#include "field_player_avatar.h"
#endif

extern const u8 UPC_SELFTEST_SCRIPT[];
volatile u32 gUpcSelfTest[4];

void UpcSelfTestTick(void)
{
    if (gUpcSelfTest[2] != 0)
        return;
    if (gUpcSelfTest[1] == 0)
    {
        if (gMain.callback2 == CB2_Overworld && !ScriptContext_IsEnabled() && !ArePlayerFieldControlsLocked())
        {
            if (++gUpcSelfTest[0] > 180)
            {
                gUpcSelfTest[1] = 1;
#ifdef UPC_SELFTEST_WARP_MAP
                // map picture mode (tools/selftest/map_smoke.c): go to the exported map instead of running a script
                SetWarpDestination(MAP_GROUP(UPC_SELFTEST_WARP_MAP), MAP_NUM(UPC_SELFTEST_WARP_MAP), WARP_ID_NONE, UPC_SELFTEST_WARP_X, UPC_SELFTEST_WARP_Y);
                DoWarp();
                ResetInitialPlayerAvatarState();
                gUpcSelfTest[2] = 1;
#else
                ScriptContext_SetupScript(UPC_SELFTEST_SCRIPT);
#endif
            }
        }
        else
        {
            gUpcSelfTest[0] = 0;
        }
    }
    else if (ScriptContext_IsEnabled())     // IsEnabled means a script is running; none is running while idle
    {
        gUpcSelfTest[3] = 1;
    }
    else if (gUpcSelfTest[3] == 1)
    {
        gUpcSelfTest[2] = 1;                // it ran and has ended again
    }
}
