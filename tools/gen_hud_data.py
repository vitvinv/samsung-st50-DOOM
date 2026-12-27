"""work/hud/{hud_idx.bin,hud_pal.bin,hud_meta.txt} -> payload/build/hud_data.c (generated from DOOM.WAD art, never commit)."""
import sys, os
src, out = sys.argv[1], sys.argv[2]
meta = [list(map(int, l.split())) for l in open(os.path.join(src, 'hud_meta.txt')).read().splitlines()]
W, H, R0, NC = meta[0]
read = lambda n: open(os.path.join(src, n), 'rb').read()
def arr(n, b, q='const '): return '%sunsigned char %s[%d] = {\n%s};\n' % (q, n, len(b), ''.join(','.join(str(x) for x in b[i:i + 32]) + ',\n' for i in range(0, len(b), 32)))
open(out, 'w').write('const int hud_w=%d, hud_h=%d, hud_row0=%d, hud_ncol=%d;\n' % (W, H, R0, NC) + arr('hud_pal', read('hud_pal.bin'))
                     + arr('hud_idx', read('hud_idx.bin'), '')            # not const: the payload redraws the live fields in it
                     + 'const short hud_field[%d][4] = {%s};\n' % (len(meta) - 1, ','.join('{%d,%d,%d,%d}' % tuple(f) for f in meta[1:]))
                     + arr('hud_bg', read('hud_bg.bin')) + arr('hud_glyph', read('hud_glyph.bin')) + arr('hud_weapon', read('hud_weapon.bin')[len(read('hud_weapon.bin')) // 2:], ''))    # hud_weapon: only the empty hand, the pistol is in hud_idx
