"""Emulator test for disp14: cave bootstrap + HUD.BIN payload. usage: test_disp14.py <D123.elf.cave> <HUD.BIN> <HUD.BIN.elf>"""
import random, struct, sys
from unicorn import *
from unicorn.mips_const import *
blob, hud, elf = [open(p, 'rb').read() for p in sys.argv[1:4]]
CAVE, ORIG, MAIN, FAKE = 0x805d4b7c, 0x805d4b68, 0x805d44a0, 0x805d9990
MALLOC, OPEN, READ, CLOSE, SETPAL, SLEEP = 0x80013c54, 0x80165120, 0x80047b44, 0x801652b8, 0x801b228c, 0x8006ee5c
def syms(d):
    shoff, = struct.unpack_from('<I', d, 0x20); es, n = struct.unpack_from('<HH', d, 0x2e)
    secs = [struct.unpack_from('<10I', d, shoff + i * es) for i in range(n)]; r = {}
    for s in secs:
        if s[1] == 2:
            st = secs[s[6]]
            for i in range(s[5] // 16):
                nm, v, *_ = struct.unpack_from('<IIIBBH', d, s[4] + 16 * i); o = st[4] + nm; r[d[o:d.index(b'\0', o)].decode()] = v
    return r
SY = syms(elf)
PLANE, CTX = 0x80af48c0, 0x8090bb80
meta = [list(map(int, l.split())) for l in open('work/hud/hud_meta.txt').read().splitlines()]
HR0, (wx, wy, ww, wh) = meta[0][2], meta[-1]
weapon = open('work/hud/hud_weapon.bin', 'rb').read()
LOOK = {bytes(23 + v if v else 0 for v in weapon[i * ww * wh:(i + 1) * ww * wh] for _ in range(3)): name for i, name in enumerate(('gun', 'hand'))}
seen = []                                                    # weapon on screen after each press of the last run()
SHOWB, BATT, TIME, COUNT = 0x805dcb74, 0x451, 0x29a, 0x41d     # stock show/hide of a screen block; blocks: battery icon, movie time, photo count
DRAW = {0x80607a58: BATT, 0x805e6ae4: TIME, 0x805f4674: COUNT}   # the stock functions that draw them
on, calls, hist = {}, [], []                                 # block -> shown now; every SHOWB call (id, on, x, y, sp); shown battery and count after each press
JUNK = random.Random(1).randbytes(0x20000)                    # what the heap block holds before the file is read
def run(start_cur, n=8, card=True, rec_at=None, shoot=0, hud=hud, mem=True):
    mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN); mu.mem_map(0, 0x4000000)
    ph = lambda a: a & 0x1fffffff
    w32 = lambda a, v: mu.mem_write(ph(a), struct.pack('<I', v)); r32 = lambda a: struct.unpack('<I', mu.mem_read(ph(a), 4))[0]
    mu.mem_write(ph(CAVE), blob); w32(MAIN, 0x27bdffd0); w32(MAIN + 4, 0x24026c00); w32(MAIN + 8, 0x08000000 | ((CAVE >> 2) & 0x3ffffff))   # stand-in for the stock handler head: addiu sp,-0x30 / addiu v0,0x6c00 / -> cave
    w32(0x8007d8ec, CTX); w32(CTX, PLANE); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010))
    cur = [start_cur]; pal = {}; log = []; BUFP = 0x80400010; base = [0]
    def setpix(): mu.mem_write(ph(PLANE) + 18 * 960 + 60, bytes([3 if cur[0] else 0]))
    setpix()
    def hk_orig(uc, a, s, u):
        cur[0] ^= 1; setpix()
        st = r32(base[0] + SY['state']) if base[0] else 0
        if st == 4: uc.reg_write(UC_MIPS_REG_SP, uc.reg_read(UC_MIPS_REG_SP) + 0x30); uc.reg_write(UC_MIPS_REG_PC, stk.pop())
        else:                                                    # stock epilogue: lw ra,0x2c(sp); addiu sp,0x30; jr ra
            sp = uc.reg_read(UC_MIPS_REG_SP); ra = r32(sp + 0x2c); uc.reg_write(UC_MIPS_REG_RA, ra); uc.reg_write(UC_MIPS_REG_SP, sp + 0x30); uc.reg_write(UC_MIPS_REG_PC, ra)
    def ret(uc, v):
        uc.reg_write(UC_MIPS_REG_V0, v); uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    def hk_api(uc, a, s, u):
        R = lambda r: uc.reg_read(r)
        if a == MALLOC: log.append('malloc %x' % R(UC_MIPS_REG_A1)); mu.mem_write(ph(BUFP) & ~0xffff | 0x10000, JUNK); ret(uc, BUFP if mem else 0)
        elif a == OPEN: log.append('open ' + bytes(mu.mem_read(ph(R(UC_MIPS_REG_A0)), 13)).split(b'\0')[0].decode()); ret(uc, 0x1234 if card else 0)
        elif a == READ:
            b = R(UC_MIPS_REG_A1); assert b % 0x10000 == 0, hex(b); mu.mem_write(ph(b), hud); mu.mem_write(ph(R(UC_MIPS_REG_A3)), struct.pack('<I', len(hud))); base[0] = b; ret(uc, 0 if hud else 9)
        elif a == CLOSE: assert R(UC_MIPS_REG_A0) == 0x1234; log.append('close'); ret(uc, 1)
        elif a == SLEEP: log.append('sleep'); ret(uc, 0)
        elif a in (0x8020c5e4, 0x80165654, 0x8007e5e8): ret(uc, 0)      # sprintf/write of the STAMP.TXT log: not under test here
        elif a == SETPAL: pal[R(UC_MIPS_REG_A0)] = 1; ret(uc, 0)
    stk = []
    mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, u: stk.append(uc.reg_read(UC_MIPS_REG_RA)), begin=MAIN, end=MAIN)
    mu.hook_add(UC_HOOK_CODE, hk_orig, begin=ORIG, end=ORIG)
    for f in (MALLOC, OPEN, READ, CLOSE, SETPAL, SLEEP, 0x8020c5e4, 0x80165654, 0x8007e5e8): mu.hook_add(UC_HOOK_CODE, hk_api, begin=f, end=f)
    w32(SHOWB, 0x27bdffd8); w32(SHOWB + 4, 0xafb3001c)        # start of the stock show/hide function, the rest is hk_show
    def hk_show(uc, a, s, u):
        R = lambda r: uc.reg_read(r); sp = R(UC_MIPS_REG_SP); assert r32(sp + 0x1c) == R(UC_MIPS_REG_S3)
        calls.append([R(r) for r in (UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3)] + [sp + 0x28]); on[calls[-1][0]] = calls[-1][1]
        uc.reg_write(UC_MIPS_REG_SP, sp + 0x28); ret(uc, 0)
    mu.hook_add(UC_HOOK_CODE, hk_show, begin=SHOWB + 8, end=SHOWB + 8)
    def hk_draw(uc, a, s, u):                                # a draw function: show its block (a1 = the on argument stays), as a tail call
        assert uc.reg_read(UC_MIPS_REG_A0) == 1 and (a == 0x80607a58 or uc.reg_read(UC_MIPS_REG_A2) == 590)
        uc.reg_write(UC_MIPS_REG_A0, DRAW[a]); uc.reg_write(UC_MIPS_REG_A1, 1); uc.reg_write(UC_MIPS_REG_PC, SHOWB)
    for f in DRAW: mu.hook_add(UC_HOOK_CODE, hk_draw, begin=f, end=f)
    w32(0x8082c19c, 590); mu.mem_write(ph(0x8082c410), bytes([shoot]))
    out = []; seen.clear(); on.clear(); on.update({b: 1 for b in DRAW.values()}); hist.clear()
    for i in range(n):
        if i == rec_at: mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2061))
        mu.reg_write(UC_MIPS_REG_SP, 0x80300000); w32(0x80300000 + 0x2c, FAKE); mu.reg_write(UC_MIPS_REG_S1, 0x100); mu.reg_write(UC_MIPS_REG_S2, 3); mu.reg_write(UC_MIPS_REG_RA, FAKE)
        mu.emu_start(CAVE, FAKE, count=30000000)
        if 0: print(' press',i,'pc %x'%mu.reg_read(UC_MIPS_REG_PC),'ra %x'%mu.reg_read(UC_MIPS_REG_RA),'state',r32(base[0]+SY['state']) if base[0] else None,'cur',cur[0])
        nz = sum(1 for b in mu.mem_read(ph(PLANE) + 156 * 960, 84 * 960) if b)
        out.append(('C' if cur[0] else 'S') + ('+HUD' if nz > 10000 else ''))
        if nz and 'HUD' not in out[-1]: out[-1] += '?%d' % nz
        hist.append((on[BATT], on[TIME if shoot == 4 else COUNT]))
        seen.append(LOOK.get(b''.join(bytes(mu.mem_read(ph(PLANE) + (HR0 + wy + j) * 960 + 3 * wx, 3 * ww)) for j in range(wh))))
    return out, log, sorted(pal), mu, ph, PLANE
for cur in (0, 1):
    o, log, pal, mu, ph, PL = run(cur); print('start', 'CS'[cur], o, log, 'pal', pal[:2], '..', pal[-1:], len(pal))
    assert all(x in ('S', 'C', 'S+HUD') for x in o) and any(x == 'S+HUD' for x in o), o
    assert all(('+HUD' not in x) or x.startswith('S') for x in o)
    assert hist == [(1, 1), (1, 1), (0, 0), (0, 0)] * 2, hist # the stock battery icon and photo count are hidden with the HUD and come back without it
    assert seen == [None, None, 'gun', 'hand'] * 2, seen      # DISP: two stock screens, pistol, empty hand (no pistol pixels left)
run(0, shoot=4); assert hist == [(1, 1), (1, 1), (0, 0), (0, 0)] * 2, hist    # movie mode: battery and time
o, *_ = run(0, 4, rec_at=3); print('recording', o, seen); assert seen == [None, None, 'gun', None], 'while recording DISP only hides'
assert hist[-1] == (1, 0), hist                               # the battery is back, a photo count is not drawn into the recording screen
stock = ['C', 'S'] * 3
o, log, *_ = run(0, 6, card=False); print('no card', o); assert o == stock and log == ['open I:\\HUD.BIN'] * 6, log        # no memory taken, tried again on every press
o, log, *_ = run(0, 6, mem=False); assert o == stock and log == ['open I:\\HUD.BIN', 'malloc 30000', 'close'] * 6, log      # no memory: the file is closed
bad = bytearray(hud); bad[5000] ^= 1
for f in (b'', hud[:4096], hud[:30824], hud[:-4], hud[:32768] + bytes(len(hud) - 32768), hud[:32768] + hud[36864:40960] + hud[32768:36864] + hud[40960:], bytes(bad)):   # empty, cut, zeroed tail, two clusters swapped, one bit
    o, log, *_ = run(0, 6, hud=f); assert o == stock and log == ['open I:\\HUD.BIN', 'malloc 30000', 'close'], (len(f), o, log)   # not run, not loaded again
print('BAD FILE OK')
from PIL import Image
o, log, pal, mu, ph, PL = run(0, 3)
im = Image.new('P', (960, 240)); raw = bytes(mu.mem_read(ph(PL), 960 * 240)); im.putdata(raw)
pb = [0] * 768
for k in range(256): pb[3 * k:3 * k + 3] = (k * 4 % 256,) * 3
im.putpalette(pb); im.save('work/hud/emu_plane.png'); print('OK')

# --- tick hook (payload_main patched MAIN): re-paints the HUD after the camera wiped it
o, log, pal, mu, ph, PL = run(0, 3); assert o[-1] == 'S+HUD', o
w32 = lambda a, v: mu.mem_write(ph(a), struct.pack('<I', v)); r32 = lambda a: struct.unpack('<I', mu.mem_read(ph(a), 4))[0]
assert r32(MAIN) >> 26 == 2, hex(r32(MAIN))                       # j tick_tramp installed
mu.hook_add(UC_HOOK_CODE, lambda uc, a, s, u: uc.reg_write(UC_MIPS_REG_PC, FAKE), begin=MAIN + 8, end=MAIN + 8)   # tick test: stock handler "returns" at FAKE (hook, not a memory write: unicorn keeps the translated block)
def show(mode, id):                                              # a stock redraw of a block in that camera mode: what reaches the stock function
    mu.mem_write(ph(0x8082c408), struct.pack('<H', mode))
    for r, v in ((UC_MIPS_REG_SP, 0x80300000), (UC_MIPS_REG_A0, id), (UC_MIPS_REG_A1, 1), (UC_MIPS_REG_A2, 178), (UC_MIPS_REG_A3, 4), (UC_MIPS_REG_RA, FAKE)): mu.reg_write(r, v)
    mu.emu_start(SHOWB, FAKE, count=1000); c = calls[-1]; assert [c[0]] + c[2:] == [id, 178, 4, 0x80300000] and mu.reg_read(UC_MIPS_REG_SP) == 0x80300000, c
    return c[1]
got = {m: [show(m, b) for b in (BATT, TIME, COUNT, 0x3eb)] for m in (0x2010, 0x2060, 0x2061, 0x1010)}   # live view, shot, recording, playback; 0x3eb = some other block
assert got == {0x2010: [0, 0, 0, 1], 0x2060: [0, 1, 0, 1], 0x2061: [0, 1, 0, 1], 0x1010: [1, 1, 1, 1]}, got
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010))
def nzhud(): return sum(1 for b in mu.mem_read(ph(PL) + 156 * 960, 84 * 960) if b)
def ticks(n, m0=0x600):
    for _ in range(n):
        mu.reg_write(UC_MIPS_REG_SP, 0x80300000); mu.reg_write(UC_MIPS_REG_A0, m0); mu.reg_write(UC_MIPS_REG_A1, 0x81); mu.reg_write(UC_MIPS_REG_RA, 0x805e1234); mu.reg_write(UC_MIPS_REG_V0, 0)
        mu.emu_start(MAIN, FAKE, count=30000000)
        assert mu.reg_read(UC_MIPS_REG_SP) == 0x80300000 - 0x30 and mu.reg_read(UC_MIPS_REG_RA) == 0x805e1234 and mu.reg_read(UC_MIPS_REG_V0) == 0x6c00 and mu.reg_read(UC_MIPS_REG_A0) == m0 and mu.reg_read(UC_MIPS_REG_A1) == 0x81
wipe = lambda: mu.mem_write(ph(PL) + 156 * 960, b'\0' * (84 * 960))
ticks(40); assert nzhud() > 10000, 'visible HUD must stay'
mu.mem_write(ph(0x8082c410), b'\4'); ticks(4); assert show(0x2061, TIME) == 1; ticks(4); assert on[TIME] == 1    # recording: the camera's time is left alone
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010)); n = len(calls); ticks(2); assert on[TIME] == on[BATT] == 0 and len(calls) == n + 2, on   # back in live view: hidden again ...
ticks(40); assert len(calls) == n + 2, 'blocks redrawn on every tick'                        # ... once
wipe(); ticks(2); assert nzhud() == 0, 'repainted too early'
ticks(4); assert nzhud() > 10000, 'not repainted after ~0.4 s'
wipe(); mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x4010)); ticks(60); assert nzhud() == 0, 'repainted outside live view'
mu.mem_write(ph(0x8082c408), struct.pack('<H', 0x2010)); mu.mem_write(ph(PL) + 18 * 960 + 60, b'\3'); ticks(60); assert nzhud() == 0, 'repainted over complex screen'
mu.mem_write(ph(PL) + 18 * 960 + 60, b'\0'); ticks(60, 0x2a00); assert nzhud() == 0, 'wrong timer message'
ticks(6); assert nzhud() > 10000
# partial damage: a transparent hole (camera erased its bar) is refilled, a foreign opaque pixel (bar still up) is kept
full = bytes(mu.mem_read(ph(PL) + 156 * 960, 84 * 960)); hole = [i for i in range(60 * 960, 70 * 960) if full[i]][:2000]
dmg = bytearray(full)
for i in hole[:1500]: dmg[i] = 0
for i in hole[1500:]: dmg[i] = 5
mu.mem_write(ph(PL) + 156 * 960, bytes(dmg)); ticks(2)
got = bytes(mu.mem_read(ph(PL) + 156 * 960, 84 * 960))
assert all(got[i] == full[i] for i in hole[:1500]), 'transparent hole not restored'
assert all(got[i] == 5 for i in hole[1500:]), 'foreign pixel overwritten'
print('TICK OK')

# --- right after a shot or a take the card is busy and the last movie frames may still be in work: no log, no new picture
base = 0x80410000; HK = r32(0x805d4c84); mode = lambda m: mu.mem_write(ph(0x8082c408), struct.pack('<H', m)); shots = base + SY['n_photo_calls']
def call(entry):
    for r, v in ((UC_MIPS_REG_SP, 0x80300000), (UC_MIPS_REG_A0, 0x100), (UC_MIPS_REG_A1, 3), (UC_MIPS_REG_A2, 0x80300000), (UC_MIPS_REG_RA, FAKE)): mu.reg_write(r, v)
    mu.emu_start(entry, FAKE, count=30000000)
def logs(m):                                                     # does a DISP press in mode m write the log?
    mode(m); w32(shots, r32(shots) + 1); w32(base + SY['state'], 0); log.clear(); call(HK); return log == ['open I:\\HUDLOG.TXT', 'close']
got = {m: logs(m) for m in (0x2010, 0x1010, 0x2050, 0x2060, 0x2061)}; assert got == {0x2010: True, 0x1010: True, 0x2050: False, 0x2060: False, 0x2061: False}, got
photos = lambda: r32(base + SY['shown'] + 16)
mode(0x2061); ticks(2); mode(0x2010); ticks(2); assert not logs(0x2010), 'log written while the take is being saved'
old = photos(); w32(base + SY['state'], 3); call(base + SY['hud_post']); assert photos() == old != r32(shots), 'movie table rebuilt right after a take'
def disp(hand):                                                  # DISP with the HUD up -> (state, hand); a complex screen is up, so no inner stock toggle
    w32(base + SY['state'], 3); w32(base + SY['hand'], hand); mu.mem_write(ph(PL) + 18 * 960 + 60, b'\3'); call(HK); mu.mem_write(ph(PL) + 18 * 960 + 60, b'\0'); return r32(base + SY['state']), r32(base + SY['hand'])
assert [disp(0), disp(1)] == [(3, 0), (3, 1)], 'HUD changed or gone right after a take'
ticks(24); assert [disp(0), disp(1)] == [(3, 1), (1, 1)]; w32(base + SY['hand'], 0); w32(base + SY['state'], 3); call(base + SY['hud_post']); assert photos() == r32(shots) and logs(0x2010)
print('BUSY OK')
