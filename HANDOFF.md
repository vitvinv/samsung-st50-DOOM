# Handoff: Samsung ST50 (TL100) — firmware reverse engineering → Doom

Updated 2026-12-28. Supersedes the earlier handoff (DRIMe/µITRON hypothesis is dead — see §4).

## START HERE (current state, 2026-12-15)

- **The camera runs our own firmware build and our own code from the SD card.** Doom runs in factory test mode (TELE on the version screen loads
  `PAYLOAD.BIN`); in **normal mode** a Doom-interface HUD (status bar + pistol) is a third DISP screen over the live view, is baked into saved
  photos, shown on the post-shot quick-view and restored after playback. All of that is verified on the real camera.
- **The HUD project is documented in `HUD.md`** (architecture, addresses, build/test/deploy commands, card layout, pitfalls, and the two next tasks:
  *live numbers* and *HUD stamped into video*). Read it before touching `payload/hud.c` or `tools/make_disp14.py`.
- **Movie stamping works** (2026-12-22, checked on the camera): `HUD.md` §4.2; history and the root cause of the earlier freezes (`$gp`) in `HANDOFF_VIDEO.md` §10.
- Sections §5b–§5aj below are the chronological research log (newest last); §5ae–§5aj are the normal-mode / HUD part. The older "Next steps" in §6 are obsolete.
- Sources named below that are not in the tree (`make_hello/smart/disp*.py`, `payload/ovl*`, `probe*`, `hook*`, `pal*`, ...) were removed on 2026-12-27; they are in the history of the local `master` branch.
- **Branches:** work on `main` (the one on GitHub, private). `master` is the old local history and holds Samsung manual texts: never push it.
- Firmware on the camera = `work/ST50_D123/disp14/D123.elf` (local only); `disp15` is built but not flashed (`HUD.md` §2). Rollback = `work/ST50_D123/rollback/D123_keys_current.elf`, stock = `work/ST50_D123/d123.elf`.
  Most work needs **no re-flash**: the payload (`HUD.BIN`) patches RAM at run time. Re-flash only when the cave/table/stamp-site words in `make_disp14.py` change.
- Local-only files you will need (not in git): `work/` (firmware, art, probe logs), `originals/`, `DOOM.WAD` (user's retail copy on the SD card and in `work/wad/`).
  `tools/*.py` and `payload/*` ARE tracked since 2026-12-15.


## 1. Goal and constraints

- Goal: turn the user's Samsung ST50 into a hackable platform. Maximum: run Doom (shareware `doom1.wad` only).
  Milestones in order: custom boot screen → draw on LCD → read buttons. No film-emulation or filters — do not propose them.
- User has reversed an old PC game before (Snoopy vs. Red Baron). Ghidra/IDA skill level unknown — ask before planning analysis work.
- You have no hands. All physical work (opening, soldering, UART) is step-by-step instructions; ask for photos and logs.
- Communicate in **Russian**. Commands and search queries in English. **All files in the repo are English-only.**
- Repo: this folder (git). Tracked: docs (`HANDOFF.md`, `HUD.md`, `MANIFEST.md`, parts of `notes/`), `payload/` sources and `tools/*.py`. `originals/` (downloads, read-only), `work/` (copies for
  analysis), the manual texts and firmware string lists in `notes/` and the saved web page in `reference/` are git-ignored — never commit or publish Samsung firmware,
  manuals, CD images. They were in git until 2026-12-27; the history was rewritten without them (nothing had been pushed).
- User rules: never modify originals, work on copies; after edits do not start work without an explicit "да"; do not offer renders;
  call only tools that really exist; Google known issues (GitHub first) before hands-on debugging.
- Before any flashing: full backups, charged battery, clear recovery path. Brick is possible — warn.

## 2. This specific camera

- Camera serial number: see the sticker on the camera (15 chars; Samsung warns S vs 5 at position 8). Not stored in this repo. Do not derive a date.
- Made in China. "AR46" on the bottom — meaning unknown, do not guess. No full regional model code on camera/box;
  the RU support site code is `EC-ST50ZRBA/RU` (not needed for firmware search).
- **Current firmware version (read from the camera 2026-12-13):** the TELE + OK → PLAY screen (no card) shows
  `Ver:00.9800C` (confirmed on a second, sharper photo) and `MODE:0`; every check line reads `OK`:
  MB/LCD, Fun. Check, AF Clbt, OB Clbt, Wb/Aqc, MeShut26, MeShut80, Light/S.S DPC, Dark DPC, FlashWB, BootType, UsbMode.
  So calibration data are present and USB MODE is in the normal (OK) state. Those exact labels exist in `d123.elf`
  (`MB/LCD` … `UsbMode  :` at 0x63fc58–0x63fce4), so the screen is rendered by this firmware generation. Mapping the version
  number to a build date is still open (`Ver:%X.%04X HW:%d` at 0x1a4b54 is one candidate format). The ST500 combo
  (Zoom+Shutter → Power ON) did **not** work on this unit; the ST50 combo above does.
- **Side-connector cable the user owns:** Samsung proprietary 20-pin plug (about twice as wide as USB, yellow "Connect to
  camera only" label, barcode `00183A`) with a USB-A end and a small triangular LED on the other side. Almost certainly wires
  only USB (+ maybe AV/power): pins 15/16 (UART) are not expected on it. User has **no** USB-UART adapter and **no** soldering iron.
- Flash dump handling: search for the serial as a string; factory data (calibration) usually lies nearby — save as a separate
  copy, never overwrite (general knowledge, unverified for ST50). Scrub the serial before publishing dumps/logs.

## 3. Phase 1 — DONE. What is in the repo (URLs + sha256 in `MANIFEST.md`)

| What | Where | Notes |
|---|---|---|
| **Service manual TL100/ST50/ST45** (RAR 39 350 698 B, sha256 `da21024b…`) | `originals/manuals/samsung_tl100_st50_st45/` | Schematic Diagram (15 p.), PCB Diagram (5 p.), Block Diagram, Disassembly & Reassembly, Exploded View & Part List, Firmware.pdf, Alignment & Adjustment.pdf, Product Specification. Source: elektrotanya (Turnstile — user downloaded by hand). |
| **ST50 firmware `d123.elf`** (26 476 608 B = 0x1940040, sha256 `14147ba6…`, build "Jul 27 2009") | `originals/.../Upgrade File.zip` → extracted to `work/ST50_D123/` | Model strings `VLUU ST50/ SAMSUNG ST50/ SAMSUNG TL100`. **This is the real thing.** |
| `ST45_standard_data_100107.bin` (564 B) | `originals/.../ST45_standard_data_100107.zip` | ST45 calibration reference; not inspected. |
| Sibling firmware ST550 (2010) | `work/ST550_FW_008241/` | `Columbus_IE-DSP-1008241-up.elf` + `FWUP.txt` (`upgrade dsp` / `keep`). Comparison sample only. |
| ST50 user manuals EN v1.2 / RU v1.4, quick guides | `originals/manuals/` | No firmware-update section; software = Samsung Master. |
| ST45 software CD (cue/bin 520 MB), Samsung Master (WB500 CD, 70 MB) | `originals/tools/` | Not yet inspected. |
| Schematics of other 2009 Samsung COACH compacts, jam1garner WB35F write-up | `reference/` | Structural background. |
| Analysis notes | `notes/FINDINGS.md`, `notes/ST50_D123_elf_quick_analysis.txt`, `notes/servicemanual/*.txt` | Quick string/entropy pass only. |

Not found anywhere online: ST50 firmware on Samsung sites (10 regions checked), forums, Wayback, Common Crawl.

## 4. Platform facts (confirmed by the service manual and the firmware itself)

- **SoC: Zoran COACH-11M**, 32-bit **little-endian MIPS** + secondary COP CPU. Schematic 8-1/8-2 marks U1 as **`ZR36493BGCF`**
  (the parts DB photo-parts.com.ua says `ZR36490BGCF` — the schematic wins; same COACH-11M family). Not DRIMe.
  Compiler `GNU C 3.4.4 mipssde-6.03.00`. Verified on `d123.elf`: all embedded ELFs are ELF32, EM_MIPS (8), little-endian.
- **RTOS: ThreadX G4.0.4.0 + FileX G3.1a** (Express Logic / Green Hills). µITRON: 0 hits, VxWorks: 0 hits.
- Memory (Block Diagram + schematic 8-5, read 2026-12-13): **raw NAND 512 Mbit, 64M×8 = 64 MB** (U3, drawn as "NAND512 (64M×8)";
  8-bit bus D0..D7 + CLE/ALE/RE#/WE#/CE#/R/B# straight to the SoC; `NAND_D2..D7` double as `CFG` boot straps) and **DDR2
  `HYB18TC512160B2F` (512 Mbit, 32M×16 = 64 MB)**. Burner supports NAND/OneNAND/NOR (`Zburn/Burn/*`); on this board it is plain NAND.
- Peripherals: Sony CCD ICX677 12M, AFE **ADDI9000** (3-in-1 TG/VD/AFE), motor driver AT5566, power AT1868N, Casio 2.7" TFT
  230k dots (spec sheet; exact resolution unconfirmed — probably 320×240 counted in RGB dots), USB 2.0. Clocks (Block Diagram +
  schematic 8-2): **12 MHz** SoC main crystal (Y2), **38 MHz** AFE crystal, **32.768 kHz** RTC. (An earlier "19.54312 MHz"
  figure had no source in the repo and was dropped.)
- Code tree: `Hce/` (`hce_Main.c`, `System/hce_UserPartition.c`, `Osd/hce_OsdLib.c`, AAA/AE/AF…), Zoran `Zcam/` (Still, Calibration,
  PTP agent `Zcam/Zagents/Agents/Ptp/Standard/PtpStandardVendor.c`), `Zburn/Download/Card/Card.c` (loads the firmware from SD),
  `Os/Uart/UartFifo.c`, monitor strings "Dump threadX table", `_tx_thread_shell_entry`, `DebugGetMonitorType`.
- **Firmware file format:** 0x200-byte header (`00 02 00 00 … 00 fe 0f 00 …`), ELF at 0x200, further ELF segments at 0x100640,
  0x100e40, 0x1c0240, 0x335b70, 0x648884, 0x103fa40…; uncompressed (entropy 5–7 bit/byte, large zero runs).
  **Symbols (corrected 2026-12-13):** `d123.elf` has no Lytro-style text symbol table. Only the first ELF (offset 0x200, entry
  `0x80010058`, the **Zburn loader/burner**: `Main.c`, `Card.c`, `Burn.c`, `Usb.c`, `Uart.c`, `UartFifo.c`, `.primaryboot`,
  `.CpuVars`/`.CopVars`) carries a regular `.symtab` (1423 symbols; kseg0 addresses from `0x80010000`). The headers of the big
  application ELFs (0x100e40 …) have section-header offsets that point outside their own data (stale), so the application
  code is effectively stripped — names must come from strings/`__FILE__`-style paths and the loader's symbols.
- Calibration files referenced: `C:\DefectivePixel0/1.bin`, `C:\DefectivePixVd0.bin`, LensShading; AF calibration checks.
  Flash layout of this generation (ST500 manual): `Code | P1 | P2 | P3 | User Area`, P3 = Defective Pixel + Lens Shading.
  On ST50 the update "will delete all the data in the Flash memory" (Firmware.pdf) → assume calibration is lost unless restored.
- Schematic 8-1/8-2 (COACH-11M, re-read 2026-12-13): **one** UART is drawn on the SoC: `TXD/URTGPIO0` (ball K2) and
  `RXD/URTGPIO1` (ball L5), no CTS/RTS (the older "UART0+UART1, U0CTS/U0RTS" claim is not visible in the schematic).
  Also I2C (`SDA/ICGPIO0`, `SCL/ICGPIO1`), **EJTAG** pins `EJTMS/EJTCK/EJTDI/EJTDO` (balls A11/B11/C12/C13; no test points
  drawn), H/W version straps (`HW_VERSION_0/1` via R3–R6 + table A0/A1/A2/B), `SD_DETECT`, `SD_WP`, keys on ADC (`ADC0/1/2`).
- **UART is on the side connector (new, schematic 8-10):** JK1 "USB-20P" (24 drawn pads) pin map: 1 GND, 2 TV DETECT, 3 OPEN,
  4 OPEN, 5 EAR_L, 6 EAR_R, 7 HP DETECT, 8 OPEN, 9–10 POWER (DC_IN 4.2 V), 11 OPEN, 12 AUDIO OUT, 13 BATTERY OUT, 14 TV OUT,
  **15 RX, 16 TX**, 17 VBUS, 18 D−, 19 D+, 20 GND, 23–24 EMI_GND. Nets `RXD`/`TXD` come straight from the SoC pair above
  (3.4 V domain `ASIC_3V4` → use a **3.3 V** adapter, never connect pins 9/10/13/17). RX/TX direction as seen from the
  camera vs. the adapter is not certain — try swapping. A plain USB cable does **not** carry pins 15/16: needs the Samsung
  20-pin plug/breakout. Baud rate unknown (try 115200 first). Not yet tested on the real camera.

## 5. Procedures (ST50, from Firmware.pdf / Alignment & Adjustment.pdf)

- **Button mapping (from the user's photos + UM, 2026-12-13):** TELE / WIDE = the **Zoom W/T lever** around the shutter on top
  (magnifier icon = T, thumbnail icon = W); OK = centre of the d-pad on the back; PLAY = the left of the two bottom buttons on
  the back (playback icon; the right one is Delete). PLAY also powers the camera on.
- **F/W version screen:** remove card → power off → hold **TELE + OK** → press **PLAY** ~1 s. Same screen is the entry to debug USB.
- **Firmware update:** file named **`D123.elf`** in the SD root (no FWUP.txt in this generation); battery full; power off →
  hold **WIDE + OK** → press **PLAY** ~1 s → upgrade, green LED blinks → auto power-off → then Setup → Reset.
- **USB debug mode without opening the camera:** in the F/W version screen press PLAY again → Right to "USB mode" → MENU(OK) →
  Left to select → MENU(OK) → "MS to PC mode" on LCD → set **USB MODE = NG** (normal is OK) → connect USB. PC needs the
  "**TEST MODE Driver**" (Debug Mode Driver) and the portable "**EEPROM TOOL**" program: *Read From Camera* → *Write File* (backup),
  *Write To Camera* (restore). **Switch USB MODE back to OK before normal use.** Driver and tool are NOT in the RAR — find them
  (Samsung service portals, forums) or reverse the protocol from `PtpStandardVendor.c` / `Zburn/Download/Usb/Usb.c`.

## 5b. Phase 2 progress (2026-12-13) — details in `notes/ST50_D123_loader_analysis.md`

- Container carved into ELFs; the first one is the **Zburn loader** with symbols. `BurnMain` selects the download source from a
  strap-derived word: **UART / USB / card** — boot ROM recovery over UART/USB exists *(hyp. until straps are located)*.
- SD update = `DownloadCard` → burn header at file offset 0x100000 → `Burn` (write + read-back compare). In ON-UPGRADE mode the new
  code-area size must equal the old one. No signature/hash strings found; `header crc mismatch` still unlocated.
- The Zburn loader ELF (file bytes 0x200..0x100000) is outside the NAND payload (starts 0x100040), **but the whole Zburn stack
  (`Card.c`, `Burn.c`, `Nand.c`, "Downloading from…", "Burning form %s") also exists a second time inside the application image**
  (file 0x3efea8…), so the camera can very likely burn from SD **without ever running the SD-side loader**. The earlier idea
  "the loader comes from the SD file" is therefore **unproven**; the loader copy is probably what the boot ROM runs for
  UART/USB/card download. At boot the application looks for `I:\m105.elf` / `I:\d123.elf`. `header crc mismatch` is zlib.
- **Hypothesis "run own code from SD without writing flash" is now REFUTED for the app path (2026-12-14).** The application contains its own full copy of Zburn (`DownloadCard` = app fn `0x802ce838`, `Burn.c` @0x802d3254, `Nand.c`, user-area backup/restore, all with the same source-path strings). The SD-ELF handler `sub_800aa690` (message 0x500/0xd100, card event) opens `I:\m105.elf` then `I:\d123.elf`, and the follow-up `sub_8017a9a4(3)` -> `sub_801ad45c` -> `sub_802d1e98` -> **`sub_802ce838(3, 0)` = DownloadCard(source=card, bSfcu=0)**, i.e. the app burns from the file's burn payload (header @0x100000) using its own code. The loader ELF at file 0x200 (where the 3-byte patch `work/ST50_D123/test/D123.elf` lives) is **not executed on that path** -> the test file would perform a REAL re-flash of the identical image. The loader ELF is presumably only for boot-ROM-level recovery (CFG straps: UART/USB/card).
- The handler first checks `sub_806079f8` = battery ADC (`0x4e`) below threshold `g_8000d54b` (string `Batt_ADC:0x%X IsUpdateFWBattLow?`): low battery -> posts msg 0xd100/0x80 and does NOT update; battery OK -> ELF search. Any `Mount SD ...`/`Cannot find ELF file!!` text goes through `sub_8005c6fc` (UART printf), **not the LCD** — so an empty-card test shows nothing on screen either way (user test 2026-12-14: combo with formatted empty card -> plain playback "no image"; inconclusive, not a failure).
- Consequence for the Doom plan: there is no flash-free code-execution path via the SD file. Own code = patched app slice(s) written through the normal UPGRADE burn (same sizes, same header block).

## 5c. Calibration backup search (2026-12-13)

- **EEPROM TOOL + TEST MODE driver are not publicly downloadable** (service-center tools). Web search found only other models'
  service manuals (L83T, S85, Digimax A7: same workflow) and one DPReview post about the S850 tool
  (https://www.dpreview.com/forums/post/28469633; WebFetch got HTTP 403; its file links are reportedly dead, origin: iXBT forum).
  It says the tool also gives access to a "hidden disk" and ships its own driver. Not tried on ST50.
- Firmware facts: calibration/factory files live on the internal FileX volume `C:\` (`ClbtAf.bin`, `ClbtAf50cm.bin`, `LSCLUT%d.BIN`,
  `DefectivePixel0/1.bin`, `DefectivePixVd0.bin`, `ColdData.bin`, `TgInitData.bin`, `AwbSettings.bin`, `Agc.bin`, `DEFOCUS.BIN`,
  `LT_DPC.BIN`, `Station.bin`, `FSP.BIN`); resources on `A:`/`B:`; SD is `I:`. The USB test-mode descriptors are resource files
  `A:\UsbDevDesc.BIN`, `A:\UsbModeDesc.BIN` (not yet extracted — would tell whether NG mode is mass-storage or vendor class).
- Probe files on the SD root exist in code (`I:\EnableTest.txt`, `I:\EnTestFwMode.txt`, `I:\EnablePTPAP.txt`, `I:\deb.log`) but the
  three `Enable*` predicates have no callers found (dead code or indirect) — unverified, do not rely on them.
- Open options: (1) user opens the DPReview/iXBT threads in a browser to look for mirrors; (2) extract the A: resource volume,
  read `UsbModeDesc.BIN`, then write a read-only tool (libusb/WinUSB via Zadig) from the firmware's vendor USB handlers.

## 5d. Backup leads from sibling service manuals (2026-12-13, new downloads)

- **EEPROM TOOL / TEST MODE driver are still NOT in the repo.** `manuals/samsung_s850_sm.pdf` pp.35-43 (Chinese text, render as image; `pdftotext` drops it) only repeat the procedure: USB cable + EEPROM TOOL + TEST MODE driver + a donor camera. S850 entry: hold **TELE + MENU, then press PLAY** -> version screen -> right button -> `USB MODE` -> OK -> pick **NG**. (S850 has a plain USB cable; ST50's side connector is the proprietary 20-pin one — a USB-A to JK1 cable is still needed, the user's cable is probably exactly that.)
- **New lead: SD-card script mechanism (older/newer siblings).** `originals/manuals/samsung_s1050/S1050_Service_manual.txt` l.1199-1232 and 4324-4345: a *Full* firmware burn (`STS3105_FULL.ELF`) automatically backs up `LSCLUT0.BIN`, `DefectivePixel0.bin`, `DefectivePixel1.bin` to the SD card first; `EEPROM READ` = put a text script on the SD card, power on, the camera copies EEPROM to SD. Script = plain-text file `<model>ADJ.txt` with `adj_control save_e2prom 1`, `adj_control save_data_file 1`... (ST77: `originals/tools/samsung_st77_adj/st77_adj_103.zip`, 7 examples). The script body for EEPROM READ itself is not in the OCR text (probably an image on PDF p.~114).
- **Not confirmed for ST50:** `d123.elf` contains NO `adj_control` / `save_e2prom` strings and no `*ADJ.txt` name. It does have a Zoran **UART "Monitor"** shell (strings @0x4075c0..0x4088a0, source `Zcam/Zmisc/Monitor/*.c`): `cmdcr`/`cmdex` (command files), `delay`, "Call a function", GPP RAM read, `rfstest`/`wfstest`, `setp/getp`, `I43_SetUsbMode`, symbol file `A:\Main.sort.txt`. Reachable only via UART (JK1 pins 15/16) — needs an adapter, which the user does not have. Whether the monitor is enabled in this build is unknown.
- `raw2dng_v0.16.6.2.7z` (8 files: raw2dng/raw2nef/deadpix .exe + source) is a generic RAW converter, irrelevant to the backup.
- Practical conclusion: for the ST50 the safest backup candidates are (1) [string check: no `I:\\LSCLUT*/DefectivePixel*` literals in d123.elf, so any copy-to-SD would use a generic path builder — unverified] the "Full firmware auto-backs-up CLUT/DefectivePixel to SD" behaviour — look for the same in `d123.elf` (strings `C:\LSCLUT%d.BIN` -> `I:\...`), (2) finding the EEPROM Tool for another Zoran-era Samsung model (S850/S1050 share the protocol), (3) our own read-only USB tool.

### 5d-2. What the stock `d123.elf` burn does to the user area (loader decompile, 2026-12-13) — CONFIRMED statically
- `DownloadCard` passes the raw 64-byte header (file 0x100000) to `BurnGetHandle`, which copies header bytes into the burn context: `hdr+0x1c -> ctx+0xfa8` ("erase whole NAND first" if ==1), `hdr+0x24 -> ctx+0xfb4`, **`hdr+0x2c -> ctx+0xfb6` ("backup user area" flag)**. In the stock file all three are **0** (header words 7, 9, 11) -> no full erase, no backup/restore needed.
- The first received data block (file 0x100040..0x100640, 0x600 bytes, `ad` filler = the boot-header block) is what `ctx+0xf98` points to. Its byte at +0x234 (file 0x100274) is **0x01** -> **UPGRADE mode** (`BurnGetDualMBRSectionsMap` copies the old partition table, only rewrites the code area, aborts if code size differs or image partition would be destroyed). FULLBURN (re-partition, random unique ID) only happens if that byte is 0.
- Backup path exists too: `BurnNand` (0x80019d50) calls `NandUserAreaBackup` (0x8001956c) when `ctx+0xfb6 != 0` and `NandUserAreaRestore` (0x80019a2c) afterwards (spare blocks tagged `01 23 45 67 89 AB CD EF`; `backup failure!` aborts before erasing). Not used by the stock header.
- **Rule for any patched image:** keep the 0x100000 header and the 0x600-byte boot-header block byte-identical (UPGRADE=1, flags 0), keep every code-area size unchanged. Then calibration (`C:`) is not touched by design — the same thing as an official firmware update. Still residual risk: `C:` location in NAND is inferred, not proven.
- Camera boot code tries `I:\m105.elf` **before** `I:\d123.elf` (m105 = presumably a factory/service build, not available to us).
- NAND boot sector (`work/ST50_D123/carve/elf_0100640.elf`, entry 0x81000400, 0x4b8 bytes) is a plain NAND-to-DRAM loader: reads image size/offset from scratchpad vars `0x90009c10/9c0c` (filled by the boot ROM from the boot-header block), copies the main image to `0xa2000000-size`, jumps. **No SD/UART fallback in it.** So a recovery path after a broken app must come from the boot ROM (CFG straps) or from the Zburn SD loader — unverified.
- **Still unknown (brick risk):** if our app code is broken, can the camera still reach the SD update path? Who loads the Zburn loader ELF (file 0x200..0x100000, not part of the NAND payload) on a dead NAND — boot ROM from SD/UART/USB by CFG straps, or NAND boot area? Not answerable without the boot ROM.

## 5e. Resource volume, EEPROM image, key messages (2026-12-13)

- **`A:` = FAT16 volume `RESOURCE_A` embedded in `d123.elf` at file offset 0x8df240** (boot sector `e9 00 00 'Zoran   '`, 512 B/sector, 2 sectors/cluster, 35999 sectors, file ends ~1.3 MB before the end of the volume = free space). Extracted (7z opens it directly) to `work/ST50_D123/resA/RESOURCE_A.img` + `resA/x/` (194 files: GPU/codec `.BIN` blobs, `FONT/`, `BMP/`, `ICON/`, `JPG/`, `STRING/`, `WAV/`, `ZFONT.BIN`, `GAMMALUT*`, `LCLUT0-2.BIN`, `LT_CLBT.BIN`, `LT_DPC.BIN`, `ADC.BIN` (450 B, key/ADC table?), `USB*.BIN`, ...). There is **no `Main.sort.txt`** (the UART monitor's symbol file is not shipped).
- `A:\LT_CLBT.BIN`, `A:\LT_DPC.BIN`, `A:\COLDDATAFLAG.BIN` look like factory *defaults* of the per-unit files on `C:` (ClbtAf/DefectivePixel/ColdData). If so, a camera that lost `C:` would fall back to defaults (no lens-shading/defect map/AF calibration — degraded pictures, not a brick). **Hypothesis, not yet traced in code.**
- **`ST45_standard_data_100107.bin` (564 B, in `originals/manuals/samsung_tl100_st50_st45/ST45_standard_data_100107.zip`) is the service "standard data" EEPROM image** the EEPROM Tool writes to a camera. So the EEPROM is only 564 bytes — small enough to read/write by hand if we ever get the USB test-mode protocol. Header: `5f 00 00 00 01 00 00 55`, ASCII donor id, then param tables. ST45 not ST50 — same board family, not proven identical layout.
- USB: `USBMSINQSTR.BIN` = "Samsung Digital Camera"; `USBSTRINGS.BIN` = "SAMSUNG", "Samsung Digital Camera"; `USBMODEDESC.BIN` (54 B) is a mode table with markers 0x1111/0x2222/0x3333 and PIDs-like 0x2016, 0x3011, 0x0074/0x0075 (undecoded); `USBDEVDESC.BIN` = `ab 1f c0 00 01 00` (undecoded).
- **Key messages:** the app has a table at 0x8082bc2c: `{name ptr, press id, release id, index}` — SNAP1=0x102, SNAP2=0x101, UP/DOWN/LEFT/RIGHT=0x103-0x106, MENU=0x107, SET(OK)=0x108, TELE=0x109, WIDE=0x10a, DEL=0x10c, PLAYBACK=0x10d (release = +0x20 → 0x12x), POWER_OFF=0x1a1, mode dial `MSG_MODEKEY_*`=0x161-0x17d, `MSG_ENTER_TEST_MODE`=0xd112. The boot-time handler `sub_800aa690` switches on 0xd100-class messages. Key *producer* (ADC key scan task) not yet located; ~40 UI handlers compare against these ids (e.g. 0x80661274, 0x804c6710, 0x8039a400).

## 5f. Milestone 1 candidate: custom boot screen (2026-12-14) — READY FOR THE FIRST CAMERA TEST

- Boot logo = `A:\JPG\STARTUP1.JPG` (640x480 baseline JPEG, 4:2:2, 33,747 B, 33 clusters) inside the RESOURCE_A FAT16 volume in `d123.elf` (file offset 0x8df240 + 0x892000 = 0x1171240). Verified decode: the stock one is the white-grey Samsung ellipse logo.
- `tools/make_bootlogo.py` (git-ignored dir) draws a replacement (black, green frame, "SAMSUNG ST50 / CUSTOM BOOT SCREEN"), saves it as 4:2:2 baseline with the *same* DHT tables/SOF/SOS as the original, pads it with a COM segment to the **exact original size**, and writes it into a COPY of `d123.elf`. Result: `work/ST50_D123/bootlogo/D123.elf` (26,476,608 B, sha256 `b6d1257f…aca21`), **only bytes 0x1171243..0x1179610 differ from stock** (33,170 bytes), header @0x100000, boot-header block, all section sizes, FAT and the rest are byte-identical. 7z re-extracts the new JPEG from the patched volume (checked).
- Why this should be as safe as an official update: UPGRADE mode (§5d-2), no size change, no code change, calibration/user area not touched by design. Residual unknowns: (a) the WIDE+OK+PLAY trigger itself is still unverified on this camera (empty-card test was inconclusive, see §5b); (b) whether UPGRADE rewrites the A: partition at all (if not, the logo simply stays stock — harmless); (c) whether the camera's installed build (`Ver:00.9800C`) differs from this 2009-07-27 file (normal update should not care); (d) no verified recovery path if the update dies midway.
- Rollback: copy the original `work/ST50_D123/d123.elf` to the card as `D123.elf` and repeat the procedure (sha256 `14147ba6…0e0db2`).
- Test procedure for the user: full battery (or AC adapter), card formatted FAT in the camera or PC, copy `bootlogo/D123.elf` to the card root, nothing else needed; camera OFF, insert card, hold WIDE (zoom lever) + OK, press PLAY ~1 s, green LED blinks, camera powers off by itself (~30-60 s, do NOT remove battery/card), then power on and Setup -> Reset.

## 5g. MILESTONE 1 ACHIEVED (2026-12-14): custom boot screen works on the real camera

- User flashed `work/ST50_D123/bootlogo/D123.elf` via WIDE+OK+PLAY with the SD in. During the update the **red front lamp (AF-assist) blinked** (not the green one: `LedStart` drives GPIO group 3 / pin 0x13 taken from header words 4/5) and stopped when done; camera then booted normally.
- Start Image menu (UM): **Off / Logo / User Image**. "Logo" = `A:\JPG\STARTUP1.JPG` (the one we patched), "User Image" shows a `?` placeholder until a photo is saved via Resize -> Start Image. With **Logo** selected the **new black/green boot screen is shown** -> the payload/resource partition IS rewritten by the stock update path, and a modified payload is accepted (no signature/hash check on the resource volume).
- Side effect seen by the user: all system sounds (shutter, focus beep, etc.) that were switched off before were **back on** = settings reset by the update / Setup->Reset, as expected. Camera boots and works -> the burn path is confirmed usable; calibration still to be sanity-checked (test shot, AF, hot pixels).
- Corollary: the same path will carry code patches. Next: Milestone 2 (draw on the LCD) and 3 (read buttons) = same-size code patch in the app slices.

## 5h. Milestone 2 candidate: first own code on the LCD (2026-12-14) — READY FOR THE SECOND CAMERA TEST

- LCD text API (test-mode OSD, same one the version screen uses): `0x805d872c(x, y, attr, char* str)` draws a string (x,y in the 320x240-ish UI grid, attr=1 as the list text); `0x805d8548(w,h)` sets the cell/grid scale; `0x804acc74(fg,bg)` sets colours; `0x8020c5e4(buf,fmt,...)` = sprintf; `0x8005c6fc` = UART printf.
- The version screen (`TELE+OK -> PLAY`) is drawn by `sub_804b00d4`; its last statement is `jal printf(" Do Nothing with PicCheck Flag...\n")` @ **0x804b0364**.
- **Patch** (`tools/make_hello.py`, base = the boot-logo `D123.elf`): that `jal` now calls a 13-instruction stub placed over the **dead UART-monitor handler `rfstest`** (0x802e81ac, 1336 B, referenced only from the monitor command tables) which calls `draw_text(0x18, 0x90, 1, "HELLO FROM PATCH!")` and then tail-calls the original printf. 61 bytes changed in total (slice 2 only; file offsets 0x3fe400.. and 0x5c65b8). Disassembly of the patched slice checked with zword.
- Output: `work/ST50_D123/hello/D123.elf` (sha256 `4eb02051…`). Failure mode is confined to the version screen: normal boot/shooting never executes the stub.
- Zero-filled gaps in the image are NOT usable caves (they are referenced `.bss`-like data, verified); dead monitor handlers (`rfstest`, `wfstest`, `cgudis`, `cgucfgen`, ... ~100 handlers listed at table 0x802ee3c0..) are.
- Expected result: after update, `remove card -> power off -> TELE+OK held -> PLAY ~1 s` shows the usual version/test screen with an extra line `HELLO FROM PATCH!` near the bottom (y=0x90). If the text lands off-screen or overlaps, only x/y constants need changing.

## 5i. MILESTONE 2 ACHIEVED (2026-12-14): own code runs and draws on the LCD

- User flashed `hello/D123.elf`; on the version screen `HELLO FROM PATCH!` appeared. Code patch in a dead monitor handler works; payload code is not integrity-checked.
- Screen facts from the photo: the version screen now reads **`Ver:01.0630C`** (before our first update it was `Ver:00.9800C`) -> the stock `d123.elf` (build 2009-07-27) = **01.0630C**; the camera had an *older* build, our update was an upgrade. Text grid: 1 unit ~ 5 photo-px, LCD ~ 320x236 units; list rows are y=0x22..0x88 (7 rows, step 0x11), so **y=0x90 overlaps the last list row** -> use y >= 0xb0. Text is drawn with an opaque green background block (attr 1).

## 6. Next steps (obsolete, kept for history — see "START HERE" and `HUD.md` §6–§8 for the live plan)

The original Phase 2–4 plan (static analysis, USB probing, hardware dump) was overtaken: the flash is writable through the stock SD updater, own code runs
from the card, and the Doom ladder is complete. Current next tasks: live numbers in the HUD, HUD stamped into video (both in `HUD.md`).

## 5j. Milestone 3 candidate: key probe (built, NOT yet flashed)
- Build: `python -I -X utf8 tools/make_keys.py work/ST50_D123/bootlogo/D123.elf work/ST50_D123/hello/D123_keys.elf` → `work/ST50_D123/keys/D123.elf` (copy of hello/D123_keys.elf; camera only reads the exact name D123.elf) (195 bytes differ from bootlogo build, sha256 starts `0c6f2a8a1df9f55a`; same size, headers untouched).
- (A) HELLO text moved y=0x90 → 0xb0 (no overlap with the last list row). Stub still in dead monitor handler `rfstest` 0x802e81ac.
- (B) Key probe: test-mode UI message dispatcher @0x806459a0 (a0 = msg; switch on mode halfword @0x8082c408: 0xe000→0x8062aaec, 0xe100→0x8062ae20, 0xe200→0x8062b540, 0xe300-3→0x8062bb88, 0xe400→0x8062bf38; found via the lone `j 0x8062aaec` at 0x80645a14 — jal-callers don't exist, handlers are reached by `j`). Hook = `j cave` at 0x806459a0, displaced `ori v0,0xd820` into the delay slot at 0x806459a4 (was the `beq`, re-executed in the cave). Cave in dead handler `wfstest` 0x802e86e4 (disassembly verified with zword): for msgs 0x100..0x17f draws `KEY:xxx M:yyyy` (msg id, mode) at (0x18,0xc8) via sprintf 0x8020c5e4 + draw_text 0x805d872c, then rejoins at 0x806459ac.
- Test: flash as usual (WIDE+OK+PLAY, full battery), enter version screen (TELE+OK, PLAY), press buttons; expected ids: SNAP1 102, SNAP2 101, UP..RIGHT 103-106, MENU 107, OK 108, TELE 109, WIDE 10a, DEL 10c, PLAY 10d (+0x20 on release). Nothing shown = key events on that screen don't pass through this dispatcher (mode ≠ test) → next try hooking the global UI message loop.
- Rollback: flash `work/ST50_D123/hello/D123.elf` (milestone 2) or `bootlogo/D123.elf`, or stock `work/ST50_D123/d123.elf`.

## 5k. MILESTONE 3 ACHIEVED — buttons readable (user photo, flashed keys/D123.elf)
- Flash only starts if the SD file is named exactly `D123.elf` (first attempt failed because it was copied as `D123_keys.elf`).
- On the version screen the probe printed `KEY:xxx M:e200` (mode e200 → handler 0x8062b540). Observed ids (user-read): TELE 109, WIDE 10a, MENU 107, DOWN(macro) 104, LEFT 105, RIGHT 106, shutter 101, DEL 10c/10e (misread-prone, check), DISP 100 (user unsure), PLAY → switches to another test menu (A094…). Mode-slider (video/photo) emits 16a (MODEKEY range 0x161–0x17d); 16a also appears after some direction presses (idle/slider-state event).
- Screen is rotated 90° in the photo (camera held landscape, LCD portrait text is drawn along the long side); text coordinates in the draw API are in 5-photo-px units.
- Next: SD payload loader (read `I:\PAYLOAD.BIN` via the firmware's own FileX wrappers into free DRAM, flush caches, jump) so only ONE more flash is needed and all later experiments (framebuffer, Doom engine) are loaded from the card.
- PLAY on the test screen opens **CLBT INFO** (user photo): rows WB/AGC (LV10), OB CLBT (BLACK), FOCUS (infinity) all with green ticks (calibration present/valid after 3 flashes; 4th box empty/unknown). Corner texts a 12-character device code (not written here: the photos carry the same one in their metadata) and `1.0630C`.
- File layer found (app): `0x80165120(path,mode)`=open (mode 1/9 used by deb.log), `0x801652b8(h)`=close, `0x801656b4(h,0,1)` seek?, `0x80165654(h,buf,len,..)` write?, `0x8018faf4(path)`=file size by path (0 if missing), path parser `0x8018f938` (drive letters A:/C:/I:). SD marker files read by app: `I:\EnableTest.txt`, `I:\EnTestFwMode.txt` (0x80631608/0x8063166c), `I:\LT_BOOT.TXT`, `I:\deb.log` (log writer 0x80608e5c), `I:\AF_*.txt`.

## 5l. SD payload loader (built, NOT yet flashed) — `work/ST50_D123/keys/D123.elf` (rebuilt; replaces the 5j build in that folder) + `work/ST50_D123/keys/PAYLOAD.BIN`
- Firmware file API (all verified by decompile): open `0x80165120(path,mode)` (0=read, 1=write, 9=write+create; returns FILE* with magic 0x46494c45 or 0), read `0x80047b44(file,buf,size,&actual)` (clamps to remaining, 9=EOF), close `0x801652b8(file)`, malloc `0x80013c54(0,size,0,name,line@sp+16)`, free `0x800133fc(0,ptr,name,line)`, seek `0x80055adc(file,off)`, write `0x80165654(file,buf,len)`(→1 on ok).
- Loader (tools/make_keys.py part C, 544 B at 0x802e8200 in the tail of dead handler `rfstest`; hooked from the key-probe cave): on TELE (0x109) press in test mode: open `I:\PAYLOAD.BIN`, malloc 1 MiB, read, D-cache hit-writeback-invalidate (cache op 0x15) + I-cache hit-invalidate (0x10) over the range, `jalr buf` with a0=buf, print `RET %x`, free. Status text at y=0xd8: `LOAD n B` (x=0x18), payload text (x=0x80), `RET v0` (x=0xd0); errors `NO PAYLOAD.BIN` / `ALLOC FAIL` / `EMPTY FILE`.
- Demo payload `tools/make_payload.py` → PAYLOAD.BIN (77 B, position independent; draws "PAYLOAD RUNS", returns 0x1234). Later payloads can be iterated by just swapping the file on the card — no re-flash.
- Expected on the test screen after TELE: `LOAD 77 B`, `PAYLOAD RUNS`, `RET 1234`. Failure modes: stack/overflow or cache incoherence → hang/reboot (flash itself untouched).
- Other leads: SD marker files read by the app `I:\EnableTest.txt`, `I:\EnTestFwMode.txt`, `I:\LT_BOOT.TXT`, `I:\deb.log` (log) — effects unknown.

## 5m. MILESTONE 4 ACHIEVED — code runs from the SD card (user photo)
After TELE on the test screen: `LOAD 4d B` (77 B read), payload text, `RET 1234` — the SD loader (§5l) works: FileX open/read/malloc, cache flush and call into freshly loaded code all fine. Further payloads need no re-flash (just replace `PAYLOAD.BIN` on the card; flash `keys/D123.elf` stays installed). Payload text and RET overlap on screen (x=0x80 vs 0xd0; cosmetic).
- Next (blocked on a C compiler): no gcc/clang/zig on this PC (docker present). `pip install ziglang` (zig cc targets mipsel) was refused by the permission classifier — needs the user's explicit OK. Without a compiler payloads must be hand-assembled in Python (OK for diagnostics, not for Doom).
- Display RE leads (no hardware needed yet): Zoran `Os/Display/*` (Display.c 0x80029468, Layer/Osd/Osd.c init 0x8002aa6c, Layer/Image/Image.c 0x80027c94, Buffer.c 0x8002b06c, `Os/Gdi/Display.c` 0x8015a624, `Zcam/Commands/AppOsd.c` 0x8017b0bc), draw_text → queued `0x801b253c`→`0x8017aeec`; LCD = SEC LTV236WQ-F07 / CASIO COM27T2N22U (string hits), "DirectDrawDisplay", "ApsFlipFrameBuffer". Plan: a dump payload (open mode 9 + write 0x80165654) writing OSD/YUV buffers and globals to SD for offline analysis, then find a full-screen blit path.

## 5n. C toolchain + relocatable payloads (built; not yet tested on camera)
- `pip install ziglang` (user-approved) → zig 0.17.1 (`python -m ziglang cc -target mipsel-freestanding -mcpu=mips32 ...`, linker `python -m ziglang ld.lld`). Files: `payload/{crt0.S,link.ld,fw.h,build.py,demo.c,probe.c}`. Build: `python -I -X utf8 payload/build.py payload/probe.c work/ST50_D123/keys/PAYLOAD.BIN` (intermediates in payload/build/, gitignored).
- Format: image linked at 0 + reloc table (R_MIPS_32/26/HI16); `crt0.S` self-relocates (base must be 64 KiB aligned: the loader now mallocs 1 MiB+64 KiB and aligns the buffer), zeroes bss, flushes caches, calls `payload_main(base)`. Needs flash of the rebuilt `keys/D123.elf` (loader alignment change, 568 B loader).
- `probe.c` → `I:\DUMP.BIN` records [addr][len][data]: low globals 0x80000000+64K, display params 0x800a9800, 0x80860000+16K, app state 0x8082c000, memory-pool objects *(0x800a9b88)/*(0x800a9b8c) (global pool for allocs ≥0x9600). `demo.bin` = C hello (copy to PAYLOAD.BIN to test the toolchain alone).
- RE notes: memory pools (`Os/Dcu/Dram.c` has per-client memory protection); test-mode dispatcher 0x806459a0 is reached through tail-jump thunk 0x8064a2a4 inside a big mode state machine (UI loop not yet found); key messages are produced by a scanner posting via 0x801a1038 (not located).
- Incident: a cleanup `rm *.elf` removed `keys/D123.elf` (regenerated byte-identically from tools/make_keys.py; no original data lost).

## 5o. First dump analysed (`work/ST50_D123/dumps/DUMP.BIN`, 92 KB, ok)
- C-payload toolchain works on hardware (relocation, bss, caches, file create+write). Text on the test screen must stay at y ≤ 0xdf (screen height 240 units; y=0xe8 clips).
- Display params @0x800a9870..: LCD 320x240 (words 320/240/960/480).
- DRAM = 64 MiB (0x80000000–0x84000000). Allocator block table (16-byte records {file*, size|flag, addr, line}) at 0x80861770.. (small ones later up to 0x80864000): global pool 0x809cc720 (3.1 MB; pool objs *(0x800a9b88)=0x808c5f00, *(0x800a9b8c)=0x808c5d98), thread pool 0x809fc500 (1 MB), Gdi/Bitmap.c 0x708000 B @0x80b2cce0, StillPreview 0x708000 @0x80b9d500 & 0x80c0dd20, 4×0xa65c00 @0x83f599c0/0x83eb33e0/0x83e0ce00/0x83d66820, 0x1100000 @0x80c7e540, **Os/Display/Layer/Osd/Osd.c 0x271a0 B (=320x250x2?) @0x80910480** (second 0x271a0 tagged OsThread.c @0x80912bc0).
- Next: probe2 (payload/probe2.c) dumps those display buffers → `I:\DUMP2.BIN` to identify the OSD framebuffer pixel format by rendering it on the PC.
- DUMP2 result: Osd.c 0x271a0 block @0x80910480 is NOT a pixel buffer (structured data); Gdi/StillPreview 0x708000 blocks look like signed-16 data (0x80/0x7f/0x01/0x00 bytes) — not RGB/YUV frames. GDI text path: `draw_text 0x805d872c → 0x801b253c → 0x8017aeec → 0x80156cf0(gdi_ctx=*(0x8007d8ec), x, y, ...)` with a polymorphic backend: `*(*(ctx+0x18)+0x50)` = ops table {measure, draw}. Probe3 (payload/probe3.c → I:\DUMP3.BIN) pointer-chases ctx/OSD globals/display table (depth 3, 0x100 B per object) to find the surface descriptor (base, stride, bpp).

## 5p. GDI surface found (DUMP3)
`*(u32*)0x8007d8ec` = GDI context @0x8090bb80: [0]=surface base **0x80af48c0**, [1]=0x00f003c0 → **960x240**, [2]=8 → **8 bpp** (palette indexed); [5]=bitmap object 0x8090be30 (tag Os/Gdi/Bitmap.c), [6]=font object 0x80925ed0 ("FontEng20x20"). The block `Hce/hce_Main.c` 0x384000 B @0x80af48c0 = 16 planes of 960x240x8 (0x38400 each). Panel is 320 RGB triplets = 960 sub-pixel columns? (unverified: 960 = 3x320). probe4 dumps ctx+3 planes to I:\DUMP4.BIN and paints a 16x16 index grid at surface (300,120) to see palette colors on screen.

## 5q. MILESTONE 5 — drawing into the LCD from a payload (probe4 photo)
Writing 8-bit palette indices into the GDI surface (`*(0x8007d8ec)[0]` = 0x80af48c0, 960x240x8) shows on the LCD at once (palette grid over the test screen visible). Index 0 = black/transparent, 2 = green (text bg), 6/7 = text. How 960 columns map to the panel (3 sub-columns per pixel?) and the index->RGB palette are still unknown.
- UI message queue `0x800abdcc`; receive `0x8006c0a0(queue, u32 msg[2], ticks)` (0xffffffff = forever), as used by the UI loop `0x800aadbc` / `0x801a12d8`. A payload can own the loop: draw frame, `q_recv(UI_QUEUE, m, 2)` as frame pacing + key input. Ticks `0x8006a9a4()`, sleep `0x8006ee5c(ticks)`.
- Router chain: queue -> 0x800aadbc -> 0x805d44a0 -> 0x80649ea8 (mode thunk) -> test dispatcher 0x806459a0.
- `payload/gfx.c` -> PAYLOAD.BIN (1820 B, 23 relocs): full-screen 16x16 index chart, key-controlled 48x24 block (arrows move, SET changes colour, MENU exits and restores the old plane; safety exit at 20000 frames), readout `M:<msg> F:<frames> T:<ticks>` at (0x70,0xd0). Disassembly checked (fw addresses, cache ops, reloc bounds); NOT yet run on hardware. No re-flash needed (D123.elf unchanged).
- Open: palette RGB, tick rate, flicker/frame cost, whether UI messages dropped while the payload runs matter. Next: Doom port (doomgeneric-style: 320x200 -> surface, keys from UI queue, WAD read via fw_open/fw_read + seek 0x80055adc, malloc heap).

### 5q-bis. gfx.c on hardware (photo; screen was photographed rotated 90°: screen x = photo vertical, screen y = photo horizontal)
- Chart visible, block (index 255) was drawn but dark/unnoticed; arrows/OK did NOT move it, per-frame text redraw flickered, counters unreadable. Photo palette (rough, overexposed) saved to work/ST50_D123/dumps/pal_photo.npy: index high 2 bits look like brightness/alpha steps (rows 0-3 bright ... 12-15 dark), so the OSD likely blends with video.
- Next: `payload/keytest.c` -> PAYLOAD.BIN (1264 B): logs every q_recv(UI_QUEUE) return {rc,m0,m1,ticks} to I:\KEYLOG.BIN (also gives tick rate), static text updated only on events, exit on MENU / 30000 ticks. gfx.c never wrote a file (no dump expected from it).

### 5q-ter. KEYLOG result (30 s, tick = 1 ms confirmed: 30142 ticks)
- `q_recv(UI_QUEUE, m, 100)` works (rc=0). Queue carries periodic timers: m0=0x2a00 every ~33 ms (30 Hz, vsync-like), m0=0x600 param 0x81 every ~100 ms.
- **Key messages are {m0=0x100, param=keycode}; firmware dispatches v = m0|param** (0x80649ea8: `s0 = a0|a1`; TELE = 0x100|0x09 = 0x109). gfx.c compared only m[0] -> keys never matched (bug in gfx.c: must test `m[0]|m[1]`). Logged: 0x100|0x8d, 0x100|0x8f (unknown, 0x18d/0x18f), 0x100|0x01 (shutter).
- keytest v2 (periodic filtered, event-only redraw, MENU exit, 60 s cap) built, to be run next.

### 5q-4. keytest v2 on hardware: keys do NOT arrive while the payload blocks inside the TELE handler
60 s run: 2399 periodic msgs, only ONE non-periodic (0x100|0x8f at ~30 s); arrows/OK/WIDE/etc. never arrived. Hypothesis: the key scanner stops posting while the UI thread is still inside the handler of the previous key (so a payload must NOT loop inside the handler). Message filter: `0x801a1038` posts {msg,param} to queue 0x800abdcc unless `0x801a0e40(msg)` (bit (msg>>8) of mask table 0x801b4b68; set/clear fn `0x801a0e74(msg, set)`) or `g_800a9ddc==1` (it is 0).
- New design (no re-flash): payload patches the dispatcher entry in RAM (`0x806459a0` word0: `j cave` -> `j hook_entry`), runs `hook_c(msg)` for every message that reaches the test dispatcher, then jumps on to the old cave (key probe + TELE=reload). Payload stays resident by overwriting the loader's saved malloc pointer (entry_sp+0x5c, crt0 now passes entry sp as a1) with a dummy block. Built as `hook.c + hook.S` (`build.py a.c,b.S out.bin`; 1536 B). hook v1 only tallies distinct messages (does 0x2a00 reach the dispatcher? how often?), shows `HOOK V:.. n= c=` on key messages, OK key (0x108) writes I:\HOOKLOG.BIN {msg,count,first,last ticks}.
- If it works: Doom loop = coroutine (own stack) resumed from hook on each timer message, keys from the same hook.

## 5r. MILESTONE 5 DONE: resident hook works; game-loop timer and all keys found (HOOKLOG on hardware)
Resident RAM hook at 0x806459a0 (payload hook.c/hook.S, no re-flash, survives return from the TELE handler) receives EVERY message that reaches the test dispatcher:
- **0x2a00 = 30.0 Hz timer (frame tick)**, 0x681 = 10.0 Hz timer. 5234 calls in 130 s.
- **Keys (v = m0|param)**: UP/DISP(same button) 0x103, DOWN(macro) 0x104, LEFT 0x105, RIGHT 0x106, MENU 0x107, OK 0x108, TELE 0x109, WIDE 0x10a, shutter half 0x102, full 0x101, DEL 0x10e. 0x18d/0x18e = other camera events (appeared spontaneously). No release messages seen in a tap test (held-key/repeat behaviour still to be measured).
- Previous blocking-loop approach lost keys because the UI thread sat inside the key handler; solved by hooking.
- Next: hold/release/repeat measurement; palette (index->RGB; photo estimate in work/ST50_D123/dumps/pal_photo.npy: high 2 bits of index look like brightness/alpha steps); coroutine (own stack) for a blocking game loop driven by the 30 Hz tick; then Doom port. Card is mounted as D: while in the reader; I can copy PAYLOAD.BIN there myself.
- hook2.c (3.2 KB): 30 Hz frame skeleton: 320x200 src buffer -> 960x240 surface (3x per pixel via LUT, 32-bit stores) + cache_wb per frame; arrows move a 16x16 block (held = repeat within 200 ms), OK recolours, MENU restores the screen and writes I:\HOOK2.BIN {hdr8: n,frames,sum_ms,max_ms,min_ms,t0,t1,missed; then {msg,tick} per non-timer message}. build.py now uses -fno-strict-aliasing.

## 5s. Hold/repeat + benchmark (hardware)
- Key hold = autorepeat messages: first repeat ~330 ms after the press, then every ~170 ms; no release message (treat as released ~200 ms after the last message). hook2 demo: stable 30.0 fps, frame 14-20 ms incl. 320x200 build + 3x blit (10-13 ms) + flush.
- BENCH.BIN: 20M-iteration dependent loop = 1282 ms (64 ns/iter, CPU roughly 100-150 MHz class); 20 MB word copy 1199 ms (~17 MB/s); 10 full-surface fills 92 ms (cached) / 102 ms (KSEG1 uncached); 10 full cache flushes 12 ms; **fw_malloc(0,..) succeeds up to 32 MB** (all tried sizes); SD sequential read 4 MB in 617 ms (6.5 MB/s), 20 random 4 KB reads 39 ms; DOOM1.WAD not on the card yet.
- Doom outlook: memory fine, SD streaming fine, CPU limits it to ~10-15 fps at 320x200 -> use low detail / smaller view if needed.

## 5t. OSD palette is programmable (static analysis)
`SpectraCoreSetPalette` (0x8061f734; palette ptr+count) converts each 0x00RRGGBB entry to YCbCr (BT.601: Y=((66R+129G+25B+128)>>8)+16, Cb/Cr standard +128) and calls `0x801b228c(index,Y,Cb,Cr,alpha)` -> `0x8017abd0` builds word `(alpha&3)<<24 | Y<<16 | Cb<<8 | Cr` and writes it with `0x80024f84(0x80024db0(2), index, 1, &word)` = hardware OSD CLUT. fw.h now has `set_pal_yuv` / `set_pal_rgb` (alpha meaning to be confirmed: Spectra uses 2). Test payload `pal.c`: 256 entries = 4 alpha groups x 64 RGB colours, 16x16 index chart. Doom palette (PLAYPAL) can be installed exactly. Palette persists until reboot (the firmware UI uses a few low indices; reboot restores).
- Doom port plan: doomgeneric (cloned to work/doomgeneric_src/, GPL, git-ignored via work/), CMAP256, RESX 320 x RESY 200, own libc shim (string/ctype/printf/stdio over fw_open/read/seek, malloc via fw_malloc, setjmp for exit), one doomgeneric_Tick per 0x2a00 tick from hook_c on its own 256 KB stack, DG_GetTicksMs=fw_ticks, keys from hook messages with auto-release (~250-400 ms), hook consumes messages while Doom runs (skip cave). Needs DOOM1.WAD on the card (user supplies).

## 5u. Doom port built (not yet run on hardware)
- Source: doomgeneric (git clone ozkl/doomgeneric -> work/doomgeneric_src/, ignored). Our code in payload/doom/: `inc/` (own minimal libc headers), `libc.c` (bump arena over one fw_malloc block, string/ctype/stdio over fw_open/read/seek/filesize + log buffer, own vsnprintf, 64-bit division, soft-float stubs), `glue.S` (call_on_stack, setjmp/longjmp, hook_entry that can CONSUME the message), `dg.c` (DG_* + payload_main + hook_c), `files.txt`. Build: `PL_CFLAGS="-O2 -DNORMALUNIX -DCMAP256 -DDOOMGENERIC_RESX=320 -DDOOMGENERIC_RESY=200 -I payload/doom/inc -I <doomgeneric dir> -w" python -I -X utf8 payload/build.py @payload/doom/files.txt out.bin` (build.py now takes @listfile, PL_CFLAGS, compiles in parallel). Result 548 KB (image 490 KB + 14.6k relocs, bss to 0xc35a0 < 1 MB loader buffer).
- Runtime: payload_main (inside TELE handler) = WAD sanity check (size/header/fw_seek to directory) -> doomgeneric_Create on own 256 KB stack (args -iwad I:\DOOM.WAD -mb 8; arena 14 MB) -> installs resident hook; hook_c: 0x2a00 (30 Hz) = one doomgeneric_Tick (on own stack, exit() = longjmp), key messages -> Doom keys with auto-release (320 ms first, 220 ms repeat); hook consumes everything while running. DG_DrawFrame applies palette via set_pal_rgb (alpha 0 = opaque; alpha 1..3 = increasingly translucent over the live image, confirmed by photo) and blits 320x200 -> rows 20..219 of the 960x240 surface (x3). Keys: UP/DOWN/LEFT/RIGHT = arrows, shutter(full) = fire, OK = use, WIDE = run(shift), TELE = Enter, MENU = Esc, DEL = 'y'. Log -> I:\DOOMLOG.TXT (on init end and exit); each printf line is also drawn at (0x10,0xd0).
- User's WAD: full DOOM.WAD v1.9 (11159840 B, md5 1cd63c5d...) from their own copy; work/wad/ (ignored, *.wad in .gitignore); never publish.
- Unverified: fw_seek semantics, init duration, speed (expected ~10-15 fps), stack/unaligned-access problems.

## 5v. PC emulator for payloads (unicorn) — Doom payload runs under emulation
`payload/emu/emu.py <payload.bin> <payload.elf> [frames] [outdir]` (needs `pip install unicorn pillow`): maps 64 MiB RAM (KSEG0 0x80000000 -> phys 0), loads the payload at 0x80200000 (exercises crt0 self-relocation), stubs the firmware API by address (file I/O mapped to `work/emu_card/`, `I:\DOOM.WAD` -> `work/wad/DOOM.WAD`, malloc bump, ticks virtual, `set_pal_yuv` -> palette for rendering, `draw_text` prints), calls `payload_main`, then drives the patched hook with 0x2a00 ticks and key messages and dumps PNGs of the 960x240 surface (every 3rd column) to `work/emu_out/`.
Result for `DOOM_PAYLOAD.BIN` (build of §5u): init OK in 0.8 s host time, 14.6 MB of firmware heap, title screen, menu, in-game E1M1 render correct, 400 frames without a fault (no unaligned access / null deref / loop). Cost: median ~2.0 M MIPS instructions per tick (incl. blit), level load spike ~38 M. NOT verified by the emulator: real fw_seek semantics (emulator seeks absolutely), cache/timing behaviour, real fps (estimate 10-15 fps).

## 5w. Doom on hardware: first run + OSD index/blend finding
First hardware run: init OK (DOOMLOG.TXT identical to emulator, fw_seek is absolute, WAD read OK), demo renders, but (a) colours looked translucent/washed, (b) keys dead, then froze.
PAL2 test (payload/pal2.c, 4 phases of programmed alpha, photographed): the chart was identical in all 4 phases -> the alpha in the CLUT word has NO visible effect; instead the **top 2 bits of the 8-bit index choose the blend level** (indices 0-63 opaque, 64-127 slightly, 128-191, 192-255 more translucent over live view). Index 0 is opaque. => Only indices 0..63 are usable as solid colours (6-bit palette). (Hypothesis: per-bank alpha register; not looked for. Spectra's own palette setter passes alpha=2.)
Fix in dg.c: median-cut of the 256 Doom colours to 63 + black at index 0 (`quantize()`, lut[] in the blit), re-done on every palette change.
Keys/freeze hypothesis: tick (~80 ms) slower than 30 Hz timer -> backlog of 0x2a00 fills the UI queue, keys dropped, system stalls. Fix: ignore a 0x2a00 arriving < 8 ms after the previous tick finished. Both fixes unverified on hardware.

## 5x. Doom run 2 (hardware): runs without crashes; black = transparent, holds dead
User report: Doom ran stably. Pure black (and/or index 0) shows the live view (colour key) -> fix: all palette colours lifted by 10, index 0 never used (borders use darkest colour). Held keys did not repeat -> windows widened (650 ms first, 350 ms repeat) and every key message is logged (ring of 300, written to I:\DOOMKEY.TXT when DEL is pressed) to see the real repeat timing. New: TELE = next weapon / DEL = previous weapon in game (Enter / 'y' while the menu is open; key_nextweapon='n', key_prevweapon='b').
Audio: not investigated. SFX are plain PCM lumps (DS*), music is MUS (needs a synth, too heavy for this CPU).

## 5y. Doom run 3: key logic
DOOMKEY.TXT from hardware: repeats do arrive (gaps 146-317 ms, first one ~650 ms late) because messages are only handled after a Doom tick returns. Bug found: the release after the 120 ms tap window made the first repeat count as a fresh press (short window again) -> flicker. Now: a message < 520 ms after the previous one of the same key = continuation (window 250+min(dmax,250) ms, dmax = recent max tick time), otherwise a tap (160 ms). Doom's angleturn[0]/[2] set to 720 (no slow-turn ramp). DOOMKEY.TXT (written on DEL) now starts with `# frames slow dmax`. No raw key-state poll known (the scanner that posts {0x100,code} was not located; jal sites of 0x801a1038 listed via jals.py).

## 5z. Doom: full-screen 320x240
DG_DrawFrame now stretches 200 -> 240 rows (every 5th source row doubled via memcpy of the output row), so no borders and Doom's intended 4:3 pixel aspect. Low detail was measured in the emulator: only -16 % instructions (2.03 M vs 2.42 M per tick), left OFF (detailLevel=0). Emulator profile (hi detail): DG_DrawFrame 32 %, R_DrawSpan 20 %, R_DrawColumn 14 %, __divdi3 9 % (FixedDiv). Buttons on the camera: MENU; round pad DISP(=UP) / flash(=LEFT) / timer(=RIGHT) / macro(=DOWN) / OK; PLAY; DEL; top: SMART, POWER, shutter, W/T lever; mode slider on the side. Free of Doom use: SMART, PLAY (message ids not probed).

## 5aa. Doom run 4 (hardware) stats
DOOMKEY.TXT header from the camera: `# frames 1084 slow 1083 dmax 46` over 81 s of play -> ~13.4 fps average, a Doom tick takes <= ~46 ms (recent max); "slow" counts tick-to-tick spacing > 45 ms (i.e. practically always, since we drop backlog timer messages). Key repeat stream during holds: ~200 ms apart (first gap ~330-650 ms) -> windows of 250+dmax ms keep a held key down. Full-screen (200->240 rows) works. OK was KEY_USE only (shutter = fire); user wanted OK to shoot -> OK now sends FIRE+USE together.

## 5ab. Doom: OK back to USE only; saving without a keyboard
OK = KEY_USE again (shutter = fire). Save menu: Doom needs a non-empty description before Enter saves; `autoname()` in dg.c fills "GAME n" when the slot is empty and the string prompt opens (saveStringEnter), TELE (= Enter in menu) confirms, MENU cancels. savegamedir = "" (files in card root: I:\doomsavN.dsg, temp.dsg); libc rename() = copy (no firmware rename/delete known). Verified in the emulator (new game -> save -> doomsav0.dsg identical to temp.dsg, "GAME SAVED."); emulator accepts KEYSEQ='{"frame":msg}' env and SHOTALL=1. Note: two taps of one key < 520 ms apart count as one hold (second press swallowed).

## 5ac. Doom: aiming without a mouse
User: aiming with key taps/holds is hopeless. Now (dg.c, runs on Doom's stack in tick_fn): in play, LEFT/RIGHT (0x105/0x106) add a fixed turn directly to players[].mo->angle per message: 4/8/14/20/26/32 deg for the 1st/2nd/... consecutive message (gap < 520 ms), spread over following ticks (half of the pending amount per tick). Menus still get arrow keys. While the fire button is down, aim_assist() tries P_AimLineAttack at 0, +-1.5, ... +-15 deg and snaps mo->angle to the first shootable target. Emulator: turning verified visually (taps small, hold ramps to a full turn in ~1.5 s); aim assist only exercised (no monster at E1M1 start).

## 5ad. Doom: 3-step turning, first sound attempt
Turn per message: 10 / 22 / 40 deg (1st / 2nd / 3rd+ consecutive message within 520 ms).
Sound (payload/doom/snd.c, i_sound.c patched in work/doomgeneric_src to always use DG_sound_module): firmware audio path found by RE — strings `A:\Wav\*.wav`, command names DirectPlayWav/Ex/Repeat. `DirectPlayWav(idx, flag)` @0x80167118: flag!=0 spawns a firmware thread (0x8006db9c, name "DirectPlayWav", entry 0x80167108 -> 0x801b2e98(idx)) that plays wav-table entry idx; flag==0 plays inline (blocks). Entry table = 100 x 28 bytes behind `0x801b2d1c(idx)` (lazy-allocated 0xaf0 B block, ptr in 0x801b4eb4): +0 PCM ptr, +4 PCM byte count, +8 WAVEFORMATEX (tag, ch @+2, rate @+4, avgBytes @+8, align, bits), +0x1a used flag. Player core 0x80178a08(fmt, pcm, size, flag, 1) (blocking, mutex g_801b7aa4, feeds codec buffers via 0x80087b88). snd.c converts Doom DS* lumps (8-bit unsigned, header 3/rate/len + 16 pad) to 16-bit mono PCM, fills private entries 90/91 alternately, calls DirectPlayWav(idx,1); one sound at a time (new ones dropped until estimated end). Plus a 0.2 s ~460 Hz square beep at start as a self-test. Emulator: stubs 0x801b2d1c/0x80167118 dump WAVs to the out dir (conversion looks sane). UNVERIFIED on hardware: whether the firmware accepts 16-bit/11025 Hz from our entries, thread creation from the hook context, volume/mute settings (g_8082c42b?). Music: none.

## 5ae. Normal-mode overlay research (2026-12-14)
- Hook point for ALL modes: UI event handler `0x805d44a0(m0,param)` (called by the UI loop 0x800aadbc). Key events are m0=0x100, param = key id: SMART 0x0b, PLAY 0x0d, UP/DISP 3, DOWN(macro) 4, LEFT 5, RIGHT 6, MENU 7, OK 8, TELE 9, WIDE 0x0a, shutter half 2 / full 1, DEL 0x0e; Power = 0x18d (m0=0x100,param=0x8d). Timers 0x2a00 (30 Hz) and 0x600/0x81 (10 Hz) are delivered in test mode too. Payload hook (`payload/ovl1.S` trampoline, `ovl*.c`): `j ovl_entry` at 0x805d44a0, delay slot keeps `addiu v0,zero,0x6c00`, trampoline replays `addiu sp,sp,-0x30` and resumes at 0x805d44a8.
- Mode halfword 0x8082c408: test screens 0xe200/0xe000 (PLAY opens 0xe000 CLBT INFO). Power on the test screen = real power-off (lens retracts), RAM hook is lost. The test mode is selected at boot by the key combo; there is no way to reach normal mode with a live RAM hook. Probe 4 (blind switch to mode 0x1000 by replaying the 0xd288 branch of 0x804bf098: `mode=0x1000; 0x804be7d8(); 0x804b3880()`) blanked the live view and hung inside those calls; probe 5 (uart_printf trace via 0x8005c6fc hook, `ovl5.*`) was built but not run.
- The 16 "planes" block at 0x80af48c0 is NOT 16 OSD planes (planes 1..8 hold other data); only plane 0 is the OSD surface. Never write beyond 960x240.
- Decision: re-flash with `tools/make_smart.py` (input keys/D123.elf -> `work/ST50_D123/smart/D123.elf`, 73 bytes changed): word0 of 0x805d44a0 -> `j 0x802e8794`; cave (19 words, in the dead tail of `wfstest`) calls the SD loader 0x802e8200 when (m0,param)==(0x100,0x0b) and swallows the event, otherwise replays the displaced prologue. Normal boot + SMART now loads `I:\PAYLOAD.BIN` in any mode. Rollback images: `work/ST50_D123/rollback/D123_keys_current.elf` (current flashed build), `work/ST50_D123/d123.elf` (stock). First payload for it: `payload/ovl6.c` -> `work/ST50_D123/keys/OVL6.BIN` (draws test panel on OSD plane, SMART toggles/dumps, logs I:\OVL6LOG.BIN / I:\OVL6DUMP.BIN). Open: is plane 0 visible in normal mode, does loader malloc(1 MiB) succeed there, photo baking via the date-stamp bitmap/alpha-map function 0x80103498 (sets ctx+0x209c.. from a bitmap struct {buf,w,h,...}).

### §5af DISP (Info/Up) in normal shooting mode — findings (RE only, nothing flashed)
- Physical DISP = UP key = message 0x103 (the 0x100 message in the key table is unused by the pad). Handler for shooting mode 0x1000: `0x804bc898` (key>=0x103 fallthrough → `0x804bd0c4`).
- Info-screen state: `S = *(u32*)0x800a9a70`, state word `S+0xc8`, values 0/1/2, cycled at `0x804bd10c..0x804bd120` (`v=S[0xc8]; S[0xc8] = v ? v-1 : 2`, i.e. 2→1→0→2), then printed via uart_printf and applied at `0x804bd144`: state 1 → `0x804bdeb0` (widget show: 0x805f6ab0(1), 0x80607a58, 0x805f4858, 0x804b3cb8), state 0 → `0x804bdd98` (0x804e6b10(1)), state 2 → inline at `0x804bd18c` (0x805f6f3c(), 0x805e7780(0,0x274,-1,-1,..)). All end in `0x80179bd8(3)` + uart print. UI is a widget system (ids 0x252/0x253/0x274); redraws are by show/hide of widget groups.
- Plan: patch the state-0 branch (`0x804bd17c beqz v1,0x804bdd98`) to a cave that draws HUD text with `draw_text 0x805d872c` then `j 0x804bdd98` (no file I/O, no malloc). Unknown yet: whether OSD text survives the next widget redraw in live view.

### §5ag Normal-mode code injection: what works (disp4 result)
- All earlier hangs (v1, smart2, disp 6b, disp2, disp3) came from jumping into caves at 0x802e8xxx (slice 2, dead UART-monitor handlers): that memory is NOT usable in normal mode. Caves in slice 3 (0x805d4ba4..0x805d4c80: the 11 debug-print stubs for table entries 5..15, table pointers redirected to the entry-2 stub) execute fine.
- Plane 0 IS visible over live view: direct stores (KSEG1 alias base|0x20000000, 960x240, indices 1..6 = white, black, dkgrey, grey, ash-blue, cyan) drew a bar at rows 200..223 and survive until LCD sleeps. `draw_text` called from the UI thread (key-table cave) hangs the UI -> never call it there.
- v5 (make_disp5.py + test_disp5.py): PRE swaps the saved ra (frame slot sp+0x2c of 0x805d44a0) for POST so code runs after the stock UP/DISP handler; POST shows a dark-grey band when S[0xc8]==0. Cave data words POSTRA/HUDON live at 0x805d4c78/7c.
- disp6 result (photos): windows S+0xc0.. and 0x8082c400.. identical before/after a DISP press and across the two stock info screens -> S[0xc8] is NOT the live-view info state; mode halfword low bits = 1 (mode 0x1001, handler 0x804b4ebc via 0x80647298). Plane rows 200..223 appear along the right edge of the physically rotated LCD (screen is 90deg rotated vs. plane: plane x = long axis).
- v7 (make_disp7.py + test_disp7.py): own press counter in the key-table cave (stock, stock, HUD-and-swallow); gate mode 0x1000/0x1001; placeholder band rows 200..239 index 3. Emulator-verified; not yet flashed.
- v10/v11 results: live-view mode halfword = 0x2010 (handler 0x80661274 via 0x80648adc); gate = 0x2xxx class. v10 (swallowing the 3rd DISP) showed the band but the stock screens then stopped changing -> never swallow key events. v11 (no swallow, band toggled every 3rd press) works. v12 (make_disp12.py + test_disp12.py): on the 3rd press the cave re-enters 0x805d44a0 once with the same (m0,param) so the stock handler toggles twice (net no change) and draws the band => cycle [A, B, +HUD]. Stock DISP state (maybe *(u16*)(*0x8082cbb8 + 0x12) & 0xc00) still unknown.
- **v12 (disp12) verified on hardware**: stock DISP presses from boot: simple -> 1:complex -> 2:simple -> 3:(complex flashes briefly, double toggle) simple + dark-grey band at plane rows 208..239 -> 4:complex (band erased) -> 5:simple -> 6: simple+band ... i.e. cycle [complex, simple, simple+HUD]. Flashed image = work/ST50_D123/disp12/D123.elf (on top of keys build; cave in freed key-stub area 0x805d4b7c..0x805d4c94, table[3] redirected, keys 0,1,2,5..15 -> stub 0x805d4b68). Known wart: brief complex-screen flicker on the HUD press. Next: real HUD graphics (needs asset storage: SD file load in normal mode or compressed data in a safe region), flicker removal (find stock state var), photo baking.

## 5ah. disp13/disp14 (HUD) — 2026-12-14
- disp13 on hardware: "more or less ok" — HUD band always over the simple screen (pixel-sample detection of the complex screen); brief complex-screen flicker on the double-toggle press remains.
- disp14 (built + emulator-tested, NOT yet flashed): cave = bootstrap only (56/66 words): first DISP press mallocs 0x30000, opens `I:\HUD.BIN`, reads, flushes caches, calls its entry (returns `hud_key`); every DISP press then calls `hud_key(s1,s2)`. HUD.BIN = `payload/hud.c` + generated art (`tools/make_hud_img.py` from DOOM.WAD -> one 320x84 image, index 0 transparent, 40 colours at OSD idx 24..63, plane rows 156..239; `tools/gen_hud_data.py` -> payload/build/hud_data.c). State machine identical to disp13, in C. Test: `tools/test_disp14.py` (cycle [C,S,S+HUD], no-card pass-through OK).
- Open risks: file I/O from the UI thread in normal mode; stock redraw may erase HUD pixels above row ~206 on the C->S press; OSD idx 24..63 possibly used by stock UI.

## 5ai. Baking the overlay into photos — static findings (2026-12-14, not yet tested on hardware)
- Date imprint = a hardware **LDC** stamp (source tag `Os/Path/Ldc.c`, asserts `psTimeStamp->{pbyBuffer,uiWidth,uiHeight,uiFrameWidth,uiTop,uiLeft}`, `sTimeStampFormattedBuffer`). Font `A:\Font\DateImprint11x22.bin` (loader fn 0x804e3ae0).
- Setter `0x80103498(a0=ldc/path ctx, a1=psTimeStamp, a2, a3, [sp+0x10])`; called from 0x801bde14 (a1 = s2+0x32c, a2 = *(s2+0x34c), a3 = *(s2+0x348), stack arg = *(sp+0xc8)+8), also 0x801be100, 0x801c4ed8. psTimeStamp layout: +0 pbyBuffer, +4 uiFrameWidth (stride in px), +0xc uiLeft, +0x10 uiTop, +0x14 uiHeight (multiple of 8), +0x18 uiWidth (multiple of 16); data address 4-byte aligned.
- Pixel format: **YUV422, 2 bytes/px**. `0x801026d8(ts, mode, keycolor_ptr, dst)` copies it into an LDC buffer (malloc w*h*2 or *3 at ctx+0x20a4): mode 1 = plain copy; other modes = key-colour -> alpha (pixels equal to the 4-byte key colour become transparent). "LDC with DS in YUV420 is only by key colour, not by alpha map" (assert text).
- Idea: hook the `jal 0x80103498` sites, swap a1 for our own psTimeStamp (HUD upscaled to photo size, YUV422, key colour = transparent) and a2/a3 position. Unknown: photo resolution vs stamp scale, meaning of a2/a3/5th arg, key-colour byte order, whether the set-up runs per capture, memory for a ~3 MB stamp. Needs a read-only hardware probe first (log psTimeStamp fields + a2/a3/stack arg with "Date imprint" ON, via the payload, written to the card after the photo).
- **Photo facts (2026-12-14, SDC10003/4.JPG, 4000x3000):** the date stamp ("14/12/2026", yellow with dark-yellow outline) sits bottom-right, outline bbox x 2656..3500, y 2602..2734, and is **scaled 8x** (every font pixel = 8x8 photo pixels; run lengths multiples of 8) -> the stamp lives in a 500x375 grid. A 496-wide HUD stamp (full photo width, x8 = 3968 px) is YUV422 ~496x128x2 = 127 KB: small. Stamp is present in photos with and without the HUD (we did not touch it yet).
- First probe run (disp14 + stamp hook): no `I:\STAMP.TXT` appeared. Order used: date stamp enabled in the menu BEFORE the first DISP (= before the payload loaded, i.e. before `SPTR` was set) -> if the stamp setup runs at config time the hook missed it. Next run: DISP once after power-on, then enable date stamp, shoot twice, DISP again. HUD.BIN now always writes STAMP.TXT on the first DISP (calls=0) so a missing file would mean the write itself fails.
- **Probe #1 result (2026-12-14):** hooks on the 3 `jal 0x80103498` sites never fired (STAMP.TXT `calls=0`, file write itself works, photos 10005/10006 do carry the date). So `0x80103498` (LDC alpha-map stamp) is NOT the still-photo date path. The still path is **`Zcam/Zcapture/Capture/StillTimeStamp.c`**: `0x801c8284(a0=capture ctx s4, a1=frame/image struct, a2=*(ctx+0x68), a3, [sp+0x10]=*(ctx+0x6c))` renders the date text with the font object (sub_8015a624/0x801600a8) into a temp buffer and copies it into the YUV422 frame with rotation per `*(ctx+0x272)` and corner per `(*cfg>>4)&3` (cfg=0x801e1a0c(0x2f)); callers 0x801bc2ac, 0x801bc4b4. Probe #2 hooks those two sites and logs a1's first 8 words, bytes at the frame buffer, cfg and ctx fields.
- **Probe #2 result:** hooks on the two `jal 0x801c8284` sites: `calls=0` again (3 photos taken). Real entry of the still date stamp is probably **`0x801c8d20`** (reads cfg=0x801e1a0c(0x2f); returns 0 unless cfg bit0 = date on; then calls the 13-arg engine `0x801c71f8`); callers 0x801bbb84, 0x801bbef8, 0x801c13dc. Probe #3 hooks those three (single target, so the cave fallback is safe) and logs 8 words behind a0/a1/a2/a3/stack.
- **Probe #3 result (hooks on 0x801c8d20 sites fired, calls=2 for 2 shots):** args = (a0=2, a1=canvas struct {+0 buf=0xa0b650e0 (uncached alias, phys 0xb650e0 = OSD block plane #2 + 0x20), +4 960, +8 240, +0x14 960, +0x18 240}, a2=font desc ("DateImprint11x22"), a3=4000, stack=3000 = photo size). cfg word = 0x01f40141 (u16 cfg+2 = 500 = stamp grid width; bit0 = date on; corner bits 4..5). 0x801c8d20 -> 0x801c71f8 (13 args) draws the date text with the font renderer into the canvas (ratio 4000/960 etc.). The photo's date is blocky x8 both ways (500x375 grid). NOT yet understood how the canvas reaches the 4000x3000 photo (next call at the site is 0x8014ac1c(canvas)). Probe #4 hooks pre+post, prints which 8-row bands of the canvas changed and paints 3 marker stripes (white/black/other) into canvas rows 0..47 after the call, to see whether they appear in the saved JPEG.
- **Probe #4 result:** bands 26-27 (canvas rows ~208-223 of 240) changed = the date text is drawn there, but the 3 marker stripes painted into the canvas after the call did NOT appear in the photo (SDC10012/13). `0x8014ac1c(canvas)` (next call at the site) copies canvas regions into 7 display "windows" -> `0x801c8d20` renders the date onto the **screen/quick-view canvas (960x240)**, not the photo. The photo stamp is elsewhere: candidate **`0x801c8edc(ctx)`** (per-capture; `cfg=0x801e1a0c(0x2f)`, bit0 date on; renders via 0x801c7f24 -> 0x801c75c4(ctx, bmp, rect); uses ctx+0xa0 font, ctx+0x54 = {buf,w,h} frame, ctx+0x272 orientation); callers 0x801c0f3c, 0x801e45d4. Probe #5 hooks these two sites (pre+post), logs ctx words/bands of the frame and paints marker stripes into frame rows 0..47.
- **User observation (probe #4):** the marker stripes were visible on the post-capture review (quick-view) screen — white and pink squares top-left — but not in the saved JPEG. Confirms: canvas of 0x801c8d20 = display/quick-view buffer. Also gives its pixel format: YUV422 with **Y at even bytes, chroma at odd bytes** (stripe A even=0xeb/odd=0x80 -> white; stripe C even=0x80/odd=0xeb -> pink; stripe B Y=0x10 -> black, invisible on dark scene).
- **Probe #5 result — PHOTO FRAME FOUND (2026-12-14):** hook on 0x801c8edc sites (0x801c0f3c, 0x801e45d4) fired (calls=2). ctx(a0)+0x54 = {buf=0xa175b300 (uncached alias), stride=4024 px, h=3000}, usable W=*(ctx+0x68)=4000, H=*(ctx+0x6c)=3000, orientation byte ctx+0x272 (0 = landscape). The date (bands 26-27 = rows ~2600-2800) is drawn into this frame, and the marker stripes painted afterwards appeared in the saved JPEG (SDC10014/15) top-left, 128 px wide = 256 bytes, so the frame is **YUV422 (Y0 Cb Y1 Cr), 1:1, studio range**. HUD bake implemented in payload/hud.c (`bake()`, called from `stamp_post` when HUD state==3): HUD pixel -> W/320 x H/240 rect (12.5x for 4000x3000), rows from hud_row0=156 -> photo y 1950..3000; run-length fills with word stores. Emulator-verified (tools/test_stamp14.py, `BAKE OK`); not yet tried on hardware. Only HUD.BIN changed (firmware = probe #5 build).

## 5aj. HUD in photos + quick-view + return after playback: DONE on hardware (2026-12-14)
- **Photo bake works** (SDC10016..22): `stamp_post` -> `bake()` into the 4000x3000 YUV422 frame (ctx+0x54), HUD in bottom ~35 %, independent of the date-stamp menu setting. Baked only if the HUD is really on the OSD plane (`hud_visible()` samples 440 opaque HUD pixels; state alone is not enough: the camera wipes the plane in playback).
- **Normal mode has NO 0x2a00 (30 Hz) timer** on the UI handler; only 0x600 (10 Hz, ~300 per 30 s) plus a few others. Payload patches the first word of 0x805d44a0 at runtime (`tick_install`, checks it is `addiu sp,sp,-0x30`, cache 0x15/0x10) -> `tick_tramp` -> `tick(m0,param)`. `tick` repaints the HUD after ~0.4 s hidden (state==3, mode class 0x2xxx, no complex-screen pixels). Playback = mode 0x1010, return = 0x2010; capture goes 0x2010 -> 0x2050 -> 0x2060 -> 0x2010 with the OSD HUD intact; the post-shot quick-view picture is a separate 960x240 YUV422 canvas (3 columns per 320x240 pixel).
- **Quick-view HUD:** 3 call sites of 0x801c8d20 (0x801bbb84, 0x801bbef8, 0x801c13dc) are patched at runtime to `canvas_hook` (calls the real fn, then `canvas_post(a1)` lays the HUD over canvas {buf,w=960,h=240} when state==3, mode class 0x2xxx, HUD visible). cv=2/2 on hardware; user confirmed the HUD shows in quick-view.
- STAMP.TXT (written on each DISP press) now carries: calls, vis, repaints, tick install word, message histogram, state timeline, canvas counters. Tests: tools/test_disp14.py (cycle + TICK OK), tools/test_stamp14.py (OK, BAKE OK, NO-HUD OK, CANVAS OK). Firmware on the camera unchanged (disp14 = probe #5 build); only HUD.BIN changes.
- Open: portrait frames (landscape only), static numbers (50/100%/0%), diagnostic logging still on, `stamp_log`/STAMP.TXT cost not measured, nothing committed since 0242b09.
- **Card layout (2026-12-14):** `D123.elf` (disp14 firmware, only needed for flashing), `HUD.BIN` (HUD payload, normal mode), `DOOM.WAD`, and **`PAYLOAD.BIN` = Doom** (copy of `work/ST50_D123/keys/DOOM_PAYLOAD.BIN`, loaded by the test-mode TELE loader). Probe payloads overwrite `PAYLOAD.BIN`: a probe run (e.g. N1) silently replaces Doom, so restore it afterwards. Verified on hardware: Doom runs again with the disp14 firmware.

## 5ak. Doom "crash" after some minutes (cause found and fixed 2026-12-28, confirmed on the camera the same day)
- **Cause: the imp's growl switches the camera off.** While a sound plays, the firmware's "AudioCodecPlay" thread (0x800e74f8) posts UI message 0xc000 with the sample
  position inside the current piece (one piece = half a second: 5512 samples at 11025 Hz). The UI handler 0x805d44a0 ORs message and parameter and compares the result with its
  command numbers. `DSBGACT` has 9992 samples, its last piece is 9992 - 5512 = 4480 = 0x1180, so its end arrives as **0xd180 = power off** (handled at 0x805d49d4).
- **Proof:** the black box caught `CAMERA SWITCHES OFF / ASKED BY 805d4800 ARG 1` right after the player met imps; memory, threads and queue were healthy. The same formula gives the
  other end messages in the log: cf26 (DSOOF/DSNOWAY), d46e (DSPOSACT), d51a (DSPODTH3). DSBGACT is the only Doom sound that lands on a dangerous number
  (checked: d011 d013 d021 d180-d183 d353 d825 d828). It looked random because imps growl at random and a sound is dropped while another one plays.
- **Fix** (`snd.c`, sound init): the two calls that post the position (0x800e776c, 0x800e796c) become nops in RAM. `emu.py` checks that. Any other payload that plays its own WAV
  through the firmware player needs the same, or a sound length that does not hit a command.
- **On the camera** (log in `work/card_archive/2026-12-28d/`): 205 s of Doom's own demos (E1M5, E2M2, E3M5) and 255 s of play (E1M1, E1M2), 250 sounds, no message from a sound any more,
  the user reports no crash. The first run ends with `ASKED BY 805d4800`: the power button (its release is message 0x1a1) takes the same way as 0xd180, so this address alone does
  not tell a crash from the button. The camera's own 3-minute idle switch-off (0x18c) is swallowed by Doom.
- **Black box** (`payload/doom/dg.c`): every 10 s one line goes to `DOOMLOG.TXT` (longest tick, most messages waiting in the UI queue, fewest free threads, free bytes in the small
  and big pool, battery sample, sounds, last unusual messages). The last 24,000 bytes of the old log are kept at every start. An assert or CPU exception (`HALT_CB`, 20 s) and every software switch-off (`App_PowerOff` 0x8000e070, 5 s)
  show their reason on the screen and add it to the log. How to read it:
  - `CAMERA HALT`: message, file, line. `IN` = return addresses inside Doom, `IMG` = crash address in the image; look them up in `work/ST50_D123/keys/DOOM_PAYLOAD.BIN.elf`.
  - `CAMERA SWITCHES OFF`, `ASKED BY`: 805d4800 power button (or a message that equals a power-off command), 800aa134 main power-off thread, 804edb8c, 8064a88c USB plugged in.
  - The log just ends: power lost or a hang with interrupts off. Look for a trend in threads, mem, queue, adc in the last lines.
- Ruled out by reading the firmware: auto power-off (its message is swallowed), stale cache lines in card reads, registers or HI/LO lost in interrupts, memory or queues leaked per
  sound, a watchdog (no trace of one). Ruled out in the emulator: Doom itself, 6 runs of 3-4 game minutes with random keys and junk in fresh memory, 3 of them from the user's save.
- What a crash looks like in the code: every firmware assert (`0x8006fd18`) and CPU exception ends in the callback at `0x800754c4` -> `0x8000cfe4`
  ("HCE SYSTEM HALT HANDLER") -> backlight off, `App_PowerOff` (`0x8000e070`). So the camera just switches off, and `DOOMLOG.TXT` stops after init.
- First suspect (not the cause, the change stays): threads. The firmware pool has 45 (`0x8007674c`, assert "No more threads available!!!"; TCB 0x1104 B, name +0x2c, state +0x34,
  1/2 = finished/terminated), ~22 are busy. Each sound started a player thread that starts two more, and the old `snd.c` only guessed by time that the last
  sound was over; late or stuck players pile up. It depends on the sounds played, hence random.
- Ruled out: `I_Error` (would be in the log), auto power-off, `$gp`, Doom itself (old build, emulator, 3 seeds x 5 game minutes, no crash).
- Change: `snd.c` starts its own player thread and drops a sound while the previous player thread is alive. `dg.c` installs a halt screen
  ("CAMERA HALT. TAKE A PHOTO": message, file/line, PC, free threads, sound counts) for 20 s before the normal power-off.
- First run on the camera (2026-12-25): reached E1M2, saved after 4.5 min, no crash; the user switched the camera off after at most ~8 min.
- Leaving Doom: MENU -> Quit Game -> TELE -> DEL (sends the `y` of "press y to quit"); ends with "DOOM EXIT 0 - LOG SAVED", then switch the camera off (emulator).
  Switching off without quitting is fine too: Doom writes to the card at start, on a save, on exit and one log line every 10 s (the `DOOMKEY.TXT` key log on DEL was removed on 2026-12-27).
- Doom needs `PL_MAXBSS=0xf0000` for `payload/build.py` (the test-mode loader's buffer is 1 MiB) and `payload/doom/doomgeneric.patch` in the upstream clone
  (upstream commit in its first line). Without the patch it builds, but silent.
- Test: `python -I -X utf8 payload/emu/emu.py <DOOM_PAYLOAD.BIN> <its .elf>` must print SOUND OK (the emulated player thread ends 0.4 s late and a second one fails
  the run) and BLACK BOX OK (10 s line, switch-off, assert, assert with interrupts off).

## 5al. DOOM start-up picture (2026-12-28, works on the camera)
- `python -I -X utf8 tools/make_start_photo.py <camera photo> <out>` draws the picture (blue oval "DOOM" + how to start the game, English) and wraps it as a photo in the camera's own
  format (4000x3000 4:2:2, 640x480 preview in APP2, EXIF of a real photo with the device code blanked). On the card: `SDC17852.JPG`.
- No flashing: play mode -> MENU -> Edit -> Resize -> Start Image, then Setup -> Display -> Start Image -> User Image. The camera keeps two user images in internal memory.
- **WIDE + OK -> PLAY is the firmware update**, one lever position away from the Doom keys, and `D123.elf` (disp14) still lies in the card root.
