"""Build a replacement STARTUP1.JPG (640x480, baseline, 4:2:2, exactly the original size) and
patch it into a COPY of d123.elf in place (no size change). Usage: make_bootlogo.py <d123.elf> <outdir>"""
import io, struct, sys, os
from PIL import Image, ImageDraw, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
IMG_OFF = 0x8df240 + 0x892000   # RESOURCE_A volume start + file's first-cluster offset (see HANDOFF 5e)
ORIG_LEN = 33747

d = bytearray(open(SRC, 'rb').read())
orig = bytes(d[IMG_OFF:IMG_OFF + ORIG_LEN])
assert orig[:4] == b'\xff\xd8\xff\xe1' and orig[-2:] == b'\xff\xd9', 'unexpected bytes at STARTUP1.JPG offset'

im = Image.new('RGB', (640, 480), (8, 8, 8))
dr = ImageDraw.Draw(im)
def font(sz):
    for p in ('C:/Windows/Fonts/consolab.ttf', 'C:/Windows/Fonts/arialbd.ttf'):
        if os.path.exists(p): return ImageFont.truetype(p, sz)
    return ImageFont.load_default(sz)
def center(t, y, sz, col):
    f = font(sz); w = dr.textlength(t, font=f); dr.text(((640 - w) / 2, y), t, font=f, fill=col)
center('SAMSUNG ST50', 150, 54, (230, 230, 230))
center('CUSTOM BOOT SCREEN', 235, 40, (0, 220, 70))
center('hello from the firmware patch', 305, 26, (150, 150, 150))
dr.rectangle((40, 40, 599, 439), outline=(0, 220, 70), width=3)

for q in range(95, 30, -1):
    b = io.BytesIO(); im.save(b, 'JPEG', quality=q, subsampling=1)   # 4:2:2 like the original
    if len(b.getvalue()) <= ORIG_LEN - 8: break
jpg = b.getvalue()
pad = ORIG_LEN - len(jpg)
com = b'\xff\xfe' + struct.pack('>H', pad - 2) + b'\0' * (pad - 4)   # COM segment pads to the exact original size
jpg = jpg[:2] + com + jpg[2:]
assert len(jpg) == ORIG_LEN
Image.open(io.BytesIO(jpg)).load()  # decodes

d[IMG_OFF:IMG_OFF + ORIG_LEN] = jpg
os.makedirs(OUT, exist_ok=True)
open(os.path.join(OUT, 'STARTUP1.JPG'), 'wb').write(jpg)
open(os.path.join(OUT, 'D123.elf'), 'wb').write(d)
diff = sum(1 for a, b in zip(open(SRC, 'rb').read(), d) if a != b)
print('quality', q, 'jpeg+pad', len(jpg), 'bytes differing from stock:', diff, 'total size', len(d))
