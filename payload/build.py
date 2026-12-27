"""payload build: python -I -X utf8 payload/build.py <src.c> <out.bin>
zig cc (mipsel, MIPS32) -> link at 0 with --emit-relocs -> flat image + reloc table + header (see crt0.S)."""
import struct, subprocess, sys, os
here = os.path.dirname(os.path.abspath(__file__)); src, out = sys.argv[1], sys.argv[2]
bdir = os.path.join(here, 'build'); os.makedirs(bdir, exist_ok=True)
elf = os.path.join(bdir, os.path.basename(out) + '.elf')
# +noabicalls makes LLVM leave $gp alone. The firmware keeps $gp fixed and no thread switch or IRQ saves it: a payload that used it as a
# scratch register had its loop variables overwritten by its own hooks running on top (camera freeze with V37+). Checked after linking.
cc = [sys.executable, '-m', 'ziglang', 'cc', '-target', 'mipsel-freestanding', '-mcpu=mips32+noabicalls', '-Os', '-G0', '-fno-pic', '-mno-abicalls',
      '-msoft-float', '-ffreestanding', '-fno-builtin', '-nostdlib', '-fno-stack-protector', '-fno-strict-aliasing', '-Wall', '-I', here]
cflags = os.environ.get('PL_CFLAGS', '').split()
if cflags: cc = [x for x in cc if x != '-Os'] + cflags
files = [os.path.join(here, 'crt0.S')]
for item in src.split(','):
    files += [l.strip() for l in open(item[1:]) if l.strip()] if item.startswith('@') else [item]
objs = [os.path.join(bdir, os.path.basename(out) + '.%03d.' % i + os.path.basename(f) + '.o') for i, f in enumerate(files)]
from concurrent.futures import ThreadPoolExecutor
def comp(a):
    r = subprocess.run(cc + ['-c', a[0], '-o', a[1]], capture_output=True, text=True)
    return a[0], r.returncode, r.stderr
with ThreadPoolExecutor(8) as ex:
    bad = False
    for f, rc, err in ex.map(comp, zip(files, objs)):
        if err: print('\n'.join(err.splitlines()[:25]))
        if rc: bad = True; print('FAILED', f)
    if bad: sys.exit(1)
subprocess.run([sys.executable, '-m', 'ziglang', 'ld.lld', '-m', 'elf32ltsmip', '-T', os.path.join(here, 'link.ld'), '--emit-relocs', '--no-gc-sections' if not os.environ.get('PL_GC') else '--gc-sections', '-o', elf] + objs, check=True)
d = open(elf, 'rb').read()
assert d[:4] == b'\x7fELF' and d[5] == 1 and d[4] == 1
shoff, shentsize, shnum, shstrndx = struct.unpack_from('<I', d, 0x20)[0], *struct.unpack_from('<HHH', d, 0x2e)
secs = [struct.unpack_from('<10I', d, shoff + i * shentsize) for i in range(shnum)]
names = secs[shstrndx]
def nm(s): o = names[4] + s[0]; return d[o:d.index(b'\0', o)].decode()
def uses_gp(w):                                  # register 28 in any register field of one instruction
    op, rs, rt, rd = w >> 26, (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
    if op in (0, 28): return 28 in (rs, rt, rd)
    if op in (2, 3): return False
    if op == 16: return rt == 28
    if op in (1, 47): return rs == 28
    return 28 in (rs, rt)
for s in secs:
    if nm(s) == '.text':
        bad = [s[3] + i for i in range(0, s[5] & ~3, 4) if uses_gp(struct.unpack_from('<I', d, s[4] + i)[0])]
        if bad: raise SystemExit('payload uses $gp at ' + ' '.join('%x' % a for a in bad[:8]))
image_end = bss_end = 0
syms = {}
for s in secs:
    if s[1] == 2:                              # SHT_SYMTAB
        strt = secs[s[6]]
        for i in range(s[5] // 16):
            n, v, sz, info, oth, shn = struct.unpack_from('<IIIBBH', d, s[4] + 16 * i)
            o = strt[4] + n; syms[d[o:d.index(b'\0', o)].decode()] = v
image_end, bss_end = syms['__image_end'], syms['__bss_end']
img = bytearray(image_end)
for s in secs:
    nmx = nm(s)
    if s[1] == 1 and (s[2] & 2) and s[3] < image_end and s[3] + s[5] <= image_end and not nmx.startswith('.bss'):   # PROGBITS + ALLOC
        img[s[3]:s[3] + s[5]] = d[s[4]:s[4] + s[5]]
relocs = []
for s in secs:
    if s[1] == 9:                              # SHT_REL
        tgt = secs[s[7]]
        if not (tgt[2] & 2): continue
        for i in range(s[5] // 8):
            off, info = struct.unpack_from('<II', d, s[4] + 8 * i)
            t = info & 0xff
            if t == 0: continue
            if t not in (2, 4, 5, 6, 3, 1) : raise SystemExit('unsupported reloc type %d at %x' % (t, off))
            if t == 2: relocs.append((off, 1))
            elif t == 4: relocs.append((off, 2))
            elif t == 5: relocs.append((off, 3))
            elif t == 6: pass
            else: raise SystemExit('reloc type %d at 0x%x not handled' % (t, off))
relocs.sort()
roff = (image_end + 3) & ~3
struct.pack_into('<IIII', img, 8, roff, len(relocs), image_end, bss_end)
img += b'\0' * (roff - len(img))
for off, t in relocs: img += struct.pack('<I', (off << 3) | t)
h = 0
for w, in struct.iter_unpack('<I', img): h = (h * 33 + w) & 0xffffffff
img += struct.pack('<I', h)                      # checked by crt0.S
if bss_end > int(os.environ.get('PL_MAXBSS', '0x1e000'), 16): raise SystemExit('payload needs %d B but the cave mallocs 0x30000 with a 64 KiB alignment slack: keep code+data+bss under 0x1e000 (V37 overflowed the heap block: freezes, resets)' % bss_end)
open(out, 'wb').write(img)
print('%s: image %d B + %d relocs, bss end 0x%x -> %d B' % (out, image_end, len(relocs), bss_end, len(img)))
