# MANIFEST — Samsung ST50 (TL100) reverse-engineering, Phase 1: materials

Collected 2026-12-13. All documentation in this repo is English-only.
Layout: `originals/` = untouched downloads (read-only, git-ignored), `work/` = copies for analysis,
`reference/` = third-party write-ups and schematics, `notes/` = extracted text, `wayback/` = archived HTML.

Rules: never modify files under `originals/`; work on copies in `work/`. Samsung firmware,
CD images and manuals are kept local only (`.gitignore`), never committed or published.
Scrub the camera serial number (15 chars, on the sticker) from any dump or log before sharing.

## A. Downloaded files (verified)

| # | Local path | Source URL | Version / date | Size (bytes) | SHA-256 | Notes |
|---|---|---|---|---|---|---|
| 13 | `originals/manuals/samsung_tl100_st50_st45.rar` + extracted folder | https://elektrotanya.com/samsung_tl100_st50_st45.rar/download.html (user downloaded manually, 2026-12-13) | Service manual, PDFs dated 2010-05 | 39 350 698 | `da21024b95d21cd511e47803b8c6e5590038182fc3c998b0086044f098206822` | 10 PDFs + `Upgrade File.zip` (sha256 `a13607f1…`) + `ST45_standard_data_100107.zip` (`a7d294a9…`). Per-file sha256 in `notes/` below. **`Upgrade File.zip` → `d123.elf` 26 476 608 B, sha256 `14147ba69b60f82d11fadc6e68e2f702b236be0b14befea5a5a391476e0e0db2` = ST50/TL100 firmware (build 2009-07-27)**, working copy in `work/ST50_D123/`. |
| 1 | `originals/manuals/ST50_English_UM_v1.2.pdf` | [Samsung SG download center](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_SG&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST50&CttFileID=2198419&CDCttType=UM&VPath=UM%2F200909%2F20090929171102000%2FST50_English.pdf) | User Manual ver 1.2, 2009-09-30 | 8 178 244 | `736bb3d5c086449b372fb4b0eb0c129778beee812e164f8fa5c5df5c2d02b296` | Same file ID served on every regional site. Text in `notes/ST50_English_UM_v1.2.txt`. **No firmware-update section.** Software = Samsung Master (not Intelli-studio). USB modes: Auto / Computer / Printer. Movie = AVI (MPEG-4). |
| 2 | `originals/manuals/ST50_Russian_UM_v1.4.pdf` | [Samsung RU download center](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_RU&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST50&CttFileID=2198434&CDCttType=UM&VPath=UM%2F200909%2F20090929172446671%2FST50_Russian.pdf) | User Manual ver 1.4 (RU), 2009 | 8 362 658 | `6a2b22b6dea84bcb8e29ab821a3a823959f46fb66a2956a808b29a945685de2e` | Only on RU/LEVANT pages. |
| 3 | `originals/manuals/ST50_QSM_EUR2_v1.1_RU.pdf` | [Samsung SG](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_SG&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST50&CttFileID=2243656&CDCttType=EM&VPath=EM%2F200909%2F20090929145558296%2FST50_QSM_EUR2_V1.1_090919.pdf) | Quick Guide ver 1.1 (EN,DA,ET,FI,LV,LT,RU,SV) | 13 036 712 | `3db756fad1317ae2a732fe211247bfbcd127c4612df3ac24dbe0e800debb3106` | Low value. |
| 4 | `originals/manuals/ST50_QSM_AMERICA_v1.1.pdf` | [Samsung SG](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_SG&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST50&CttFileID=2243654&CDCttType=EM&VPath=EM%2F200909%2F20090929144531250%2FST50_QSM_AMERICA_V1.1_090919.pdf) | Quick Guide ver 1.1 (EN,FR,ES) | 5 802 376 | `f145b3c46b2acda20a8d0d3ea350c42af39b2fbdccb9d9ba2aac1358ded2658c` | Low value. |
| 5 | `originals/siblings/ST550_FW_008241/ST550_FW_008241_eng.zip` | [Samsung CA, ST550 "Upgrade File" ver 008241](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_CA&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST550&CttFileID=3187638&CDCttType=FM&VPath=FM%2F201009%2F20100901164949703%2FST550_FW_008241_eng.zip) | 2010-09-01 (build 2010-08-24) | 6 989 207 | `a561cfed0a7ceca00e42fed5ee0f990af543569c0355f7a291bae3bb09c0f273` | **Best format reference.** Contains `Columbus_IE-DSP-1008241-up.elf` (18 481 216 B) + `FWUP.txt` (`upgrade dsp` / `keep`). Extracted to `work/ST550_FW_008241/`. Quick analysis in `notes/ST550_FW_008241_quick_analysis.txt`. |
| 6 | `originals/siblings/ST550_FW_008241/ST550_FW_upgrade_manual_008241_eng.pdf` | [Samsung CA, "Upgrade guide"](https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?CDSite=UNI_CA&OriginYN=N&ModelType=N&ModelName=SAMSUNG+ST550&CttFileID=3187637&CDCttType=FM&VPath=FM%2F201009%2F20100901164949703%2FST550_FW_upgrade_manual_008241_eng.pdf) | 2010-09-06, 3 pages | 2 259 691 | `9546bd5a100a0379839603c48fd139126778b00d07446944fe2c35668769f3ef` | Official SD-card upgrade procedure for the 2009 compact generation. Text in `notes/ST550_FW_upgrade_manual_008241_eng.txt`. |
| 7 | `originals/tools/SamsungMaster_WB500-CD_SamsungMaster.zip` | [archive.org `samsung-master`](https://archive.org/details/samsung-master) | InstallShield setup, files dated 2008-06-17 | 70 290 109 | `9810ca7e778d91d9fb491a63dc9d88d2c324fa49fb26c67a19a85c94254f21ec` (sha1 `82367231fffc78a1dddff93d707ee36ec8ebc166` = archive.org) | Samsung Master from a WB500 driver CD (same year as ST50). For Phase 3 USB work; not yet extracted. |
| 8 | `originals/tools/Samsung_ST45_CD-ROM_2009/SAMSUNG.bin` + `.cue` + `SAMSUNG_logs.zip` | [archive.org `samsungST45`](https://archive.org/details/samsungST45) | 2009 CD-ROM (Samsung Master, Adobe Reader, User Manual); mastering code `ST1231S(ST45)_H` | 519 697 920 | `9b731ab5f9db201add02c71de1c7a110f9123c29971f28ea5471fd554d9ce86e` (sha1 `4770a917afc55e0a8ffdc91ca92bc9b8fdfb0a57` = archive.org; md5 `1af987723fd497b1e00c8ff08b43fddd` = archive.org) | Original software CD of the sibling ST45 (same SoC). Mount with the .cue; not yet inspected. |
| 9 | `originals/board_photos/ST45_photo-parts/*.jpg` (4 files) | [photo-parts.com.ua ST45 folder](https://photo-parts.com.ua/parts/imgbrowse.php?folder=IMG_STORE/Samsung%20ST45) | undated | 66 376 / 129 013 / 175 229 / 23 523 | in `SHA256SUMS.txt` next to the files | Lens/CCD module and flex disassembly only; **no chip markings visible**. Low value. |
| 10 | `reference/schematics_coach_siblings/RT9919CH8_Schematic_Diagrams_ENG.pdf` | [photo-parts.com.ua](https://photo-parts.com.ua/parts/Datasheets/RT9919CH8%20Schematic%20Diagrams_ENG.pdf) | 2009-04, 15 pages | 1 376 348 | `53d8a5c4ed356ce1ad1ed1bf80d99d250064f8acb2d244d925d2d8937ace2ee6` | Schematic of another 2009 Samsung COACH compact (SoC BGA-54 / LTFBGA-293 NAND, USB 8-pin, Molex connector). Structural reference only, **not ST50**. |
| 11 | `reference/schematics_coach_siblings/KCD-A210-BACH8_SchematicDiagrams_ENG.pdf` | [photo-parts.com.ua](https://photo-parts.com.ua/parts/Datasheets/KCD-A210-BACH8SchematicDiagrams_ENG.pdf) | undated, 13 pages | 1 025 172 | `967bd56a0f3a4d387fed12fd090d5cec704faedd44ae19227425b9d24ced03a3` | Older Samsung camera schematic (CCD/AFE section). Low value. |
| 12 | `reference/jam1_wb35f_camera-hacking-and-emulation.html/.md` | Wayback snapshot 2025-08-12 of [jam1.re](https://jam1.re/blog/camera-hacking-and-emulation) (direct host times out) | post ~2021 | 17 607 | `f9a07fab788c62c4b4fbd13f07e6dbd946c29441aff72905f165ca63a4f5b23e` | WB35F (COACH-12MDV) firmware = several MIPS32 LE ELFs, ThreadX + FileX, some ELFs unstripped; Unicorn emulation. |

## B. Verified online references (not downloaded)

| URL | Status | Why it matters |
|---|---|---|
| https://www.samsung.com/sg/support/model/EC-ST50ZRDP/AS | live, manuals only | handoff link, OK |
| https://www.photoxels.com/samsung-st50-review-photoxels | live | handoff link, OK (not re-read) |
| https://www.manua.ls/samsung/st50/manual | not re-checked | handoff link; official PDF obtained directly from Samsung instead |
| https://op-co.de/blog/posts/samsung_wb850f_firmware | live | FWUP script mechanism, Hce code base |
| https://op-co.de/blog/posts/samsung_wifi_cameras | live | SoC families table (Zoran COACH vs DRIMe) |
| https://op-co.de/blog/posts/samsung_m7mu_firmware | live | LZSS variant (DRIMe/M7MU only — **not applicable** to ST50) |
| https://github.com/ozkl/doomgeneric | live, 128 commits, GPL-2.0 | handoff link, OK |
| https://github.com/ge0rg/samsung-nx-hacks/wiki/ST1000-WiFi | live | COACH10P sibling; UART on Molex "developer connector"; "columbus" API name; `nx_` prefixed code |
| https://github.com/ea/lytro_unlock | live | Zoran COACH (MIPS) camera: flat firmware of ELF segments, bootloader command shell, `txt` = dump ThreadX table, COP/ARC CPUs, UART pad |
| https://photo-parts.com.ua/parts/dbphp.php?part=49 | live | Parts DB: **ST50 = TL100, SoC ZR36490BGCF (11M)**; ST45 = TL90 same SoC + ADDI9000; also Nikon S5100/S620/S710 |
| https://www.scribd.com/document/223445939/Firmware-Update-for-camera-samsung-ST-500 | live, text readable | Pages 4-1…4-5 of the ST500 **service manual**: flash layout, version check, general vs FULL upgrade, calibration files. Excerpt in `notes/ST500_service_manual_firmware_update_excerpt.md` |
| https://archive.org/details/intellistudio , /details/intelli-studio , /details/intelli-studio_202401 | live | Intelli-studio ISOs (2011+, for later models; **ST50 uses Samsung Master**) |
| https://www.ifixit.com/Document/gSDLsJEuXPfLqZZE/samsung-st50-user-manual.pdf | not fetched | mirror of the user manual |

## C. Samsung regional support pages for ST50 — all checked, **no firmware anywhere**

Each page lists only User Manual / Quick Guides (`CDCttType=UM|EM`); no `FM`/`FW` entries.

| Region | Model code | URL |
|---|---|---|
| RU | EC-ST50ZRBA/RU | https://www.samsung.com/ru/support/model/EC-ST50ZRBA/RU/ (also `uz_ru`) |
| SG, PH | EC-ST50ZRDP/AS | https://www.samsung.com/sg/support/model/EC-ST50ZRDP/AS/ |
| UK | EC-ST50ZABA/GB | https://www.samsung.com/uk/support/model/EC-ST50ZABA/GB/ |
| AU | EC-ST50ZUBP/AU | https://www.samsung.com/au/support/model/EC-ST50ZUBP/AU/ |
| HK | EC-ST50ZUDP/HK | https://www.samsung.com/hk_en/support/model/EC-ST50ZUDP/HK/ |
| IE, BR | EC-ST50ZBBP/E2 , /BR | https://www.samsung.com/ie/support/model/EC-ST50ZBBP/E2/ |
| LEVANT, LB | EC-ST50ZSBP/ME | https://www.samsung.com/levant/support/model/EC-ST50ZSBP/ME/ |
| Latin America | EC-ST50ZSBP/E1 | https://www.samsung.com/latin_en/support/model/EC-ST50ZSBP/E1/ |
| SA | EC-ST50ZUBP/ME | https://www.samsung.com/sa_en/support/model.EC-ST50ZUBP_ME/ (search hit, not opened) |
| US | (not found by search) | generic https://www.samsung.com/us/support/camera/digital-camera/ |

Download-center type codes seen: `UM` = user manual, `EM` = quick guide, **`FM` = firmware package** (found on ST550/CA).

## D. Sibling models — firmware availability

| Model | Page | Result |
|---|---|---|
| ST550 / TL220 / ST560 (2009) | https://www.samsung.com/ca/support/model/EC-ST550ZBPGCA/ | **Firmware 008241 + upgrade guide available** → downloaded (#5, #6). Other regions not yet checked; US model TL220 uses 008244. |
| ST45 / TL90 (2009) | https://www.samsung.com/uk/support/model/EC-ST45ZZBABGB/ | manuals only (also SG `EC-ST45ZZDPBID`, CA `EC-ST45ZZBPACA`, IN, SE) |
| ST500 (2009) | https://www.samsung.com/sg/support/model/EC-ST500ZBPSVN/ | manuals only |
| ST1000 / CL65 (2009) | ge0rg wiki: COACH10P, "no known firmware mirror" | not found |

Still worth checking for `FM` files on samsung.com/ca (the CA site kept 2009-2010 firmware): ST500 CA `EC-ST500ZBPSCA`, ST1000, WB500, PL50, PL10, ES25, IT100, ST10, ST60, ST70.

## E. Needs manual download by the user (bot-check or paywall)

| Item | URL | Blocker |
|---|---|---|
| **ST50/TL100/ST45 service manual** (RAR, 37.5 MB) | https://elektrotanya.com/samsung_tl100_st50_st45.rar/download.html | Cloudflare Turnstile "Verify you are human" + ad-block check. Steps: open in a normal browser, click **Download** below "Preparing download", tick the box, wait for the link (10 files/day). Expected content: block diagram, exploded views, parts list, test modes — likely names the SoC and flash part. Save to `originals/manuals/` and add sha256 here. |
| Same manual, paid | http://manual-shop.ru/index.php/?ukey=product&productID=102066 | paywall |
| ST50 firmware itself | — | **Not found** on any live Samsung page, forum or archive. Options: (a) ask Samsung service for a firmware file for `EC-ST50ZRBA/RU`; (b) recover from the camera's flash (Phase 4). |

## F. Checked and came up empty / failed today

- Wayback CDX (`web.archive.org/cdx/search/cdx`) for `org.downloadcenter.samsung.com/downloadfile/*` and `samsungimaging.net/*` with `st50`: **504 / "Internet Archive: Temporarily Offline"** on 2026-12-13. Retry query:
  `https://web.archive.org/cdx/search/cdx?url=org.downloadcenter.samsung.com/downloadfile/&matchType=prefix&filter=original:.*CDCttType=F[MW].*&collapse=urlkey&fl=original,timestamp&limit=200`
- Wayback `samsungimaging.net/download/` (2010-12-04) and `/category/products/st-series/st50-series/` (2010-10-05): only wallpapers/screensavers/press posts; saved in `wayback/`.
- Common Crawl index (`org.downloadcenter.samsung.com/downloadfile/*`): no captures.
- fccid.io `A3LST50`, `A3LTL100`, `A3LST45`: no FCC grant (no internal photos).
- jam1.re direct: connection timeout (fetched via Wayback instead).
- Web search for "ST50 firmware" (EN/RU), "EC-ST50 firmware", 4PDA/iXBT: nothing relevant.
- photo-parts folder `Samsung ST45`: no service manual, only lens photos.

## G. Open items for Phase 1

1. Service manual (section E) — manual download.
2. ST50 firmware: not obtainable online; plan for flash dump (Phase 4) or service-center request.
3. Inspect `SAMSUNG.bin` ST45 CD (mount cue/bin) for Samsung Master build and USB drivers; extract Samsung Master cab.
4. Check CA/other regional pages of remaining 2009 siblings for `FM` packages (more format samples).
5. Full static analysis of the ST550 ELF (`work/ST550_FW_008241/`) — Phase 2, see `notes/FINDINGS.md`.
