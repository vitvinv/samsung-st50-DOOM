# ST50 `d123.elf` — container layout and Zburn loader (static analysis, 2026-12-13)

Tools: Python carving + zword-mcp (MIPS32 LE decompiler). Carved ELFs are copies in `work/ST50_D123/carve/`
(also copied to the zword import root `~\Tools\zword\targets\st50\`). Pseudocode is low/medium confidence
(inferred calling conventions); everything below marked *(hyp.)* is a hypothesis.

## 1. File layout (`d123.elf`, 0x1940040 bytes)

| Offset | What |
|---|---|
| 0x000 | 0x200-byte file header (words: `0x200, 0, 0xffe00, …`, `adadadad` filler) |
| 0x200 | **Zburn loader ELF** (entry `0x80010058`, kseg0 `0x80010000`, has `.symtab` 1423 symbols, `.libz`, `.primaryboot`, `.CpuVars/.CopVars`, scratchpad `.spc*/.spd*` at `0xbfc08000/0x90008000`) |
| 0x100000 | **64-byte burn header** read by the loader: `[0]=0x01840000` payload size, `[1]=0x20000` (128 KiB = NAND block), `[2]=3` media type, `[3]=1`, `[4]=3`, `[5]=0x13`, `[6]=1`, `[0xC]=0x50`; no checksum field visible |
| 0x100600 | MBR-like table, `55 AA` signature at 0x100630 |
| 0x100640 | small ELF, entry `0x81000400` (boot sector code, 0x4b8 bytes) |
| 0x100e40 | boot/exception ELF, entry `0x80000600`, main block `0x80000860`, 0xa8ff0 bytes |
| 0x1c0240 / 0x335b70 / 0x648884 | application code+data slices, vaddr `0x800aa080` / `0x8021f970` / `0x80532640` (+ `0x807bcb88` data); uncompressed |
| 0x103fa40 … 0x1045240 | four tiny ELFs, entry `0xbfc08000` (scratchpad/boot-ROM-area code) |
| after 0x1045b10 | resource data (fonts, images, …) |

Headers of the application ELFs carry stale section-header offsets → no symbols for the application.

## 2. Loader behaviour (`BurnMain` 0x800154dc)

- Init: CGU, GPIO, Power, RTC, **UART FIFO**, DCU, `DebugInit(0x21)`, prints `"Burn main"`, USB, FCU, FileX.
- Chooses the download source from `(*(u32*)0x90009800 & 0x3e) >> 1` — a scratchpad word that the boot ROM presumably fills from
  the CFG straps *(hyp.)*: **0 = UART (`DownloadUart`), 1 = USB (`DownloadUsb`), 3/4/7/8/0xC/0xFF = card/CF/SSFDC (`DownloadCard`)**.
  → the Zoran boot ROM has UART and USB download modes; this is a hardware recovery/execute-code route (needs access to the strap
  pins `NAND_D2..D7/CFG`, see schematic 8-1/8-5, and a UART or USB link).
- `DownloadCard` (0x8001032c): opens the card, takes the first file whose upper-cased name contains `.ELF` (or a preset name), reads
  64 bytes at file offset `0x100000`, calls `BurnGetHandle` + `Burn(handle, size, &sCardFunc)`; `Burn` **reads the whole payload
  into RAM, writes, then re-reads and compares** (`Failed comparing at %d`). On success it reboots (`DoReboot`) and drives the LED.
- `BurnGetDualMBRSectionsMap` (0x80014490): two modes.
  - **ON UPGRADE**: copies the old section table from flash; aborts with `FATAL ERROR! New Code size section is different from old
    one` if the new code-area size differs from the old one; also refuses if the update would destroy the image partition.
    → a patched firmware must keep the code-area size identical (pad inside existing zero runs).
  - **ON FULLBURN**: re-partitions, generates a random 0x80-byte unique block (`rand()` + RTC), rewrites everything.
- Strings: no RSA/SHA/MD5/signature text in the whole `d123.elf`; only ECC/CRC (NAND) and a `header crc mismatch` message that turned out to be zlib's (see 2b).
  Absence of strings is not proof that no checksum exists.

## 2b. Application side (merged app image, 2026-12-13)

The application slices were merged into one flat ELF (`work/ST50_D123/carve/app_merged.elf`, vaddr `0x80000180…0x80860000`,
no symbols; function starts found with a small MIPS `lui/addiu` xref scanner). zword cannot discover functions without symbols, so
decompile uses `assume_entry`.

- `header crc mismatch` @0x80555fe4 belongs to the bundled **zlib** (`inflate`, gzip header CRC) — **not** a firmware integrity check.
- Boot-time message handler `sub_800aa690` (messages `0x500/0x9a00/0x9b00/0xd100`, strings `HM_BOOT_COMPLETE`, `Wait LoadResource`,
  `NormalBootGoDef`, `LENS_NEED_RESET_ALL`): after `Mount SD Success!` it tests for the files **`I:\m105.elf`** then
  **`I:\d123.elf`** (two char arrays initialised from rodata @0x8020dbdc/0x8020dbec); if neither opens it prints
  `Cannot find ELF file!!`. The branch depends on a mode byte in a state struct at `0x8000328c` (+3) and GPIO/status registers
  (`0xb0020480/0xb0020484/0xb0103000`) — i.e. the update-mode decision is taken at boot from the key combo. `m105.elf` is another
  name the same code accepts (meaning unknown).
- File header words at `d123.elf` offset 0: `[0]=0x200` (offset of loader ELF), `[2]=0xffe00` (its length, ends exactly at 0x100000).
  The NAND payload described by the burn header starts at 0x100040, so the loader ELF is not part of it. **Correction:** the
  strings of the whole Zburn stack (`Zburn/Download/Card/Card.c` @0x3efea8, `Burn.c` @0x3f0c88, `Nand.c` @0x3f1600,
  `Burning form %s` @0x3eff74) are present *twice* — in the loader and in the application (ELF slice 0x335b70). The application
  therefore carries its own burner; "loader is delivered from SD" is unproven (the SD-side loader copy is probably for boot-ROM
  UART/USB/card download).

## 3. Open questions (next steps)

1. **Who loads the loader ELF (`d123.elf` 0x200..0x100000) into RAM** — the application on WIDE+OK+PLAY, or the boot ROM? Is it
   checked (signature/CRC) before it runs? If it is not, replacing it gives code execution from SD with no flash write at all.
2. Does the NAND boot chain contain its own loader copy that an update rewrites (the four `0xbfc08000` boot-sector ELFs)?
3. Source of the `Ver:00.9800C` text (format candidates `Ver:%X.%04X HW:%d` @0x1a4b54 …) and the key-combo handlers
   (`I:\d123.elf` @0x323e00, `D123Setup` @0x330564).
4. LCD drawing (`Hce/Osd`), key scan (ADC keys), frame buffer addresses.
