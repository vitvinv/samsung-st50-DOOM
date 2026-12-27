"""Replace the health number and the face in the HUD that is already stamped into a camera movie (800x592); all else in the picture and the sound stay.
usage: python tools/restamp_health.py in.AVI out.AVI <percent at the first frame> <percent at the last frame>   (needs ffmpeg in PATH; made for movies up to 2026-12-27,
whose HUD art is kept in work/hud/archive/hud_2712)"""
import os, subprocess, sys
import numpy as np
W, H, X0, X1, Y0 = 800, 592, 120, 430, 514              # the replaced rectangle: HEALTH .. face, down to the bottom edge
rd = lambda n: np.frombuffer(open(os.path.join(os.path.dirname(__file__), '..', 'work', 'hud', 'archive', 'hud_2712', n), 'rb').read(), np.uint8)
pal, idx, bg, glyph = rd('hud_pal.bin').reshape(-1, 3).astype(int), rd('hud_idx.bin').reshape(84, 320), rd('hud_bg.bin'), rd('hud_glyph.bin')
r, g, b = pal.T                                          # as yuv_table() in payload/hud.c
yuv = np.stack([((66 * r + 129 * g + 25 * b + 128) >> 8) + 16, ((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128, ((112 * r - 94 * g - 18 * b + 128) >> 8) + 128])
rows = np.concatenate([[hy] * ((157 + hy) * H // 240 - (156 + hy) * H // 240) for hy in range(84)])[Y0 - 156 * H // 240:]
cols = np.concatenate([[x] * ((x + 1) * W // 320 - x * W // 320) for x in range(320)])[X0:X1]
def patch(health):                                       # one yuv420p picture of the rectangle, as compose() in payload/hud.c draws it
    im = idx.copy(); im[55:71, 48:90] = bg[42 * 16:2 * 42 * 16].reshape(16, 42); im[53:84, 148:172] = bg[2 * 42 * 16 + 12 * 6:][:24 * 31].reshape(31, 24)
    def sprite(x, y, w, h, s): d = im[y:y + h, x:x + w]; s = s.reshape(h, w); d[s > 0] = s[s > 0]
    for i, c in enumerate(reversed(str(health))): sprite(76 - 14 * i, 55, 14, 16, glyph[int(c) * 224:][:224])
    sprite(148, 53, 24, 31, glyph[2480 + (100 - health) * 5 // 101 * 744:][:744])
    y, u, v = yuv[:, im[rows][:, cols].astype(int) - 1]
    half = lambda a: (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4
    return b''.join(a.astype(np.uint8).tobytes() for a in (y, half(u), half(v)))
if __name__ == '__main__':
    inp, out, first, last = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
    n = int(subprocess.check_output(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=nb_frames', '-of', 'csv=p=0', inp]))
    p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-i', inp, '-f', 'rawvideo', '-pix_fmt', 'yuv420p', '-s', f'{X1 - X0}x{H - Y0}', '-r', '20', '-i', '-', '-filter_complex', f'[0:v][1:v]overlay={X0}:{Y0}:format=yuv420',
                          '-map', '0:a?', '-c:a', 'copy', '-c:v', 'mpeg4', '-vtag', 'XVID', '-q:v', '2', '-g', '20', out], stdin=subprocess.PIPE)
    pics = {}
    for i in range(n):
        h = round(first + (last - first) * i / max(n - 1, 1))
        if h not in pics: pics[h] = patch(h)
        p.stdin.write(pics[h])
    p.stdin.close(); assert p.wait() == 0
    st = os.stat(inp); os.utime(out, (st.st_atime, st.st_mtime))
