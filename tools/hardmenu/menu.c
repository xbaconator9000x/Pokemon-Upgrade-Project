/* The Hard Mode line on the options screen. tools/hardmenu/build.py compiles this into upc/data/hard_menu.json; upc/hardrom/menu.py puts it
   in a game. The addresses below are placeholders that are replaced there. Two builds: FireRed's screen (FR) and Emerald's. */
typedef unsigned char u8; typedef unsigned short u16; typedef unsigned int u32; typedef signed short s16;

#define AT(n) (0x0B005A00 + 0x1D3A7 * (n))             /* far apart, and unevenly, or the compiler makes one out of another */
#define SAVE   (*(u8 *volatile *)AT(1))
#define KEYS   ((volatile u16 *)AT(2))                 /* gMain: [0x17] the keys just pressed, [0x18] those and repeats */
#define PRINT  ((u16 (*)(u8, u8, const u8 *, u8, u8, u8, void *))AT(3))
#define SETREG ((void (*)(u8, u16))AT(4))
#define COPY   ((void (*)(u8, u8))AT(5))
#define THEIRS_P AT(6)
#define NAME   ((const u8 *)AT(7))
#define OFF    word(AT(8))
#define ON     word(AT(9))
#define STATE  AT(10)                                  /* FR: sOptionMenuPtr; Emerald: gTasks */
#define PRINT3 ((void (*)(u8, u8, u8, u8, const u8 *, signed char, const u8 *))AT(11))
#define FILL   ((void (*)(u8, u8, u16, u16, u16, u16))AT(12))
#define COLOUR ((const u8 *)AT(13))

/* one of two words: not to be made out of their difference */
static inline const u8 *word(u32 at) { asm("" : "+r"(at)); return (const u8 *)at; }

#define BYTE 0x15
#define BIT  0x80
#ifdef FR
#define OLD 13
#define NEW 12
#define TOP 2                                          /* where the first line's text is, before and after */
#define NEWTOP 0
#define LIGHT 58
#define NEWLIGHT 56
#else
#define OLD 16
#define NEW 14
#define TOP 1
#define NEWTOP 0
#define LIGHT 40
#define NEWLIGHT 40
#endif
enum { RIGHT = 16, LEFT = 32, UP = 64, DOWN = 128, A = 1, B = 2 };
#define MINE 6                                         /* the new line; CANCEL was here and is now 7 */

static int row(int y) { int r = 0; while (y >= OLD) { y -= OLD; r++; } return r; }
static int place(int y) { int r = row(y - TOP); return NEW * (r + (r >= MINE)) + NEWTOP; }
static void light(int r) { int y = NEWLIGHT + NEW * r; SETREG(0x40, 16 << 8 | (240 - 16)); SETREG(0x44, y << 8 | (y + NEW)); }

#ifdef FR
/* a letter is 14 high with 2 empty rows on top, and the lines are 12 apart: nothing may be drawn around it, or it takes the tails off the line above */
static void label(u8 font, const u8 *s, int y)
{
    volatile u8 c[3];
    c[0] = 0; c[1] = 2; c[2] = 3;
    PRINT3(1, font, 8, y, (const u8 *)c, -1, s);
}
#endif

static void value(void)
{
    int hard = SAVE[BYTE] & BIT;
#ifdef FR
    FILL(1, 0x11, 0x82, NEW * MINE + NEWTOP + 2, 0x46, NEW);
    PRINT3(1, 2, 0x82, NEW * MINE + NEWTOP, COLOUR, -1, hard ? ON : OFF);
#else
    u8 b[12];
    int i, k;
    for (k = 0; k < 2; k++) {
        const u8 *w = k ? ON : OFF;
        int lit = k ? hard != 0 : hard == 0;
        b[0] = 0xFC; b[1] = 1; b[2] = lit ? 4 : 6; b[3] = 0xFC; b[4] = 3; b[5] = lit ? 5 : 7;
        for (i = 0; i < 5 && (b[6 + i] = w[i]) != 0xFF; i++);
        b[11] = 0xFF;
        PRINT(1, 1, b, k ? 186 : 104, NEW * MINE + NEWTOP, 0xFF, 0);
    }
#endif
}

u16 my_print(u8 win, u8 font, const u8 *s, u8 x, u8 y, u8 speed, void *cb)
{
    if (win != 1)
        return PRINT(win, font, s, x, y, speed, cb);
    if (row(y - TOP) == MINE) {
#ifdef FR
        label(font, NAME, NEW * MINE + NEWTOP);
#else
        PRINT(1, font, NAME, 8, NEW * MINE + NEWTOP, speed, cb);
#endif
        value();
    }
#ifdef FR
    if (x == 8) {
        label(font, s, place(y));
        return 0;
    }
#endif
    return PRINT(win, font, s, x, place(y), speed, cb);
}

void my_setreg(u8 reg, u16 v)
{
    int r = (v >> 8) - LIGHT;
    if (reg == 0x44 && r >= 0) {
        r = row(r);
        r = NEWLIGHT + NEW * (r + (r >= MINE));
        v = r << 8 | (r + NEW);
    }
    SETREG(reg, v);
}

#ifdef FR
void my_print3(u8 win, u8 font, u8 x, u8 y, const u8 *c, signed char speed, const u8 *s) { PRINT3(win, font, x, win == 1 ? place(y) : y, c, speed, s); }
void my_fill(u8 win, u8 v, u16 x, u16 y, u16 w, u16 h) { FILL(win, v, x, win == 1 ? place(y) + 2 : y, w, win == 1 ? NEW : h); }

int my_keys(void)
{
    u8 *m = *(u8 **)STATE;
    u16 *at = (u16 *)(m + 14);
    u8 *mine = m + 0x13;                               /* nothing is kept here */
    int rep = KEYS[0x18];
    if (!*mine) {
        if (!(rep & (LEFT | RIGHT)) && ((rep & UP && *at == 6) || (!(rep & UP) && rep & DOWN && *at == 5))) {
            *mine = 1;
            light(MINE);
            return 0;
        }
        return ((int (*)(void))THEIRS_P)();
    }
    if (rep & (LEFT | RIGHT)) {
        SAVE[BYTE] ^= BIT;
        value();
        COPY(1, 2);
    } else if (rep & (UP | DOWN)) {
        *mine = 0;
        *at = rep & UP ? 5 : 6;
        light(rep & UP ? 5 : 7);
    } else if (KEYS[0x17] & (A | B))
        return 1;
    return 0;
}
#else
void my_keys(u8 task)
{
    s16 *t = (s16 *)(STATE + 40 * task + 8);           /* t[0]: the line; t[8] isn't used by the screen */
    int new = KEYS[0x17];
    if (!(new & (A | B))) {
        if (t[8]) {
            if (new & (UP | DOWN)) {
                t[8] = 0;
                t[0] = new & UP ? 5 : 6;
                light(new & UP ? 5 : 7);
            } else if (new & (LEFT | RIGHT)) {
                SAVE[BYTE] ^= BIT;
                value();
                COPY(1, 2);
            }
            return;
        }
        if ((new & UP && t[0] == 6) || (!(new & UP) && new & DOWN && t[0] == 5)) {
            t[8] = 1;
            light(MINE);
            return;
        }
    } else if (t[8] && !(new & B))
        return;                                        /* A does nothing here */
    ((void (*)(u8))THEIRS_P)(task);
}
#endif
