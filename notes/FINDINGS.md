# Findings — Samsung ST50 platform (from Phase 1 materials)

Status: evidence-backed where marked; everything else is explicitly a hypothesis.

## 1. SoC: Zoran COACH (MIPS), not DRIMe — handoff hypothesis refuted

- Parts database photo-parts.com.ua: **Samsung ST50 (= TL100) → ZR36490BGCF (11M)**, AT1868N, AT5566AN, FC, RT9595, battery SLB-07A, LCD flex "2B22".
  **ST45 (= TL90) → same ZR36490BGCF + ADDI9000 (CCD AFE)**. Same DSP also in Nikon S5100 / S620 / S710.
  (Source: https://photo-parts.com.ua/parts/dbphp.php?part=49 — third-party DB, not a Samsung document.)
- "11M"/"11S" annotations match Zoran **COACH 11** part naming (ZR36493BGCF-11S in Samsung PL50/ES25). Treat
  "COACH 11M" as likely but unconfirmed until the chip marking or service manual is seen.
- Zoran COACH is a 32-bit **little-endian MIPS** SoC with a secondary "COP" CPU (per Lytro's shell `jtag` command).
- Consequence: the LZSS / M7MU / DRIMe material from the handoff does **not** apply to ST50. Relevant prior art is
  the COACH line: Samsung ST550/ST1000/WB35F and the Lytro.

### Corrections after the ST50 service manual + `d123.elf` (2026-12-13)

- The ST50 schematic (8-1) marks the SoC as **`ZR36493BGCF`** (COACH-11M); the `ZR36490BGCF` above comes from the parts DB
  and is superseded. Memory: raw NAND 512 Mbit (64M×8) + DDR2 `HYB18TC512160B2F` (64 MB). Clocks: 12 MHz / 38 MHz (AFE) / 32.768 kHz.
- The "embedded symbol table with addresses" below was observed in the **ST550** image only. In ST50 `d123.elf` just the
  first ELF (Zburn loader, offset 0x200) has a real `.symtab` (1423 symbols); the application ELFs are stripped.
- ST50 `d123.elf` layout: 0x200-byte header, loader ELF at 0x200 (kseg0 0x80010000), application ELF slices at 0x100e40,
  0x1c0240, 0x335b70, 0x648884, small boot-ROM-area ELFs (entry `0xbfc08000`) at 0x103fa40…0x1045240.
- UART RX/TX are routed to side-connector JK1 pins 15/16 (schematic 8-10) — see `HANDOFF.md` §4.

## 2. Firmware package format (evidence: Samsung ST550 `ST550_FW_008241_eng.zip`, 2010)

- ZIP contains exactly two files, matching the service-manual rule "FW data file + Upgrade Script file":
  - `Columbus_IE-DSP-1008241-up.elf` — 18 481 216 bytes (`0x11A0040`). Not a bare ELF: a 0x200-byte header
    (`00 02 00 00 … 00 fe 0f 00 …`), then an ELF at 0x200; further ELF magics at 0x100640, 0x102640, 0x1A0240,
    0x3427D8, 0x739D24, 0xA64840… i.e. several ELF segments laid out at load addresses inside one flash image.
    Entropy ≈ 5–6.3 bit/byte with large zero runs → **uncompressed**.
  - `FWUP.txt` = `upgrade dsp` + `keep` (CRLF, no trailing newline). Same script language as WB850F's `upgrade all`.
    `keep` presumably preserves calibration/user data (service manual: "general version" protects Partition 3 + User Area).
- Internal strings: project codename **Columbus** (`../../Hce/System/Columbus/Boot/fastbootP1.c`, `…/UserArea/UserAreaInterface.c`,
  `…/Common/Upgrade.c`, `…/OIS/OIS.c`), framework **`../../Coach/OpenFW/10p/…`**, Zoran reference code
  (`Zcam/…`, `c10_mot_core_team/FPilot/…`), model string `SAMSUNG ST550 / SAMSUNG ST560 / VLUU ST550 / SAMSUNG TL225`,
  `"SAMSUNG DSC" -01.10`, `COPYRIGHT, 2009`, build `Aug 24 2010`.
- Compiler: `GNU C 3.4.4 mipssde-6.03.00-20051020` (MIPS SDE toolchain, MIPS Technologies libc).
- Upgrade logic strings: `i:\fwup.txt` / `i:\FWUP.TXT` (read from the SD volume `I:`), `NO FIRMWARE IN CARD`,
  `< FIRMWARE VERSION >`, `UPGRADE VERSION`, `Cmd_Upgrade_FirmWare`, `FirmwareUpgradeStandard`,
  `ON UPGRADE`, `FATAL ERROR !!! Upgrade is going to destroy image partition!`, `The code+partitions are larger than
  the camera flash memory.`, `Burning Pure NAND Partition`, `LbaNandGetBootHeader`, `OneNandGetBootHeader` → NAND/OneNAND
  with per-section boot headers.
- Regional variants exist: ST550 008241 "can not support America released model" (TL220 uses 008244). For ST50, search by
  `ST50`/`TL100` and the RU code `EC-ST50ZRBA/RU`.

## 3. Flash layout and update procedure (evidence: ST500 service manual pp. 4-1…4-5 + ST550 upgrade guide)

`Code | Partition 1 | Partition 2 | Partition 3 | User Area`

- Partition 3 = per-unit calibration: Defective Pixel + Lens Shading. User Area = menu settings + factory adjustments.
- **General** upgrade: rewrites Code + Partition 1–2, protects Partition 3 and User Area.
- **FULL** upgrade: rewrites Code + Partition 1–3, protects User Area but **resets Partition 3**; camera auto-saves
  calibration to SD as `LSCLUTO.BIN`, `DefectivePixel0.bin`, `DefectivePixel1.bin`, restored afterwards via the same screen.
- Firmware strings confirm: `C:\DefectivePixel0.bin`, `C:\DefectivePixel1.bin`, `C:\DEFECTIVEPIXVD%d.BIN`, `I:\DEFECTIVEPIXEL`,
  `LensShading …`.
- Procedure: format SD, put firmware files in the root, full battery (3 bars), power on → LCD shows
  `[Current version] [Upgrade version]` → press **Shutter** → progress bar → auto power-off. Settings reset, internal
  memory wiped. Green LED flashes during FULL upgrade.
- Service-mode combos (ST500 manual, **verify on ST50**): power OFF → hold **Zoom + Shutter** → power ON = firmware
  version screen; power ON → hold **Zoom + Shutter** → power OFF = factory reset. OIS firmware is separate (.hex + .txt).

## 4. RTOS and debug facilities (evidence: ST550 firmware strings)

- **ThreadX** (Express Logic, "LX4180/Green Hills Version G4.0.4.0") + **FileX** G3.1a (FAT). **µITRON: 0 hits, VxWorks: 0 hits.**
- A monitor/shell is compiled in: `Dump threadX table`, `MonitorDumpThreadXTable`, `MonitorDumpThreadXTableCop`,
  `_tx_thread_shell_entry`, `Debug.c`, `Os/Uart/UartFifo.c`, `Uart 1`, `Uart 2`.
- An **embedded symbol table** with addresses (e.g. `802fe6c8 T MonitorDumpThreadXTable`) — same style as Lytro. This gives
  function names for Ghidra without a linker map.
- Same `Hce/` source tree as WB850F/ST1000 (`nx_` prefixes there) → Samsung's COACH and DRIMe compacts share the
  upper software layers.

## 5. What this means for the plan

- Phase 2 should load `Columbus_IE-DSP-1008241-up.elf` (MIPS LE, 32-bit) at the ELF load addresses and import the
  embedded symbol table; ST50 firmware should share the structure (Hce/Columbus/OpenFW), only the SoC generation differs
  (ZR36490 vs COACH 10P).
- Resource mods (boot screen etc.) = Partition 1–2 contents; integrity check = whatever `Upgrade.c` validates (to be read).
- UART: Samsung COACH boards carry a Molex connector and UART1/2 drivers in firmware; ST1000's UART was on a Molex
  "developer connector" (ge0rg). Find it on the ST50 board in Phase 4.
- Before any flashing: FULL upgrade wipes Partition 3 → back up `LSCLUTO.BIN`/`DefectivePixel*.bin` first.
