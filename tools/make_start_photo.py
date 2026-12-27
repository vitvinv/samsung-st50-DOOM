"""DOOM start-up picture (Samsung-like oval + how to start the game), saved as a photo the camera accepts for Resize -> Start Image.
usage: make_start_photo.py <a photo taken by the camera> <out dir>   -> doom.png doom.JPG"""
import io, math, os, struct, sys
from PIL import Image, ImageDraw, ImageFont
K=4; BG=(212,214,211); BLUE=(13,32,140); INK=(20,22,40); BASE=(176,180,179); RED=(200,16,24)     # BG and BLUE are the stock Samsung picture's
def s(*v): return tuple(x*K for x in v)
def F(sz): f=ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', sz*K); f.set_variation_by_axes([700,92]); return f
def rr(d,x0,y0,x1,y1,r,c,corners=(1,1,1,1)): d.rounded_rectangle(s(x0,y0,x1,y1),r*K,fill=c,corners=tuple(map(bool,corners)))
def logo(im,cx,cy,a,b,h):
    e=Image.new('L',im.size,0); ImageDraw.Draw(e).ellipse(s(cx-a,cy-b,cx+a,cy+b),fill=255)
    im.paste(BLUE,(0,0),e.rotate(9.5,center=s(cx,cy),resample=Image.BICUBIC))
    d=ImageDraw.Draw(im); v=h*.31; g=h*.21; wd,wo,wm,sp=h*1.0,h*1.02,h*1.3,h*.2
    x=cx-(wd+2*wo+wm+3*sp)/2; y0=cy-h/2; y1=cy+h/2; r=h*.40
    rr(d,x,y0,x+wd,y1,r,BG,(0,1,1,0)); rr(d,x+v,y0+g,x+wd-v,y1-g,r*.45,BLUE,(0,1,1,0)); x+=wd+sp
    for _ in 0,1: rr(d,x,y0,x+wo,y1,r,BG); rr(d,x+v,y0+g,x+wo-v,y1-g,r*.45,BLUE); x+=wo+sp
    m=[(0,1),(0,0),(.35,0),(.5,.55),(.65,0),(1,0),(1,1),(.77,1),(.77,.32),(.59,1),(.41,1),(.23,.32),(.23,1)]
    d.polygon([((x+p*wm)*K,(y0+q*h)*K) for p,q in m],fill=BG)
def disc(d,x,y,r): d.ellipse(s(x-r,y-r,x+r,y+r),fill=INK)
def ok(d,x,y,r): disc(d,x,y,r); d.text(s(x,y+1),'OK',font=F(40),fill='white',anchor='mm')
def play(d,x,y,r):
    disc(d,x,y,r); w,h,q=r*.60,r*.47,r*.27; d.rounded_rectangle(s(x-w,y-h,x+w,y+h),4*K,outline='white',width=4*K)
    d.polygon([s(x-q*.8,y-q),s(x-q*.8,y+q),s(x+q*1.1,y)],fill='white')
def zoom(d,x,y,r):
    """The lever around the shutter button, pushed to its magnifier side. The other side starts a firmware update, so the arrow is the only red thing here."""
    a=math.radians(-20); ux,uy=math.cos(a),math.sin(a); r0=r*.88
    d.polygon([s(x+ux*e-uy*k,y+uy*e+ux*k) for e,k in ((r0*.8,-15),(r*1.32,-9),(r*1.32,9),(r0*.8,15))],fill=INK); disc(d,x,y,r0)
    R=r*1.22; d.arc(s(x-R,y-R,x+R,y+R),200,286,fill=RED,width=8*K); a=math.radians(284); c,n=math.cos(a),math.sin(a); R-=4
    d.polygon([s(x+c*(R+15),y+n*(R+15)),s(x+c*(R-15),y+n*(R-15)),s(x+c*R-n*23,y+n*R+c*23)],fill=RED)
    q=r*.34; cx,cy=x-r*.10,y-r*.10; d.ellipse(s(cx-q,cy-q,cx+q,cy+q),outline='white',width=6*K)
    d.line(s(cx+q*.75,cy+q*.75,cx+q*1.75,cy+q*1.75),fill='white',width=9*K)
def draw():
    im=Image.new('RGB',(640*K,480*K),BG); logo(im,320,120,276,86,82); d=ImageDraw.Draw(im); y=382; r=46
    for x0,x1,t in ((24,424,'Turn off, then hold all 3'),(448,616,'Zoom again')):
        d.text(s((x0+x1)/2,270),t,font=F(36),fill=INK,anchor='mm'); rr(d,x0,y-74,x1,y+66,36,BASE)
    zoom(d,96,y,r); ok(d,226,y,r); play(d,350,y,r); zoom(d,526,y,r)
    return im
def jpeg(im, size, q):
    b=io.BytesIO(); im.resize(size,Image.LANCZOS).save(b,'JPEG',quality=q,subsampling='4:2:2'); d=b.getvalue(); i=2; tab={0xdb:b'',0xc4:b''}; sof=b''
    while d[i+1]!=0xda:
        n=struct.unpack('>H',d[i+2:i+4])[0]
        if d[i+1] in tab: tab[d[i+1]]+=d[i+4:i+2+n]
        if d[i+1]==0xc0: sof=d[i:i+2+n]
        i+=2+n
    return b'\xff\xd8'+seg(0xdb,tab[0xdb])+seg(0xc4,tab[0xc4])+sof+d[i:]                # the camera's own order: one DQT, one DHT, SOF, SOS
def seg(m, body): return struct.pack('>BBH',255,m,len(body)+2)+body
def photo(im, sample):
    """Header of a real photo with our thumbnail, our 640x480 preview (APP2, what playback shows first) and our picture."""
    n=struct.unpack('>H',sample[4:6])[0]; assert sample[2:4]==b'\xff\xe1' and sample[12:14]==b'II'
    t=bytearray(sample[12:4+n]); u16=lambda o: struct.unpack_from('<H',t,o)[0]; u32=lambda o: struct.unpack_from('<I',t,o)[0]
    i1=u32(8+2+12*u16(8)) if u32(4)==8 else 0; tag={u16(i1+2+12*k): i1+10+12*k for k in range(u16(i1))}; o,l=u32(tag[0x201]),u32(tag[0x202])
    k=t.find(b'BarCode:')
    if k>=0: t[k+8:k+20]=b'0'*12                                                             # the camera's own code stays out of the copy
    th=jpeg(im,(160,120),40); assert len(th)<=l and o+l<=len(t); t[o:o+l]=th.ljust(l,b'\0'); struct.pack_into('<I',t,tag[0x202],len(th))
    p=jpeg(im,(640,480),92)
    return b'\xff\xd8'+seg(0xe1,b'Exif\0\0'+bytes(t))+b''.join(seg(0xe2,p[i:i+65533]) for i in range(0,len(p),65533))+jpeg(im,(4000,3000),92)[2:]
if __name__=='__main__':
    sample=open(sys.argv[1],'rb').read(); out=sys.argv[2]; os.makedirs(out,exist_ok=True)
    im=draw(); im.resize((640,480),Image.LANCZOS).save(f'{out}/doom.png'); d=photo(im,sample); open(f'{out}/doom.JPG','wb').write(d)
    c=Image.open(io.BytesIO(d)); c.load(); assert c.size==(4000,3000) and c.layer[0][1:3]==(2,1)
