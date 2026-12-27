"""Unicorn MIPS harness for the ST50 Doom payload. Usage: python -I -X utf8 payload/emu/emu.py <payload.bin> <payload.elf> [frames] [outdir]
Stubs the firmware API (addresses from payload/fw.h), runs payload_main, then feeds 0x2a00 ticks through the patched hook."""
import sys, struct, os, time
from unicorn import *
from unicorn.mips_const import *
from PIL import Image

binp, elfp = sys.argv[1], sys.argv[2]
FRAMES = int(sys.argv[3]) if len(sys.argv) > 3 else 32
OUT = sys.argv[4] if len(sys.argv) > 4 else 'work/emu_out'
os.makedirs(OUT, exist_ok=True)
CARD = 'work/emu_card'; WAD = 'work/wad/DOOM.WAD'
KS = 0x80000000

# ---- symbols from ELF ----
def load_syms(p):
    d = open(p, 'rb').read()
    shoff, = struct.unpack_from('<I', d, 0x20); shentsize, shnum = struct.unpack_from('<HH', d, 0x2e)
    secs = [struct.unpack_from('<IIIIIIIIII', d, shoff + i * shentsize) for i in range(shnum)]
    syms = []
    for s in secs:
        if s[1] == 2:  # SYMTAB
            strt = secs[s[6]]; so = strt[4]
            for i in range(s[5] // 16):
                n, v, sz, info, oth, sh = struct.unpack_from('<IIIBBH', d, s[4] + i * 16)
                if (info & 0xf) in (1, 2) and sh != 0 and v:
                    e = d.index(b'\0', so + n); syms.append((v, sz, d[so + n:e].decode()))
    syms.sort(); return syms
syms = load_syms(elfp)
import bisect
symaddrs = [s[0] for s in syms]
BASE = 0x80200000
def sym(pc):
    a = pc - BASE
    i = bisect.bisect_right(symaddrs, a) - 1
    return f'{syms[i][2]}+{a - syms[i][0]:#x}' if i >= 0 else '?'

mu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32 | UC_MODE_LITTLE_ENDIAN)
RAM = 64 << 20
mu.mem_map(0, RAM)
def P(a): return a & 0x1fffffff
def rd(a, n): return bytes(mu.mem_read(P(a), n))
def wr(a, b): mu.mem_write(P(a), bytes(b))
def r32(a): return struct.unpack('<I', rd(a, 4))[0]
def w32(a, v): wr(a, struct.pack('<I', v & 0xffffffff))
def cstr(a):
    s = b''
    while True:
        c = rd(a, 1)
        if c == b'\0': return s.decode('latin1')
        s += c; a += 1

img = open(binp, 'rb').read()
wr(BASE, img)
assert BASE % 0x10000 == 0
# ---- fake firmware state ----
SURF = 0x80af48c0; CTX = 0x80300000
w32(0x8007d8ec, CTX); w32(CTX, SURF); w32(CTX + 4, 0x00f003c0); w32(CTX + 8, 8)
PATCH = 0x806459a0; CAVE = 0x802e86e4
w32(PATCH, 0x08000000 | ((CAVE >> 2) & 0x3ffffff))   # original: j cave
# for the black box: 45 firmware threads (7 free), two memory pools of one used and one free block, 5 messages waiting, battery sample
OFF = 0x8000e070; THREADS = 0x81f90000; HALTED = 0x80000200
w32(OFF, 0x3c05b002); w32(OFF + 4, 0x27bdffe0); w32(OFF + 8, 0x03e00008); w32(OFF + 12, 0x27bd0020)      # App_PowerOff: its first two words, then jr $ra / addiu $sp, 0x20
w32(0x8007674c + 0xdc4, THREADS); w32(0x8007674c + 0x11b4, 45)
for i in range(45): w32(THREADS + i * 0x1104 + 0x34, 1 if i < 7 else 5)
for i, free in enumerate((0x1230, 0x45670)):
    p = 0x81fd0000 + i * 0x8000; w32(0x800a9b88 + 4 * i, p); w32(p + 0x4c, p + 0x100)
    w32(p + 0x100 + 4, 0x40); w32(p + 0x140 + 4, free | 1); w32(p + 0x140 + free + 4, 0)
w32(0x800abdcc + 0x10, 5); w32(0x8081d606 & ~3, 0xea << 16); w32(0x800754c4, HALTED)
w32(0x800e776c, 0x00c0f809); w32(0x800e796c, 0x03c0f809)      # the two calls that post the sound position
heap = [0x81000000]
vtime = [1000]
files = {}; nfile = [1]
pal = {}
texts = []
def hostpath(p):
    n = p.replace('/', '\\')
    if n.upper().startswith('I:\\'): n = n[3:]
    if n.upper() == 'DOOM.WAD': return WAD
    return os.path.join(CARD, n)
def ret(v): mu.reg_write(UC_MIPS_REG_V0, v & 0xffffffff)
A = [UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2, UC_MIPS_REG_A3]
def arg(i): return mu.reg_read(A[i])
def st(i): return r32(mu.reg_read(UC_MIPS_REG_SP) + 16 + 4 * (i - 4))
def clamp(v): return max(0, min(255, v))
def stub_open():
    p = cstr(arg(0)); m = arg(1); hp = hostpath(p)
    try:
        if m == 0: f = open(hp, 'rb')
        elif m == 9: f = open(hp, 'wb')
        else: f = open(hp, 'r+b')
    except OSError: ret(0); return
    h = 0x90000000 + nfile[0] * 16; nfile[0] += 1; files[h] = f; ret(h)
def stub_read():
    f = files[arg(0)]; d = f.read(arg(2)); wr(arg(1), d)
    if arg(3): w32(arg(3), len(d))
    ret(0 if d else 9)
def stub_write():
    files[arg(0)].write(rd(arg(1), arg(2))); ret(1)
def stub_close(): files.pop(arg(0)).close(); ret(0)
def stub_size():
    try: ret(os.path.getsize(hostpath(cstr(arg(0)))))
    except OSError: ret(0)
def stub_seek(): files[arg(0)].seek(arg(1)); ret(0)
def stub_malloc():
    sz = arg(1); a = (heap[0] + 63) & ~63; heap[0] = a + sz; assert heap[0] < 0x83e00000; ret(a)
def stub_free(): pass
def stub_ticks(): ret(vtime[0])
def stub_sleep(): vtime[0] += arg(0)
def stub_text():
    texts.append((arg(0), arg(1), cstr(arg(3)))); print('TEXT', texts[-1])
def stub_pal():
    i, y, cb, cr, a = arg(0), arg(1), arg(2), arg(3), st(4)
    c = y - 16; d = cb - 128; e = cr - 128
    pal[i] = (clamp((298 * c + 409 * e + 128) >> 8), clamp((298 * c - 100 * d - 208 * e + 128) >> 8), clamp((298 * c + 516 * d + 128) >> 8))
    ret(0)
WENT = 0x81f00000
def stub_wavent(): ret(WENT + arg(0) * 28)
NSND = [0]; SND_END = [0]; LATE = 400; REFUSED = [0]   # the player thread ends LATE ms after its sound should have: later than snd.c expects
TCB = 0x81f80000
def stub_thread():                      # firmware thread create: only the WAV player thread is started
    if arg(1) != 0x80167108: LOGTHREAD.append(arg(1)); return    # the black box writes its log
    assert vtime[0] >= SND_END[0], 'a second player thread: the camera runs out of threads and switches off'
    w32(TCB + 0x2c, arg(0)); w32(TCB + 0x34, 4)
    e = WENT + arg(2) * 28
    ptr, n = r32(e), r32(e + 4); f = rd(e + 8, 18); rate = struct.unpack_from('<I', f, 4)[0]
    import wave
    NSND[0] += 1; SND_END[0] = vtime[0] + n * 500 // rate + LATE
    w = wave.open(os.path.join(OUT, 'snd_%03d.wav' % NSND[0]), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(rd(ptr, n)); w.close()
    print('PLAYWAV idx', arg(2), 'bytes', n, 'rate', rate, 'flag byte', rd(e + 0x1a, 1)[0]); ret(TCB)
LOGTHREAD = []
STUBS = {0x80074ee8: lambda: ret(0xff00), 0x801b2d1c: stub_wavent, 0x8006db9c: stub_thread, 0x80165120: stub_open, 0x80047b44: stub_read, 0x80165654: stub_write, 0x801652b8: stub_close, 0x8018faf4: stub_size,
         0x80055adc: stub_seek, 0x80013c54: stub_malloc, 0x800133fc: stub_free, 0x8006a9a4: stub_ticks, 0x8006ee5c: stub_sleep,
         0x805d872c: stub_text, 0x801b228c: stub_pal}
MAGIC = 0x80000100
CAVE_HIT = [0]
def code_hook(uc, addr, size, ud):
    if addr in STUBS:
        STUBS[addr](); uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
    elif addr == CAVE:
        CAVE_HIT[0] += 1; uc.reg_write(UC_MIPS_REG_PC, uc.reg_read(UC_MIPS_REG_RA))
def fn(name): return BASE + next(a for a, _, n in syms if n == name)
clock = [0]; IRQ = [1]
def stub_count(): clock[0] += 9_000_000; ret(clock[0])        # the CPU's clock counter stands still in Unicorn
STUBS[fn('count')] = stub_count; STUBS[fn('irq_on')] = lambda: ret(IRQ[0])
for a in list(STUBS) + [CAVE]:
    mu.hook_add(UC_HOOK_CODE, code_hook, None, P(a) | KS, (P(a) | KS))
def mem_hook(uc, access, addr, size, value, ud):
    print(f'BAD MEM access={access} addr={addr:#x} size={size} pc={uc.reg_read(UC_MIPS_REG_PC):#x} {sym(uc.reg_read(UC_MIPS_REG_PC))}'); return False
mu.hook_add(UC_HOOK_MEM_UNMAPPED, mem_hook)
INS=[0]
PROF={}
def blk(uc,a,sz,ud):
    INS[0]+=sz//4
    if PROFON[0]:
        k=sym(a).split('+')[0]; PROF[k]=PROF.get(k,0)+sz//4
PROFON=[0]
mu.hook_add(UC_HOOK_BLOCK, blk)

def regs():
    names = ['ZERO','AT','V0','V1','A0','A1','A2','A3','T0','T1','T2','T3','T4','T5','T6','T7','S0','S1','S2','S3','S4','S5','S6','S7','T8','T9','K0','K1','GP','SP','FP','RA']
    return {n: mu.reg_read(getattr(__import__('unicorn.mips_const', fromlist=['x']), 'UC_MIPS_REG_' + n)) for n in names}
def call(pc, a0=0, a1=0, limit=200_000_000, sp=0x83f00000, label=''):
    mu.reg_write(UC_MIPS_REG_SP, sp); mu.reg_write(UC_MIPS_REG_RA, MAGIC)
    mu.reg_write(UC_MIPS_REG_A0, a0); mu.reg_write(UC_MIPS_REG_A1, a1)
    mu.reg_write(UC_MIPS_REG_T9, pc)
    try:
        mu.emu_start(pc, MAGIC, count=limit)
    except UcError as e:
        r = regs(); pcv = mu.reg_read(UC_MIPS_REG_PC)
        print(f'*** {label} UcError {e} pc={pcv:#x} [{sym(pcv)}] ra={r["RA"]:#x} [{sym(r["RA"])}] sp={r["SP"]:#x}')
        print({k: hex(v) for k, v in r.items()})
        sys.exit(2)
    pcv = mu.reg_read(UC_MIPS_REG_PC)
    if pcv != MAGIC:
        print(f'*** {label} instruction limit hit at pc={pcv:#x} [{sym(pcv)}] ra=[{sym(mu.reg_read(UC_MIPS_REG_RA))}]'); sys.exit(3)
    return mu.reg_read(UC_MIPS_REG_V0)

def shot(name):
    s = rd(SURF, 960 * 240)
    im = Image.new('RGB', (320, 240))
    px = im.load()
    for y in range(240):
        row = s[y * 960:(y + 1) * 960]
        for x in range(320):
            px[x, y] = pal.get(row[x * 3 + 1], (row[x * 3 + 1],) * 3)
    im.resize((640, 480), Image.NEAREST).save(os.path.join(OUT, name))

open(os.path.join(CARD, 'DOOMLOG.TXT'), 'wb').write(b'a' * 6000 + b'OLD' + b'b' * 23997)      # a log from before: its last 24000 bytes stay
t0 = time.time()
entry_sp = 0x83f00000 - 32
rv = call(BASE, 0, 0, limit=3_000_000_000, sp=0x83f00000, label='payload_main')
print('payload returned', hex(rv), 'in %.1fs' % (time.time() - t0), 'heap used', (heap[0] - 0x81000000) >> 10, 'KB')
shot('init.png')
assert r32(0x800e776c) == r32(0x800e796c) == 0, "sound positions still reach the UI: the imp's growl switches the camera off"
if rv != 0x600d: sys.exit(1)
tgt = ((r32(PATCH) & 0x3ffffff) << 2) | (PATCH & 0xf0000000)
print('hook target', hex(tgt), sym(tgt))
DROPPED = BASE + next(a for a, _, n in syms if n == 'snd_dropped')
import json
KEYSEQ = {int(k): v for k, v in json.loads(os.environ['KEYSEQ']).items()} if 'KEYSEQ' in os.environ else {5: 0x108, 10: 0x107, 14: 0x106, 15: 0x106, 26: 0x107}   # MENU at 10: a sound while the start-up beep's thread still runs; at 26: after it
for fr in range(FRAMES):
    vtime[0] += 33
    if vtime[0] >= SND_END[0]: w32(TCB + 0x34, 1)            # the player thread is finished
    d0 = r32(DROPPED)
    t1 = time.time()
    PROFON[0] = 1 if fr>=250 else 0
    if fr in KEYSEQ: call(tgt, KEYSEQ[fr], label=f'key{fr}')
    call(tgt, 0x2a00, limit=2_000_000_000, label=f'tick{fr}')
    if SND_END[0] - LATE + 60 <= vtime[0] < SND_END[0]: REFUSED[0] += r32(DROPPED) - d0
    if fr % 5 == 0 or fr == FRAMES - 1 or os.environ.get('SHOTALL'): shot(f'f{fr:03d}.png')
    print(f'frame {fr} {time.time() - t1:.2f}s ins={INS[0]}'); INS[0]=0
print('cave hits', CAVE_HIT[0])
print('sounds played', NSND[0], 'refused because the last player thread was still alive', REFUSED[0])
if FRAMES >= 32 and 'KEYSEQ' not in os.environ: assert NSND[0] >= 2 and REFUSED[0] >= 1; print('SOUND OK')

# ---- black box: the 10 s line, a switch-off, an assert with a Doom tick under way, an assert with interrupts off ----
def log(): return open(os.path.join(CARD, 'DOOMLOG.TXT'), encoding='latin1').read()
def poke(name, v): w32(fn(name), v)
vtime[0] += 33; poke('beat_t', vtime[0] - 10001); call(tgt, 0x2a00, limit=2_000_000_000, label='beat')
line = log().splitlines()[-1]; print(line); assert log().startswith('OLDbbb'), 'the old log is lost'
assert ' queue 5 threads 7 mem %d %d adc 234 ' % (0x1230, 0x45670) in line, 'bad 10 s line'
call(tgt, 0xd180, label='msg')
call(OFF, 1, label='off'); assert mu.reg_read(UC_MIPS_REG_A1) == 0xb0020000 and mu.reg_read(UC_MIPS_REG_SP) == 0x83f00000, 'App_PowerOff does not go on as before'
assert LOGTHREAD == [fn('savelog')]; call(LOGTHREAD.pop(), label='log'); shot('off.png')
assert 'CAMERA SWITCHES OFF\nASKED BY %x ARG 1\n' % MAGIC in log() and 'd180' in log().split('SWITCHES OFF')[1], 'the switch-off is not in the log'
assert r32(0x800754c4) == fn('on_halt'); w32(HALTED, 0x03e00008); wr(0x80000300, b'Host queue overflowed\0'); wr(0x80000340, b'Zcam/Host/Host.c\0')
w32(THREADS + 20 * 0x1104 + 8, r32(fn('stack_hi')) - 600)      # Doom's thread, stopped in the middle of a tick
for irq in 1, 0:
    IRQ[0] = irq; poke('running', 1); poke('tick_t', vtime[0] - 15000)
    mu.reg_write(UC_MIPS_REG_A2, 288); call(fn('on_halt'), 0x80000300, 0x80000340, label='halt')
    assert len(LOGTHREAD) == irq
    if irq: call(LOGTHREAD.pop(), label='log')
shot('halt.png'); tail = log().split('CAMERA HALT')[1:]; print(tail[0])
assert len(tail) == 1 and 'Host queue overflowed\nZcam/Host/Host.c 288\n' in tail[0] and len(tail[0].split('\nIN')[1].split()) >= 2, 'the assert is not in the log'
print('BLACK BOX OK')

tot=sum(PROF.values())
for k,v in sorted(PROF.items(),key=lambda x:-x[1])[:25]: print('PROF %-28s %5.1f%%'%(k,100*v/tot))
