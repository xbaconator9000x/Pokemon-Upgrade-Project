/* A page of our own in front of a game's options, for games whose options screen is their own work: Game options, Hard Mode, Back.
   It uses nothing of the game but a few fields of gMain and the save, and draws everything itself (mode 3: a plain picture), so it doesn't matter how the game
   does its menus. It takes the place of the options in the START menu's own code. build.py and upc/hardrom/menu.py as with menu.c. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32;
#define AT(n) (0x0B005A00 + 0x1D3A7 * (n))
#define SAVE    (*(u8 *volatile *)AT(1))
#define CALLBACK ((volatile u32 *)AT(2))               /* gMain.callback2; [2] and [3]: what runs at VBlank and HBlank */
#define OPTIONS word(AT(3))                                  /* the game's own screen */
#define BACK word(AT(4))                                  /* back to the game, with the START menu open */
#define BYTE    word(AT(5))                           /* where in the save the setting is: a place and a bit */
#define MASK    word(AT(6))

/* each address on its own: one is not to be made out of another */
static inline u32 word(u32 at) { asm("" : "+r"(at)); return at; }

#define IO(r)    (*(volatile u16 *)(0x04000000 + (r)))
#define VRAM     ((volatile u16 *)0x06000000)
#define KEPT     ((volatile u16 *)0x06013000)          /* behind the picture: what has to be remembered while the page is up */
#define NEWKEYS  (*(volatile u16 *)AT(7))
#define STATE    (*(volatile u8 *)AT(8))
#define ROWS 3
enum { A = 1, B = 2, START = 8, RIGHT = 16, LEFT = 32, UP = 64, DOWN = 128 };
enum { LINE, STEP, NEXT, HELP, REGS };                 /* in KEPT */

#include "letters.h"

#define RGB(r, g, b) ((r) | (g) << 5 | (b) << 10)
#define GROUND RGB(5, 8, 13)
#define EDGE   RGB(13, 18, 24)
#define PAPER  RGB(31, 31, 31)
#define DIM    RGB(26, 26, 27)
#define INK    RGB(9, 9, 11)
#define SHADE  RGB(23, 23, 24)
#define LIT    RGB(28, 5, 3)
#define LITSH  RGB(31, 23, 19)

static void box(int x, int y, int w, int h, u32 c)
{
    int i, j;
    for (j = y; j < y + h; j++)
        for (i = x; i < x + w; i++)
            VRAM[j * 240 + i] = c;
}

static void write(const char *s, int x, int y, u32 ink, u32 shade)
{
    int i, j, k;
    for (; *s; s++) {
        if (*s == ' ') { x += 4; continue; }
        for (k = 0; letters[k].c != *s; k++);
        for (j = 0; j < 11; j++)
            for (i = 0; i < letters[k].w; i++)
                if (letters[k].rows[j] >> (7 - i) & 1) {
                    volatile u16 *p = VRAM + (y + j) * 240 + x + i;
                    p[1] = p[241] = p[240] = shade;
                }
        for (j = 0; j < 11; j++)
            for (i = 0; i < letters[k].w; i++)
                if (letters[k].rows[j] >> (7 - i) & 1)
                    VRAM[(y + j) * 240 + x + i] = ink;
        x += letters[k].w + 1;
    }
}

static void row(int r)
{
    int y = 54 + 20 * r, on = KEPT[LINE] == r, hard = SAVE[BYTE] & MASK;
    u32 paper = on ? PAPER : DIM;
    box(16, y, 208, 20, paper);
    if (r == 0) write("Game options", 26, y + 5, INK, SHADE);
    if (r == 2) write("Back", 26, y + 5, INK, SHADE);
    if (r == 1) {
        write("Hard Mode", 26, y + 5, INK, SHADE);
        write("Off", 140, y + 5, hard ? INK : LIT, hard ? SHADE : LITSH);
        write("On", 184, y + 5, hard ? LIT : INK, hard ? LITSH : SHADE);
    }
}

static const u8 kept[] = {0x00, 0x08, 0x0A, 0x0C, 0x0E, 0x48, 0x4A, 0x50, 0x52};

static void open(void)
{
    int i;
    CALLBACK[2] = 0;                                   /* the screen before this one has nothing left to do at VBlank and HBlank */
    CALLBACK[3] = 0;
    IO(0xBA) = 0;                                      /* nor DMA 0 */
    for (i = 0; i < (int)sizeof kept; i++)
        KEPT[REGS + i] = IO(kept[i]);
    IO(0) = 0x80;
    KEPT[LINE] = KEPT[STEP] = 0;
    KEPT[HELP] = SAVE[0x13];                           /* L and R open FireRed's help over this otherwise */
    if (!SAVE[0x13])
        SAVE[0x13] = 1;
    IO(0x20) = IO(0x26) = 0x100;                       /* the picture as it is */
    IO(0x22) = IO(0x24) = 0;
    IO(0x28) = IO(0x2A) = IO(0x2C) = IO(0x2E) = 0;
    IO(0x0C) = 0;
    IO(0x50) = 0xC4;                                   /* all of it can go dark */
    IO(0x54) = 16;
    box(0, 0, 240, 160, GROUND);
    box(12, 14, 216, 26, EDGE);
    box(14, 16, 212, 22, PAPER);
    write("Options", 26, 22, INK, SHADE);
    box(12, 50, 216, 68, EDGE);
    box(14, 52, 212, 64, PAPER);
    for (i = 0; i < ROWS; i++)
        row(i);
    IO(0) = 0x403;
}

static void leave(u32 to)
{
    int i;
    IO(0) = 0x80;
    SAVE[0x13] = KEPT[HELP];
    for (i = 1; i < (int)sizeof kept; i++)
        IO(kept[i]) = KEPT[REGS + i];
    i = KEPT[REGS] | 0x80;                             /* the next one shows itself when it's ready */
    IO(0x54) = 0;
    box(0, 0, 240, 160, 0);
    IO(0) = i;
    STATE = 0;
    CALLBACK[0] = to;
}

void my_page(void)
{
    int keys, was;
    if (STATE == 0) {
        open();
        STATE = 1;
        return;
    }
    if (STATE == 1) {                                  /* fade in */
        IO(0x54) = 16 - 2 * ++KEPT[STEP];
        if (KEPT[STEP] == 8)
            STATE = 2;
        return;
    }
    if (STATE == 3) {                                  /* and out */
        IO(0x54) = 16 - 2 * --KEPT[STEP];
        if (KEPT[STEP] == 0)
            leave(KEPT[NEXT] ? BACK : OPTIONS);
        return;
    }
    keys = NEWKEYS;
    was = KEPT[LINE];
    if (keys & (B | START) || (keys & A && was != 1)) {
        KEPT[NEXT] = keys & (B | START) || was == 2;
        STATE = 3;
        return;
    }
    if (keys & (UP | DOWN)) {
        KEPT[LINE] = keys & UP ? (was ? was - 1 : ROWS - 1) : (was < ROWS - 1 ? was + 1 : 0);
        row(was);
        row(KEPT[LINE]);
    } else if (was == 1 && keys & (A | LEFT | RIGHT)) {
        SAVE[BYTE] ^= MASK;
        row(1);
    }
}
