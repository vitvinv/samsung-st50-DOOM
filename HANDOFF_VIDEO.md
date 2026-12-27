# Video HUD stamping — handoff (2026-12-19/20)

Read `HANDOFF.md` (project overview) and `HUD.md` (HUD architecture, build/test) first. This file only covers the **movie stamping** work done after commit `e6fb41f`,
its current state, the measurements, and the open problem (the camera shuts down / freezes with the newest builds).

> **Session 2 update (2026-12-20, tested again 2026-12-22): read §9 first.** It answers most of the §7 open problem
> (the erratic "dies at the first DISP" was the camera still booting; V40's early freeze was our own SD-card snapshots during
> `0x2050`; stamping during recording remains the blocker) and documents the **camera's own per-frame video date-stamp callback**
> (`0x801c8e28`, enabled by `DirectMovieGetRecorderEnableDateStamp`), which is a safe hook point: the callback fires once per
> recorded frame with `{frame_buf, 800, 592, ...}` (V48, 193/193 calls, recording OK). The untouched V38b code in `payload/hud.c`
> was NOT changed in session 2; the last build put on the card is V49 (`work/hud/HUD_v49.BIN`, staircase stamp in that callback,
> results not yet read — the user pressed DISP too early after power-on again and the camera switched off; retest with the boot wait).

Language rules of this project: talk to the user in **Russian**; code, repo docs and searches in English. Never write the camera serial number anywhere.
Never commit/publish Samsung firmware, manuals or DOOM.WAD (`.gitignore` covers `*.bin,*.fw,*.elf,work/,originals/,firmware/,manuals/,*.wad` …; only `tools/*.py` are tracked from tools).
Never modify `originals/`. Never delete user assets (move to an archive folder). **Warn about brick risk before any firmware flash and never flash without the user's explicit go**
(the firmware on the camera, `work/ST50_D123/disp14/D123.elf`, has not changed this whole stretch: only `HUD.BIN` on the SD card changes, so none of the runs below risked a brick).

> **Update 2026-12-22: solved — read §10 first.** The freezes came from the payload using `$gp`; the movie stamp is now part of `payload/hud.c`
> (`HUD.md` §4.2). Sections 1–9 are history; their write-volume / row-position explanations and the description of the "current code" are obsolete.

## 1. Goal

The camera (Samsung ST50 = TL100, Zoran COACH-11M MIPS32 LE, ThreadX-like RTOS) shows a Doom-style HUD (status bar + pistol) as a 3rd DISP screen on the OSD plane.
It is already baked into **photos** (committed, verified on hardware). Task now: the same HUD must be **stamped into recorded movies inside the camera**:

* in (almost) every video frame, no flicker  — user wants *no* lag at all and **the correct scale** (HUD as wide as on the LCD, i.e. full 800 px width, ~207 rows at the bottom of the 800x592 frame;
  the first working version stamped a half-size HUD, which is also visible on the camera's own live preview and looked like "the HUD shrank").
* The user chose "search inside the camera" over a PC-only fallback (the PC fallback `tools/hud_video.py` was removed on 2026-12-27, see the git history).

## 2. How the user and the camera are driven (practical)

* Camera over USB mass storage shows up as `E:` (3.9 GB FAT32; can take up to ~1 min to appear). Files on it: `D123.elf` (the firmware image, do not touch), `HUD.BIN` (the payload, loaded by the cave at the first DISP press), `STAMP.TXT` (log written by the payload at the start of every DISP press), `DOOM.WAD`, `DCIM/100SSCAM/SDC*.AVI`.
* Deploy: `cp work/hud/HUD.BIN E:/HUD.BIN; cmp work/hud/HUD.BIN E:/HUD.BIN; fsutil dirty query E:` (must say NOT Dirty; if Dirty run in PowerShell `chkdsk E: /f` — user pre-authorized it; Git Bash mangles `/f`).
* The user is the one who runs the camera. Standard instruction block (keep it short and unambiguous, the user got angry about confusing steps): unplug USB → power the camera on → press DISP until the HUD shows → record ~5 s → stop → wait for the live picture and press DISP once (this writes `STAMP.TXT`) → power off → plug USB → **power the camera on again** (the user forgets; say it every time; if `E:` does not appear say so immediately) → tell the agent.
* Analyse: newest `E:/DCIM/100SSCAM/SDC*.AVI` and `E:/STAMP.TXT`; copy them to `work/probe/` (git-ignored: `STAMP_v21b … STAMP_v38.TXT`, `vid/SDC17760…SDC17775.AVI`).
* Never write to the SD card while recording (kills the recording); heavy uncached polling froze the camera earlier.
* The user can only see "worked / the camera froze / turned itself off / lagged". Ask what exactly they saw when they report something vague.

## 3. Repo state

Commit `9211e5e` ("Movie stamping: frame discovery via allocation table, message-triggered stamps, full-size run-table stamp (V38b); handoff notes")
contains V38b, `HUD.md`, this file, `tools/hud_frames.py`, `tools/hud_video.py`, the `test_*.py` updates of that stretch. Since then (session 2, 2026-12-20) only this doc set and two test files were touched:
`M tools/test_stamp14.py` (the `len(files) == 1` assertion now counts only `STAMP.TXT`, so the `I:\MK.TXT` progress markers don't break it; added a stub for the battery getter `0x805d60b8`),
`M tools/test_disp14.py` (same battery stub), `M HANDOFF_VIDEO.md`, `M HUD.md`, `M HANDOFF.md`. Nothing committed/pushed in session 2. Untracked junk (git-ignored since 2026-12-27): `.zword/`, `notes/d123_strings_n5.txt`, `raw2dng_v0.16.6.2.7z`.

* `payload/hud.c` = **V38b** (unchanged in session 2; see §6). Rollback copies of earlier versions of the source in `work/` (git-ignored): `hud_v29.c`, `hud_v32.c`, **`hud_v35.c` (the last version that recorded fine, 99% coverage)**, `hud_v36.c`, `hud_v37.c`, `hud_v37b_full.c`, `hud_v38.c` (before the size cut), `hud_v38_big.c`, `hud_v38b.c`; session-2 diagnostics: `hud_v38m.c`, `hud_v39.c`, `hud_v39b.c`, `hud_v40.c`, `hud_v45.c`, `hud_v46.c`, `hud_v47.c`, `hud_v48.c`, `hud_v49.c` (all built the same way, see §9).
* Binaries in `work/hud/` (git-ignored): `HUD.BIN` = V38b (`DA7174E7…`); **`HUD_v35.BIN` / `HUD_v35_rebuilt.BIN`** = V35 (`371FEB81C3BAD6AC12DDBA9275AC87591926E9E3F293781055329ED3C67B7D99`, byte-identical rebuild from `work/hud_v35.c` with `PL_MAXBSS=0x20000`) — the known-good fallback, last run OK on hardware in session 2 (§9); `HUD_v38m.BIN` (`5E1CF545…`), `HUD_v45.BIN` (`773C0507…`, recording OK, stamping off), `HUD_v46.BIN` (`20E6B0EB…`), `HUD_v47.BIN` (`A82E2CF0…`), `HUD_v48.BIN` (`A7AD46BC…`, date callback + recording OK), `HUD_v49.BIN` (`74A768D8…`, **currently on the card**).
* Build: `python -I -X utf8 payload/build.py payload/hud.c,payload/build/hud_data.c work/hud/HUD.BIN` (needs `payload/build/hud_data.c`, generated from DOOM.WAD art by the existing tools; already present). `build.py` now aborts if code+data+bss (`bss end` in its output) exceeds `PL_MAXBSS` (default 0x1e000 = 122,880 B); V35's 130,416 B needs `PL_MAXBSS=0x20000`.
* Emulator tests (Unicorn): 
  `python -I -X utf8 tools/test_stamp14.py work/ST50_D123/disp14/D123.elf work/hud/HUD.BIN payload/build/HUD.BIN.elf` (CANVAS / QPROBE incl. a pixel-exact check of the full-size HUD against a model, table discovery, message trigger) and
  `python -I -X utf8 tools/test_disp14.py work/ST50_D123/disp14/D123.elf.cave work/hud/HUD.BIN payload/build/HUD.BIN.elf` (cave + key + tick). Both pass for V38b. The tests know nothing about caches, real timing or stack sizes, so they cannot catch the current problem. Quirk: LLVM shrinks statics that are only assigned constants to 1-byte bools → mark test-overridden statics `volatile`.
* `tools/test_stamp14.py` currently expects the poll fallback to start 70 ms after the ISP event (qtick 5080/5085) and the 16/8 entry `qrecs`/`crecs`.
* Analysis scripts (not in repo, in the older scratchpad `~\AppData\Local\Temp\claude\0e153eb96f556abf\2f500b2c-44b1-4457-8393-1cd5fff722a5\scratchpad`): `loc.py` (FFT template match of the HUD in each frame → per-frame offset), `hm.py` (per-frame error vs the **half-size** template, `#` = stamped). A **full-size** variant is `...\b61b9975-c365-4b1d-9889-4a1e9034ff0e\scratchpad\hm_full.py` (run from the repo root: `python -I -X utf8 <path>\hm_full.py video.AVI`).
* Full transcript of the working session: `~\.claude\projects\samsung-st50-hack\b61b9975-c365-4b1d-9889-4a1e9034ff0e.jsonl`.

## 4. Facts established about the video pipeline

* AVI, MPEG-4 part 2, 800x592 @ 20 fps (frame period 50 ms). The encoder input is **800x592 YUYV frame buffers** (row stride 1600 B, 947,200 B each) allocated by `DirectMovie/Filters/Transform/ScalerFilter.c` (owner pointer `0x802484a0`, tag `0x114`; one buffer with owner `0x800e3628` / tag `0xf17`).
  Each is a heap block: 32 B header `{0xafafafaf, owner, tag, 0xffffffff, w4, w5,…}` then data; consecutive blocks are `FSZ = 947232` apart; a 65568 B (`FGAP`) block of the same owner sits between two groups of frames and is *not* a frame. ~41 blocks; **slot numbers rotate through all ~41 buffers** (a buffer is reused only every ~2 s).
  Addresses change from run to run (heap state) → fixed addresses are useless.
* The firmware logs allocations in a table at ≈`0x80861b80` (phys 0x860000–0x864000), 16-byte records `{file, size, ptr, line}`, filled when recording starts; only some frames are listed, plus many unrelated blocks. Discovery used in the payload: read the table (20 ms until ≥4 frames, then every 500 ms), keep ptrs whose header has the right magic and owner/tag and no header at `ptr+FGAP`, then walk the heap ±FSZ (across the gap ±FSZ±FGAP). Stamping any header-valid block (V27) reset the camera — the owner/tag filter and per-slice `hdr_ok` re-check are essential.
* Mode halfword at `0x8082c408`: live view `0x2010`, shot/record start `0x2050`, `0x2060`, **recording `0x2061`**, playback `0x1010`. After REC the mode is `0x2050` for ~0.6 s, then `0x2061`. A photo also passes through `0x2050`.
* Hook points: kernel queue receive/send entry (`qg_recv` at `0x8006c0a0`, `qg_send` at `0x80070f60`) call `qlog(ra, msg, q, kind)` ~250–1600 times/s **in every thread** (so all shared state must be preemption-safe, and anything done there runs on whatever thread stack that is, possibly small). Tick hook at `0x805d44a0` (10 Hz, UI thread). `hud_key` runs on the UI thread at every DISP press.
* Frame hand-off messages (found with V34): sends whose message words carry a pointer into the frame (+0x230): sender `0x8023e3a4` (≈5 messages per frame, first at ISP-done+~16 ms), `0x8002b3c8` (1/frame, queue 0x8002c2c4, ~2 ms after the burst), `0x80027ba0` (1/frame, queue 0x8002c300, ~40 ms later). The hook is at the *entry* of the send, so stamping there happens before the encoder thread can receive the message.
* "ISP done" detection: polling one word at `frame + 591*1600 + 100` (last row) — a change means the ISP finished the frame. With the full-width HUD that word is *inside* the HUD, so a poll that sees `poll_val` (the value the stamp leaves there) is treated as our own write (V21's self-retrigger freeze came from polling inside the stamped area).
* Stamp cost, measured on hardware (V37d, Count register ticks at ≈81 MHz, one full-size stamp = 35.8k word stores, uncached): **~11 ms** (895,908 ticks); cached stores + `cache 0x15` write-back of every row: ~15 ms (worse); 10 top HUD rows: 2,946 ticks. Uncached stores cost ≈0.3 µs each; effective write bandwidth is tiny. The old half-size stamp (`bake_rows`, ¼ of the pixels, with a division per run) measured ~3.3 ms. Three full-size stamps per frame = 33 ms of the 50 ms frame period → system starvation (suspected cause of the V37 freeze).
* `bake_rows` (used for photos) divides per run; the video path uses precomputed run tables (`vbuild`): per HUD row, runs of YUYV words (word = 2 px; a pair with one transparent pixel takes the other colour). Table = 10,449 runs × 4 B = 41.8 KB (`vrun`).

## 5. Version history of the video stamp and what each run showed

(Coverage = share of video frames with the HUD in place, measured with `loc.py`/`hm.py`.)

| ver | change | result |
|---|---|---|
| V21–V23 | poll in-frame, fixed addresses | self-retrigger freeze; HUD displaced (layout differs per run); full RAM scan too slow |
| V26 | RAM dump | found the allocation table |
| V27 | stamp every header-valid table entry | **camera reset at record start** (stamped non-frame blocks) |
| V29 | owner/tag filter + heap walk + header re-check | works, ~73% |
| V30/V31 | last-row poll; single-owner job lock; mode 0x2050 stamping | 62% / 41% (lock stalls when owner preempted); start frames OK |
| V32 | CAS job word, any thread advances it | 76% |
| V33 | whole HUD in one slice (6.6 ms avg latency) | 58–68% → latency is not the limiter |
| V34 | diagnostics: which sends carry frame pointers | found the three senders above |
| **V35** | **stamp synchronously from the hook when one of the 3 senders posts a frame pointer; guard 25 ms per slot; poll fallback** (half-size HUD, 400x296 sub-frame bottom-centre) | **148/150 frames (99%)**, first ~18 frames (0.9 s) without HUD. But 435 stamps for ~150 frames (2.9/frame), user: "camera lags a bit, interface lagged once in 5 s, HUD shrank for a while" (the half-size stamp shows on the live preview). **`SDC17774.AVI` = V35 = the user's current best.** |
| V36 | V35 but only senders `0x8002b3c8`/`0x80027ba0`, poll fallback after 70 ms | 100/134 = 75% (269 stamps, 116 pends dropped: the single global job word was often busy with another frame) |
| V37 | full-size HUD with run tables (`vstamp`), 3 triggers, 3 stamps/frame, 1 KB of tables on the thread stack | **camera froze at record start** |
| V37c | same + bench at first DISP, stamping off | **camera turned itself off right after the first DISP** (flush of the previous log shows `BENCH done=0`) |
| V37d | bench split into stages, one per DISP press, stamping off | camera survived 6 presses; measurements in §4 (`work/probe/STAMP_v37d.TXT`) |
| V38 | per-frame job words (`fjob[]`), `stamp_now(k)`: one stamp per frame, to the end, in the thread that first sees the message, helpers finish a half-done frame; poll fallback after 70 ms | **camera turned itself off right after DISP** (`STAMP_v38.TXT` is the log of the first press) |
| V38b | V38 + payload cut from 178 KB to 120 KB (see §7) | **camera turned itself off again after DISP** (log on the card: 2026-12-20 01:37, again the first-press flush with `runs=0`) |
| V38m | V38b + `mkmark()` progress markers to `I:\MK.TXT` (press path + vbuild rows + first tick) | **survived 3 DISP presses** (HUD shown, `MK.TXT` seq 27 = code 15), **froze at record start** (§9) |
| V39 / V39b / V40 | V38b + in-RAM counters, 10 Hz snapshot `I:\SN9.TXT` from the UI tick while `state==3`, battery readout (`0x805d60b8`) | V39 died at the first DISP (early press?); V40 survived 3 presses, **froze at `0x2050`** — the last snapshot shows `nfr=0 mtrig=0`, 106 ms after `t_2050`; cause: our own card writes during record start (§9) |
| V45 | V38m + battery, `DIAG_NOSTAMP=1` (**all stamping off**), no snapshots | **recording works**: 205 frames, `events=211`, `frames=40`, user pressed DISP during the recording (ignored), HUD repainted on the OSD during recording (§9) |
| V46 | V45 with `DIAG_NOSTAMP=0` and `stamp_now` = **one 28-row slice per frame** (hy 0..28, ≈3.7 ms), poll-fallback pend disabled | **camera froze at ~4th second of recording** (§9) |
| V47 | V45 + **hook of the camera's per-frame video date-stamp callback** (`0x801c8e28` → `vs_hook`) + force `EnableDateStamp(graph, 1, cb)` (`0x801f3134` `lbu a1,0x6c(s1)` → `addiu a1,zero,1`); `vs_post` does full `vstamp` when `ctx` = 800×592 | **camera froze at record start**; log on card `VHOOK n=0` (pre-recording flush) (§9) |
| V48 | V47 with `vs_post` **only recording ctx** (no `vstamp`), dump `I:\VS.TXT` from the UI tick when mode returns to `0x2010` | **recording OK**: 193 calls (1/frame), `ctx = {0xa1872230, 800, 592, 0, 0, 800, 592, …}` — the same 800×592 frame buffers (§9) |
| V49 | V48 + staircase `vstamp`: call n stamps `hy1 = 1 + n/4` HUD rows (cap 84) | **camera switched itself off after the first DISP** (user had pressed too early after power-on again); log not read (card disconnected) → **untested; retest with the boot wait** (§9) |

## 6. Current code (payload/hud.c, V38b) — video part in short

* `vbuild()` (once, from `hud_key`/`hud_post` via `hud_vinit()` on the UI thread) builds `vrun[]`, `vrow_i[]`, the colour tables `vA/vB/vC` (static, no big stack arrays). `vtab_ok` gates all stamping (`sample()` returns early without it).
* `vstamp(fb, hy0, hy1, stride, wb)`: writes HUD rows `hy0..hy1-1` full width into the frame (`fb` = uncached alias `0xa0000000|phys`), also used by the bench with stride 0.
* `stamp_now(k)` (V38): per-frame job word `fjob[k]` (next HUD row, `0xffffffff` = none), slices of 28 HUD rows, `jcasp()` = compare-and-set with interrupts disabled (`mfc0/mtc0 Status`); guard 200 ms between two stamps of the same slot; logs `SYNC stamps= helped= max_ms=`.
* `msg_scan(ra,msg,q)` (called from `qlog` when `kind && sig_ok`): finds a pointer into a known frame in the first 8 message words; for `ra ∈ {0x8023e3a4, 0x8002b3c8, 0x80027ba0}` and `state==3 && !stamp_off` calls `stamp_now(k)`.
* `sample()`: table discovery, the old global-job slice runner (`jobw`, used only by the poll fallback), poll of the last-row word of every frame, poll fallback (pend ≥ 70 ms, dropped after 120 ms).
* Leftover diagnostics still compiled in: `vbench()` (4 stages, `vstep()` — **no longer called from `hud_key`**), `DIAG_NOSTAMP` macro (0 now; 1 = never stamp frames), REC timeline (`t2050 t2061 found msg1 stamp1`), `BENCH`, `VSTAMP`, `SYNC`, `MSGLOG`, `MSGHITS`, the old probe logs (`qrecs`, `crecs`, `recs`, RPC hook) with shrunken arrays (16 / 8 / 2).
* `STAMP.TXT` is written at the start of every DISP press by `stamp_flush()`; that means **the file on the card always shows the state at the *previous* press, and a crash during a press loses that press's information** — it can only prove which presses completed.

## 7. OPEN PROBLEM — the camera freezes / switches itself off with V37+

Observations (hardware, in order): V37 froze at record start; V37c switched off at the first DISP (before any recording, during `vbuild()`+bench); **V37d survived** 6 DISP presses (vbuild at press 1, bench stages at 2–5, no recording, `stamp_off=1`); V38 switched off at the first DISP; V38b (payload shrunk) switched off again after DISP. In V38/V38b the file on the card is the log of the *first* press (`runs=0`), so the crash happened during or after the first press — i.e. around `hud_key` → `hud_vinit()` → `vbuild()` — or the user pressed more and the camera died later without a flush (unknown; ask the user exactly which press).
Nothing in V35 and before (no `vbuild`, no `vrun`) did that: V35 recorded fine many times.

Hypotheses (none proven):

1. **Payload memory overflow.** The cave (`tools/make_disp14.py`, `BUFSZ = 0x30000`) mallocs 192 KiB, aligns to 64 KiB and reads a 128 KiB window; so only ~128 KiB are safe. V35 needed 130,416 B (just under 131,072). V37/V37c/V37d/V38 needed 178–180 KB (writes past the block corrupt the firmware heap; effect depends on where malloc lands → erratic). V38b's `bss end` is 0x1d720 = 120,608 B, which should be safe. Against this: V37d (0x2be30 = 179 KB) survived, V38b (120 KB) died. So the overflow is at best a partial explanation. **Check how the cave actually places/relocates the payload and what `bss_end` is allowed to be** (look at `tools/make_disp14.py` around the malloc/read/relocation code, and `payload/link.ld`, `payload/crt0.S`: does crt0 zero the bss up to `bss_end`? is the image relocated to the malloc'd address? are `.data`/`.bss` really inside the 0x30000 block?).
2. **Battery / power.** The camera "switches off" (not a freeze) twice; the user has done dozens of USB/power cycles and 5-s recordings. A weak battery produces exactly such shutdowns under load spikes. Ask for the battery level; try with a charged battery/AC. Untested.
3. **Something in `vbuild()` specifically**: it is the only new code that runs at the first press in V37c/V38/V38b; it takes `hud_idx` (const data, 26,880 B) and writes `vrun` (44 KB static), `vrow_i`, `vA/vB/vC`, and does ~67k integer divisions on the UI thread (some ms). V37d ran the same function and survived, but with a different memory layout.
4. **Stale flush order**: `stamp_flush()` runs *before* `hud_vinit()` in `hud_key`; flush itself (file write on the card) was fine in all runs.
5. For the **V37 record-start freeze** (stamp in sender threads): ≥3×11 ms stamps per frame starving everything, and 1 KB stack arrays in a hook that runs on arbitrary thread stacks. Both were addressed in V38 but V38 never got to record.

Suggested next steps for the new agent:

* **Control experiment first**: deploy `work/hud/HUD_v35.BIN` (known good) and have the user press DISP/record. If V35 now also dies at the first DISP → the problem is environmental (battery, card state, something changed on the card: also compare `E:/D123.elf` and the cave on the camera, which should be unchanged). If V35 works → the problem is in the new code/layout.
* Then bisect from V35 towards V38b: e.g. V35 + only `vbuild()` at the first DISP (no stamping use), then + `vstamp` used by the old trigger, etc. Keep the payload ≤ 120 KB. Make every step observable even on a crash: e.g. write a one-line progress marker file at specific points *from the UI thread* (`I:\` is the card; the existing `stamp_flush` shows how), because the log on the card only shows the previous press.
* To make the stamp cheaper than 11 ms: it is store-bound (uncached DRAM writes ≈0.3 µs/word). Options: only stamp once per frame (done in V38); reduce stored words (e.g. drop the HUD's transparent-ish areas, or use a HUD with fewer opaque pixels in the full-size video version); use 64-bit stores if the core has `sdc1` (unverified); smarter cached write-back of only touched lines. Photos use `bake_rows` and are unaffected.
* The V36 numbers say a single stamp *can* work if it is never skipped: in V35 every frame got ≥1 stamp even when another job was busy (burst of 5 messages = 5 retries). V38's per-frame jobs are the intended fix; not yet verified on hardware.

## 8. Other remaining work (not started)

* First ~18 video frames (≈0.9 s) have no HUD in V35. V37+ logs `REC t2050 t2061 found msg1 stamp1` to find out whether buffers exist earlier; unknown yet.
* Live numbers in the HUD (ammo = shots left `*(u32*)0x8082c19c`, health = battery via `0x805d60b8`; HUD.md §6); HUD persistence across power cycles as a "real" third DISP mode; portrait photo bake; the REC bar / AF frame overlap the HUD partly (user: "не критично").
* `HUD.md` §7.1 should be extended with §4/§5/§7 of this file; commit only when the user asks (commit messages end with `Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>`); never push; there is no remote.

## 9. Session 2 (2026-12-19 23:2x → 2026-12-20 00:25 MSK; retested 2026-12-22)

### 9.1 What was resolved

1. **"Camera switches itself off at the first DISP" was mostly a boot race.** The user found the rule himself: the camera must finish booting — do not press DISP for the first **~5 s** after power-on (say **~7 s** in instructions); pressing earlier can turn the camera off. It explains V37c / V38 / V38b / V39 (and V49) "first-press deaths". V38m / V40 / V45 / V46 / V47 / V48 were all pressed after a wait and reached the 3rd press (`MK.TXT` seq 27 = code 15 = `hud_post` end).
2. **V40's early freeze was our own diagnostics, not the stamp**: `I:\SN9.TXT` was written 10 Hz from the UI tick; the last snapshot (seq 45) was at `md=0x2050` 106 ms after `t_2050`, with `nfr=0, mtrig=0, sn_calls=0, scan_n=6, q_calls=6551, sn_samp=88, batt=100/7776`; the next tick never wrote. Writing to the SD card **during record preparation (`0x2050`) or recording (`0x2061`) kills the camera** (same lesson as §2: never write to the card while recording). Also **do not write files from `qlog`-called code** — file I/O uses the queues → recursion.
3. **Stamping during recording is the real blocker.** V45 (exact V38b code, only `DIAG_NOSTAMP=1`, no snapshots) **recorded fine** (see 9.3). With stamping ON (V37, V38m, V46, V47) the camera freezes. V46 showed that even ONE 28-row slice (`vstamp` rows 0..28 ≈ 12k uncached stores ≈ 3.7 ms on the bench) per frame in the `qg_send` hook freezes at **~4 s** into the recording. V47 showed the same for a full `vstamp` inside the camera's own Scaler callback.
4. **Battery ruled out**: `0x805d60b8(&lvl,&raw)` → `*lvl = v>>14` (reads 100 = percent), `*raw = v & 0x3fff`; at full charge `batt=100/7776..7777` in every session-2 run (including V40's freeze). Sampled in `stamp_flush` and printed as `batt=%u/%u` in the log header.
5. **Control experiment** (asked for in §7): V35 rebuilt from `work/hud_v35.c` (`PL_MAXBSS=0x20000`) is byte-identical to `work/hud/HUD_v35.BIN` (`371FEB81C3BAD6AC12DDBA9275AC87591926E9E3F293781055329ED3C67B7D99`) and **ran fine on hardware in session 2** (log `work/probe/STAMP_v35_control.TXT`, video `work/probe/vid/SDC17776.AVI`: 61 events, 374 stamps, recording + HUD OK). So the environment is fine; the problem is in the new code/layout. V35 remains the **known-good fallback** (`cp work/hud/HUD_v35.BIN E:/HUD.BIN`).

### 9.2 Diagnostic technique that worked

* **Progress markers from the UI thread**: `mkmark(code)` (in `work/hud_v38m.c` and every later copy) writes 16 bytes to `I:\MK.TXT` (`{0x4b52414d, seq, code, ticks}`) with `fw_open("I:\\MK.TXT", 9)` + write + close. Safe at DISP presses. Marker codes: `1` payload_main entry, `2` payload_main end (hooks installed), `3` hud_key entry, `4` after `stamp_flush_p`, `5` hud_vinit before vbuild, `50` vbuild entry, `51/52/53` vbuild at hy 10/30/60, `54` after vbuild loop, `55` after `vtab_ok`, `7` after vbuild in hud_vinit, `8` after hud_vinit in hud_key, `12` show path, `13` hud_post entry, `14` after hud_vinit in hud_post, `15` hud_post end, `9` `state < 2` return, `11` `state 1→2`, `10` first `tick`.
  The last record on the card proves how far the press went even if the camera dies later. Sequence for 3 clean presses = seq 27 / code 15.
* **RAM counters + dump after the fact**: counters written by hooks (cheap stores only), dumped to a file by the UI tick **only when `md == 0x2010`** (live view, recording over) — `VS.TXT` in `work/hud_v48.c`/`hud_v49.c`. `I:\VS.TXT` = `VS n=… st=…` + 20 words of the first and last `ctx`.
* Never use the SD card as a live trace channel during `0x2050`/`0x2061`.

### 9.3 Measured behaviour during a recording (V45, no stamping; `work/probe/STAMP_v45.TXT` if copied, video = `E:\DCIM\100SSCAM\SDC17777.AVI`, 205 frames)

* `t_2050 = 12520 ms`, first frame in the allocation table `t_found = 13586`, first frame-hand-off message `13594` (sender `0x8023e3a4`), `t_2061 = 13938`. So the `0x2050` phase lasts **~1.4 s**; frame buffers exist and messages flow **~1.07 s after REC**, still in `0x2050`, ~0.35 s before `0x2061`. (This is why V38m froze "at record start": its first `stamp_now` fired at 13594 in the middle of `0x2050`.)
* `FRAME-ISP events=211 stamped=0 off=1 chunks=0 dropped=0`; `TABLE passes=67 frames=40`; `MSGTRIG=0`; `MSGHITS`: `8023e3a4` cnt=1235 (~6/frame; `widx=2 off=0x230`), `8002b3c8` cnt=205, `80027ba0` cnt=205; `tick m0: 600=203 9a00=1 9b00=1 100=8 d300=1 9400=155 9900=154 2200=191`; timeline shows HUD hidden by the camera at `0x2061` (`2061 0 3/440`) and **repainted/kept visible on the OSD by the tick hook during recording** (`2061 1 440/440`), `repair calls=67` — the on-screen HUD works during recording when stamping is off.
* The early frames ping-pong between the first 2 table slots (`0`/`1`) every ~22 ms; later the ring uses up to 40 slots (slot reused ~every 2 s).
* A DISP press **during recording** (`0x2061`) does not reach `hud_key` (no `MK.TXT` markers); the card log was written by the press after stop.

### 9.4 The camera's own video date-stamp callback — the new hook point (V47/V48)

Discovered in `work/ST50_D123/carve/app_merged.elf` (same addresses in the flashed D123.elf; all verified by reading the bytes):

* DirectMovie API: string `"DirectMovieGetRecorderEnableDateStamp"` @ `0x80246194`; getter `0x80226b30` returns the function pointer stored at `0x8024be4` (= `0x8022bf50`, assigned in the API init at `0x8023a924`).
* `0x8022bf50(graph, enable, param)`: `sub_80222188(graph, 0xa)` finds the graph node with id `0xa` (walk list `next` @+0xbc, `id` @+8), then `sub_8023f634(node, enable&0xff, param)` does `*(u8*)(node+0x158)=enable; *(u32*)(node+0x15c)=param`.
* Node `0xa` = **"Scaler"**, created in the recorder graph builder (`sub_8023efd8(r18, "Scaler", 0xa)`, builder around `0x802298f8`). The Scaler filter owns the 800×592 movie frames (owner `0x802484a0` / tag `0x114`).
* In the Scaler process function (around `0x8023fe40`): `lbu t0,0x158(s2); beqzl t0, skip; lw s0,0x15c(s2); <fill a stack struct at sp+0x2e8>; a0=sp+0x2e8; jalr s0`. The struct passed as **`ctx`**: `c[0]=buf`, `c[1]=width`, `c[2]=height`, `c[3]=c[4]=0`, `c[5]=rect_w`, `c[6]=rect_h`; `c[8..]` hold other pointers (`c[8]=0xa096b780`, `c[9]=1`, `c[10]=0x80250000`, `c[12]=0x8007674c`, first call).
* The app (recorder setup code at `0x801f3124..0x801f313c`) does: `v0 = DirectMovieGetRecorderEnableDateStamp()`; `a0 = *(u32*)0x80205b4c` (graph handle); `a1 = lbu [s1+0x6c]` (enable byte; word at `0x801f3134` = `0x9225006c`); `jalr v0` with `a2 = 0x801c8e28` (delay slot `0x801f313c` = `0x25e68e28`).
* `0x801c8e28` is the **video date renderer** (same module as the photo date renderer `0x801c8edc` that our photo HUD bake hooks): it reads config `0x2f` (date style) and calls `sub_801c71f8(2, ctx, g_8007d820, …)`. Its first word is `0x27bdffb8`.
* **V48 (`work/hud_v48.c`) proved this hook point safe**: `vs_install()` at `payload_main` patches `0x801c8e28` word0 → `j vs_hook` (`0x08000000|(&vs_hook>>2)&0x3ffffff`, + `cache 0x15/0x10`, `sync`; only if the old word is `0x27bdffb8`) and `0x801f3134` → `0x24050001` (`addiu a1,zero,1`, only if old is `0x9225006c`), forcing `EnableDateStamp(graph, 1, 0x801c8e28)`. `vs_hook` (asm trampoline) saves `ra/a0..a3`, calls `vs_post(ctx)`, restores, returns.
* Result (V48, recording ~9.6 s): **recording OK**, `I:\VS.TXT`: `VS n=193 st=0`, first `ctx` = `a1872230 00000320 00000250 00000000 00000000 00000320 00000250 00000000 a096b780 00000001 80250000 00000000 8007674c …`, last `ctx` = `a1a40a70 00000320 00000250 00000000 00000000 00000320 00000250 00000000 a0959f60 00000000 80250000 00000000 8007674c …`. So the callback fires **once per frame** (20 fps × 9.65 s = 193), `c[0]` = uncached alias of the 800×592 frame buffer (`0xa0000000|0x1872230` = `fr[0]` of the V45 table, `0xa0000000|0x1a40a70` = `fr[2]`), `c[1]=800`, `c[2]=592`, `c[5]=800`, `c[6]=592`.
* **V47** = V48 + `vstamp` in `vs_post` (full 84 HUD rows when `c[1]==800 && c[2]==592`, `ph` in `[0x1000000,0x3f00000)`): **froze at record start**. V47 vs V48 differ only by the `vstamp` call → **`vstamp` of the full HUD inside this callback is what freezes the camera** (just as `stamp_now` did in the `qg_send` hook).
* **V49** = V48 + staircase: `hy1 = 1 + vs_n/4` HUD rows per call (call 1 → 1 row, +1 row every 4 calls, capped at `hud_h` = 84; full 84 at call 332 ≈ 16.6 s — NOT at 4 s, the earlier message to the user was wrong). Result: the camera **switched itself off after the first DISP** (most likely the early-press boot race again: the user did not wait after power-on). The card with `VS.TXT` was not read (camera disconnected). **V49 is untested → next session: retest it with the boot wait.**

### 9.5 Practical rules added in session 2

* After power-on **wait ~5–7 s before pressing DISP** (the camera is still booting; hooking live code then can switch it off). Put this line in every instruction block.
* **Never write to the SD card during `0x2050` / `0x2061`** (record prep/recording) — not even a 100-byte snapshot; and never do file I/O from `qlog`/hook context (queue recursion).
* Keep the **diagnostic-only builds out of `payload/hud.c`**: session-2 variants live only in `work/hud_v*.c`; `payload/hud.c` stayed V38b. The emulator `test_disp14.py` passes for V45..V49; `test_stamp14.py` fails by design on V45..V49 (the old full-size model check expects the old stamping path; V47..V49 don't use it).
* When a build freezes, ask the user: at what step / how many seconds into the recording / what exactly happened (off vs frozen), and always re-check `MK.TXT` / `STAMP.TXT` / `VS.TXT` on the card.
* Card deploy helper used in session 2: `Copy-Item work/hud/HUD_*.BIN E:\HUD.BIN -Force; (Get-FileHash ... )` compare + `fsutil dirty query E:`; delete stale `E:\MK.TXT`, `E:\VS.TXT`, `E:\SN9.TXT` before a test.

### 9.6 Next steps (for the next agent)

1. **Retest V49** (`work/hud/HUD_v49.BIN` is on the card): unplug USB → power on → **wait ~7 s** → DISP ×3 → record ~10 s (long enough for the staircase to pass 84 rows at call 332; if the camera survives to ~8–10 s the last part of the video should show the full HUD) → stop → wait 2 s (`VS.TXT`) → power off → USB → power on → read `E:\VS.TXT` (`n`, `st` = last `hy1`) and the video. Ask what happened and at which second.
   * If it survives with `st=84`: the Scaler callback can deliver the full-size HUD — look at whether the video frames actually have it (staircase growing top-down); then replace the staircase with the plain `vstamp(fb,0,hud_h,1600,0)` per call (as V47; if the ramp is what makes it survive, investigate "warm-up"/timing instead — e.g. skip the first N frames or wait until `md==0x2061`).
   * If it freezes at some `n`: `st = 1 + n/4` gives the tolerated size → bisect rows-per-call (or rows-per-frame) in the safe callback.
2. If the Scaler-callback stamping also cannot be made to work: fall back to **V35** as the shipping build (half-size HUD in video, 99%, works) and/or the **PC post-process** `tools/hud_video.py in.AVI out.mp4` (full-width HUD burned on the PC after recording; camera records clean like V45). The user asked "пора ли искать другой подход" — these two are the answer.
3. Open questions worth checking if time permits: (a) why does writing rows 384..487 / full width freeze while V35's rows 488..591 × cols 200..600 does not? (V35's `bake_rows` writes ≈9k words; V46's slice ≈12k; region vs volume vs code path untested); (b) does `vstamp` on the *cached* alias + `cache 0x15` of touched rows behave differently in the Scaler callback (bench said 15 ms for 84 rows, worse on the UI thread); (c) `mfc0 $9` (Count) reads in `vstamp` — not tested as a suspect; (d) `vstamp` with stride 1600 takes longer on real frames than the bench's stride-0 measurement (DRAM row misses) — measure in the callback before assuming 11 ms.
4. Unrelated leftover: `HANDOFF_VIDEO.md` §8 items (live numbers, persistence, portrait bake) are still open; the user's "correct scale" requirement means the full-size HUD is the goal.

## 10. Root cause: the payload used `$gp` as a scratch register (2026-12-22)

* LLVM with `-mcpu=mips32` from zig silently keeps the CPU feature `-noabicalls` (the warning is "cannot use small-data accesses for '-mabicalls'"), so `$gp` stays an ordinary allocatable register even with `-G0 -mno-abicalls`.
* The firmware sets `$gp = 0x800b1820` at boot and **no thread switch or interrupt saves it**. Our hooks (`qlog`, `tick`, `stamp_post`, ...) wrote `$gp` and never restored it, so any of them running on top of another payload function changed that function's variable.
* In the V46 build `vstamp` keeps the **row counter in `$gp`** and derives the end pointer of the store loop from it (`addu $s2, $a0, $at` with `$at = 1600*(y0+$gp)`; loop `sw; addiu +4; bne`). A hook leaves a `0x800xxxxx` value there, the loop never reaches its end and fills memory past the frame. Longer stamp = higher chance: full-size dies at record start (V37, V47), one slice after ~4 s (V46).
* V35 survives because `bake_rows` only keeps a pixel value in `$gp` (a clobber gives a wrong pixel). V38b's `vbuild()` used `$gp` in address arithmetic, which may also explain some first-DISP deaths blamed on the boot race or payload size.
* Measured word counts (correction of §9): the V46 slice writes ~1.2k words per frame (~0.4 ms), not ~12k. Write volume was never the trigger.
* **Fix:** `payload/build.py` compiles with `-mcpu=mips32+noabicalls` (no `$gp` reference left in the code) and aborts if any instruction in `.text` uses register 28. Rebuilt variants: `work/hud/HUD_v{35,38b,46,47,49}g.BIN`; `test_disp14.py` output for V46g/V47g is identical to the old builds. Binaries built before this date have the bug.
* **Confirmed on hardware (2026-12-22, `HUD_v47g.BIN`):** recording finished normally; `SDC17779.AVI` 800x592, 217 frames / 10.85 s, **HUD on 217/217 frames, full width, from frame 1** (frames 2-4 repeat frame 1, as in the unstamped V45 video). Log `work/probe/STAMP_v47g.TXT`: `VHOOK n=331 st=331`, stamp avg 8.8 ms, max 12.5 ms. The callback fires more often than frames are encoded (331 vs 217; reason not checked).
* **Ported into `payload/hud.c` (2026-12-22), camera run pending.** Frame discovery, queue/RPC hooks and `vstamp` are gone; one `bake()` draws photo,
  quick view and movie. Instead of patching `0x801c8e28` it replaces the one registration call at `0x801f3138`, so the camera's date stamp keeps working
  (V47's one-word patch also let the second instruction run in the branch delay slot, writing into the caller's stack frame). HUD off = no stamp.
  The log is now `I:\HUDLOG.TXT`. `test_stamp14.py` checks all three pictures byte-for-byte against a model.
* **First camera run of the port (2026-12-22):** photo OK, HUD-off video clean, HUD video `SDC17781.AVI` 214/221 frames: frames 81, 95, 131, 163, 171,
  191, 213 have no HUD at all (all the same phase of the 30->20 fps cadence). Log `movie 324/524`. Cause not proven; suspect: stamp cost (this port
  rebuilt the runs on every frame, 1028k instructions against V47's 873k). `view 0/0`: the quick-view hook never ran with the date stamp off.
  Second build (`HUD.md` §4.2): run table precomputed for the movie (780k), skip counters and stamp timing in the log, quick view hooked at
  `0x8014ac1c`.
* **Camera run of the second build (2026-12-22):** `SDC17783.AVI` 417/417 frames with HUD, log `movie 645/645`, skips 0/0/0, `ticks 630351-1418262`
  (7.8-17.6 ms; V47 min 7.7, max 12.5, so the table did not make the stamp much faster in time and the cause of the 7 misses stays unproven). Photo OK,
  `view 1/1`. The user saw the HUD on the quick view in the previous run too, although `view` was 0/0: that counter only says whether our hook ran.
* **60 s take `SDC17785.AVI`:** 1215/1215 frames with HUD, no repeated frames, audio 60.75 s, log `movie 1843/1843`, skips 0, 7.9-18.7 ms per stamp.
