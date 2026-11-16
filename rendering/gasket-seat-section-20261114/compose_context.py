"""Locate the cut plane on the complete housing and crop those exact render pixels."""
from pathlib import Path
import json
import math
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent
BG = '#f3f5f8'
INK = '#152b42'
MUTED = '#5b6b7c'
RED = '#c92e3c'
BLUE = '#156098'
ORANGE = '#9b431b'
FONT = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
BOLD = '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc'

def font(size, bold=False):
    return ImageFont.truetype(BOLD if bold else FONT, size, index=1)

def text(draw, xy, value, size=34, color=INK, bold=False, anchor='lt'):
    draw.text(xy, value, font=font(size,bold), fill=color, anchor=anchor)

def arrow(draw,a,b,color=INK,head=12):
    draw.line([a,b],fill=color,width=4)
    for p,q in [(a,b),(b,a)]:
        dx,dy=q[0]-p[0],q[1]-p[1]
        length=math.hypot(dx,dy)
        ux,uy=dx/length,dy/length
        draw.polygon([p,(p[0]+head*ux-head*.45*uy,p[1]+head*uy+head*.45*ux),
                      (p[0]+head*ux+head*.45*uy,p[1]+head*uy-head*.45*ux)],fill=color)

def badge(draw, xy, value='A'):
    x,y=xy
    draw.ellipse((x-30,y-30,x+30,y+30),fill=RED)
    text(draw,(x,y-2),value,37,'white',True,'mm')

raw = {mode:Image.open(OUT / f'context-{mode}.png').convert('RGBA') for mode in ['intact','cutaway']}
pro = json.loads((OUT / 'context-projection.json').read_text())
corners = pro['detail_corners']
region = [math.floor(min(v[0] for v in corners)-30), math.floor(min(v[1] for v in corners)-35),
          math.ceil(max(v[0] for v in corners)+30), math.ceil(max(v[1] for v in corners)+35)]
# Identical region in both complete renders. The crop uses unannotated cutaway pixels.
alpha_box = raw['intact'].getchannel('A').getbbox()
whole_box = [alpha_box[0]-100,alpha_box[1]-100,alpha_box[2]+100,alpha_box[3]+100]
scale=2040/(whole_box[2]-whole_box[0])
size=(2040,round((whole_box[3]-whole_box[1])*scale))
height=260+size[1]+105

for mode in ['intact','cutaway']:
    out=Image.new('RGBA',(2200,height),BG)
    out.alpha_composite(raw[mode].crop(whole_box).resize(size,Image.Resampling.LANCZOS),(80,240))
    d=ImageDraw.Draw(out)
    text(d,(80,50),'손목받침 바로 뒤, 앞쪽 가스켓 홈',60,bold=True)
    subtitle='전체 외형 · A는 하우징 안쪽에 있는 홈의 위치' if mode=='intact' else '설명용 절개 · A의 홈을 보이도록 앞부분만 걷어낸 상태'
    text(d,(83,143),subtitle,32,color=MUTED)
    def q(xy):
        return (80+(xy[0]-whole_box[0])*scale,240+(xy[1]-whole_box[1])*scale)
    a,b=q(region[:2]),q(region[2:])
    d.rounded_rectangle((*a,*b),radius=16,outline=RED,width=7)
    badge(d,(a[0]+15,a[1]-14))
    wrist=q(pro['wrist'])
    keys=q(pro['keys'])
    for xy,label in [(wrist,'손목받침'),(keys,'기판·보강판 자리')]:
        width=d.textlength(label,font=font(32,True))+40
        d.rounded_rectangle((xy[0]-width/2,xy[1]-26,xy[0]+width/2,xy[1]+26),radius=12,fill='#f3f5f8ed')
        text(d,xy,label,32,bold=True,anchor='mm')
    text(d,(80,height-67),'파랑: 상판   ·   주황: 하판   ·   기판·보강판·가스켓은 생략',31,color=MUTED)
    out.convert('RGB').save(OUT / f'overview-{mode}-annotated.png')

crop=raw['cutaway'].crop(region)
crop.save(OUT / 'detail-from-full-raw.png')
zoom=1960/crop.width
crop_size=(1960,round(crop.height*zoom))
detail_h=220+crop_size[1]+160
detail=Image.new('RGBA',(2200,detail_h),BG)
detail.alpha_composite(crop.resize(crop_size,Image.Resampling.LANCZOS),(120,200))
d=ImageDraw.Draw(detail)
badge(d,(115,84))
text(d,(165,50),'표시한 부분 확대',56,bold=True)
text(d,(168,128),'위의 절개 렌더에서 같은 영역을 그대로 크롭',30,color=MUTED)
def qdetail(xy):
    return (120+(xy[0]-region[0])*zoom,200+(xy[1]-region[1])*zoom)
p={k:qdetail(v) for k,v in pro.items() if k not in ['detail_corners']}

a,b=p['right_mate'],p['left_mate']
length=math.dist(a,b)
for start in range(0,int(length),24):
    t0,t1=start/length,min((start+13)/length,1)
    d.line([(a[0]+(b[0]-a[0])*t0,a[1]+(b[1]-a[1])*t0),
            (a[0]+(b[0]-a[0])*t1,a[1]+(b[1]-a[1])*t1)],fill=MUTED,width=3)

arrow(d,p['total_upper'],p['total_lower'])
for key in ['upper','lower']:
    x,y=p['total_'+key]
    d.line([(x-20,y),(x+20,y)],fill=INK,width=4)
x,y=p['total_upper']
label_xy=(x+42,(y+p['total_lower'][1])/2)
label_box=d.textbbox(label_xy,'4.44 mm',font=font(49,True),anchor='lm')
d.rounded_rectangle((label_box[0]-12,label_box[1]-10,label_box[2]+12,label_box[3]+10),radius=10,fill=BG)
text(d,label_xy,'4.44 mm',49,bold=True,anchor='lm')
arrow(d,p['parts_upper'],p['parts_mate'],BLUE,10)
arrow(d,p['parts_mate'],p['parts_lower'],ORANGE,7)
x,y=p['parts_upper']
text(d,(x-24,(y+p['parts_mate'][1])/2),'3.39',36,BLUE,True,'rm')
x,y=p['parts_lower']
middle=(y+p['parts_mate'][1])/2
d.line([(x-8,middle),(x-72,y+60),(x-155,y+60)],fill=ORANGE,width=4)
text(d,(x-169,y+60),'1.05',36,ORANGE,True,'rm')

d.line([(80,detail_h-135),(2120,detail_h-135)],fill='#ccd5df',width=2)
text(d,(80,detail_h-102),'3.39 + 1.05 = 4.44 mm',42,bold=True)
text(d,(1300,detail_h-90),'점선: 상·하판 결합면 높이',31,color=MUTED)
detail.convert('RGB').save(OUT / 'detail-from-full-annotated.png')

overview=Image.open(OUT / 'overview-cutaway-annotated.png')
combined=Image.new('RGB',(2200,overview.height+detail.height+30),BG)
combined.paste(overview,(0,0))
combined.paste(detail.convert('RGB'),(0,overview.height+30))
combined.save(OUT / 'gasket-overview-and-crop.png')

(OUT / 'context-crop-receipt.json').write_text(json.dumps({
    'source':'context-cutaway.png','source_resolution':list(raw['cutaway'].size),
    'crop_box_pixels':region,'crop_raw':'detail-from-full-raw.png',
    'annotation':'Camera-projected existing CAD contact planes; no separate detail render',
},indent=2))

html='''<!doctype html><html lang="ko"><meta charset="utf-8">
<style>
.controls{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
button{font:14px var(--font-sans);color:var(--foreground);background:var(--secondary);border:1px solid var(--border);border-radius:var(--radius);padding:8px 12px;cursor:pointer}
button[aria-pressed="true"]{background:var(--primary);color:var(--primary-foreground);border-color:var(--primary)}
img{display:block;width:100%;height:auto;border-radius:var(--radius)}
.detail{margin-top:14px}
.hidden{display:none}
p{font:13px/1.65 var(--font-sans);color:var(--muted-foreground);margin:10px 0}
</style>
<div class="controls"><button id="cut" aria-pressed="true" onclick="show('cutaway')">홈이 보이도록 절개</button><button id="whole" aria-pressed="false" onclick="show('intact')">절개 전 전체 외형</button></div>
<img id="cutaway" src="ROOT/overview-cutaway-annotated.png" alt="전체 하우징에서 손목받침 뒤 왼쪽 가스켓 홈 A를 빨간 박스로 표시한 설명용 절개 렌더">
<img id="intact" class="hidden" src="ROOT/overview-intact-annotated.png" alt="절개 전 전체 하우징, 같은 A 홈의 내부 위치를 표시">
<img class="detail" src="ROOT/detail-from-full-annotated.png" alt="위 전체 렌더의 A 부분을 크롭. 상판과 하판의 가스켓 접촉면 간 높이 4.44 mm">
<p>절개는 내부를 보여주기 위한 표현입니다. 실제 출력 형상은 ‘절개 전 전체 외형’에서 확인할 수 있습니다.</p>
<script>
function show(mode){for(const m of ['cutaway','intact'])document.getElementById(m).classList.toggle('hidden',m!==mode);document.getElementById('cut').setAttribute('aria-pressed',mode==='cutaway');document.getElementById('whole').setAttribute('aria-pressed',mode==='intact')}
</script></html>'''.replace('ROOT',str(OUT))
(OUT / 'context-view.html').write_text(html)
print('Rendered overview and exact crop composed:',region)
