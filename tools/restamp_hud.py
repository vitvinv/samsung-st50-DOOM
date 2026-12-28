"""Redraw the whole status bar in a camera movie (800x592) that already has one stamped in; the picture above it and the sound stay.
usage: python tools/restamp_hud.py in.AVI out.AVI health=45 armor=14 [ammo=70 arms=4 photos=0 videos=0 keys=0]
Date and time come from the file's own time stamp (the camera clock). keys: 1 blue (macro), 2 yellow (flash), 4 red (self-timer), added up.
Needs ffmpeg in PATH and the HUD art from make_hud_img.py in work/hud."""
import os, random, subprocess, sys, time
import numpy as np
W, H, TOP, Y0 = 800, 592, 52, 514                        # TOP: first row of the status bar in the HUD picture, Y0: first redrawn movie row (even)
art = os.path.join(os.path.dirname(__file__), '..', 'work', 'hud')
rd = lambda n: np.frombuffer(open(os.path.join(art, n), 'rb').read(), np.uint8)
pal, idx, bg, glyph = rd('hud_pal.bin').reshape(-1, 3).astype(int), rd('hud_idx.bin').reshape(84, 320), rd('hud_bg.bin'), rd('hud_glyph.bin')
fields = [list(map(int, l.split())) for l in open(os.path.join(art, 'hud_meta.txt')).read().splitlines()[1:-1]]   # the last line is the weapon
AMMO, HEALTH, LEFT, FACE, ARMOR, ARMS, RIGHT, KEYS = range(8)

def compose(v):
    """The HUD picture (palette indices) with the values v, as compose() in payload/hud.c draws it."""
    im, p = idx.copy(), 0
    for x, y, w, h in fields:
        im[y:y + h, x:x + w] = bg[p:p + w * h].reshape(h, w); p += w * h
    def sprite(f, dx, dy, offset, w, h):
        x, y = fields[f][0] + dx, fields[f][1] + dy
        s = glyph[offset:offset + w * h].reshape(h, w); d = im[y:y + h, x:x + w]; d[s > 0] = s[s > 0]
    def number(f, row, n, least=1, big=False):
        w, h, base = (14, 16, 0) if big else (4, 6, 2240)
        x = fields[f][2] - w
        while (n or least > 0) and x >= 0:
            sprite(f, x, 6 * row, base + n % 10 * w * h, w, h); x -= w; n //= 10; least -= 1
    number(AMMO, 0, v['ammo'], big=True); number(HEALTH, 0, v['health'], big=True); number(ARMOR, 0, v['armor'], big=True)
    number(LEFT, 0, v['ammo']); number(LEFT, 1, v['photos']); number(RIGHT, 0, v['videos'])
    number(LEFT, 2, v['day']); number(RIGHT, 1, v['month'], 2); number(LEFT, 3, v['hour']); number(RIGHT, 2, v['minute'], 2)
    a = v['arms'] - 2
    sprite(ARMS, a % 3 * 12, a // 3 * 10, 2240 + v['arms'] * 24, 4, 6)
    face = 15 if v['health'] < 10 else (100 - v['health']) * 5 // 101 * 3 + v.get('look', 0)
    sprite(FACE, 0, 0, 2480 + face * 744, 24, 31)
    for k in range(3):
        if v['keys'] >> k & 1: sprite(KEYS, 0, 10 * k, 14384 + 35 * k, 7, 5)
    return im

r, g, b = pal.T                                          # as yuv_table() in payload/hud.c
yuv = np.stack([((66 * r + 129 * g + 25 * b + 128) >> 8) + 16, ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128, ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128])
rows = np.concatenate([[hy] * ((157 + hy) * H // 240 - (156 + hy) * H // 240) for hy in range(TOP, 84)])[Y0 - (156 + TOP) * H // 240:]
cols = np.concatenate([[x] * ((x + 1) * W // 320 - x * W // 320) for x in range(320)])

def strip(v):                                            # one yuv420p picture of the redrawn rows
    y, u, w = yuv[:, compose(v)[rows][:, cols].astype(int) - 1]
    half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4
    return b''.join(a.astype(np.uint8).tobytes() for a in (y, half(u), half(w)))

if __name__ == '__main__':
    inp, out = sys.argv[1], sys.argv[2]
    t = time.localtime(os.stat(inp).st_mtime)
    v = dict(ammo=70, arms=4, photos=0, videos=0, keys=0, day=t.tm_mday, month=t.tm_mon, hour=t.tm_hour, minute=t.tm_min)
    v.update((k, int(x)) for k, x in (a.split('=') for a in sys.argv[3:]))
    n = int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', inp]))
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-i', inp, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{W}x{H - Y0}', '-r', '20', '-i', '-', '-filter_complex', f'[0:v][1:v]overlay=0:{Y0}:format=yuv420',
                          '-map', '0:a?', '-c:a', 'copy', '-c:v', 'mpeg4', '-vtag', 'XVID', '-q:v', '2', '-g', '20', out], stdin=subprocess.PIPE)
    pics, rnd = {}, random.Random(0)
    for i in range(n):
        if i % 20 == 0: look = rnd.choice((0, 1, 0, 2))  # a glance left or right once a second
        if look not in pics: pics[look] = strip(dict(v, look=look))
        p.stdin.write(pics[look])
    p.stdin.close(); assert p.wait() == 0
    st = os.stat(inp); os.utime(out, (st.st_atime, st.st_mtime))
