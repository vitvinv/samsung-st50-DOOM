# Doom-interface HUD overlay for the Samsung ST50 (TL100) — status, architecture, how to continue

Last updated 2026-12-27. Written for an agent that takes over this work. Read `HANDOFF.md` §1 (goal, user rules) first; this file
documents everything about the HUD project (HANDOFF.md §5ae–§5aj is the chronological research log behind it).

## 0. Rules that apply to every step (from the user)

- Talk to the user in **Russian**; code, commands, search queries and every file in the repo are **English**.
- Never modify `originals/`; work on copies in `work/`. Never commit or publish Samsung firmware, manuals, `DOOM.WAD`, `*.elf/*.bin`
  (see `.gitignore`). The camera serial number is not stored in the repo any more; do not write it anywhere.
- **Flashing:** the user flashes themselves; you only stage `D123.elf` on the SD card and **warn about the brick risk first**. Flash needs
  external power. Procedure: camera off, `D123.elf` in the card root, hold WIDE+OK, press PLAY for ~1 s, LED blinks, camera powers
  off by itself, then Setup -> Reset. After a hang: pull the battery. Rollback images: `work/ST50_D123/rollback/D123_keys_current.elf`
  (the pre-HUD build) and `work/ST50_D123/d123.elf` (stock).
- Never delete assets: move them to an archive folder (`work/card_archive/<date>/` for card files). Do not use `rm` on user data.
- Keep instructions to the user short and unambiguous, one step per line.
  Full absolute Windows paths, one per line, when pointing at files. Close each turn with the question and its choices.
- The drive letter of the card depends on which card is in use (`D:` for the first one, `E:` for the second, in use since December 2026): look for `HUD.BIN` in the
  root. The commands below write `E:`. After writing to it: `cmp` the copy, `fsutil dirty query E:` must say
  "NOT Dirty"; the user must switch the camera off before removing the card (a dirty volume once gave "card error"; `chkdsk <letter>: /f` fixed it).
- `python -I -X utf8` for any Python that reads untrusted files. Temp files go to the session scratchpad.

## 1. What works today (all verified on the real camera, 2026-12-14)

The camera boots **normally** (no key combo). In live view the DISP (Info/Up) button cycles four screens:
`[stock complex info screen, stock simple screen, simple screen + Doom HUD with the pistol, the same with an empty hand]`. The HUD is the Doom status bar (AMMO, HEALTH,
ARMS, Doomguy face, ARMOR, small ammo table; what each shows: §6) with the pistol above it, drawn on the hardware OSD plane 0 over the live view.

| Feature | Status |
|---|---|
| HUD on live view (third DISP mode) | works, with live numbers (§6) |
| HUD re-painted after the camera wiped it (playback / return to shooting) | works (10 Hz tick hook) |
| HUD baked into the saved JPEG (landscape 4000x3000), with or without date stamp | works (SDC10016..22 checked) |
| HUD shown on the 1-second quick-view after a shot | works; canvas hook at `0x8014ac1c` ran (`view 1/1`, 2026-12-22). The user also saw the HUD there when the old hook never ran (`view 0/0`, date off): it reaches that screen another way too (which one: not checked) |
| Doom itself (test mode, TELE loads `PAYLOAD.BIN`) | works with the HUD firmware (user confirmed) |
| Portrait photos | NOT handled (bake is skipped when `ctx+0x272 != 0`) |
| Live numbers: ammo = shots left, health = battery %, face hurt as the battery drains | photo count and minutes in movie mode work on camera; health showed a constant 100 until 2026-12-27 (wrong source, §6); since the fix the user sees it drop |
| Empty hand (`PUNGA0`) instead of the pistol: one more DISP press; idle live view only, then photos and video carry it | works on camera: live view, photo (SDC17790), video (SDC17791) |
| HUD on again after power-on, without pressing DISP | NOT done, needs a re-flash (§6) |
| HUD in video recordings (800x592) | full-size HUD drawn in-camera on every frame (§4.2). Variant `HUD_v47g`: 217/217 frames. First port in `payload/hud.c`: 214/221 (7 frames without HUD, cause not proven), HUD-off video clean (2026-12-22). With a precomputed run table: **417/417 frames**, log `movie 645/645`, no skips, stamp 7.8-17.6 ms; a 60 s take: 1215/1215, `movie 1843/1843` (2026-12-22) |
| Log `I:\HUDLOG.TXT` (one line, on a DISP press when something changed) | photo / quick-view / movie counters, installed hooks |

Movie gap (fixed 2026-12-25): some takes flickered because single frames went into the AVI without any HUD (never a part of
it): SDC17793 15 of 384, SDC17797 5 of 162, SDC17795 1 of 114, five other takes none. The camera puts frame buffers anywhere in the heap, sometimes
below 16 MB, and `movie_buf()` accepted a low buffer only if the Scaler owned it (`0x802484a0`/tag `0x114`). Movie frames also live in blocks of
other owners (`0x800e3628`/`0xf17` is in the STAMP logs and was the first callback's buffer of one take), so those frames were skipped. Now any
buffer with the heap magic `0xafafafaf` 32 bytes in front of it is stamped. The log prints `skip ...` for refused frames and `low N` = stamped frames
below 16 MB. The skip counters of the takes above were lost (the log was rewritten after the next power-on; it no longer is before a new
photo or take), so the link to exactly those frames is inferred. On the camera: SDC17803-17807
(pistol) have the HUD on all 1085 frames, log `movie 1674/1674`, no skips, `low 50`. The OSD surface in normal mode is `0x80c46120`.

Known cosmetic warts: a brief flash of the complex screen on the DISP press that shows the HUD (double stock toggle); the HUD covers the
date stamp (bottom-right, photo and movie) because it is painted after the date. Movie sizes other than 800x592 get no HUD.

## 2. Repository / file map

Tracked in git: `HANDOFF.md`, `HUD.md`, `MANIFEST.md`, `payload/*.c|.S|.h|build.py|link.ld`, `tools/*.py` (since 2026-12-15 the `.gitignore`
rule un-ignores `tools/*.py`). Everything with `*.bin *.elf *.wad`, `work/`, `originals/`, `payload/build/` is local only.

| Path | What |
|---|---|
| `payload/hud.c` | **the HUD payload** (all logic: state machine, painting, `bake()` for photo / quick view / movie, tick hook, log) |
| `payload/fw.h` | firmware API macros (open/read/write/close/malloc/sleep/sprintf/set_pal_rgb/cache_wb ...) |
| `payload/crt0.S`, `link.ld`, `build.py` | self-relocating payload runtime + build (zig cc, MIPS32 LE, `-G0 -fno-pic -msoft-float`, no libc) |
| `payload/doom/`, `payload/emu/emu.py` | the Doom port (`doomgeneric.patch` = our change to the upstream sources) and its emulator test |
| `tools/make_disp14.py` | builds the firmware: patches `keys/D123.elf` -> `disp15/D123.elf` (+ `.cave` blob) |
| `tools/make_hud_img.py`, `tools/gen_hud_data.py` | HUD art from `DOOM.WAD` -> `work/hud/*` -> `payload/build/hud_data.c` |
| `tools/test_disp14.py`, `tools/test_stamp14.py` | unicorn emulator tests (cave bootstrap + payload; photo / quick view / movie pictures) |
| `tools/make_bootlogo.py`, `tools/make_keys.py` | the two stages before it: stock `d123.elf` -> `bootlogo/D123.elf` -> `keys/D123.elf`. All other stages, probes and the PC-side `hud_video.py` were removed on 2026-12-27; they are in the history of the local `master` branch |
| `work/ST50_D123/keys/D123.elf` | base firmware = stock + boot logo + test-mode key probe + SD loader (TELE) — input of make_disp14 |
| `work/ST50_D123/disp14/D123.elf` | **the firmware currently on the camera** (flashed once) |
| `work/ST50_D123/disp15/D123.elf` | its successor of 2026-12-27, **not flashed yet**: only the cave differs (§4.1). Rollback = `disp14` |
| `work/ST50_D123/keys/DOOM_PAYLOAD.BIN` | Doom payload (555 252 B); must be `PAYLOAD.BIN` on the card for Doom |
| `work/hud/HUD.BIN` | built HUD payload (copy to card root as `HUD.BIN`) |
| `work/hud/{hud_idx.bin,hud_pal.bin,hud_meta.txt,hud_weapon.bin,hud.png}` | HUD art: 320x84 indices, 40-colour palette, meta `320 84 156 40` |
| `work/probe/` | probe logs (`STAMP_v6_*.TXT`) and crops of photos used while reverse engineering |
| `work/card_archive/2026-12-14/` | files moved off the SD card (old logs/dumps, the N1 probe payload) |
| `work/ST50_D123/carve/app_merged.elf` | stock firmware flattened by vaddr (static analysis helper input; see scratchpad `mipsrefs.py` idea: find lui/addiu refs to a string) |
| zword-mcp binary id `3b7b184f1afb1376ce6a9eb8b832f25de4dc58536fd337c72176ddc6d3e661e6` | stock `d123.elf` loaded in the disassembler MCP (decompile is partial/low confidence; the xref index is incomplete, use raw lui/addiu search) |

SD card layout (root, files read by the camera): `D123.elf` (only for flashing), `HUD.BIN` (normal-mode payload, max 128 KiB: the cave
reads 0x20000 bytes), `DOOM.WAD` (retail IWAD, 11 159 840 B), `PAYLOAD.BIN` (**must be the Doom payload**; any probe payload that is
copied there silently replaces Doom — restore afterwards), `HUDLOG.TXT` (log, rewritten).

## 3. Build, test, deploy (run from the repo root)

```
# art (only when the HUD picture changes)
python -I -X utf8 tools/make_hud_img.py work/wad/DOOM.WAD work/hud
python -I -X utf8 tools/gen_hud_data.py work/hud payload/build/hud_data.c
# payload
python -I -X utf8 payload/build.py payload/hud.c,payload/build/hud_data.c work/hud/HUD.BIN
# tests (the arguments are positional)
python -I -X utf8 tools/test_disp14.py work/ST50_D123/disp15/D123.elf.cave work/hud/HUD.BIN payload/build/HUD.BIN.elf   # expects: BAD FILE OK, OK, TICK OK, BUSY OK
python -I -X utf8 tools/test_stamp14.py work/ST50_D123/disp15/D123.elf work/hud/HUD.BIN payload/build/HUD.BIN.elf      # expects: OK, BAKE OK, NO-HUD OK, CANVAS OK, MOVIE OK, GLANCE OK, VALUES OK, FIELDS OK, HAND OK, LOW BUFFER OK
# firmware (only when the cave / table / patched jal sites change; then the user must re-flash)
python -I -X utf8 tools/make_disp14.py work/ST50_D123/keys/D123.elf work/ST50_D123/disp15/D123.elf
# deploy a payload-only change: no flash needed
cp work/hud/HUD.BIN E:/HUD.BIN && cmp work/hud/HUD.BIN E:/HUD.BIN && fsutil dirty query E:
```

Payload-only iteration (the normal loop): edit `payload/hud.c` -> build -> run both tests -> copy `HUD.BIN` to the card -> user inserts the
card, powers on, presses DISP until the HUD shows, does the experiment, waits 3 s, presses DISP once more (this writes `HUDLOG.TXT`), powers off,
returns the card -> read `HUDLOG.TXT`/photos/videos. The cave is full (63/63 code words); do not grow it. Everything new goes into the
payload, which patches RAM at run time (see 4.4) — so no new flash is needed for most work.

Emulator caveats (unicorn): `mem_write` into code that was already executed does not invalidate translated blocks — use a code hook that
sets PC instead (see `test_disp14.py`); the tests stub firmware calls by address (malloc/open/read/write/close/sleep/sprintf/set_pal).

## 4. Architecture

### 4.1 Firmware patch (flash once; `tools/make_disp14.py`, 297 changed bytes vs `keys`)
- **Key table** `0x8020db9c` (16 words, one stub per key id). Entry 3 (DISP, message 0x103, key id 3) -> our cave `0x805d4b7c`; all other
  changed entries -> the stock stub `ORIG_UP` `0x805d4b68`. The cave sits in the freed debug-print stubs of slice 3
  (`0x805d4b7c..0x805d4c94`). **Code in slice 2 (`0x802e8xxx`, dead UART-monitor handlers) does not run in normal mode** — never put caves there
  (all early hangs came from that). Test mode still works because the `keys` stage (TELE loader in slice 2) is untouched.
- **Cave = bootstrap only.** First DISP press: open `I:\HUD.BIN`, `malloc(0x30000)`, read (<=128 KiB), close, D-cache writeback + I-cache invalidate
  (`cache 0x15` / `0x10`), 64 KiB-align, call the payload entry (crt0 self-relocates), keep the returned function pointer `PTR`
  (`0x805d4c84`). Every DISP press: `jalr PTR` with `a0=m0 (s1), a1=param (s2), a2=sp`, then `j ORIG_UP` (the stock handler always runs).
  If `I:\HUD.BIN` is missing the cave falls through to stock behaviour. The build on the camera (`disp14`) takes the memory first and never gives it back in
  that case: 192 KiB per DISP press. `disp15` opens first, closes the file when there is no memory, and keeps a do-nothing function as `PTR` when the file is empty.
- **Damaged `HUD.BIN`:** the last word of the file is a hash of all words before it (`build.py`). `crt0.S` checks it before anything else and, if it is wrong,
  returns a do-nothing function: DISP stays stock until the next power-on. Works with both caves; a damaged first sector (the check itself) is not caught.
- **Stamp stub** in the cave (`stamp` label): the two `jal 0x801c8edc` sites (`0x801c0f3c`, `0x801e45d4`, patched at flash time) point to it. It
  loads `SPTR` (`0x805d4c80`) and jumps there: the real function until the payload puts its `stamp_hook` in (`disp14`: zero = the real function).

### 4.2 Payload `payload/hud.c` (runs on the camera UI thread; loaded at a 64 KiB-aligned malloc address)
- `payload_main(base)`: sets `SPTR`, installs the tick, canvas and movie hooks (4.4), returns `&hud_key`.
- `hud_key(m0, param, sp)`: called at every DISP press. Gate: mode halfword `*(u16*)0x8082c408 & 0xf000 == 0x2000` (live view class).
  State machine `state`: 0/1 = stock presses counted, 2 = next press shows the HUD, 3 = HUD shown, 4 = inner stock call in progress.
  Show: look at the plane pixels `[row18,col60] | [row24,col66]` — non-zero means the stock complex screen is up. If the simple screen is
  up, call the UI handler `0x805d44a0(m0,param)` once (`state=4`): the inner stock toggle plus the outer stock press cancel out, so the
  camera ends on the simple screen. Then `paint(1)` is run **after** the stock redraw by replacing the saved `ra` of the stock frame
  (`*(sp+0x2c)`) with `tramp`, which calls `hud_post` (3 repaints with `fw_sleep(10)/(30)` between) and returns to the real `ra`.
  Press while `state==3`: `paint(0)`; with the pistol in idle live view (`0x2010`) set `hand=1` and go on as for a show (the next
  `refresh()` swaps the weapon rectangle and rebuilds the movie table), otherwise `state=1` and the stock handler proceeds (HUD off).
  A show from the off state starts with the pistol again.
- `paint(on)`: OSD plane 0 = `*(u32*)GDI_CTX[0] | 0x20000000` (uncached alias; `GDI_CTX = *(u32**)0x8007d8ec`), 960x240, 8 bit/pixel,
  **3 columns per 320x240 screen pixel**. HUD image 320x84 at plane rows 156..239, index 0 = transparent (not written), colour k (1..40) ->
  OSD index `PAL0-1+k` with `PAL0 = 24`; palette via `set_pal_rgb(idx, r, g, b, 0)` (BT.601 studio range). Never write beyond 960x240.
- `hud_visible(&hit,&n)`: samples every 5th opaque HUD pixel on the plane (440 points) and says "visible" if > 50 % match. Used to decide
  whether to bake: the camera wipes the plane in playback while `state` stays 3.
- **One drawing routine** for every picture (YUV422 `Y0 Cb Y1 Cr`, studio range, W >= 640): HUD pixel (hx,hy) -> frame pixels x in
  `[hx*W/320,(hx+1)*W/320)`, rows `[(156+hy)*H/240,(157+hy)*H/240)`. `runs()` turns a HUD row into runs of equal 32-bit words (2 pixels) holding two HUD
  colours, `put()` makes the words and writes them into all frame rows of that HUD row (word stores only; a word with one transparent pixel takes the
  other's colour). `bake()` = both, for photo and quick view. The movie (`bake_movie`) takes its runs from a table rebuilt when a value changes (10054 runs at most,
  4 B each) and uses the same `put()`. Per movie frame in the emulator: 35.9k stores, 780k instructions (V47: 873k; first port without table: 1028k).
  A new movie frame reaches the callback about every 33 ms (30 per second; the file is 20 fps).
- Photo: `stamp_hook` (asm) -> real `0x801c8edc(ctx)` -> `stamp_post(ctx)`: if `state==3` and `hud_visible()` -> `bake`. Frame: `*(u32*)(ctx+0x54)` =
  buffer (uncached alias), `+0x58` stride in pixels (4024), `+0x5c` height; usable size `W=*(ctx+0x68)=4000`, `H=*(ctx+0x6c)=3000`; orientation byte
  `ctx+0x272` (0 = landscape). 1:1 with the JPEG.
- Movie: at record start the recorder registers its date-stamp function with the `Scaler` filter, which calls it for every frame before encoding with
  `ctx = {frame (uncached alias), 800, 592, 0, 0, 800, 592}`. The single registration call (`jalr v0` at `0x801f3138`, a1 = the camera's date setting,
  a2 = its function `0x801c8e28`) is patched to `jal movie_reg`, which registers `movie_post` instead, always enabled. `movie_post` calls the camera's
  function when the date setting is on, then bakes the HUD if `state==3` (no `hud_visible()`: the recording screen wipes parts of the OSD plane).
- Quick-view canvas: the 960x240 YUV422 picture of the post-shot review (`{+0 buf, +4 960, +8 240, ...}`, `Y` at even bytes, row stride 1920 B,
  3 columns per screen pixel) is put on screen by `0x8014ac1c(canvas)`. Its 3 call sites (`0x801bbb8c`, `0x801bbe00`, `0x801c055c`) are patched **at run
  time** to `canvas_show`: `canvas_post(canvas)`, then the real function. Painted only if `state==3`, mode class 0x2xxx, 960x240 and the HUD visible.
  The date renderer `0x801c8d20` before it is skipped when the date stamp is off, so it cannot carry the HUD.
- Tick hook: see 4.4. `tick(m0,param)`, on every 2nd `0x600` message (5 Hz), if `state==3` and mode class 0x2xxx: refill transparent holes in a visible
  HUD (`repair`), and if no complex-screen pixels and the HUD not visible for 2 consecutive checks (~0.4 s): `paint(1)`.
- `log_flush()` writes one padded line to `I:\HUDLOG.TXT` on a DISP press if a counter changed: `photo baked/calls`, `view`, `movie` + last movie size,
  repaints, hook bits (1 tick, 2/4/8 canvas sites, 16 movie), then `skip state/ptr/frame` (movie calls left unstamped: HUD off, bad context pointer,
  unexpected size or buffer address + that buffer) and `ticks min-max` (CP0 Count per movie stamp, about 80.6 per microsecond).
  Only in idle live view and photo playback, and not within 2 s after a shot or a take (`IDLE`): a card write at `0x2050` killed the camera. In the same 2 s
  DISP leaves the HUD as it is (no weapon change, not off, no new movie table): the last frames may still be in work.

### 4.3 Facts about the camera that the code relies on (all observed on hardware unless marked)
- UI event handler `0x805d44a0(m0, param)` (called by the UI loop `0x800aadbc`); frame 0x30, saved `ra` at `sp+0x2c`, epilogue `0x805d45a0`.
  Key events `m0=0x100`, `param` = key id: SMART 0x0b, PLAY 0x0d, UP/DISP 3, DOWN(macro) 4, LEFT 5, RIGHT 6, MENU 7, OK 8, TELE 9, WIDE 0x0a,
  shutter half 2 / full 1, DEL 0x0e, power 0x8d. Never swallow key events (the stock info screens then stop cycling); never loop or block inside the
  handler (key scanning stops until it returns); `draw_text` from the UI thread hangs it; file I/O (open/read/write/close) from the UI thread is fine.
- Timers in **normal mode**: `m0=0x600` about every 100 ms (10 Hz; ~300 per 30 s) — the only periodic message. The 30 Hz `0x2a00` tick of test mode does
  **not** arrive in normal mode. Other messages seen: 0x2200 (very frequent), 0xc000, 0x1b00, 0x6100, 0x9a00, 0x9b00, 0x5c00, 0x800, 0xd200, 0x1a00.
- Mode halfword `0x8082c408` (= `G+0x50c` with the UI global block `G = 0x8082befc`): shooting live view `0x2010`; during a shot `0x2050`, then `0x2060`, then back to `0x2010`;
  `0x2100` seen once in the timeline when the user returned from playback (cause not investigated); playback of photos `0x1010`; test mode `0xe000..0xe400`. Strings `MODE_TYPE_STILL_CAP / STILL_PLAY / MOVIE_CAP /
  MOVIE_PLAY / VIEW` exist in the firmware (mode type enum); recording a movie is `0x2061`.
- OSD: only plane 0 is the OSD surface (the "16 planes" block at `0x80af48c0` is not 16 OSD planes). The top 2 bits of an OSD index select the
  blend level over the live view (0..63 opaque, 64..127 slightly, ... ); alpha in the CLUT word has no visible effect. Index 0 is transparent in practice.
  Indices 1..6 are used by the camera UI; the HUD uses 24..63 (no collision observed). The physical LCD is rotated 90 degrees against the plane.
- Date imprint paths: `0x801c8d20` draws the date into the 960x240 screen canvas (quick-view; not called when the date stamp is off); `0x801c8edc(ctx)` draws it into the photo frame
  (landscape/portrait via `ctx+0x272`, corner via `(*cfg>>4)&3`, `cfg=0x801e1a0c(0x2f)`, bit0 = date on, `u16 cfg+2` = 500 = grid width). The photo's date is
  an 8x blocky 500x375 grid, yellow with a dark-yellow outline, bottom right. (`0x80103498` and `0x801c8284` were tested and never fire.)
- Firmware API addresses used: open `0x80165120(path,mode)` (9 = write+create), read `0x80047b44(f,buf,n,&got)`, write `0x80165654`, close `0x801652b8`,
  malloc `0x80013c54(pool=0,size,0,tag,line)`, free `0x800133fc`, sleep `0x8006ee5c(ticks)`, ticks `0x8006a9a4`, sprintf `0x8020c5e4`,
  `set_pal_yuv 0x801b228c`, cfg getter `0x801e1a0c(id)`, uart_printf `0x8005c6fc` (trace via UART only; the user has no UART).
- ThreadX-like RTOS, MIPS32 little endian, 64 MB DDR2, KSEG0 `0x80000000` / uncached KSEG1 alias `|0x20000000`. Firmware image = 4 embedded ELF
  slices at file offsets `[0x100e40, 0x1c0240, 0x335b70, 0x648884]` (`make_disp14.py` has the VA<->file mapping helper).

### 4.4 Run-time code patching (no re-flash needed)
`payload_main` patches RAM instructions of the running firmware and flushes caches (`cache 0x15` writeback-invalidate D, `cache 0x10` invalidate I, `sync`):
1. `tick_install`: first word of `0x805d44a0` (`addiu sp,sp,-0x30`, checked before patching) -> `j tick_tramp`. The delay slot (`addiu v0,zero,0x6c00`) is
   executed; `tick_tramp` saves `ra,a0..a3`, calls `tick`, restores, repeats `addiu v0,0x6c00` and `addiu sp,-0x30`, then `jr 0x805d44a8`.
2. `canvas_install`: three `jal 0x8014ac1c` words -> `jal canvas_show` (checked before patching; a plain C function, the callee takes one argument).
3. `movie_install`: `jalr v0` at `0x801f3138` (and the following `addiu a2,t7,-0x71d8`, checked) -> `jal movie_reg`; the delay slot still loads a2.
Use the same technique for any new hook: verify the original word, patch one word, flush, count calls in the log.

## 5. Lessons / pitfalls
- A probe must hook the function that *actually runs*: three of five stamp probes hooked functions that never fire. Always log call counts and
  write the log at a DISP press (UI thread file I/O works), and make sure the rewrite condition covers every counter you added (a log that is
  only rewritten when an old counter changes looks empty).
- The status of the hook (`inst=1`, word `27bdffd0`) and a message histogram in the log answered "does the tick arrive?" in one run — repeat this pattern.
- The HUD must be painted after the stock redraw (post-return trampoline) or its top-left pixels are erased.
- Test-mode-only facts do not transfer to normal mode (30 Hz tick, slice-2 caves, `draw_text`).
- Compile flags: `-msoft-float -G0 -fno-pic`; no libc; 64-bit division and floating point need helper code (see `payload/doom/libc.c`). Keep payloads small
  (HUD.BIN is 62 KB; with bss it ends at 0x1dd40 of a 0x1e000 limit).

## 6. Live numbers (2026-12-22, battery source fixed 2026-12-27)

- `make_hud_img.py` emits the picture (default 50 / 100%), the live fields empty (`hud_bg`), big and small digits, 16 faces and 3 keys (`hud_glyph`), all in one
  40-colour palette. Five game colours are fixed in it (yellow of digits and key, blue): too few pixels to win a place, they came out pink and grey.
- `refresh()` reads shots left `*(u32*)0x8082c19c` (`gsUI.Capture.ulRemain`, written by the live view screen at `0x80648fc8`) and the battery
  (`battery()`, below), redraws the fields in `hud_idx` and rebuilds the movie
  run table. Called at load, on showing the HUD and once a second from `tick`, **only in idle live view (`0x2010`)**: values are frozen during a video take; only the face moves there (§6.0).
- `HUDLOG.TXT` ends with `vals ammo/health adc N icon N mode N bv N set XXXX`. To verify on the camera: the two values against the camera's own counter and battery icon.

Movie mode (mode byte `0x8082c410` = 4 or 7): `0x8082c19c` is not a shot count but the seconds of recording left (the stock screen formats it as
HH:MM:SS in `0x805e6ae4`), so `refresh()` shows **minutes** there (added 2026-12-22, seen on camera; `HUDLOG.TXT` now ends with `mode N`).
Battery: `0x805d60b8` was the wrong source. It returns property 0x12d = last DCF folder and file number (100 and 7807 = `100SSCAM/SDC17807`), so health was
always 100. The real one: the monitor `0x806113ac` (called from a UI timer, skips heavy load) stores its last 8-bit ADC sample in `*(u16*)0x8081d606` and compares it with calibrated levels
at `0x8000d548` (this camera: icon to 2/3 below 0xd7, 1/3 below 0xd2, warning below 0xcd, power-off below 0xc2). The icon itself is `*(u32*)0x8082c414`
(0 full, 1, 2, 3 warning; set by messages 0x184/0x183/0x182). `battery()` averages the sample over ~16 s and maps it on the same steps to 100/66/33/10/0 %.
"Full" is 0xec, the highest sample seen so far (power-on value in `RAMF_v13.BIN`): correct it from the `adc` of a freshly charged battery.
Stock blocks that repeat the HUD are hidden while it is up (2026-12-27, confirmed by the user on the camera): battery icon (layout 0x451, two bars cover 66..33 %, so it looks
fuller than the number), photo count (0x41d) and movie time left (0x29a). Every show/hide of a layout goes through `0x805dcb74(id, on, x, y)`; `block_install()` patches
its first two words in RAM and `block_on()` turns `on` off for these ids in live view and recording (the movie time only in idle live view; not in playback). `blocks()` lets
the camera draw them again when the HUD comes or goes: `0x805e6ae4` time, `0x805f4674` count, `0x80607a58` battery. The low-battery warning icon is hidden with the battery.
Old photos and movies: neither the EXIF/MakerNote/APP15 data nor the AVI headers hold a battery value. `tools/restamp_hud.py in.AVI out.AVI health=N armor=N ...` redraws the
whole bar on the PC; the values must come from elsewhere (2026-12-27: SDC17809..17842 estimated from the shooting times, 100 % at 17808, 30 % at the end).
The camera clock runs about 3 h ahead of the PC (file times on the card).

### 6.0 The other fields (2026-12-27; checked against the EXIF of SDC17843..17847; ARMOR following the light seen by the user on the camera; ARMS 2, 5, 6 and the dead face: emulator only)

| Field | Shows | Source |
|---|---|---|
| ARMS 2..6 | shooting mode: 2 Smart Auto, 3 Program, 4 movie, 5 Smart Movie, 6 a scene mode (7 never lit) | mode byte `0x8082c410` = 0, 1, 4, 7, other; `0x80670378` makes it from the mode key message |
| ARMOR | light on the scene, 0..100 | (`*(s32*)0x8009d720` + `*(s16*)0x8009d71e`) / 2: the exposure in use, which stops at 65..266, plus its error, the same sum the camera writes to the photo as `IBv` (`IEs` is the error). LV = (bv + 4) / 16, so 0 % = LV 0 (dark), evening room 25-50 %, 100 % = LV 12.5 (cloudy day). The exposure alone (`0x8000e8bc`) never read under 32 %. Changes under 3 % are not shown |
| keys | blue macro, yellow flash, red self-timer | settings block `*(u32*)0x8082cbb8`, halfword +0xe: bits 12-15 focus, 0-3 flash, 8-11 timer. Blue = focus 1 or 2, the rule of the stock macro icon (`0x805f32c8`; 0 normal, 8 infinity); the others when not 0 (flash 0 = off) |
| SHEL a / b | photos / videos since the HUD was loaded (first DISP press) | `n_photo_calls`, `n_video` (mode becomes 0x2061) |
| RCKT, CELL | day / month, hour / minute | `0x8007e5e8(7 pointers)`. **`0x80619a08` SETS the clock, never call it** (`0x80619a44` is the camera's getter, it corrects a bad year) |
| face | glances left and right at random, dead below 10 % battery. While recording `bake_face()` paints a new glance over the stamped face every 30 stamped frames, about 1 s (seen on camera 2026-12-29 in SDC17853, then still every 20 frames), and `screen_face()` paints the same glance on the screen (both seen on camera 2026-12-29, SDC17855; stamp cost 618058-1062010 ticks in `HUDLOG.TXT`, 628608-1082539 before the screen face) | the camera's low-battery warning is hidden, this replaces it |

`tick()` does not redraw for 2 s after the mode was not `0x2010`: the last frames of a take may still be stamped. Memory: bss end 0x1dd40 of the allowed 0x1e000, so new
art needs room first; the two weapons are swapped in place (`hud_weapon` holds the one not shown). Movie table: 10054 runs of 11000 for the busiest picture.

### 6.1 Not done: HUD on after power-on

Nothing of ours runs until the first DISP press (the cave is hooked in the DISP key table), and RAM is lost on power-off. It needs a new cave entered
from the UI event handler `0x805d44a0` (timer messages), which waits ~7 s for the card, loads `HUD.BIN` and lets the payload hook DISP and show itself.
That is a re-flash of code that runs on every boot.

**Recovery (read from the code 2026-12-22, not tested on a broken build):** re-flashing from the card (WIDE+OK+PLAY, `disp14/D123.elf`) was used
after the early DISP-press hangs, where the camera still booted. The message loop `0x800aadbc` gives messages to the boot handler `0x800aa690` while
bit 0 of `*(u16*)(*0x8000328c + 2)` is clear, and to the UI handler `0x805d44a0` only after it is set. The card flasher (`0x8017a9a4(3)`) is called
from the boot handler (`0x800aad58`, `0x800aad98`), so code hooked into the UI handler cannot run before or during a card flash, even if it is broken.
Without a flash: starting `state` at 2 would make the first DISP press show the HUD instead of the third.

## 7. Task B — the same HUD stamped into video (done 2026-12-22, see §4.2)

What had blocked it: the payload used `$gp` as a scratch register and our own hooks overwrote it mid-loop (`HANDOFF_VIDEO.md` §10; `build.py` now
forbids `$gp`). **The rest of this section is research history, superseded.**

### 7.0 Original research plan

Goal (user): when recording video, the HUD is burned into the recorded frames, like the photo bake. Nothing about video has been probed yet; this is a research plan.

Leads in the firmware (strings are in `notes/d123_strings_n5.txt`; file offset + 0x80000000-ish mapping: use zword `find_string`, then raw lui/addiu refs because the xref index is incomplete):
- Source files: `Zcam/Zmovie/Movie/MovieCapId.c`, `Zcam/Zmovie/Commands/AppMovie.c`, `Zcam/Zmovie/Still/Encoder.c`, `Zcam/Zmovie/Services/ApsAv.c`, `ApsAvi.c`,
  `ApsEditMovie.c`, `ApsSnapshot.c`, `Zcam/Services/DirectMovie/ApsAvAudio.c`, `Zcam/Services/VideoStabilizer/ApsVideoStabilizer.c`, plus `Zcam/Api/ApiOsd.c`, `Zcam/Commands/AppOsd.c`.
  Strings `DoVideoRecording_Destroy 1..4` (at `0x8021e380`, referenced from `0x8066720c`), `DirectAviFileOpen`, `MJPEG`/`mjpeg`, `bVideoTrimmingProcessing`, `EditMovie`.
- Mode enum strings `MODE_TYPE_MOVIE_CAP` (at file offset 0x672d4 / `0x120798`) and `MODE_TYPE_MOVIE_PLAY`: find the code that prints/uses them to learn the mode halfword value of movie capture.
  The movie-mode live view is probably in the `0x3xxx` or `0x2xxx` class; the existing gate `(mode & 0xf000) == 0x2000` may or may not match — measure it first.
- Questions to answer, in this order (each by a small payload probe that logs to `STAMP.TXT`, exactly like the stamp probes):
  1. What is the mode halfword while the movie live view is up and while recording (add it to the state timeline; `tick` already records mode changes while `state==3`)? Does the OSD HUD stay on screen during recording?
     (The OSD plane is not part of the recorded video — a photo only got the HUD because the bake wrote into the capture frame.)
  2. Where does a recorded frame come from? Candidates: a per-frame callback of the encoder path (`Zmovie/Still/Encoder.c`, `ApsAv*.c`), the video input frame buffer
     (YUV422/YUV420, size 640x480 / 1280x720 depending on the setting), or the JPEG/H.264 encoder input. Find the function that submits a frame to the encoder and hook its
     `jal` site at run time (same method as `canvas_install`): log `a0..a3` and the first words behind each pointer for a few frames, find a pointer that looks like
     `{buf, w, h, stride}`, verify the pixel format with marker stripes (as in probe #5: paint a stripe, record a clip, look at the first frame).
  3. Cost: video runs at ~30 fps; drawing the HUD into each frame must be cheap. A 640x480 YUV422 frame needs ~84*2 rows of word stores per frame — precompute the HUD
     as a ready YUV422 strip (and an opacity mask) once, then `memcpy`/blend per frame; time it (`fw_ticks`) and log the worst case.
  4. Is the frame buffer written by hardware (DMA) after our write? (The photo frame was safe because the date renderer wrote into the same buffer.) Cache coherence: write through
     the uncached alias or `cache_wb` the strip.
- Decide with the user: HUD only while the movie live view shows it (third DISP mode in movie mode), same toggle as photos. The key-table hook already receives DISP in every mode;
  `hud_key` only gates on the live-view class — extend the gate to the movie-capture class once its value is known, and give movie mode its own `state`.
- Remember: audio/video encoder latency and file-size limits are unknown; test with short clips, and keep a rollback `D123.elf` ready if a hook is added in the firmware (prefer run-time patches).

### 7.1 Findings so far (2026-12-19, hardware probes; logs in `work/probe/`, git-ignored)
- Workflow now: camera on USB shows up as `E:` (card is the camera's own 3.9 GB FAT32 card). Copy `HUD.BIN`, `cmp`, `fsutil dirty query E:`.
- Movies are AVI: MPEG-4 part 2 (XVID) 800x592 @20 fps (also 640x480, 320x240), adpcm_ms audio. Mode halfword `0x8082c408` = `0x2061` while recording. The OSD plane is NOT recorded.
- Size table at `0x8066cac4` (mode 0: 800x600, 1: 640x480, 2: 320x240, 5: 720x480) -> `0x801e0e6c` -> `0x801ca604` -> command RPC `0x8016de34(dev, cmd, a, b)` (synchronous queue request, cmd `0x1009` = set size). The RPC log during a recording shows only setup commands and a status poll (`0xfffffff4`, ~4000 calls) - no per-frame command, so the encoder runs on its own.
- Queue traffic (hooked at entry of kernel `q_recv 0x8006c0a0` / `q_send 0x80070f60`, probe V3/V4): the only ~29 Hz frame stream is raw sensor frames 1344x504 (module 0x80141xxx, buffers 0xa3d037c0 / 0xa3e923c0, grey/Bayer-like, before the ISP). Frames for the encoder do not go through any queue.
- RAM snapshot taken 5 s after a recording (`RAMF.BIN`, 63 MB): the region `0x01900000..0x03c00000` holds YUYV (YUV422) 800x592 images (stride 1600 B, 947,200 B per frame) - these are the pre-encoder frames (ring of ~39 buffers). Their ring order and the signal "frame complete" are NOT known yet; the encoder start is hardware/driver driven.
- Do NOT write to the card while recording (a 1 MB/tick RAM dump starved the AVI writer: recording stopped, camera hung and reset). Dumps must wait until the recording is over.
- OSD repair: the camera wipes parts of the plane (AF frame, REC bar); `repair()` restores HUD pixels only where the plane is 0 (user: good enough).
- Fallback used before that (`tools/hud_video.py`, now only in the git history): stamps the same HUD on a recorded movie on the PC (ffmpeg overlay, same geometry as the photo bake: full width, rows 156..239 of 240).
- Next ideas for in-camera stamping: (a) poll the 39 ring buffers from a high-priority thread (detect "last row changed" = frame complete) and draw the HUD into YUYV rows 385..591 before the encoder reaches them; (b) find the ISP/encoder interrupt handler and hook it; (c) find where the encoder gets its buffer address (hardware register write).

### 7.2 Session 2 additions (2026-12-20) — details in `HANDOFF_VIDEO.md` §9
- **Wait ~5–7 s after power-on before pressing DISP** (the camera is still booting; pressing earlier can switch it off). Put this in every instruction block.
- Never write to the SD card during record preparation/recording (`md == 0x2050` / `0x2061`): even our 100-byte diagnostic snapshots froze the camera at `0x2050`.
- The camera has its own per-frame **video date-stamp callback**: `DirectMovieGetRecorderEnableDateStamp` → `0x8022bf50` → sets the `Scaler` node (id `0xa`, fields +0x158 enable / +0x15c callback); the app calls it at `0x801f3124..0x801f313c` with callback `0x801c8e28`. Hooked and verified safe (V48: 193 calls in a 9.6 s recording, `ctx = {frame_buf, 800, 592, 0, 0, 800, 592, …}`, frame buffer = uncached alias of the same 800×592 ring). Drawing the full HUD with `vstamp` inside that callback froze the camera at record start (V47); the staircase test V49 (`work/hud/HUD_v49.BIN`) died at the first DISP (early press) and is **untested** — retest with the boot wait first.
- Session-2 sources/binaries: `work/hud_v38m…v49.c`, `work/hud/HUD_v38m…v49.BIN` (git-ignored). `payload/hud.c` stayed V38b. Best working build = V35 (`work/hud/HUD_v35.BIN`, byte-identical rebuild `HUD_v35_rebuilt.BIN`).

## 8. Open items / ideas (not requested)
- Portrait photos: bake with the rotated geometry (`ctx+0x272`), HUD along the long edge or rotated.
- Remove the date-stamp overlap (draw the HUD before the date in `stamp_hook` / `movie_post`, if the date should stay visible).
- HUD for the other movie sizes (640x480, 320x240, 720x480): their frame layout in the date callback is not checked.
- Remove the brief complex-screen flash (find the stock info-screen state variable; `S[0xc8]` at `*(u32*)0x800a9a70` is NOT it in live view).
- Commit hygiene: nothing from `work/`, no `*.bin/*.elf/*.wad`; docs and `payload/`, `tools/*.py` only.

See also `HANDOFF_VIDEO.md` (movie stamping: history, measurements, root cause of the freezes in §10).
