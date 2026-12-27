"""Milestone 2+3 patch set (all same-size, in place):
 A) version-screen text line "HELLO FROM PATCH!" (stub in dead monitor handler `rfstest`), now at y=0xb0
 B) key probe: hook the version screen's key handler (0x8062aaec); every UI message it receives is printed as "KEY:xxx" at y=0xc8
    (stub in dead monitor handler `wfstest`, 288 B).
usage: make_keys.py <in D123.elf> <out D123.elf>"""
import struct, sys
SRC, DST = sys.argv[1], sys.argv[2]
d = bytearray(open(SRC, 'rb').read())

SLICES = [0x100e40, 0x1c0240, 0x335b70, 0x648884]          # embedded app ELFs in d123.elf (see notes/ST50_D123_loader_analysis.md)
def fo(va, n=4):
    for base in SLICES:
        phoff = struct.unpack_from('<I', d, base + 0x1c)[0]; phn = struct.unpack_from('<H', d, base + 0x2c)[0]
        for i in range(phn):
            t, off, pva, _, fs, ms, fl, al = struct.unpack_from('<8I', d, base + phoff + 32 * i)
            if t == 1 and pva <= va and va + n <= pva + fs: return base + off + (va - pva)
    raise ValueError(hex(va))
def w32(va, w): d[fo(va):fo(va) + 4] = struct.pack('<I', w)
def r32(va): return struct.unpack_from('<I', d, fo(va))[0]
def put(va, blob): d[fo(va, len(blob)):fo(va, len(blob)) + len(blob)] = blob

def I(op, rs, rt, imm): return (op << 26) | (rs << 21) | (rt << 16) | (imm & 0xffff)
ADDIU = lambda rt, rs, imm: I(9, rs, rt, imm)
LUI = lambda rt, imm: I(0xf, 0, rt, imm)
LW = lambda rt, off, rs: I(0x23, rs, rt, off)
SW = lambda rt, off, rs: I(0x2b, rs, rt, off)
J = lambda t: 0x08000000 | ((t >> 2) & 0x3ffffff)
JAL = lambda t: 0x0c000000 | ((t >> 2) & 0x3ffffff)
NOP = 0
A0, A1, A2, A3, SP, RA, ZERO = 4, 5, 6, 7, 29, 31, 0
V0 = 2
def hi(a): return ((a >> 16) + ((a & 0x8000) != 0)) & 0xffff
def lo(a): return a & 0xffff

PRINTF, DRAW, SPRINTF = 0x8005c6fc, 0x805d872c, 0x8020c5e4

# ---- A) hello line --------------------------------------------------------------------------------
CAVE_A, HOOK_A, STR_A = 0x802e81ac, 0x804b0364, 0x802e81ec
assert r32(CAVE_A) == 0x27bdff30 and r32(HOOK_A) == JAL(PRINTF), 'site A mismatch'
code = [ADDIU(SP, SP, -0x20), SW(RA, 0x1c, SP), SW(A0, 0x18, SP),
        ADDIU(A0, ZERO, 0x18), ADDIU(A1, ZERO, 0xb0), ADDIU(A2, ZERO, 1), LUI(A3, hi(STR_A)),
        JAL(DRAW), ADDIU(A3, A3, lo(STR_A)),
        LW(A0, 0x18, SP), LW(RA, 0x1c, SP), J(PRINTF), ADDIU(SP, SP, 0x20)]
put(CAVE_A, b''.join(struct.pack('<I', w) for w in code)); put(STR_A, b'HELLO FROM PATCH!\0'); w32(HOOK_A, JAL(CAVE_A))

# ---- B) key probe ---------------------------------------------------------------------------------
# Test-mode message dispatcher @0x806459a0 (a0=msg; switches on mode halfword @0x8082c408: 0xe000->0x8062aaec ...).
# Hook: its first word -> j CAVE, second word (was a beq) -> the first word's original `ori v0,zero,0xd820` as delay slot;
# the cave prints "KEY:<msg> M:<mode>" for key messages (0x100..0x17f) then re-executes the displaced beq/lui and rejoins.
HOOK_B, CAVE_B = 0x806459a0, 0x802e86e4
LOADER = 0x802e8200   # SD payload loader, lives in the tail of dead handler `rfstest`
FMT_B = CAVE_B + 0xa0
assert (r32(HOOK_B), r32(HOOK_B + 4), r32(HOOK_B + 8)) == (0x3402d820, 0x10820018, 0x3c058083), 'site B mismatch'
ORI = lambda rt, rs, imm: I(0xd, rs, rt, imm)
LHU = lambda rt, off, rs: I(0x25, rs, rt, off)
SLTIU = lambda rt, rs, imm: I(0xb, rs, rt, imm)
def br(op, rs, rt, here, tgt): return I(op, rs, rt, ((tgt - (here + 4)) >> 2) & 0xffff)
T0, T1, V0, SPR = 8, 9, 2, SP
n = 0x802e86e4
prog = [ADDIU(SP, SP, -0x58), SW(RA, 0x54, SP), SW(A0, 0x50, SP),
        ADDIU(T0, A0, -0x100), SLTIU(T0, T0, 0x80),
        'BEQZ_SKIP', NOP,
        ADDIU(A0, SP, 0x10), LUI(A1, hi(FMT_B)), ADDIU(A1, A1, lo(FMT_B)),
        LW(A2, 0x50, SP), LUI(T1, 0x8083), LHU(A3, -0x3bf8, T1),
        JAL(SPRINTF), NOP,
        ADDIU(A0, ZERO, 0x18), ADDIU(A1, ZERO, 0xc8), ADDIU(A2, ZERO, 1),
        JAL(DRAW), ADDIU(A3, SP, 0x10),
        LW(T0, 0x50, SP), ADDIU(T1, ZERO, 0x109), 'BNE_SKIP', NOP,
        JAL(LOADER), NOP,
        'SKIP:', LW(A0, 0x50, SP), LW(RA, 0x54, SP), ORI(V0, ZERO, 0xd820), ADDIU(SP, SP, 0x58),
        'BNE_N', LUI(A1, 0x8083), J(0x80645a08), NOP,
        'N:', J(HOOK_B + 0xc), NOP]
addr, out, lab = CAVE_B, [], {}
for p in prog:
    if isinstance(p, str):
        if p.endswith(':'): lab[p[:-1]] = addr
        else: out.append((addr, p)); addr += 4
    else: out.append((addr, p)); addr += 4
words = []
for a_, p in out:
    if p == 'BEQZ_SKIP': p = br(4, T0, ZERO, a_, lab['SKIP'])
    elif p == 'BNE_SKIP': p = br(5, T0, T1, a_, lab['SKIP'])
    elif p == 'BNE_N': p = br(5, A0, V0, a_, lab['N'])
    words.append(p)
assert len(words) * 4 <= 0xa0, len(words)
put(CAVE_B, b''.join(struct.pack('<I', w) for w in words)); put(FMT_B, b'KEY:%03x M:%04x\0')
w32(HOOK_B, J(CAVE_B)); w32(HOOK_B + 4, ORI(V0, ZERO, 0xd820))


# ---- C) SD payload loader -------------------------------------------------------------------------
# Called from the probe when TELE (0x109) is pressed on the test screen: opens I:\\PAYLOAD.BIN with the firmware's own file layer
# (0x80165120 open / 0x80047b44 read / 0x801652b8 close), mallocs 1 MiB (0x80013c54), reads it, flushes D-cache + invalidates I-cache
# with MIPS32 `cache` ops, calls it as payload(base) and frees the buffer (0x800133fc). Status lines drawn at y=0xd8.
OPEN, READ, CLOSE, MALLOC, FREE = 0x80165120, 0x80047b44, 0x801652b8, 0x80013c54, 0x800133fc
S0, S1, S2, T2 = 16, 17, 18, 10
RT = lambda f, rs, rt, rd, sh=0: (rs << 21) | (rt << 16) | (rd << 11) | (sh << 6) | f
ADDU = lambda rd, rs, rt: RT(0x21, rs, rt, rd)
SLTU = lambda rd, rs, rt: RT(0x2b, rs, rt, rd)
AND = lambda rd, rs, rt: RT(0x24, rs, rt, rd)
JALR = lambda rs: RT(9, rs, 0, 31)
CACHE = lambda base, op, off: (0x2f << 26) | (base << 21) | (op << 16) | (off & 0xffff)
SYNC = 0x0f
MAXSZ = 0x100000
def draw(y, lab): return [ADDIU(A0, ZERO, 0x18), ADDIU(A1, ZERO, y), ADDIU(A2, ZERO, 1),
                          lambda L, a: LUI(A3, hi(L[lab])), JAL(DRAW), lambda L, a: ADDIU(A3, A3, lo(L[lab]))]
def brl(op, rs, rt, lab): return lambda L, a: I(op, rs, rt, ((L[lab] - (a + 4)) >> 2) & 0xffff)
def la(rt, lab): return [lambda L, a: LUI(rt, hi(L[lab])), lambda L, a: ADDIU(rt, rt, lo(L[lab]))]
FR = 0x70
prog = [ADDIU(SP, SP, -FR), SW(RA, 0x6c, SP), SW(S0, 0x68, SP), SW(S1, 0x64, SP), SW(S2, 0x60, SP),
        *la(A0, 'path'), JAL(OPEN), ADDIU(A1, ZERO, 0),
        ADDU(S0, V0, ZERO), brl(5, S0, ZERO, 'opened'), NOP,
        *draw(0xd8, 'm_nofile'), brl(4, ZERO, ZERO, 'ret'), NOP,
        'opened:',
        ADDIU(A0, ZERO, 0), LUI(A1, (MAXSZ >> 16) + 1), ADDIU(A2, ZERO, 0), *la(A3, 'path'), SW(ZERO, 0x10, SP), JAL(MALLOC), NOP,
        ADDU(S1, V0, ZERO), brl(5, S1, ZERO, 'alloced'), NOP,
        ADDU(A0, S0, ZERO), JAL(CLOSE), NOP,
        *draw(0xd8, 'm_nomem'), brl(4, ZERO, ZERO, 'ret'), NOP,
        'alloced:',
        SW(S1, 0x5c, SP), LUI(T0, 1), ADDIU(T0, T0, -1), ADDU(S1, S1, T0), LUI(T1, 0xffff), AND(S1, S1, T1),   # s1 = 64 KiB-aligned base
        SW(ZERO, 0x58, SP), ADDU(A0, S0, ZERO), ADDU(A1, S1, ZERO), LUI(A2, MAXSZ >> 16), JAL(READ), ADDIU(A3, SP, 0x58),
        ADDU(A0, S0, ZERO), JAL(CLOSE), NOP,
        LW(T2, 0x58, SP), brl(5, T2, ZERO, 'gotdata'), NOP,
        *draw(0xd8, 'm_empty'), brl(4, ZERO, ZERO, 'freeit'), NOP,
        'gotdata:',
        ADDU(S2, S1, T2), ADDIU(S2, S2, 15), ADDIU(T0, ZERO, -16), AND(S2, S2, T0),   # s2 = round16(buf+n)
        ADDU(T0, S1, ZERO),
        'dloop:', CACHE(T0, 0x15, 0), ADDIU(T0, T0, 16), SLTU(T1, T0, S2), brl(5, T1, ZERO, 'dloop'), NOP,
        SYNC, ADDU(T0, S1, ZERO),
        'iloop:', CACHE(T0, 0x10, 0), ADDIU(T0, T0, 16), SLTU(T1, T0, S2), brl(5, T1, ZERO, 'iloop'), NOP,
        SYNC,
        ADDIU(A0, SP, 0x20), *la(A1, 'f_load'), ADDU(A2, T2, ZERO), JAL(SPRINTF), NOP,
        ADDIU(A0, ZERO, 0x18), ADDIU(A1, ZERO, 0xd8), ADDIU(A2, ZERO, 1), JAL(DRAW), ADDIU(A3, SP, 0x20),
        ADDU(A0, S1, ZERO), JALR(S1), NOP,
        ADDU(A2, V0, ZERO), ADDIU(A0, SP, 0x20), *la(A1, 'f_ret'), JAL(SPRINTF), NOP,
        ADDIU(A0, ZERO, 0xd0), ADDIU(A1, ZERO, 0xd8), ADDIU(A2, ZERO, 1), JAL(DRAW), ADDIU(A3, SP, 0x20),
        'freeit:',
        ADDIU(A0, ZERO, 0), LW(A1, 0x5c, SP), *la(A2, 'path'), JAL(FREE), ADDIU(A3, ZERO, 0),
        'ret:',
        LW(RA, 0x6c, SP), LW(S0, 0x68, SP), LW(S1, 0x64, SP), LW(S2, 0x60, SP), J_RA := RT(8, RA, 0, 0), ADDIU(SP, SP, FR),
        'path:', b'I:\\PAYLOAD.BIN\0', 'm_nofile:', b'NO PAYLOAD.BIN\0', 'm_nomem:', b'ALLOC FAIL\0', 'm_empty:', b'EMPTY FILE\0',
        'f_load:', b'LOAD %x B\0', 'f_ret:', b'RET %x\0']
# pass 1: layout
L, a = {}, LOADER
for p in prog:
    if isinstance(p, str): L[p[:-1]] = a
    elif isinstance(p, bytes): a += (len(p) + 3) & ~3
    else: a += 4
# pass 2: emit
blob, a = b'', LOADER
for p in prog:
    if isinstance(p, str): continue
    if isinstance(p, bytes): blob += p + b'\0' * (-len(p) % 4); a += (len(p) + 3) & ~3; continue
    blob += struct.pack('<I', p(L, a) if callable(p) else p); a += 4
assert LOADER + len(blob) <= 0x802e86e0, hex(LOADER + len(blob))
put(LOADER, blob)
print('loader bytes', len(blob))

open(DST, 'wb').write(d)
a = open(SRC, 'rb').read()
print('changed bytes:', sum(1 for x, y in zip(a, d) if x != y), 'size', len(d))
