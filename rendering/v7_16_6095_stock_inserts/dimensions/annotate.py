"""Dimension the existing v7.16 render with camera-projected CAD endpoints."""
from pathlib import Path
import json
import math
from PIL import Image,ImageDraw,ImageFont

OUT=Path(__file__).resolve().parent
BG='#f3f5f8'
INK='#152d45'
MUTED='#5d6e80'
ACCENT='#b92c57'
def font(size,bold=False):
    return ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-'+('Bold' if bold else 'Regular')+'.ttc',size,index=1)
def text(d,xy,value,size=48,color=INK,bold=False,anchor='lt'):
    d.text(xy,value,font=font(size,bold),fill=color,anchor=anchor)
def pill(d,xy,value,size=64):
    b=d.textbbox(xy,value,font=font(size,True),anchor='mm')
    d.rounded_rectangle((b[0]-20,b[1]-14,b[2]+20,b[3]+14),radius=12,fill=BG)
    text(d,xy,value,size,bold=True,anchor='mm')
def arrow(d,a,b,width=7,head=22):
    d.line([a,b],fill=INK,width=width)
    for p,q in [(a,b),(b,a)]:
        dx,dy=q[0]-p[0],q[1]-p[1]
        length=math.hypot(dx,dy)
        ux,uy=dx/length,dy/length
        d.polygon([p,(p[0]+head*ux-head*.45*uy,p[1]+head*uy+head*.45*ux),
                   (p[0]+head*ux+head*.45*uy,p[1]+head*uy-head*.45*ux)],fill=INK)
def badge(d,xy):
    x,y=xy
    d.ellipse((x-34,y-34,x+34,y+34),fill=ACCENT)
    text(d,(x,y-2),'B',43,'white',True,'mm')

values=json.loads((OUT/'dimensions.json').read_text())
pro=json.loads((OUT/'overview-projection.json').read_text())
raw=Image.open(OUT.parent/'maru60-v7.16-two-tone.png').convert('RGB')
for mode in ['internal','opening']:
    canvas=Image.new('RGB',(2800,2430),BG)
    canvas.paste(raw,(0,180))
    d=ImageDraw.Draw(canvas)
    p={k:([(x,y+180) for x,y in v] if k in ['width','length','opening_width','opening_length'] else (v[0],v[1]+180)) for k,v in pro.items()}
    title='상판 내부 치수 — 하판이 들어가는 공간' if mode=='internal' else '키캡 개구부 — 위쪽에서 키가 드러나는 공간'
    text(d,(100,48),title,73,bold=True)
    text(d,(104,132),'v7.16 설계 치수 · 단위 mm · 상판 하부에서 본 모습',39,color=MUTED)
    prefix='' if mode=='internal' else 'opening_'
    a,b=p[prefix+'width']
    arrow(d,a,b)
    label=(a[0]+.43*(b[0]-a[0]),a[1]+.43*(b[1]-a[1]))
    width=values['inner_width'] if mode=='internal' else values['opening_width']
    pill(d,label,f'{width:.2f} mm',72)
    a,b=p[prefix+'length']
    arrow(d,a,b)
    label=(a[0]+.24*(b[0]-a[0])+150,a[1]+.24*(b[1]-a[1])+6)
    length=values['inner_length'] if mode=='internal' else values['opening_length']
    pill(d,label,f'{length:.2f} mm',66)
    if mode=='internal':
        x,y=p['radius']
        d.ellipse((x-8,y-8,x+8,y+8),fill=INK)
        d.line([(x,y),(x+115,y-45),(x+210,y-45)],fill=INK,width=5)
        pill(d,(x+315,y-45),'R2.00',52)
        x,y=p['depth_site']
        d.ellipse((x-7,y-7,x+7,y+7),fill=ACCENT)
        d.line([(x,y),(x-72,y+83)],fill=ACCENT,width=5)
        badge(d,(x-85,y+100))
        text(d,(100,2324),'내벽 ↔ 내벽 기준 · 손목받침 제외 · B 위치의 깊이는 아래 확대에서 표시',44,color=MUTED)
    else:
        text(d,(100,2324),'최대 좌우·앞뒤 범위 · HHKB 턱 때문에 앞쪽 양 끝이 좁아지는 형태',44,color=MUTED)
    canvas.save(OUT/f'{mode}-dimensions.png')

raw=Image.open(OUT/'depth-raw.png').convert('RGB')
detail=Image.new('RGB',(1800,1360),BG)
detail.paste(raw,(0,160))
d=ImageDraw.Draw(detail)
badge(d,(90,75))
text(d,(145,41),'내부 깊이 — 옆벽 확대',54,bold=True)
text(d,(145,114),'상판을 뒤집어 내부를 보는 방향',31,color=MUTED)
pro=json.loads((OUT/'depth-projection.json').read_text())
p={k:(v[0],v[1]+160) for k,v in pro.items()}
arrow(d,p['lip'],p['seat'],width=5,head=17)
for key in ['lip','seat']:
    x,y=p[key]
    d.line([(x-25,y),(x+25,y)],fill=INK,width=4)
x,y=p['lip']
pill(d,(x+195,(y+p['seat'][1])/2),'10.32 mm',52)
for key,label,dx,dy in [('lip','입구 끝',240,-125),('seat','하판이 닿는 결합면',-265,145)]:
    a=p[key]
    dest=(a[0]+dx,a[1]+dy)
    d.line([a,(dest[0],a[1]+dy*.6),dest],fill=INK,width=4)
    pill(d,dest,label,35)
text(d,(65,1290),'20.01 − 9.69 = 10.32 mm · 가스켓 홈의 깊이와는 별도',34,color=MUTED)
detail.save(OUT/'depth-dimension.png')

overview=Image.open(OUT/'internal-dimensions.png')
detail_big=detail.resize((2800,round(detail.height*2800/1800)),Image.Resampling.LANCZOS)
combined=Image.new('RGB',(2800,overview.height+detail_big.height+28),BG)
combined.paste(overview,(0,0))
combined.paste(detail_big,(0,overview.height+28))
combined.save(OUT/'topcase-internal-dimensions.png')

html='''<!doctype html><html lang="ko"><meta charset="utf-8">
<style>
.controls{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 12px}
button{font:14px var(--font-sans);padding:8px 12px;background:var(--secondary);color:var(--foreground);border:1px solid var(--border);border-radius:var(--radius);cursor:pointer}
button[aria-pressed="true"]{background:var(--primary);color:var(--primary-foreground);border-color:var(--primary)}
img{display:block;width:100%;height:auto;border-radius:var(--radius)}.hidden{display:none}#depth{margin-top:14px}
</style>
<div class="controls"><button id="internal-button" aria-pressed="true" onclick="show('internal')">하판 삽입 공간</button><button id="opening-button" aria-pressed="false" onclick="show('opening')">키캡 개구부</button></div>
<img id="internal" src="ROOT/internal-dimensions.png" alt="상판 내부: 내벽 사이 좌우 폭 292.80 mm, 앞뒤 길이 112.12 mm, 모서리 R2.00">
<img id="opening" class="hidden" src="ROOT/opening-dimensions.png" alt="별도 키캡 개구부 최대 범위: 286.80 × 95.45 mm">
<img id="depth" src="ROOT/depth-dimension.png" alt="B 위치의 옆벽: 입구 끝에서 하판 결합면까지 깊이 10.32 mm">
<script>function show(mode){for(const m of ['internal','opening']){document.getElementById(m).classList.toggle('hidden',m!==mode);document.getElementById(m+'-button').setAttribute('aria-pressed',m===mode)}document.getElementById('depth').classList.toggle('hidden',mode!=='internal')}</script>
</html>'''.replace('ROOT',str(OUT))
(OUT/'view.html').write_text(html)
print('Saved',OUT/'topcase-internal-dimensions.png')
