/* Firmware API of Samsung ST50 / TL100, ver 01.0630C (all addresses verified by static analysis; see HANDOFF.md). */
#ifndef FW_H
#define FW_H
typedef unsigned int u32; typedef unsigned short u16; typedef unsigned char u8; typedef int s32;
#define FW(addr, ret, args) ((ret (*) args)(addr))
#define draw_text   FW(0x805d872c, int,  (int x, int y, int attr, const char *s))   /* 5-px units, y>=0xb0 is free on the test screen */
#define fw_sprintf  FW(0x8020c5e4, int,  (char *buf, const char *fmt, ...))
#ifndef FW_NO_LIBC_NAMES
#define sprintf     fw_sprintf
#endif
#define uart_printf FW(0x8005c6fc, int,  (const char *fmt, ...))
#define fw_open     FW(0x80165120, void*,(const char *path, int mode))               /* 0 read, 1 write(existing), 9 write+create */
#define fw_read     FW(0x80047b44, int,  (void *f, void *buf, u32 n, u32 *got))     /* 0 ok, 9 eof */
#define fw_write    FW(0x80165654, int,  (void *f, const void *buf, u32 n))         /* 1 ok */
#define fw_close    FW(0x801652b8, int,  (void *f))
#define fw_malloc   FW(0x80013c54, void*,(int pool, u32 size, int a, const char *tag, int line))
#define fw_free     FW(0x800133fc, void, (int pool, void *p, const char *tag, int line))
#define q_recv      FW(0x8006c0a0, int,  (void *q, u32 *msg2, u32 ticks))              /* ThreadX-style queue receive; UI queue = UI_QUEUE */
#define fw_sleep    FW(0x8006ee5c, void, (u32 ticks))
#define fw_ticks    FW(0x8006a9a4, u32,  (void))
#define set_pal_yuv FW(0x801b228c, int, (u32 idx, u32 y, u32 cb, u32 cr, u32 alpha))   /* OSD CLUT entry = (alpha&3)<<24|Y<<16|Cb<<8|Cr, returns 0 ok */
#define FW_THREAD   FW(0x8006db9c, u8 *, (const char *name, u32 entry, u32 arg, u32 prio, u32 threshold, u32 slice, u32 start))
#define UI_QUEUE    ((void *)0x800abdcc)                                              /* UI message queue: 2-word messages {msg, param} */
#define GDI_CTX     (*(u32 **)0x8007d8ec)                                             /* [0]=surface base, [1]=h<<16|w (960x240), [2]=bpp (8) */
#ifndef FW_NO_LIBC_NAMES
#define malloc(n)   fw_malloc(0, (n), 0, "pl", 0)
#define free(p)     fw_free(0, (p), "pl", 0)
#endif
#define fw_filesize FW(0x8018faf4, u32, (const char *path))                            /* file size by path (0 if missing) */
#define fw_seek     FW(0x80055adc, int, (void *f, u32 off))
/* RGB -> Y/Cb/Cr exactly as SpectraCoreSetPalette (0x8061f734) does it */
static inline void set_pal_rgb(u32 i, u32 r, u32 g, u32 b, u32 a) {
    u32 y = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16;
    u32 cb = (u32)(((s32)(-38 * (s32)r - 74 * (s32)g + 112 * (s32)b + 128) >> 8) + 128) & 255;
    u32 cr = (u32)(((s32)(112 * (s32)r - 94 * (s32)g - 18 * (s32)b + 128) >> 8) + 128) & 255;
    set_pal_yuv(i, y & 255, cb, cr, a);
}
static inline void cache_wb(void *p, u32 n) {                                       /* write back + invalidate D-cache range */
    u32 a = (u32)p & ~15u, e = (u32)p + n;
    for (; a < e; a += 16) __asm__ volatile("cache 0x15, 0(%0)" :: "r"(a) : "memory");
    __asm__ volatile("sync" ::: "memory");
}
static inline void patch_code(u32 at, u32 op) {                                     /* one instruction of the firmware in RAM */
    *(volatile u32 *)at = op;
    __asm__ volatile("cache 0x15, 0(%0)\n sync\n cache 0x10, 0(%0)\n sync" :: "r"(at) : "memory");
}
#endif
