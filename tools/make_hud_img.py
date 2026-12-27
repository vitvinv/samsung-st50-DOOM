"""DOOM.WAD -> one pre-composed HUD image (status bar + pistol or empty hand), 320 px wide, index 0 = transparent.
usage: make_hud_img.py <DOOM.WAD> <out dir>  -> hud.png (preview), hud_idx.bin (w*h indices: 50 ammo, 100%), hud_pal.bin (NCOL*3 RGB),
hud_bg.bin (the live fields empty), hud_glyph.bin (big digits, small digits, faces, keys), hud_weapon.bin (the weapon rectangle twice: pistol, empty hand),
hud_meta.txt (size; then the field rectangles and the weapon rectangle)
Plane row = screen y + 40 (status bar y=168 -> plane rows 208..239); image covers screen y=GY0..199."""
import struct, sys, os
from PIL import Image
wad, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
d = open(wad, 'rb').read()
_, n, o = struct.unpack_from('<4sII', d, 0)
L = {}
for i in range(n):
    p, s, nm = struct.unpack_from('<II8s', d, o + 16 * i); L[nm.rstrip(b'\0').decode()] = p
pal = [tuple(d[L['PLAYPAL'] + 3 * i:L['PLAYPAL'] + 3 * i + 3]) for i in range(256)]
W, GY0 = 320, 116
H = 200 - GY0
canvas = [[None] * W for _ in range(H)]            # None = transparent
def patch(name):
    p = L[name]; w, h, lo, to = struct.unpack_from('<4h', d, p)
    cols = struct.unpack_from('<%dI' % w, d, p + 8)
    px = [[None] * h for _ in range(w)]
    for x in range(w):
        q = p + cols[x]
        while d[q] != 255:
            top, ln = d[q], d[q + 1]; q += 3
            for k in range(ln): px[x][top + k] = d[q + k]
            q += ln + 1
    return w, h, lo, to, px
def blit(name, x0, y0, dst=canvas, ox=0, oy=GY0):  # x0,y0 as in the game: the patch's own offsets are applied (V_DrawPatch)
    w, h, lo, to, px = patch(name)
    for x in range(w):
        for y in range(h):
            c = px[x][y]; sx, sy = x0 - lo + x - ox, y0 - to + y - oy
            if c is not None and 0 <= sx < len(dst[0]) and 0 <= sy < len(dst): dst[sy][sx] = c
# static parts (gun first: the status bar draws over it)
blit('PISGA0', 1, 16); blit('STBAR', 0, 168); blit('STARMS', 104, 168)
blit('STTPRCNT', 90, 171); blit('STTPRCNT', 221, 171)
def num(v, xr, y):                                  # right-aligned at xr
    for ch in reversed(str(v)): xr -= 14; blit('STTNUM' + ch, xr, y)
ARMS = [(111 + (i % 3) * 12, 172 + (i // 3) * 10) for i in range(6)]
for i, (x, y) in enumerate(ARMS): blit('STGNUM%d' % (i + 2), x, y)          # arms 2..7 grey, the payload draws the active one yellow
for i, ch in enumerate('200'): blit('STYSNUM' + ch, 302 + 4 * i, 173)       # small ammo table: only the maximum of BULL is not live
# live fields, redrawn by the payload: screen x, y, w, h. Order: ammo, health, table left column, face, armor, arms, table right column from SHEL down, keys
FIELDS = [(2, 171, 42, 16), (48, 171, 42, 16), (276, 173, 12, 24), (148, 169, 24, 31), (179, 171, 42, 16), (111, 172, 28, 16), (302, 179, 12, 18), (239, 172, 7, 25)]
def layer(name):                                      # a weapon alone, where the game puts it
    c = [[None] * W for _ in range(H)]; blit(name, 1, 16, c); return c
WEAPONS = [layer('PISGA0'), layer('PUNGA0')]          # swapped by the payload: pistol, empty hand
pix = [(x, y) for c in WEAPONS for y in range(168 - GY0) for x in range(W) if c[y][x] is not None]   # above the status bar
wx, wy = min(p[0] for p in pix), min(p[1] for p in pix); ww, wh = max(p[0] for p in pix) + 1 - wx, max(p[1] for p in pix) + 1 - wy
crop = lambda c: [row[wx:wx + ww] for row in c[wy:wy + wh]]
def cell(name, w, h, x0=0, y0=0, ox=0, oy=0):
    c = [[None] * w for _ in range(h)]; blit(name, x0, y0, c, ox, oy); return c
BIG = [cell('STTNUM%d' % i, 14, 16) for i in range(10)]
SMALL = [cell('STYSNUM%d' % i, 4, 6) for i in range(10)]
FACE = [cell(n, 24, 31, 143, 168, 148, 169) for n in ['STFST%d%d' % (i, look) for i in range(5) for look in (1, 0, 2)] + ['STFDEAD0']]    # unhurt .. badly hurt, each looking ahead, right, left; dead
KEYS = [cell('STKEYS%d' % i, 7, 5, 0, -1) for i in range(3)]                  # blue, yellow, red
assert all((a is None) == (b is None) for i in range(2, 8) for ra, rb in zip(SMALL[i], cell('STGNUM%d' % i, 4, 6)) for a, b in zip(ra, rb)), 'yellow and grey digits differ in shape'
def put(dst, src, x, y):
    for j, row in enumerate(src):
        for i, c in enumerate(row):
            if c is not None: dst[y + j][x + i] = c
blank = [row[:] for row in canvas]                  # the live fields still empty
def number(v, field, glyphs, dy=0):                 # what compose() in payload/hud.c does, for the default picture
    x, y, w, h = FIELDS[field]; x += w; y += dy
    for ch in reversed(str(v)): x -= len(glyphs[0][0]); put(canvas, glyphs[int(ch)], x, y - GY0)
number(50, 0, BIG); number(100, 1, BIG); number(0, 4, BIG); number(50, 2, SMALL); put(canvas, FACE[0], 148, 169 - GY0); put(canvas, SMALL[2], ARMS[0][0], ARMS[0][1] - GY0)
for row in range(3):                                # 0 / 0 shots, date 0 / 00, time 0 / 00
    number(0, 2, SMALL, 6 * row + 6); number('00' if row else 0, 6, SMALL, 6 * row)
NCOL = 40
CELLS = BIG + SMALL + FACE + KEYS
FIXED = [161, 163, 160, 202, 207]                   # game colours kept as they are: yellow of the small digits and of the key, blue (too few pixels to win a place)
HAND_WEIGHT = 4                                     # the hand is small: counted 4 times, or its highlights turn yellow
SH = H + 31 * 2 + 16 + wh * HAND_WEIGHT             # one sheet for a common palette: the picture, big digits, faces, the empty hand
sheet = [[None] * W for _ in range(SH)]
put(sheet, canvas, 0, 0)
for i in range(HAND_WEIGHT): put(sheet, crop(WEAPONS[1]), 0, SH - wh * (i + 1))
x, y = 0, H
for c in BIG + FACE:
    if x + len(c[0]) > W: x, y = 0, y + 31
    put(sheet, c, x, y); x += len(c[0])
im = Image.new('RGB', (W, SH)); m = Image.new('L', (W, SH), 0)
for y in range(SH):
    for x in range(W):
        c = sheet[y][x]
        if c is not None: im.putpixel((x, y), pal[c]); m.putpixel((x, y), 255)
q = im.quantize(colors=NCOL - len(FIXED), method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
qp = q.getpalette()[:(NCOL - len(FIXED)) * 3] + [v for c in FIXED for v in pal[c]]
colour = {sheet[y][x]: q.getpixel((x, y)) + 1 for y in range(SH) for x in range(W) if sheet[y][x] is not None}   # game colour -> 1..NCOL (0 = transparent), as the quantizer maps it
near = lambda c, ks: min(ks, key=lambda k: sum((a - b) ** 2 for a, b in zip(pal[c], qp[3 * k - 3:3 * k])))
for c in {c for pic in CELLS + [blank, canvas] + WEAPONS for row in pic for c in row if c is not None}:            # a fixed colour if that is closer; any if the sheet does not have it
    colour[c] = near(c, [colour[c], *range(NCOL - len(FIXED) + 1, NCOL + 1)] if c in colour else range(1, NCOL + 1))
idx = bytearray(0 if c is None else colour[c] for row in canvas for c in row)
glyph = bytearray(colour[c] if c is not None else 0 for cl in CELLS for row in cl for c in row)
bg = bytearray(colour[blank[y][x]] for fx, fy, fw, fh in FIELDS for y in range(fy - GY0, fy - GY0 + fh) for x in range(fx, fx + fw))
weapon = bytearray(colour[c] if c is not None else 0 for lay in WEAPONS for row in crop(lay) for c in row)
assert weapon[:ww * wh] == bytes(idx[(wy + j) * W + wx + i] for j in range(wh) for i in range(ww)), 'the rectangle holds more than the weapon'
for name, data in (('hud_weapon.bin', weapon), ('hud_idx.bin', idx), ('hud_pal.bin', bytes(qp)), ('hud_bg.bin', bg), ('hud_glyph.bin', glyph)):
    open(os.path.join(out, name), 'wb').write(data)
open(os.path.join(out, 'hud_meta.txt'), 'w').write('%d %d %d %d\n' % (W, H, GY0 + 40, NCOL) + ''.join('%d %d %d %d\n' % (x, y - GY0, w, h) for x, y, w, h in FIELDS + [(wx, wy + GY0, ww, wh)]))
other = bytearray(idx)                              # preview: pistol above, empty hand below
for j in range(wh): other[(wy + j) * W + wx:(wy + j) * W + wx + ww] = weapon[ww * wh + j * ww:ww * wh + j * ww + ww]
prev = Image.new('RGB', (W * 3, H * 4), (255, 0, 255))
for y in range(H * 2):
    for x in range(W):
        v = (idx + other)[y * W + x]
        if v: prev.paste(tuple(qp[3 * (v - 1):3 * v]), (x * 3, y * 2, x * 3 + 3, y * 2 + 2))
prev.save(os.path.join(out, 'hud.png')); print('ok', W, H, 'first plane row', GY0 + 40, 'used idx', len(set(idx)) - 1)
