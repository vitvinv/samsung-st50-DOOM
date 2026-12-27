"""Which frames of a camera AVI carry the in-camera HUD stamp? usage: hud_frames.py clip.AVI  (prints per-frame match error; < 30 = stamped, ~44 = not)"""
import subprocess, re, sys, os, numpy as np
src = open(os.path.join(os.path.dirname(__file__), '..', 'payload', 'build', 'hud_data.c'), encoding='utf8').read()
def num(name):
    t = src[src.index(name):]; return [int(x) for x in re.findall(r'\d+', t[t.index('{') + 1:t.index('}')])]
pal = np.array(num('hud_pal[')).reshape(-1, 3); idx = np.array(num('hud_idx[')).reshape(84, 320)
W, H = 800, 592
exp = np.zeros((H, W), np.float32); mask = np.zeros((H, W), bool)
for hy in range(84):
    y0 = (156 + hy) * H // 240; y1 = (156 + hy + 1) * H // 240
    for x in range(320):
        v = idx[hy, x]
        if v:
            r, g, b = pal[v - 1]; exp[y0:y1, x * W // 320:(x + 1) * W // 320] = ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16; mask[y0:y1, x * W // 320:(x + 1) * W // 320] = True
raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', sys.argv[1], '-f', 'rawvideo', '-pix_fmt', 'gray', '-'], capture_output=True).stdout
n = len(raw) // (W * H); sc = []
for i in range(n):
    f = np.frombuffer(raw[i * W * H:(i + 1) * W * H], np.uint8).reshape(H, W).astype(np.float32); sc.append(float(np.abs(f[mask] - exp[mask]).mean()))
print('frames', n, 'stamped:', [(i, round(s)) for i, s in enumerate(sc) if s < 30])
