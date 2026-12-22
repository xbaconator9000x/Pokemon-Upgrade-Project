# Jessie & James through the engine upgrade (22 Dec 2026)

Both ports run with `python -m upc port --modernise --base fr10.gba HACK.gba OUT` and build clean (no errors, 18.5 MB of 32 MB).

| ROM | Result |
|---|---|
| Official English v1.1 (CRC 9ED6BE84; made from FireRed 1.0 with the dev's BPS) | Builds, boots, title intro plays (Nidoking scene, Jessie, James and Meowth) and the game starts on the hack's own map. 154 changed routines: 78 data, 15 handled, 61 still to review. |
| Our English QoL, v1.0303 RC125 | Builds, boots, the Battle Mode (Classic / Modern) menu and its explanation box work in the port. 192 changed routines: 78 data, 19 handled, 95 still to review. |

Not tested: the official v1.2 ROM (not on this machine; v1.2 is a progression fix on v1.1), Hard mode, the L-button move panel and
whether Classic mode really restores Gen III damage categories in the expansion's battle engine (the hack's 16 battle hooks
are among the 95 routines still to review). The English QoL ROM itself shows "SI / NO" on its yes/no boxes (the string is in
the ROM at 0x41623D, so the port carries it faithfully); that is a leftover in the patch, not a port fault.

The save converter is written for both (`save-converter/` in each tree).
