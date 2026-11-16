"""Annotate the visible rear gasket recess beside USB on the intact full render."""
from pathlib import Path
import hashlib
import json
import math
from PIL import Image, ImageDraw, ImageFont

OUT=Path(__file__).resolve().parent
BG='#f3f5f8'
INK='#162b42'
MUTED='#5b6a7c'
RED='#c92e3c'
BLUE='#156098'
ORANGE='#9b431b'
def font(size,bold=False):
    path='/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc'
    return ImageFont.truetype(path,size,index=1)
def text(d,xy,value,size=34,color=INK,bold=False,anchor='lt'):
    d.text(xy,value,font=font(size,bold),fill=color,anchor=anchor)
def badge(d,xy):
    x,y=xy
    d.ellipse((x-29,y-29,x+29,y+29),fill=RED)
    text(d,(x,y-2),'A',36,'white',True,'mm')
def dimension(d,a,b):
    d.line([a,b],fill=INK,width=4)
    for p,q in [(a,b),(b,a)]:
        dx,dy=q[0]-p[0],q[1]-p[1]
        length=math.hypot(dx,dy)
        ux,uy=dx/length,dy/length
        h=12
        d.polygon([p,(p[0]+h*ux-h*.45*uy,p[1]+h*uy+h*.45*ux),
                   (p[0]+h*ux+h*.45*uy,p[1]+h*uy-h*.45*ux)],fill=INK)
        d.line([(p[0]-18,p[1]),(p[0]+18,p[1])],fill=INK,width=3)
def pill(d,xy,value,size=38):
    bounds=d.textbbox(xy,value,font=font(size,True),anchor='mm')
    d.rounded_rectangle((bounds[0]-16,bounds[1]-10,bounds[2]+16,bounds[3]+10),radius=10,fill=BG)
    text(d,xy,value,size,bold=True,anchor='mm')

source=OUT/'context-intact.png'
raw=Image.open(source).convert('RGBA')
pro=json.loads((OUT/'usb-gasket-projection.json').read_text())
corners=pro['detail_corners']
region=[math.floor(min(v[0] for v in corners)-25),math.floor(min(v[1] for v in corners)-25),
        math.ceil(max(v[0] for v in corners)+25),math.ceil(max(v[1] for v in corners)+25)]
bound=raw.getchannel('A').getbbox()
whole_box=[bound[0]-100,bound[1]-100,bound[2]+100,bound[3]+100]
scale=2040/(whole_box[2]-whole_box[0])
size=(2040,round((whole_box[3]-whole_box[1])*scale))
overview=Image.new('RGBA',(2200,250+size[1]+95),BG)
overview.alpha_composite(raw.crop(whole_box).resize(size,Image.Resampling.LANCZOS),(80,230))
d=ImageDraw.Draw(overview)
text(d,(80,48),'USB 포트 옆 가스켓 홈',60,bold=True)
text(d,(82,139),'상판 + 하판 결합 상태 · A 부분을 아래에서 확대',32,color=MUTED)
def q(xy):
    return (80+(xy[0]-whole_box[0])*scale,230+(xy[1]-whole_box[1])*scale)
a,b=q(region[:2]),q(region[2:])
d.rounded_rectangle((*a,*b),radius=14,outline=RED,width=7)
badge(d,(a[0]+18,a[1]-15))
# A leader identifies the real USB opening rather than another rail notch.
u=q(pro['usb'])
d.line([u,(u[0]+40,u[1]+95),(u[0]+180,u[1]+95)],fill=INK,width=4)
d.ellipse((u[0]-5,u[1]-5,u[0]+5,u[1]+5),fill=INK)
pill(d,(u[0]+270,u[1]+95),'USB 포트',33)
text(d,(80,overview.height-65),'파랑: 상판   ·   주황: 하판   ·   기판·보강판·가스켓은 생략',31,color=MUTED)
overview.convert('RGB').save(OUT/'usb-gasket-overview.png')

crop=raw.crop(region)
crop.save(OUT/'usb-gasket-crop-raw.png')
zoom=1960/crop.width
size=(1960,round(crop.height*zoom))
detail=Image.new('RGBA',(2200,215+size[1]+145),BG)
detail.alpha_composite(crop.resize(size,Image.Resampling.LANCZOS),(120,200))
d=ImageDraw.Draw(detail)
badge(d,(113,80))
text(d,(163,46),'USB 포트와 바로 옆 가스켓 홈',54,bold=True)
text(d,(165,124),'위 전체 렌더의 표시 영역을 그대로 크롭',30,color=MUTED)
def qd(xy):
    return (120+(xy[0]-region[0])*zoom,200+(xy[1]-region[1])*zoom)
p={k:qd(v) for k,v in pro.items() if k!='detail_corners'}
dimension(d,p['total_upper'],p['total_lower'])
x,y=p['total_upper']
pill(d,(x+220,(y+p['total_lower'][1])/2),'4.44 mm',49)
# Name the visible opening and the adjacent recess on the same original pixels.
pill(d,p['usb'],'USB 포트',40)
label=(p['total_lower'][0]+120,p['total_lower'][1]+180)
d.line([(p['total_lower'][0]+6,p['total_lower'][1]+12),
        (p['total_lower'][0]+6,label[1]-20),(label[0]-90,label[1]-20)],fill=INK,width=3)
pill(d,label,'가스켓 홈',40)

d.line([(80,detail.height-126),(2120,detail.height-126)],fill='#ccd5df',width=2)
text(d,(80,detail.height-94),'위·아래 가스켓 받침면 사이 4.44 mm',40,bold=True)
text(d,(1460,detail.height-83),'설계 치수 · 3.39 + 1.05',30,color=MUTED)
detail.convert('RGB').save(OUT/'usb-gasket-detail.png')

combined=Image.new('RGB',(2200,overview.height+detail.height+24),BG)
combined.paste(overview.convert('RGB'),(0,0))
combined.paste(detail.convert('RGB'),(0,overview.height+24))
combined.save(OUT/'usb-gasket-overview-and-detail.png')
(OUT/'usb-gasket-receipt.json').write_text(json.dumps({
    'source':'context-intact.png',
    'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
    'crop_pixels':region,'cutaway':False,'geometry_changes':False,
    'dimension_world_mm':{'x':93,'y':187.436,'upper_z':6.3,'lower_z':10.74,'height':4.44},
    'projection':'Saved camera from gasket-context.blend, using project_usb_gasket.py',
},indent=2))
html='''<!doctype html><html lang="ko"><meta charset="utf-8">
<style>img{display:block;width:100%;height:auto;border-radius:var(--radius)}img+img{margin-top:14px}</style>
<img src="ROOT/usb-gasket-overview.png" alt="절개 없는 전체 하우징. USB 포트와 그 옆 가스켓 홈을 빨간 A 박스로 표시">
<img src="ROOT/usb-gasket-detail.png" alt="같은 렌더의 USB 포트 옆 가스켓 홈 확대. 위아래 받침면 사이 높이 4.44 mm">
</html>'''.replace('ROOT',str(OUT))
(OUT/'usb-gasket-view.html').write_text(html)
print('Saved intact USB-adjacent gasket overview and exact crop',region)
