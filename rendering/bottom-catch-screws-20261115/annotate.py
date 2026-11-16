"""Camera-projected annotations on actual GPU renders; no geometry edits."""
from pathlib import Path
import json
import math
from PIL import Image,ImageDraw,ImageFont

OUT=Path(__file__).resolve().parent
font_path='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
F=lambda s:ImageFont.truetype(font_path,s)
ink='#17283d';red='#cc382d';blue='#2366bb';orange='#bd6a16';paper='#f2f5f8'
geo=json.loads((OUT/'geometry.json').read_text())

im=Image.open(OUT/'overview.png').convert('RGB');w,h=im.size
canvas=Image.new('RGB',(w,h+170),paper);canvas.paste(im,(0,90));d=ImageDraw.Draw(canvas)
d.text((34,18),'하판 내부 전체 · 현재 설계의 볼캐치 나사 8개',font=F(42),fill=ink)
p=json.loads((OUT/'overview-projection.json').read_text())
for name,s in p['sites'].items():
    for x,y in s['screws']:
        y+=90;d.ellipse((x-10,y-10,x+10,y+10),fill=red,outline='white',width=3)
    x,y=s['center'];y+=90
    label=name
    box=d.textbbox((0,0),label,font=F(30));lw=box[2]+20
    d.rounded_rectangle((x-lw/2,y+22,x+lw/2,y+68),radius=8,fill=paper)
    d.text((x-lw/2+10,y+23),label,font=F(30),fill=ink)
bl=p['sites']['BL'];pts=bl['pocket_corners'];xs=[q[0] for q in pts];ys=[q[1]+90 for q in pts]
d.rounded_rectangle((min(xs)-20,min(ys)-20,max(xs)+20,max(ys)+20),radius=10,outline=orange,width=7)
d.text((34,h+105),'BL을 확대 · 아래 그림에서 주황색은 바깥면, 빨강은 나사 중심열, 파랑은 볼캐치 배치 기준선',font=F(31),fill=ink)
canvas.save(OUT/'overview-marked.png')

im=Image.open(OUT/'plan.png').convert('RGB');w,h=im.size
canvas=Image.new('RGB',(w,h+200),paper);canvas.paste(im,(0,100));d=ImageDraw.Draw(canvas)
p=json.loads((OUT/'plan-projection.json').read_text())['sites']['BL']
shift=lambda q:(q[0],q[1]+100)
def line(name,color,width):
    a,b=map(shift,p[name]);d.line((a,b),fill=color,width=width)
line('outer_line',orange,5);line('screw_centerline',red,4);line('body_centerline',blue,4)
def label(x,y,t,size=31,color=ink):
    f=F(size);b=d.textbbox((0,0),t,font=f);ww=b[2]-b[0];hh=b[3]-b[1]
    d.rounded_rectangle((x-9,y-5,x+ww+9,y+hh+17),radius=7,fill=paper)
    d.text((x,y),t,font=f,fill=color)
def dimension(a,b,t,side=1):
    a,b=shift(a),shift(b);d.line((a,b),fill=ink,width=3)
    for x,y in [a,b]:d.line((x-9,y,x+9,y),fill=ink,width=3)
    x=(a[0]+b[0])/2;y=(a[1]+b[1])/2
    label(x+side*22 if side>0 else x-260,y-23,t,31)

d.text((34,20),'BL · 수직으로 내려다본 나사 자리',font=F(42),fill=ink)
dimension(*p['dimension_edge'],'2.425 mm')
dimension(*p['dimension_offset'],'1.575 mm',side=-1)
row_y=shift(p['screw_centerline'][0])[1];out_y=shift(p['outer_line'][0])[1];ref_y=shift(p['body_centerline'][0])[1]
label(w/2-160,out_y-125,'↑ 하판 바깥쪽',35,orange)
label(w/2-165,ref_y+210,'↓ 키보드 내부',35,blue)
# The labelled lines are the same plane as the seating surface; pitch is in X.
a,b=sorted([shift(q) for q in p['screws']]);py=ref_y+110
d.line((a[0],py,b[0],py),fill=ink,width=3)
for x,y in [a,b]:
    d.line((x,row_y+95,x,py+12),fill=ink,width=2)
    d.line((x-5,py-8,x+5,py+8),fill=ink,width=3)
label((a[0]+b[0])/2-150,py-25,'나사 간격 25.50 mm',31)
label(90,row_y-110,'빨강 · 나사 중심열',29,red)
label(w-600,ref_y+28,'파랑 · 볼캐치 배치 기준선',29,blue)
d.text((34,h+115),'금색은 OD3.5 인서트의 기준 외형 · 하판 구멍은 Ø3.2 · 구멍 끝 → 바깥면 0.825 mm',font=F(30),fill=ink)
canvas.save(OUT/'plan-marked.png')

html='''<!doctype html><html lang="ko"><meta charset="utf-8"><style>
body{margin:0;color:var(--foreground);font-family:var(--font-sans)}
img{display:block;width:100%;height:auto;border-radius:var(--radius)}
[hidden]{display:none!important}.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 9px}
button{font:inherit;font-size:13px;padding:8px 12px;color:var(--foreground);background:var(--secondary);border:1px solid var(--border);border-radius:8px;cursor:pointer}button[aria-pressed=true]{background:var(--accent);border-color:var(--primary)}
p{font-size:13px;line-height:1.6;color:var(--muted-foreground);margin:9px 0}.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:12px}.metric{padding:12px;background:var(--card);border-radius:var(--radius)}.metric small{display:block;color:var(--muted-foreground);font-size:12px}.metric b{font-size:19px;font-variant-numeric:tabular-nums}
@media(max-width:450px){.metrics{grid-template-columns:1fr}.metric{display:flex;justify-content:space-between;align-items:center}.metric b{font-size:17px}}
</style>
<img src="'''+str(OUT/'overview-marked.png')+'''" alt="현재 하판 내부 전체와 여덟 나사 축. BL 확대 영역 표시">
<div class="tabs" role="group" aria-label="확대 방향"><button data-view="plan" aria-pressed="true">위에서 · 치수</button><button data-view="detail" aria-pressed="false">비스듬히 보기</button><button data-view="envelope" aria-pressed="false">볼캐치 기준 외형 겹치기</button></div>
<img data-image="plan" src="'''+str(OUT/'plan-marked.png')+'''" alt="나사 중심에서 바깥면까지 2.425mm, 볼캐치 기준선과 나사열 사이 1.575mm">
<img data-image="detail" src="'''+str(OUT/'detail.png')+'''" alt="절개 없는 하판의 볼캐치 자리와 인서트, 나사 축" hidden>
<img data-image="envelope" src="'''+str(OUT/'envelope.png')+'''" alt="같은 나사 자리에 사진 추정 치수의 볼캐치 외형을 선으로 겹친 모습" hidden>
<div class="metrics"><div class="metric"><small>BL 나사 중심 → 바깥면</small><b>2.425 mm</b></div><div class="metric"><small>Ø3.2 구멍 끝 → 바깥면</small><b>0.825 mm</b></div><div class="metric"><small>기준선에서 외곽 쪽 편심</small><b>1.575 mm</b></div></div>
<p>하판 형상과 나사 축은 현재 CAD 그대로야. 금색 인서트와 선으로 표시한 볼캐치는 기준 외형이며, 정품 금속 부품을 정밀 측정한 모델은 아니야. 상판을 분리한 하판 내부를 보여주며 절개하지 않았어.</p>
<p>1.575 mm 편심은 상판 포켓의 바깥쪽 나사 여유 형상에서 유도한 설계값이야. 실제 정품 볼캐치의 구멍 위치와 일치하는지는 별도 확인 대상이며, 이 렌더만으로 나사 위치가 잘못됐다고 확정할 수는 없어.</p>
<script>document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{document.querySelectorAll('[data-view]').forEach(t=>t.setAttribute('aria-pressed',String(t===b)));document.querySelectorAll('[data-image]').forEach(i=>i.hidden=i.dataset.image!==b.dataset.view)});</script></html>'''
(OUT/'view.html').write_text(html)
print('Annotated actual projections; wrote view.html')
