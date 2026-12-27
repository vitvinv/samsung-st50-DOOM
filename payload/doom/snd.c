/* Doom sound effects through the camera firmware's WAV player.
   The firmware keeps a table of 100 "wav entries" (28 bytes: +0 PCM ptr, +4 PCM bytes, +8 WAVEFORMATEX (18 B), +0x1a used flag) behind 0x801b2d1c(idx);
   DirectPlayWav(idx, 1) (0x80167118) starts a firmware thread that plays the entry (blocking inside that thread). We fill two private entries (idx 90/91) with
   16-bit mono PCM converted from the Doom lump and play one sound at a time (a new one is dropped while the previous is still running). Music: none.
   Each sound takes 3 of the firmware's 45 threads, and running out of them switches the camera off, so the player thread is started here (the same call
   DirectPlayWav makes) and no new sound starts before the last one's thread has ended. */
#define FW_NO_LIBC_NAMES
#include "../fw.h"
#include <string.h>
#include "doomtype.h"
#include "i_sound.h"
#include "w_wad.h"
#include "z_zone.h"
typedef short s16;
static const char tname[] = "DoomWav"; static u8 *thr;
static int playing(void) { return thr && *(const char **)(thr + 0x2c) == tname && *(volatile u32 *)(thr + 0x34) - 1 > 1; }   /* thread state 1 = finished, 2 = terminated; another name = slot reused */
#define FW_WAVENT  FW(0x801b2d1c, u8 *, (u32 idx))
#define PCM_MAX (96 * 1024)                      /* samples per buffer */
static s16 *pcm[2]; static int cur, ready; static u32 busy_until; static int cur_chan = -1;
int snd_played, snd_dropped;

static int play_pcm(const s16 *src_unused, u32 n, u32 rate) {
    (void)src_unused;
    int b = cur; cur ^= 1;
    u8 *e = FW_WAVENT(90 + b);
    *(u32 *)(e + 0) = (u32)pcm[b]; *(u32 *)(e + 4) = n * 2;
    u8 *f = e + 8; memset(f, 0, 18);
    *(u16 *)(f + 0) = 1; *(u16 *)(f + 2) = 1; *(u32 *)(f + 4) = rate; *(u32 *)(f + 8) = rate * 2; *(u16 *)(f + 12) = 2; *(u16 *)(f + 14) = 16;
    e[0x1a] = 1;
    cache_wb(pcm[b], n * 2); cache_wb(e, 28);
    busy_until = fw_ticks() + (n * 1000) / rate + 60;
    thr = FW_THREAD(tname, 0x80167108, 90 + b, 4, 4, 3, 1);
    snd_played++;
    return 1;
}
/* test tone used once at start-up so the user hears whether the audio path works */
void snd_beep(void) {
    if (!ready) return;
    s16 *p = pcm[cur]; u32 n = 11025 / 5;
    for (u32 i = 0; i < n; i++) p[i] = ((i / 12) & 1) ? 9000 : -9000;       /* ~460 Hz square wave */
    play_pcm(0, n, 11025);
}

static boolean S_Init(boolean use_sfx_prefix) {
    (void)use_sfx_prefix;
    pcm[0] = (s16 *)fw_malloc(0, PCM_MAX * 2, 0, "snd0", 0); pcm[1] = (s16 *)fw_malloc(0, PCM_MAX * 2, 0, "snd1", 0);
    ready = pcm[0] && pcm[1];
    /* While a sound plays the firmware posts 0xc000 with the sample position (counted in half-second pieces) as parameter, and the UI handler ORs the two and
       compares the result with its commands. The imp's growl (DSBGACT) ends 4480 = 0x1180 samples into a piece: 0xd180 = switch the camera off.
       Nobody here needs the position: both calls that post it become nops. */
    patch_code(0x800e776c, 0); patch_code(0x800e796c, 0);
    return true;
}
static void S_Shutdown(void) {}
static int S_GetSfxLumpNum(sfxinfo_t *sfx) {
    char nm[16]; snprintf(nm, sizeof nm, "ds%s", sfx->name);
    return W_CheckNumForName(nm);
}
static void S_Update(void) {}
static void S_UpdateParams(int channel, int vol, int sep) { (void)channel; (void)vol; (void)sep; }
static int S_Start(sfxinfo_t *sfx, int channel, int vol, int sep) {
    (void)sep;
    if (!ready || sfx->lumpnum < 0) return channel;
    if ((s32)(fw_ticks() - busy_until) < 0 || playing()) { snd_dropped++; return channel; }
    int len = W_LumpLength(sfx->lumpnum);
    if (len < 48) return channel;
    const u8 *d = (const u8 *)W_CacheLumpNum(sfx->lumpnum, PU_STATIC);
    u32 rate = d[2] | (d[3] << 8); u32 n = d[4] | (d[5] << 8) | (d[6] << 16);       /* header: 3, rate, length (+32 pad bytes) */
    if (rate < 4000 || rate > 48000) rate = 11025;
    if (n > (u32)len - 8) n = len - 8;
    if (n > 32) n -= 32;
    if (n > PCM_MAX) n = PCM_MAX;
    int v = vol > 127 ? 127 : vol < 0 ? 0 : vol;
    s16 *p = pcm[cur];
    for (u32 i = 0; i < n; i++) p[i] = (s16)(((int)d[8 + 16 + i] - 128) * v * 2);
    cur_chan = channel;
    play_pcm(0, n, rate);
    return channel;
}
static void S_Stop(int channel) { (void)channel; }
static boolean S_IsPlaying(int channel) { return channel == cur_chan && (s32)(fw_ticks() - busy_until) < 0; }
static void S_Cache(sfxinfo_t *s, int n) { (void)s; (void)n; }
static snddevice_t devs[] = { SNDDEVICE_SB, SNDDEVICE_PAS, SNDDEVICE_GUS, SNDDEVICE_WAVEBLASTER, SNDDEVICE_SOUNDCANVAS, SNDDEVICE_GENMIDI, SNDDEVICE_AWE32 };
sound_module_t DG_sound_module = { devs, sizeof devs / sizeof devs[0], S_Init, S_Shutdown, S_GetSfxLumpNum, S_Update, S_UpdateParams, S_Start, S_Stop, S_IsPlaying, S_Cache };
