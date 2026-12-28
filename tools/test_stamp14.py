"""Emulator test for the disp14 stamp probe. usage: test_stamp14.py <D123.elf (disp14)> <HUD.BIN> <HUD.BIN.elf>"""
import struct, sys
from unicorn import *
from unicorn.mips_const import *
elf_img, hud, helf = [open(p, 'rb').read() for p in sys.argv[1:4]]
sys.argv = [sys.argv[0]]
SLICES = [0x100e40, 0x1c0240, 0x335b70, 0x648884]
def fo(d, va, n=4):
    for base in SLICES:
        phoff = struct.unpack_from('<I', d, base + 0x1c)[0]; phn = struct.unpack_from('<H', d, base + 0x2c)[0]
        for i in range(phn):
            t, off, pva, _, fs, ms, fl, al = struct.unpack_from('<8I', d, base + phoff + 32 * i)
            if t == 1 and pva <= va and va + n <= pva + fs: return base + off + (va - pva)
SHOW, shown = 0x8014ac1c, []
SHOTS = 0x8082c19c
CAVE, CAVE_END, ORIG, FAKE = 0x805d4b7c, 0x805d4c94, 0x805d4b68, 0x805d9990
SITES = [0x801c0f3c, 0x801e45d4]
STAMPFN = 0x801c8edc
cave = elf_img[fo(elf_img, CAVE):fo(elf_img, CAVE) + CAVE_END - CAVE]
sites = [struct.unpack_from('<I', elf_img, fo(elf_img, s))[0] for s in SITES]
assert len(set(sites)) == 1 and sites[0] >> 26 == 3; STAMP = (sites[0] & 0x3ffffff) << 2 | 0x80000000
print('stamp cave entry %x' % STAMP)
def syms(d):
    shoff, = struct.unpack_from('<I', d, 0x20); es, n = struct.unpack_from('<HH', d, 0x2e)
    secs = [struct.unpack_from('<10I', d, shoff + i * es) for i in range(n)]; r = {}
    for s in secs:
        if s[1] == 2:
            st = secs[s[6]]
            for i in range(s[5] // 16):
                nm, v, *_ = struct.unpack_from('<IIIBBH', d, s[4] + 16 * i); o = st[4] + nm; r[d[o:d.index(b'\0', o)].decode()] = v
    return r
SY = syms(helf)
mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x4000000)
ph = lambda a: a & 0x1fffffff
w32 = lambda a, v: mu.mem_write(ph(a), struct.pack('<I', v)); r32 = lambda a: struct.unpack('<I', mu.mem_read(ph(a), 4))[0]
mu.mem_write(ph(CAVE), cave)
CTX, PLANE = 0x8090bb80, 0x80af48c0
w32(0x8007d8ec, CTX); w32(CTX, PLANE); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x1010))   # playback: only logging path
CTXS = 0x80530000
TS, S5, LDC, PIX = 0x80500000, 0x80500100, 0x80510000, 0x80520000
for i, v in enumerate([PIX, 640, 0, 16, 8, 32, 64, 0x1234]): w32(TS + 4 * i, v)
for i in range(8): w32(S5 + 4 * i, 0x55000000 + i)
mu.mem_write(ph(PIX), bytes(range(256)))
w32(CTXS + 0x54, PIX); w32(CTXS + 0x58, 1000); w32(CTXS + 0x5c, 300)
w32(LDC + 0xb0, 1); w32(LDC + 0x20bc, 640)
files = {}; reached = []; dated = []; setreg = []; BUFP = 0x80400010; SETTER = 0x805e1000
def ret(uc, v): uc.reg_write(UC_MIPS_REG_V0, v); uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
def cstr(a):
    b = bytearray()
    while True:
        c = mu.mem_read(ph(a + len(b)), 1)[0]
        if not c: return bytes(b).decode()
        b.append(c)
def hk(uc, a, s, u):
    R = lambda r: uc.reg_read(r)
    if a == 0x80013c54: ret(uc, BUFP)
    elif a == 0x80165120: ret(uc, 0x77 if cstr(R(UC_MIPS_REG_A0)) != 'I:\\HUD.BIN' else 0x1234); cur[0] = cstr(R(UC_MIPS_REG_A0))
    elif a == 0x80047b44: b = R(UC_MIPS_REG_A1); mu.mem_write(ph(b), hud); mu.mem_write(ph(R(UC_MIPS_REG_A3)), struct.pack('<I', len(hud))); ret(uc, 0)
    elif a == 0x801652b8: ret(uc, 1)
    elif a == 0x80165654: files[cur[0]] = bytes(mu.mem_read(ph(R(UC_MIPS_REG_A1)), R(UC_MIPS_REG_A2))); ret(uc, 1)
    elif a == 0x8006ee5c or a == 0x801b228c: ret(uc, 0)
    elif a == 0x801e1a0c: ret(uc, LDC)
    elif a == 0x8020c5e4:                                  # sprintf(buf, fmt, ...)
        buf, fmt = R(UC_MIPS_REG_A0), cstr(R(UC_MIPS_REG_A1)); sp = R(UC_MIPS_REG_SP); args = [R(UC_MIPS_REG_A2), R(UC_MIPS_REG_A3)] + [r32(sp + 16 + 4 * i) for i in range(26)]
        out, i, k = '', 0, 0
        while i < len(fmt):
            if fmt[i] == '%':
                j = i + 1
                while fmt[j] in '0123456789': j += 1
                f = fmt[i:j + 1]; out += (f.replace('u', 'd') % args[k]) if f[-1] in 'uxd' else ''; k += 1; i = j + 1
            else: out += fmt[i]; i += 1
        mu.mem_write(ph(buf), out.encode() + b'\0'); ret(uc, len(out))
    elif a == STAMPFN: reached.append([R(x) for x in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3, UC_MIPS_REG_RA, UC_MIPS_REG_SP)] + [r32(R(UC_MIPS_REG_SP) + 16)]); uc.reg_write(UC_MIPS_REG_V0, 0x55); uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    elif a == SHOW: shown.append(R(UC_MIPS_REG_A0)); ret(uc, 0x66)
    elif a == 0x801c8e28: dated.append(R(UC_MIPS_REG_A0)); uc.reg_write(UC_MIPS_REG_PC, R(UC_MIPS_REG_RA))
    elif a == SETTER: setreg.append([R(x) for x in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_RA, UC_MIPS_REG_SP)]); uc.reg_write(UC_MIPS_REG_PC, R(UC_MIPS_REG_RA))
    elif a == 0x80619a08: raise SystemExit('the payload sets the clock')
    elif a == 0x805e0000: uc.reg_write(UC_MIPS_REG_PC, FAKE)
    elif a == ORIG: uc.reg_write(UC_MIPS_REG_PC, FAKE)
    elif a == 0x8007e5e8:                                  # clock: seven pointers to halfwords
        sp = R(UC_MIPS_REG_SP)
        for p, v in zip([R(UC_MIPS_REG_A0), R(UC_MIPS_REG_A1), R(UC_MIPS_REG_A2), R(UC_MIPS_REG_A3)] + [r32(sp + 16 + 4 * i) for i in range(3)], clk): mu.mem_write(ph(p), struct.pack('<H', v))
        ret(uc, 0)
clk = [0] * 7                                              # year month day hour minute second weekday
cur = ['']
for f in (0x8007e5e8, 0x80619a08, 0x80013c54, 0x80165120, 0x80047b44, 0x801652b8, 0x80165654, 0x8006ee5c, 0x801b228c, 0x801e1a0c, 0x8020c5e4, STAMPFN, ORIG, 0x805e0000, SHOW, 0x801c8e28, SETTER): mu.hook_add(UC_HOOK_CODE, hk, begin=f, end=f)
SP = 0x80300000
def call(entry, **regs):
    mu.reg_write(UC_MIPS_REG_SP, SP); w32(SP + 0x10, S5); w32(SP + 0x2c, FAKE)
    for k, v in dict(a0=CTXS, a1=TS, a2=0xa2a2, a3=0xa3a3, ra=0x805e0000, s1=0x100, s2=3).items(): mu.reg_write(getattr(__import__('unicorn.mips_const', fromlist=['x']), 'UC_MIPS_REG_' + k.upper()), regs.get(k, v))
    mu.emu_start(entry, FAKE, count=5000000)
# 1) before the payload is loaded: straight to the real setter, regs intact
call(STAMP); assert reached[-1] == [CTXS, TS, 0xa2a2, 0xa3a3, 0x805e0000, SP, S5], reached[-1]
DSITES = [0x801bbb8c, 0x801bbe00, 0x801c055c]; JAL_D = 0x0c000000 | ((SHOW >> 2) & 0x3ffffff)
for a in DSITES: w32(a, JAL_D)
w32(0x801f3138, 0x0040f809); w32(0x801f313c, 0x25e68e28)     # the recorder's registration call: jalr v0 ; addiu a2,t7,-0x71d8
# 2) DISP press loads the payload (sets SPTR)
w32(SHOTS, 50)
for f in (0x80607a58, 0x805e6ae4, 0x805f4674): mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, u: ret(uc, 0), begin=f, end=f)   # the stock draw functions of the blocks the HUD hides (tested in test_disp14.py)
adc = lambda v: mu.mem_write(ph(0x8081d606), struct.pack('<H', v)); adc(240); mu.mem_write(ph(0x8000d548), bytes.fromhex('c2c2c2d7d2cdc2b68b0a0808c2'))   # battery sample and the camera's own thresholds
call(CAVE); assert r32(CAVE_END - 20) not in (0, STAMPFN)
# 3) stamp call goes through stamp_hook: the real setter gets identical args and stack arg; the hook returns its v0
reached.clear(); call(STAMP); assert len(reached) == 1 and reached[0][:4] == [CTXS, TS, 0xa2a2, 0xa3a3] and reached[0][6] == S5, reached
assert mu.reg_read(UC_MIPS_REG_V0) == 0x55 and r32(0x80410000 + SY['n_photo_calls']) == 1 and r32(0x80410000 + SY['n_photo']) == 0
# 4) next DISP press writes the log line; nothing new -> no rewrite
call(CAVE); log = files['I:\\HUDLOG.TXT']; print(log.decode().rstrip()); assert len(log) == 261 and log.startswith(b'photo 0/1 ') and b'vals 50/100 adc 240 icon 0 mode' in log
del files['I:\\HUDLOG.TXT']; call(CAVE); assert 'I:\\HUDLOG.TXT' not in files
print('OK')
CVH = 0x80410000 + SY['canvas_show']
for a in DSITES: assert r32(a) == (0x0c000000 | ((CVH >> 2) & 0x3ffffff)), hex(r32(a))     # payload_main patched the 3 jal sites
# --- bake test: HUD shown (state==3) -> HUD pixels land in the YUV422 frame, transparent pixels untouched
import random
PIXB = 0x81000000
idx = open('work/hud/hud_idx.bin', 'rb').read(); pal = open('work/hud/hud_pal.bin', 'rb').read()
HW, HH, HR0, NC = map(int, open('work/hud/hud_meta.txt').readline().split())
bg, gl, wpn = [open('work/hud/hud_%s.bin' % n, 'rb').read() for n in ('bg', 'glyph', 'weapon')]
FIELDS = [list(map(int, l.split())) for l in open('work/hud/hud_meta.txt').read().splitlines()[1:]]    # ammo, health, table left, face, armor, arms, table right, keys, weapon
idx0 = idx
shown_now = lambda: struct.unpack('<13I', mu.mem_read(ph(0x80410000 + SY['shown']), 52))    # ammo health armor arms photos videos day month hour minute keys look hand
def expected(ammo, health, hand=0, armor=0, arms=0, photos=None, videos=None, clock=None, keys=(), look=None):     # what the HUD must look like; the rest as it is now
    day, month, hour, minute = clock or tuple(clk[i] for i in (2, 1, 3, 4)); photos = r32(0x80410000 + SY['n_photo_calls']) if photos is None else photos
    videos = r32(0x80410000 + SY['n_video']) if videos is None else videos; look = shown_now()[11] if look is None else look; assert look in (0, 1, 2)
    img = bytearray(idx0); o = 0
    x, y, w, h = FIELDS[8]
    for r in range(h): img[(y + r) * HW + x:(y + r) * HW + x + w] = wpn[(hand * h + r) * w:(hand * h + r + 1) * w]
    for x, y, w, h in FIELDS[:8]:
        for r in range(h): img[(y + r) * HW + x:(y + r) * HW + x + w] = bg[o:o + w]; o += w
    def sprite(f, dx, dy, at, w, h):
        x, y = FIELDS[f][:2]
        for r in range(h):
            for c in range(w):
                if gl[at + r * w + c]: img[(y + dy + r) * HW + x + dx + c] = gl[at + r * w + c]
    for f, dy, v, at, w, h in ((0, 0, ammo, 0, 14, 16), (1, 0, health, 0, 14, 16), (4, 0, armor, 0, 14, 16), (2, 0, ammo, 2240, 4, 6), (2, 6, photos, 2240, 4, 6), (6, 0, videos, 2240, 4, 6),
                               (2, 12, day, 2240, 4, 6), (6, 6, '%02d' % month, 2240, 4, 6), (2, 18, hour, 2240, 4, 6), (6, 12, '%02d' % minute, 2240, 4, 6)):
        x = FIELDS[f][2]
        for ch in reversed(str(v)): x -= w; sprite(f, x, dy, at + int(ch) * w * h, w, h)
    sprite(5, arms % 3 * 12, arms // 3 * 10, 2240 + 24 * (arms + 2), 4, 6)
    sprite(3, 0, 0, 2480 + 744 * (15 if health < 10 else (100 - health) * 5 // 101 * 3 + look), 24, 31)
    for k in keys: sprite(7, 0, 10 * k, 2480 + 744 * 16 + 35 * k, 7, 5)
    return bytes(img)
clk = [0] * 7
assert expected(50, 100, photos=0, videos=0, look=0) == idx0, 'the default picture is not what compose() would draw'
idx = expected(50, 100, photos=0, videos=0)               # as drawn at load: only the look is random
W, H, STR = 4000, 3000, 4024
w32(CTXS + 0x54, PIXB); w32(CTXS + 0x58, STR); w32(CTXS + 0x5c, H); w32(CTXS + 0x68, W); w32(CTXS + 0x6c, H); mu.mem_write(ph(CTXS + 0x272), b'\0')
mu.mem_write(ph(PIXB), b'\x55' * (STR * 2 * H))
w32(0x80410000 + SY['state'], 3)
PL = ph(PLANE) + HR0 * 960
for y in range(HH):
    for x in range(HW):
        v = idx[y * HW + x]
        if v: mu.mem_write(PL + y * 960 + 3 * x, bytes([23 + v]) * 3)
mu.reg_write(UC_MIPS_REG_SP, SP)
call(STAMP, **{}) if False else None
mu.reg_write(UC_MIPS_REG_SP, SP); w32(SP + 0x10, S5); w32(SP + 0x2c, FAKE)
for k, v in dict(a0=CTXS, a1=TS, a2=0xa2a2, a3=0xa3a3, ra=0x805e0000, s1=0x100, s2=3).items(): mu.reg_write(getattr(__import__('unicorn.mips_const', fromlist=['x']), 'UC_MIPS_REG_' + k.upper()), v)
try:
    mu.emu_start(STAMP, FAKE, count=400000000)
except Exception as e:
    print('ERR', e, 'pc %x ra %x sp %x' % (mu.reg_read(UC_MIPS_REG_PC), mu.reg_read(UC_MIPS_REG_RA), mu.reg_read(UC_MIPS_REG_SP))); raise
def yuv(v):
    r, g, b = pal[3 * (v - 1)], pal[3 * (v - 1) + 1], pal[3 * (v - 1) + 2]
    return ((66 * r + 129 * g + 25 * b + 128) >> 8) + 16, (((-38 * r - 74 * g + 112 * b + 128) >> 8) + 128) & 255, (((112 * r - 94 * g - 18 * b + 128) >> 8) + 128) & 255
import numpy as np
from PIL import Image
def model(W, H, stride):                                  # HUD over a 0x55 frame, one 2-pixel word at a time
    m = np.full((H, stride * 2), 0x55, np.uint8)
    cover = [hx for hx in range(HW) for _ in range(hx * W // HW, (hx + 1) * W // HW)]     # HUD pixel under output pixel x
    for hy in range(HH):
        row = np.full(stride * 2, 0x55, np.uint8)
        for w in range(W // 2):
            l, r = idx[hy * HW + cover[2 * w]], idx[hy * HW + cover[2 * w + 1]]
            if l or r:
                a, b = yuv(l or r), yuv(r or l); row[4 * w:4 * w + 4] = a[0], a[1], b[0], b[2]
        m[(HR0 + hy) * H // 240:(HR0 + hy + 1) * H // 240] = row
    return m.tobytes()
fb = bytes(mu.mem_read(ph(PIXB), STR * 2 * H))
assert fb == model(W, H, STR), 'photo differs from the model'
assert r32(0x80410000 + SY['n_photo']) == 1
print('BAKE OK')
# negative: HUD wiped from the plane (state still 3, e.g. after a playback preview) -> photo untouched
mu.mem_write(PL, b'\0' * (HH * 960)); mu.mem_write(ph(PIXB), b'\x55' * (STR * 2 * H))
mu.reg_write(UC_MIPS_REG_SP, SP); w32(SP + 0x10, S5); w32(SP + 0x2c, FAKE)
for k, v in dict(a0=CTXS, a1=TS, a2=0xa2a2, a3=0xa3a3, ra=0x805e0000).items(): mu.reg_write(getattr(__import__('unicorn.mips_const', fromlist=['x']), 'UC_MIPS_REG_' + k.upper()), v)
mu.emu_start(STAMP, FAKE, count=400000000)
assert set(mu.mem_read(ph(PIXB), STR * 2 * H)) == {0x55}, 'baked without visible HUD'
print('NO-HUD OK')
Image.fromarray(np.frombuffer(fb, np.uint8).reshape(H, STR * 2)[1900::4, 0:W * 2:8]).save('work/hud/emu_photo_bake.png')
# --- quick-view canvas: canvas_show lays the HUD over the 960x240 YUV422 canvas, then calls the real 0x8014ac1c(canvas)
CV, CVB = 0x80560000, 0x80700000
for i, v in enumerate([0xa0000000 | (CVB & 0x1fffffff), 960, 240, 0, 0, 960, 240]): w32(CV + 4 * i, v)
mu.mem_write(ph(CVB), b'\x55' * (960 * 2 * 240))
for y in range(HH):
    for x in range(HW):
        v = idx[y * HW + x]
        if v: mu.mem_write(PL + y * 960 + 3 * x, bytes([23 + v]) * 3)
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2050))
def callcv(a1):
    shown.clear(); mu.reg_write(UC_MIPS_REG_SP, SP); mu.reg_write(UC_MIPS_REG_A0, a1); mu.reg_write(UC_MIPS_REG_RA, FAKE)
    mu.emu_start(CVH, FAKE, count=400000000)
    assert mu.reg_read(UC_MIPS_REG_V0) == 0x66 and shown == [a1], shown
callcv(CV)
assert bytes(mu.mem_read(ph(CVB), 960 * 2 * 240)) == model(960, 240, 960), 'quick view differs from the model'
mu.mem_write(ph(CVB), b'\x55' * (960 * 2 * 240)); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x1010))       # playback: untouched
callcv(CV); assert set(mu.mem_read(ph(CVB), 960 * 2 * 240)) == {0x55}, 'canvas baked in playback'
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2050)); mu.mem_write(PL, b'\0' * (HH * 960))                   # HUD not on screen: untouched
callcv(CV); assert set(mu.mem_read(ph(CVB), 960 * 2 * 240)) == {0x55}, 'canvas baked without HUD'
print('CANVAS OK')

# --- movie: the patched registration call hands the Scaler movie_post (always enabled) instead of the camera's date function
JAL = lambda f: 0x0c000000 | ((f >> 2) & 0x3ffffff)
assert r32(0x801f3138) == JAL(0x80410000 + SY['movie_reg']) and r32(0x801f313c) == 0x25e68e28
def register(setting):
    mu.reg_write(UC_MIPS_REG_SP, SP); setreg.clear()
    for k, v in dict(a0=0x80777000, a1=setting, a2=0, t7=0x801d0000, v0=SETTER).items(): mu.reg_write(getattr(__import__('unicorn.mips_const', fromlist=['x']), 'UC_MIPS_REG_' + k.upper()), v)
    mu.emu_start(0x801f3138, 0x801f3140, count=100000)
    post = 0x80410000 + SY['movie_post']
    assert setreg == [[0x80777000, 1, post, 0x801f3140, SP]], setreg
    assert r32(0x80410000 + SY['cam_cb']) == 0x801c8e28 and mu.mem_read(ph(0x80410000 + SY['cam_date']), 1)[0] == setting
    return post
FR, MC = 0x01800000, 0x80570000
def frame(w=800, h=592):
    for i, v in enumerate([0xa0000000 | FR, w, h, 0, 0, w, h]): w32(MC + 4 * i, v)
    mu.mem_write(FR, b'\x55' * 947200)
def movie(post):
    mu.reg_write(UC_MIPS_REG_SP, SP); mu.reg_write(UC_MIPS_REG_A0, MC); mu.reg_write(UC_MIPS_REG_RA, FAKE); dated.clear()
    mu.emu_start(post, FAKE, count=50000000)
    return bytes(mu.mem_read(FR, 947200))
blank = b'\x55' * 947200
def movie_look():                                         # of the frame just stamped, as bake_face() in payload/hud.c picks it
    k = (r32(0x80410000 + SY['n_movie']) - 1) // 30
    return (0, 1, 0, 2)[((k * 1103515245 + 12345) & 0xffffffff) >> 16 & 3]
def movie_model():                                        # the movie has its own glances: the face of the picture is replaced
    global idx
    was, health = idx, shown_now()[1]
    if health >= 10:
        im = bytearray(idx); x, y, w, h = FIELDS[3]; o = sum(f[2] * f[3] for f in FIELDS[:3]); at = 2480 + 744 * ((100 - health) * 5 // 101 * 3 + movie_look())
        for r in range(h): im[(y + r) * HW + x:(y + r) * HW + x + w] = bytes(gl[at + r * w + c] or bg[o + r * w + c] for c in range(w))
        idx = bytes(im)
    out = model(800, 592, 800); idx = was
    return out
post = register(0); mu.mem_write(PL, b'\0' * (HH * 960)); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2061))   # plane wiped by the recording screen: still stamped
frame(); out = movie(post); assert out == movie_model(), 'movie frame differs from the model'; assert dated == []
assert r32(0x80410000 + SY['movie_ready']) == 1
Image.fromarray(np.frombuffer(out, np.uint8).reshape(592, 1600)[:, 0::2]).save('work/hud/emu_movie_luma.png')
frame(640, 480); assert movie(post) == blank, 'unverified movie size must be left alone'
w32(0x80410000 + SY['state'], 1); frame(); assert movie(post) == blank and dated == [], 'HUD switched off: no stamp'
post = register(1); frame(); assert movie(post) == blank and dated == [MC], 'date setting on, HUD off: only the camera date'
w32(0x80410000 + SY['state'], 4); frame(); assert movie(post) == movie_model() and dated == [MC], 'date setting on, HUD on (a DISP press is being handled): both'
w32(0x80410000 + SY['state'], 3)
assert r32(0x80410000 + SY['n_movie']) == 2 and r32(0x80410000 + SY['n_movie_calls']) == 5
files.pop('I:\\HUDLOG.TXT', None); call(CAVE); assert 'I:\\HUDLOG.TXT' not in files, 'card write while recording'
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010)); call(CAVE); line = files['I:\\HUDLOG.TXT']; print(line.decode().rstrip()); assert len(line) == 261 and b'movie 2/5 800x592' in line and b'skip state 2 ptr 0 frame 1 a1800000' in line, line
seen = set(); w32(0x80410000 + SY['state'], 3)
for n in range(0, 360, 30):
    w32(0x80410000 + SY['n_movie'], n); frame(); assert movie(post) == movie_model(), 'glance at frame %d' % n; seen.add(movie_look())
assert seen == {0, 1, 2}, seen
w32(0x80410000 + SY['n_movie'], 2); w32(0x80410000 + SY['state'], 2)
print('MOVIE OK')

# --- live values: ammo = shots left, health = battery; redrawn in idle live view only, then used by the screen and the movie
picture = lambda: bytes(mu.mem_read(ph(0x80410000 + SY['hud_idx']), HW * HH))
def ticks(n):
    for _ in range(n):
        mu.reg_write(UC_MIPS_REG_SP, SP); mu.reg_write(UC_MIPS_REG_A0, 0x600); mu.reg_write(UC_MIPS_REG_A1, 0); mu.reg_write(UC_MIPS_REG_RA, FAKE)
        mu.emu_start(0x80410000 + SY['tick'], FAKE, count=50000000)
mu.mem_write(PL, bytes(23 + v if v else 0 for v in idx0 for _ in range(3)))
w32(SHOTS, 7); adc(0xd7); w32(0x80410000 + SY['state'], 3)     # the DISP presses above switched the HUD off
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2061)); ticks(20); assert picture() == idx, 'redrawn while recording'
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010)); was = idx; ticks(18); assert picture() == was, 'redrawn right after a take'
assert r32(0x80410000 + SY['n_video']) == 1
ticks(1200)     # 0xd7 = the camera's own icon drops to 2/3
idx = expected(7, 66); assert idx != was and picture() == idx, 'live values not drawn'
plane = bytes(mu.mem_read(PL, HH * 960))
for x, y, w, h in FIELDS:
    for r in range(y, y + h):
        for c in range(x, x + w): assert plane[r * 960 + 3 * c] == (23 + idx[r * HW + c] if idx[r * HW + c] else 0), 'screen field not repainted'
frame(); assert movie(post) == movie_model(), 'movie table not rebuilt for the new values'
# the face on the screen glances while recording, leaves a camera widget (colour 3) alone and goes back to the picture's face afterwards
def screen_is(look):
    x, y, w, h = FIELDS[3]; im = expected(7, 66, look=look); p = bytes(mu.mem_read(PL, HH * 960))
    return all(p[r * 960 + 3 * c:r * 960 + 3 * c + 3] == (b'\3' * 3 if (r, c) == WIDGET else bytes([23 + im[r * HW + c]]) * 3) for r in range(y, y + h) for c in range(x, x + w))
WIDGET = (FIELDS[3][1] + 9, FIELDS[3][0] + 9); at = PL + WIDGET[0] * 960 + 3 * WIDGET[1]; keep = bytes(mu.mem_read(at, 3)), r32(0x80410000 + SY['n_movie'])
mu.mem_write(at, b'\3' * 3); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2061)); seen = set()
for n in range(1, 361, 30): w32(0x80410000 + SY['n_movie'], n); ticks(4); assert screen_is(movie_look()), 'screen face at frame %d' % n; seen.add(movie_look())
assert seen == {0, 1, 2} and picture() == idx, seen
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010)); ticks(4); assert screen_is(shown_now()[11]), 'screen face after a take'
mu.mem_write(at, keep[0]); w32(0x80410000 + SY['n_movie'], keep[1]); ticks(20); print('GLANCE OK')
w32(SHOTS, 5000)
for v, n, want in ((0xd8, 1200, 66), (0xd2, 1200, 33), (0, 50, 33), (0xcd, 1200, 10), (0xc2, 1200, 0), (0xb0, 100, 0)):   # noise is not shown, no sample changes nothing
    adc(v); ticks(n); assert picture() == expected(999, want), 'battery adc %x' % v
adc(0xff); ticks(1200); full = [h for h in range(96, 101) if picture() == expected(999, h)]; assert full, 'a full battery'   # a rise stops up to 4 % short, by design
for m, shots, shown_ammo in ((4, 1930, 32), (7, 59, 0), (4, 100000, 999), (0, 590, 590)):   # movie: the counter is seconds -> minutes
    mu.mem_write(ph(0x8082c410), bytes([m])); w32(SHOTS, shots); ticks(20); assert picture() == expected(shown_ammo, full[0], arms={4: 2, 7: 3, 0: 0}[m]), 'mode %d' % m
save = lambda im, name: Image.fromarray(np.frombuffer(bytes(c for v in im for c in (pal[3 * v - 3:3 * v] if v else b'\xff\x00\xff')), np.uint8).reshape(HH, HW, 3)).resize((HW * 3, HH * 3), 0).save('work/hud/emu_%s.png' % name)
print('VALUES OK')
# --- armor = light, arms = mode, keys = macro / flash / timer, date and time, dead face
SET = 0x8082bf8c; w32(0x8082cbb8, SET); runs_max = 0
def setup(bv, mode, setting, clock): lim = min(max(bv, 65), 266); w32(0x8009d720, lim); mu.mem_write(ph(0x8009d71e), struct.pack('<h', bv - lim)); mu.mem_write(ph(0x8082c410), bytes([mode])); mu.mem_write(ph(SET + 14), struct.pack('<H', setting)); clk[:] = clock; ticks(20)
for bv, armor, mode, arms, setting, keys, clock in (
        (65, 32, 0, 0, 0x0000, (), (2026, 12, 27, 22, 5, 9, 0)), (300, 100, 1, 1, 0x8001, (1,), (2027, 1, 3, 0, 0, 0, 5)), (-40, 0, 1, 1, 0x1000, (0,), (2027, 1, 3, 9, 59, 0, 5)),
        (160, 80, 4, 2, 0x0100, (2,), (2027, 10, 31, 23, 59, 0, 5)), (163, 80, 7, 3, 0x1202, (0, 1, 2), (2027, 10, 31, 23, 59, 0, 5)), (166, 83, 13, 4, 0x2030, (0,), (2027, 10, 31, 23, 59, 0, 5))):
    setup(bv, mode, setting, clock); movie_mode = mode in (4, 7)
    idx = expected(590 // 60 if movie_mode else 590, full[0], 0, armor, arms, None, None, (clock[2], clock[1], clock[3], clock[4]), keys)
    assert picture() == idx, ('fields', bv, mode, hex(setting), shown_now())
    frame(); assert movie(post) == movie_model(), 'movie table not rebuilt'
    if setting == 0x1202: save(idx, 'values')
looks = set()
for _ in range(60): ticks(10); looks.add(shown_now()[11])
assert looks == {0, 1, 2}, looks
w32(0x80410000 + SY['n_photo_calls'], 888); w32(0x80410000 + SY['n_video'], 888); w32(SHOTS, 888); setup(176, 13, 0x1202, (2028, 8, 28, 18, 28, 8, 1))    # the busiest picture still fits the movie table
runs_max = struct.unpack('<85H', mu.mem_read(ph(0x80410000 + SY['mrow']), 170))[84]; print('movie runs', runs_max, 'of 11000'); assert r32(0x80410000 + SY['movie_ready']) == 1 and runs_max < 10900
adc(0xc5); ticks(1200); h = shown_now()[1]; assert 0 < h < 10; idx = expected(888, h, 0, 88, 4, keys=(0, 1, 2)); assert picture() == idx, 'dead face'; save(idx, 'dead')
adc(0xff); ticks(1200); full = [shown_now()[1]]; w32(SHOTS, 590); setup(0, 0, 0, [0] * 7); assert picture() == expected(590, full[0]), 'back'
print('FIELDS OK')
mu.mem_write(ph(0x80410000 + SY['hand']), b'\1'); ticks(20)
idx = expected(590, full[0], 1); assert idx != expected(590, full[0]) and picture() == idx, 'empty hand not drawn'
assert r32(0x80410000 + SY['movie_ready']) == 1; frame(); assert movie(post) == movie_model(), 'movie with the empty hand'
print('HAND OK')
LOW = 0x00c00000                                            # a frame below 16 MB: stamped when it is a heap block, whoever allocated it
for magic, owner, tag, want in ((0xafafafaf, 0x802484a0, 0x114, movie_model), (0xafafafaf, 0x800e3628, 0xf17, movie_model), (0, 0, 0, lambda: blank)):
    for i, v in enumerate([magic, owner, tag]): w32(LOW - 32 + 4 * i, v)
    FR = LOW; frame(); assert movie(post) == want(), 'low buffer, tag %x' % tag
print('LOW BUFFER OK')
