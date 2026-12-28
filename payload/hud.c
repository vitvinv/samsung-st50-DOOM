/* DISP third-mode HUD (Doom status bar + pistol, then + empty hand). Loaded from I:\HUD.BIN by the cave bootstrap; hud_key() runs on the UI thread
   for every DISP press (cave calls it with a0=m0, a1=param, then falls into the stock stub). State machine = disp13 (see tools/make_disp13.py).
   The HUD is drawn onto the OSD plane for the live view (paint) and into YUV422 pictures by bake() (photo, quick view, movie),
   which are reached through the camera's own date-stamp functions. */
#include "fw.h"
extern const int hud_w, hud_h, hud_row0, hud_ncol;
extern const unsigned char hud_pal[], hud_bg[], hud_glyph[];
extern unsigned char hud_weapon[];       /* the weapon that is not in the picture now */
extern unsigned char hud_idx[];          /* the picture; the live fields in it are redrawn by compose() */
extern const short hud_field[][4];        /* x, y, w, h, in this order: */
enum { F_AMMO, F_HEALTH, F_LEFT, F_FACE, F_ARMOR, F_ARMS, F_RIGHT, F_KEYS, F_WEAPON };   /* F_LEFT, F_RIGHT: columns of the small ammo table (right one without its BULL row) */
#define HUD_W 320                                 /* = hud_w. A constant, so scaling needs no hardware divide (bake runs on every movie frame) */
#define MAIN_EVENT FW(0x805d44a0, void, (u32 m0, u32 param))
#define PAL0 24                                   /* HUD colour k (1..ncol) -> OSD index PAL0-1+k; 1..6 belong to the camera UI */
#define MODE (*(volatile u16 *)0x8082c408)        /* 0x2000 class = live view and recording (0x2050 record prep, 0x2061 recording), 0x1000 = playback */
static int state;                                 /* 0/1 stock presses counted, 2 next = show, 3 shown, 4 inner stock call */
static u8 hand;                                   /* weapon shown: 0 pistol, 1 empty hand */
static u32 skip_state, skip_ptr, skip_frame, skip_buf, n_low, cyc_min, cyc_max;   /* movie frames left unstamped by reason, stamped ones below 16 MB, stamp cost (CP0 Count) */
static u32 n_photo, n_photo_calls, n_view, n_view_calls, n_movie, n_movie_calls, n_repaint, movie_w, movie_h, inst;
static u8 *plane(void) { return (u8 *)(GDI_CTX[0] | 0x20000000); }   /* uncached alias: no cache ops, visible over live view */
static int okp(u32 p) { u32 q = p & 0x1fffffff; return !(p & 3) && q >= 0x1000 && q < 0x3f00000; }
static void patch(u32 addr, u32 word) {           /* replace one firmware instruction */
    volatile u32 *w = (volatile u32 *)addr;
    *w = word; __asm__ volatile("cache 0x15, 0(%0)\n cache 0x10, 0(%0)\n sync" :: "r"(w) : "memory");
}
#define JAL(f) (0x0c000000u | (((u32)(f) >> 2) & 0x3ffffff))

/* ---- OSD plane (live view) ---- */
static void paint_rect(int on, int x0, int y0, int w, int h) {
    u8 *p = plane() + (hud_row0 + y0) * 960;
    for (int y = y0; y < y0 + h; y++, p += 960)
        for (int x = x0; x < x0 + w; x++) {
            u32 v = hud_idx[y * HUD_W + x];
            if (!v) continue;
            u8 c = on ? (u8)(PAL0 - 1 + v) : 0;
            p[3 * x] = c; p[3 * x + 1] = c; p[3 * x + 2] = c;
        }
}
static void paint(int on) {
    if (on) for (int i = 0; i < hud_ncol; i++) set_pal_rgb(PAL0 + i, hud_pal[3 * i], hud_pal[3 * i + 1], hud_pal[3 * i + 2], 0);
    paint_rect(on, 0, 0, hud_w, hud_h);
}
/* partial damage (REC bar, AF frame wiped part of the HUD): put HUD pixels back only where the plane is transparent (0), so live camera widgets stay on top */
static void repair(void) {
    u8 *p = plane() + hud_row0 * 960;
    for (int y = 0; y < hud_h; y++, p += 960)
        for (int x = 0; x < hud_w; x++) {
            u32 v = hud_idx[y * hud_w + x];
            if (v && !p[3 * x + 1]) { u8 c = (u8)(PAL0 - 1 + v); p[3 * x] = c; p[3 * x + 1] = c; p[3 * x + 2] = c; }
        }
}
/* HUD really on screen now? (state stays 3 after the camera wiped the plane, e.g. after a playback preview) */
static int hud_visible(void) {
    u8 *p = plane() + hud_row0 * 960; u32 hit = 0, n = 0;
    for (int y = 0; y < hud_h; y += 5) for (int x = 0; x < hud_w; x += 5) {
        u32 v = hud_idx[y * hud_w + x]; if (!v) continue;
        n++; if (p[y * 960 + 3 * x + 1] == (u8)(PAL0 - 1 + v)) hit++;
    }
    return n && hit * 2 > n;
}

/* ---- the one drawing routine for pictures (photo, quick view, movie): a W x H frame of YUV422 (Y0 Cb Y1 Cr), rb bytes per row, uncached; W >= 640.
   Screen rows hud_row0.. of 240 map to H, full width. runs() turns one HUD row into runs of equal 32-bit words (2 pixels) holding the two HUD colours;
   put() makes the words and writes them into all the frame rows that HUD row covers: word stores only. A word with one transparent pixel takes the
   other pixel's colour. ---- */
struct run { u16 at, n; u32 w; };                 /* word offset in the frame row, length in words, colours (left | right << 8), in put() the word itself */
#define RUNS (2 * HUD_W)                          /* worst case in one HUD row: a solid run and a mixed word per HUD pixel */
static struct run photo_runs[RUNS], view_runs[RUNS], movie_runs[RUNS];   /* one per caller: they run in different threads, whose stacks are small */
static u32 runs(int hy, u32 W, struct run *run) {
    u32 n = 0, left = 0;                          /* left: colour of an even pixel waiting for its neighbour */
    const unsigned char *src = hud_idx + hy * HUD_W;
    for (u32 x = 0, at = 0; x < HUD_W;) {
        u32 v = src[x];
        u32 xe = x + 1; while (xe < HUD_W && src[xe] == v) xe++;
        u32 p = at, e = xe * W / HUD_W;           /* this HUD run covers frame pixels p..e-1 */
        x = xe; at = e;
        if (p & 1) {
            u32 l = left ? left : v, r = v ? v : left;
            if (l) run[n++] = (struct run){ p >> 1, 1, l | r << 8 };
            p++;
        }
        if (v && e - p >= 2) run[n++] = (struct run){ p >> 1, (e - p) >> 1, v | v << 8 };
        if ((e - p) & 1) left = v;
    }
    return n;
}
static void yuv_table(u32 *yuv) {                 /* per HUD colour, a word of two such pixels: RGB -> studio-range YCbCr (BT.601), as the OSD palette */
    for (int i = 0; i < hud_ncol && i < 63; i++) {
        s32 r = hud_pal[3 * i], g = hud_pal[3 * i + 1], b = hud_pal[3 * i + 2];
        u32 y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16;
        u32 cb = ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128, cr = ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128;
        yuv[i] = y | cb << 8 | y << 16 | cr << 24;
    }
}
static void put(u8 *b, u32 rb, u32 H, int hy, struct run *run, u32 n, const u32 *yuv) {
    u32 y0 = (hud_row0 + hy) * H / 240, y1 = (hud_row0 + hy + 1) * H / 240;
    if (y1 > H) y1 = H;
    for (u32 i = 0; i < n; i++) run[i].w = (yuv[(run[i].w & 63) - 1] & 0xffffu) | (yuv[(run[i].w >> 8) - 1] & 0xffff0000u);
    for (u32 y = y0; y < y1; y++) {
        u32 *row = (u32 *)(b + y * rb);
        for (const struct run *r = run; r < run + n; r++) { u32 *d = row + r->at, w = r->w, k = r->n; do *d++ = w; while (--k); }
    }
}
static void bake(u8 *b, u32 rb, u32 W, u32 H, struct run *run) {
    u32 yuv[64]; yuv_table(yuv);
    for (int hy = 0; hy < hud_h; hy++) put(b, rb, H, hy, run, runs(hy, W, run), yuv);
}
/* The movie frame is always 800x592 and has no time to spare (a new one about every 33 ms), so its runs are computed once, packed:
   at (9 bits) | n << 9 (9) | left colour << 18 (6) | right colour << 24 (6). */
#define MRUNS 11000                               /* the busiest picture needs 10054 */
#define HUD_H 84                                  /* = hud_h */
static u32 mrun[MRUNS]; static u16 mrow[HUD_H + 1];   /* mrow[hy] = first run of HUD row hy */
static volatile int movie_ready;
static void movie_build(void) {
    u32 tot = 0;
    movie_ready = 0;                              /* a frame that comes during a rebuild is left unstamped */
    if (hud_h != HUD_H) return;
    for (int hy = 0; hy < HUD_H; hy++) {
        u32 n = runs(hy, 800, movie_runs);
        if (tot + n > MRUNS) return;              /* art too detailed: no movie stamp (the log counts it as "frame" skips) */
        mrow[hy] = tot;
        for (u32 i = 0; i < n; i++) { const struct run *r = movie_runs + i; mrun[tot++] = r->at | r->n << 9 | (r->w & 63) << 18 | (r->w >> 8) << 24; }
    }
    mrow[HUD_H] = tot; movie_ready = 1;
}
static void bake_movie(u8 *b) {
    u32 yuv[64]; yuv_table(yuv);
    for (int hy = 0; hy < HUD_H; hy++) {
        u32 n = mrow[hy + 1] - mrow[hy];
        for (u32 i = 0; i < n; i++) { u32 e = mrun[mrow[hy] + i]; movie_runs[i] = (struct run){ e & 511, e >> 9 & 511, (e >> 18 & 63) | (e >> 24 & 63) << 8 }; }
        put(b, 1600, 592, hy, movie_runs, n, yuv);
    }
}

/* ---- live values: ammo = shots left (the camera's own counter), health = battery percent (the face gets hurt as it drains), armor = light on the scene,
   arms = shooting mode, SHEL = photos / videos since the HUD was loaded, RCKT = day / month, CELL = hour / minute, keys = macro, flash, self-timer ---- */
#define SHOTS (*(volatile u32 *)0x8082c19c)       /* gsUI.Capture.ulRemain, written by the live view screen */
#define SHOOT_MODE (*(volatile u8 *)0x8082c410)   /* 4 or 7: movie, SHOTS is then seconds of recording left */
#define BATT_ADC (*(volatile u16 *)0x8081d606)    /* the firmware's own last battery sample; it takes none around heavy load */
#define BATT_ICON (*(volatile u32 *)0x8082c414)   /* the camera's battery icon: 0 full, 1 = 2/3, 2 = 1/3, 3 warning */
#define BATT_STEP ((volatile u8 *)0x8000d54b)     /* calibrated ADC levels: icon to 2/3, to 1/3, to warning, power-off */
#define BATT_FULL 0xec                            /* shortcut: the highest sample seen so far, set it to what a freshly charged battery reads (adc in the log) */
#define SCENE_BV (*(volatile s32 *)0x8009d720 + *(volatile short *)0x8009d71e)   /* light, 16 per EV, LV = (bv + 4) / 16: the exposure in use (never under 65) + its error, as the photo code adds them */
#define SETTINGS (*(volatile u32 *)0x8082cbb8)    /* -> the camera's shooting settings; halfword +0xe: flash 0-3 (0 = off), self-timer 8-11, focus 12-15 (0 normal, 1 and 2 macro, 8 infinity) */
#define GET_CLOCK FW(0x8007e5e8, void, (u16 *y, u16 *mon, u16 *d, u16 *h, u16 *min, u16 *s, u16 *wd))   /* never 0x80619a08: that one SETS the clock */
static struct vals { u32 ammo, health, armor, arms, photos, videos, day, month, hour, minute, keys, look, hand; } shown;
static u32 n_video;                               /* recordings started */
/* Battery percent on the icon's own steps (66, 33, 10, 0), from a running mean over ~16 calls (1 Hz). Small rises are noise and are not shown. */
static u32 battery(void) {
    static const u8 pct[] = {100, 66, 33, 10, 0};
    static int avg; static u32 health = 100;
    int v = BATT_ADC << 8, hi = BATT_FULL << 8; u32 h = 0;
    if (!v) return health;                        /* not sampled yet */
    avg = avg ? avg + (v - avg) / 16 : v;
    if (avg >= hi) h = 100;
    else for (int i = 0, lo; i < 4; hi = lo, i++) if (avg >= (lo = BATT_STEP[i] << 8)) { h = pct[i + 1] + (pct[i] - pct[i + 1]) * (avg - lo) / (hi - lo); break; }
    if (h < health || h > health + 4) health = h;
    return health;
}
static void sprite(int f, int dx, int dy, const u8 *src, int w, int h) {   /* over field f, 0 = transparent */
    u8 *d = hud_idx + (hud_field[f][1] + dy) * HUD_W + hud_field[f][0] + dx;
    for (int y = 0; y < h; y++, d += HUD_W)
        for (int x = 0; x < w; x++, src++) if (*src) d[x] = *src;
}
static void number(int f, int dy, u32 v, int least, const u8 *digits, int w, int h) {   /* right-aligned in the field, at least so many digits */
    for (int x = hud_field[f][2] - w; (v || least > 0) && x >= 0; x -= w, v /= 10, least--) sprite(f, x, dy, digits + v % 10 * w * h, w, h);
}
static const u8 *fill(int f, const u8 *src) {      /* copy src over field f; returns the end of src */
    u8 *d = hud_idx + hud_field[f][1] * HUD_W + hud_field[f][0];
    for (int y = 0; y < hud_field[f][3]; y++, d += HUD_W)
        for (int x = 0; x < hud_field[f][2]; x++) d[x] = *src++;
    return src;
}
/* hud_glyph: 10 big digits 14x16, 10 small 4x6, 16 faces 24x31 (5 states x ahead, right, left; dead), 3 keys 7x5 (blue, yellow, red) */
#define BIG(f, v) number(f, 0, v, 1, hud_glyph, 14, 16)
#define SMALL(f, row, v, least) number(f, 6 * (row), v, least, hud_glyph + 2240, 4, 6)
static void compose(const struct vals *v) {
    static u32 drawn;                             /* weapon in the picture: the pistol at load */
    const u8 *bg = hud_bg;
    for (int f = 0; f < F_WEAPON; f++) bg = fill(f, bg);
    if (v->hand != drawn) {                       /* swap the two weapons in place: no room for a second copy */
        const short *f = hud_field[F_WEAPON]; u8 *w = hud_weapon;
        for (int y = 0; y < f[3]; y++) for (int x = 0; x < f[2]; x++, w++) { u8 *d = hud_idx + (f[1] + y) * HUD_W + f[0] + x, c = *d; *d = *w; *w = c; }
        drawn = v->hand;
    }
    BIG(F_AMMO, v->ammo); BIG(F_HEALTH, v->health); BIG(F_ARMOR, v->armor);
    SMALL(F_LEFT, 0, v->ammo, 1);
    SMALL(F_LEFT, 1, v->photos, 1); SMALL(F_RIGHT, 0, v->videos, 1);
    SMALL(F_LEFT, 2, v->day, 1);    SMALL(F_RIGHT, 1, v->month, 2);
    SMALL(F_LEFT, 3, v->hour, 1);   SMALL(F_RIGHT, 2, v->minute, 2);
    sprite(F_ARMS, v->arms % 3 * 12, v->arms / 3 * 10, hud_glyph + 2240 + (v->arms + 2) * 24, 4, 6);   /* arms 0..5 = the digits 2..7 */
    sprite(F_FACE, 0, 0, hud_glyph + 2480 + (v->health < 10 ? 15 : (100 - v->health) * 5 / 101 * 3 + v->look) * 744, 24, 31);   /* dead below 10 %: the camera's own low-battery warning is hidden */
    for (int k = 0; k < 3; k++) if (v->keys >> k & 1) sprite(F_KEYS, 0, 10 * k, hud_glyph + 14384 + 35 * k, 7, 5);
}
/* While recording nothing is rebuilt, so the face's glances are painted over the stamped face and over the one on the screen, straight from the art. */
static u32 movie_look(void) {                     /* a new one every 30 stamped frames = 1 s (30 a second are stamped, 20 of them get into the file) */
    static const u8 looks[4] = {0, 1, 0, 2};
    return shown.health < 10 ? shown.look : looks[(n_movie / 30 * 1103515245u + 12345) >> 16 & 3];   /* dead: no glances */
}
static void screen_face(u32 look) {               /* only over transparent and HUD pixels: the camera's own widgets stay on top */
    const short *f = hud_field[F_FACE]; u8 *p = plane() + (hud_row0 + f[1]) * 960 + 3 * f[0];
    const u8 *face = hud_glyph + 2480 + (shown.health < 10 ? 15 : (100 - shown.health) * 5 / 101 * 3 + look) * 744;
    const u8 *bg = hud_bg; for (int i = 0; i < F_FACE; i++) bg += hud_field[i][2] * hud_field[i][3];
    for (int y = 0; y < f[3]; y++, p += 960)
        for (int x = 0; x < f[2]; x++, face++, bg++) {
            u8 was = p[3 * x + 1], c = (u8)(PAL0 - 1 + (*face ? *face : *bg));
            if (!was || (was >= PAL0 && was < PAL0 + hud_ncol)) { p[3 * x] = c; p[3 * x + 1] = c; p[3 * x + 2] = c; }
        }
}
static void bake_face(u8 *b) {
    u32 look = movie_look();
    if (look == shown.look) return;               /* the run table has already drawn it */
    const short *f = hud_field[F_FACE];                            /* x 148, 24 wide: frame pixels 370..429, whole words */
    const u8 *bg = hud_bg; for (int i = 0; i < F_FACE; i++) bg += hud_field[i][2] * hud_field[i][3];
    const u8 *face = hud_glyph + 2480 + ((100 - shown.health) * 5 / 101 * 3 + look) * 744;
    u32 yuv[64]; yuv_table(yuv);
    for (int fy = 0; fy < f[3]; fy++, face += f[2], bg += f[2]) {
        u32 y0 = (hud_row0 + f[1] + fy) * 592 / 240, y1 = (hud_row0 + f[1] + fy + 1) * 592 / 240;
        for (u32 at = f[0] * 5 / 4; at < (u32)(f[0] + f[2]) * 5 / 4; at++) {
            u32 c[2];
            for (int i = 0; i < 2; i++) { u32 x = (2 * (2 * at + i) + 1) / 5 - f[0]; c[i] = face[x] ? face[x] : bg[x]; }
            u32 w = (yuv[c[0] - 1] & 0xffffu) | (yuv[c[1] - 1] & 0xffff0000u);
            for (u32 y = y0; y < y1; y++) ((u32 *)(b + y * 1600))[at] = w;
        }
    }
}
static void sense(struct vals *v) {
    static const u8 look[4] = {0, 1, 0, 2}; static u32 rnd;
    u32 m = SHOOT_MODE, p = SETTINGS, set = okp(p) ? *(volatile u16 *)(p + 14) : 0;
    s32 bv = SCENE_BV / 2;
    u16 t[7] = {0};
    v->ammo = SHOTS;
    if (m == 4 || m == 7) v->ammo /= 60;          /* movie: minutes left */
    if (v->ammo > 999) v->ammo = 999;
    v->health = battery();
    v->armor = bv < 0 ? 0 : bv > 100 ? 100 : bv;
    if (v->armor + 2 >= shown.armor && v->armor <= shown.armor + 2 && v->armor % 100) v->armor = shown.armor;   /* the meter trembles */
    v->arms = m == 0 ? 0 : m == 1 ? 1 : m == 4 ? 2 : m == 7 ? 3 : 4;   /* 2 Smart Auto, 3 Program, 4 movie, 5 Smart Movie, 6 a scene mode */
    v->photos = n_photo_calls; v->videos = n_video;
    GET_CLOCK(t, t + 1, t + 2, t + 3, t + 4, t + 5, t + 6);
    v->month = t[1]; v->day = t[2]; v->hour = t[3]; v->minute = t[4];
    v->keys = ((set >> 12) - 1 < 2) | (set & 15 ? 2 : 0) | (set >> 8 & 15 ? 4 : 0);
    rnd = rnd * 1103515245 + 12345; v->look = look[rnd >> 16 & 3];
    v->hand = hand;
}
static u32 tk_busy;                               /* ticks left until the last shot or take is surely done with its frames */
#define IDLE (MODE == 0x2010 && !tk_busy)
/* Re-read the values; 1 if the picture changed. Only in idle live view (and once at load): the movie thread reads the run table while recording. */
static int refresh(void) {
    struct vals now;
    if (movie_ready && !IDLE) return 0;
    sense(&now);
    const u32 *a = (const u32 *)&now; u32 *b = (u32 *)&shown, same = 1;
    for (u32 i = 0; i < sizeof now / 4; i++) { same &= a[i] == b[i]; b[i] = a[i]; }
    if (movie_ready && same) return 0;
    compose(&now);
    movie_build();
    return 1;
}

/* ---- DISP key ---- */
static void log_flush(void) {                     /* one line in I:\HUDLOG.TXT, on a DISP press when something changed; padded, the file is not truncated */
    static u32 last; static char buf[288];
    u32 sum = 1 + n_photo_calls + n_view_calls + n_movie_calls + n_repaint + shown.health + shown.armor * 128 + shown.keys * 65536;
    if (sum == last || !(n_photo_calls + n_movie_calls) || !(IDLE || MODE == 0x1010)) return;
    /* nothing taken since power-on: keep the line of the last session; not while the camera records or saves: a card write at 0x2050 killed it */
    int n = sprintf(buf, "photo %u/%u view %u/%u movie %u/%u %ux%u (baked/calls) repaints %u hooks %x skip state %u ptr %u frame %u %08x low %u osd %08x ticks %u-%u vals %u/%u adc %u icon %u mode %u bv %d set %04x",
                    n_photo, n_photo_calls, n_view, n_view_calls, n_movie, n_movie_calls, movie_w, movie_h, n_repaint, inst,
                    skip_state, skip_ptr, skip_frame, skip_buf, n_low, GDI_CTX[0], cyc_min, cyc_max, shown.ammo, shown.health, BATT_ADC, BATT_ICON, SHOOT_MODE, SCENE_BV, okp(SETTINGS) ? *(volatile u16 *)(SETTINGS + 14) : 0);
    while (n < 260) buf[n++] = ' ';
    buf[n++] = '\n';
    void *f = fw_open("I:\\HUDLOG.TXT", 9);
    if (!f) return;
    fw_write(f, buf, (u32)n); fw_close(f); last = sum;
}
/* ---- stock blocks that repeat the HUD (battery icon, photo count, movie time) are hidden while it is up: every show/hide of a block goes through SHOW_BLOCK ---- */
#define SHOW_BLOCK 0x805dcb74u
u32 block_on(u32 id, u32 on) {
    if (state != 3 || (MODE & 0xf000) != 0x2000) return on;
    id &= 0xffff;
    return id == 0x451 || id == 0x41d || (id == 0x29a && MODE == 0x2010) ? 0 : on;   /* the movie time stays while recording: the HUD's count stands still then */
}
extern void block_tramp(void);
/* entered by `j` from the first word of SHOW_BLOCK(id, on, x, y) (the second one is a nop): on = block_on(id, on), then replay both displaced words and resume at the third */
__asm__(".text\n.set noreorder\n.globl block_tramp\nblock_tramp:\n addiu $sp,$sp,-32\n sw $ra,28($sp)\n sw $a0,16($sp)\n sw $a2,20($sp)\n sw $a3,24($sp)\n jal block_on\n nop\n move $a1,$v0\n"
        " lw $a3,24($sp)\n lw $a2,20($sp)\n lw $a0,16($sp)\n lw $ra,28($sp)\n addiu $sp,$sp,32\n addiu $sp,$sp,-0x28\n lui $t9,0x805d\n ori $t9,$t9,0xcb7c\n jr $t9\n sw $s3,0x1c($sp)\n.set reorder\n");
static void block_install(void) {
    if (*(volatile u32 *)SHOW_BLOCK != 0x27bdffd8u || *(volatile u32 *)(SHOW_BLOCK + 4) != 0xafb3001cu) return;   /* addiu sp,sp,-0x28 ; sw s3,0x1c(sp) */
    patch(SHOW_BLOCK + 4, 0); patch(SHOW_BLOCK, 0x08000000u | (((u32)&block_tramp >> 2) & 0x3ffffff));
    inst |= 32;
}
static void blocks(void) {                        /* the camera draws those blocks again: hidden or back, as block_on() says. The battery is last, only it always updates the screen */
    u32 m = SHOOT_MODE;
    if (MODE == 0x2010) FW(m == 4 || m == 7 ? 0x805e6ae4u : 0x805f4674u, void, (u32 on, u32 unused, u32 value))(1, 0, SHOTS);
    FW(0x80607a58, void, (u32 on, u32 level, u32 zero))(1, BATT_ICON, 0);
}
u32 saved_ra;
void hud_post(void) { refresh(); blocks(); paint(1); fw_sleep(10); paint(1); fw_sleep(30); paint(1); }      /* repaint after the stock redraw (it erased the HUD's top-left corner when painted before it) */
extern void tramp(void);
/* returns here instead of into the stock epilogue's caller: runs hud_post, keeps v0/v1, then continues to the original return address */
__asm__(".text\n.set noreorder\n.globl tramp\ntramp:\n addiu $sp,$sp,-16\n sw $v0,0($sp)\n sw $v1,4($sp)\n jal hud_post\n nop\n lw $v0,0($sp)\n lw $v1,4($sp)\n lui $t9,%hi(saved_ra)\n lw $ra,%lo(saved_ra)($t9)\n addiu $sp,$sp,16\n jr $ra\n nop\n.set reorder\n");
void hud_key(u32 m0, u32 param, u32 sp) {
    log_flush();
    if ((MODE & 0xf000) != 0x2000) return;        /* live-view class only */
    int s = state;
    if (s == 4) return;
    if (s == 3) {                                 /* pistol -> empty hand (idle live view only: the movie table is rebuilt) -> off */
        paint(0);
        if (MODE != 0x2010 || (hand && !tk_busy)) { state = 1; blocks(); return; }
        hand |= !tk_busy;                         /* stays on screen: go on as for a show; right after a shot or a take nothing changes, its last frames still need the HUD */
    } else if (s < 2) { state = s + 1; return; }
    else if (IDLE) hand = 0;            /* a show starts with the pistol */
    u8 *p = plane();
    if (!(p[18 * 960 + 60] | p[24 * 960 + 66])) { state = 4; MAIN_EVENT(m0, param); }   /* simple screen: inner stock toggle, outer one cancels it */
    state = 3;
    u32 *slot = (u32 *)(sp + 0x2c);                  /* saved ra of the stock key handler frame -> run hud_post when it returns */
    saved_ra = *slot; *slot = (u32)&tramp;
}

/* ---- periodic hook on the UI event handler entry: re-paint the HUD when the camera wiped it (playback / quick-view return) ---- */
static u32 tk_n, tk_hid, tk_dirty, tk_mode, tk_look;   /* tk_look: the glance on the screen */
void tick(u32 m0, u32 param) {
    (void)param;
    if (m0 != 0x600 || (++tk_n & 1)) return;                         /* 10 Hz timer (0x2a00 never arrives in normal mode), look every 2nd tick = 5 Hz */
    u32 md = MODE; int back = md == 0x2010 && tk_mode != 0x2010; n_video += md == 0x2061 && tk_mode != 0x2061; tk_mode = md;
    if (md != 0x2010) tk_busy = 10; else if (tk_busy) tk_busy--;     /* 2 s without a redraw after a shot or a take: its last frames may still be in work */
    if (state != 3 || (md & 0xf000) != 0x2000) { tk_hid = 0; return; }
    if (back) blocks();                                              /* the camera may have drawn the movie time before it left the recording mode */
    u8 *p = plane();
    int vis = hud_visible(), cx = p[18 * 960 + 60] | p[24 * 960 + 66];   /* cx: a complex/menu screen is up */
    if (tk_n % 10 == 0) tk_dirty |= refresh();                       /* 1 Hz */
    if (vis && !cx && tk_dirty) { for (int f = 0; f < F_WEAPON; f++) paint_rect(1, hud_field[f][0], hud_field[f][1], hud_field[f][2], hud_field[f][3]); tk_dirty = 0; }
    if (vis && !cx) {
        u32 look = md == 0x2061 ? movie_look() : shown.look;
        repair();
        if (look != tk_look) { screen_face(look); tk_look = look; }
    }
    if (vis || cx) { tk_hid = 0; return; }
    if (++tk_hid >= 2) { tk_hid = 0; n_repaint++; paint(1); tk_look = shown.look; }         /* hidden for ~0.4 s: stock redraw is done */
}
extern void tick_tramp(void);
/* entered by `j` from 0x805d44a0 (its first word, addiu sp,sp,-0x30, is replaced; the delay slot addiu v0,0x6c00 has run): call tick(a0,a1), then replay the displaced word and resume at 0x805d44a8 */
__asm__(".text\n.set noreorder\n.globl tick_tramp\ntick_tramp:\n addiu $sp,$sp,-48\n sw $ra,40($sp)\n sw $a0,24($sp)\n sw $a1,28($sp)\n sw $a2,32($sp)\n sw $a3,36($sp)\n jal tick\n nop\n"
        " lw $a3,36($sp)\n lw $a2,32($sp)\n lw $a1,28($sp)\n lw $a0,24($sp)\n lw $ra,40($sp)\n addiu $sp,$sp,48\n addiu $v0,$zero,0x6c00\n addiu $sp,$sp,-0x30\n lui $t9,0x805d\n ori $t9,$t9,0x44a8\n jr $t9\n nop\n.set reorder\n");
static void tick_install(void) {
    if (*(volatile u32 *)0x805d44a0u != 0x27bdffd0u) return;          /* not the stock word: leave alone */
    patch(0x805d44a0u, 0x08000000u | (((u32)&tick_tramp >> 2) & 0x3ffffff));
    inst |= 1;
}

/* ---- photo: the capture date stamp 0x801c8edc(ctx, ...) is called through the cave word SPTR; stamp_hook runs it, then draws the HUD over the frame.
   frame = ctx+0x54 {buf(uncached alias), stride px, h}, usable size W=*(ctx+0x68) x H=*(ctx+0x6c), landscape when the byte at ctx+0x272 is 0. ---- */
#define SPTR_ADDR 0x805d4c80u                        /* cave data word: hook entry used by the 3 patched call sites */
extern void stamp_hook(void);
__asm__(".text\n.set noreorder\n.globl stamp_hook\nstamp_hook:\n addiu $sp,$sp,-64\n sw $ra,60($sp)\n sw $a0,40($sp)\n lw $t0,80($sp)\n sw $t0,16($sp)\n"
        " lui $t9,0x801c\n ori $t9,$t9,0x8edc\n jalr $t9\n nop\n sw $v0,36($sp)\n lw $a0,40($sp)\n jal stamp_post\n nop\n lw $v0,36($sp)\n lw $ra,60($sp)\n addiu $sp,$sp,64\n jr $ra\n nop\n.set reorder\n");
void stamp_post(u32 ctx) {
    n_photo_calls++;
    if (state != 3 || !hud_visible() || !okp(ctx) || *(u8 *)(ctx + 0x272) != 0) return;
    u32 *f = (u32 *)(ctx + 0x54), W = *(u32 *)(ctx + 0x68), H = *(u32 *)(ctx + 0x6c);
    if (!okp(f[0]) || f[1] > 8192 || f[2] > 8192 || W < 640 || W > f[1] || H < 480 || H > f[2]) return;
    bake((u8 *)f[0], f[1] * 2, W, H, photo_runs);
    n_photo++;
}

/* ---- quick view after a shot: a 960x240 YUV422 canvas (3 columns per screen pixel) is put on screen by 0x8014ac1c(canvas), which follows the
   optional date renderer (skipped when the date setting is off, so it cannot carry the HUD). Its 3 call sites are patched to canvas_show. ---- */
void canvas_post(u32 a1) {
    n_view_calls++;
    if (state != 3 || (MODE & 0xf000) != 0x2000 || !okp(a1)) return;    /* live-view class only (not playback) */
    u32 *c = (u32 *)a1;                                               /* {buf, w, h} */
    if (!okp(c[0]) || c[1] != 960 || c[2] != 240 || !hud_visible()) return;
    bake((u8 *)c[0], 1920, 960, 240, view_runs);
    n_view++;
}
u32 canvas_show(u32 canvas) { canvas_post(canvas); return FW(0x8014ac1c, u32, (u32))(canvas); }
static void canvas_install(void) {
    static const u32 sites[3] = { 0x801bbb8c, 0x801bbe00, 0x801c055c };
    for (int i = 0; i < 3; i++)
        if (*(volatile u32 *)sites[i] == JAL(0x8014ac1cu)) { patch(sites[i], JAL(&canvas_show)); inst |= 2u << i; }
}

/* ---- movie: at record start the recorder registers its date-stamp function with the Scaler, which then calls it for every frame with
   {buf(uncached alias), w, h, 0, 0, w, h} before encoding. The one registration call (jalr v0 at 0x801f3138: a1 = date setting, a2 = function)
   becomes jal movie_reg, which registers movie_post instead, always enabled. movie_post calls the camera's function itself when the setting is on. ---- */
u32 cam_cb; u8 cam_date;
extern void movie_reg(void);
__asm__(".text\n.set noreorder\n.globl movie_reg\nmovie_reg:\n lui $t9,%hi(cam_cb)\n sw $a2,%lo(cam_cb)($t9)\n lui $t9,%hi(cam_date)\n sb $a1,%lo(cam_date)($t9)\n"
        " lui $a2,%hi(movie_post)\n addiu $a2,$a2,%lo(movie_post)\n jr $v0\n addiu $a1,$zero,1\n.set reorder\n");
static u32 count(void) { u32 c; __asm__ volatile("mfc0 %0, $9" : "=r"(c)); return c; }
/* A movie frame buffer: the Scaler's own 800x592 frame, usually above 16 MB. A lower one must be a heap block (magic in front of it). Its owner does not
   matter: frames also come in blocks tagged 0x800e3628/0xf17, and refusing those left up to 4 % of the frames of a take without the HUD (2026-12-23). */
static int movie_buf(u32 ph) {
    if ((ph & 3) || ph < 0xa00000u || ph >= 0x3f00000u) return 0;
    if (ph >= 0x1000000u) return 1;
    return *(const volatile u32 *)(0x80000000u | (ph - 32)) == 0xafafafafu;
}
void movie_post(u32 ctx) {
    n_movie_calls++;
    if (cam_date && cam_cb) ((void (*)(u32))cam_cb)(ctx);
    if (state < 3) { skip_state++; return; }      /* no hud_visible(): the recording screen wipes parts of the plane until tick() repaints, the video would flicker */
    if (!okp(ctx)) { skip_ptr++; return; }
    u32 *c = (u32 *)ctx, ph = c[0] & 0x1fffffff;
    movie_w = c[1]; movie_h = c[2];
    if (!movie_ready || c[1] != 800 || c[2] != 592 || !movie_buf(ph)) {   /* other movie sizes: layout not checked */
        skip_frame++; skip_buf = c[0];
        return;
    }
    u32 t0 = count();
    bake_movie((u8 *)(0xa0000000u | ph));
    bake_face((u8 *)(0xa0000000u | ph));
    u32 t = count() - t0;
    if (!cyc_min || t < cyc_min) cyc_min = t;
    if (t > cyc_max) cyc_max = t;
    n_movie++; n_low += ph < 0x1000000u;
}
static void movie_install(void) {
    if (*(volatile u32 *)0x801f3138u != 0x0040f809u || *(volatile u32 *)0x801f313cu != 0x25e68e28u) return;   /* jalr v0 ; addiu a2,t7,-0x71d8 */
    patch(0x801f3138u, JAL(&movie_reg));
    inst |= 16;
}

int payload_main(u32 base) { (void)base; *(volatile u32 *)SPTR_ADDR = (u32)&stamp_hook; tick_install(); canvas_install(); movie_install(); block_install(); refresh(); return (int)&hud_key; }
