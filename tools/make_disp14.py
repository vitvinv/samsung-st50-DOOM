"""Milestone 12 (DISP v14; v15 since 2026-12-27: open before malloc, empty file): cave = tiny bootstrap only. First DISP press loads I:\\HUD.BIN (payload built from payload/hud.c + DOOM.WAD art) into malloc memory, flushes caches, calls its entry (returns hud_key); every DISP press then calls hud_key(s1,s2) and falls into the stock stub. State machine + drawing live in the payload.
usage: make_disp14.py <in D123.elf (keys build)> <out D123.elf>"""
import struct, sys
SRC, DST = sys.argv[1], sys.argv[2]
d = bytearray(open(SRC, 'rb').read())
SLICES = [0x100e40, 0x1c0240, 0x335b70, 0x648884]
def fo(va, n=4):
    for base in SLICES:
        phoff = struct.unpack_from('<I', d, base + 0x1c)[0]; phn = struct.unpack_from('<H', d, base + 0x2c)[0]
        for i in range(phn):
            t, off, pva, _, fs, ms, fl, al = struct.unpack_from('<8I', d, base + phoff + 32 * i)
            if t == 1 and pva <= va and va + n <= pva + fs: return base + off + (va - pva)
    raise ValueError(hex(va))
def r32(va): return struct.unpack_from('<I', d, fo(va))[0]
def w32(va, w): d[fo(va):fo(va) + 4] = struct.pack('<I', w)
def I(op, rs, rt, imm): return (op << 26) | (rs << 21) | (rt << 16) | (imm & 0xffff)
ADDIU = lambda rt, rs, imm: I(9, rs, rt, imm)
ORI = lambda rt, rs, imm: I(0xd, rs, rt, imm)
LUI = lambda rt, imm: I(0xf, 0, rt, imm)
LW = lambda rt, off, rs: I(0x23, rs, rt, off)
SW = lambda rt, off, rs: I(0x2b, rs, rt, off)
J = lambda t: 0x08000000 | ((t >> 2) & 0x3ffffff)
JAL = lambda t: 0x0c000000 | ((t >> 2) & 0x3ffffff)
JR = lambda rs: (rs << 21) | 8
ADDU = lambda rd, rs, rt: (rs << 21) | (rt << 16) | (rd << 11) | 0x21
A0, A1, SP, RA, V0, T0, T1, T9, ZERO = 4, 5, 29, 31, 2, 8, 9, 25, 0

R = dict(s1=17, s2=18, zero=0, v0=2, v1=3, a0=4, a1=5, a2=6, a3=7, t0=8, t1=9, t2=10, t3=11, t4=12, t5=13, t6=14, t7=15, t8=24, t9=25, sp=29, ra=31)
def rr(x): return R[x]
class Asm:
    def __init__(s, base): s.base, s.w, s.lab, s.fix = base, [], {}, []
    def pc(s): return s.base + 4 * len(s.w)
    def L(s, n): s.lab[n] = s.pc()
    def raw(s, x): s.w.append(x)
    def lui(s, t, imm): s.raw(LUI(rr(t), imm))
    def addiu(s, t, r, imm): s.raw(ADDIU(rr(t), rr(r), imm))
    def ori(s, t, r, imm): s.raw(ORI(rr(t), rr(r), imm))
    def lw(s, t, off, b): s.raw(LW(rr(t), off, rr(b)))
    def sw(s, t, off, b): s.raw(SW(rr(t), off, rr(b)))
    def or_(s, d, a, b): s.raw((rr(a) << 21) | (rr(b) << 16) | (rr(d) << 11) | 0x25)
    def addu(s, d, a, b): s.raw((rr(a) << 21) | (rr(b) << 16) | (rr(d) << 11) | 0x21)
    def andi(s, t, r, imm): s.raw(I(0xc, rr(r), rr(t), imm))
    def lbu(s, t, off, b): s.raw(I(0x24, rr(b), rr(t), off))
    def jal(s, lab): s.fix.append((len(s.w), 'jal', lab)); s.raw(0)
    def sll(s, d, t, sh): s.raw((rr(t) << 16) | (rr(d) << 11) | (sh << 6))
    def sltiu(s, t, r, imm): s.raw(I(0xb, rr(r), rr(t), imm))
    def jr(s, r): s.raw((rr(r) << 21) | 8)
    def j(s, tgt): s.raw(J(tgt))
    def nop(s): s.raw(0)
    def br(s, op, rs, rt, lab): s.fix.append((len(s.w), op, rs, rt, lab)); s.raw(0)
    def beqz(s, r, lab): s.br(4, rr(r), 0, lab)
    def bnez(s, r, lab): s.br(5, rr(r), 0, lab)
    def bne(s, a, b, lab): s.br(5, rr(a), rr(b), lab)
    def done(s):
        for i, op, rs, rt, lab in s.fix:
            s.w[i] = I(op, rs, rt, ((s.lab[lab] - (s.base + 4 * i + 4)) >> 2) & 0xffff)
        return s.w
hi = lambda a: ((a + 0x8000) >> 16) & 0xffff
lo = lambda a: a & 0xffff
TABLE = 0x8020db9c
CAVE, CAVE_END = 0x805d4b7c, 0x805d4c94
ORIG_UP = 0x805d4b68
STUB = {0: 0x805d4c80, 1: 0x805d4b90, 2: 0x805d4b7c, 5: 0x805d4c6c, 6: 0x805d4c58, 7: 0x805d4c44, 8: 0x805d4c30, 9: 0x805d4c1c, 10: 0x805d4c08, 11: 0x805d4bf4, 12: 0x805d4be0, 13: 0x805d4bcc, 14: 0x805d4bb8, 15: 0x805d4ba4}
POSTRA = CAVE_END - 4
assert r32(TABLE + 12) == ORIG_UP
for k, v in STUB.items(): assert r32(TABLE + 4 * k) == v, ('table', k)
assert r32(ORIG_UP) == 0x3c068021 and r32(0x805d45a0) == 0x8fbf002c, 'stub/epilogue mismatch'

STAMPFN = 0x801c8edc          # date-stamp renderer of the still-capture path (Zcapture/StillTimeStamp.c)
SITES = [0x801c0f3c, 0x801e45d4]
MALLOC, OPEN, READ, CLOSE = 0x80013c54, 0x80165120, 0x80047b44, 0x801652b8
NOTHING, SPTR, PTR, PATH = CAVE_END - 28, CAVE_END - 20, CAVE_END - 16, CAVE_END - 12   # after the code: a function that does nothing, SPTR (stamp hook entry, set by the payload), PTR (hud_key), "I:\HUD.BIN"
BUFSZ = 0x30000                                    # 64 KiB alignment slack + 128 KiB file window
a = Asm(CAVE)
a.lui('t3', hi(PTR)); a.lw('t9', lo(PTR), 't3')
a.bnez('t9', 'call'); a.nop()
a.addiu('sp', 'sp', -48)
a.lui('a0', hi(PATH)); a.addiu('a0', 'a0', lo(PATH)); a.jal('open'); a.addiu('a1', 'zero', 0)
a.beqz('v0', 'fail'); a.sw('v0', 36, 'sp')                                    # no file: no memory taken, the next press tries again
a.addiu('a0', 'zero', 0); a.lui('a1', BUFSZ >> 16); a.addiu('a2', 'zero', 0); a.lui('a3', hi(PATH)); a.addiu('a3', 'a3', lo(PATH))   # tag = path string
a.jal('malloc'); a.sw('zero', 16, 'sp')
a.beqz('v0', 'close'); a.sw('v0', 32, 'sp')
a.ori('v0', 'v0', 0xffff); a.addiu('v0', 'v0', 1); a.sw('v0', 32, 'sp')         # 64 KiB aligned buffer
a.sw('zero', 40, 'sp'); a.lw('a0', 36, 'sp'); a.or_('a1', 'v0', 'zero'); a.lui('a2', 2); a.jal('read'); a.addiu('a3', 'sp', 40)
a.L('close'); a.jal('close'); a.lw('a0', 36, 'sp')
a.lw('t0', 32, 'sp'); a.beqz('t0', 'fail'); a.lw('t2', 40, 'sp')                # no memory
a.lui('v0', hi(NOTHING)); a.beqz('t2', 'keep'); a.addiu('v0', 'v0', lo(NOTHING))   # empty file: DISP stays stock until power-off, the buffer is not taken again
a.lui('t1', 2); a.addu('t1', 't0', 't1')
a.L('fl'); a.raw(I(0x2f, 8, 0x15, 0)); a.addiu('t0', 't0', 16); a.bne('t0', 't1', 'fl'); a.raw(I(0x2f, 8, 0x10, -16))   # cache: write back D, drop I
a.raw(0x0f)                                                                    # sync
a.lw('t9', 32, 'sp'); a.raw((25 << 21) | (31 << 11) | 9); a.or_('a0', 't9', 'zero')   # jalr t9 -> payload entry, v0 = &hud_key
a.L('keep'); a.lui('t3', hi(PTR)); a.sw('v0', lo(PTR), 't3')
a.L('fail'); a.addiu('sp', 'sp', 48)
a.lui('t3', hi(PTR)); a.lw('t9', lo(PTR), 't3')
a.L('call'); a.beqz('t9', 'pass'); a.or_('a0', 's1', 'zero')
a.or_('a1', 's2', 'zero'); a.raw((25 << 21) | (31 << 11) | 9); a.or_('a2', 'sp', 'zero')          # jalr t9
a.L('pass'); a.j(ORIG_UP); a.nop()
# the call sites of the date-stamp renderer jump here: SPTR = the renderer itself until the payload puts its hook there (which calls the renderer)
a.L('stamp'); a.lui('t3', hi(SPTR)); a.lw('t9', lo(SPTR), 't3'); a.jr('t9'); a.nop()
fx = a.fix; a.fix = [f for f in fx if len(f) == 5]
jals = [f for f in fx if len(f) == 3]
w = a.done()
tgt = dict(malloc=MALLOC, open=OPEN, read=READ, close=CLOSE)
for i, op, lab in jals: w[i] = JAL(tgt[lab])
assert CAVE + 4 * len(w) <= NOTHING, (len(w), (NOTHING - CAVE) // 4)
blob = b''.join(struct.pack('<I', x) for x in w)
data = struct.pack('<4I', JR(RA), 0, STAMPFN, 0) + b'I:\\HUD.BIN\0'.ljust(12, b'\0')
d[fo(CAVE):fo(CAVE) + (CAVE_END - CAVE)] = blob.ljust(NOTHING - CAVE, b'\0') + data
for s_ in SITES:
    assert r32(s_) == JAL(STAMPFN), hex(s_)
    w32(s_, JAL(a.lab['stamp']))
w32(TABLE + 12, CAVE)
for k in STUB: w32(TABLE + 4 * k, ORIG_UP)
open(DST, 'wb').write(d)
open(DST + '.cave', 'wb').write(blob + b'\0' * (NOTHING - CAVE - len(blob)) + data)
src = open(SRC, 'rb').read()
print('cave words', len(w), 'of', (NOTHING - CAVE) // 4, 'changed bytes', sum(1 for x, y in zip(src, d) if x != y))
