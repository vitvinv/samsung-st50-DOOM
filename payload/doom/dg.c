/* Doom (doomgeneric) platform layer for the Samsung ST50 payload system.
   payload_main (runs once, inside the TELE handler): sets up arena + own stack, runs doomgeneric_Create (WAD load etc.), then installs the resident hook.
   hook_c (every message reaching the test-mode dispatcher): 0x2a00 (30 Hz) = one doomgeneric_Tick, key messages -> key events. While Doom runs all messages are consumed. */
#define FW_NO_LIBC_NAMES
#include "../fw.h"
#include <stdio.h>
#include <string.h>
#include "doomgeneric.h"
#include "doomkeys.h"
#include "doomtype.h"
#include "i_video.h"
#include "doomstat.h"
#include "m_controls.h"
#include "p_local.h"
#include "d_player.h"
#include "v_video.h"
extern int setjmp(void *); extern void longjmp(void *, int);
extern unsigned int exit_env[12]; extern int exit_env_valid, exit_code;
extern char dlog[]; extern u32 dlog_n; extern char dline[];
extern int arena_init(u32); extern u32 arena_free(void);
extern u32 call_on_stack(void *fn, u32 arg, void *top);
extern char hook_entry[], off_entry[], __image_end[]; extern void snd_beep(void); extern int snd_played, snd_dropped;
extern boolean palette_changed;
#define PATCH_ADDR 0x806459a0u

static u8 *plane;
static u8 *stack_lo; static u32 stack_hi;
static int running, hooked;
static u32 last_end, frames, t_start, t_first_tick, tick_t, img;
static char buf[96];

/* ---- DG_* ---- */
void DG_Init(void) {}
void DG_SleepMs(uint32_t ms) { fw_sleep(ms); }
uint32_t DG_GetTicksMs(void) { return fw_ticks(); }
void DG_SetWindowTitle(const char *t) { (void)t; }

#define KQ 32
static u16 kq[KQ]; static u32 kw, kr;
static void kpush(int pressed, u8 key) { kq[kw++ % KQ] = (pressed << 8) | key; }
int DG_GetKey(int *pressed, unsigned char *key) {
    if (kr == kw) return 0;
    u16 v = kq[kr++ % KQ]; *pressed = v >> 8; *key = v & 255; return 1;
}
static u32 dmax;                 /* recent max duration of one Doom tick (ms): key messages are only seen after a tick returns, so repeat gaps stretch by this much */
struct hk { u32 msg; u8 key; u32 expire; int down; u8 cur; u32 last; u32 n; };
static struct hk hk[] = { {0x103, KEY_UPARROW}, {0x104, KEY_DOWNARROW}, {0x105, KEY_LEFTARROW}, {0x106, KEY_RIGHTARROW},
                          {0x101, KEY_FIRE}, {0x108, KEY_USE}, {0x10a, KEY_RSHIFT}, {0x109, KEY_ENTER}, {0x107, KEY_ESCAPE}, {0x10e, 'y'} };

/* ---- aiming without a mouse ----
   In play, LEFT/RIGHT do not send arrow keys: every message (tap or autorepeat) adds a fixed turn to the player's angle,
   growing with the number of consecutive messages (tap = 4 deg, a hold ramps up to ~30 deg per message), spread over the next ticks.
   Holding the fire button snaps the view to a shootable monster within +-15 deg (P_AimLineAttack rays). */
#define DEG(d) ((int)(d) * (int)ANG1)
static int turn_pend;
static int in_play(void) {
    return gamestate == GS_LEVEL && !menuactive && !demoplayback && !paused && players[consoleplayer].mo && players[consoleplayer].health > 0;
}
static void turn_step(int dir, u32 n) {
    static const u8 tbl[] = { 10, 22, 40 };
    turn_pend += dir * DEG(tbl[n > 2 ? 2 : n]);
}
static void turn_apply(void) {
    if (!turn_pend) return;
    if (!in_play()) { turn_pend = 0; return; }
    int a = turn_pend / 2; if (!a) a = turn_pend;
    turn_pend -= a; players[consoleplayer].mo->angle += (angle_t)a;
}
static int fire_down;
static void aim_assist(void) {
    if (!fire_down || !in_play()) return;
    mobj_t *mo = players[consoleplayer].mo;
    for (int i = 0; i <= 20; i++) {
        int k = (i + 1) / 2, sg = (i & 1) ? 1 : -1;            /* 0, +1, -1, +2, -2 ... steps of 1.5 deg */
        angle_t an = mo->angle + (angle_t)(sg * k * (DEG(1) + DEG(1) / 2));
        P_AimLineAttack(mo, an, 16 * 64 * FRACUNIT);
        if (linetarget) { mo->angle = an; return; }
    }
}
static void key_msg(u32 msg, u32 t) {
    for (u32 i = 0; i < sizeof hk / sizeof hk[0]; i++) if (hk[i].msg == msg) {
        if ((msg == 0x105 || msg == 0x106) && in_play()) {
            hk[i].n = (hk[i].last && (u32)(t - hk[i].last) < 520) ? hk[i].n + 1 : 0; hk[i].last = t;
            turn_step(msg == 0x105 ? 1 : -1, hk[i].n); continue;
        }
        int cont = hk[i].last && (u32)(t - hk[i].last) < 520;   /* a follow-up message = autorepeat of a held button */
        hk[i].last = t;
        u32 win = cont ? 250 + (dmax > 250 ? 250 : dmax) : 160;
        if (!hk[i].down) { u8 k = hk[i].key; if (msg == 0x109 && !menuactive) k = 'n'; if (msg == 0x10e && !menuactive) k = 'b'; /* in game: TELE = next weapon, DEL = previous */ hk[i].cur = k; if (msg == 0x101) fire_down = 1; kpush(1, k); hk[i].down = 1; hk[i].expire = t + win; } else hk[i].expire = t + win;
    }
}
static void key_expire(u32 t) {
    for (u32 i = 0; i < sizeof hk / sizeof hk[0]; i++) if (hk[i].down && (s32)(t - hk[i].expire) > 0) { kpush(0, hk[i].cur); if (hk[i].msg == 0x101) fire_down = 0; hk[i].down = 0; }
}


/* OSD hardware: the top 2 bits of the 8-bit index select a blend level (verified on camera, PAL2 test) -> only indices 0..63 are opaque.
   So Doom's 256 colours are median-cut to 63 colours + black at index 0, and the blit goes through lut[]. */
static u8 lut[256];
static void quantize(void) {
    static u8 ord[256]; static int bs[65], be[65];
    int nb = 1; bs[0] = 0; be[0] = 256;
    for (int i = 0; i < 256; i++) ord[i] = i;
    while (nb < 63) {
        int best = -1, bscore = 0, bch = 0;
        for (int b = 0; b < nb; b++) {
            if (be[b] - bs[b] < 2) continue;
            int mn[3] = {255, 255, 255}, mx[3] = {0, 0, 0};
            for (int k = bs[b]; k < be[b]; k++) {
                int c[3] = { colors[ord[k]].r, colors[ord[k]].g, colors[ord[k]].b };
                for (int j = 0; j < 3; j++) { if (c[j] < mn[j]) mn[j] = c[j]; if (c[j] > mx[j]) mx[j] = c[j]; }
            }
            int rr = (mx[0] - mn[0]) * 2, rg = (mx[1] - mn[1]) * 3, rb = (mx[2] - mn[2]);
            int ch = rg >= rr && rg >= rb ? 1 : rr >= rb ? 0 : 2, rng = ch == 1 ? rg : ch == 0 ? rr : rb;
            int sc = rng * (be[b] - bs[b]);
            if (sc > bscore) { bscore = sc; best = b; bch = ch; }
        }
        if (best < 0) break;
        int a = bs[best], e = be[best];
        for (int i = a + 1; i < e; i++) {                 /* insertion sort by channel */
            u8 v = ord[i]; int kv = bch == 0 ? colors[v].r : bch == 1 ? colors[v].g : colors[v].b, j = i - 1;
            while (j >= a && (bch == 0 ? colors[ord[j]].r : bch == 1 ? colors[ord[j]].g : colors[ord[j]].b) > kv) { ord[j + 1] = ord[j]; j--; }
            ord[j + 1] = v;
        }
        int m = (a + e) / 2; be[best] = m; bs[nb] = m; be[nb] = e; nb++;
    }
    int pr[64], pg[64], pb[64], np = 1; pr[0] = pg[0] = pb[0] = 0;   /* entry 0 is NOT used (reserved, see below) */
    for (int b = 0; b < nb; b++) {
        int r = 0, g = 0, bl = 0, n = be[b] - bs[b];
        for (int k = bs[b]; k < be[b]; k++) { r += colors[ord[k]].r; g += colors[ord[k]].g; bl += colors[ord[k]].b; }
        pr[np] = r / n; pg[np] = g / n; pb[np] = bl / n; np++;
        if (np == 64) break;
    }
    /* black is a colour key on this hardware (pure black / index 0 shows the live view): lift every colour by 10 and never use index 0 */
    for (int i = 1; i < np; i++) { pr[i] = pr[i]; set_pal_rgb(i, 10 + pr[i] * 245 / 255, 10 + pg[i] * 245 / 255, 10 + pb[i] * 245 / 255, 0); }
    for (int i = 0; i < 256; i++) {
        int bd = 0x7fffffff, bi = 1;
        for (int j = 1; j < np; j++) {
            int dr = colors[i].r - pr[j], dg = colors[i].g - pg[j], db = colors[i].b - pb[j];
            int d = 2 * dr * dr + 4 * dg * dg + 3 * db * db;
            if (d < bd) { bd = d; bi = j; }
        }
        lut[i] = bi;
    }
    set_pal_rgb(0, 10 + pr[lut[0]] * 245 / 255, 10 + pg[lut[0]] * 245 / 255, 10 + pb[lut[0]] * 245 / 255, 0);
}

void DG_DrawFrame(void) {
    if (palette_changed) {
        quantize();
        palette_changed = 0;
    }
    const u32 *s = (const u32 *)DG_ScreenBuffer;
    for (int y = 0; y < 200; y++) {
        int o = y + y / 5;                                  /* 200 -> 240 rows: every 5th source row is shown twice (also restores Doom's 4:3 pixel aspect) */
        u32 *d = (u32 *)(plane + o * 960);
        for (int x = 0; x < 80; x++) {
            u32 v = s[y * 80 + x];
            u32 p0 = lut[v & 255], p1 = lut[(v >> 8) & 255], p2 = lut[(v >> 16) & 255], p3 = lut[v >> 24];
            d[0] = p0 * 0x010101u | (p1 << 24);
            d[1] = p1 * 0x0101u | (p2 * 0x01010000u);
            d[2] = p2 | ((p3 * 0x010101u) << 8);
            d += 3;
        }
        if (y % 5 == 4) memcpy(plane + (o + 1) * 960, plane + o * 960, 960);
    }
    cache_wb(plane, 240 * 960);
}

/* ---- log ---- */
static void savelog(void) {
    void *f = fw_open("I:\\DOOMLOG.TXT", 9); if (!f) f = fw_open("I:\\DOOMLOG.TXT", 1);
    if (f) { fw_write(f, dlog, dlog_n); fw_close(f); }
}
static void status(const char *s) { draw_text(0x10, 0xd0, 1, s); }

/* ---- Doom runs on its own stack, exits via longjmp ---- */
static u32 tick_fn(u32 unused) {
    (void)unused;
    turn_apply(); aim_assist();                          /* on Doom's own (big) stack */
    if (setjmp(exit_env) == 0) { exit_env_valid = 1; doomgeneric_Tick(); exit_env_valid = 0; return 0; }
    exit_env_valid = 0; return 1;
}
static u32 create_fn(u32 unused) {
    (void)unused;
    static char *argv[] = { "doom", "-iwad", "I:\\DOOM.WAD", "-mb", "8", 0 };
    if (setjmp(exit_env) == 0) { exit_env_valid = 1; doomgeneric_Create(5, argv); exit_env_valid = 0; return 0; }
    exit_env_valid = 0; return 1;
}

extern int saveStringEnter, saveSlot, saveCharIndex; extern char savegamestrings[10][24]; extern char *savegamedir;
static int named;
/* no keyboard: when the save menu asks for a description and it is empty, fill in "GAME n" so that Enter (TELE) saves */
static void autoname(void) {
    if (!saveStringEnter) { named = 0; return; }
    if (named) return;
    named = 1;
    if (savegamestrings[saveSlot][0] == 0) {
        char *d = savegamestrings[saveSlot]; d[0] = 'G'; d[1] = 'A'; d[2] = 'M'; d[3] = 'E'; d[4] = ' '; d[5] = '1' + saveSlot; d[6] = 0; saveCharIndex = 6;
    }
}

/* ---- black box: what the camera was doing before a crash ----
   Every 10 s one line goes to DOOMLOG.TXT. An assert or CPU exception (HALT_CB) and any switch-off (App_PowerOff) also show their reason on the screen. */
#define UI_USED   (*(volatile u32 *)((u32)UI_QUEUE + 0x10))     /* messages waiting; 600 = assert "Host queue overflowed" */
#define BATT_ADC  (*(volatile u16 *)0x8081d606u)
#define IRQ_MASK  FW(0x80074ee8, u32, (u32 mask))
#define PATCH_OFF 0x8000e070u
#define IS_RAM(p) ((p) >= 0x80000000u && (p) < 0x84000000u && !((p) & 3))
static u32 beat_t, tick_max, q_max, thr_min = 99, seen[4], nseen;
static u32 threads(u32 *in_doom) {                    /* free threads of the firmware's 45; in_doom = saved sp of the thread stopped inside a Doom tick */
    u32 *th = *(u32 **)(0x8007674cu + 0xdc4), left = *(u32 *)(0x8007674cu + 0x11b4), n = 0;
    for (; left; left--, th += 0x1104 / 4) { n += th[13] - 1 < 2; if (in_doom && th[2] - (u32)stack_lo < 256 * 1024) *in_doom = th[2]; }
    return n;
}
static u32 pool_free(u32 pp) {
    u32 p = *(u32 *)pp, n = 0, irq = IRQ_MASK(0);
    for (u32 b = IS_RAM(p) ? *(u32 *)(p + 0x4c) : 0, sz; IS_RAM(b) && (sz = *(u32 *)(b + 4) & ~1u) && IS_RAM(b + sz); b += sz) if (!(*(u32 *)(b + sz + 4) & 1)) n += sz;
    IRQ_MASK(irq); return n;
}
static void beat(u32 t) {
    if (t - beat_t < 10000 || dlog_n > 65000) return;
    beat_t = t;
    dlog_n += snprintf(dlog + dlog_n, 250, "%u s frames %u map %d-%d state %d tick %u ms queue %u threads %u mem %u %u adc %u sounds %d %d msg %x %x %x %x\n", (t - t_start) / 1000, frames,
        gameepisode, gamemap, gamestate, tick_max, q_max, thr_min, pool_free(0x800a9b88), pool_free(0x800a9b8c), BATT_ADC, snd_played, snd_dropped, seen[0], seen[1], seen[2], seen[3]);
    tick_max = q_max = 0; thr_min = 99;
    savelog();
}
static int dying;
u32 hook_c(u32 msg) {
    if (!running) return dying;
    u32 t = fw_ticks();
    if (UI_USED > q_max) q_max = UI_USED;
    if (msg != 0x2a00 && msg != 0x600 && (msg & 0xff00) != 0x100 && msg != 0x1b00 && msg != 0x6100) seen[nseen++ & 3] = msg;   /* not the timers, keys, end of a sound */
    if (msg == 0x2a00) {
        key_expire(t);
        autoname();
        if (last_end && t - last_end < 8) return 1;     /* backlog of timer messages queued while a slow tick ran: drop it so the UI queue (and key messages) never saturate */
        tick_t = t;
        int quit = call_on_stack(tick_fn, 0, (void *)stack_hi);
        tick_t = 0;
        if (quit) {
            running = 0; savelog();
            snprintf(buf, sizeof buf, "DOOM EXIT %d - LOG SAVED", exit_code); status(buf);
            return 1;
        }
        { u32 n = threads(0); if (n < thr_min) thr_min = n; }
        beat(t);
        last_end = fw_ticks();
        { u32 d = last_end - t; dmax = d > dmax ? d : dmax - dmax / 16; if (d > tick_max) tick_max = d; }
        frames++;
        return 1;
    }
    if ((msg & 0xff00) == 0x100) key_msg(msg, t);
    return 1;
}

/* The firmware ends every failed assert and CPU exception in the handler at HALT_CB, which switches the camera off without a word.
   All other switch-offs (button, battery, lens error, USB) go through App_PowerOff. Tell the reason first, then let it. */
#define HALT_CB (*(volatile u32 *)0x800754c4u)
extern void M_WriteText(int x, int y, char *s); extern void I_FinishUpdate(void);
static u32 fw_halt, words_stack[2048] __attribute__((aligned(8)));
static char words[512];
__attribute__((noinline)) static u32 count(void) { u32 c; __asm__ volatile("mfc0 %0, $9" : "=r"(c)); return c; }
__attribute__((noinline)) static u32 irq_on(void) { u32 sr; __asm__ volatile("mfc0 %0, $12" : "=r"(sr)); return (sr & 7) == 1 && (sr & 0xff00); }
static void one_second(void) { u32 t = count(); do if (irq_on()) fw_sleep(50); while (count() - t < 81000000u); }   /* where sleeping is not possible it returns at once */
static u32 last_words(u32 secs) {
    u32 sp = 0, n = strlen(words), busy = tick_t ? fw_ticks() - tick_t : 0;
    n += snprintf(words + n, 200, "FRAMES %u MAP %d-%d TICK %u\nTHREADS %u QUEUE %u ADC %u\nSOUNDS %d DROPPED %d\nMSG %x %x %x %x\nIN", frames, gameepisode, gamemap, busy,
                  threads(&sp), UI_USED, BATT_ADC, snd_played, snd_dropped, seen[0], seen[1], seen[2], seen[3]);
    for (u32 k = 0; sp && sp < stack_hi && k < 8; sp += 4) {     /* return addresses inside Doom: where a tick that never ends hangs */
        u32 a = *(u32 *)sp; if (a - img - 8 >= (u32)__image_end - img || (a & 3)) continue;
        u32 op = *(u32 *)(a - 8); if (op >> 26 == 3 || (op & 0xfc00003f) == 9) n += snprintf(words + n, 10, k++ == 4 ? "\n%x" : " %x", a - img);
    }
    for (u32 i = 0; i < secs; i++) {                  /* drawn every second: Doom's thread may still finish its frame over the text */
        palette_changed = 0; V_RestoreBuffer(); memset(I_VideoBuffer, 0, 320 * 140); M_WriteText(4, 4, words); I_FinishUpdate();
        if (!i && irq_on() && dlog_n < 65000) {
            dlog_n += snprintf(dlog + dlog_n, 500, "%s\n", words);
            if (threads(0)) FW_THREAD("DoomLog", (u32)savelog, 0, 4, 4, 3, 1); else savelog();     /* its own thread: a card that no longer answers must not keep the camera on */
        }
        one_second();
    }
    return 0;
}
static int on_halt(const char *msg, const char *file, u32 line) {
    if (running) {
        u32 pc = *(u32 *)0x80075530u;
        running = 0; dying = 1;
        snprintf(words, 260, "CAMERA HALT. TAKE A PHOTO\n%.36s\n%.30s %u\nPC %x IMG %x\nBAD %x CAUSE %x\n", msg ? msg : "", file ? file : "", line, pc, pc - img, *(u32 *)0x8007552cu, *(u32 *)0x80075534u);
        call_on_stack(last_words, 20, words_stack + 2040);     /* the caller's stack may be nearly full; a line wider than the screen ends the whole text */
    } else if (dying) for (int i = 0; i < 25; i++) one_second();   /* a second assert while the first is on the screen */
    return ((int (*)(const char *, const char *, u32))fw_halt)(msg, file, line);
}
void on_off(u32 arg, u32 ra) {                        /* from off_entry in glue.S */
    if (!running) return;
    running = 0; dying = 1;
    snprintf(words, 260, "CAMERA SWITCHES OFF\nASKED BY %x ARG %x\n", ra, arg);
    call_on_stack(last_words, 5, words_stack + 2040);
}
static void patch_j(u32 at, void *to) { patch_code(at, 0x08000000u | (((u32)to >> 2) & 0x3ffffff)); }

int payload_main(u32 base, u32 entry_sp) {
    u32 old = *(volatile u32 *)PATCH_ADDR;
    u32 *ctx = GDI_CTX;
    if ((old >> 26) != 2 || *(u32 *)(PATCH_OFF + 4) != 0x27bdffe0 || ctx[1] != 0x00f003c0 || ctx[2] != 8) { status("DOOM: BAD STATE"); return 1; }
    plane = (u8 *)ctx[0];
    if (!arena_init(14u << 20)) { status("DOOM: NO MEMORY"); return 2; }
    stack_lo = fw_malloc(0, 256 * 1024, 0, "dstk", 0);
    void *dummy = fw_malloc(0, 16, 0, "dmy", 0);
    if (!stack_lo || !dummy) { status("DOOM: NO STACK"); return 3; }
    stack_hi = ((u32)stack_lo + 256 * 1024 - 64) & ~7u;
    *(volatile u32 *)(entry_sp + 0x5c) = (u32)dummy;            /* keep this buffer alive after return */
    /* sanity: size, header, seek to the directory and read its first entry (verifies fw_seek semantics) */
    {
        u32 sz = fw_filesize("I:\\DOOM.WAD"); u8 h[12], e[16]; u32 got = 0;
        void *w = fw_open("I:\\DOOM.WAD", 0);
        if (!w || !sz) { status("DOOM: NO I:\\DOOM.WAD"); return 5; }
        int r1 = fw_read(w, h, 12, &got); u32 n = *(u32 *)(h + 4), dir = *(u32 *)(h + 8);
        int r2 = fw_seek(w, dir); got = 0; int r3 = fw_read(w, e, 16, &got);
        fw_close(w);
        int okname = 1; for (int i = 8; i < 16; i++) if (e[i] && !((e[i] >= '0' && e[i] <= '9') || (e[i] >= 'A' && e[i] <= 'Z') || e[i] == '_')) okname = 0;
        snprintf(buf, sizeof buf, "WAD sz=%d n=%d dir=%d %.8s r=%d%d%d g=%d", sz, n, dir, (char *)e + 8, r1, r2, r3, got);
        status(buf);
        if (h[0] != 'I' || h[1] != 'W' || n < 100 || n > 5000 || !okname || got != 16) return 6;
    }
    t_start = fw_ticks();
    {                                                   /* keep the end of the old log: Doom may be started again before anyone reads why it crashed */
        u32 sz = fw_filesize("I:\\DOOMLOG.TXT"), got = 0; void *f = fw_open("I:\\DOOMLOG.TXT", 0);
        if (f) { if (sz > 24000) fw_seek(f, sz - 24000); fw_read(f, dlog, 24000, &got); fw_close(f); dlog_n = got; }
    }
    status("DOOM LOADING...");
    int bad = (int)call_on_stack(create_fn, 0, (void *)stack_hi);
    savelog();
    if (bad) { snprintf(buf, sizeof buf, "DOOM INIT FAIL %d: %.40s", exit_code, dline); status(buf); return 4; }
    { extern int angleturn[3]; angleturn[0] = 720; angleturn[2] = 720; }   /* no slow-turn ramp: a tap now turns ~20 deg, a hold ~140 deg/s */
    { extern int detailLevel, screenblocks; extern void R_SetViewSize(int, int); detailLevel = 0; R_SetViewSize(screenblocks, 0); }   /* low detail: ~1/3 less render work */
    savegamedir = "";                                   /* saves go to I:\\doomsavN.dsg (no directories on the card side) */
    snd_beep();                                          /* audible self-test of the firmware WAV path */
    key_nextweapon = 'n'; key_prevweapon = 'b';
    img = base; fw_halt = HALT_CB; HALT_CB = (u32)&on_halt;
    running = 1;
    beat_t = fw_ticks();
    patch_j(PATCH_OFF, off_entry); patch_j(PATCH_ADDR, hook_entry);
    return 0x600d;
}
