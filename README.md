# Doom on a Samsung ST50 camera

The Samsung ST50 (sold as the TL100 in the US) is a 12-megapixel compact camera from 2009. This repository has the code that makes it run Doom, and a Doom status bar for normal shooting.

Everything below works on one real camera with firmware 01.0630C. I have not tried any other unit or firmware version.

<table>
<tr>
<td width="50%">

https://github.com/user-attachments/assets/b930b55d-13a4-488a-9526-592b595d0afb

</td>
<td width="50%">

https://github.com/user-attachments/assets/daa36d00-f835-4c05-b048-d5a83989d6e1

</td>
</tr>
<tr>
<td width="50%">

https://github.com/user-attachments/assets/9b534419-f746-4cdc-a2b8-6832c642d92b

</td>
<td width="50%">

https://github.com/user-attachments/assets/4e8b2898-931e-4846-bd67-7f799274a44b

</td>
</tr>
</table>

## What it does

Doom runs on the camera itself, at about 10 frames per second on the 320x240 screen. It has sound, one effect at a time, because it borrows the firmware's own WAV player. You play with the camera's buttons, and saved games go to the SD card.

The status bar is a separate program for the normal camera mode. Press DISP until it shows up over the live view, with the pistol or with an empty hand. Ammo is the number of photos left (minutes left in movie mode), health is the battery charge, and the face gets bloodier as the battery drains. The camera draws the bar into the photos and videos you take, so it is there when you copy the files to a computer.

![The status bar with a label for every part](docs/hud-guide.png)

What the status bar does not do yet:

- portrait photos are saved without it
- only 800x592 video gets it
- after every power-on you have to press DISP again to bring it back

## Before you try this

You need to flash a modified firmware once, and a failed flash can kill the camera. As long as it still reacts to the update buttons you can flash the stock file again. If it does not, I know of no way back.

You also have to bring two files, because neither can be shared here: the stock Samsung firmware for your camera (`d123.elf`) and `DOOM.WAD` from a copy of Doom you own. The status bar art is taken from the same WAD.

## Flashing

1. Build the firmware (see below) and copy it to the root of the SD card as `D123.elf`.
2. Connect external power and switch the camera off.
3. Hold the zoom lever towards the thumbnails icon together with OK, and press the play button for about a second. A lamp blinks while the camera updates itself.
4. Do not touch anything until the camera switches off. Then switch it on and choose Reset in the setup menu.
5. Take `D123.elf` off the card.

The build script has changed slightly since I flashed my camera: the current version frees its memory when `HUD.BIN` is missing. That version passes the emulator tests but has not been on a camera yet.

## Starting Doom

Put `DOOM.WAD` and the built `PAYLOAD.BIN` in the root of the SD card. Then:

1. Switch the camera off.
2. Hold the zoom lever towards the magnifier icon together with OK, and press the play button for about a second. The camera opens its service screen.
3. Push the zoom lever towards the magnifier once more. Doom loads.

Check the lever direction: the same buttons with the lever on the other side start a firmware update if `D123.elf` is still on the card.

The camera can show these steps every time it is switched on:

![Start-up screen: a blue oval with the word DOOM, below it the buttons to press](docs/start-screen.png)

`tools/make_start_photo.py` draws this picture. Copy the resulting JPEG next to your photos, open it on the camera, choose Resize and then Start Image, and set Start Image to User Image in the display settings.

## Building

The tools are Python scripts. They need `ziglang` (the compiler), `unicorn` (the emulator used by the tests), `pillow` and `numpy`. `restamp_hud.py`, which redraws the bar in a movie already shot, also needs ffmpeg. Run everything from the repository root. The `work/` folder is ignored by git, so your firmware and WAD stay out of commits.

Firmware, from your own stock file:

```
python tools/make_bootlogo.py work/ST50_D123/d123.elf work/ST50_D123/bootlogo
python tools/make_keys.py work/ST50_D123/bootlogo/D123.elf work/ST50_D123/keys/D123.elf
python tools/make_disp14.py work/ST50_D123/keys/D123.elf work/ST50_D123/disp15/D123.elf
```

Status bar (`HUD.BIN`, goes in the root of the card):

```
python tools/make_hud_img.py work/wad/DOOM.WAD work/hud
python tools/gen_hud_data.py work/hud payload/build/hud_data.c
python payload/build.py payload/hud.c,payload/build/hud_data.c work/hud/HUD.BIN
```

Doom (`PAYLOAD.BIN`) is built from [doomgeneric](https://github.com/ozkl/doomgeneric) with a small patch. These commands are for bash:

```
git clone https://github.com/ozkl/doomgeneric work/doomgeneric_src/doomgeneric
git -C work/doomgeneric_src/doomgeneric checkout e257a09527062bfb986b6e5e0780839b6cbd5b71
git -C work/doomgeneric_src/doomgeneric apply --ignore-whitespace ../../../payload/doom/doomgeneric.patch
export PL_MAXBSS=0xf0000
export PL_CFLAGS="-O2 -DNORMALUNIX -DCMAP256 -DDOOMGENERIC_RESX=320 -DDOOMGENERIC_RESY=200 -I payload/doom/inc -I work/doomgeneric_src/doomgeneric/doomgeneric -w"
python payload/build.py @payload/doom/files.txt work/PAYLOAD.BIN
python payload/emu/emu.py work/PAYLOAD.BIN payload/build/PAYLOAD.BIN.elf
```

The last command plays the build in an emulator on the PC and should print `SOUND OK` and `BLACK BOX OK`. The status bar has its own tests, `tools/test_disp14.py` and `tools/test_stamp14.py`; [HUD.md](HUD.md) shows how to run them.

## How it works

The camera has a Zoran COACH chip with a MIPS32 processor and 64 MB of memory. The flashed firmware differs from the stock one by a boot picture and a few small patches that load a program from the SD card. Doom and the status bar are both such programs. They patch the running firmware in memory, so a new version only has to be copied to the card. Without `HUD.BIN` on the card the DISP button works as it did before.

For a while Doom switched the camera off after a few minutes, each time at a different moment. While a sound plays, the firmware sends itself messages with the playback position. For the growl of the imp the last position happened to equal the internal code for "power off". The game now removes those messages.

## Where to look

- `payload/hud.c` is the status bar, `payload/doom/` is the Doom port, `payload/emu/` runs it on a PC.
- `tools/` has the firmware patchers, the art converters and the tests.
- [HUD.md](HUD.md) documents the status bar and the firmware addresses it uses.
- [HANDOFF.md](HANDOFF.md) is the full research log, and [HANDOFF_VIDEO.md](HANDOFF_VIDEO.md) covers video.

## Legal

This is a hobby project and has nothing to do with Samsung or id Software. The repository has no Samsung firmware, no manuals and no Doom game data. doomgeneric is under the GPL, version 2, and that covers the patch and any Doom binary you build with it.

https://github.com/user-attachments/assets/a609a89b-0067-45f5-b075-3f9b8dd794cf



https://github.com/user-attachments/assets/80d37c09-d819-4a40-ab9b-81358331d7ff


